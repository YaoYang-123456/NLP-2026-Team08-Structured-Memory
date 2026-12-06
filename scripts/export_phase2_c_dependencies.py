"""Project the Phase 2 C development map onto an unchanged D candidate bundle."""

import argparse
import hashlib
import json
from pathlib import Path


def text_sha256(parent_text, sentences):
    text = json.dumps([parent_text, *sentences], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_map(spec):
    if spec["position_base"] != 0 or spec["status"] not in {"provisional", "reviewed"}:
        raise ValueError("Expected a zero-based map with provisional or reviewed status")
    if not spec["version"].strip() or not spec["parents"]:
        raise ValueError("Expected a named, nonempty development map")
    for parent_id, record in spec["parents"].items():
        positions = record["dependencies"]
        if not isinstance(positions, list) or not positions:
            raise ValueError(f"Missing sentence positions for {parent_id}")
        for position, targets in enumerate(positions):
            if (
                not isinstance(targets, list)
                or any(type(target) is not int or not 0 <= target < position for target in targets)
                or len(targets) != len(set(targets))
            ):
                raise ValueError(f"Invalid predecessors for {parent_id}/sentence/{position}")


def project_row(row, records):
    parents = {parent["id"]: parent for parent in row["parents"]}
    if len(parents) != len(row["parents"]) or not parents:
        raise ValueError("Expected unique parent syntheses in the candidate row")
    sentences = {parent_id: {} for parent_id in parents}
    unit_ids = set()
    for unit in row["units"]:
        uid = unit["id"]
        if uid in unit_ids:
            raise ValueError(f"Duplicate candidate {uid}")
        unit_ids.add(uid)
        if unit["kind"] != "synthesis_sentence":
            continue
        parent_id, position = unit["parent"], unit["position"]
        if (
            parent_id not in parents
            or type(position) is not int
            or uid != f"{parent_id}/sentence/{position}"
            or unit["source_ids"] != parents[parent_id]["source_ids"]
        ):
            raise ValueError(f"Invalid sentence identity or source for {uid}")
        sentences[parent_id][position] = unit["text"]

    dependencies = {}
    for parent_id, parent in parents.items():
        if parent_id not in records:
            raise ValueError(f"Parent outside the C development map: {parent_id}")
        record = records[parent_id]
        positions = record["dependencies"]
        texts = sentences[parent_id]
        if set(texts) != set(range(len(positions))):
            raise ValueError(f"Missing or extra sentence positions for {parent_id}")
        if text_sha256(parent["text"], [texts[i] for i in range(len(positions))]) != record["text_sha256"]:
            raise ValueError(f"Parent text, time header or sentence text changed for {parent_id}")
        for position, targets in enumerate(positions):
            dependencies[f"{parent_id}/sentence/{position}"] = [
                f"{parent_id}/sentence/{target}" for target in targets
            ]
    return {"sample_id": row["sample_id"], "qa_index": row["qa_index"], "dependencies": dependencies}


def export(spec_path, bundle_path, out_path):
    spec = json.loads(spec_path.read_bytes())
    validate_map(spec)
    bundle = bundle_path.read_bytes()
    rows = []
    keys = set()
    for line in bundle.splitlines():
        row = project_row(json.loads(line), spec["parents"])
        key = row["sample_id"], row["qa_index"]
        if key in keys:
            raise ValueError(f"Duplicate question key: {key}")
        keys.add(key)
        rows.append(row)
    if not rows:
        raise ValueError("Candidate bundle is empty")
    result = {
        "version": spec["version"],
        "status": spec["status"],
        "bundle_sha256": hashlib.sha256(bundle).hexdigest(),
        "rows": rows,
    }
    with out_path.open("x", encoding="utf-8", newline="\n") as output:
        output.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, required=True, dest="spec")
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    export(args.spec, args.bundle, args.out)
