from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from models import MCPIntermediateRepresentation, MCPToolIR, ToolParameter


TOOL_CONST_PATTERN = re.compile(
    r"const\s+(?P<const_name>[A-Za-z0-9_]+)\s*=\s*\{\s*"
    r"name\s*:\s*[\"'](?P<name>[^\"']+)[\"']\s*,\s*"
    r"description\s*:\s*[\"'](?P<description>[^\"']*)[\"']\s*,\s*"
    r"inputSchema\s*:\s*(?P<input_schema>\{.*?\})\s*\}\s*;",
    re.DOTALL,
)

TOOLS_ARRAY_PATTERN = re.compile(r"const\s+tools\s*:\s*Tool\[\]\s*=\s*\[", re.DOTALL)

PROPERTY_PATTERN = re.compile(
    r"(?P<key>[a-zA-Z_][a-zA-Z0-9_]*)\s*:\s*\{\s*"
    r"type\s*:\s*[\"'](?P<type>[^\"']+)[\"']\s*,\s*"
    r"description\s*:\s*[\"'](?P<description>[^\"']*)[\"']",
    re.DOTALL,
)

REQUIRED_PATTERN = re.compile(r"required\s*:\s*\[(?P<items>.*?)\]", re.DOTALL)

SWITCH_CASE_PATTERN = re.compile(
    r"case\s+[\"'](?P<tool_name>[^\"']+)[\"']\s*:\s*\{"
    r"(?P<case_body>.*?)"
    r"return\s+await\s+(?P<handler_name>[a-zA-Z_][a-zA-Z0-9_]*)\s*\((?P<call_args>.*?)\)\s*;"
    r"\s*\}",
    re.DOTALL,
)

DESTRUCTURE_ARGS_PATTERN = re.compile(r"const\s*\{(?P<args>.*?)\}\s*=\s*request\.params\.arguments", re.DOTALL)

HANDLER_FUNC_PATTERN = r"async\s+function\s+{name}\s*\((?P<params>.*?)\)\s*\{{(?P<body>.*?)\n\}}"


# 兼容旧版 registerTool/tool 形式
REGISTER_TOOL_PATTERN = re.compile(
    r"(?:\w+\.)?(?:registerTool|tool)\s*\(\s*['\"](?P<name>[^'\"]+)['\"](?P<body>.*?)\)\s*;",
    re.DOTALL,
)
DESCRIPTION_PATTERN = re.compile(r"description\s*:\s*['\"](?P<desc>[^'\"]+)['\"]", re.DOTALL)
PARAM_KEY_PATTERN = re.compile(r"(?P<key>[a-zA-Z_][a-zA-Z0-9_]*)\s*:\s*z\.(?P<type>[a-zA-Z]+)\s*\(")


def _split_arg_list(text: str) -> list[str]:
    items: list[str] = []
    for raw in text.split(","):
        name = raw.strip()
        if not name:
            continue
        name = name.split("=", 1)[0].strip()
        if name:
            items.append(name)
    return items


def _extract_balanced_block(text: str, start_idx: int, open_ch: str, close_ch: str) -> tuple[str, int] | None:
    if start_idx < 0 or start_idx >= len(text) or text[start_idx] != open_ch:
        return None

    depth = 0
    for i in range(start_idx, len(text)):
        ch = text[i]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return text[start_idx : i + 1], i + 1
    return None


def _extract_inline_tool_objects(source: str) -> list[str]:
    m = TOOLS_ARRAY_PATTERN.search(source)
    if not m:
        return []

    array_start = source.find("[", m.end() - 1)
    if array_start < 0:
        return []

    array_block = _extract_balanced_block(source, array_start, "[", "]")
    if not array_block:
        return []

    array_text, _ = array_block
    objects: list[str] = []
    i = 0
    while i < len(array_text):
        if array_text[i] == "{":
            obj = _extract_balanced_block(array_text, i, "{", "}")
            if obj:
                obj_text, next_i = obj
                objects.append(obj_text)
                i = next_i
                continue
        i += 1

    return objects


def _extract_input_schema_from_object(tool_object_text: str) -> str:
    key_match = re.search(r"inputSchema\s*:\s*\{", tool_object_text)
    if not key_match:
        return ""

    brace_start = tool_object_text.find("{", key_match.start())
    if brace_start < 0:
        return ""

    schema_block = _extract_balanced_block(tool_object_text, brace_start, "{", "}")
    if not schema_block:
        return ""

    schema_text, _ = schema_block
    return schema_text


def _extract_input_schema_fields(input_schema: str) -> tuple[list[ToolParameter], set[str]]:
    required_names: set[str] = set()
    req_match = REQUIRED_PATTERN.search(input_schema)
    if req_match:
        quoted = re.findall(r"['\"]([^'\"]+)['\"]", req_match.group("items"))
        required_names = set(quoted)

    params: list[ToolParameter] = []
    for pm in PROPERTY_PATTERN.finditer(input_schema):
        key = pm.group("key")
        params.append(
            ToolParameter(
                name=key,
                type=pm.group("type"),
                required=(key in required_names) if required_names else True,
                description=pm.group("description"),
            )
        )
    return params, required_names


