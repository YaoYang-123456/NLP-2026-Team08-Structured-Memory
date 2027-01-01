"""Rebuild the additional question set and verify the frozen, label-free IDs."""

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def normalized(question):
    return re.sub("[^a-z0-9]+", "", question.lower())


def order(item):
    sid, index = item
    return hashlib.sha256(f"team08-next-20270101/{sid}/{index}".encode()).digest()


def questions(data, config):
    raw = {x["sample_id"]: x["qa"] for x in data if x["sample_id"] in config["splits"]["heldout"]}
    seen = {normalized(raw[q["sample_id"]][q["qa_index"]]["question"]) for q in config["questions"]}
    selected = []
    for category, count in [(1, 25), (2, 25), (3, 25), (4, 25), (5, 50)]:
        # Exclude the two adversarial records that also have ordinary answers.
        pool = [
            (sid, i)
            for sid, qa in raw.items()
            for i, q in enumerate(qa)
            if q["category"] == category and (category != 5 or "answer" not in q)
        ]
        target = len(selected) + count
        for sid, i in sorted(pool, key=order):
            text = raw[sid][i]["question"]
            key = normalized(text)
            if not text.strip() or key in seen:
                continue
            seen.add(key)
            selected.append({"sample_id": sid, "qa_index": i, "category": category, "question": text})
            if len(selected) == target:
                break
        if len(selected) != target:
            raise ValueError(f"Insufficient questions in category {category}")
    return selected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("locomo", type=Path)
    parser.add_argument(
        "--output", type=Path, help="Local label-free questions file. Default is verification only."
    )
    args = parser.parse_args()
    cfg = json.loads((ROOT / "configs/locomo-phase2-heldout.json").read_bytes())
    data = args.locomo.read_bytes()
    if hashlib.sha256(data).hexdigest() != cfg["source"]["sha256"]:
        raise ValueError("Expected the pinned LoCoMo file")
    rows = questions(json.loads(data), cfg)
    manifest = json.loads((ROOT / "reports/course/results/sample.json").read_bytes())
    if [{k: v for k, v in r.items() if k != "question"} for r in rows] != manifest:
        raise ValueError("The sample differs from the frozen experiment")
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(rows, stream, ensure_ascii=False, separators=(",", ":"))
    print("150 question IDs matched, including 50 separate adversarial questions.")
