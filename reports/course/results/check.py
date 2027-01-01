"""Recompute new tables with the Python standard library. No API, questions or labels required."""

import csv
import json
from collections import Counter
from pathlib import Path

d = Path(__file__).resolve().parent


def load(name):
    with open(d / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, data):
    with open(d / name, "w", encoding="utf-8-sig", newline="") as f:
        c = csv.DictWriter(f, list(data[0]), lineterminator="\n")
        c.writeheader()
        c.writerows(data)


def istrue(s):
    assert s in ("True", "False")
    return int(s == "True")


key = lambda r: (r["sample_id"], int(r["qa_index"]))
qs = {key(q): q["category"] for q in json.loads((d / "sample.json").read_text())}
assert Counter(qs.values()) == {1: 25, 2: 25, 3: 25, 4: 25, 5: 50} and len({k[0] for k in qs}) == 7
rows = load("fresh.csv")
arms = list(dict.fromkeys(r["arm"] for r in rows))
assert len(arms) == 7 and len(rows) == 1050
acc = {}
decline = {}
stats = {}
summary = []
for arm in arms:
    allrows = [r for r in rows if r["arm"] == arm]
    assert len(allrows) == 150 and {key(r): int(r["category"]) for r in allrows} == qs
    positives = [r for r in allrows if r["category"] != "5"]
    negatives = [r for r in allrows if r["category"] == "5"]
    acc[arm] = {key(r): istrue(r["correct"]) for r in positives}
    assert all(r["correct"] == "" for r in negatives)
    decline[arm] = {key(r): istrue(r["abstained"]) for r in negatives}
    sums = {
        k: sum(int(r[k]) for r in positives)
        for k in ("events", "event_hits", "valid_sources", "proxy", "prompt_tokens", "output_tokens")
    }
    assert sums["valid_sources"] == 194 and all(int(r["proxy"]) <= int(arm[-4:]) for r in allrows)
    grouped = {f"type{t}": sum(v for k, v in acc[arm].items() if qs[k] == t) for t in range(1, 5)}
    # Construction figures from the phase-two 7-conversation cost table. This is a counterfactual standalone deployment.
    full = "base" in arm
    total_in = 944439 + 599862 * full + sums["prompt_tokens"]
    total_out = 265763 + 81688 * full + sums["output_tokens"]
    stats[arm] = dict(
        arm=arm,
        correct=sum(acc[arm].values()),
        **grouped,
        abstained=sum(istrue(r["abstained"]) for r in positives),
        adversarial_abstained=sum(decline[arm].values()),
        **sums,
        build_and_read_input=total_in,
        build_and_read_output=total_out,
    )
    summary.append(stats[arm])
write("summary.csv", summary)
contrasts = []
chat = []
for a, b in [
    ("guide-alone2048", "guide-base4096"),
    ("guide-alone2048", "base4096"),
    ("guide-base4096", "base4096"),
    ("guide-alone2048", "alone2048"),
    ("alone2048", "base4096"),
    ("guide-alone4096", "guide-base4096"),
    ("guide-alone4096", "guide-alone2048"),
    ("guide-line2048", "guide-alone2048"),
    ("check-alone2048", "guide-alone2048"),
    ("check-alone2048", "base4096"),
    ("check-alone2048", "guide-base4096"),
    ("guide-line2048", "guide-base4096"),
]:

    def pct(k, a=a, b=b):
        return round((1 - stats[a][k] / stats[b][k]) * 100, 3)

    delta = {k: acc[a][k] - acc[b][k] for k in acc[a]}
    w = sum(v == 1 for v in delta.values())
    l = sum(v == -1 for v in delta.values())
    by = Counter()
    for k, v in delta.items():
        by[k[0]] += v
    assert len(by) == 7
    drops = []
    for sid, s in sorted(by.items()):
        n = sum(k[0] == sid for k in delta)
        drops.append(100 * (w - l - s) / (100 - n))
        chat.append(
            {
                "first": a,
                "second": b,
                "conversation": sid,
                "n": n,
                "delta": s,
                "omit_pp": round(drops[-1], 3),
            }
        )
    contrasts.append(
        {
            "first": a,
            "second": b,
            "wins": w,
            "losses": l,
            "ties": 100 - w - l,
            "delta": w - l,
            "adversarial_abstain_delta": sum(decline[a].values()) - sum(decline[b].values()),
            "positive_chats": sum(v > 0 for v in by.values()),
            "negative_chats": sum(v < 0 for v in by.values()),
            "min_omit": round(min(drops), 3),
            "max_omit": round(max(drops), 3),
            "saved_input_pct": pct("prompt_tokens"),
            "saved_build_and_read_input_pct": pct("build_and_read_input"),
            "saved_build_and_read_output_pct": pct("build_and_read_output"),
        }
    )
write("contrasts.csv", contrasts)
write("by-chat-new.csv", chat)
print("Verified", len(rows), "rows,", len(contrasts), "paired comparisons")
prefix = []
for arm in arms + ["on-demand"]:
    short = {key(r): r for r in rows if r["arm"] == ("guide-alone2048" if arm == "on-demand" else arm)}
    wide = {key(r): r for r in rows if r["arm"] == "guide-alone4096"}
    for adv in [False, True]:
        selected = []
        calls = []
        for k, r in short.items():
            if (qs[k] == 5) != adv:
                continue
            calls.append(r)
            if arm == "on-demand" and istrue(r["idk_prefix"]):
                r = wide[k]
                calls.append(r)
            selected.append(r)

        def total(a, b):
            return sum(int(t[b]) for t in a)

        prefix.append(
            {
                "arm": arm,
                "group": "adversarial" if adv else "regular",
                "n": len(selected),
                "calls": len(calls),
                "correct": "" if adv else sum(istrue(r["correct"]) for r in selected),
                "strict": sum(istrue(r["abstained"]) for r in selected),
                "prefix": sum(istrue(r["idk_prefix"]) for r in selected),
                "input": total(calls, "prompt_tokens"),
                "output": total(calls, "output_tokens"),
            }
        )
write("extension.csv", prefix)
