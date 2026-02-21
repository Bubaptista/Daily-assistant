#!/usr/bin/env python3
"""
Configures Granola MCP server for Claude Code.
"""

import json
import os
import sys
from pathlib import Path

SCRIPT_DIR  = Path(__file__).parent.resolve()
SERVER_PATH = SCRIPT_DIR / "granola_mcp_server.py"
CACHE_PATH  = Path.home() / "Library/Application Support/Granola/cache-v3.json"
CLAUDE_CFG  = Path.home() / ".claude.json"


def main():
    if not CACHE_PATH.exists():
        print(f"❌ Granola cache not found at: {CACHE_PATH}")
        print("   Install Granola from granola.ai and open it at least once.")
        sys.exit(1)

    SERVER_PATH.chmod(0o755)

    config = {}
    if CLAUDE_CFG.exists():
        try:
            with open(CLAUDE_CFG) as f:
                config = json.load(f)
        except Exception:
            config = {}

    config.setdefault("mcpServers", {})["granola"] = {
        "command": "python3",
        "args": [str(SERVER_PATH)],
        "env": {"GRANOLA_CACHE_PATH": str(CACHE_PATH)}
    }

    with open(CLAUDE_CFG, "w") as f:
        json.dump(config, f, indent=2)

    print(f"  ✅ Granola MCP configured → {CLAUDE_CFG}")


if __name__ == "__main__":
    main()
