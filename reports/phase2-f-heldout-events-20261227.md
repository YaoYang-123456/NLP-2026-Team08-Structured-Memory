# 阶段二留出集共享事件库 · 2026 年 12 月 27 日

7 个会话的 181 个 session 已全部完成抽取，得到 6,936 条事件。整条综合加事件（M）、普通逐句（N）和前文保护（A）共用这份库。D 收到私下交接包后可直接做综合，跳过事件抽取。

## 构建与核验

使用 [#82 冻结清单](../configs/locomo-phase2-heldout.json) 中的 7 个完整会话。按原始 session 处理消息与图片说明，每个 session 分别抽取事实、关系。沿用 [开发集配置](../configs/structmem-development.json)、LightMem `8449d57` 和归一化的 384 维 MiniLM，关闭压缩和话题切分。先验证首个 session，再在本机分 5 个进程处理其余 session，各自保留独立检查点。构建只读取会话，不使用题目、答案或官方证据。

| 会话 | session | 消息 | 事实 | 关系 | 事件合计 | 被引用消息 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| conv-49 | 25 | 509 | 519 | 408 | 927 | 503 |
| conv-44 | 28 | 675 | 715 | 484 | 1199 | 673 |
| conv-47 | 31 | 689 | 687 | 490 | 1177 | 671 |
| conv-50 | 30 | 568 | 577 | 419 | 996 | 564 |
| conv-43 | 29 | 680 | 670 | 476 | 1146 | 673 |
| conv-26 | 19 | 419 | 437 | 333 | 770 | 418 |
| conv-30 | 19 | 369 | 436 | 285 | 721 | 362 |
| 合计 | 181 | 3,909 | 4,041 | 2,895 | 6,936 | 3864 |

被引用消息按会话和消息编号去重。共有 45 条输入消息没有被直接引用，全部原始消息均进入抽取，不能从该统计推断问答准确率。正式问答分母须结合 [#82 的接触记录](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/pull/82)核定。每组候选 100 题，四类各 25 题。

从 ZIP 新解压的副本复核了 204 个文件的 SHA-256、7 个数据库以及全部事件的消息来源、说话人、时间和向量。重新编码后的向量最大绝对差为 1.341e-7。D 的原生综合准备入口已离线生成 181 个窗口的请求，覆盖全部事件，已通过 `run_structmem_synthesis.py` 的请求校验。后续由 D 生成真实综合，C 构建前文映射，B/D 核对共享候选后再回答。

## 费用

[本轮额度与分工](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/issues/75#issuecomment-8116702428)。北京时间 17:15–17:20，362 次 DeepSeek Flash 调用均成功，无重试，所有调用均返回用量。按 12 月 27 日[空闲时段单价](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)折算，事件抽取约 **1.57848620 元**，低于 6 元分项上限。综合、回答与裁判另计。

| 输入缓存命中 | 输入缓存未命中 | 输出 | 总 token |
| ---: | ---: | ---: | ---: |
| 437,760 | 506,679 | 265,763 | 1,210,202 |

## 私下交接给 D

- `Team08-F-to-D-heldout-events-20261227.zip`，14,809,279 字节。含原始消息和 7 份 Qdrant 库，保留在组内。
- ZIP SHA-256 为 `1701953fc3592f37d457367a1e131f5cafa792091ca373009b05a8f2330d915a`。
- 会话文件 SHA-256 为 `41ed4cb4504c3c422e2b71975e84a21f539d27f02e66f09026a26bc7743202a2`。
- 解压后使用 `heldout-events/`。包内有 `files.sha256.json`、`run-record.json`、`handoff.json`、各会话数据库和 181 份来源输入。使用 Python 3.11、qdrant-client 1.15.1。请在副本上打开数据库，保留原包便于核对。

以 conv-49 为例，下面的命令在新目录准备原生综合请求，不发送给模型。其余会话替换会话编号和输出目录。每个会话用独立进程，汇总时检查窗口数和覆盖事件数。

```sh
python scripts/prepare_structmem_synthesis.py --bundle heldout-events --sample-id conv-49 \
  --upstream "$LIGHTMEM_ROOT" --model-path "$MINILM_PATH" --out output/heldout-prep/conv-49
```

## 离线复建计划

```sh
python scripts/prepare_phase2_locomo.py
python src/structmem_development.py plan \
  --data data/locomo-phase2/model/heldout.conversations.json \
  --selection-config configs/locomo-phase2-heldout.json --output output/heldout-plan
```

本次已完成的检查点可由 `python src/structmem_development.py assemble --plan <构建目录>/plan.json --output <新交接目录>` 重新装配。仅生成计划时没有模型响应，不能用于装配。
