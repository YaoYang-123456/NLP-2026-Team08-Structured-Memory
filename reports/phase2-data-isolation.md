# 阶段二报告章节 · 数据划分、抽样与隔离

## 数据来源与实验单位

我们沿用阶段一锁定的 LoCoMo 官方文件 `locomo10.json`（2,805,274 字节）。下载版本、原文件 SHA-256、开发配置摘要、留出题主键和各产物摘要均可在[阶段二清单](../configs/locomo-phase2-heldout.json)中核对。

我们以完整会话划分开发与留出数据，以单道问题计算问答指标。开发会话为 conv-48、conv-42、conv-41，共 30 道题，类别 1 至 4 各有 8、8、7、7 题。复建的五份开发与联调文件逐一匹配阶段一哈希，联调沿用原顺序的前 5 题。可先用第一题 `conv-48/86` 测试交接，脚本输出的实际问答输入如下。

```json
[{"sample_id":"conv-48","qa_index":86,"category":1,"question":"What gifts has Deborah received?"}]
```

## 开发集评分复核

A 岗按运行编号、方案和题键，将 B、D 的回答交接包与 E 的[逐题评分表](artifacts/phase2-e-dev30-per-question-20261227.csv)逐条对照。三组各有 30 个唯一题键，每组 2 次固定短语弃答均计入分母。首轮裁判连接失败的 5 项补测后各有一条最终判定，共计 90 条。分题型、分会话、配对胜负及支持覆盖均与[评分汇总](artifacts/phase2-e-dev30-summary-20261227.json)一致。

| 方案 | 正确 | 弃答 | 普通错答 | 其中仅标上下文 | 答案支持全覆盖 | 答案支持覆盖不全 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| M | 23/30 | 2 | 5 | 3 | 1 | 1 |
| N | 22/30 | 2 | 6 | 3 | 2 | 1 |
| A | 22/30 | 2 | 6 | 3 | 2 | 1 |

表中最后三列只划分普通错答。仅标上下文的题缺少答案支持标注，无法判断答案证据是否齐全。N 和 A 的 30 个正误判定逐题一致。M 相比两者各多答对 1 道题，差异出现在类别 3。详见[开发集评价报告](phase2-e-development-results-20261227.md)。

## 留出抽样与构建规模

抽样只使用会话 ID、原始 QA 数组下标和类别。按下表的会话顺序，为类别 1、2、3、4 依次建立候选池，使用同一 `Random(42)` 顺序打乱每个池。每类分别从第 1、2、3、4 个会话起步，每轮从下一非空会话的池尾取一题。四类交替取题，各取至多 25 题。若某一类耗尽，按类别 1 至 4 轮转补足至 100 题。若所有池都耗尽，则报告实际数量。类别 5 不参加抽样。本次四类均达到 25 题，无需跨类补足。conv-30 的原数据没有类别 3 题。

| 留出会话 | Session 数 | 消息数 | 类别 1 | 类别 2 | 类别 3 | 类别 4 | 合计题数 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| conv-49 | 25 | 509 | 4 | 3 | 4 | 3 | 14 |
| conv-44 | 28 | 675 | 4 | 4 | 4 | 3 | 15 |
| conv-47 | 31 | 689 | 4 | 4 | 5 | 3 | 16 |
| conv-50 | 30 | 568 | 4 | 4 | 4 | 4 | 16 |
| conv-43 | 29 | 680 | 3 | 4 | 4 | 4 | 15 |
| conv-26 | 19 | 419 | 3 | 3 | 4 | 4 | 14 |
| conv-30 | 19 | 369 | 3 | 3 | 0 | 4 | 10 |
| **合计** | **181** | **3,909** | **25** | **25** | **25** | **25** | **100** |

## 留出资格与问答分母

按[小组约定](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/issues/69#issuecomment-8116718736)，以完整会话为排除单位。A 岗汇总了 #82 中六个岗位的登记（[A](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/82#issuecomment-7828311358)、[B](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/82#issuecomment-7135682835)、[C](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/82#issuecomment-8208805390)、[D](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/82#issuecomment-7536262323)、[E](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/82#issuecomment-7899517174)、[F](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/82#issuecomment-7151892462)）。E 的登记限于该项目会话内可核对的工作记录。六份记录均未报告提前阅题或使用留出会话调参，开发与留出会话的交集为空。

**A 岗核定保留 7 个会话、100 个唯一题键，剔除 0 个会话、0 道题。** M、N、A 每个方案的问答分母均为 100，各题型均为 25。若后续确认某个会话受影响，须记录会话编号与用途，整段剔除，并在正式回答前同步修订三组题单及分母。

三组使用 [#82 原清单](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/blob/dbe42f6dfbf390f5beec13beaf74973d01f956be/configs/locomo-phase2-heldout.json) 的完整 `questions` 数组，按原顺序读取，不重新抽样或编号。A 岗从固定源文件独立重建，题键、题型与本地评分标签按顺序一一对应。B、D 核对输入文件，E 核对标签，F 可用最后一行核对运行记录中的 `question_set_sha256`。

| 核对项 | SHA-256 |
| --- | --- |
| `configs/locomo-phase2-heldout.json` | `e60f232b2b58dd7658e83775e9b46771232fa528af402077cb82e0e21e5b8bea` |
| `model/heldout.inputs.json` | `fcdd42ec8016a38c7afb31de3a10276625e104d2393b382000ca45bd396f802e` |
| `scoring/heldout.labels.json` | `824aff57b136e524d376fb3dc157aaef3e2fcc8a6e764b896e75090fbd4a432b` |
| `question_set_sha256`（按题序对四字段问答输入做规范 JSON 摘要） | `636ac627a0e1c2cde40dbf1d50ab285328cc3540462afc0fca6fb5a33eca10ae` |

## 输入隔离与证据核查

问答输入只含 `sample_id`、`qa_index`、`category`、`question` 四个字段。记忆输入另存完整对话，保留说话人、原始时间、消息 ID、文本与已有图片说明。我们按原 session 和从零开始的消息下标逐条核对了消息，没有按答案筛选或裁剪。原始题目下标取自官方 `qa` 数组，过滤类别后仍用原下标。跨会话引用消息须带上 `sample_id`。

E 在本地生成独立的评分文件。先按 `(sample_id, qa_index)` 一对一关联输入和标签，再按 `(run_id, variant, method, sample_id, qa_index)` 区分各次运行。每个方案分别报告缺失、失败和弃答，不能用成功返回条数代替冻结分母。按题型均衡抽样所得结果仅代表这一清单。

证据核查保留了官方标签原值。按空白拆分同一字段并在所属会话中查找，193 次消息 ID 引用中可定位 192 次。97 道题的证据均可定位，1 道仅部分可定位，另 2 道证据为空。三道题均保留在问答清单。评价证据可定位性时，分别报告完整可核查题数（97/100）与可定位引用次数（192/193）。开发集的 51 项支持标注仅用于开发集。
