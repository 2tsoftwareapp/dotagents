#!/usr/bin/env python3
"""Reusable deterministic guardrail runner for repositories using dotagents.

Reads `.agents/guardrails.json` (if present) and enforces three deterministic
categories with actionable root-cause error messages:
1. `banned_patterns`: ban nuance-heavy APIs or anti-patterns outside allowed wrappers.
2. `forbidden_imports`: enforce directory/layer import boundaries (context through
   directory structure).
3. `comment_escape_hatches`: flag lint-suppression or workaround justification
   comments unless explicitly allowed (e.g., linked to a tracking ticket).

If `.agents/guardrails.json` does not exist and `--require-config` is not passed,
exits 0 cleanly so `doctor.sh` works out-of-the-box on any project.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

DEFAULT_IGNORED_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".next",
    ".turbo",
    "target",
}

IMPORT_PATTERNS = (
    # JS/TS ES imports & dynamic imports & require
    re.compile(r"""(?:^|\s)from\s+['"]([^'"]+)['"]"""),
    re.compile(r"""(?:^|\s)import\s+['"]([^'"]+)['"]"""),
    re.compile(r"""\brequire\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
    re.compile(r"""\bimport\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
    # Python imports
    re.compile(r"""^\s*from\s+([A-Za-z0-9_.-]+)\s+import\b"""),
    re.compile(r"""^\s*import\s+([A-Za-z0-9_.,\s-]+)"""),
)


def matches_any(rel_posix: str, globs: list[str] | None) -> bool:
    if not globs:
        return False
    for pattern in globs:
        if fnmatch.fnmatch(rel_posix, pattern):
            return True
        # Allow `dir/**` to match files directly inside `dir/` as well as nested
        if pattern.endswith("/**"):
            prefix = pattern[:-3]
            if rel_posix == prefix or rel_posix.startswith(prefix + "/"):
                return True
    return False


def iter_project_files(root: Path, extra_ignore_dirs: set[str]) -> list[Path]:
    ignored = DEFAULT_IGNORED_DIRS | extra_ignore_dirs
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in ignored)
        for fname in sorted(filenames):
            files.append(Path(dirpath) / fname)
    return files


def read_text_safe(path: Path) -> list[str] | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data[:4096]:
        return None
    try:
        return data.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return None


def extract_import_targets(line: str) -> list[str]:
    targets: list[str] = []
    for regex in IMPORT_PATTERNS:
        for match in regex.finditer(line):
            raw = match.group(1).strip()
            if "," in raw and not raw.startswith((".", "/")):
                for part in raw.split(","):
                    mod = part.strip().split()[0]
                    if mod:
                        targets.append(mod)
            elif raw:
                targets.append(raw)
    return targets


def check_banned_patterns(
    rel_posix: str, lines: list[str], rules: list[dict[str, Any]]
) -> list[str]:
    violations: list[str] = []
    for rule in rules:
        include_globs = rule.get("include_globs") or ["*"]
        exclude_globs = rule.get("exclude_globs") or []
        if not matches_any(rel_posix, include_globs):
            continue
        if matches_any(rel_posix, exclude_globs):
            continue
        regex = re.compile(rule["pattern"])
        rule_id = rule.get("id", "banned-pattern")
        msg = rule.get("message", "Banned pattern detected; fix the root cause instead.")
        for lineno, line in enumerate(lines, start=1):
            if regex.search(line):
                violations.append(
                    f"{rel_posix}:{lineno} [{rule_id}] {msg}\n"
                    f"  Line: {line.strip()}"
                )
    return violations


def check_forbidden_imports(
    rel_posix: str, lines: list[str], rules: list[dict[str, Any]]
) -> list[str]:
    violations: list[str] = []
    for rule in rules:
        from_globs = rule.get("from_globs") or []
        exclude_globs = rule.get("exclude_globs") or []
        if not matches_any(rel_posix, from_globs):
            continue
        if matches_any(rel_posix, exclude_globs):
            continue
        forbidden_targets = [re.compile(t) for t in rule.get("forbidden_targets", [])]
        rule_id = rule.get("id", "forbidden-import")
        msg = rule.get("message", "Cross-boundary import is forbidden.")
        for lineno, line in enumerate(lines, start=1):
            for target in extract_import_targets(line):
                if any(rx.search(target) for rx in forbidden_targets):
                    violations.append(
                        f"{rel_posix}:{lineno} [{rule_id}] Forbidden import '{target}': {msg}\n"
                        f"  Line: {line.strip()}"
                    )
                    break
    return violations


def check_comment_escape_hatches(
    rel_posix: str, lines: list[str], rules: list[dict[str, Any]]
) -> list[str]:
    violations: list[str] = []
    for rule in rules:
        include_globs = rule.get("include_globs") or ["*"]
        exclude_globs = rule.get("exclude_globs") or []
        if not matches_any(rel_posix, include_globs):
            continue
        if matches_any(rel_posix, exclude_globs):
            continue
        regex = re.compile(rule["pattern"], re.IGNORECASE)
        allow_rx = re.compile(rule["allow_if_matches"]) if rule.get("allow_if_matches") else None
        rule_id = rule.get("id", "comment-escape-hatch")
        msg = rule.get(
            "message",
            "Avoid comment escape hatches; fix the root cause or link a tracking issue.",
        )
        for lineno, line in enumerate(lines, start=1):
            if regex.search(line):
                if allow_rx and allow_rx.search(line):
                    continue
                violations.append(
                    f"{rel_posix}:{lineno} [{rule_id}] {msg}\n"
                    f"  Line: {line.strip()}"
                )
    return violations


def run_guardrails(root: Path, config: dict[str, Any]) -> tuple[int, list[str]]:
    extra_ignores = set(config.get("ignore_dirs", []))
    banned_rules = config.get("banned_patterns", [])
    import_rules = config.get("forbidden_imports", [])
    comment_rules = config.get("comment_escape_hatches", [])

    files = iter_project_files(root, extra_ignores)
    violations: list[str] = []
    scanned = 0
    for file_path in files:
        rel_posix = file_path.relative_to(root).as_posix()
        lines = read_text_safe(file_path)
        if lines is None:
            continue
        scanned += 1
        violations.extend(check_banned_patterns(rel_posix, lines, banned_rules))
        violations.extend(check_forbidden_imports(rel_posix, lines, import_rules))
        violations.extend(check_comment_escape_hatches(rel_posix, lines, comment_rules))
    return scanned, violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Enforce project-specific deterministic guardrails from .agents/guardrails.json."
    )
    parser.add_argument(
        "root",
        nargs="?",
        default=".",
        help="Repository root directory to scan (default: current directory).",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to guardrails.json (default: <root>/.agents/guardrails.json).",
    )
    parser.add_argument(
        "--require-config",
        action="store_true",
        help="Exit non-zero if guardrails.json does not exist.",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"Error: root directory not found: {root}", file=sys.stderr)
        return 1

    config_path = Path(args.config).resolve() if args.config else root / ".agents" / "guardrails.json"
    if not config_path.is_file():
        if args.require_config:
            print(
                f"Error: guardrail config not found: {config_path}\n"
                "  Fix: copy .agents/template/guardrails.json to .agents/guardrails.json and customize it.",
                file=sys.stderr,
            )
            return 1
        print("OK: no .agents/guardrails.json configured (skipped).")
        return 0

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: failed to parse {config_path}: {exc}", file=sys.stderr)
        return 1

    scanned, violations = run_guardrails(root, config)
    if violations:
        print(
            f"FAIL: {len(violations)} guardrail violation(s) found across {scanned} file(s):",
            file=sys.stderr,
        )
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    total_rules = (
        len(config.get("banned_patterns", []))
        + len(config.get("forbidden_imports", []))
        + len(config.get("comment_escape_hatches", []))
    )
    print(f"OK: {total_rules} guardrail rule(s) passed across {scanned} file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
