"""MCP connection strings shown in the control panel."""

from __future__ import annotations

import json
import sys
import unittest

from cutmacker import mcp_config


class McpConfigTests(unittest.TestCase):
    def test_source_mode_uses_module(self):
        argv = mcp_config.server_argv("/usr/bin/python3")
        self.assertEqual(argv, ["/usr/bin/python3", "-m", "cutmacker.mcp"])
        self.assertEqual(mcp_config.server_command("/usr/bin/python3"), "/usr/bin/python3 -m cutmacker.mcp")

    def test_frozen_mode_uses_executable_flag(self):
        original = getattr(sys, "frozen", None)
        sys.frozen = True  # type: ignore[attr-defined]
        try:
            exe = "/Users/me/My Apps/Cut-Macker.app/Contents/MacOS/Cut-Macker"
            argv = mcp_config.server_argv(exe)
            self.assertEqual(argv, [exe, "--mcp"])
            # Paths with spaces must be quoted for shell pasting.
            self.assertIn('"/Users/me/My Apps/Cut-Macker.app', mcp_config.server_command(exe))
        finally:
            if original is None:
                del sys.frozen  # type: ignore[attr-defined]
            else:
                sys.frozen = original  # type: ignore[attr-defined]

    def test_client_config_shape(self):
        config = mcp_config.client_config("/opt/python")
        self.assertEqual(list(config), ["mcpServers"])
        server = config["mcpServers"]["cut-macker"]
        self.assertEqual(server["command"], "/opt/python")
        self.assertEqual(server["args"], ["-m", "cutmacker.mcp"])
        parsed = json.loads(mcp_config.client_config_json("/opt/python"))
        self.assertEqual(parsed, config)

    def test_claude_line(self):
        line = mcp_config.claude_line("/opt/python")
        self.assertTrue(line.startswith("claude mcp add cut-macker -- "))
        self.assertIn("-m cutmacker.mcp", line)

    def test_tool_list_matches_server(self):
        from cutmacker.mcp import TOOLS

        self.assertEqual(mcp_config.tool_names(), [tool["name"] for tool in TOOLS])
        self.assertEqual(mcp_config.tool_count(), len(TOOLS))
        self.assertGreaterEqual(mcp_config.tool_count(), 20)


if __name__ == "__main__":
    unittest.main()
