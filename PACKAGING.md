# Cut-Macker 0.13.2 打包说明

## 产物

| 文件 | 平台 | 类型 |
| --- | --- | --- |
| `dist/Cut-Macker-0.13.2-macOS-arm64.zip` | macOS Apple Silicon | 自包含 `.app` |
| `dist/Cut-Macker-0.13.2-Windows-source.zip` | Windows 10/11 x64 | 源码运行包 + 自动装依赖 |
| `dist/Cut-Macker-0.13.2-Linux-source.tar.gz` | Linux x64/arm64 | 源码运行包 + 自动装依赖 |

`dist/SHA256SUMS.txt` 为校验值。

## macOS

使用 Python 3.13 + PyInstaller 6.22.3 构建，arm64。已做 ad-hoc 签名，未公证。
首次打开如被 Gatekeeper 拦截：右键 → 打开；或：

```bash
xattr -dr com.apple.quarantine "/Applications/Cut-Macker.app"
```

## Windows / Linux

当前构建机为 macOS，无法原生生成 Windows `.exe` 或 Linux 二进制，因此提供源码运行包。首次启动脚本会创建 `.venv` 并安装 PyQt6。要求 Python 3.10+；Linux 还需 `python3-venv`。

- Windows：解压后双击 `Start-Cut-Macker.bat`
- Linux：`chmod +x start-cut-macker.sh && ./start-cut-macker.sh`

## 重新构建 macOS 包

```bash
python3.13 -m venv .build-venv
.build-venv/bin/pip install PyQt6 PyInstaller
PYINSTALLER_CONFIG_DIR=/tmp/pyinstaller-cutmacker \
  .build-venv/bin/pyinstaller --noconfirm --clean --windowed \
  --name Cut-Macker --icon <icon.icns> \
  --osx-bundle-identifier com.cutmacker.design run.py
```
