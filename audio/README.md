# DUET 原声音频

这三首是项目原创曲目；WAV 母带不随仓库公开。

网页版本给了两种编码：

- 优先：64kbps Opus / WebM（Chrome / Edge / Firefox，流式播放，起播更快、更不容易卡）；
- 回退：96kbps AAC / M4A（Safari 等不支持 WebM Opus 的浏览器）。

播放时使用 HTMLAudioElement 流式播放，并通过 Web Audio `MediaElementSource` 接入现场音效与频谱。建议用本地 HTTP 服务或 GitHub Pages 打开；`file://` 可能受浏览器策略影响。

| 网页文件 | 原曲 | 时长 |
|---|---|---|
| `luminous-glenhaven.webm` / `.m4a` | Luminous Glenhaven | 3:40 |
| `lantern-winter-journey.webm` / `.m4a` | Lantern Winter Journey | 3:50 |
| `retro-funk-algebra.webm` / `.m4a` | Retro Funk Algebra | 3:12 |

如果以后要换回无损 WAV，把 `THEMES` 里的 `audio.sources` 指向新的 `.wav` 文件，并相应调整 `audio.duration`。

## 拍点与段落分析

`analysis.json` 是对这三首 WAV 做的离线分析：

- `bpm`：估算速度；
- `beats`：动态规划节拍跟踪得到的真实拍点时间（秒，相对音频开头）；
- `sectionEnds`：按 bar-level novelty 检测出的五个段落终点；
- `key`：调性估计。

`index.html` 里的 `AUDIO_ANALYSIS` 是从这个 JSON 嵌入的。修改 JSON 后运行：

```bash
python tools/embed_analysis.py
```

如果改了 WAV，重新跑分析：

```bash
python tools/analyze_tracks.py
python tools/embed_analysis.py
```

段落检测是启发式的；如果你听出某一段边界不对，可以直接改 `sectionEnds` 里的秒数再嵌入。拍点对齐依赖节拍跟踪，如果某一首整体偏移，改 `beats` 或把偏移量告诉我。
