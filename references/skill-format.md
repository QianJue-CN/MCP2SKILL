# Claude Code SKILL 产物格式说明

本项目生成的目标 SKILL 包结构：

```text
<skill_name>/
├── SKILL.md
├── scripts/
│   ├── <tool_1>.<py|mjs>
│   ├── <tool_2>.<py|mjs>
│   └── ...
└── references/
    └── tools.md
```

## 设计原则

- 脚本模式（Script Mode）：每个工具是独立可执行脚本，不依赖 MCP server runtime。
- 输入统一：通过 `--input '{...json...}'` 或无参执行。
- 输出统一：stdout 打印 JSON，至少包含 `ok`、`tool`、`result/error` 字段。
- 可追溯：`references/tools.md` 记录工具来源文件与参数定义。

## SKILL.md 最低要求

- frontmatter 包含 `name` 和 `description`
- 正文包含：
  - 工具列表
  - 每个工具的用途
  - 参数定义
  - 运行方式（scripts 路径）
