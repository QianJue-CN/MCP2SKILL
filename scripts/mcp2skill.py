from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from analyze_mcp import collect_source_files, detect_language, find_entry_files, read_dependencies
from extract_tools_py import extract_from_file
from extract_tools_ts import extract_tools_from_ts
from generate_skill import normalize_skill_name
from models import MCPIntermediateRepresentation
from templates.references_md import render_tools_reference
from templates.script_py import render_python_tool_script
from templates.script_ts import render_typescript_tool_script
from templates.skill_md import render_skill_md


def run_pipeline(project: Path, output: Path, name_override: str | None = None) -> Path:
    language = detect_language(project)
    dep_file, deps, server_name, _server_version = read_dependencies(project, language)
    _ = dep_file
    _entries = find_entry_files(project, language)
    source_files = collect_source_files(project, language)

    if language == "unknown":
        raise SystemExit("Unsupported MCP project language. Expected TypeScript/JavaScript/Python")

    tools = []
    if language == "python":
        for rel in source_files:
            p = project / rel
            if p.suffix == ".py":
                tools.extend(t.to_dict() for t in extract_from_file(p, project))
    else:
        for rel in source_files:
            p = project / rel
            if p.suffix.lower() in {".ts", ".tsx", ".js", ".mjs", ".cjs"}:
                source = p.read_text(encoding="utf-8", errors="ignore")
                tools.extend(t.to_dict() for t in extract_tools_from_ts(source, rel))

    srv_name = server_name or project.name
    ir = MCPIntermediateRepresentation(
        server_name=srv_name,
        server_description=f"Converted from MCP project: {srv_name}",
        language=language,  # type: ignore[arg-type]
        dependencies=deps,
        tools=[],
    )

    # 手工写入 tools dict 以复用模板层
    ir_dict = ir.to_dict()
    ir_dict["tools"] = tools

    skill_name = normalize_skill_name(name_override or srv_name)
    root = output.resolve() / skill_name
    scripts_dir = root / "scripts"
    refs_dir = root / "references"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    refs_dir.mkdir(parents=True, exist_ok=True)

    ext = "py" if language == "python" else "mjs"
    for tool in tools:
        tool_name = tool.get("name", "unknown-tool")
        script_name = tool_name.replace("-", "_") + f".{ext}"
        target = scripts_dir / script_name
        impl = tool.get("implementation_source", "")
        if language == "python":
            target.write_text(render_python_tool_script(tool_name, impl), encoding="utf-8")
        else:
            target.write_text(render_typescript_tool_script(tool_name, impl), encoding="utf-8")

    (root / "SKILL.md").write_text(
        render_skill_md(
            skill_name=skill_name,
            skill_description=ir_dict.get("server_description", ""),
            language=language,
            tools=tools,
        ),
        encoding="utf-8",
    )

    (refs_dir / "tools.md").write_text(
        render_tools_reference(server_name=srv_name, language=language, tools=tools),
        encoding="utf-8",
    )

    return root


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert MCP source project to executable SKILL package")
    parser.add_argument("--project", required=True, help="Local MCP project directory")
    parser.add_argument("--output", required=True, help="Output root directory")
    parser.add_argument("--name", help="Optional generated skill name")
    parser.add_argument("--dump-ir", help="Optional path to dump generated IR JSON")
    args = parser.parse_args()

    project = Path(args.project).resolve()
    output = Path(args.output).resolve()

    if not project.exists() or not project.is_dir():
        raise SystemExit(f"Invalid project path: {project}")

    generated_root = run_pipeline(project, output, args.name)

    if args.dump_ir:
        # 仅用于调试：通过 analysis+extract 方式生成可读 IR 片段
        tmp = Path(tempfile.gettempdir())
        debug_ir = {
            "project": str(project),
            "generated": str(generated_root),
        }
        Path(args.dump_ir).write_text(json.dumps(debug_ir, ensure_ascii=False, indent=2), encoding="utf-8")

    print(str(generated_root))


if __name__ == "__main__":
    main()
