# 对话记忆实验台

第 10 页使用 3 分 03 秒的浏览器操作视频。旁白期间只需播放视频。讲解时可以用这句引入。

> 如果系统没答上来，能看出它漏掉了哪条消息吗？我们用两个真实问题试一次。

片尾可以接上下一页。

> 换个问法，刚才那条原话又被找到了。接下来我们看这种差异在整批题上出现了多少次。

## 三步复现

| 时间 | 操作 | 可核对的细节 |
|---|---|---|
| 00:00 | 打开 Audrey & Andrew，选第一题。用独立事件 2K 检索，在右上方筛选 `camping`，再切到独立事件 4K 并点 E19。 | 同一批 196 条候选，入选 40 → 83 条。筛选从 0 条变成 1 条。D14:1 是 8 月 4 日对计划的描述。 |
| 01:31 | 打开 Evan & Sam，在独立事件 4K 下选第一题，搜索 `E41`。清空筛选后切到完整综合 4K，搜索 `keys`，打开 E1，向下滚动。 | D14:2 提到多次帮游客，D6:13 明确说每周都丢钥匙。点“返回证据列表”可继续查证。 |
| 02:40 | 回到独立事件 4K，输入 `What does Evan often lose?`，提交后再搜 `keys`。 | 自定义问题触发本地检索，三条事件含关键词。E54 指向同一条 D6:13。此步使用本机服务。 |

右侧搜索栏只筛选当前入选证据。E 编号由本次上下文的排列决定。跨方案比对时，应核对会话与原始消息的 D 编号。

## 运行方式

随演示材料提供的单文件 HTML 可离线打开。它包含两个会话的六道原题，每题三套已保存的输入和回答。换电脑展示时可以用它复现上表前两步。原始对话内容仅供课程组内演示。

本机服务使用七个会话和 150 道实验题，允许另输英文问题。独立事件方案沿用项目的事件排序与整条预算筛选。原题使用实验向量，新问题使用本地缓存的句向量模型。完整综合方案按原来的输入顺序还原。仅在模型请求与存档一致时回放 DeepSeek Flash 回答，自定义问题只显示检索结果。页面的证据用量是装入证据的代理分词计数，实际输入词元来自原 API 记录。服务仅绑定本机，不调用付费接口。

在项目根目录使用原实验环境运行。DATA 指向含 events.json、questions.json、q.npy 以及 fresh 目录的实验归档。RAW 指向原始 locomo10.json，NATIVE 指向 native-sentence-index.jsonl，CACHE 与 MODEL 分别为分词器和嵌入模型缓存目录。原始数据、运行缓存和模型权重均单独保留。

```sh
D=reports/course/defense
python "$D/system/server.py" --data "$DATA" --raw "$RAW" --native "$NATIVE" --cache "$CACHE" --model "$MODEL"
```

浏览器打开 http://127.0.0.1:8726/ 。同一命令附加 `--export replay.html` 可重新生成六题离线版。

## 重新生成操作视频

保留上面的服务，在另一终端执行以下命令。旁白使用 [Huayan 中等模型](https://huggingface.co/rhasspy/piper-voices/tree/main/zh/zh_CN/huayan/medium)，VOICE 指向带有同名 .onnx.json 配置的 ONNX 文件。需要 NumPy、onnxruntime、pypinyin、Playwright、Chromium、Noto Sans CJK SC 和支持 libass 的 FFmpeg。CHROMIUM 可指定浏览器路径，默认使用 /usr/bin/chromium。

```sh
D=reports/course/defense
python "$D/narrate.py" "$VOICE" "$OUT" --script "$D/system/walkthrough.txt"
python "$D/system/record.py" "$OUT"
```

脚本驱动浏览器逐步输入、点击与滚动，核对证据数、输入量及三个来源编号，按旁白节奏安排停留时间。视频时长不代表服务延迟。输出目录中的 demo.mp4 带有中文字幕，demo.srt 可用于后期剪辑。保留帧和 timeline.json 后，追加 `--render-only` 可单独重做编码。
