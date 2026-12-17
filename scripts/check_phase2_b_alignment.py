"""Compare a local development bundle and D's packing traces with B's frozen fingerprints."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from flat_rag import json_hash


def read(path):
    return json.loads(path.read_bytes())


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def key(row):
    return row["sample_id"], row["qa_index"]


def unit_hashes(row):
    # Keep the original order so a change in ordering can be diagnosed separately.
    units = row["units"]
    result = {
        "parents_sha256": json_hash(row["parents"]),
        "query_vector_sha256": json_hash(row["query_vector"]),
        "candidate_sha256": json_hash(units),
        "unit_ids_sha256": json_hash([u["id"] for u in units]),
        "unit_metadata_sha256": json_hash([
            {k: v for k, v in u.items() if k != "vector"} for u in units
        ]),
    }
    for kind, field in (("event", "event_vectors_sha256"),
                        ("synthesis_sentence", "sentence_vectors_sha256")):
        result[field] = json_hash([[u["id"], u["vector"]] for u in units if u["kind"] == kind])
    return result


def check(bundle, selection, questions, qa_config, reference):
    expected = read(reference)
    targets = expected["per_question"]
    if len(targets) != 30 or len({key(t) for t in targets}) != 30:
        raise ValueError("Expected 30 unique development keys in the B reference")

    controls = selection / "controls"
    files = {"bundle": bundle, "questions": questions, "qa_config": qa_config,
             "M_inputs": controls / "M.inputs.jsonl", "N_inputs": controls / "N.inputs.jsonl"}
    hashes = {name: sha256(path) for name, path in files.items()}
    differences = [name for name, value in hashes.items() if value != expected["B_file_sha256"][name]]
    manifest = read(selection / "manifest.json")
    control_manifest = read(controls / "manifest.json")
    for name, meta in (("A", manifest), ("controls", control_manifest)):
        if meta["bundle_sha256"] != hashes["bundle"]:
            differences.append(f"{name} bundle binding")
        if meta["ranking"] != expected["B_ranking_parameters"] or meta["budget"] != 4096:
            differences.append(f"{name} ranking or budget")
    if manifest["questions_sha256"] != hashes["questions"]:
        differences.append("A question binding")
    if sha256(controls / "bundles.jsonl") != hashes["bundle"]:
        differences.append("controls bundle snapshot")

    a_trace = read(selection / "trace.json")
    mn_trace = read(controls / "trace.json")
    rows = []
    matches = 0
    with bundle.open("rb") as stream:
        for raw, a, mn, target in zip(stream, a_trace, mn_trace, targets, strict=True):
            row = json.loads(raw)
            if not key(row) == key(a) == key(mn) == key(target):
                raise ValueError(f"Bundle or trace key order differs at {key(target)}")
            observed = unit_hashes(row)
            mismatches = [k for k, value in observed.items() if value != target[k]]
            if mn["candidate_sha256"] != observed["candidate_sha256"]:
                mismatches.append("controls candidate binding")
            if a["common_ranking_sha256"] == mn["common_ranking_sha256"] == target["common_ranking_sha256"]:
                matches += 1
            else:
                mismatches.append("common_ranking_sha256")
            if mismatches:
                rows.append({"key": key(row), "different": mismatches})

    return {
        "comparison": "B and local D common inputs and recorded rankings only",
        "bundle_sha256": hashes["bundle"],
        "file_or_config_differences": differences,
        "matching_rankings": matches,
        "row_differences": rows,
        "dependency_version": manifest["dependency_version"],
        "dependency_status": manifest["dependency_status"],
        "aligned": not differences and not rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--selection", type=Path, required=True,
                        help="D output with manifest.json, trace.json and controls/")
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--qa-config", type=Path, default=ROOT / "configs/qa-phase2.json")
    parser.add_argument("--reference", type=Path, default=ROOT / "reports/phase2-b-preflight-20261215.json")
    args = parser.parse_args()
    result = check(args.bundle, args.selection, args.questions, args.qa_config, args.reference)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["aligned"] else 1


if __name__ == "__main__":
    sys.exit(main())
