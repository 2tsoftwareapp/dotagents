#!/usr/bin/env python3
"""Unit tests for detect-stack.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "detect-stack.py"

SAMPLE_PROJECT_MD = """# Project-specific context

## Project
- **Name / goal:** TODO

## Stack and versions
- Runtime/framework: TODO
- Language/toolchain: TODO

## Commands (cross-check against the package files and CI)
- Install: `TODO`
- Run dev environment: `TODO`
- Unit test: `TODO`
- Lint/format: `TODO`
- Type check: `TODO`
- Build: `custom-build-cmd`
"""


def run_detect(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestDetectStack(unittest.TestCase):
    def test_detects_bun_typescript_and_fills_only_todos(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bun.lock").write_text("", encoding="utf-8")
            (root / "package.json").write_text(
                json.dumps(
                    {
                        "name": "demo-web",
                        "dependencies": {"react": "19.0.0"},
                        "devDependencies": {"typescript": "5.8.0"},
                        "scripts": {
                            "dev": "vite",
                            "test": "bun test",
                            "lint": "eslint .",
                            "typecheck": "tsc --noEmit",
                            "build": "vite build",
                        },
                    }
                ),
                encoding="utf-8",
            )
            proj_md = root / ".agents" / "rules" / "project.md"
            proj_md.parent.mkdir(parents=True)
            proj_md.write_text(SAMPLE_PROJECT_MD, encoding="utf-8")

            res = run_detect(str(root), "--write")
            self.assertEqual(res.returncode, 0, res.stderr)
            updated = proj_md.read_text(encoding="utf-8")
            self.assertIn("- **Name / goal:** demo-web", updated)
            self.assertIn("- Install: `bun install`", updated)
            self.assertIn("- Unit test: `bun run test`", updated)
            self.assertIn("- Lint/format: `bun run lint`", updated)
            self.assertIn("- Type check: `bun run typecheck`", updated)
            self.assertIn("- Build: `custom-build-cmd`", updated)

    def test_detects_python_uv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "uv.lock").write_text("", encoding="utf-8")
            (root / "pyproject.toml").write_text(
                "[project]\nname = 'ml-app'\n[tool.pytest]\n[tool.ruff]\n",
                encoding="utf-8",
            )
            res = run_detect(str(root))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("uv sync", res.stdout)
            self.assertIn("uv run pytest", res.stdout)
            self.assertIn("uv run ruff check .", res.stdout)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestDetectStack)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    if result.wasSuccessful():
        print("test_detect_stack: ok")
        raise SystemExit(0)
    raise SystemExit(1)
