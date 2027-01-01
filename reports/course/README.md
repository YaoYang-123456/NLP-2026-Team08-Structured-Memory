# 面向长对话问答的结构化事件记忆压缩与推断式读取

在原有 7 个会话新抽取的 100 道普通题上，采用统一推断式提示时，完整综合 4K 与独立事件 4K 均答对 70 题（逐题配对 4 胜 4 负），独立方案从头建库可省去 181 次跨事件综合生成调用。将独立事件证据预算压缩至 2K 后答对 68 题，问答阶段实际输入由 435,679 token 降至 230,997 token，减少 46.98%。另有 50 道对抗题单独统计拒答表现。

## 目录说明

1. [小组报告主文件](main.tex) 沿用仓库内置的《软件学报》LaTeX 模板，按课程规范调整为五号宋体正文、首行缩进及统一图表公式编号。公开仓库版本使用 GitHub 账号名，正式提交版本在本地编译时注入实名与班级映射文件。
2. [结果汇总](results/summary.csv)、[逐题数据](results/fresh.csv)、[配对比较](results/contrasts.csv) 与 [按需扩容](results/extension.csv) 均可离线复算，完整实验设置见 [protocol.md](results/protocol.md)；[原留出集旧题分析](results/paired-sensitivity.csv) 与 [小模型对照](results/qwen-exploration.csv) 单独存档。
3. [演示准备](defense/README.md) 包含六人答辩顺序、逐页时间规划、[对话记忆实验台](defense/system/README.md)的运行方法与视频生成脚本。系统支持自定义英文问题检索、历史回答回放和原消息追溯。
4. 最终归档至课程云盘时，按通知规范统一标注课题简名、队号、材料类型与日期；答辩 PPT、完整讲解视频、六份个人报告与前期研讨材料分项整理。表 1 贡献度为组内协商比例，个人报告中各自写明所承担的模块实现、验证记录与体会。

## 离线复查步骤

以下命令均在项目根目录执行。数据复算仅依赖 Python 3 标准库，运行后会校验并更新派生统计表；建库阶段的模型用量取自[阶段二实验记录](https://github.com/YaoYang-123456/NLP-2026-Team08-Structured-Memory/blob/333954f8c4130a9596072fb4ef9517f93f623af7/reports/phase2-heldout-results-20270101.md)中的七会话构建统计。新旧批次按会话与题号分别核对，原留出集重复观测的题目先取均值再统计会话级差异。

```sh
python3 reports/course/results/check.py
python3 reports/course/results/check_old.py
bash reports/course/build.sh
```

编译报告需要 XeLaTeX、ctex 与 [jos 模板](../templates/jos/README.md)，默认输出 `output/course/team08.pdf`。`build.sh` 支持依次传入自定义输出目录与本地实名映射 TeX 路径（实名映射文件仅保留在本地，不提交至公开仓库）。字体优先调用系统安装的宋体与黑体，缺失时自动回退至模板自带的 Fandol 字体。报告插图 `figures/fig1_pipeline.pdf` 与 `figures/fig2_cost.pdf` 由 [plot_figures.py](figures/plot_figures.py) 基于 `results/summary.csv` 离线生成。

### 重建 150 题抽样清单

按 [配置文件](../../configs/locomo-phase2-heldout.json) 指定的版本与校验值准备 LoCoMo 原始数据文件。抽样脚本自动排除旧题、归一化后重复的题干以及带普通答案字段的第 5 类题目，用于校验 [150 题清单](results/sample.json) 且不导出参考答案。

```sh
python3 scripts/sample_course_questions.py data/raw/locomo10.json
```

### 离线重建独立事件请求

[事件读取模块](../../src/event_reader.py) 仅接收同会话的原生事件、问题文本与问题向量：先在事件库内执行向量与词法两路召回，再于并集上重算融合排名与 MMR 去冗余，与原检索及评分接口保持兼容，且离线复现入口不触发在线 API 调用。

若本机备有离线实验缓存，可按如下方式逐条验证请求一致性：`DATA` 指向含 `events.json`、`questions.json` 与 `q.npy` 的目录，`QA_TOKENIZER_CACHE` 为 `cl100k_base` 本地缓存目录；事件结构遵循 `src/heldout_mn.py` 中的 `native_events` 定义，问题向量采用 [MiniLM 固定版本](../../configs/locomo-smoke.json)。校验脚本会逐条核对 [450 份请求摘要](results/requests.json)，顺序或内容不一致时立即报错。

```sh
python3 scripts/replay_event_reader.py --data "$DATA" --cache "$QA_TOKENIZER_CACHE" --workers 4
python3 -m unittest discover -s tests -p 'test_event_reader.py'
```

[共享排序](../../src/hybrid_retrieval.py)、[证据预算](../../src/evidence_budget.py)、[问答渲染](../../src/llm_client.py) 与 [评分程序](../../scripts/evaluate_phase2.py) 均复用项目已有模块，环境依赖列于根目录 `requirements-*.txt`。本次提交已完整归档各组实验结果，运行上述两个复算脚本即可离线核验新旧两批评测集的 6 张派生统计表，无需重复发起在线推理。

| 结果键 | 含义 |
|---|---|
| `base4096`、`guide-base4096` | 完整综合加事件（4K 预算），分别采用原始提示与推断式提示 |
| `alone2048`、`guide-alone2048` | 独立事件检索（2K 预算），分别采用原始提示与推断式提示 |
| `guide-alone4096` | 独立事件检索（4K 预算），采用推断式提示 |
| `guide-line2048` | 独立事件单行压缩格式（2K 预算），在相同预算内装入更多完整事件 |
| `check-alone2048` | 独立事件 2K 配合前提核查提示，用于观察普通题误拒答与对抗题拒答权衡 |
| `on-demand` | 离线回放：独立事件 2K 回答表达不确定时改用 4K 输出，两轮开销合并计入 |

注：原留出集旧表中的 `event2048` 沿用了综合与事件混合检索后的候选排序，与此处彻底解耦的独立事件方案不同；小模型对照表中的 `M`、`N`、`A` 分别对应完整综合优先、普通逐句竞争与前文保护三种早期方案。
