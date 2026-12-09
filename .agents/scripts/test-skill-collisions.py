#!/usr/bin/env python3
"""Unit tests for check-skill-collisions.py."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check-skill-collisions.py"


def run_check(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def write_skill(skills_dir: Path, name: str, description: str, when_to_use: str) -> None:
    d = skills_dir / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: \"{description}\"\n---\n\n"
        f"# {name}\n\n## When to use\n{when_to_use}\n\n"
        "## When not to use\n- Never\n\n## Process\n1. Do it\n\n## Rules\n- Be safe\n\n## Completion criteria\n- Done\n",
        encoding="utf-8",
    )


class TestSkillCollisions(unittest.TestCase):
    def test_distinct_skills_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skills_dir = Path(tmp)
            write_skill(
                skills_dir,
                "database-migration",
                "Plan and verify SQL schema migrations with rollback safety.",
                "- Adding tables, indexes or column backfills in Postgres.",
            )
            write_skill(
                skills_dir,
                "frontend-accessibility",
                "Audit keyboard navigation, ARIA attributes and contrast ratios.",
                "- Reviewing React components for WCAG compliance.",
            )
            res = run_check(str(skills_dir))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("OK:", res.stdout)

    def test_overlapping_skills_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            skills_dir = Path(tmp)
            write_skill(
                skills_dir,
                "review-pull-request",
                "Review pull request diffs for bugs, regressions, security and test coverage before merge.",
                "- Reviewing a pull request diff before merging to main.",
            )
            write_skill(
                skills_dir,
                "pr-diff-auditor",
                "Audit pull request diffs for bugs, regressions, security and test coverage prior to merge.",
                "- Reviewing a pull request diff before merging.",
            )
            res = run_check(str(skills_dir))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("review-pull-request", res.stderr)
            self.assertIn("pr-diff-auditor", res.stderr)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestSkillCollisions)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    if result.wasSuccessful():
        print("test_skill_collisions: ok")
        raise SystemExit(0)
    raise SystemExit(1)
