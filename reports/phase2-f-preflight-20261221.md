# 30 题开发集的回答输入核对

2026-12-21 · [F / #75](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/issues/75) · 代码 `e4eb054` · [C 的暂定映射](phase2-c-e-handoff-20261206.md) `phase2-c-development-20261206`

**前文保护改变了 15/30 题的模型输入。** 这 15 题正好涵盖普通逐句方案的全部前文缺口。按现有标注，补前文前后命中的支持项完全相同。以下为离线核对，正式回答和裁判尚待运行。

## 90 份请求是否符合预算

| 方案 | 题数 | 每题证据 token 范围 | 证据 token 合计 | 消息正文 token 合计 | 请求重建通过 |
| --- | ---: | ---: | ---: | ---: | ---: |
| M 固定五条完整综合 | 30 | 4,058–4,096 | 122,475 | 126,356 | 30/30 |
| N 综合逐句与事件联合选择 | 30 | 4,085–4,096 | 122,766 | 126,647 | 30/30 |
| A 逐句选择并保护前文 | 30 | 4,081–4,096 | 122,734 | 126,615 | 30/30 |

两列合计都用 `cl100k_base` 计数。消息正文为分别编码每条 `messages[].content` 后求和，含系统指令、证据、提示词和题干。实际计费以服务端用量为准。

## 15 题具体换了什么

按题配对比较完整的 `request` 对象，M 与 N、M 与 A 均为 30 题不同。N 与 A 有 15 题相同，另外 15 题发生以下变化。计数按题累加，同一来源出现在不同题中分别计数。

| 从 N 换成 A | 新选入 | 原来选中、这次未选 |
| --- | ---: | ---: |
| 综合原句 | 30 | 11 |
| 原始事件 | 4 | 17 |

- N 中有 21 处“选中当前句、缺少直接前句”的情况，涉及 19 条不同的依赖。A 在这 21 处全部保留了当前句并补入所需前文。A 最终选中的所有句子都满足映射要求。
- 30 个新增原句中，21 个补直接前文，3 个补更早的间接前文，另 6 个来自重新选择。13 题至少少了一条 N 原有的事件。正式分析须同时看补入和移出的信息。
- 供 C/E 复核时定位，19 条不同的直接依赖中有 16 条为原规则保留项，3 条来自[新增依赖列表](artifacts/phase2-c-development-dependencies-20261206.json) `added_edges` 的第 5、15、17 项（列表从 1 数，原句位置从 0 数）。分别对应父综合 `conv-42/09b634fd…` 的 6 → 5、`conv-42/e8bef209…` 的 6 → 5 和 `conv-41/a84aabc2…` 的 3 → 0。这里仅定位样例，依赖是否必要仍由 C/E 复核。

## 现有支持标注能解释多少

| 范围 | M | N | A |
| --- | ---: | ---: | ---: |
| 答案支持，25 题共 44 项 | 42/44 | 43/44 | 43/44 |
| 仅核对上下文，5 题共 7 项 | 7/7 | 7/7 | 7/7 |
| 本题标注全部命中的题数 | 29/30 | 29/30 | 29/30 |

N 相对 M 多命中 1 项答案支持，没有丢失项，但这道题仍缺另一项。A 相对 N 的新增和丢失都为 0。**请求发生变化的 15 题在 N 中已经命中各自的全部标注**，其中 11 题检查答案支持，4 题只检查上下文。当前覆盖指标已无法在这 15 题上体现进一步增益，后续要看同题回答与判分。

先固定三份输入，再在本地按[评价脚本](../scripts/evaluate_phase2.py)的 `_support_for` 计算覆盖。一个支持项只要有一种备选证据组合完全命中即可，每个片段都要在指定来源的文本里找到原引文。用题键和支持项名称比较得失。使用 [11 月 3 日冻结的 51 项](phase2-coverage-pilot-20261103.md)，文件 SHA-256 为 `1ceadec567212eaf9b8b97655ccffb6f3fbaa0e28b1cca4b60df6672545047d0`。E 复核标注或 C/E 定版依赖后，需按实际版本重算。

## 复核边界与复跑方法

1. 对照 [B 的记录](phase2-b-preflight-20261215.json)与 [D 接收共享候选后的记录](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/blob/4d17381ceffe2f688a8300bee4a315ba08b5079e/reports/phase2-d-shared-bundle-20261217.json)。双方登记的候选哈希、题序、30 个共同排序指纹及 M/N 输入哈希全部一致。
2. F 独立从[原生记忆](artifacts/phase2-native-memory-20261123.zip)和冻结开发题单重建候选，依次运行 `prepare_d_candidates.py`、`export_phase2_c_dependencies.py` 和 `run_context_packing.py`。本机候选哈希以 `2c1841e906cb` 开头，[B 的比对工具](../scripts/check_phase2_b_alignment.py)判定未对齐。30 题的问题向量、综合句向量和排序指纹均与 B 不同，候选 ID、元数据和事件向量一致。正式运行仍用 B/D 共享的 `93e8fee1e30a…` 候选。
3. F 独立打包的三个 `*.inputs.jsonl` 文件 SHA-256 均与 D 登记值一致。三组分别用 [`run_qa.py`](../scripts/run_qa.py) 的 `--mock --method S2`、对应 `--variant` 和 [统一配置](../configs/qa-phase2.json) 重建，用 [`verify_qa_run.py`](../scripts/verify_qa_run.py) 逐组核验。正式评分入口按预期拒绝模拟结果。

| 文件 | SHA-256 |
| --- | --- |
| `controls/M.inputs.jsonl` | `5a83fdfed02502c5c8463731a4d83580914585c211b0f41f266f7294a1471fbb` |
| `controls/N.inputs.jsonl` | `202e60eb8b31dc250777451b069ce4c26be4e743bd9af17b4683df2c80276ac1` |
| `A.inputs.jsonl` | `26cfa10141299b785f7ca0c14889c430c360997084c1d0104bab21081fcf55c3` |

<details>
<summary>复算请求变化、直接依赖缺口和证据增减（无需题目答案）</summary>

先核验 N、A 两份运行目录。将以下代码另存为 `compare.py`，执行 `python compare.py 打包输出目录 N运行目录 A运行目录`。打包输出目录应同时包含 `trace.json` 和 `controls/trace.json`。`both` 表示输入有变化且 N 存在前文缺口的题数。

```python
import json
import sys
from collections import Counter
from pathlib import Path

sel, n_run, a_run = map(Path, sys.argv[1:])

def indexed(rows):
    data = {(r["sample_id"], r["qa_index"]): r for r in rows}
    if len(data) != len(rows):
        raise ValueError("Duplicate question key")
    return data

def requests(run):
    lines = (run / "requests.jsonl").read_bytes().splitlines()
    return indexed([json.loads(line) for line in lines])

n, a = requests(n_run), requests(a_run)
tn = indexed(json.loads((sel / "controls/trace.json").read_bytes()))
ta = indexed(json.loads((sel / "trace.json").read_bytes()))
assert n.keys() == a.keys() == tn.keys() == ta.keys() and len(n) == 30
counts = Counter()
for key in n:
    x, y = tn[key]["variants"]["N"], ta[key]["variants"]["A"]
    for trace, request in [(x, n[key]), (y, a[key])]:
        assert trace["evidence"] == request["evidence"]
    before, after = set(x["selected_ids"]), set(y["selected_ids"])
    deps = ta[key]["dependencies"]
    gaps = [(i, j) for i in before for j in deps.get(i, []) if j not in before]
    changed = n[key]["request"] != a[key]["request"]
    counts["changed"] += changed
    counts["gap_questions"] += bool(gaps)
    counts["both"] += bool(gaps) and changed
    counts["gaps"] += len(gaps)
    counts["retained_with_context"] += sum(i in after and j in after for i, j in gaps)
    counts["remaining"] += sum(j not in after for i in after for j in deps.get(i, []))
    kinds = {u["id"]: u["kind"] for u in tn[key]["units"]}
    for action, delta in [("added", after - before), ("removed", before - after)]:
        counts.update((action, kinds[i]) for i in delta)
print(counts)
```

</details>
