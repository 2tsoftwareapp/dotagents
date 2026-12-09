#!/usr/bin/env python3
"""Unit tests for validate-framework.py."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "validate-framework.py"


def run_validator(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def create_minimal_framework(root: Path) -> Path:
    agents = root / ".agents"
    (agents / "skills" / "alpha-skill").mkdir(parents=True)
    (agents / "scripts").mkdir(parents=True)
    (root / "AGENTS.md").write_text("# Root entry\n", encoding="utf-8")
    (agents / "skills" / "alpha-skill" / "SKILL.md").write_text(
        "---\nname: alpha-skill\ndescription: test\n---\n# Alpha\n",
        encoding="utf-8",
    )
    (agents / "skills" / "README.md").write_text(
        "# Skills\n\n| Phase | Primary skill | Templates |\n|---|---|---|\n| Test | `alpha-skill` | none |\n",
        encoding="utf-8",
    )
    (agents / "scripts" / "ok.sh").write_text("#!/usr/bin/env bash\necho ok\n", encoding="utf-8")
    (agents / "scripts" / "ok.py").write_text("print('ok')\n", encoding="utf-8")
    return agents


class TestValidateFramework(unittest.TestCase):
    def test_valid_framework_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            agents = create_minimal_framework(Path(tmp))
            res = run_validator(str(agents))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("OK:", res.stdout)

    def test_unregistered_skill_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            agents = create_minimal_framework(Path(tmp))
            (agents / "skills" / "ghost-skill").mkdir()
            (agents / "skills" / "ghost-skill" / "SKILL.md").write_text(
                "---\nname: ghost-skill\ndescription: ghost\n---\n" + ("line\n" * 300),
                encoding="utf-8",
            )
            res = run_validator(str(agents))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Unregistered skill 'ghost-skill'", res.stderr)

            # With --registered-only, third-party/unregistered skills are skipped cleanly
            res_reg = run_validator("--registered-only", str(agents))
            self.assertEqual(res_reg.returncode, 0, res_reg.stderr)
            self.assertIn("1 third-party skipped", res_reg.stdout)

    def test_stale_readme_entry_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            agents = create_minimal_framework(Path(tmp))
            (agents / "skills" / "README.md").write_text(
                "# Skills\n| Phase | Primary skill | Templates |\n|---|---|---|\n"
                "| A | `alpha-skill` | - |\n| B | `deleted-skill` | - |\n",
                encoding="utf-8",
            )
            res = run_validator(str(agents))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Stale catalog entry 'deleted-skill'", res.stderr)

    def test_skill_line_budget_fails_when_exceeded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            agents = create_minimal_framework(Path(tmp))
            (agents / "skills" / "alpha-skill" / "SKILL.md").write_text(
                "line\n" * 30, encoding="utf-8"
            )
            res = run_validator(str(agents), "--max-skill-lines", "20")
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Skill prose bloat", res.stderr)

    def test_broken_shell_syntax_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            agents = create_minimal_framework(Path(tmp))
            (agents / "scripts" / "broken.sh").write_text(
                "#!/usr/bin/env bash\nif true; then\n", encoding="utf-8"
            )
            res = run_validator(str(agents))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Shell syntax error", res.stderr)

    def test_broken_python_syntax_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            agents = create_minimal_framework(Path(tmp))
            (agents / "scripts" / "broken.py").write_text("def oops(:\n", encoding="utf-8")
            res = run_validator(str(agents))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Python syntax error", res.stderr)

    def test_forbidden_root_report_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            agents = create_minimal_framework(root)
            (root / "report.md").write_text("# stray report\n", encoding="utf-8")
            res = run_validator(str(agents))
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Forbidden loose report file", res.stderr)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestValidateFramework)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    if result.wasSuccessful():
        print("test_validate_framework: ok")
        raise SystemExit(0)
    raise SystemExit(1)
