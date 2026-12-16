#!/usr/bin/env python3
"""Install the `lt-canon` block into Claude Desktop's config.

    py -3.13 tools/install_mcp_desktop.py            # merge the block; a .bak of the config first
    py -3.13 tools/install_mcp_desktop.py --dry-run  # print the merged config; write nothing

The block is this: the read-only canon MCP server
(wt/mcp_canon/server.py) over the projection (work/canon.db), run with the pinned interpreter
(`py -3.13` on a local machine, `python3` elsewhere). The config is read as JSON, the one entry under
`mcpServers` is set, every other entry is kept, and the file is written back UTF-8 with a
timestamped `.bak` beside it. A second run finds the block current and writes nothing. A config
that is not a JSON object refuses. Build the projection (`py -3.13 -m wt.sqlite_export.build`)
before the first session, and restart Claude Desktop after the write. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SERVER_NAME = "lt-canon"


def default_config_path(system=None, env=None) -> Path:
    """Claude Desktop's config file for this OS (Windows: %APPDATA%\\Claude; macOS: Library;
    else ~/.config/Claude)."""
    system = system or platform.system()
    env = os.environ if env is None else env
    if system == "Windows":
        base = Path(env.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        return base / "Claude" / "claude_desktop_config.json"
    if system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    return Path(env.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "Claude" / "claude_desktop_config.json"


def server_block(repo, db=None, system=None) -> dict:
    """The mcpServers entry: the pinned interpreter for the OS, the server script, the db. The
    paths are spelled in the target OS's own flavour (backslashes for Windows, slashes elsewhere)
    whatever host runs this, so the block reads the same from a Windows keyboard and a POSIX test."""
    system = system or platform.system()
    flavour = PureWindowsPath if system == "Windows" else PurePosixPath
    repo = flavour(str(repo))
    db = flavour(str(db)) if db else repo / "work" / "canon.db"
    server = repo / "wt" / "mcp_canon" / "server.py"
    if system == "Windows":
        return {"command": "py", "args": ["-3.13", str(server), "--db", str(db)]}
    return {"command": "python3", "args": [str(server), "--db", str(db)]}


def merge(config, block, name=SERVER_NAME):
    """(merged, changed). The one entry set under mcpServers; everything else kept. Pure."""
    if not isinstance(config, dict):
        raise ValueError("the config is not a JSON object")
    merged = dict(config)
    servers = dict(merged.get("mcpServers") or {})
    if not isinstance(merged.get("mcpServers", {}), dict):
        raise ValueError("mcpServers is not a JSON object")
    changed = servers.get(name) != block
    servers[name] = block
    merged["mcpServers"] = servers
    return merged, changed


def install(config_path, block, name=SERVER_NAME, dry_run=False, now=None):
    """Read, merge, back up, write. Returns (changed, backup_path_or_None, merged)."""
    p = Path(config_path)
    if p.exists():
        text = p.read_text(encoding="utf-8")
        config = json.loads(text) if text.strip() else {}
    else:
        config = {}
    merged, changed = merge(config, block, name)
    if dry_run or not changed:
        return changed, None, merged
    backup = None
    if p.exists():
        stamp = (now or datetime.now()).strftime("%Y%m%dT%H%M%S")
        backup = p.with_name(p.name + ".bak." + stamp)
        backup.write_bytes(p.read_bytes())
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    return changed, backup, merged


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default=None, help="claude_desktop_config.json (default: this OS's)")
    ap.add_argument("--repo", default=str(ROOT), help="the checkout the server runs from")
    ap.add_argument("--db", default=None, help="the projection (default <repo>/work/canon.db)")
    ap.add_argument("--name", default=SERVER_NAME)
    ap.add_argument("--dry-run", action="store_true", help="print the merged config; write nothing")
    a = ap.parse_args(argv)
    config_path = Path(a.config) if a.config else default_config_path()
    block = server_block(a.repo, a.db)
    try:
        changed, backup, merged = install(config_path, block, a.name, dry_run=a.dry_run)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"REFUSED: {config_path}: {e}")
        return 1
    if a.dry_run:
        print(json.dumps(merged, indent=2))
        print(f"DRY RUN: nothing written to {config_path}" + ("" if changed else " (already current)"))
        return 0
    if not changed:
        print(f"CURRENT: {config_path} already carries {a.name}; nothing written")
        return 0
    print(f"WROTE {a.name} into {config_path}" + (f"; backup {backup}" if backup else " (new file)"))
    db = Path(a.db) if a.db else Path(a.repo) / "work" / "canon.db"
    if not db.exists():
        print(f"NOTE: {db} does not exist yet; build it: py -3.13 -m wt.sqlite_export.build")
    print("Restart Claude Desktop; the lt-canon tools appear in new sessions.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
