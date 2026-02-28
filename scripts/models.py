from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Literal


Language = Literal["typescript", "javascript", "python", "unknown"]


@dataclass
class MCPProjectAnalysis:
    project_path: str
    language: Language
    entry_files: list[str] = field(default_factory=list)
    dependency_file: str | None = None
    dependencies: list[str] = field(default_factory=list)
    source_files: list[str] = field(default_factory=list)
    server_name: str | None = None
    server_version: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ToolParameter:
    name: str
    type: str
    required: bool = True
    description: str = ""


@dataclass
class MCPToolIR:
    name: str
    description: str
    parameters: list[ToolParameter] = field(default_factory=list)
    implementation_source: str = ""
    source_file: str = ""
    helper_functions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["parameters"] = [asdict(p) for p in self.parameters]
        return data


@dataclass
class MCPIntermediateRepresentation:
    server_name: str
    server_description: str
    language: Language
    dependencies: list[str] = field(default_factory=list)
    tools: list[MCPToolIR] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "server_name": self.server_name,
            "server_description": self.server_description,
            "language": self.language,
            "dependencies": self.dependencies,
            "tools": [t.to_dict() for t in self.tools],
        }
