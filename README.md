![Football Highlights · 足球集锦解说](assets/banner.jpg)

**简体中文** · [English](README.en.md)

# 足球集锦解说

把比赛实拍剪成一条 90–120 秒的中文解说集锦，保留看台声，配上黄白字幕和慢动作回放。默认导出横屏 1080p、25 fps 的 MP4。

## 简介

| 项目 | 说明 |
|---|---|
| 工具栈 | Python 读取 JSON 时间线，FFmpeg 剪辑、混音和编码，libass 渲染字幕，ffprobe 检查音视频流。解说可用 Edge TTS 合成，也可用本地录音。 |
| [整体工作流](#整体工作流) | 核对战报和实拍 → 抽帧选镜头 → 编排正放与回放 → 按画面写解说和字幕 → 混合人声、看台声与音乐 → 导出并复看。 |
| 支持平台 | Codex CLI、Claude Code、OpenCode 共用一份 Skill。三款客户端均已通过技能加载测试。下方提供 macOS、Ubuntu、Debian 和 WSL2 的安装步骤。 |
| 大模型要求 | 自动选镜头时，模型需能识别抽帧画面，客户端需能读写文件、运行命令。纯文本模型可按你标注的时间码写解说。已有完整时间线和素材时，可直接渲染，无需大模型。 |
| 运行环境 | Python 3.11+、Git、FFmpeg（含 libass）、ffprobe、Noto Sans CJK SC 和 [Python 依赖](scripts/requirements.txt)。用 CPU 即可渲染。调用 Edge TTS 合成新解说需要联网。 |
| 成片质量 | 片源清晰度和机位决定能否看清跑位。保留最后一传，帮助观众看懂进球过程。让解说和字幕对准关键触球，庆祝时突出现场欢呼。 |

[成片示例](#成片示例) · [整体工作流](#整体工作流) · [安装](#安装) · [开始使用](#开始使用) · [剪辑流程](#剪辑流程) · [手动渲染](#手动渲染) · [只换音乐](#只换音乐) · [故障排查](#故障排查)

## 成片示例

点击比赛标题可下载完整 MP4。访问私有仓库时，请先登录有权限的 GitHub 账号。

| [皇马 4–2 阿森纳](https://github.com/TimeCracker/football-highlights/releases/download/v1.0.0/real-madrid-arsenal-we-are-electric.mp4) | [利雅得胜利 2–1 利雅得青年](https://github.com/TimeCracker/football-highlights/releases/download/v1.0.0/al-nassr-al-shabab-cr7.mp4) |
|:---|:---|
| ![姆巴佩追球，画面下方为黄白解说字幕](examples/real-madrid-arsenal.jpg) | ![C 罗扳平后跑向场边庆祝](examples/al-nassr-al-shabab.jpg) |
| **01:49.72** · 《We Are Electric》终版 | **01:54.20** · C 罗一传一射 |
| 27 段实拍串起上半场六球，回放标记卡马文加的前插。 | 从本托扑救保留到 C 罗扳平，切到另一机位慢放跑位，再从门后看制胜球。 |

两条示例采用普通话体育男声和 Flying Steps 的《We Are Electric》。仓库保留[皇马一场的完整时间线](references/benchmark.json)和 [36 句合成配音](assets/voice-v1)，便于调参对比。下载后可用 [SHA-256 清单](examples/SHA256SUMS)核对两条成片。新比赛需要自己的镜头和解说稿。

## 整体工作流

```mermaid
flowchart TD
    A[搜索比赛战报和实拍素材] --> B[抽帧分析比赛镜头]
    B --> C[设计剪辑时间线]
    C --> D[编写解说文案]
    C --> E[视频裁切与慢放]
    D --> F[分句生成体育解说]
    D --> G[生成动态字幕]
    H[背景音乐与现场声] --> I[节拍对齐与混音]
    F --> I
    E --> J[FFmpeg 合成]
    G --> J
    I --> J
    J --> K[成片质检与交付]
```

## 安装

### 1. 准备环境

| 组件 | 用途 |
|---|---|
| Python 3.11+、venv、pip、Git | 安装依赖、执行脚本和更新仓库。已测试 Python 3.12。 |
| FFmpeg、ffprobe | 需支持 libx264、AAC、libass 的 `ass` 滤镜、`minterpolate`、`alimiter` 和 `ebur128`。CPU 即可。 |
| Noto Sans CJK SC | 中文字幕和球员标签。建议安装常规、粗体字形。 |
| [Python 依赖](scripts/requirements.txt) | NumPy、SciPy、SoundFile、pyloudnorm、edge-tts、Requests、Beautiful Soup。 |
| 客户端与模型 | 三个客户端任选。自动选镜头需能看抽帧、读写项目文件和运行命令。已有时间线时可跳过模型直接渲染。 |

**macOS / Homebrew**

```bash
brew install git python@3.12 ffmpeg-full
brew install --cask font-noto-sans-cjk-sc
export PATH="$(brew --prefix ffmpeg-full)/bin:$(brew --prefix python@3.12)/libexec/bin:$PATH"
```

`ffmpeg-full` 是 keg-only。用这个终端启动客户端，或把上面的 PATH 设置放到 shell 启动配置，确保客户端也能找到带 libass 的版本。

**Ubuntu 24.04 / Debian 12+ / 对应的 WSL2 发行版**

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-venv python3-pip ffmpeg fonts-noto-cjk fontconfig libsndfile1
```

### 2. 克隆、装依赖、跑离线测试

```bash
git clone https://github.com/TimeCracker/football-highlights.git
cd football-highlights
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/requirements.txt
.venv/bin/python scripts/smoke_test.py
```

看到 `PASS` 表示已在临时目录生成并检查一条 2 秒测试片，覆盖半速、黄白字幕、混音、编码和音画时长。测试只用本地测试图和合成音，结束自动清理。它不检查联网配音或比赛来源。

### 3. 注册到客户端

```bash
.venv/bin/python scripts/install.py all
```

脚本在用户目录放置指向当前仓库的软链接。保留克隆目录和其中的虚拟环境。遇到已有同名目录会停止，不会覆盖。只需要一个客户端时，用下表中的参数替换 `all`。

| 客户端 | 安装参数 | 发现路径 | 在新会话中调用 |
|---|---|---|---|
| [Codex CLI](https://developers.openai.com/codex/skills/) | `codex` | `~/.agents/skills/football-highlights` | `$football-highlights` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `claude` | `~/.claude/skills/football-highlights` | `/football-highlights` |
| [OpenCode](https://opencode.ai/docs/skills/) | `opencode` | `~/.agents/skills/football-highlights` | 输入「使用 football-highlights 技能」 |

Codex 和 OpenCode 共享同一个链接。OpenCode 也能读取 Claude 的技能目录。用 `all --dry-run` 可以预览计划。三个客户端都已在独立用户目录验证发现技能，版本分别为 Codex CLI 0.172.0-alpha.2、Claude Code 2.1.346 和 OpenCode 1.19.6。验证覆盖加载和单独的渲染测试，未分别调用三种模型制作整场集锦。

## 开始使用

在单独的比赛项目目录里打开客户端，把调用词和需求放在一条消息里。优先提供本地比赛视频、可用的音乐和没有转播解说的现场录音。下面三条任选。

**Codex**

```text
$football-highlights 用当前目录里的 match.mp4、crowd.wav 和 music.mp3 剪一条 90 秒中文集锦。
开场先放最有悬念的镜头，进球前保留最后一传。输出 MP4 和独立分轨。
```

**Claude Code**

```text
/football-highlights 用当前目录里的比赛实拍和配乐做两分钟复盘。
保留门将扑救到扳平的完整反击，回放时标出前锋的启动位置，庆祝时让看台声出来。
```

**OpenCode**

```text
请使用 football-highlights 技能，先核实北京时间昨晚皇马的比赛和官方集锦来源。
找到可用的实拍后剪成 1080p 中文解说视频，用我提供的 music.mp3。缺片段就标明缺哪段。
```

- **素材**　只给比赛名称时，客户端还需能联网查证和取得可用实拍。脚本不提供赛事片库。原始视频与独立商业音乐均不随安装包提供。
- **声音**　默认用 Edge TTS 的 `zh-CN-YunjianNeural`。在线合成会把新句子的文本和语音参数发给服务。完全离线渲染可给每句填 `wav`，或提供等长干声 `narration`，同时在本地准备画面和音乐。
- **模型**　渲染脚本无需 OpenAI API Key。客户端自行配置模型和凭据。模型不支持看图时，提供核准的片段起止秒数、关键动作和球员位置。
- **配乐**　默认风格用《We Are Electric》。换歌时重新找重拍，不沿用其他录音的时间点。使用或发布前请确认比赛画面、音乐及录音的使用权限。

## 剪辑流程

1. **核实比赛。** 对照战报确认场次、进球者和分钟数。先看抽帧图，再逐帧核对关键触球。比赛计时、素材时间和成片时间要分开记录。
2. **保留进球过程。** 开头用 3–6 秒留个悬念，再回到进攻发起时。正放保留最后一传、射门和结果。慢放只讲一个细节，比如谁的跑位带走了防守人。
3. **对着画面写解说。** 让动作和口播同步，进球后给欢呼声留出时间。用成对的星号标出字幕重点，字幕避开足球，跟踪标签只标已核实的球员。
4. **复看片段。** 检查开头、每个进球、慢放和结尾。重点看字幕是否抢拍、标签是否漂移，再听人名发音和单声道下的解说清晰度。脚本会检查音画时长、响度和真峰值。

## 手动渲染

从仓库根目录执行。先在 `$HOME/Movies/match` 放置至少 8 秒的 `match.mp4`、`music.mp3` 和一份 `job.json`。下面是最小时间线，文字仅作示范，请按实际镜头改写。该示例在线合成两句配音，没有看台声。

```json
{
  "duration": 8,
  "clips": [{"file": "match.mp4", "start": 0, "end": 8, "speed": 1}],
  "lines": [
    {"start": 0.1, "end": 3.7, "text": "看中路，他先往回撤了两步。", "kind": "setup"},
    {"start": 4.0, "end": 7.7, "text": "直塞！反身一跑，单刀了！", "kind": "action"}
  ],
  "captions": [
    {"start": 0.1, "end": 3.7, "text": "看中路  他先*回撤*两步"},
    {"start": 4.0, "end": 7.7, "text": "直塞！反身一跑  *单刀了*！"}
  ],
  "music": {"file": "music.mp3", "offset": 0}
}
```

```bash
P="$HOME/Movies/match"
.venv/bin/python scripts/produce.py "$P/job.json" --check
.venv/bin/python scripts/produce.py "$P/job.json" --work "$P/build" -o "$P/highlights.mp4"
```

路径默认相对 `job.json`。片段里的秒数对应源视频，字幕、解说和进球时刻对应成片。所有片段的播放时长之和须等于 `duration`，按 25 fps 取整。预检检查输入路径和时间线，完整渲染后再核对解码、响度、真峰值和视频流摘要。

| 文件 | 作用 |
|---|---|
| `highlights.mp4` | H.264 视频和 48 kHz 立体声 AAC |
| `build/speech.wav`、`build/stadium.wav`、`build/music.wav` | 独立解说、现场声、配乐 |
| `build/picture.ass`、`build/speech-timing.json` | 字幕、跟踪和实际口播时间 |
| `build/remix.json`、`build/report.json` | 换歌配方和成片质检结果 |

## 只换音乐

把 `build/remix.json` 复制到项目目录并命名为 `remix-new.json`。将其中整个 `music` 对象换为 `{"file":"new-track.mp3","offset":0}`，把新歌放在项目目录。保留原片和两条独立干声路径，跨设备时先修正绝对路径。使用新的输出名。

```bash
P="$HOME/Movies/match"
.venv/bin/python scripts/produce.py "$P/remix-new.json" --check
.venv/bin/python scripts/produce.py "$P/remix-new.json" --work "$P/remix-build" -o "$P/new-mix.mp4"
```

程序会复制原视频流，重新混合解说、看台和音乐，然后比对视频流 SHA-256。只有带旧音乐的成片时，需要先找回分轨。

## 故障排查

| 现象 | 处理 |
|---|---|
| 客户端找不到技能 | 用 `scripts/install.py all --dry-run` 检查路径，确认客户端允许读取软链接和加载技能，再开一个会话。 |
| `No such filter: ass` 或字幕方框 | 运行 `ffmpeg -hide_banner -filters` 检查 ass，确认中文字体已安装。macOS 检查 `command -v ffmpeg`。 |
| 合成失败或语速过快 | 检查网络或提供本地录音。若报 `tempo`，缩短该句或延长时段。 |
| 输出路径已存在 | 更换输出名，避免覆盖旧成片。缓存目录可以复用。 |
| 音乐越界 | 检查起点加成片时长，或重新安排 `grid` 和结尾。 |

## 更新和卸载

```bash
git pull --ff-only
.venv/bin/python -m pip install -r scripts/requirements.txt
.venv/bin/python scripts/smoke_test.py
```

从仓库根目录执行 `.venv/bin/python scripts/install.py all --remove`，只移除指向本仓库的软链接，保留源码和比赛项目。共享链接移除后，对应客户端都将停止从该路径发现技能。

[时间线格式](references/production.md) · [实拍和字幕](references/picture.md) · [体育男声](references/speech.md) · [现场声](references/ambience.md) · [样片复现](references/benchmark.md)
