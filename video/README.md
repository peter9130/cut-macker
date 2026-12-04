# Cut-Macker × B 站宣传片（52s / 4K60 主版本 + 1080p30 轻量版）

模仿 Class Widgets「快闪更新」风格做的 Cut-Macker v0.15.0 宣传片：真机录屏 + 卡点字幕 + 自产电子 BGM。

## 成片

| 文件 | 说明 |
|---|---|
| `out/cut-macker-promo-4k60.mp4` | **主版本**：3840×2160 / 60 fps / 52.0 s / H.264 High@5.2 / AAC 320k / 约 92 MB |
| `out/cut-macker-promo-1080p.mp4` | 轻量版：1920×1080 / 30 fps / 52.0 s / AAC 320k / 约 42 MB |
| `out/cut-macker-cover.jpg` | 封面 1719×1075（16:10，B 站默认，< 2 MB） |
| `out/cut-macker-cover-16x9.jpg` | 封面 1920×1080（16:9） |
| `out/cut-macker-cover-4x3.jpg` | 封面 1440×1080（4:3） |
| `out/cut-macker-cover*.png` | 对应无损 PNG |
| `out/B站标题.txt` | 6 个标题备选 + 简介 + 标签 |

音频：两版都用「更燃」版 BGM（`build/bgm_hard.wav`）：更硬的 kick、16 分 hi-hat、supersaw lead，breakdown 不掉能量。成片 −14.6 LUFS、真峰值 −1.0 dBTP，完全自产可商用。

## 结构（120 BPM，1 小节 = 2 s）

| 时间 | 内容 |
|---|---|
| 0–4 s | 暗场开场：logo、CUT-MACKER 字标、版本与官网 |
| 4–6 s | 真机全屏：不需要订阅 / 登录 / 联网 |
| 6–8 s | 「然后，开始建模」+ 实拍界面 |
| 8–32 s | 6 个功能各 4 s：草图建模、布尔运算、圆角倒角、旋转成型、阵列复制、材质光影 |
| 32–44 s | 12 条能力快闪（每拍 1 s）：撤销、保存、测量、手柄、阴影、线框、阵列、切割、STL、三平台 |
| 44–48 s | 「全部免费」：无订阅 / 无广告 / 无需登录 / 完全离线 |
| 48–52 s | CTA：官网、GitHub、QQ 群二维码、版本号、渐黑 |

## 素材与制作方式

- **画面**：`build/capture.py` 用 `QT_QPA_PLATFORM=offscreen` 驱动真实 Cut-Macker 窗口，按虚拟时钟逐帧 `grab()` 录制草图、拉伸、布尔、倒角、旋转、阵列、材质等操作。4K 素材通过 `PROMO_DPR=2`（高 DPI 2× 渲染、窗口逻辑尺寸仍是 1920×1080，布局不变但 UI 文字原生 4K）录制，存 `build/clips4k/`（60 fps JPEG 序列）；1080p 版素材在 `build/clips/`（30 fps）。
- **燃点**：开场字标、8s/48s 冲击波 + 白闪、功能切换的卡片 punch、主角文字的轻微色差（chromatic）拖影、6 段功能 4s 一切、12 条 1s 快闪，全部卡在 120 BPM 拍点上。
- **合成**：`build/compose.py` 用 Pillow 做版式、动效、转场、颗粒/暗角，`PROMO_SCALE=2` 时所有版式按 1920×1080 设计坐标 ×2 渲染成 4K，字体也是原生 4K 字号，输出 `build/frames/`，再交 ffmpeg 编码并与 BGM 混流。
- **音乐**：`build/make_bgm.py` / `make_bgm_hard.py` 纯 numpy 合成 C–G–Am–F 电子流行，120 BPM，52 s，结构 0/4/8/44/48 s 与画面切点对齐，第 7.5–8 s 留空拍接 drop。

重新生成：

