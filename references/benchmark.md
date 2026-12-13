# v1.0.0 样片回归

样片名为 皇马4比2阿森纳_WeAreElectric.mp4。样片是验收标准。使用前请保留原片。固定参考配方是同目录 benchmark.json。每次优化另建项目，避免改动旧配方。目录 assets/voice-v1 保存 36 句已认可的合成男声，严格用于这套台词。新比赛重新合成，不能把原句当作新比赛的音色模型。

## 输入

- [皇马官方战报及比赛、场边视频](https://www.realmadrid.com/en-US/news/football/first-team/reports/cronica-arsenal-real-madrid-j6-champions-09-12-2026)。基准使用两条独立视频。俱乐部记录当地 2026 年 12 月 9 日，北京时间 12 月 10 日。
- [Flying Steps《We Are Electric》](https://freestylefiles.bandcamp.com/track/we-are-electric)。样片使用约 209 秒录音。歌曲与比赛画面未打包。只按实际需要恢复输入，不缓存临时签名链接。若来源变更，校对片长、音轨、起点与镜头时间，不直接覆盖旧文件。
- 全量准备约需下载 640 MB 原片。已有合适输入时可省略对应开关。--takes 只离线还原 36 条人声，--club 获取样片的两条官方视频并提取环境声，--electric 准备对应录音。S、PY 和 P 按 production.md 设置。

```bash
"$PY" -B "$S/scripts/prepare.py" "$P" --takes --club --electric
"$PY" -B "$S/scripts/produce.py" "$S/references/benchmark.json" --base "$P" --check
"$PY" -B "$S/scripts/produce.py" "$S/references/benchmark.json" --base "$P" --work "$P/baseline" -o "$P/样片复现.mp4"
```

已有原成片且仅核对声音时，在最后两条命令都加 --picture 并指定原片路径。保证原视频流一致。复刻新画面时，运动插帧、跟踪和字幕渲染器会产生像素差异，检查动作与遮挡，不以整文件摘要判断重新编码的画面。

## 验收

27 个实拍片段，2 段半速，3 段跟踪，36 段人声，63 条字幕，6 个进球。开头用闹钟引出开场两个球，20 秒左右看卡马文加前插，57 秒附近看姆巴佩变向，结尾用下半场零比零回收。原片进球重音在 11.18、33.52、39.36、57.36、68.90、76.30 秒。只用于这套画面。

- 输出 1920×1080、25 fps、2743 帧、109.72 秒。视频 H.264，音频 48 kHz 双声道 AAC。原片视频流 SHA-256 为 63089c1e162567cdb2cd47ce74272a73d9b8496308430eb4756b7b90da3df81d。
- 人声、音乐、球场声混音前分别约 −16.03、−23.34、−26.92 LUFS，成片约 −14.7 LUFS，真峰值约 −1.8 dBTP。基准单声道中人声比音乐高约 8.2 LU。换编码器时允许轻微变化。
- 升级时对比前 12 秒、20–34 秒、45–58 秒和最后 8 秒。分别检查声音辨识度、动作解释、重拍回归与片尾。修订目标之外的素材和参数尽量固定。
