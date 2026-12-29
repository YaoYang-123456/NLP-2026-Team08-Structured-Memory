# D：留出候选入口与 B 接口核对

B 的 #95 接通了留出集候选校验，D 已完成指定审核，并补上 `prepare_d_candidates.py` 的留出候选生成入口。候选生成、B 的 M/N 选择、D 的 A 及其 controls 现在可以使用同一份共享记忆；正式题单确认后即可联调。

## 候选准备

显式传入 `--split heldout`。入口先校验冻结题单、阶段一清单及 #94 共享记忆指纹，再按同会话原生余弦排序选前五条综合；事件保留原向量，沿用向量/BM25 各 120 条召回并集，问题和完整综合句使用固定 MiniLM 编码。父综合顺序、来源和零起始句位直接复用 B 的校验函数。

```powershell
python scripts/prepare_d_candidates.py --split heldout `
  --memory-index <交接包解压目录>/memory-index.json `
  --questions <A和E确认后的冻结目录>/heldout.inputs.json `
  --model-cache data/model-cache --out output/shared-heldout-candidates
```

应由一台机器生成 `bundle.jsonl` 后供 B/D 共用。默认不加 `--split` 时仍走开发集归档保护；留出模式不读取开发集预测归档，也不生成旧原型的 `dependencies.json`，依赖状态为 `pending_C_mapping`。

C 交付这批新综合的正式依赖映射后，使用 `export_phase2_c_dependencies.py` 投影到共同候选，再运行 `run_context_packing.py --heldout-memory-index <同一索引>`。B 使用 `run_mn.py` 的同名参数。核对两边题单、记忆索引、句子索引、候选、父综合顺序和共同排序六项指纹，并比较 M/N 输出文件。

## 已完成验证

- #95 的 8 项合成测试通过，包括开发归档保护、改题/错序/重复/错误类型拒绝、父综合及来源篡改拒绝、原生数据指纹校验，以及 B 与 A controls 一致性。
- 新增 3 项候选准备测试通过：合成候选从生成到 B/A controls 完整贯通，六项指纹和两份 M/N 输出一致；默认开发入口拒绝留出输入；问题、源清单或共享索引改变时，在编码前拒绝。原开发候选的 2 项回归测试通过。
- D 重新读取 #94 私下包中的真实原生记忆，7 个会话、6,936 条事件、181 条综合均通过加载检查。仅使用库内事件向量作为查询，确认每个会话能取得五条不同的同会话父综合，没有读取真实留出题目或答案。

本轮完成的是入口适配和离线验证，未生成真实留出题的候选或发起模型请求。A/E 仍需确认正式问答分母，C 仍需交付新综合的前文映射。若剔除会话，应先更新公开冻结依据，再生成共同候选，不能在本地临时删题。
