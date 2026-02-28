from __future__ import annotations

from typing import Any


def render_skill_md(
    skill_name: str,
    skill_description: str,
    language: str,
    tools: list[dict[str, Any]],
) -> str:
    tool_names = ", ".join(t["name"] for t in tools) if tools else "none"

    lines: list[str] = []
    lines.append("---")
    lines.append(f"name: {skill_name}")
    lines.append(
        "description: "
        + f"Converted from MCP ({language}). Provides tools: {tool_names}."
    )
    lines.append("category: skill-management")
    lines.append("tags: [mcp, skill-conversion, generated]")
    lines.append("---")
    lines.append("")
    lines.append(f"# {skill_name}")
    lines.append("")
    lines.append(skill_description or "Generated skill package converted from MCP source code.")
    lines.append("")
    lines.append("## Available Tools")
    lines.append("")

    ext = "py" if language == "python" else "mjs"

    if not tools:
        lines.append("No tools were extracted.")
    else:
        for tool in tools:
            lines.append(f"### {tool['name']}")
            lines.append(tool.get("description") or "No description")
            lines.append("")
            lines.append("**Usage:**")
            lines.append(f"Run `scripts/{tool['name'].replace('-', '_')}.{ext}`")
            lines.append("")
            params = tool.get("parameters", [])
            if params:
                lines.append("**Parameters:**")
                for p in params:
                    req = "required" if p.get("required", True) else "optional"
                    p_desc = p.get("description", "")
                    lines.append(f"- `{p['name']}` ({p.get('type', 'string')}, {req}): {p_desc}")
            else:
                lines.append("**Parameters:** none")
            lines.append("")

    return "\n".join(lines).strip() + "\n"
