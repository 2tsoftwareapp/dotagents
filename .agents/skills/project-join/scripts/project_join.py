#!/usr/bin/python3
"""Read-only project context from Git, scoped ai-memory, and XERJ."""

import argparse
import json
import os
import re
import subprocess
import tomllib
from pathlib import Path

CAP = 5
BSN_PROJECT = "bsn-bsn.ipalet.geni"
BSN_FEATURES = Path("OPASS/branches/features/VIETIS")
BSN_MODULES = {
    "report_main": (BSN_FEATURES / "report_main", "bsn-report"),
    "cost_main": (BSN_FEATURES / "cost_main", "bsn-cost"),
    "stock_main": (BSN_FEATURES / "stock_main", None),
    "master_main": (BSN_FEATURES / "master_main", None),
    "develop": (Path("OPASS/branches/develop"), None),
}


def run(cwd, *command):
    try:
        return subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=12
        )
    except (OSError, subprocess.TimeoutExpired):
        return subprocess.CompletedProcess(command, 2, "", "")


def git(cwd, *args):
    result = run(cwd, "git", "--no-optional-locks", *args)
    return result.stdout.strip() if result.returncode == 0 else ""


def inside(base, path):
    resolved = (base / path).resolve()
    return resolved if resolved.is_relative_to(base) else None


def memory_scope(root, cwd, explicit):
    if explicit:
        return dict(zip(("workspace", "project"), explicit)), None
    candidates = [cwd, *(parent for parent in cwd.parents if parent.is_relative_to(root))]
    common = Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    if common.name == ".git" and common.parent != root:
        candidates.append(common.parent)
    for directory in candidates:
        marker = directory / ".ai-memory.toml"
        if marker.is_file():
            config = tomllib.loads(marker.read_text())
            workspace, project = (config.get(key) for key in ("workspace", "project"))
            if all(isinstance(value, str) and value and not value.startswith("-") for value in (workspace, project)):
                return {"workspace": workspace, "project": project}, None
            return None, "incomplete memory marker; pass --memory-scope explicitly"
    return None, "no memory marker; pass --memory-scope to enable lookup"


def module_scope(root, cwd, requested, is_bsn):
    modules = BSN_MODULES if is_bsn else {}
    if requested:
        relative, prefix = modules.get(requested, (Path(requested), None))
        directory = inside(root, relative)
        if directory is None or not directory.is_dir():
            raise ValueError("--module must name an existing directory inside this worktree")
        for known_path, known_prefix in modules.values():
            if directory.is_relative_to(root / known_path):
                if directory == root / known_path:
                    return directory, known_prefix
                break
        return directory, prefix
    for relative, prefix in modules.values():
        if cwd.is_relative_to(root / relative):
            return root / relative, prefix
    if is_bsn:
        raise ValueError("select a BSN tree with --module, for example --module report_main")
    return root, None


def payload(result):
    if result.returncode:
        return None
    try:
        return json.loads(result.stdout)
    except ValueError:
        return None


def memory_hits(root, scope, query):
    if not scope:
        return {"status": "unconfigured", "hits": []}
    if not query:
        return {"status": "no-query", "hits": []}
    phrase = '"' + query.replace('"', '""') + '"'
    response = payload(run(
        root, "ai-memory", "search", "--workspace", scope["workspace"],
        "--project", scope["project"], "--json", "-n", str(CAP), "--", phrase
    ))
    if not isinstance(response, list):
        return {"status": "unavailable", "hits": []}
    return {"status": "ok", "hits": [
        {"path": row["path"], "title": str(row.get("title", ""))[:180]}
        for row in response[:CAP] if isinstance(row, dict) and isinstance(row.get("path"), str)
    ]}


def indexed_hits(root, module, prefix, symbol):
    response = payload(run(module, "xerj", "def", "--prefix", prefix, "-k", str(CAP), "--json", symbol))
    if not isinstance(response, dict) or response.get("timed_out"):
        return []
    hits = response.get("hits", {}).get("hits", [])
    verified = []
    for hit in hits[:CAP]:
        if not hit.get("_index", "").startswith(prefix + "-"):
            continue
        source = hit.get("_source", {})
        path, line = source.get("ax_path"), source.get("line")
        if not isinstance(path, str) or type(line) is not int or line < 1:
            continue
        for base in dict.fromkeys((module, root)):
            candidate = inside(base, path)
            if candidate is None or not candidate.is_relative_to(module) or not candidate.is_file():
                continue
            with candidate.open(errors="replace") as file:
                content = next((text for index, text in enumerate(file, 1) if index == line), "")
            if symbol in content:
                item = {"path": str(candidate), "line": line}
                if item not in verified:
                    verified.append(item)
                break
    return verified


