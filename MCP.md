# MCP：把 Cut-Macker 交给 AI 代理

Cut-Macker 内置一个 **Model Context Protocol** 服务器，走 **stdio + JSON-RPC 2.0**（一行一条消息），和 SolidCraft 的做法一致：AI 代理执行的建模命令就是人点界面时调用的同一套几何内核，不弹窗口、不需要显示器。

```
客户端（Claude Code / Codex / Cursor）
        │  stdio JSON-RPC
        ▼
python -m cutmacker.mcp  ──▶  几何内核（图元 / 草图 / 扫掠 / 孔 / 布尔 / STL）
```

## 启动

```bash
python -m cutmacker.mcp                    # 空模型
python -m cutmacker.mcp 零件.cutm           # 打开已有工程
python -m cutmacker.mcp --help             # 协议说明
```

安装成包之后也可以直接用命令：

```bash
pip install -e .
cut-macker-mcp
```

**用安装包里的桌面程序**（DMG / 安装器）也能起 MCP，不必装 Python：

```bash
# macOS
"/Applications/Cut-Macker.app/Contents/MacOS/Cut-Macker" --mcp
# Windows（安装目录）
"C:\Program Files\Cut-Macker\Cut-Macker.exe" --mcp
```

客户端里把 command 指向这个可执行文件、args 写 `["--mcp"]` 即可。

## 接入客户端

> 桌面版打开品牌菜单 →「MCP 控制面板…」，可以直接复制下面对应的命令和配置。


**Claude Code**

```bash
claude mcp add cut-macker -- python -m cutmacker.mcp
```

**Codex / 其他客户端**（JSON 配置形式）

```json
{
  "mcpServers": {
    "cut-macker": {
      "command": "python",
      "args": ["-m", "cutmacker.mcp"]
    }
  }
}
```

**Cursor**：Settings → MCP → Add new MCP server，类型选 `command`，命令 `python -m cutmacker.mcp`。

## 工具清单

| 工具 | 作用 |
|---|---|
| `list_objects` | 列出对象（尺寸、位置、面数、是否选中） |
| `add_primitive` | 添加 `box` / `cylinder` / `sphere` / `cone` / `torus` / `pyramid` |
| `transform` | 设置位置 / 旋转（度）/ 缩放 |
| `duplicate_object` / `delete_object` | 复制 / 删除 |
| `boolean` | 布尔：`union` / `subtract` / `intersect`（默认替换输入） |
| `extrude` | XZ 平面闭合轮廓拉伸，`points: [[x,z], ...]` |
| `sweep` | 沿 3D 路径扫掠，`path: [[x,y,z], ...]`，可 `closed_path` 成环 |
| `drill_holes` | 打孔：通孔 / 盲孔 / 沉头 / 锥沉头 / 螺纹（`thread_pitch`） |
| `threaded_rod` | 外螺纹圆柱杆 |
| `measure` | 体积与包围盒（mm³ / mm） |
| `export_stl` | 二进制 STL 导出 |
| `save_project` / `load_project` | `.cutm` 工程读写 |
| `list_parameters` | 列出命名参数与求值结果 |
| `set_parameter` | 设置参数（数字或表达式），默认立即重建 |
| `delete_parameter` | 删除参数并重建 |
| `rebuild` | 按当前参数重放所有特征 |
| `undo` / `redo` | 撤销 / 重做（每个工具调用是一步） |

所有尺寸单位都是 **毫米**，坐标系 Y 轴向上，草图落在 XZ 平面。

## 参数化

任何数字参数都可以写成表达式（引用其它参数、`pi`、`sqrt`/`sin`/`max` 等白名单函数），例如：

```json
{"name": "add_primitive", "arguments": {"kind": "box", "params": {"width": "width", "depth": "width", "height": "plate_t"}}}
{"name": "set_parameter", "arguments": {"name": "width", "value": 80}}
```

`set_parameter` 会立刻重放特征、重建模型；换参数不会累积误差，因为实体是重新生成的，不是被拉伸的。特征按**名字**引用对象，所以重建后 id 会变、名字不变。

内置示例：先 `set_parameter` 定义 `width=60`、`wall=2`、`inner="width - 2*wall"`，再让图元和孔用这些名字，之后改 `width` 就能整体缩放。

表达式求值只支持数字、四则运算、幂、取模、括号和白名单函数——**不会执行任何 Python 代码**。

## 一次典型对话

> 「做一个 60×40×8 的底板，四角打 4 个 M4 通孔，中间开一条 50×10 的槽，导出 STL 到 ~/Desktop/plate.stl」

代理会依次调用：

```json
{"name": "add_primitive", "arguments": {"kind": "box", "params": {"width": 60, "height": 8, "depth": 40}}}
{"name": "drill_holes", "arguments": {"id": "…", "holes": [
  {"x": -22, "z": -13, "diameter": 4.5, "thread_pitch": 0.7},
  {"x":  22, "z": -13, "diameter": 4.5, "thread_pitch": 0.7},
  {"x": -22, "z":  13, "diameter": 4.5, "thread_pitch": 0.7},
  {"x":  22, "z":  13, "diameter": 4.5, "thread_pitch": 0.7}]}}
{"name": "export_stl", "arguments": {"path": "~/Desktop/plate.stl"}}
```

## 直接测试服务器

不需要客户端也能验证，一行 `initialize` 一行 `tools/call` 即可：

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"add_primitive","arguments":{"kind":"box","params":{"width":20,"height":10,"depth":20}}}}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/list"}' \
  | python -m cutmacker.mcp
```

## 协议细节

- **传输**：stdio，每条消息一行 JSON，UTF-8。
- **协议版本**：`2025-06-18`（同时接受 `2025-03-26`、`2024-11-05` 客户端的 `initialize`）。
- **方法**：`initialize`、`notifications/initialized`、`ping`、`tools/list`、`tools/call`。
- **错误**：协议错误走 JSON-RPC `error`；工具执行失败返回 `isError: true` 和中文错误文本，代理可以自行纠正参数后重试。
- **状态**：一个服务器进程 = 一个模型 + 一条撤销栈；换模型用 `load_project`，或重启并带上 `.cutm` 路径。
