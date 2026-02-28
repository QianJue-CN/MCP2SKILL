from __future__ import annotations

from typing import Any


def render_tools_reference(server_name: str, language: str, tools: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    lines.append(f"# Tools Reference: {server_name}")
    lines.append("")
    lines.append(f"- Source language: `{language}`")
    lines.append(f"- Tool count: `{len(tools)}`")
    lines.append("")

    if not tools:
        lines.append("No tools extracted.")
        lines.append("")
        return "\n".join(lines)

    for tool in tools:
        lines.append(f"## {tool.get('name', 'unknown-tool')}")
        lines.append("")
        lines.append(tool.get("description") or "No description")
        lines.append("")
        lines.append("### Parameters")
        params = tool.get("parameters", [])
        if params:
            for p in params:
                req = "required" if p.get("required", True) else "optional"
                lines.append(
                    f"- `{p.get('name', 'param')}`: `{p.get('type', 'string')}` ({req}) - {p.get('description', '')}"
                )
        else:
            lines.append("- none")
        lines.append("")
        lines.append("### Source")
        lines.append(f"- file: `{tool.get('source_file', '')}`")
        lines.append("")

    return "\n".join(lines).strip() + "\n"
