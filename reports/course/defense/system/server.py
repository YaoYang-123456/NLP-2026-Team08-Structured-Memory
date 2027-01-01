"""Serve local LoCoMo retrieval and verified answer replays on loopback only."""

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from functools import cached_property, lru_cache
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "src"))
from event_reader import RULE, EventReader
from hybrid_retrieval import select_contexts

ARMS = {"2k": "guide-alone2048", "4k": "guide-alone4096", "mix": "guide-base4096"}
EXAMPLES = [("conv-44", 22), ("conv-49", 32)]


def read(path):
    return json.loads(path.read_bytes())


def digest(messages):
    return hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()


def excerpt(context, positions):
    head, body = context["text"].split("\n", 1)
    if context["kind"] == "event":
        stamp, body = body.split("\n", 1)
        return {
            "by": head.removeprefix("Speaker: "),
            "when": stamp[10:26].replace("T", " "),
            "text": body,
            "refs": [positions[context["source_ids"][1]]],
        }
    return {
        "by": "跨事件综合",
        "when": head.removeprefix("Time range: ")[:10]
        + " 至 "
        + head.split(" — ")[-1][:10],
        "text": body,
        "refs": [positions[k] for k in context["source_ids"] if k in positions],
    }


class Reader:
    def __init__(self, data, raw, native, cache, model):
        self.model = model
        self.rank = lru_cache(maxsize=3)(self.rank)
        self.events = read(data / "events.json")
        self.reader = EventReader(cache)
        self.qv = np.load(data / "q.npy", allow_pickle=False)
        self.qs = read(data / "questions.json")
        self.keys = {(q["sample_id"], q["question"]): i for i, q in enumerate(self.qs)}
        self.prompts = {
            (x["sample_id"], x["qa_index"]): x
            for x in read(HERE.parents[1] / "results/requests.json")
        }
        self.archive = data / "fresh"
        self.answers = {}
        for arm in ARMS.values():
            with (self.archive / (arm + ".csv")).open() as f:
                for row in csv.DictReader(f):
                    self.answers[arm, row["sample_id"], int(row["qa_index"])] = row[
                        "key"
                    ]
        self.base = {
            (r["sample_id"], r["qa_index"]): r
            for r in read(self.archive / "in/guide-base4096.json")
        }
        self.parents = {}
        with native.open() as f:
            for line in f:
                u = json.loads(line)
                self.parents[u["sample_id"], u["parent_text"]] = u["source_ids"]
        self.turns = {}
        self.catalog = {}
        spec = read(ROOT / "configs/locomo-phase2-heldout.json")
        if hashlib.sha256(raw.read_bytes()).hexdigest() != spec["source"]["sha256"]:
            raise ValueError("LoCoMo snapshot differs from experiment")
        for item in read(raw):
            sid = item["sample_id"]
            if sid not in self.events:
                continue
            c = item["conversation"]
            refs = {}
            for name, rows in c.items():
                if re.fullmatch("session_[0-9]+", name):
                    for t in rows:
                        refs[sid + "/" + t["dia_id"]] = {
                            "id": t["dia_id"],
                            "by": t["speaker"],
                            "text": t["text"],
                            "when": c[name + "_date_time"],
                        }
            self.turns[sid] = refs
            questions = [q for q in self.qs if q["sample_id"] == sid]
            questions.sort(key=lambda q: (sid, q["qa_index"]) not in EXAMPLES)
            self.catalog[sid] = {
                "name": c["speaker_a"] + " & " + c["speaker_b"],
                "size": len(self.events[sid]),
                "queries": [q["question"] for q in questions],
                "turns": len(refs),
            }

    @cached_property
    def encoder(self):
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        from flat_rag import SentenceTransformerEmbeddings

        return SentenceTransformerEmbeddings(
            read(ROOT / "configs/locomo-smoke.json")["embedding"], self.model
        )

    def rank(self, sid, question):
        pos = self.keys.get((sid, question))
        vector = (
            self.qv[pos].tolist()
            if pos is not None
            else self.encoder.encode([question])[0]
        )
        return self.reader.rank_events(self.events[sid], question, vector)

    def baseline(self, sid, idx):
        # The mixed-index control is a historical input, never used for standalone ranking.
        row = self.base[sid, idx]
        text = (
            row["messages"][1]["content"]
            .split("\n\nEvidence:\n", 1)[1]
            .rsplit("\n\n" + RULE, 1)[0]
        )
        events = iter(row["selected"])
        contexts = []
        for i, block in enumerate(
            re.split(r"\n\n(?=\[E\d+\] (?:synthesis|event)\n)", text), 1
        ):
            tag, body = block.split("\n", 1)
            kind = tag.split()[1]
            if tag != f"[E{i}] {kind}":
                raise ValueError("Evidence numbering mismatch")
            refs = (
                self.parents[sid, body] if kind == "synthesis" else ["", next(events)]
            )
            contexts.append({"kind": kind, "text": body, "source_ids": refs})
        if (
            next(events, None) is not None
            or self.reader.budgets[4096].count(contexts) != row["proxy"]
        ):
            raise ValueError("Mixed input mismatch")
        return row["messages"], contexts, row["proxy"]

    def lookup(self, sid, question, mode):
        pos = self.keys.get((sid, question))
        key = (sid, self.qs[pos]["qa_index"]) if pos is not None else None
        arm = ARMS[mode]
        if mode == "mix":
            if not key:
                raise ValueError("完整综合只开放已有的实验问题。")
            messages, contexts, used = self.baseline(*key)
            count = None
        else:
            size = 2048 if mode == "2k" else 4096
            r = self.rank(sid, question)
            count = len(r["units"])
            pack = select_contexts(
                r, [], "N", self.reader.budgets[size], self.reader.rank
            )
            contexts = pack["contexts"]
            used = pack["evidence"]["proxy_tokens"]
            messages = self.reader.messages(r, question, size)
            if key and digest(messages) != self.prompts[key][arm]:
                raise ValueError("重算的请求与归档不一致，停止回放。")
        answer = prompt = None
        if key:
            token = self.answers[arm, *key]
            if not re.fullmatch("[0-9a-f]{64}", token):
                raise ValueError("Invalid archive key")
            original = read(self.archive / "qa" / (token + ".json"))
            if (
                messages != original["request"]["messages"]
                or original["status"] != "ok"
            ):
                raise ValueError("回答与当前请求不匹配。")
            answer = original["prediction"]
            prompt = original["usage"]["prompt_tokens"]
        return {
            "events": [excerpt(c, self.turns[sid]) for c in contexts],
            "tokens": used,
            "pool": count,
            "answer": answer,
            "input": prompt,
            "qid": key[1] if key else None,
        }


