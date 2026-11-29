Cut-Macker __VERSION__ 安装说明
=============================

1) macOS（Apple Silicon / Intel）
   Cut-Macker-__VERSION__-macOS-arm64.dmg
   Cut-Macker-__VERSION__-macOS-x86_64.dmg
   - 双击打开，把 Cut-Macker 拖到「应用程序」文件夹即可。
   - 自包含，无需安装 Python 或 PyQt6。
   - 也提供同名 .zip（解压即用，不经过 DMG 挂载）。
   - ad-hoc 签名、未公证，首次打开被拦时：右键 → 打开，或执行
       xattr -dr com.apple.quarantine "/Applications/Cut-Macker.app"

2) Windows 10/11 x64
   Cut-Macker-__VERSION__-Windows-x64-Setup.exe
   - 运行安装程序：创建开始菜单项和卸载入口，可选桌面图标。
   - 自包含，无需安装 Python；未做代码签名，SmartScreen 提示时选「仍要运行」。
   - 免安装版：Cut-Macker-__VERSION__-Windows-x64.zip，解压后运行 Cut-Macker\Cut-Macker.exe。

3) Linux x64
   Cut-Macker-__VERSION__-Linux-x86_64.tar.gz
   -   tar -xzf Cut-Macker-__VERSION__-Linux-x86_64.tar.gz
   -   ./Cut-Macker/Cut-Macker
   - 若报 Qt platform plugin 错误，安装桌面依赖（Debian/Ubuntu）：
       sudo apt install libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0 \
                        libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 \
                        libdbus-1-3 libfontconfig1

4) 校验
   shasum -a 256 -c SHA256SUMS.txt

从源码运行
----------
   python3 -m pip install -r requirements.txt
   python3 run.py

项目文件后缀 .cutm；STL 导出为二进制 STL。
快捷键：K 草图、M 移动、R 旋转、S 缩放、F 适配视图。