def local_hits(module, symbol):
    result = run(
        module, "rg", "--no-config", "--json", "--fixed-strings", "--max-count", "2",
        "--max-columns", "240", "--", symbol, "."
    )
    matches = []
    for line in result.stdout.splitlines():
        event = json.loads(line)
        if event["type"] == "match":
            data = event["data"]
            path = data["path"].get("text")
            candidate = inside(module, path) if path else None
            if candidate and candidate.is_file():
                matches.append({"path": str(candidate), "line": data["line_number"]})
                if len(matches) == CAP:
                    break
    return {"source": "rg", "status": "ok" if result.returncode in (0, 1) else "unavailable", "hits": matches}


def rules(root, module, cwd):
    files = [Path.home() / ".agents/AGENTS.md", root / ".agents/AGENTS.md", root / ".agents/rules/project.md"]
    leaf = cwd if cwd.is_relative_to(module) else module
    parents = [leaf, *(parent for parent in leaf.parents if parent.is_relative_to(root))]
    for directory in reversed(parents):
        override = directory / "AGENTS.override.md"
        files.append(override if override.is_file() else directory / "AGENTS.md")
    return [str(path) for path in dict.fromkeys(files) if path.is_file()]


def join(args):
    cwd = Path(args.cwd).resolve()
    root_path = git(cwd, "rev-parse", "--show-toplevel")
    if not root_path:
        raise ValueError("--cwd must be inside a Git worktree")
    root = Path(root_path).resolve()
    scope, scope_note = memory_scope(root, cwd, args.memory_scope)
    remote = git(root, "config", "--get", "remote.upstream.url") or git(root, "config", "--get", "remote.origin.url")
    is_bsn = (scope and scope["project"] == BSN_PROJECT) or bool(re.search(r"[:/]bsn\.ipalet\.geni(?:\.git)?/?$", remote, re.I))
    module, prefix = module_scope(root, cwd, args.module, is_bsn)
    if prefix and args.prefix and args.prefix != prefix:
        raise ValueError(f"selected module uses XERJ prefix {prefix}")
    prefix = args.prefix or prefix
    result = {
        "root": str(root), "module": str(module),
        "branch": git(root, "branch", "--show-current") or None,
        "head": git(root, "rev-parse", "HEAD") or None,
        "dirty_paths_in_module": len(git(root, "status", "--porcelain", "--", str(module)).splitlines()),
        "rules": rules(root, module, cwd),
        "memory_scope": scope, "memory_scope_note": scope_note, "prefix": prefix,
        "memory": memory_hits(root, scope, args.memory_query or args.symbol),
    }
    module_index = root / ".agents" / "module-maps" / module.name / "INDEX.md"
    result["module_map"] = str(module_index) if module_index.is_file() else None
    if args.symbol:
        matches = indexed_hits(root, module, prefix, args.symbol) if prefix else []
        result["code"] = {"source": "xerj", "status": "ok", "hits": matches} if matches else local_hits(module, args.symbol)
        if prefix and not matches:
            result["code"]["fallback"] = "no verified hit for selected prefix"
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cwd", default=os.getcwd(), help="directory inside the intended Git worktree")
    parser.add_argument("--module", help="known module name or path relative to the Git root")
    parser.add_argument("--prefix", help="explicit XERJ index prefix")
    parser.add_argument("--symbol", help="identifier to locate in the selected module")
    parser.add_argument("--memory-query", help="literal phrase to find in ai-memory")
    parser.add_argument("--memory-scope", nargs=2, metavar=("WORKSPACE", "PROJECT"))
    args = parser.parse_args(argv)
    try:
        if any(value and value.startswith("-") for value in (args.symbol, args.prefix)):
            raise ValueError("--symbol and --prefix must not start with a dash")
        result, code = join(args), 0
    except (ValueError, OSError) as error:
        result, code = {"error": str(error)}, 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
