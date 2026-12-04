# CUT-MACKER · 淡紫色中文 3D 建模工作台

**官网**：[cut-macker.zoogle.ltd](https://cut-macker.zoogle.ltd/) · **发布页**：[GitHub Releases](https://github.com/peter9130/cut-macker/releases) · **出品**：[Zoogle](https://www.zoogle.ltd/)

一个用 **Python 3 + PyQt6** 重做的、界面接近 **Autodesk 123D Design** 的跨平台 3D 建模软件预览版。v0.16.2 在中文界面、16 px 圆角桌面窗口和克制视觉的基础上，补上了 **2D 草图 + 拉伸/旋转成型/放样**、**图案/对齐**、**布尔运算**、**抽壳**、**倒角**、**三维文字**、**推拉**、**分割** 与 **按屏幕分辨率自动缩放字体/界面**；基础建模链路（图元、草图、图案、对齐、布尔、抽壳、倒角、文字、推拉、分割、旋转成型、放样、选择、移动、旋转、缩放、圆角、材质、撤销、保存、导出 STL）全部可用。

![Cut-Macker 中文圆角窗口](screenshots/cut-macker-window.png)

[![CI](https://github.com/peter9130/cut-macker/actions/workflows/ci.yml/badge.svg)](https://github.com/peter9130/cut-macker/actions/workflows/ci.yml) [![Release](https://github.com/peter9130/cut-macker/actions/workflows/release.yml/badge.svg)](https://github.com/peter9130/cut-macker/actions/workflows/release.yml) [![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)

> 主图为实际窗口截图叠在桌面底色上的展示，便于看清 16 px 圆角；实际运行时窗口四角为透明。

## 下载安装

不需要装 Python，直接下载对应平台的原生包：[**Releases**](https://github.com/peter9130/cut-macker/releases/latest)

| 平台 | 文件 |
|---|---|
| macOS Apple Silicon / Intel | `Cut-Macker-<版本>-macOS-arm64.dmg` / `-x86_64.dmg`（也提供同名 `.zip`） |
| Windows 10/11 x64 | `Cut-Macker-<版本>-Windows-x64-Setup.exe` 安装程序（绿色版 `.zip` 也提供） |
| Linux x64 | `Cut-Macker-<版本>-Linux-x86_64.tar.gz`（解压后 `./Cut-Macker/Cut-Macker`） |

> 官网 [cut-macker.zoogle.ltd](https://cut-macker.zoogle.ltd/download.html) 的下载按钮会自动解析 GitHub 最新 Release，并识别当前系统架构。

> **国内网络**：应用内的「检查更新」会先读官网的 [`update/latest.json`](https://cut-macker.zoogle.ltd/update/latest.json)，读不到才回退 GitHub API；下载会依次尝试直连与镜像，并且始终用 SHA-256 校验。若仍然连不上，直接到[下载页](https://cut-macker.zoogle.ltd/download.html)手动下载即可。

macOS 用 DMG（内含「拖到应用程序」快捷方式），Windows 用 Inno Setup 安装程序。包由 GitHub Actions 在推送 tag 时自动构建并发布（PyInstaller + 各平台原生 runner），
详见 [`.github/workflows/release.yml`](.github/workflows/release.yml)；`SHA256SUMS.txt` 可校验下载。

> macOS 包是 ad-hoc 签名、未公证，首次打开若被拦截：右键 →「打开」，
> 或 `xattr -dr com.apple.quarantine "/Applications/Cut-Macker.app"`。

## 当前版本做了什么

### 中文桌面界面
- **原生感标题栏**：左上角项目名，右上角最小化 / 最大化 / 关闭；整个窗口采用 16 px 圆角，最大化时自动变为直角。
- 顶部 icon-only 工具条：品牌 / 撤销重做 / 选择 / 图元 / 修改 / 变换 / 组合 / 文字 / 测量 / 材质 / 状态 / 本地用户。
- 右上角 **View Cube** 导航方块，中文面标签「上 / 前 / 右」；下方可切换透视 / 正交。
- 右侧竖向 **视图工具列**：平移、环绕、缩放、适配全部、显示模式、软阴影、网格、吸附。
- 右侧 **设计面板**：「场景 / 图库 / 材质」三个下划线标签页，包含对象列表、变换数值、快速添加、常用材质和当前场景信息。
- 底部 **对象上下文工具条**：选中对象后出现移动 / 旋转 / 缩放 / 圆角 / 图案 / 对齐 / 复制 / 删除 / 材质 / 导出 STL。
- 右下角「吸附 / 单位」状态框。
- **淡紫色主题**：`#F1EEF6` 画布、`#FCFBFD` 面板、`#7B5FB5` 强调色；界面字体优先使用苹方（PingFang SC）、微软雅黑或 Noto Sans CJK。

### 已经可以使用的建模功能
- 6 种图元：长方体、圆柱、球体、圆锥、圆环、棱锥。
- **2D 草图**：顶栏「草图」或快捷键 `K` 进入底面（XZ）草图；矩形、圆形、折线、正六边形；网格吸附、实时尺寸提示、闭合轮廓填充。
- **拉伸成实体**：在草图工具栏输入高度，一键把闭合轮廓拉伸为实体；可同时拉伸多个轮廓，自动选中新实体，支持撤销与 STL 导出。矩形/圆形/多边形同时支持“两次点击”和“按住拖动”绘制；输入高度后直接点拉伸会先提交输入值。
- **图案**：选中对象后，在底部上下文工具条打开图案面板，支持矩形阵列、圆周阵列（可指定中心 X/Z）和世界原点镜像。
- **对齐**：选中两个或更多对象后，使用上下文工具条的「对齐」菜单，按 X/Y/Z 的左/中/右、底/中/顶、后/中/前九种方式对齐边界。
- **布尔运算**：选中恰好两个实体后，点顶栏组合图标，可选合并、相减、相交；结果生成单个「实体 · 布尔」，可撤销、保存并导出 STL。相减默认按场景顺序用第一个实体减第二个。
- **抽壳**：选中一个长方体或圆柱，点顶栏抽壳图标，设置壁厚后应用；移除顶面、向内生成真实 CSG 抽壳实体。
- **倒角**：选中一个长方体，点顶栏倒角图标，设置倒角距离后应用；生成全部锐边的平直倒角网格。
- **三维文字**：顶栏文字图标打开面板，输入文字、字高和厚度，用系统字体轮廓生成带真正挖孔的实体，平放底面并向上拉伸。
- **推拉**：选中长方体/圆柱/圆锥/圆台/拉伸实体，输入顶面移动距离；正数向外、负数向内，底面保持不动。
- **旋转成型**：草图闭合轮廓可通过草图工具栏的旋转图标，绕 X 或 Z 轴 360° 生成实体。
- **放样**：草图中至少画两个闭合轮廓，点放样图标并设置高度；最后两个轮廓生成上下放样实体。
- **可编辑草图**：退出草图或完成拉伸/旋转/放样后，草图成为场景中的「草图」对象；可点选/侧栏选中、移动、旋转、缩放，顶栏「拉伸草图」按钮或底部工具条可再次拉伸成实体；品牌菜单可显示或清除全部草图。
- **XYZ 轴向移动/缩放手柄**：移动工具显示三色箭头，拖动单轴精确移动；缩放工具显示三色方块手柄，拖动单轴只缩放该轴；拖动选择框仍保留自由移动/等比缩放。
- **草图向上拉伸轴**：选中保留草图后，画布上会出现一根向上的「拉伸草图」手柄，向上拖即可按轴向高度拉伸出实体。
- **统一默认颜色**：新建图元、草图拉伸、旋转成型、放样、文字等实体默认使用同一种淡紫色；需要区分时再用材质面板单独改色。
- **分割**：选中实体，用 X/Y/Z 坐标平面切成两个实体，可调整切面偏移；两个结果都可继续编辑。
- 选择、框选式对象列表选择、可见性开关。
- 移动 / 旋转 / 缩放工具：拖拽对象周围的选择框即可变换，带 1 mm 网格吸附。
- 数值化「变换」面板：位置、旋转、缩放精确输入，支持毫米 / 厘米 / 英寸显示切换。
- 材质色板（视觉材质，不影响导出几何）。
- **圆角**：选中长方体、圆柱、圆锥或圆台（含托盘 / 培养土等）后，点击顶栏圆角按钮，弹出圆角面板；实时预览、滑杆 / 数值输入、「应用」，支持后续用同样方式修改半径。圆角是真实的网格重建，不是着色效果，会保存并导出到 STL。
- 撤销 / 重做（快照式历史，包含选择状态）。
- 项目文件 `.cutm`（JSON）保存 / 打开；二进制 STL 导出（Z-up，毫米）。
- 相机环绕、平移、缩放、双击对象聚焦、双击空白回到全景。
- 演示场景「薰衣草多肉」完全由图元拼成，用于展示渲染和材质效果。

![选中对象、移动工具与变换面板](screenshots/cut-macker-selected.png)

### 草图与拉伸

顶栏点击「草图」或按 `K`，在底面（XZ）上绘制：
- **矩形**：点击两个角点。
- **圆形**：点击圆心，再点击半径。
- **折线**：依次点击，双击或 `Enter` 自动闭合。
- **正六边形**：点击中心和半径。

闭合轮廓会显示淡紫色填充；输入高度后点「拉伸为实体」，轮廓会被真正挤出为可编辑实体。目前草图只支持底面，尚未加入约束、修剪、圆弧和草图平面切换。

![2D 草图模式](screenshots/cut-macker-sketch.png)

![从草图拉伸出的实体](screenshots/cut-macker-sketch-solid.png)

### 图案与对齐

选中对象后，使用视口底部上下文工具条的网格图标打开图案面板：

![图案面板](screenshots/cut-macker-pattern.png)

矩形阵列会保留原对象并生成指定数量的副本；圆周阵列绕指定 X/Z 中心旋转；镜像会以世界原点平面生成反向副本。

![矩形阵列结果](screenshots/cut-macker-pattern-result.png)

### 布尔运算

选中两个封闭实体（建议先使用图元或拉伸实体），点击顶栏的相交圆图标，选择合并 / 相减 / 相交。BSP 内核会保留真实几何，而不是只做视觉组合。

![布尔相减结果](screenshots/cut-macker-boolean.png)

布尔运算对两个实体的总面数有限制（4000 面），超出时会提示；复杂圆角实体的布尔可能较慢，建议用于简单实体。

### 抽壳

选中长方体或圆柱，点顶栏抽壳图标；设置壁厚并应用。当前版本采用移除顶面的向内抽壳，生成真实 CSG 网格，可撤销、保存和导出。

![抽壳参数](screenshots/cut-macker-shell.png)

![抽壳结果](screenshots/cut-macker-shell-result.png)

### 倒角

选中长方体，点顶栏倒角图标，设置倒角距离。倒角由盒体六面与 12 个棱边平面求交生成，支持撤销、保存和 STL 导出。

![倒角参数](screenshots/cut-macker-chamfer.png)

![倒角结果](screenshots/cut-macker-chamfer-result.png)

### 扫掠、打孔与参数化

顶栏「扫掠」把选中草图的第一段闭合轮廓沿直线 / 圆弧 / 螺旋路径扫成实体；「打孔」在选中实体顶面钻孔，支持通孔、盲孔、柱形沉头、锥形沉头与螺纹螺距（螺纹按螺距近似生成）。

![打孔面板](screenshots/cut-macker-hole.png)

![扫掠面板](screenshots/cut-macker-sweep.png)

参数化：命名参数可写成表达式（`inner = width - 2*wall`、`sqrt(w**2 + h**2)`），改一个参数就按特征日志重建整个模型——界面和 MCP 都走同一套特征层，`.cutm` 会保存参数与特征，重开后可继续改参数重建。表达式只走 AST 白名单求值，不会执行代码。

### 三维文字

顶栏文字图标打开面板，输入内容、字高、厚度。文字从系统字体轮廓生成，字母 O / A / R 等的封闭孔洞会用 CSG 挖穿，而不是实心填满。

![文字参数](screenshots/cut-macker-text.png)

![三维文字结果](screenshots/cut-macker-text-result.png)

### 推拉与分割

推拉在当前版本作用于顶面，适用于竖向摆放的长方体、圆柱、圆锥、圆台和草图拉伸实体；底面固定，正数加高、负数减薄。

![推拉参数](screenshots/cut-macker-pull.png)

![推拉结果](screenshots/cut-macker-pull-result.png)

分割使用坐标平面和 CSG 求交，把实体切成 A/B 两个闭合网格。

![分割参数](screenshots/cut-macker-split.png)

![分割结果](screenshots/cut-macker-split-result.png)

### 旋转成型

在草图中画一个不穿过 X/Z 轴线的闭合轮廓，点草图工具栏的旋转图标，选择绕 Z 轴或 X 轴旋转 360°。生成真实旋转实体，可继续移动、缩放、保存和导出。

![旋转成型草图](screenshots/cut-macker-revolve.png)

![旋转成型结果](screenshots/cut-macker-revolve-result.png)

### 放样

草图中至少有两个闭合轮廓时，点工具栏的放样图标，设置放样高度。当前实现取最后两个轮廓，把第二个轮廓抬升到顶面后生成真实放样网格。

![放样参数](screenshots/cut-macker-loft.png)

![放样结果](screenshots/cut-macker-loft-result.png)

### 草图保留

完成草图后轮廓不会消失，会以淡紫色虚线继续显示，并在右侧对象列表里成为一个「草图」对象。草图支持选中、移动、旋转、缩放和再次拉伸；保存 `.cutm` 后重新打开仍保留。打开左上角品牌菜单可以开关「显示草图」或清除全部草图。

![选中的可编辑草图与拉伸面板](screenshots/cut-macker-sketch-edit.png)

![从保留草图再次拉伸出的实体](screenshots/cut-macker-sketch-edit-result.png)

![拉伸后保留的草图](screenshots/cut-macker-sketch-retained.png)

### XYZ 轴向移动

选对象后切到移动工具，选择框中心会出现 X（红）、Y（绿）、Z（蓝）三个轴向手柄。拖动箭头只沿对应轴移动，按住 Shift 仍可垂直移动；直接拖选择框则是自由移动。

![XYZ 轴向移动手柄](screenshots/cut-macker-gizmo.png)

### 自动更新

启动后自动检查 GitHub Releases（每 6 小时一次，也可在品牌菜单点「检查更新…」）。发现新版本会弹窗说明；确认后自动下载，核对 `SHA256SUMS.txt`，再按平台安装并重启。macOS 会替换 `.app`，Windows 运行安装器，Linux 替换运行目录；源码运行模式只打开下载文件夹。

> 自动更新从 0.15.0 起生效；0.14.0 及更早版本需要手动升级一次。

### 三轴缩放与草图拉伸轴

缩放工具选中实体后显示三个轴向方块，拖 X/Y/Z 只改变对应轴比例。选中保留草图时，画布中心上方出现一根绿色向上手柄，向上拖动即可拉升草图。

![三轴缩放手柄](screenshots/cut-macker-scale-gizmo.png)

![草图向上拉伸轴](screenshots/cut-macker-sketch-pull.png)

### 圆角

选中实体 → 点击顶栏「圆角」或上下文工具条中的圆角图标 → 拖动半径滑杆实时预览 →「应用」。长方体 / 圆柱 / 圆锥 / 圆台使用真实的圆角网格重建，导出的 STL 也包含圆角。圆角目前作用于所选实体的全部锐边，尚未做到 123D 的逐边选择。

![圆角参数面板](screenshots/cut-macker-fillet.png)

应用后实体类型显示为「实体 · 已倒圆角」，再次点击圆角按钮可继续调整半径：

![应用后的圆角实体](screenshots/cut-macker-fillet-result.png)

右侧「图库」标签页中的图元库：

（上图是实际窗口截图叠在桌面底色上的展示，便于看清 16 px 圆角；实际窗口背景在四角为透明。）

![图库](screenshots/cut-macker-library.png)

## 运行

需要 Python 3.9+。唯一第三方依赖是 PyQt6。

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python3 -m pip install -r requirements.txt
python3 run.py
```

也可以打包/安装为命令：

```bash
python3 -m pip install -e .
cut-macker
```

### macOS / Windows / Linux
- 渲染器是自带的 QPainter 3D 管线，**不依赖 OpenGL 驱动**，因此在 macOS、Windows、Linux 上表现一致。
- 自定义无边框窗口带圆角，标题栏和工具栏空白处拖动可移动窗口，双击最大化，右下角可拖动缩放。
- 字体自动选择 PingFang SC / Microsoft YaHei / Noto Sans CJK SC 等中文系统字体。
- **分辨率自适应**：启动时读取当前屏幕可用高度，自动选择 92% / 102% / 110% / 116% / 122% 的界面缩放，并同步缩放字体、行高、侧栏宽度和窗口最小尺寸；可用 `--ui-scale 1.1` 手动覆盖。
- **交互性能**：拖动/环绕时自动进入交互画质（关闭抗锯齿、阴影和轮廓，并简化网格），停止 150ms 后恢复完整画质；重绘按 16ms 节流；草图模式缓存 3D 画面，只重绘 2D 草图层。示例场景下交互帧约 15ms，草图移动重绘约 1ms。

## 常用操作

| 操作 | 方式 |
| --- | --- |
| 选择对象 | 左键点击对象，或右侧对象列表点击 |
| 环绕视角 | 右键拖动（或右侧工具列的环绕） |
| 平移视角 | 中键拖动（或平移工具） |
| 缩放 | 滚轮 / 触控板双指，或缩放工具 |
| 移动对象 | 选中后点移动，拖动选择框；方向键微调 |
| 旋转 / 缩放 | 选中后点旋转 / 缩放，拖动选择框或在面板输入数值 |
| 聚焦对象 | 双击对象 / 双击右侧对象行 |
| 全部适配 | `F` 或视图工具列适配 |
| 撤销 / 重做 | `⌘Z / ⇧⌘Z`（Windows/Linux 为 `Ctrl+Z / Ctrl+Shift+Z`） |
| 复制 / 删除 | `⌘D` / `Delete`（macOS 为 `⌫`） |
| 新项目 / 打开 / 保存 | `⌘N / ⌘O / ⌘S` |
| 移动 / 旋转 / 缩放工具 | `M / R / S` |
| 选择工具 / 网格 / 软阴影 | `V / G / ⇧G` |
| 适配全部 | `F` |
| 隐藏侧栏 | `⌘\`（Windows/Linux 为 `Ctrl+\`） |

## 项目结构

```
cut-macker/
├── run.py                  # 启动入口
├── requirements.txt
├── pyproject.toml
├── cutmacker/
│   ├── app.py              # QApplication、命令行、截图模式
│   ├── geometry.py         # 纯 Python 网格内核、图元、场景、历史、STL
│   ├── renderer.py         # QPainter 软渲染 3D 管线、网格、阴影、选择、
│   │                       # View Cube、抗锯齿多边形排序
│   ├── theme.py            # 淡紫色视觉变量、字体、全局 QSS
│   ├── icons.py            # 内嵌 SVG 线性图标集
│   ├── widgets.py          # 通用按钮、toast、尺寸手柄等
│   ├── topbar.py           # 圆角标题栏与 123D 风格顶部工具栏
│   ├── viewport.py         # 3D 视口、相机、工具交互、浮层
│   ├── sidebar.py          # 设计面板、对象树、变换数值、图库和材质
│   └── window.py           # 主窗口、文件操作、菜单、信息弹窗
├── screenshots/
└── tests/
```

## 技术备注

- 对象内部使用 **Y-up、毫米** 坐标；STL 导出时转换为 **Z-up** 并保持三角形绕序。
- 渲染使用画家算法、背面剔除、深度排序、平光/高光混合和柔和投影；所有 UI 和 3D 均无 OpenGL 依赖，便于跨平台和离屏截图。
- 选择框内部可拖动：移动 / 旋转 / 缩放工具激活时，点击选择框即可开始拖拽，不要求点中细小的叶片。
- 一键生成文档截图：
  ```bash
  python3 run.py --screenshot screenshots/my-shot.png --size 1600x1000
  ```

## 性能

界面在持续交互时自动降低画质：关闭抗锯齿、阴影和轮廓线，简化网格与坐标标签；停止 150ms 后恢复完整画质。重绘按 16ms 节流，草图模式下 3D 背景缓存为 QPixmap，鼠标移动只重绘草图层。

本机离屏基准（M4，示例场景 4,704 个面，1400×900）：

| 场景 | 优化前 | 优化后 |
| --- | --- | --- |
| 静态完整渲染 | ~43 ms | ~34 ms |
| 环绕/拖动交互帧 | ~43 ms | ~15 ms |
| 草图鼠标移动重绘 | ~43 ms | ~1 ms |

静态完整画质仍保留抗锯齿、阴影、轮廓和完整网格，只在停止交互后恢复。

## 测试

```bash
python3 -m unittest discover -s tests -v
```


## 当前边界 / 下一步

这是 v0.11.0 预览。**草图、拉伸/旋转成型/放样、图案/对齐、布尔、抽壳、倒角、文字、推拉、分割、分辨率自适应字体**已经落地，但“123D 的全部功能”仍在按模块继续补齐。当前状态：

| 123D 能力 | 状态 |
| --- | --- |
| 图元、选择、移动、旋转、缩放、复制 | 可用 |
| 草图：矩形、圆形、折线、正六边形、拉伸 | 可用（底面草图；尚无约束/修剪） |
| 圆角 | 可用（长方体、圆柱、圆锥、圆台） |
| 图案：矩形/圆周/镜像，X/Y/Z 九种对齐 | 可用 |
| 布尔：合并 / 相减 / 相交 | 可用（两个实体，≤4000 面） |
| 抽壳：长方体 / 圆柱 | 可用（移除顶面，向内抽壳） |
| 倒角：长方体 | 可用（全部锐边，平直倒角） |
| 三维文字 | 可用（系统字体轮廓、孔洞挖穿、向上拉伸） |
| 推拉 | 可用（顶面，长方体/圆柱/圆锥/圆台/拉伸实体） |
| 分割 | 可用（X/Y/Z 坐标平面，CSG 两半） |
| 旋转成型 | 可用（草图闭合轮廓绕 X/Z 轴 360°） |
| 放样 | 可用（最后两个闭合轮廓、可设高度） |
| 测量、材质、撤销/重做、保存、STL | 可用 |

| 扫掠 | 下一阶段 |
| 逐边圆角、面/边/顶点编辑 | 下一阶段 |

当前点击未实现的功能会显示明确提示，不会假装成功。当前仍缺扫掠、逐边圆角/面/边/顶点编辑和更完整的草图约束。

包含 82 个测试：图元与草图几何、挤出与复合网格序列化、圆角、撤销历史、STL 结构、离屏 UI、工具切换、材质、缓存和截图。

## MCP：让 AI 代理直接建模

Cut-Macker 内置一个 **stdio MCP 服务器**，Claude Code、Codex、Cursor 等客户端可以把自然语言变成真实的建模操作——不加窗口、纯几何内核运行，跑在服务器上也行：

```bash
python -m cutmacker.mcp              # 空模型
python -m cutmacker.mcp part.cutm    # 打开已有工程
```

桌面版也可以从品牌菜单打开 **「MCP 控制面板…」**：里面直接给出启动命令、Claude Code 一行命令和 JSON 配置，每块都能一键复制。

Claude Code 里一行接上：

```bash
claude mcp add cut-macker -- python -m cutmacker.mcp
```

可用工具：`add_primitive`、`transform`、`boolean`、`extrude`、`sweep`、`drill_holes`、`threaded_rod`、`measure`、`export_stl`、`save_project`、`load_project`、**参数化**（`set_parameter` / `list_parameters` / `rebuild`）、`undo` / `redo` 等 20 个；每次建模都进撤销栈，改一个参数就重放特征重建整个模型，STL 导出与 `.cutm` 保存和界面完全一致。详见 [MCP.md](MCP.md)。

## 交流

有问题、想提需求，或者想看看别人怎么用，可以加官方 QQ 群 **1016150102**（Cut-macker官方交流群）：

<img src="docs/assets/img/qq-group.webp" alt="Cut-macker 官方 QQ 群二维码，群号 1016150102" width="240">

## 许可证

本项目以 **GNU General Public License v3.0** 发布，全文见 [LICENSE](LICENSE)。

你可以自由使用、修改和再分发，包括商用；但分发修改后的版本时必须同样以 GPL-3.0 开源并提供对应源代码。安装包内附带同一份 `LICENSE.txt`。

---

由 Zoogle 出品 · 用 Python 3 + PyQt6 制作 · 界面灵感来自 Autodesk 123D Design · 淡紫色主题 · 跨平台