def template():
    return (
        (HERE / "index.html")
        .read_text()
        .replace("/*STYLE*/", (HERE / "style.css").read_text())
        .replace("/*PROGRAM*/", (HERE / "app.js").read_text())
    )


def export(reader, path):
    ids = [
        (
            sid,
            next(
                q["question"]
                for q in reader.qs
                if q["sample_id"] == sid and q["qa_index"] == idx
            ),
        )
        for sid, idx in EXAMPLES
    ]
    data = {"catalog": {}, "items": {}}
    for sid, q in ids:
        cases = [q] + [t for t in reader.catalog[sid]["queries"] if t != q][:2]
        data["catalog"][sid] = {**reader.catalog[sid], "queries": cases}
        data["items"][sid] = {}
        for question in cases:
            data["items"][sid][question] = {
                m: reader.lookup(sid, question, m) for m in ARMS
            }
    inline = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    path.write_text(template().replace("null/*OFFLINE*/", inline))
    print("Saved", path, flush=True)


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200, mime="application/json"):
        content = (
            data.encode()
            if mime == "text/html"
            else json.dumps(data, ensure_ascii=False).encode()
        )
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def local(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        if self.path == "/":
            return self.reply(template(), mime="text/html")
        if self.path == "/catalog":
            return self.reply(self.server.reader.catalog)
        self.send_error(404)

    def do_POST(self):
        if (
            not self.local()
            or self.headers.get("Origin") != "http://" + self.headers["Host"]
        ):
            return self.send_error(403)
        if self.path != "/lookup":
            return self.send_error(404)
        reader = self.server.reader
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size < 4096:
                raise ValueError("请输入简短的英文问题。")
            body = json.loads(self.rfile.read(size))
            sid, q, mode = body["sid"], body["question"], body["mode"]
            if (
                sid not in reader.catalog
                or mode not in ARMS
                or not isinstance(q, str)
                or not 1 <= len(q.strip()) <= 350
            ):
                raise ValueError("会话、问题或模式无效。")
        except (KeyError, TypeError, ValueError):
            return self.reply({"error": "请求格式不正确。"}, 400)
        try:
            data = reader.lookup(sid, q.strip(), mode)
        except ValueError as e:
            return self.reply({"error": str(e)}, 400)
        except (
            OSError,
            ImportError,
            RuntimeError,
            IndexError,
            StopIteration,
            KeyError,
            TypeError,
        ):
            import traceback

            traceback.print_exc()
            return self.reply({"error": "检索失败，请检查服务端日志和本地缓存。"}, 500)
        self.reply(data)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "raw", "native", "cache", "model"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--port", type=int, default=8726)
    p.add_argument("--export", type=Path)
    a = p.parse_args()
    engine = Reader(a.data, a.raw, a.native, a.cache, a.model)
    if a.export:
        export(engine, a.export)
    else:
        with HTTPServer(("127.0.0.1", a.port), Handler) as httpd:
            httpd.reader = engine
            print(f"http://127.0.0.1:{httpd.server_port}", flush=True)
            httpd.serve_forever()
