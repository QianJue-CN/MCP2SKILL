from __future__ import annotations


def render_typescript_tool_script(tool_name: str, implementation_source: str = "") -> str:
    safe_name = tool_name.replace("-", "_")
    impl = implementation_source.strip() or "// TODO: manual port required\nreturn { message: 'manual port required' };"

    return f'''#!/usr/bin/env node

async function run(input = {{}}) {{
{indent_block(impl, 2)}
}}

async function main() {{
  const idx = process.argv.indexOf('--input');
  let payload = {{}};
  if (idx >= 0 && process.argv[idx + 1]) {{
    payload = JSON.parse(process.argv[idx + 1]);
  }}

  try {{
    const result = await run(payload);
    console.log(JSON.stringify({{ ok: true, tool: '{safe_name}', result }}));
  }} catch (err) {{
    console.log(JSON.stringify({{ ok: false, tool: '{safe_name}', error: String(err) }}));
    process.exit(1);
  }}
}}

main();
'''


def indent_block(text: str, spaces: int) -> str:
    pad = " " * spaces
    lines = text.splitlines() or ["return {};" ]
    return "\n".join((pad + ln) if ln.strip() else pad for ln in lines)
