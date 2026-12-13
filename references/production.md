# 制作命令和项目格式

## 准备

S 是本技能根目录，P 是独立项目目录。从仓库根目录执行以下命令。首次安装依赖见 [README](../README.md)。已有其他 Python 环境时将 PY 指向对应解释器。输入文件与 job.json 都放在 P，输出文件名必须尚未被使用。

```bash
S="$PWD"
P="$HOME/Movies/match"
PY="$S/.venv/bin/python"
"$PY" -B "$S/scripts/produce.py" "$P/job.json" --check
"$PY" -B "$S/scripts/produce.py" "$P/job.json" --work "$P/build" -o "$P/集锦解说.mp4"
```

可选命令 `"$PY" -B "$S/scripts/prepare.py" "$P" --electric`。只在需要指定原曲且可以使用公开音源时运行 --electric。它会核对录音指纹。已有其他版本时跳过此步并重新定位入点。若缺少必要权限、网络或素材，先处理其余部分，再明确所缺的文件。检查工作目录的 report.json。目标约 −14.7 LUFS、真峰值不高于 −1 dBTP。若因响度报错，检查音源，调整后用新文件名重试。

## 新比赛

所有文件相对 job.json 父目录，允许用 --base 指向素材目录。每个文件均可用绝对路径。所有时间为秒。示例为单个片段的结构说明，按真实情况替换文件、文案、进球秒数和全部时间码。没有进球可填空数组。

```json
{
  "version":"1.0.0", "duration":8, "title":"主队 VS 客队", "competition":"联赛",
  "clips":[{"file":"match.mp4","start":21,"end":27,"speed":1},{"file":"replay.mp4","start":4,"end":5,"speed":0.5}],
  "lines":[
    {"start":0.12,"end":2.6,"text":"先别看球，看他身后。","kind":"setup"},
    {"start":2.72,"end":5.75,"text":"突然前插，迎球一脚，进了！","kind":"goal"},
    {"start":6,"end":7.9,"text":"就抢了这半步。","kind":"joke"}
  ],
  "goals":[{"time":5.48,"minute":"23′","player":"进球者"}],
  "ambience":{"bed":"clean.wav","start":0,"end":8},
  "music":{"file":"music/we/band0.mp3","credit":"Flying Steps — We Are Electric","offset":9.636}
}
```

- clips 和单独的 picture 二选一。picture 为已剪好、字幕已就绪的成片或无声视频路径，指定后不再渲染图层，原音轨全部丢弃。用 narration 直接指定等长独立人声文件，stadium 指定等长现场声文件。有独立分轨就不需要重复合成。三个字段均可由命令行 --picture、--narration、--stadium 覆盖，路径相对素材目录。只改音频时不得把带旧配乐的混音作为人声。
- 剪辑总时长取最接近的 1/25 秒。按成片时间分段，字幕可独立于音频细分。素材未预处理时先用 ffprobe 看时长和音轨，FFmpeg 的 fps=1/2,scale=384:-2,tile=4x4 可生成每页 32 秒的接触表。不要用静态接触表替代正片。
- 只有缺少单句 wav 且未指定整轨 narration 时，才会对相应的口播文本调用在线合成。可在新目录复用原工作目录的 voice-cache，只会命中相同文案和参数。

## 音乐和局部迭代

- 已核验的录音在 15.116 秒进入重鼓，约 130 BPM，拍长约 0.46154 秒。offset 表示歌曲从哪一秒进入视频，可选 15.116 加整拍再减成片目标秒，保持非负。不要只凭同名歌曲套用。鼓点收弱约在 52.04–66.81 秒，回归适合第二次爆发。
- 可选 grid 覆盖 offset，每个点按 [成片秒, 原曲秒, 播放速度] 给出，按时间递增，点间平滑插值。优先将速度保持在 0.98–1.02，脚本拒绝明显变调。levels 是 [成片秒, 相对增益 dB] 的自动化曲线。可选 outro 是 [成片切换秒, 淡化秒数, 跳向原曲后段的秒差]；phase_trim 为毫秒级修正，单位秒。换歌时删掉旧 grid、levels、outro 和 phase_trim。歌曲太短时先做乐句整拍拼接，确保成片全长有音乐。
- 默认音乐比解说低约 7.3 LU。可用 music.lufs 指定音乐目标，用 stadium_lufs 控制球场声，stadium_db 为其成片秒数增益曲线。原始人声应接近 −16 LUFS（复制为立体声后计量）。默认混音突出中置解说，保留两侧合成器、鼓和低音。结尾留给解说收口。
- 换歌时复制 build/remix.json，改 music，使用新工作目录和新输出。该文件保留了不可直接迁移的本地路径，跨环境先恢复视频和分轨再更新路径。只改解说时用原 job.json，保留画面和现场声，移除 narration，必要时删掉被改行的 wav 引用。若文案也变了，须以无字幕画面或源镜头重做字幕。
