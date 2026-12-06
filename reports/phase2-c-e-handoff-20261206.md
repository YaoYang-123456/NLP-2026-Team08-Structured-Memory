# 阶段二 C → E 前文依赖交接

C 侧交付开发集依赖映射 `phase2-c-development-20261206`。它覆盖 **91 条原生综合、1,144 个原句**，共 **161 条前文边**。原 315 条候选中保留 136 条、删除 172 条、改连 7 条，另补 18 条，其中 2 条来自上轮已记录的漏连。映射当前为 `provisional`，请 E 复核后定版。 [开发集映射](artifacts/phase2-c-development-dependencies-20261206.json) · [原 315 条判定](artifacts/phase2-c-dependency-review-20261124.json) · [任务 #72](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/issues/72)

## 判定口径

把当前句和实际呈现的父级时间标题一起读，暂时拿掉候选前句。如果读者会失去人物、对象、具体事件、时间参照或否定与条件的范围，就补上能恢复这项信息的最少几句完整原文。找到更明确的先行句时改连。上下文有多个合理指向时，回看同一条综合，仍有歧义的案例交给 E 裁定。核对过程中使用综合文本和来源，评分标签留给后续评价。

相对时间以句子的叙述视角为准。父级标题已明确给出同一个会话日期时，保留标题和原相对表达即可。日期指向另一件具体事件时，带上提供事件日期的原句。保留原文的否定和条件。句首与句中指代用同一标准，泛指过渡语只有在承载必要事实时才加边。

| 先看哪类 | 如何核对 |
| --- | --- |
| 人物与否定 | 旧边 #62 保留 `6 → 5`。说尚未联系学校的是 **Jolene**，第 5 句交代她考虑和学校合办工作坊。11 月 24 日报告中的人名笔误以这里为准。旧边 #72 保留 `3 → 2`，用前句明确分享照片的是 Deborah。 |
| 时间与句中指代 | 旧边 #74 删除 `12 → 0`，渲染标题已经给出 1 月 27 日，人物边 `12 → 11` 仍保留。旧边 #162 保留 `3 → 0`，比赛是 7 月 8 日，会话是在 7 月 10 日。另补 `do it again` 指向游戏聚会的边，标题仍负责提供时间。 |
| 过度扩展与改连 | 旧边 #67 删除 `9 → 8`，海滩瑜伽对后句的长期支持概述没有补充。旧边 #146 改成 `12 → 0`，“This milestone” 指 Joanna 开始拍电影。 |
| 条件与漏连 | `if he tries it` 连到刚分享的蓝莓椰奶甜点。`as long as he supports her` 连到 Nate 明确表达支持的句子。其余补边及定位见映射的 `added_edges`。 |

## E 接手时怎么用

1. 从 [D 的核对包](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/blob/11879a0f6c4718f2ed51da8e13bc8eb73b10800b/reports/artifacts/phase2-d-native-contract-20261123.zip) 解出 `dependency-review.json`。按 `parent_id` 查 `records`，在 `spans` 里用 **从 0 开始的句位**读当前句和候选前句。优先看 7 条改连、18 条补边，以及日期、否定和条件的正反例。边号对应[原 315 条判定](artifacts/phase2-c-dependency-review-20261124.json)。
2. 请在 PR #83 留下复核结论。若有修改，记录父综合 ID、当前句位、最终保留的前句位和理由。映射中 `parents[父综合ID].dependencies[当前句位]` 是前句位数组，空数组表示无需额外前文。定版时保留本次交付快照，在复核后的版本填写新 `version` 和 `status: reviewed`。
3. 给 D 交接时，用下面的脚本把定版映射应用到 D 实际运行的候选 JSONL。包内的 `controls/bundles.jsonl` 可用于单题联调。脚本绑定候选文件的 SHA-256，并给每个候选综合句显式写出依赖。D 可将产物直接传给 `scripts/run_context_packing.py --dependencies`。

```powershell
python scripts/export_phase2_c_dependencies.py `
  --map reports/artifacts/phase2-c-development-dependencies-20261206.json `
  --bundle tmp/d-contract/controls/bundles.jsonl `
  --out tmp/phase2-c-dependencies-projected.json
```

开发集映射为 39,257 字节，SHA-256 为 `5cd5dfd7feff7a98cef7dbd55fef570f2874a15d9f62de9df512daff67a300ef`。映射里记录了 D 两个归档、句子目录及上轮判定的指纹，原综合文本留在 D 的归档中。 [映射 JSON](artifacts/phase2-c-development-dependencies-20261206.json) · [导出脚本](../scripts/export_phase2_c_dependencies.py) · [完整原生记忆归档](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/blob/11879a0f6c4718f2ed51da8e13bc8eb73b10800b/reports/artifacts/phase2-native-memory-20261123.zip)

## 本次核验

按 D 的句位核对了 91 条原生综合及 1,144 个原句。全部依赖都指向同一父综合中的更早原句，逐句计算的最大依赖闭包包含 4 句（含当前句）。用 B 的实际渲染器分别只选中涉及 79 条日期删边的原句，79 次都保留了同日的父级时间标题。D 的真实单题候选包导出了 60 个综合句条目、4 条依赖，连续两次导出逐字节一致，也通过了 D 的依赖校验。另验证了拒绝缺句、句文变化、标题变化、来源不匹配和自环五种情况。

这轮交付以开发集为范围。来源核对确认了原句、父综合和句位的对应关系。逐句回原始对话确认事实、E 的人工结论、定版后的预算重跑和正式回答评分，需另行记录。
