# 实拍时间线

调用 `picture.render(job, base, work)`。传入解析后的 JSON、素材根目录及独立工作目录，返回 `work/picture.mp4`。依赖带 libass、libx264 的 FFmpeg、ffprobe 和中文字体 Noto Sans CJK SC。输出无声 1920×1080、25 fps、H.264，混音另做。

- `clips` 按播放顺序列出 `file`、`start`、`end`、`speed`。文件路径相对素材目录。只有这里的起止秒数指源文件，左闭右开。各段时长之和 Σ(end−start)/speed 须与 `duration` 按 25 fps 取整后相同。全画幅等比缩放，保留原标识。
- 优先使用原速。只在需要看清启动或变向的短回放用 `speed: 0.5`。低帧率素材默认用 FFmpeg 运动插帧，若球或球员出现重影，换机位或设 `interpolate: false`。每段单独解码，转场处不跨镜头插帧。
- `captions` 按成片时间排序，无重叠。缺省沿用 `lines`，长句另切成短字幕。每条用 `start`、`end`、`text`，可用 `*词*` 标黄，`punch: true` 强调进球。默认中心位置 (960,946)，字号 102。按画面调整 `x`、`y`、`size`，避开球路。下方有动作可移至 y=114。所有位置基于 1920×1080。
- 片头用 `title` 与 `competition`。用 `title_x`、`title_y` 和 `title_end` 避让原记分牌，默认左上角 (72,64)，最多显示 5.5 秒。进入带记分牌的镜头前提前结束片头。
- `goals` 按成片的 `time` 排序。用 `minute`、`player` 显示比赛分钟和进球者。可用 `start`、`end` 指定标签时段。用 `tag_x`、`tag_y` 移动标签右上角，默认 (1674,47)。
- 可选 `tracks`。逐个机位记录 `{"label":"卡马文加","points":[[20.12,684,580],[20.6,607,584]]}`。每点依次为成片秒、球员脚下 x 和 y，点间逐帧插值，切镜时重开一段。设 `below: true` 将标签移到指定点下方。抽帧核对跟踪，不确定就省略。
- 画面已带完整字幕与标识时用 `burned_in: true` 跳过全部叠字。仅保留主字幕用 `show_tags: false`。仅保留标签用 `captions: []`。仅换配乐时应直接复用原视频流，跳过画面渲染。
