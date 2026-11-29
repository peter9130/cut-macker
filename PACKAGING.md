# Cut-Macker 打包与发布

## 自动发布（推荐）

推一个 `v*` tag，[`Release`](../.github/workflows/release.yml) 会在四台 runner 上构建原生包并发布到 GitHub Releases：

```bash
git tag -a v0.13.3 -m "Cut-Macker 0.13.3"
git push origin v0.13.3
```

流程：`meta`（从 tag 取版本）→ `test`（单元测试）→ 并行构建 → `release`（拼装 `SHA256SUMS.txt`、`README-packaging.txt` 并上传）。

也可以在 Actions 页面手动 `Run workflow`：默认只构建不上传；勾选 `publish` 才会发布到 `v<pyproject 版本>` 对应的 Release（该 tag 必须已存在）。

## 产物

| 文件 | 平台 | 构建方式 |
| --- | --- | --- |
| `Cut-Macker-<ver>-macOS-arm64.dmg` | macOS Apple Silicon | PyInstaller `.app` + ad-hoc 签名 + `hdiutil` 镜像（内含 Applications 快捷方式） |
| `Cut-Macker-<ver>-macOS-arm64.zip` | macOS Apple Silicon | 同名 `.app` 的 zip，给脚本/免挂载场景 |
| `Cut-Macker-<ver>-macOS-x86_64.dmg` / `.zip` | macOS Intel | 同上 |
| `Cut-Macker-<ver>-Windows-x64-Setup.exe` | Windows 10/11 x64 | Inno Setup 安装程序（开始菜单、卸载项、可选桌面图标） |
| `Cut-Macker-<ver>-Windows-x64.zip` | Windows 10/11 x64 | 绿色版目录包 |
| `Cut-Macker-<ver>-Linux-x86_64.tar.gz` | Linux x64 | PyInstaller 目录包 |
| `SHA256SUMS.txt` / `README-packaging.txt` | 通用 | 由 workflow 生成 |

## 本地复现

```bash
python3.13 -m venv .build-venv313
.build-venv313/bin/pip install -r requirements.txt pyinstaller pillow

# macOS（产物在 release/）
PATH="$PWD/.build-venv313/bin:$PATH" packaging/build_macos.sh 0.13.2 arm64

# Linux（在 Linux 上跑）
packaging/build_linux.sh 0.13.2

# Windows（PowerShell，需要 Inno Setup 6 的 ISCC.exe）
./packaging/build_windows.ps1 -Version 0.13.2
```

`build/`、`release/`、`.build-venv313/` 都在 `.gitignore` 里。

## 应用图标

图标是代码画的，不是二进制资源：`cutmacker/appicon.py` 用 `QPainter` 在 256 单位网格上绘制立方体，`packaging/make_icon.py` 再按需导出 1024 px PNG、macOS `.iconset` 和 Windows `.ico`（用 `QImage` 绘制，所以无需 GUI，可在 CI 里跑）。

## 注意事项

- macOS 包为 ad-hoc 签名、**未公证**：首次打开需右键 →「打开」，或 `xattr -dr com.apple.quarantine "/Applications/Cut-Macker.app"`。
- Windows / Linux 包未做代码签名。
- Linux 包在 Ubuntu 22.04 上构建（glibc 2.35），需要 glibc ≥ 2.35 的发行版；若缺 Qt 平台插件，见包内 `README.txt` 的依赖列表。
- 版本号唯一来源是 `pyproject.toml` 的 `version`，发版时记得和 tag 对齐。
