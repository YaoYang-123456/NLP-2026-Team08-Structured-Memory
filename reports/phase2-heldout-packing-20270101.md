# 前文保护在 100 道留出题上改变了哪些证据

采用 [1 月 1 日定版依赖](phase2-heldout-dependencies-20270101.md) 和统一的 4,096 token 证据预算。逐句选择方案在 93 道题上漏掉了所选句子依赖的前文。增加保护后，这 93 道题的模型输入都发生了变化，另外 7 道题保持不变。89 道题至少移出一条原有事件。

## 补了哪些前文，付出了什么代价

逐句方案共选中 1,126 个综合句，其中 384 句按定版规则需要前文，260 句至少缺一条直接前文。前文保护保留并补全了其中 **229 句（88.1%）**，另外 31 句没有进入最终证据。按同一道题内的句子 ID 计数，跨题重复选中同一句时分别计入。

若按“当前句 → 所需前句”逐条计算，260 句对应 **262 处缺口**。其中 231 处在保留当前句的同时补入前文，31 处随当前句退出。最终所选句子的直接缺口为零。这是按预设规则对打包完整性的检查，答题得失需要另看配对评分。

相比逐句选择，保护方案新增 333 个综合句、移出 69 个综合句，新增 13 条事件、移出 193 条事件。已加入的前文会参与后续冗余计算，因此新增的综合句也包括重新排序后选中的其他句子。

| 方案 | 证据组成 | 每题 token 范围 | 合计 token |
| --- | --- | ---: | ---: |
| M | 五条完整综合，再补事件 | 4,059–4,096 | 408,197 |
| N | 综合原句与事件共同选择 | 4,086–4,096 | 409,334 |
| A | 在 N 的基础上将所需前文与当前句成组选择 | 4,083–4,096 | 409,239 |
| S1 | 按原顺序保留 A 的事件，删除全部综合，不补位 | 2,806–3,835 | 340,812 |

M 在 100 题上均完整放入五条综合。S1 的 100 组事件均和对应 A 逐条相同。计数使用 `cl100k_base`，包含证据编号、类型、时间标题及分隔符。问题、系统指令与模型输出另计。

[逐题 CSV](artifacts/phase2-heldout-packing-20270101.csv) 的 `N_orphan_sentences` 和 `N_orphans_kept_in_A` 按句计数，`N_gaps`、`preserved_with_predecessor` 和 `removed_anchor` 按依赖计数。[汇总 JSON](artifacts/phase2-heldout-packing-20270101.json) 给出总和、非零题数、最小值、最大值及文件指纹。

## 从固定候选复算

沿用 [#98 冻结的候选和排序](phase2-d-heldout100-preflight-20261231.md)。本次核验从候选文件开始，原生库召回由 [#98 独立复核](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/98) 覆盖。打包只使用冻结的无标签题单、候选及依赖，不读取参考答案或评分。与 12 月 30 日暂定依赖相比，重建后 A 有 8 题输入变化，M、N 的输入文件与预检包逐字节一致。

本机使用 Python 3.12.16、nltk 3.9.2、tiktoken 0.12.0。准备组内预检 ZIP，把轻量复核包 `Team08-D-to-E-heldout-map-review-20261231.zip` 中的 `native-sentence-index.jsonl` 放在同一目录，令 `INPUT` 指向该目录。分词器缓存按[统一回答入口说明](../docs/qa-integration.md)准备。输出目录需为新目录。

```sh
python scripts/replay_heldout_packing.py \
  --preflight "$INPUT/Team08-D-to-B-heldout100-preflight-20261231.zip" \
  --sentence-index "$INPUT/native-sentence-index.jsonl" \
  --tokenizer-cache data/tokenizer-cache \
  --out output/heldout-packing-20270101
```

[复算脚本](../scripts/replay_heldout_packing.py) 校验原句及父综合来源，调用原有的[依赖投影](../scripts/export_phase2_c_dependencies.py)、[混合排序和对照组选择](../src/hybrid_retrieval.py)、[成组打包与配对删除](../src/context_packing.py)。它对照预检记录逐步核验 M、N，最后核对定版投影、A 与 S1 的完整选择记录及四份输入的 SHA-256。输出的 `controls/M.inputs.jsonl`、`controls/N.inputs.jsonl`、`A.inputs.jsonl`、`S1.inputs.jsonl` 仅在组内保存。

本机复算的完整排序指纹有 99 题直接相同。按冻结题序从 1 计数，第 55 题有 73 个 BM25 原始分值存在末位差异，最大绝对差为 `2.22e-16`。词法和向量名次、融合分、候选间相似度均一致。直接使用本机分值复跑时，四组的每一步取舍及最终输入均一致。记录中保留预检包的排序指纹以便关联同一份候选。
