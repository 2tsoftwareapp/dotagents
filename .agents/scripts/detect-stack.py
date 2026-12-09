#!/usr/bin/env python3
"""Auto-detect repository stack and commands to bootstrap .agents/rules/project.md.

Zero-dependency scanner for Node/Bun, Python, Go, and Rust projects.
When called with `--write`, replaces only `TODO` placeholders in
`<repo>/.agents/rules/project.md` and never overwrites user-customized lines.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


def detect_js_ts(root: Path) -> dict[str, str]:
    pkg_file = root / "package.json"
    if not pkg_file.is_file():
        return {}
    try:
        pkg = json.loads(pkg_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}

    if (root / "bun.lock").is_file() or (root / "bun.lockb").is_file():
        pm = "bun"
        install = "bun install"
        run = "bun run"
    elif (root / "pnpm-lock.yaml").is_file():
        pm = "pnpm"
        install = "pnpm install"
        run = "pnpm run"
    elif (root / "yarn.lock").is_file():
        pm = "yarn"
        install = "yarn install"
        run = "yarn"
    else:
        pm = "npm"
        install = "npm install"
        run = "npm run"

    scripts: dict[str, str] = pkg.get("scripts") or {}
    deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
    lang = "TypeScript" if ("typescript" in deps or (root / "tsconfig.json").is_file()) else "JavaScript"
    frameworks = [f for f in ("next", "react", "vue", "svelte", "express", "fastify", "hono", "electron") if f in deps]

    info: dict[str, str] = {
        "name": str(pkg.get("name") or root.name),
        "runtime": ", ".join(frameworks) if frameworks else f"Node/{pm}",
        "language": f"{lang} ({pm})",
        "install": install,
    }
    if "dev" in scripts:
        info["dev"] = f"{run} dev"
    elif "start" in scripts:
        info["dev"] = f"{run} start"
    if "test" in scripts:
        info["unit_test"] = f"{run} test"
    if "lint" in scripts:
        info["lint"] = f"{run} lint"
    if "typecheck" in scripts:
        info["typecheck"] = f"{run} typecheck"
    elif "check-types" in scripts:
        info["typecheck"] = f"{run} check-types"
    if "build" in scripts:
        info["build"] = f"{run} build"
    return info


def detect_python(root: Path) -> dict[str, str]:
    pyproject = root / "pyproject.toml"
    reqs = root / "requirements.txt"
    if not pyproject.is_file() and not reqs.is_file():
        return {}

    text = pyproject.read_text(encoding="utf-8") if pyproject.is_file() else ""
    uses_uv = (root / "uv.lock").is_file()
    uses_poetry = (root / "poetry.lock").is_file()

    if uses_uv:
        install = "uv sync"
        prefix = "uv run "
    elif uses_poetry:
        install = "poetry install"
        prefix = "poetry run "
    elif reqs.is_file():
        install = "pip install -r requirements.txt"
        prefix = ""
    else:
        install = "pip install -e ."
        prefix = ""

    info: dict[str, str] = {
        "name": root.name,
        "runtime": "Python",
        "language": "Python 3" + (" (uv)" if uses_uv else " (poetry)" if uses_poetry else ""),
        "install": install,
    }
    if "pytest" in text or (root / "tests").is_dir():
        info["unit_test"] = f"{prefix}pytest"
    if "ruff" in text:
        info["lint"] = f"{prefix}ruff check ."
    if "mypy" in text:
        info["typecheck"] = f"{prefix}mypy ."
    elif "pyright" in text:
        info["typecheck"] = f"{prefix}pyright"
    return info


def detect_go(root: Path) -> dict[str, str]:
    gomod = root / "go.mod"
    if not gomod.is_file():
        return {}
    content = gomod.read_text(encoding="utf-8")
    m = re.search(r"^go\s+([0-9.]+)", content, re.MULTILINE)
    ver = f" {m.group(1)}" if m else ""
    return {
        "name": root.name,
        "runtime": f"Go{ver}",
        "language": f"Go{ver}",
        "install": "go mod download",
        "unit_test": "go test ./...",
        "lint": "go vet ./...",
        "build": "go build ./...",
    }


def detect_rust(root: Path) -> dict[str, str]:
    cargo = root / "Cargo.toml"
    if not cargo.is_file():
        return {}
    return {
        "name": root.name,
        "runtime": "Rust / Cargo",
        "language": "Rust",
        "install": "cargo fetch",
        "unit_test": "cargo test",
        "lint": "cargo clippy --all-targets",
        "typecheck": "cargo check --all-targets",
        "build": "cargo build",
    }


def detect_stack(root: Path) -> dict[str, str]:
    merged: dict[str, str] = {"name": root.name}
    detectors = [detect_js_ts, detect_python, detect_go, detect_rust]
    runtimes: list[str] = []
    languages: list[str] = []

    for fn in detectors:
        res = fn(root)
        if not res:
            continue
        if res.get("runtime"):
            runtimes.append(res["runtime"])
        if res.get("language"):
            languages.append(res["language"])
        for key in ("name", "install", "dev", "unit_test", "lint", "typecheck", "build"):
            if key in res and key not in merged:
                merged[key] = res[key]
            elif key == "name" and res["name"] != root.name:
                merged["name"] = res["name"]

    if runtimes:
        merged["runtime"] = " + ".join(dict.fromkeys(runtimes))
    if languages:
        merged["language"] = " + ".join(dict.fromkeys(languages))
    return merged


def apply_to_project_md(project_md: Path, detected: dict[str, str]) -> int:
    if not project_md.is_file():
        return 0
    lines = project_md.read_text(encoding="utf-8").splitlines()
    replacements = {
        "- **Name / goal:** TODO": f"- **Name / goal:** {detected['name']}" if detected.get("name") else None,
        "- Runtime/framework: TODO": f"- Runtime/framework: {detected['runtime']}" if detected.get("runtime") else None,
        "- Language/toolchain: TODO": f"- Language/toolchain: {detected['language']}" if detected.get("language") else None,
        "- Install: `TODO`": f"- Install: `{detected['install']}`" if detected.get("install") else None,
        "- Run dev environment: `TODO`": f"- Run dev environment: `{detected['dev']}`" if detected.get("dev") else None,
        "- Unit test: `TODO`": f"- Unit test: `{detected['unit_test']}`" if detected.get("unit_test") else None,
        "- Lint/format: `TODO`": f"- Lint/format: `{detected['lint']}`" if detected.get("lint") else None,
        "- Type check: `TODO`": f"- Type check: `{detected['typecheck']}`" if detected.get("typecheck") else None,
        "- Build: `TODO`": f"- Build: `{detected['build']}`" if detected.get("build") else None,
    }
    updated = 0
    new_lines: list[str] = []
    for line in lines:
        rep = replacements.get(line)
        if rep is not None:
            new_lines.append(rep)
            updated += 1
        else:
            new_lines.append(line)
    if updated > 0:
        project_md.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Auto-detect repository stack and optionally pre-fill TODOs in .agents/rules/project.md."
    )
    parser.add_argument("repo", nargs="?", default=".", help="Target repository directory (default: .)")
    parser.add_argument(
        "--write",
        action="store_true",
        help="Fill matching TODO lines in <repo>/.agents/rules/project.md without overwriting customized lines.",
    )
    args = parser.parse_args(argv)

    root = Path(args.repo).resolve()
    if not root.is_dir():
        print(f"Error: directory not found: {root}", file=sys.stderr)
        return 1

    detected = detect_stack(root)
    print(f"Detected stack for {root.name}:")
    for k, v in detected.items():
        print(f"  - {k}: {v}")

    if args.write:
        project_md = root / ".agents" / "rules" / "project.md"
        if not project_md.is_file():
            print(f"Note: {project_md} not found; run init-project.sh first.", file=sys.stderr)
            return 1
        count = apply_to_project_md(project_md, detected)
        print(f"OK: updated {count} TODO field(s) in {project_md}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
