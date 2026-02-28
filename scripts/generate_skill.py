from __future__ import annotations

import argparse
import json
from pathlib import Path

from templates.references_md import render_tools_reference
from templates.script_py import render_python_tool_script
from templates.script_ts import render_typescript_tool_script
from templates.skill_md import render_skill_md


def normalize_skill_name(name: str) -> str:
    cleaned = name.strip().lower().replace(" ", "-").replace("_", "-")
    return "".join(ch for ch in cleaned if ch.isalnum() or ch == "-") or "generated-skill"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate skill package from MCP IR")
    parser.add_argument("--ir", required=True, help="Path to intermediate representation JSON")
    parser.add_argument("--output", required=True, help="Output root directory")
    parser.add_argument("--name", help="Override skill name")
    args = parser.parse_args()

    ir = json.loads(Path(args.ir).read_text(encoding="utf-8"))

    server_name = ir.get("server_name") or "generated-skill"
    skill_name = normalize_skill_name(args.name or server_name)
    language = ir.get("language", "unknown")
    tools = ir.get("tools", [])

    root = Path(args.output).resolve() / skill_name
    scripts_dir = root / "scripts"
    refs_dir = root / "references"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    refs_dir.mkdir(parents=True, exist_ok=True)

    ext = "py" if language == "python" else "mjs"

    for tool in tools:
        tool_name = tool.get("name", "unknown-tool")
        filename = tool_name.replace("-", "_") + f".{ext}"
        target = scripts_dir / filename
        implementation = tool.get("implementation_source", "")

        if language == "python":
            content = render_python_tool_script(tool_name=tool_name, implementation_source=implementation)
        else:
            content = render_typescript_tool_script(tool_name=tool_name, implementation_source=implementation)

        target.write_text(content, encoding="utf-8")

    skill_md = render_skill_md(
        skill_name=skill_name,
        skill_description=ir.get("server_description", ""),
        language=language,
        tools=tools,
    )
    (root / "SKILL.md").write_text(skill_md, encoding="utf-8")

    tools_ref = render_tools_reference(server_name=server_name, language=language, tools=tools)
    (refs_dir / "tools.md").write_text(tools_ref, encoding="utf-8")

    print(str(root))


if __name__ == "__main__":
    main()
