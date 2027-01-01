"""Generate event-only requests locally. Only SHA-256 digests leave the worker."""

import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from event_reader import EventReader

ARMS = [("alone2048", 2048, False), ("guide-alone2048", 2048, True), ("guide-alone4096", 4096, True)]


def initialize(bank, cache):
    global events, reader
    events = json.loads(bank.read_bytes())
    reader = EventReader(cache)


def generate(row):
    sid, index, text, vector = row
    ranked = reader.rank_events(events[sid], text, vector)
    result = {"sample_id": sid, "qa_index": index}
    for arm, budget, guided in ARMS:
        messages = reader.messages(ranked, text, budget, guided)
        payload = json.dumps(messages, sort_keys=True).encode()
        result[arm] = hashlib.sha256(payload).hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="events.json, questions.json and q.npy")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    questions = json.loads((args.data / "questions.json").read_bytes())
    # The archived matrix appends the old 100 queries after the 150 new ones.
    vectors = np.load(args.data / "q.npy", allow_pickle=False)[: len(questions)]
    rows = [
        (q["sample_id"], q["qa_index"], q["question"], v.tolist())
        for q, v in zip(questions, vectors, strict=True)
    ]
    checks = json.loads((ROOT / "reports/course/results/requests.json").read_bytes())
    if [(r[0], r[1]) for r in rows] != [(r["sample_id"], r["qa_index"]) for r in checks]:
        raise ValueError("Expected the frozen question order")
    with ProcessPoolExecutor(
        args.workers, initializer=initialize, initargs=(args.data / "events.json", args.cache)
    ) as pool:
        for found, expected in zip(pool.map(generate, rows), checks, strict=True):
            if found != expected:
                raise ValueError(f"Request mismatch at {found['sample_id']} / {found['qa_index']}")
    print(f"{len(rows) * len(ARMS)} requests matched. No API calls.")


if __name__ == "__main__":
    main()
