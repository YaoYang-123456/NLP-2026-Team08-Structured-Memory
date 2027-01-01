"""Repack the frozen #98 candidates with the final dependency map, without a model call."""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from context_packing import paired_s1, select_contexts
from evidence_budget import EvidenceBudget
from export_phase2_c_dependencies import project_row, text_sha256, validate_map
from flat_rag import json_hash
from hybrid_retrieval import hybrid_rank, reject_annotations, select_contexts as select_control


def check(data, digest, name):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {name}")
    return data


def pretty(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def verify_ranking(ranked, frozen, row_number):
    digest = frozen["common_ranking_sha256"]
    if json_hash(ranked) == digest:
        return
    # Compare the whole ranking after stripping only BM25 rounding noise from the check.
    # Selection below always uses the fresh scores, never the saved ones.
    for uid, scores in ranked["scores"].items():
        old = frozen["scores"][uid]
        if abs(scores["bm25"] - old["bm25"]) > 1e-14 or {**scores, "bm25": old["bm25"]} != old:
            raise ValueError(f"Ranking scores changed at row {row_number}")
    if json_hash({**ranked, "scores": frozen["scores"]}) != digest:
        raise ValueError(f"Ranking changed at row {row_number}")
    print(f"BM25 rounding difference at row {row_number}, ranks unchanged", file=sys.stderr)


def replay(archive, sentence_index, cache, out):
    if out.exists():
        raise FileExistsError(out)
    reports = ROOT / "reports"
    base = json.loads((reports / "phase2-d-heldout100-preflight-20261231.json").read_bytes())
    final = json.loads((reports / "artifacts/phase2-heldout-packing-20270101.json").read_bytes())
    path = reports / "artifacts/phase2-c-heldout-dependencies-20270101.json"
    spec = json.loads(check(path.read_bytes(), final["map"], path.name))
    validate_map(spec)
    if spec["status"] != "reviewed":
        raise ValueError("Expected the reviewed held-out map")
    index = check(sentence_index.read_bytes(), base["sentence_index_sha256"], sentence_index.name)
    parents = {p["parent_id"]: p for p in map(json.loads, index.splitlines())}
    if parents.keys() != spec["parents"].keys():
        raise ValueError("Parent catalog mismatch")
    for pid, p in parents.items():
        if text_sha256(p["parent_text"], p["sentences"]) != spec["parents"][pid]["text_sha256"]:
            raise ValueError(f"Sentence index mismatch for {pid}")

    check(archive.read_bytes(), base["archive_sha256"], archive.name)
    with zipfile.ZipFile(archive) as z:
        bundle = check(z.read("candidates/bundle.jsonl"), base["bundle_sha256"], "bundle")
        questions = json.loads(check(z.read("heldout.inputs.json"), base["questions_sha256"], "questions"))
        controls = z.read("selection100/controls/trace.json")
    ranking = json.loads((ROOT / "configs/phase2-anchor-pilot.json").read_bytes())["ranking"]
    budget = EvidenceBudget(4096, cache)
    inputs = {v: bytearray() for v in ("M", "N", "A", "S1")}
    projection, traces = [], []
    rows = zip(bundle.splitlines(), questions, json.loads(controls), strict=True)
    for i, (raw, q, frozen) in enumerate(rows, 1):
        row = json.loads(raw)
        reject_annotations(row)
        identity = {k: row[k] for k in ("sample_id", "qa_index", "question", "category")}
        if identity != q or row["parents"] != frozen["parents"]:
            raise ValueError(f"Question or parent mismatch at row {i}")
        for p in row["parents"]:
            if p["source_ids"] != parents[p["id"]]["source_ids"]:
                raise ValueError(f"Source mismatch at row {i}")
        projected = project_row(row, spec["parents"])
        projection.append(projected)
        dep = projected["dependencies"]
        ranked = hybrid_rank(row["units"], row["query_vector"], row["question"], ranking)
        verify_ranking(ranked, frozen, i)
        variants = {v: select_control(ranked, row["parents"], v, budget, ranking) for v in ("M", "N")}
        if variants != frozen["variants"]:
            raise ValueError(f"M/N selection changed at row {i}")
        a = select_contexts(ranked, row["parents"], dep, budget, ranking)
        pair = {"A": a, "S1": paired_s1(a, ranked["units"], budget)}
        traces.append({**q, "scope": row["scope"], "common_ranking_sha256": frozen["common_ranking_sha256"],
                       "dependencies": dep, "variants": pair})
        for v, result in (variants | pair).items():
            line = json.dumps({**identity, "contexts": result["contexts"]}, ensure_ascii=False)
            inputs[v].extend((line + "\n").encode())

    projected = pretty({"version": spec["version"], "status": spec["status"],
                        "bundle_sha256": base["bundle_sha256"], "rows": projection})
    check(projected, final["projection"], "dependencies")
    trace = check(pretty(traces), final["trace"], "A/S1 trace")
    for v, data in inputs.items():
        check(data, final["hashes"][v], v)
    out.mkdir(parents=True)
    (out / "controls").mkdir()
    (out / "controls/trace.json").write_bytes(controls)
    (out / "trace.json").write_bytes(trace)
    (out / "dependencies.json").write_bytes(projected)
    for v, data in inputs.items():
        folder = out / "controls" if v in ("M", "N") else out
        (folder / f"{v}.inputs.jsonl").write_bytes(data)
    print(json.dumps({"questions": len(traces), "verified": list(inputs)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("preflight", "sentence-index", "tokenizer-cache", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    replay(args.preflight, args.sentence_index, args.tokenizer_cache, args.out)
