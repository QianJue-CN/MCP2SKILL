from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

from models import MCPIntermediateRepresentation, MCPToolIR, ToolParameter


class PyToolExtractor(ast.NodeVisitor):
    def __init__(self, source: str, rel_file: str):
        self.source = source
        self.rel_file = rel_file
        self.tools: list[MCPToolIR] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        if self._has_tool_decorator(node.decorator_list):
            self.tools.append(self._build_tool(node))
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        if self._has_tool_decorator(node.decorator_list):
            self.tools.append(self._build_tool(node))
        self.generic_visit(node)

    @staticmethod
    def _has_tool_decorator(decorators: list[ast.expr]) -> bool:
        for d in decorators:
            if isinstance(d, ast.Call):
                fn = d.func
                if isinstance(fn, ast.Attribute) and fn.attr == "tool":
                    return True
            if isinstance(d, ast.Attribute) and d.attr == "tool":
                return True
        return False

    def _build_tool(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> MCPToolIR:
        description = ast.get_docstring(node) or ""
        params: list[ToolParameter] = []

        for arg in node.args.args:
            if arg.arg in {"self", "cls", "ctx", "context"}:
                continue
            p_type = self._annotation_to_str(arg.annotation)
            params.append(ToolParameter(name=arg.arg, type=p_type, required=True, description=""))

        impl = ast.get_source_segment(self.source, node) or ""
        return MCPToolIR(
            name=node.name.replace("_", "-"),
            description=description,
            parameters=params,
            implementation_source=impl,
            source_file=self.rel_file,
            helper_functions=[],
        )

    @staticmethod
    def _annotation_to_str(annotation: ast.expr | None) -> str:
        if annotation is None:
            return "any"
        if isinstance(annotation, ast.Name):
            return annotation.id
        if isinstance(annotation, ast.Subscript):
            if isinstance(annotation.value, ast.Name):
                return annotation.value.id
        return "any"


def extract_from_file(path: Path, project_dir: Path) -> list[MCPToolIR]:
    source = path.read_text(encoding="utf-8", errors="ignore")
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    rel = str(path.relative_to(project_dir)).replace("\\", "/")
    extractor = PyToolExtractor(source, rel)
    extractor.visit(tree)
    return extractor.tools


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract MCP Python tools")
    parser.add_argument("--analysis", required=True, help="analysis json path")
    parser.add_argument("--out", required=True, help="IR output json path")
    args = parser.parse_args()

    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    project_dir = Path(analysis["project_path"]).resolve()

    if analysis.get("language") != "python":
        raise SystemExit("analysis language is not python")

    tools: list[MCPToolIR] = []
    for rel in analysis.get("source_files", []):
        p = project_dir / rel
        if p.suffix != ".py":
            continue
        tools.extend(extract_from_file(p, project_dir))

    server_name = analysis.get("server_name") or project_dir.name
    ir = MCPIntermediateRepresentation(
        server_name=server_name,
        server_description=f"Converted from MCP python project: {server_name}",
        language="python",
        dependencies=analysis.get("dependencies", []),
        tools=tools,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ir.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(str(out_path))


if __name__ == "__main__":
    main()
