#!/usr/bin/env python3
"""Deterministic diff-invariant verifier (anti-shortcutting & policy-tamper guard).

Inspects a unified git diff (from git, a file, or stdin) to enforce:
1. Policy-tamper protection (main-branch-pinned policy): rejects changes to
   protected policy files (.agents/guardrails.json, .agents/rules/*,
   .github/workflows/*) unless `--allow-policy-edit` is explicitly passed.
2. Anti-shortcutting in tests: rejects newly added test skips or lint/type
   suppressions inside test files (e.g., `.skip(`, `xit(`, `@pytest.mark.skip`,
   `@unittest.skip`, `t.Skip(`, `eslint-disable`, `# noqa`).
3. Scoped file-touch allowlist (`--allow-paths <glob>...`): when specified,
   rejects any modified file outside the allowed path globs.
"""

from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

PROTECTED_POLICY_GLOBS = (
    ".agents/guardrails.json",
    ".agents/rules/**",
    ".github/workflows/**",
)

TEST_FILE_PATTERNS = (
    re.compile(r"(^|/)tests?/"),
    re.compile(r"(^|/)__tests__/"),
    re.compile(r"(^|/)test[-_][^/]+$"),
    re.compile(r"[-_.]test\.[^/]+$"),
    re.compile(r"[-_.]spec\.[^/]+$"),
)

TEST_SHORTCUT_PATTERNS = (
    ("test-skip-js", re.compile(r"\b(?:it|test|describe)\.skip\s*\(")),
    ("test-skip-jasmine", re.compile(r"\b(?:xit|xdescribe|xtest)\s*\(")),
    ("test-skip-pytest", re.compile(r"@pytest\.mark\.skip(?:if)?\b")),
    ("test-skip-unittest", re.compile(r"@unittest\.skip(?:If|Unless)?\b")),
    ("test-skip-go", re.compile(r"\bt\.Skip(?:f|Now)?\s*\(")),
    ("lint-suppress-in-test", re.compile(r"(?:eslint-disable|@ts-ignore|#\s*noqa)\b")),
)


def matches_any(rel_posix: str, globs: list[str] | tuple[str, ...]) -> bool:
    for pattern in globs:
        if fnmatch.fnmatch(rel_posix, pattern):
            return True
        if pattern.endswith("/**"):
            prefix = pattern[:-3]
            if rel_posix == prefix or rel_posix.startswith(prefix + "/"):
                return True
    return False


def is_test_file(rel_posix: str) -> bool:
    return any(rx.search(rel_posix) for rx in TEST_FILE_PATTERNS)


def parse_unified_diff(diff_text: str) -> dict[str, list[str]]:
    """Return mapping of file_path -> list of added lines (without leading '+')."""
    files: dict[str, list[str]] = {}
    current_file: str | None = None

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            current_file = None
            m = re.match(r"^diff --git a/(.+) b/(.+)$", line)
            if m:
                current_file = m.group(2)
                files.setdefault(current_file, [])
        elif line.startswith("+++ b/"):
            current_file = line[6:].strip()
            files.setdefault(current_file, [])
        elif line.startswith("+++ /dev/null"):
            current_file = None
        elif current_file is not None and line.startswith("+") and not line.startswith("+++"):
            files[current_file].append(line[1:])
    return files


def check_diff_invariants(
    diff_text: str,
    allow_policy_edit: bool = False,
    allow_paths: list[str] | None = None,
) -> tuple[int, list[str]]:
    changed_files = parse_unified_diff(diff_text)
    violations: list[str] = []

    for rel_path, added_lines in changed_files.items():
        if not allow_policy_edit and matches_any(rel_path, PROTECTED_POLICY_GLOBS):
            violations.append(
                f"{rel_path} [policy-tamper] Modifies protected policy/CI file without --allow-policy-edit.\n"
                "  Fix: keep verification policies immutable on the candidate branch, or pass --allow-policy-edit for intentional policy updates."
            )

        if allow_paths and not matches_any(rel_path, allow_paths):
            violations.append(
                f"{rel_path} [out-of-scope-path] File is outside allowed scope {allow_paths}.\n"
                "  Fix: revert out-of-scope edits or widen the approved task scope explicitly."
            )

        if is_test_file(rel_path):
            for added in added_lines:
                for rule_id, rx in TEST_SHORTCUT_PATTERNS:
                    if rx.search(added):
                        violations.append(
                            f"{rel_path} [{rule_id}] Newly added test skip or suppression detected.\n"
                            f"  Line: {added.strip()}\n"
                            "  Fix: fix the underlying defect instead of skipping tests or suppressing checks."
                        )
                        break

    return len(changed_files), violations


def load_git_diff(repo_root: Path, base: str | None) -> str:
    cmd = ["git", "-C", str(repo_root), "diff"]
    if base:
        cmd.append(base)
    else:
        cmd.append("HEAD")
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "git diff failed")
    return proc.stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify anti-shortcutting, scoped path, and policy-tamper invariants on a git diff."
    )
    parser.add_argument(
        "--repo",
        default=".",
        help="Git repository root (default: current directory).",
    )
    parser.add_argument(
        "--base",
        default=None,
        help="Git base ref to diff against (default: HEAD).",
    )
    parser.add_argument(
        "--diff-file",
        default=None,
        help="Read unified diff from a file instead of invoking git.",
    )
    parser.add_argument(
        "--stdin",
        action="store_true",
        help="Read unified diff from stdin instead of invoking git.",
    )
    parser.add_argument(
        "--allow-policy-edit",
        action="store_true",
        help="Allow edits to protected policy files (.agents/rules/**, .agents/guardrails.json, .github/workflows/**).",
    )
    parser.add_argument(
        "--allow-paths",
        nargs="+",
        default=None,
        help="Optional glob allowlist for modified files (e.g. 'tests/**' 'docs/**').",
    )
    args = parser.parse_args(argv)

    try:
        if args.diff_file:
            diff_text = Path(args.diff_file).read_text(encoding="utf-8")
        elif args.stdin:
            diff_text = sys.stdin.read()
        else:
            diff_text = load_git_diff(Path(args.repo).resolve(), args.base)
    except (OSError, RuntimeError) as exc:
        print(f"Error: unable to read diff: {exc}", file=sys.stderr)
        return 1

    file_count, violations = check_diff_invariants(
        diff_text,
        allow_policy_edit=args.allow_policy_edit,
        allow_paths=args.allow_paths,
    )
    if violations:
        print(
            f"FAIL: {len(violations)} diff invariant violation(s) across {file_count} file(s):",
            file=sys.stderr,
        )
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1

    print(f"OK: diff invariants passed across {file_count} changed file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