```bash
# 4K60 主版本
PROMO_DPR=2 PROMO_FPS=60 PROMO_CLIPS=clips4k QT_QPA_PLATFORM=offscreen \
  .build-venv313/bin/python video/build/capture.py all
PROMO_SCALE=2 PROMO_FPS=60 PROMO_CLIPS=clips4k python3 video/build/compose.py
ffmpeg -framerate 60 -i video/build/frames/%05d.jpg -i video/build/bgm_hard.wav \
  -filter_complex "[1:a]loudnorm=I=-14:TP=-1.5:LRA=11[a]" -map 0:v -map "[a]" \
  -c:v libx264 -preset medium -crf 20 -profile:v high -level 5.2 -pix_fmt yuv420p \
  -movflags +faststart -c:a aac -b:a 256k -shortest video/out/cut-macker-promo-4k60.mp4

# 1080p30 轻量版
QT_QPA_PLATFORM=offscreen .build-venv313/bin/python video/build/capture.py all
PROMO_SCALE=1 PROMO_FPS=30 PROMO_CLIPS=clips python3 video/build/compose.py
ffmpeg -framerate 30 -i video/build/frames/%05d.jpg -i video/build/bgm.wav \
  -filter_complex "[1:a]loudnorm=I=-14:TP=-1.5:LRA=11[a]" -map 0:v -map "[a]" \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -movflags +faststart \
  -c:a aac -b:a 256k -shortest video/out/cut-macker-promo-1080p.mp4
```

## B 站投稿信息（可直接用）

**标题**：开源免费的中文 3D 建模软件，更新了！Cut-Macker v0.15.0

**简介**：
```
开源、免费、中文界面的三维建模软件 Cut-Macker v0.15.0。
草图 / 拉伸 / 旋转成型 / 放样 / 布尔 / 圆角倒角 / 阵列 / 材质 / STL 导出，
Windows、macOS、Linux 全平台，完全本地运行，不用登录。

官网：https://cut-macker.zoogle.ltd
GitHub：https://github.com/peter9130/cut-macker
QQ 群：1016150102

BGM 为自制免版权音乐。
```

**标签**：软件分享、3D建模、开源、CAD、三维设计、独立开发、建模、生产力工具

**封面**：`out/cut-macker-cover.jpg`（16:10，1719×1075）

---

# AI 版宣传片（4K60 / 52 s）

主打「AI 直接建模」：MCP 工具调用 + 参数化重建，署名用 DeepSeek（大家叫它大肥鱼）。

| 文件 | 说明 |
|---|---|
| `out/cut-macker-ai-promo-4k60.mp4` | 主版本：3840×2160 / 60 fps / 52 s / AAC 320k |
| `out/cut-macker-ai-cover.jpg` | 封面 1719×1075（16:10，B 站默认） |
| `out/cut-macker-ai-cover-16x9.jpg` | 封面 1920×1080 |
| `out/B站标题-AI.txt` | 6 个标题 + 简介 + 时间轴 + 标签 |

## 结构

| 时间 | 内容 |
|---|---|
| 0–4 s | 开场：现在，建模交给 AI（MCP · 20 个工具 · DeepSeek 大肥鱼） |
| 4–8 s | 真机 MCP 控制面板：连上任意客户端 |
| 8–20 s | 终端逐行出现工具调用，右侧模型同步变化 |
| 20–30 s | 参数化：改一个参数，整条特征历史重新生成 |
| 30–42 s | 12 条能力快闪（工具数、SHA-256、扫掠、打孔、四平台、GPL…） |
| 42–48 s | 免费 · 开源 · 离线 |
| 48–52 s | CTA：官网 / GitHub / QQ 群 + 「用大肥鱼，一句话建模」 |

## 重新生成

```bash
# 1. 录制两段 4K60 真机素材（MCP 面板、参数化重建）
PROMO_DPR=2 PROMO_FPS=60 PROMO_CLIPS=clips4k python3 video/build/capture.py ai_param
PROMO_DPR=2 PROMO_FPS=60 PROMO_CLIPS=clips4k python3 video/build/capture.py ai_panel

# 2. 合成 3120 帧（4K，约 20 分钟）
PROMO_SCALE=2 PROMO_FPS=60 PROMO_CLIPS=clips4k python3 video/build/compose_ai.py

# 3. 编码 + 混流（沿用自产 BGM）
ffmpeg -y -framerate 60 -i video/build/frames_ai/%05d.jpg -i video/build/bgm_hard.wav \
  -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -profile:v high -level 5.2 \
  -c:a aac -b:a 320k -shortest video/out/cut-macker-ai-promo-4k60.mp4

# 4. 封面
PROMO_CLIPS=clips4k python3 video/build/cover_ai.py
```
