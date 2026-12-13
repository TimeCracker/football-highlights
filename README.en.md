![Football Highlights · 足球集锦解说](assets/banner.jpg)

[简体中文](README.md) · **English**

# Football Highlights

Turn real match footage into a 90–120 second highlight reel with Mandarin commentary, white captions with yellow emphasis, slow-motion replays and crowd audio. The default export is a landscape MP4 at 1920 × 1080 and 25 fps.

## Overview

| Topic | What to expect |
|---|---|
| Toolchain | Python reads the JSON timeline. FFmpeg cuts, mixes and encodes the reel, libass renders captions and ffprobe checks the streams. Use Edge TTS for narration or supply local recordings. |
| [Workflow](#workflow) | Verify the match report and footage → inspect frames and select shots → sequence the play and replays → time commentary and captions to the action → mix voice, crowd and music → export and review. |
| Supported platforms | Codex CLI, Claude Code and OpenCode can all load the same skill. Discovery was tested in all three clients. The setup guide covers macOS, Ubuntu, Debian and WSL2. |
| Model requirements | For automatic shot selection, the model must be able to interpret frames and the client must be able to manage files and run commands. A text-only model can write commentary from annotated timestamps. With a complete timeline and media, you can [render directly](#render-a-timeline) without a model. |
| Runtime requirements | Python 3.11+, Git, FFmpeg with libass, ffprobe, Noto Sans CJK SC and the [Python packages](scripts/requirements.txt). A CPU is sufficient for rendering. Edge TTS needs internet access. |
| What determines quality | Source resolution and camera angles determine whether viewers can follow a run. Keep the final pass so they can see how the goal developed. Time the voice and captions to the decisive touch, then let the crowd carry the celebration. |

[Examples](#examples) · [Workflow](#workflow) · [Install](#install) · [First edit](#make-your-first-edit) · [Editing tips](#how-to-get-a-good-cut) · [Render](#render-a-timeline) · [Change the music](#change-only-the-music) · [Troubleshooting](#troubleshooting)

## Examples

Download the full MP4s from the match titles below. For a private repository, sign in to GitHub with an account that has access.

| [Real Madrid 4–2 Arsenal](https://github.com/TimeCracker/football-highlights/releases/download/v1.0.0/real-madrid-arsenal-we-are-electric.mp4) | [Al Nassr 2–1 Al Shabab](https://github.com/TimeCracker/football-highlights/releases/download/v1.0.0/al-nassr-al-shabab-cr7.mp4) |
|:---|:---|
| ![Mbappé chasing the ball above white and yellow captions](examples/real-madrid-arsenal.jpg) | ![Cristiano Ronaldo celebrating his equaliser by the touchline](examples/al-nassr-al-shabab.jpg) |
| **1:49.72** · Final “We Are Electric” cut | **1:54.20** · Cristiano Ronaldo scores one and sets up another |
| The edit covers six first-half goals in 27 shots. A replay tracks Camavinga’s run into the box. | Follow the counter from Bento’s save to Ronaldo’s equaliser. A second angle shows the run in slow motion, then a view from behind the goal shows the winner. |

Both edits use a male Mandarin sports voice and “We Are Electric” by Flying Steps. The repository includes the [Real Madrid timeline](references/benchmark.json), its [36 synthesised voice clips](assets/voice-v1) and [SHA-256 checksums for the two downloads](examples/SHA256SUMS). Use the timeline to compare edits. For a new match, select the footage and write the commentary afresh.

## Workflow

```mermaid
flowchart TD
    A[Find match reports and footage] --> B[Extract and review frames]
    B --> C[Plan the edit timeline]
    C --> D[Write the commentary]
    C --> E[Trim clips and add slow motion]
    D --> F[Generate narration line by line]
    D --> G[Create timed captions]
    H[Music and stadium audio] --> I[Align beats and mix audio]
    F --> I
    E --> J[Combine tracks with FFmpeg]
    G --> J
    I --> J
    J --> K[Check and deliver the final cut]
```

## Install

### 1. Prepare the environment

| Component | What you need |
|---|---|
| Python 3.11+, venv, pip and Git | Install dependencies, run scripts and update the checkout. Tested with Python 3.12. |
| FFmpeg and ffprobe | Use a build with libx264, AAC, the libass `ass` filter, `minterpolate`, `alimiter` and `ebur128`. A CPU is sufficient. |
| Noto Sans CJK SC | Install the regular and bold faces for Chinese captions and player labels. |
| [Python packages](scripts/requirements.txt) | NumPy, SciPy, SoundFile, pyloudnorm, edge-tts, Requests and Beautiful Soup. |
| Client and model | For automatic shot selection, the model needs to see extracted frames. The client needs permission to read and write project files and run commands. |

**macOS with Homebrew**

```bash
brew install git python@3.12 ffmpeg-full
brew install --cask font-noto-sans-cjk-sc
export PATH="$(brew --prefix ffmpeg-full)/bin:$(brew --prefix python@3.12)/libexec/bin:$PATH"
```

Homebrew installs `ffmpeg-full` as keg-only. Launch your client from this terminal or add the `PATH` line to your shell profile so the client finds the build with libass.

**Ubuntu 24.04, Debian 12+ or either distribution under WSL2**

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-venv python3-pip ffmpeg fonts-noto-cjk fontconfig libsndfile1
```

### 2. Clone the repository and run the offline test

```bash
git clone https://github.com/TimeCracker/football-highlights.git
cd football-highlights
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/requirements.txt
.venv/bin/python scripts/smoke_test.py
```

A `PASS` means the renderer created a two-second clip and checked half-speed playback, white and yellow captions, audio mixing, encoding and stream durations. The test uses synthetic video and audio in a temporary directory and cleans up after itself. It leaves online speech synthesis and match sourcing untested.

### 3. Register the skill

```bash
.venv/bin/python scripts/install.py all
```

The installer creates symbolic links in your home directory. Keep the checkout and its virtual environment in place. The installer stops if a destination already belongs to another installation. To preview the changes, run `.venv/bin/python scripts/install.py all --dry-run`. To register a single client, replace `all` with its argument below.

| Client | Argument | Discovery path | Invoke in a new session |
|---|---|---|---|
| [Codex CLI](https://developers.openai.com/codex/skills/) | `codex` | `~/.agents/skills/football-highlights` | `$football-highlights` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `claude` | `~/.claude/skills/football-highlights` | `/football-highlights` |
| [OpenCode](https://opencode.ai/docs/skills/) | `opencode` | `~/.agents/skills/football-highlights` | Ask it to “use the football-highlights skill” |

Codex and OpenCode share one link. OpenCode can also read the Claude skills directory. Discovery tests used an isolated home directory with Codex CLI 0.172.0-alpha.2, Claude Code 2.1.346 and OpenCode 1.19.6. The render test ran separately. The tests did not cover a full match edit with each client’s model.

## Make your first edit

Create a directory for the match and open your client there. Start with local footage, a music track and a recording of the crowd without broadcast commentary. Send one of these prompts as a single message.

**Codex CLI**

```text
$football-highlights Use match.mp4, crowd.wav and music.mp3 in this directory to make a 90-second reel with Mandarin commentary.
Open on the most suspenseful moment. Keep the final pass before each goal. Export the MP4 and separate audio stems.
```

**Claude Code**

```text
/football-highlights Make a two-minute Mandarin recap using the footage and music in this directory.
Keep the counterattack from the keeper’s save through the equaliser. Mark the striker’s starting position on the replay and bring up the crowd during the celebration.
```

**OpenCode**

```text
Use the football-highlights skill to verify which match Real Madrid played last night in Beijing time and find the official highlights.
Use available match footage and my music.mp3 to make a 1080p edit with Mandarin commentary. Tell me which shots are missing.
```

- **Footage.** If you supply only a fixture, the client needs web access to verify the match and retrieve usable clips. The installation includes neither a match library nor standalone commercial music. Check your permission to use footage, music and recordings before editing or publishing.
- **Voice.** The default is Edge TTS `zh-CN-YunjianNeural`. Online synthesis sends the text and voice settings for each new line to the service. For an offline render, keep all media local and set `wav` on every line or provide a full-length, isolated `narration` track.
- **Model.** Configure the model and its credentials in your client. The rendering scripts run without an OpenAI API key. If the model cannot inspect images, supply verified in/out times, key actions and player positions.
- **Music.** The reference edit uses “We Are Electric”. Find the downbeats in your actual recording before timing cuts to the music. Different releases of the same song can have different lead-ins.

## How to get a good cut

1. **Verify the play.** Check the fixture, scorer and minute against the match report. Review a contact sheet, then step through the decisive touch frame by frame. Keep the match clock, source time and edit time separate.
2. **Show the move.** Start with three to six seconds of suspense, then return to the build-up. Preserve the final pass, shot and outcome at full speed. Use the replay to show one detail, such as the run that pulled a defender out of position.
3. **Write to the pictures.** Time each Mandarin line to what viewers can see. Give the crowd space after a goal. Highlight names or actions with paired asterisks in the captions. Move captions away from the ball and place tracking labels only on verified players.
4. **Review the result.** Check the opening, every goal, each replay and the ending. Watch for obscured play, drifting labels and early captions. Listen for name pronunciation and check that the commentary stays clear in mono. The renderer measures stream duration, loudness and true peak. A human review still matters for timing and accuracy.

## Render a timeline

Run the commands from the repository root. Put `match.mp4` and `music.mp3` in `$HOME/Movies/match`. Each must cover at least eight seconds. Save the following as `job.json` in the same directory. This example synthesises two Mandarin lines online and omits the crowd track. Adapt the script to match your footage.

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

Relative paths start at the directory containing `job.json`. Clip times refer to the source footage. Captions, commentary and goals use seconds in the finished edit. The combined playback time of all clips, rounded to the nearest frame at 25 fps, must equal `duration`. At `speed: 0.5`, one second of footage fills two seconds of the edit.

The `--check` command checks file paths and timeline consistency. A full render also verifies decoding, stream durations, integrated loudness, true peak and the video stream hash.

| Output from a fresh edit | Contents |
|---|---|
| `highlights.mp4` | H.264 video with 48 kHz stereo AAC |
| `build/speech.wav`, `build/stadium.wav`, `build/music.wav` | Separate commentary, stadium and music stems |
| `build/picture.ass`, `build/speech-timing.json` | Captions and player labels, plus the actual timing of each spoken line |
| `build/remix.json`, `build/report.json` | Inputs for changing the music and the quality report |

## Change only the music

Copy `build/remix.json` to the match directory as `remix-new.json`. Put the new song there and replace the entire `music` object with `{"file":"new-track.mp3","offset":0}`. Keep the original `picture`, `narration` and `stadium` entries. Update their absolute paths if you moved the project. Choose a fresh output filename.

```bash
P="$HOME/Movies/match"
.venv/bin/python scripts/produce.py "$P/remix-new.json" --check
.venv/bin/python scripts/produce.py "$P/remix-new.json" --work "$P/remix-build" -o "$P/new-mix.mp4"
```

The renderer copies the video stream, mixes the isolated commentary and crowd with the new song, then compares the input and output video stream SHA-256 hashes. If you only have the old mixed MP4, recover the separate audio stems first.

## Troubleshooting

| Symptom | What to check |
|---|---|
| The client cannot find the skill | Run `.venv/bin/python scripts/install.py all --dry-run`. Check the discovery paths, allow skill loading and symlinks, then open a new session. |
| `No such filter: ass` or boxes instead of Chinese text | Look for `ass` in `ffmpeg -hide_banner -filters` and verify the CJK fonts. On macOS, run `command -v ffmpeg` to check the active build. |
| Speech synthesis fails or sounds rushed | Check the network or supply local takes. For a `tempo` error, shorten the line or extend its time slot. |
| The output already exists | Pick a new MP4 filename. You can reuse the cache directory. |
| `Music out of bounds` | Check that the track covers the offset plus the full edit. If using a `grid` or `outro`, check the source positions too. |

## Update or uninstall

To update, run these commands from the repository root.

```bash
git pull --ff-only
.venv/bin/python -m pip install -r scripts/requirements.txt
.venv/bin/python scripts/smoke_test.py
```

To uninstall, run `.venv/bin/python scripts/install.py all --remove`. The command removes only symlinks pointing to this checkout. It preserves the code and match projects. Removing a shared link affects every client that uses that path.

**Further reading in Chinese** · [Timeline format](references/production.md) · [Footage and captions](references/picture.md) · [Sports commentary](references/speech.md) · [Crowd audio](references/ambience.md) · [Reproduce the reference cut](references/benchmark.md)
