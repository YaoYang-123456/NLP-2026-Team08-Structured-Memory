"""Question-paired contrasts with dialogue-level sensitivity and real input accounting."""

import csv
import itertools
from collections import Counter
from pathlib import Path
from statistics import mean

root = Path(__file__).resolve().parent
dest = root


def data(name):
    with (root / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (dest / name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


by_group = {}
for r in data("old-per-question.csv"):
    if r["round"] == "dev":
        continue
    key = r["sample_id"], r["qa_index"]
    g = by_group.setdefault((r["arm"], r["round"]), {})
    assert key not in g
    g[key] = r
base = "base4096"
comp = [
    ("guide-event2048", base),
    ("guide-event2048", "guide-base4096"),
    ("guide-base4096", base),
    ("guide-event2048", "event2048"),
    ("guide-linked4096", "guide-base4096"),
    ("guide-event2048", "guide-two2048"),
    ("event2048", base),
    ("calendar4096", base),
    ("guide-calendar4096", base),
    ("guide-direct4096", "guide-base4096"),
]
summary = []
splits = []
for x, y in comp:
    diffs = {}
    inputs = Counter()
    for rep in ("held", "repeat"):
        a, b = (by_group[z, rep] for z in (x, y))
        assert len(a) == 100 and a.keys() == b.keys()
        for q in a:
            assert all(t[q]["correct"] in ("True", "False") for t in (a, b))
            diffs.setdefault(q, []).append(
                int(a[q]["correct"] == "True") - int(b[q]["correct"] == "True")
            )
            for k, g in [(x, a), (y, b)]:
                inputs[k] += int(g[q]["prompt_tokens"])
    chat = Counter()
    for q, ds in diffs.items():
        chat[q[0]] += mean(ds)
    assert len(chat) == 7
    total = sum(chat.values())
    for cid, s in sorted(chat.items()):
        n = sum(1 for q in diffs if q[0] == cid)
        splits.append(
            {
                "first": x,
                "second": y,
                "conversation": cid,
                "n": n,
                "delta_correct": s,
                "delta_pp_omit": round(100 * (total - s) / (100 - n), 3),
            }
        )
    # Enumerate all seven-conversation sign flips for a descriptive two-sided sensitivity check.
    signs = itertools.product((-1, 1), repeat=len(chat))
    ge = sum(abs(sum(v * b for v, b in zip(chat.values(), sign))) >= abs(total) for sign in signs)
    groups = [r["delta_pp_omit"] for r in splits[-7:]]
    summary.append(
        {
            "first": x,
            "second": y,
            "delta_pp": total,
            "stable_win": sum(ds == [1, 1] for ds in diffs.values()),
            "stable_loss": sum(ds == [-1, -1] for ds in diffs.values()),
            "unstable": sum(ds[0] != ds[1] for ds in diffs.values()),
            "positive_chats": sum(v > 0 for v in chat.values()),
            "negative_chats": sum(v < 0 for v in chat.values()),
            "omit_min": min(groups),
            "omit_max": max(groups),
            "tail": ge,
            "permutations": 128,
            "sign_flip_p": ge / 128,
            "actual_input_saved_pct": round(100 * (1 - inputs[x] / inputs[y]), 3),
        }
    )
save("paired-sensitivity.csv", summary)
save("by-chat.csv", splits)
