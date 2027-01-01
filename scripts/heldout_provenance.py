"""Compare official message references to packed source IDs, without judging semantics."""

import argparse
import csv
import json
from pathlib import Path
import re

from prepare_locomo import ROOT, sha256
from run_qa import load_inputs


def sources(row):
    """A synthesis inherits the entire parent's IDs, even when only one sentence survives."""
    events, parents = set(), set()
    for context in row["contexts"]:
        kind = context["kind"]
        if kind not in ("event", "synthesis"):
            raise ValueError(f"Unexpected evidence type: {kind}")
        for source in context["source_ids"]:
            sample, _, local = source.partition("/")
            if sample != row["sample_id"]:
                raise ValueError(f"Cross-conversation source: {source}")
            if re.fullmatch(r"D\d+:\d+", local):
                (events if kind == "event" else parents).add(source)
            elif not local.startswith(("event/", "synthesis/")):
                raise ValueError(f"Malformed message reference: {source}")
    return events, parents


def compare(key, label, catalog, inputs):
    refs = [key["sample_id"] + "/" + ref for field in label["evidence"] for ref in field.split()]
    valid = [ref for ref in refs if ref in catalog]
    # Each official occurrence counts once, even when many selected blocks cite it.
    hits = {}
    for variant, row in inputs.items():
        events, parents = sources(row)
        if not (events | parents) <= catalog:
            raise ValueError(f"Unknown packed message for {variant} {key}")
        hits[variant] = {
            scope: {i for i, ref in enumerate(valid) if ref in selected}
            for scope, selected in (("event", events), ("combined", events | parents))
        }
    for variant, scopes in hits.items():
        result = {**key, "variant": variant, "references": len(refs), "locatable": len(valid)}
        for scope, matched in scopes.items():
            baseline = hits["N"][scope]
            result[scope + "_hits"] = len(matched)
            result[scope + "_lost_vs_N"] = len(baseline - matched)
            result[scope + "_added_vs_N"] = len(matched - baseline)
        yield result


def analyze(freeze, packed):
    manifest = json.loads((ROOT / "configs/locomo-phase2-heldout.json").read_bytes())

    def frozen(name):
        data = (freeze / name).read_bytes()
        if sha256(data) != manifest["output_sha256"][name]:
            raise ValueError(f"Unexpected frozen file: {name}")
        return json.loads(data)

    labels = frozen("scoring/heldout.labels.json")
    conversations = frozen("model/heldout.conversations.json")
    catalog = {row["sample_id"] + "/" + turn["dia_id"]
               for row in conversations for k, session in row["conversation"].items()
               if re.fullmatch(r"session_\d+", k) for turn in session}
    packing = json.loads((ROOT / "reports/artifacts/phase2-heldout-packing-20270101.json").read_bytes())
    groups = {}
    for variant in ("M", "N", "A", "S1"):
        folder = packed / "controls" if variant in ("M", "N") else packed
        path = folder / f"{variant}.inputs.jsonl"
        if sha256(path.read_bytes()) != packing["hashes"][variant]:
            raise ValueError(f"Unexpected packed input: {variant}")
        groups[variant] = load_inputs(path)
    for key, label, *rows in zip(manifest["questions"], labels, *groups.values(), strict=True):
        inputs = dict(zip(groups, rows, strict=True))
        if any(row[k] != value for row in [label, *rows] for k, value in key.items()):
            raise ValueError(f"Unexpected key, order or category at {key}")
        events = [("event", c["source_ids"]) for c in inputs["A"]["contexts"] if c["kind"] == "event"]
        if events != [(c["kind"], c["source_ids"]) for c in inputs["S1"]["contexts"]]:
            raise ValueError(f"S1 must retain exactly A's event sources at {key}")
        yield from compare(key, label, catalog, inputs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--packed", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = list(analyze(args.freeze, args.packed))
    with args.out.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
