# MCP 工具注册模式识别说明

## TypeScript / JavaScript

当前识别规则覆盖：

1. `server.registerTool('tool-name', config, handler)`
2. `server.tool('tool-name', schema, handler)`
3. `server.tool('tool-name', 'description', schema, handler)`

提取字段：
- tool name
- description（`description:` 字段）
- zod 风格参数键（`key: z.string()`）
- 源代码片段（用于脚本转译）

## Python

当前识别规则覆盖：

1. `@mcp.tool()` 装饰器
2. `@server.tool()` 装饰器

提取字段：
- 函数名（映射为 tool name）
- docstring（description）
- 参数名 + 类型注解（parameter schema）
- 函数源码片段（用于脚本转译）

## 限制

- 对极端动态注册方式（运行期拼装 name/schema）识别有限。
- 对跨文件复杂依赖关系仅保留源码片段，不保证自动重建全部上下文。
- 无法可靠转译时，会生成占位脚本并提示 `TODO: manual port required`。
