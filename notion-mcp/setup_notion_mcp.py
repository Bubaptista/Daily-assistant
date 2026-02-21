#!/usr/bin/env python3
"""
Configures Notion MCP server for Claude Code.
Reads NOTION_TOKEN from environment — never stores it in plaintext.
"""

import json
import os
import sys
from pathlib import Path

SCRIPT_DIR  = Path(__file__).parent.resolve()
SERVER_PATH = SCRIPT_DIR / "notion_mcp_server.py"
CLAUDE_CFG  = Path.home() / ".claude.json"
TOKEN       = os.environ.get("NOTION_TOKEN", "")


def main():
    if not TOKEN:
        print("❌ NOTION_TOKEN not set.")
        print("   Run: export NOTION_TOKEN=your_token")
        sys.exit(1)

    SERVER_PATH.chmod(0o755)

    config = {}
    if CLAUDE_CFG.exists():
        try:
            with open(CLAUDE_CFG) as f:
                config = json.load(f)
        except Exception:
            config = {}

    config.setdefault("mcpServers", {})["notion"] = {
        "command": "python3",
        "args": [str(SERVER_PATH)],
        "env": {"NOTION_TOKEN": TOKEN}
    }

    with open(CLAUDE_CFG, "w") as f:
        json.dump(config, f, indent=2)

    print(f"  ✅ Notion MCP configured → {CLAUDE_CFG}")


if __name__ == "__main__":
    main()
