"""Run queries with an existing local WeChat CLI and UTF-8 input and output."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


QUERY_COMMANDS = {
    "--help", "--version", "contacts", "export", "favorites", "history",
    "members", "new-messages", "search", "sessions", "stats", "unread",
}


def find_project_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "entry.py").is_file() and (parent / "wechat_cli").is_dir():
            return parent
    return None


def is_query_command(cli_args: list[str]) -> bool:
    remaining = cli_args
    while remaining and remaining[0].split("=", 1)[0] == "--config":
        step = 1 if "=" in remaining[0] else 2
        remaining = remaining[step:]
    return bool(remaining) and remaining[0] in QUERY_COMMANDS


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, help="Path to the configured WeChat CLI project")
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--summary", action="store_true", help="Print counts instead of JSON content")
    parser.add_argument("cli_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    cli_args = args.cli_args
    if cli_args and cli_args[0] == "--":
        cli_args = cli_args[1:]
    if not cli_args:
        parser.error("provide CLI arguments after --")
    if not is_query_command(cli_args):
        parser.error("only query, statistics and export commands are supported")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    configured_root = os.environ.get("WECHAT_CLI_ROOT")
    root = args.root or (Path(configured_root) if configured_root else find_project_root())
    if root is None:
        parser.error("set --root or WECHAT_CLI_ROOT to the configured CLI project")
    root = root.expanduser().resolve()
    python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    entry = root / "entry.py"
    if not python.is_file() or not entry.is_file():
        parser.error(f"local virtualenv or entry.py missing under {root}")
    output = args.output.expanduser().resolve() if args.output else None
    if output and output.exists() and not args.overwrite:
        parser.error("output exists; choose another path or explicitly use --overwrite")
    env = os.environ.copy()
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    try:
        result = subprocess.run(
            [str(python), str(entry), *cli_args],
            cwd=root, env=env, capture_output=True, timeout=args.timeout,
            encoding="utf-8", errors="strict", check=False,
        )
    except subprocess.TimeoutExpired:
        print(f"WeChat CLI timed out after {args.timeout:g}s; child stopped.", file=sys.stderr)
        return 124
    except (OSError, UnicodeError) as exc:
        print(f"WeChat CLI launch/decode failed: {exc}", file=sys.stderr)
        return 1
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")
    if result.returncode:
        if result.stdout:
            print(result.stdout, file=sys.stderr, end="")
        return result.returncode
    payload = None
    if args.summary:
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError:
            print("--summary requires JSON stdout; no output file written.", file=sys.stderr)
            return 2
    try:
        if output:
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("w" if args.overwrite else "x", encoding="utf-8", newline="") as handle:
                handle.write(result.stdout)
    except OSError as exc:
        print(f"Cannot save CLI output: {exc}", file=sys.stderr)
        return 1
    if args.summary:
        info = {"output": str(output) if output else None}
        if isinstance(payload, list):
            info["item_count"] = len(payload)
        elif isinstance(payload, dict):
            for key in ("count", "offset", "limit", "member_count", "is_group", "total"):
                if key in payload:
                    info[key] = payload[key]
            for key in ("messages", "results", "members"):
                if isinstance(payload.get(key), list):
                    info[key + "_length"] = len(payload[key])
            info["failure_count"] = len(payload.get("failures") or [])
        else:
            info["json_type"] = type(payload).__name__
        print(json.dumps(info, ensure_ascii=False, indent=2))
    elif output:
        print(json.dumps({"output": str(output), "bytes": output.stat().st_size}, ensure_ascii=False))
    else:
        print(result.stdout, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
