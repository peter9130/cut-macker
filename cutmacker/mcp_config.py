"""How an MCP client should launch Cut-Macker.

Kept Qt-free so the strings can be unit-tested and reused by the panel, the CLI
help and the docs.

The frozen desktop build runs the server straight from its own executable
(``Cut-Macker --mcp``); a source checkout launches ``python -m cutmacker.mcp``.
"""

from __future__ import annotations

import json
import sys

SERVER_KEY = "cut-macker"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def server_argv(executable: str | None = None) -> list[str]:
    """Argv that starts the stdio MCP server."""
    exe = executable or sys.executable
    if is_frozen():
        return [exe, "--mcp"]
    return [exe, "-m", "cutmacker.mcp"]


def server_command(executable: str | None = None) -> str:
    """Human-readable one-liner, quoted so it can be pasted into a shell."""
    argv = server_argv(executable)
    return " ".join(f'"{part}"' if " " in part else part for part in argv)


def client_config(executable: str | None = None) -> dict:
    """The ``mcpServers`` fragment most clients accept verbatim."""
    argv = server_argv(executable)
    return {"mcpServers": {SERVER_KEY: {"command": argv[0], "args": argv[1:]}}}


def client_config_json(executable: str | None = None) -> str:
    return json.dumps(client_config(executable), ensure_ascii=False, indent=2)


def claude_line(executable: str | None = None) -> str:
    """``claude mcp add`` invocation for Claude Code."""
    argv = server_argv(executable)
    return "claude mcp add " + SERVER_KEY + " -- " + " ".join(argv)


def tool_names() -> list[str]:
    from .mcp import TOOLS

    return [tool["name"] for tool in TOOLS]


def tool_count() -> int:
    return len(tool_names())