def _extract_handler_map(source: str) -> dict[str, tuple[str, list[str], list[str]]]:
    """tool_name -> (handler_name, destructured_arg_names, call_arg_names)"""
    mapping: dict[str, tuple[str, list[str], list[str]]] = {}

    for cm in SWITCH_CASE_PATTERN.finditer(source):
        tool_name = cm.group("tool_name")
        handler_name = cm.group("handler_name")
        call_args = _split_arg_list(cm.group("call_args"))

        case_body = cm.group("case_body")
        destructured: list[str] = []
        dm = DESTRUCTURE_ARGS_PATTERN.search(case_body)
        if dm:
            destructured = _split_arg_list(dm.group("args"))

        mapping[tool_name] = (handler_name, destructured, call_args)

    return mapping


def _extract_handler_source(source: str, handler_name: str) -> str:
    p = re.compile(HANDLER_FUNC_PATTERN.format(name=re.escape(handler_name)), re.DOTALL)
    m = p.search(source)
    if not m:
        return ""
    params = m.group("params")
    body = m.group("body")
    return f"async function {handler_name}({params}) {{{body}\n}}"


def _extract_tools_from_amap_style(source: str, rel_file: str) -> list[MCPToolIR]:
    tools: list[MCPToolIR] = []
    handler_map = _extract_handler_map(source)

    for m in TOOL_CONST_PATTERN.finditer(source):
        tool_name = m.group("name")
        description = m.group("description")
        input_schema = m.group("input_schema")

        params, _required = _extract_input_schema_fields(input_schema)

        implementation_source = ""
        if tool_name in handler_map:
            handler_name, destructured_args, call_args = handler_map[tool_name]
            handler_src = _extract_handler_source(source, handler_name)
            if handler_src:
                arg_names = destructured_args or call_args
                pull_args = "\n".join([f"const {n} = input.{n};" for n in arg_names])
                invoke = ", ".join(call_args)
                implementation_source = (
                    "const AMAP_MAPS_API_KEY = process.env.AMAP_MAPS_API_KEY;\n"
                    "if (!AMAP_MAPS_API_KEY) { throw new Error('AMAP_MAPS_API_KEY environment variable is not set'); }\n"
                    f"{handler_src}\n"
                    f"{pull_args}\n"
                    f"return await {handler_name}({invoke});"
                )

        tools.append(
            MCPToolIR(
                name=tool_name,
                description=description,
                parameters=params,
                implementation_source=implementation_source,
                source_file=rel_file,
                helper_functions=[],
            )
        )

    return tools


def _extract_tools_from_inline_array_style(source: str, rel_file: str) -> list[MCPToolIR]:
    tools: list[MCPToolIR] = []

    for obj_text in _extract_inline_tool_objects(source):
        name_match = re.search(r"name\s*:\s*['\"](?P<name>[^'\"]+)['\"]", obj_text)
        desc_match = re.search(r"description\s*:\s*['\"](?P<desc>[^'\"]*)['\"]", obj_text)
        if not name_match:
            continue

        input_schema = _extract_input_schema_from_object(obj_text)
        params: list[ToolParameter] = []
        if input_schema:
            params, _required = _extract_input_schema_fields(input_schema)

        tools.append(
            MCPToolIR(
                name=name_match.group("name"),
                description=desc_match.group("desc") if desc_match else "",
                parameters=params,
                implementation_source="",
                source_file=rel_file,
                helper_functions=[],
            )
        )

    return tools


def extract_tools_from_ts(source: str, rel_file: str) -> list[MCPToolIR]:
    """先尝试解析 AMap 这类工具常量 + switch-case 分发，再回退旧规则。"""
    amap_tools = _extract_tools_from_amap_style(source, rel_file)
    if amap_tools:
        return amap_tools

    inline_tools = _extract_tools_from_inline_array_style(source, rel_file)
    if inline_tools:
        return inline_tools

    tools: list[MCPToolIR] = []
    for m in REGISTER_TOOL_PATTERN.finditer(source):
        name = m.group("name")
        body = m.group("body")

        desc_match = DESCRIPTION_PATTERN.search(body)
        description = desc_match.group("desc") if desc_match else ""

        parameters: list[ToolParameter] = []
        for pm in PARAM_KEY_PATTERN.finditer(body):
            parameters.append(
                ToolParameter(
                    name=pm.group("key"),
                    type=pm.group("type"),
                    required=True,
                    description="",
                )
            )

        impl_source = m.group(0)
        tools.append(
            MCPToolIR(
                name=name,
                description=description,
                parameters=parameters,
                implementation_source=impl_source,
                source_file=rel_file,
                helper_functions=[],
            )
        )

    return tools


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract MCP TypeScript/JavaScript tools")
    parser.add_argument("--analysis", required=True, help="analysis json path")
    parser.add_argument("--out", required=True, help="IR output json path")
    args = parser.parse_args()

    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    project_dir = Path(analysis["project_path"]).resolve()
    language = analysis.get("language")
    if language not in {"typescript", "javascript"}:
        raise SystemExit("analysis language is not typescript/javascript")

    tools: list[MCPToolIR] = []
    for rel in analysis.get("source_files", []):
        p = project_dir / rel
        if p.suffix.lower() not in {".ts", ".tsx", ".js", ".mjs", ".cjs"}:
            continue
        source = p.read_text(encoding="utf-8", errors="ignore")
        rel_file = str(p.relative_to(project_dir)).replace("\\", "/")
        tools.extend(extract_tools_from_ts(source, rel_file))

    server_name = analysis.get("server_name") or project_dir.name
    ir = MCPIntermediateRepresentation(
        server_name=server_name,
        server_description=f"Converted from MCP {language} project: {server_name}",
        language=language,
        dependencies=analysis.get("dependencies", []),
        tools=tools,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ir.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(str(out_path))


if __name__ == "__main__":
    main()
