#!/usr/bin/env python3
"""Deterministic framework integrity and codebase-gardening linter for dotagents.

Checks invariants that prose rules alone cannot enforce:
1. Skill catalog sync: every active skill under skills/<name>/SKILL.md is registered
   in skills/README.md, and every skill listed in skills/README.md exists on disk.
2. Skill focus budget: SKILL.md files stay concise (default <= 250 lines); long
   reference material belongs in references/.
3. Script syntax integrity: every *.sh passes `bash -n` and every *.py compiles
   cleanly via py_compile (without writing __pycache__ into the repo).
4. Deliverable hygiene: no forbidden loose report files (report.md, review.md,
   output.md, test.md, result.md, final.md) in the repository root.
"""

from __future__ import annotations

import argparse
import os
import py_compile
import re
import subprocess
import sys
import tempfile
from pathlib import Path

FORBIDDEN_ROOT_REPORTS = (
    "report.md",
    "review.md",
    "output.md",
    "test.md",
    "result.md",
    "final.md",
)

DEFAULT_MAX_SKILL_LINES = 250


def discover_disk_skills(skills_dir: Path) -> set[str]:
    skills: set[str] = set()
    if not skills_dir.is_dir():
        return skills
    for child in sorted(skills_dir.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if (child / "SKILL.md").is_file():
            skills.add(child.name)
    return skills


def parse_readme_skills(readme_path: Path) -> set[str]:
    if not readme_path.is_file():
        return set()
    content = readme_path.read_text(encoding="utf-8")
    registered: set[str] = set()
    # Match orchestration bullets like `- `software-lifecycle/SKILL.md``
    for m in re.finditer(r"`([a-z0-9][a-z0-9-]*)/SKILL\.md`", content):
        registered.add(m.group(1))
    # Match lifecycle table rows: | Phase | `skill-name` | Templates |
    for line in content.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        m = re.fullmatch(r"`([a-z0-9][a-z0-9-]*)`", cells[1])
        if m:
            registered.add(m.group(1))
    return registered


def check_skill_catalog(skills_dir: Path, registered_only: bool = False) -> list[str]:
    errors: list[str] = []
    readme_path = skills_dir / "README.md"
    if not readme_path.is_file():
        errors.append(
            f"Missing skill catalog: {readme_path}\n"
            "  Fix: create skills/README.md listing every active skill so agents can route without loading all skills."
        )
        return errors

    disk_skills = discover_disk_skills(skills_dir)
    readme_skills = parse_readme_skills(readme_path)

    if not registered_only:
        unregistered = sorted(disk_skills - readme_skills)
        for name in unregistered:
            errors.append(
                f"Unregistered skill '{name}' in {skills_dir / name / 'SKILL.md'}\n"
                f"  Fix: add `{name}` to {readme_path} so agents can discover it, or remove the stale directory."
            )

    missing_on_disk = sorted(readme_skills - disk_skills)
    for name in missing_on_disk:
        errors.append(
            f"Stale catalog entry '{name}' in {readme_path} (missing {skills_dir / name / 'SKILL.md'})\n"
            f"  Fix: restore {name}/SKILL.md or remove the stale row from {readme_path}."
        )
    return errors


def check_skill_line_budget(
    skills_dir: Path, max_lines: int, registered_only: bool = False
) -> list[str]:
    errors: list[str] = []
    disk_skills = discover_disk_skills(skills_dir)
    if registered_only:
        readme_skills = parse_readme_skills(skills_dir / "README.md")
        target_skills = sorted(disk_skills & readme_skills)
    else:
        target_skills = sorted(disk_skills)
    for name in target_skills:
        skill_file = skills_dir / name / "SKILL.md"
        line_count = len(skill_file.read_text(encoding="utf-8").splitlines())
        if line_count > max_lines:
            errors.append(
                f"Skill prose bloat: {skill_file} has {line_count} lines (limit: {max_lines})\n"
                "  Fix: move detailed reference material into references/ or turn repeated rules into deterministic checks."
            )
    return errors


def check_script_syntax(scripts_dir: Path) -> list[str]:
    errors: list[str] = []
    if not scripts_dir.is_dir():
        return errors

    for sh_file in sorted(scripts_dir.glob("*.sh")):
        proc = subprocess.run(
            ["bash", "-n", str(sh_file)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip()
            errors.append(
                f"Shell syntax error in {sh_file}: {detail}\n"
                "  Fix: repair the bash syntax and re-run `bash -n`."
            )

    with tempfile.TemporaryDirectory() as tmpdir:
        for py_file in sorted(scripts_dir.glob("*.py")):
            cfile = Path(tmpdir) / f"{py_file.stem}.pyc"
            try:
                py_compile.compile(str(py_file), cfile=str(cfile), doraise=True)
            except py_compile.PyCompileError as exc:
                errors.append(
                    f"Python syntax error in {py_file}: {exc.msg}\n"
                    "  Fix: repair the Python syntax and re-run `python3 -m py_compile`."
                )
    return errors


def check_root_report_hygiene(repo_root: Path | None) -> list[str]:
    errors: list[str] = []
    if repo_root is None or not repo_root.is_dir():
        return errors
    for name in FORBIDDEN_ROOT_REPORTS:
        candidate = repo_root / name
        if candidate.exists():
            errors.append(
                f"Forbidden loose report file in repository root: {candidate}\n"
                "  Fix: move reports out-of-tree to ~/.agents/outputs/<project>/reports/YYYY-MM-DD-<type>-<topic>.md per rules/deliverables-and-reporting.md."
            )
    return errors


def resolve_repo_root(agents_dir: Path, explicit_root: str | None) -> Path | None:
    if explicit_root:
        return Path(explicit_root).resolve()
    parent = agents_dir.parent
    if (parent / ".git").exists() or (parent / "AGENTS.md").is_file():
        return parent
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate dotagents framework invariants (catalog sync, skill budget, script syntax, root hygiene)."
    )
    parser.add_argument(
        "agents_dir",
        nargs="?",
        default=".agents",
        help="Path to the .agents directory (default: .agents)",
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="Optional repository root to check for forbidden loose report files.",
    )
    parser.add_argument(
        "--max-skill-lines",
        type=int,
        default=DEFAULT_MAX_SKILL_LINES,
        help=f"Maximum allowed lines in a SKILL.md file (default: {DEFAULT_MAX_SKILL_LINES}).",
    )
    parser.add_argument(
        "--registered-only",
        action="store_true",
        help="Validate only skills registered in skills/README.md (ignore third-party skills in shared global dirs).",
    )
    args = parser.parse_args(argv)

    agents_dir = Path(args.agents_dir).resolve()
    if not agents_dir.is_dir():
        print(f"Error: agents directory not found: {agents_dir}", file=sys.stderr)
        return 1

    repo_root = resolve_repo_root(agents_dir, args.repo_root)

    errors: list[str] = []
    errors.extend(check_skill_catalog(agents_dir / "skills", registered_only=args.registered_only))
    errors.extend(
        check_skill_line_budget(
            agents_dir / "skills", args.max_skill_lines, registered_only=args.registered_only
        )
    )
    errors.extend(check_script_syntax(agents_dir / "scripts"))
    errors.extend(check_root_report_hygiene(repo_root))

    if errors:
        print(f"FAIL: framework validation found {len(errors)} issue(s):", file=sys.stderr)
        for idx, err in enumerate(errors, start=1):
            print(f"  [{idx}] {err}", file=sys.stderr)
        return 1

    disk_skills = discover_disk_skills(agents_dir / "skills")
    readme_skills = parse_readme_skills(agents_dir / "skills" / "README.md")
    checked_count = len(disk_skills & readme_skills) if args.registered_only else len(disk_skills)
    third_party_count = len(disk_skills - readme_skills) if args.registered_only else 0
    sh_count = len(list((agents_dir / "scripts").glob("*.sh"))) if (agents_dir / "scripts").is_dir() else 0
    py_count = len(list((agents_dir / "scripts").glob("*.py"))) if (agents_dir / "scripts").is_dir() else 0
    extra_note = f", {third_party_count} third-party skipped" if third_party_count else ""
    print(
        f"OK: framework invariants passed ({checked_count} synced skills{extra_note}, "
        f"{sh_count} sh + {py_count} py scripts syntax-valid, root hygiene clean)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
