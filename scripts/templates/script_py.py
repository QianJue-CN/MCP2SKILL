from __future__ import annotations


def render_python_tool_script(tool_name: str, implementation_source: str = "") -> str:
    safe_name = tool_name.replace("-", "_")
    impl = implementation_source.strip() or "# TODO: manual port required"

    return f'''#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import traceback


def run(**kwargs):
    """Auto-generated from MCP tool: {tool_name}"""
{indent_block(impl, 4)}


def main():
    parser = argparse.ArgumentParser(description="Generated tool script: {tool_name}")
    parser.add_argument("--input", help="JSON input payload")
    args, unknown = parser.parse_known_args()

    payload = {{}}
    if args.input:
        payload = json.loads(args.input)

    try:
        result = run(**payload)
        print(json.dumps({{"ok": True, "tool": "{safe_name}", "result": result}}, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({{"ok": False, "tool": "{safe_name}", "error": str(exc), "traceback": traceback.format_exc()}}, ensure_ascii=False))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
'''


def indent_block(text: str, spaces: int) -> str:
    pad = " " * spaces
    lines = text.splitlines() or ["pass"]
    return "\n".join((pad + ln) if ln.strip() else pad for ln in lines)
