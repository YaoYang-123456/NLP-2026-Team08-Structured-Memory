# D：接入 C 新版依赖的开发集复核

2026-12-06 · [D 任务 #73](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/issues/73)

D 的 [#80](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/80) 已获 B 批准并合入 main（`dca1d1e`）。C 的 [#83](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/83) 也已完成 D 接收审核；同步主分支时只解决交接包 README 冲突，C 的代码与数据原字节保留，合并提交为 `5cb5f65`。

本轮在主分支接入 `phase2-c-development-20261206`，完成固定 1/5/30 题离线选择和请求重建。映射仍是 `provisional`，依赖必要性由 E 接续复核；答案准确率待真实问答及评分。

## 接入范围

- C 映射覆盖 91 个父综合、1,144 个原句、161 条前文边，四项来源指纹与归档一致。
- 用原 complete-handoff 复建 C 首样，JSON 字节一致。新版统一用 0 起始句位，按父全文、时间标题和原句哈希绑定。
- 固定 1/5/30 题投影均通过 D 的依赖校验，重复导出一致。缺句、句文变化、标题变化、来源不匹配及自环五类输入均拒绝。
- B/F/D 集成的 67 项测试通过；4 条新单题请求和旧版 210 条记录也在主分支核验通过，详见[集成记录](phase2-d-main-integration-20261206.md)。

## 同候选、同排序的 30 题

M 固定五条完整综合后选择事件；N 联合选择事件和综合原句；A 使用同一排序并补齐依赖；S1 从 A 删除综合块，保留事件顺序且不补预算。

候选文件、原生向量、排序参数和提示词保持原字节，只有独立依赖文件换成 C 的新版。30 题的 M/N 输入与 11 月版本逐字节一致，A 有 21 题变化。A 与 N 在 15 题的上下文不同。

| 方法 | 最小证据 token | 最大 | 平均 | 总计 |
| --- | ---: | ---: | ---: | ---: |
| M | 4,058 | 4,096 | 4,082.50 | 122,475 |
| N | 4,085 | 4,096 | 4,092.20 | 122,766 |
| A | 4,081 | 4,096 | 4,091.13 | 122,734 |
| A 配对 S1 | 3,150 | 3,933 | 3,586.30 | 107,589 |

四组共 144 条 mock 请求全部通过 F 原版重建。每题 S1 均等于 A 的事件列表，原文和顺序一致。按 C 声明的依赖，N 在 15 题有 21 条直接边缺口，A 为 0；这是结构满足情况，哪些依赖对答案有帮助仍需评价。

这些是 `cl100k_base` 证据代理计数，不是服务商 usage。11 月的 2,048 结果仍对应旧依赖，本轮先验证新版主预算。

## 读取与复跑

[无标签单题包](artifacts/phase2-d-c-contract-20261206.zip)为 1,274,678 字节，SHA-256 为 `845ba1655fdee0cf0204674c003208a75dbdd64343efa8476179e109c1129b47`。成员指纹和聚合结果见[机器清单](phase2-d-c-integration-20261206.json)。包内包含新版映射、投影依赖、共同候选、四组输入和 trace；完整 30 题缓存留在本地 `output/phase2-d-c-integration-20261206/`。

候选文件的 `scope` 保留原诊断说明；本轮实际依赖版本以独立 `dependencies.json` 和 manifest 为准。复跑使用新输出目录：

```powershell
python scripts/export_phase2_c_dependencies.py `
  --map reports/artifacts/phase2-c-development-dependencies-20261206.json `
  --bundle output/phase2-d-native-20261123/candidates30/bundle.jsonl `
  --out output/phase2-d-c-dependencies-new.json
python scripts/run_context_packing.py `
  --bundle output/phase2-d-native-20261123/candidates30/bundle.jsonl `
  --questions data/locomo/development.inputs.json `
  --dependencies output/phase2-d-c-dependencies-new.json `
  --tokenizer-cache tmp/phase2-tokenizer --out output/phase2-d-c-selection-new
```

[新版调用准备清单](phase2-d-call-plan-20261206.json)已绑定本次 A/S1 输入和 C 映射指纹：A 的 30 次回答、额外 S1 的 30 次分别列出。本轮仅运行离线选择与 mock。

12 月 9 日更新：#82 数据准备和 #84 评分入口已合入并完成离线接入检查，见[评分集成记录](phase2-d-e-integration-20261209.md)及[当前调用准备清单](phase2-d-call-plan-20261209.json)。真实回答仍待 E 定版依赖和 F 登记额度。
