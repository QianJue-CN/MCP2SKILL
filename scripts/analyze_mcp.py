from __future__ import annotations

import argparse
import json
from pathlib import Path

from models import MCPProjectAnalysis


def detect_language(project_dir: Path) -> str:
    if (project_dir / "pyproject.toml").exists() or (project_dir / "requirements.txt").exists():
        return "python"
    if (project_dir / "package.json").exists() or (project_dir / "tsconfig.json").exists():
        if any(project_dir.rglob("*.ts")):
            return "typescript"
        return "javascript"
    return "unknown"


def read_dependencies(project_dir: Path, language: str) -> tuple[str | None, list[str], str | None, str | None]:
    if language in {"typescript", "javascript"}:
        pkg = project_dir / "package.json"
        if pkg.exists():
            data = json.loads(pkg.read_text(encoding="utf-8"))
            deps = list((data.get("dependencies") or {}).keys())
            dev_deps = list((data.get("devDependencies") or {}).keys())
            all_deps = sorted(set(deps + dev_deps))
            return "package.json", all_deps, data.get("name"), data.get("version")
    if language == "python":
        pyproject = project_dir / "pyproject.toml"
        if pyproject.exists():
            content = pyproject.read_text(encoding="utf-8", errors="ignore")
            deps: list[str] = []
            for line in content.splitlines():
                line = line.strip()
                if line.startswith("\"") and "==" in line:
                    deps.append(line.split("==", 1)[0].strip("\"'"))
            return "pyproject.toml", sorted(set(deps)), None, None
        req = project_dir / "requirements.txt"
        if req.exists():
            deps = []
            for line in req.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                deps.append(line.split("==", 1)[0])
            return "requirements.txt", sorted(set(deps)), None, None
    return None, [], None, None


def find_entry_files(project_dir: Path, language: str) -> list[str]:
    candidates = [
        "src/index.ts",
        "src/server.ts",
        "index.ts",
        "server.ts",
        "main.ts",
        "src/main.ts",
        "main.py",
        "server.py",
        "src/server.py",
        "src/main.py",
    ]
    found: list[str] = []
    for c in candidates:
        p = project_dir / c
        if p.exists():
            found.append(str(p.relative_to(project_dir)).replace("\\", "/"))

    if not found:
        if language in {"typescript", "javascript"}:
            for p in project_dir.rglob("*.ts"):
                name = p.name.lower()
                if name in {"index.ts", "server.ts", "main.ts"}:
                    found.append(str(p.relative_to(project_dir)).replace("\\", "/"))
        elif language == "python":
            for p in project_dir.rglob("*.py"):
                name = p.name.lower()
                if name in {"main.py", "server.py", "app.py"}:
                    found.append(str(p.relative_to(project_dir)).replace("\\", "/"))

    return sorted(set(found))


def collect_source_files(project_dir: Path, language: str) -> list[str]:
    if language in {"typescript", "javascript"}:
        exts = {".ts", ".tsx", ".js", ".mjs", ".cjs"}
    elif language == "python":
        exts = {".py"}
    else:
        exts = {".ts", ".tsx", ".js", ".mjs", ".cjs", ".py"}

    files: list[str] = []
    for path in project_dir.rglob("*"):
        if not path.is_file():
            continue
        if any(part in {"node_modules", ".git", "dist", "venv", ".venv", "__pycache__"} for part in path.parts):
            continue
        if path.suffix.lower() in exts:
            files.append(str(path.relative_to(project_dir)).replace("\\", "/"))
    return sorted(files)


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze local MCP project")
    parser.add_argument("--project", required=True, help="Path to MCP project directory")
    parser.add_argument("--out", required=True, help="Output json file path")
    args = parser.parse_args()

    project_dir = Path(args.project).resolve()
    if not project_dir.exists() or not project_dir.is_dir():
        raise SystemExit(f"Invalid project path: {project_dir}")

    language = detect_language(project_dir)
    dep_file, deps, server_name, server_version = read_dependencies(project_dir, language)
    entry_files = find_entry_files(project_dir, language)
    source_files = collect_source_files(project_dir, language)

    analysis = MCPProjectAnalysis(
        project_path=str(project_dir),
        language=language,  # type: ignore[arg-type]
        entry_files=entry_files,
        dependency_file=dep_file,
        dependencies=deps,
        source_files=source_files,
        server_name=server_name,
        server_version=server_version,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(str(out_path))


if __name__ == "__main__":
    main()
