Cut-Macker **__VERSION__** —— 用 Python 3 + PyQt6 写的淡紫色中文 3D 建模工作台，界面接近 Autodesk 123D Design。

## 下载

| 平台 | 文件 | 说明 |
|---|---|---|
| macOS Apple Silicon | `Cut-Macker-__VERSION__-macOS-arm64.dmg` | 打开后把 Cut-Macker 拖进「应用程序」；ad-hoc 签名，未公证 |
| macOS Intel | `Cut-Macker-__VERSION__-macOS-x86_64.dmg` | 同上，Intel Mac 用 |
| Windows 10/11 x64 | `Cut-Macker-__VERSION__-Windows-x64-Setup.exe` | 安装程序：开始菜单 + 卸载项，可选桌面图标 |
| Linux x64 | `Cut-Macker-__VERSION__-Linux-x86_64.tar.gz` | 解压后 `./Cut-Macker/Cut-Macker` |
| 免安装版 | `...-macOS-*.zip`、`...-Windows-x64.zip` | 不想安装时用压缩包，解压即运行 |
| 校验 | `SHA256SUMS.txt` | `shasum -a 256 -c SHA256SUMS.txt` |
| 说明 | `README-packaging.txt` | 安装 / 运行时依赖说明 |

> macOS 首次打开若提示「无法验证开发者」：右键 → 打开，或执行
> `xattr -dr com.apple.quarantine "/Applications/Cut-Macker.app"`。
> Linux 若缺少 Qt 平台插件，见 `Cut-Macker/README.txt` 里的依赖列表。

## 这一版能做什么

- **纯 QPainter 软渲染**：不需要 OpenGL，兼容老显卡和远程桌面；Y-up、单位 mm。
- **扫掠 / 打孔 / 螺纹**：草图轮廓沿直线、圆弧或螺旋路径扫掠成实体；顶面孔特征支持通孔、盲孔、沉头、锥沉头与近似螺纹。
- **参数化**：命名参数 + 表达式（AST 白名单，不执行代码），改参数按特征日志重建整个模型，`.cutm` 保存参数与特征。
- **建模链路**：6 种图元 → 2D 草图（矩形 / 圆 / 折线 / 多边形）→ 拉伸 / 旋转成型 / 放样 → 图案（矩形 / 圆周 / 镜像）、对齐、布尔（合并 / 相减 / 相交）、抽壳、圆角、倒角、三维文字、顶面推拉、平面分割。
- **编辑**：选择 / 框选、移动 / 旋转 / 缩放、XYZ 轴向拖拽手柄（移动为箭头、缩放为方块，拖动单轴只改变该轴）、材质、测量。
- **草图拉伸轴**：选中保留草图后画布上出现一根向上的绿色手柄，往上拖即可按高度拉伸成实体。
- **界面**：无边框 16 px 圆角中文窗口、View Cube、右侧设计面板、底部上下文工具条；字体按屏幕高度 92%–122% 自动缩放，`--ui-scale` 可覆盖。
- **文件**：`.cutm` 工程保存 / 打开、二进制 STL 导出、撤销重做。
- **自动更新**：启动后静默检查 GitHub Releases，确认后下载并用 `SHA256SUMS.txt` 校验，再按平台安装重启。
- **国内网络**：更新检查先读官网 `update/latest.json`（读不到再回退 GitHub API），下载依次尝试直连与镜像，并始终用 SHA-256 校验；全部失败时弹窗提供手动下载入口。
- **性能**：BSP 排序 + 渲染缓存、交互节流、草图底图缓存。

## 安装包由 CI 构建

三个平台的原生包由 GitHub Actions 在 tag 推送时构建：[`.github/workflows/release.yml`](https://github.com/peter9130/cut-macker/blob/master/.github/workflows/release.yml)。
macOS 出 DMG（PyInstaller `.app` + ad-hoc 签名 + hdiutil 镜像），Windows 出 Inno Setup 安装程序，Linux 出 PyInstaller 目录包。

## 快捷键

`K` 草图 · `M` 移动 · `R` 旋转 · `S` 缩放 · `F` 适配视图 · `Ctrl+Z / Shift+Ctrl+Z` 撤销重做

## 已知限制

- 尚无扫掠、逐边圆角、面 / 边 / 顶点直接编辑、草图约束、任意草图平面与任意旋转轴。
- macOS 包未公证（无 Apple Developer 账号），需右键打开；Windows / Linux 未做代码签名。
- 源码与截图见仓库 [README](https://github.com/peter9130/cut-macker#readme)。
