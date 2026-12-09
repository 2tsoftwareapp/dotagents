#!/usr/bin/env python3
"""Unit tests for check-guardrails.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check-guardrails.py"
TEMPLATE = Path(__file__).resolve().parent.parent / "template" / "guardrails.json"


def run_guardrails(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestCheckGuardrails(unittest.TestCase):
    def test_missing_config_skips_cleanly_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = run_guardrails(tmp)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("skipped", res.stdout)

    def test_missing_config_fails_when_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = run_guardrails(tmp, "--require-config")
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("guardrail config not found", res.stderr)

    def test_template_config_is_valid_and_enforces_all_three_categories(self) -> None:
        config = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".agents").mkdir()
            (root / ".agents" / "guardrails.json").write_text(
                json.dumps(config), encoding="utf-8"
            )
            # Allowed wrapper path should pass
            (root / "src" / "framework").mkdir(parents=True)
            (root / "src" / "framework" / "hook.ts").write_text(
                "export function useSafe() { useEffect(() => {}, []); }\n",
                encoding="utf-8",
            )
            # Clean product file should pass
            (root / "src" / "app").mkdir(parents=True)
            (root / "src" / "app" / "view.tsx").write_text(
                "export const View = () => <div>ok</div>;\n",
                encoding="utf-8",
            )
            res_clean = run_guardrails(str(root))
            self.assertEqual(res_clean.returncode, 0, res_clean.stderr)

            # 1. Banned pattern in product code
            (root / "src" / "app" / "bad.tsx").write_text(
                "useEffect(() => fetch('/api'), []);\n", encoding="utf-8"
            )
            # 2. Forbidden cross-boundary import
            (root / "electron-renderer").mkdir()
            (root / "electron-renderer" / "ui.ts").write_text(
                "import { db } from '../electron-main/db';\n", encoding="utf-8"
            )
            # 3. Untracked comment escape hatch vs tracked escape hatch
            (root / "src" / "app" / "suppress.ts").write_text(
                "// @ts-ignore because it is hard\n"
                "// @ts-ignore ISSUE-42 tracked migration\n",
                encoding="utf-8",
            )

            res_fail = run_guardrails(str(root))
            self.assertNotEqual(res_fail.returncode, 0)
            self.assertIn("no-use-effect-in-product-code", res_fail.stderr)
            self.assertIn("no-main-in-renderer", res_fail.stderr)
            self.assertIn("no-untracked-lint-disable", res_fail.stderr)
            self.assertNotIn("ISSUE-42", res_fail.stderr)
            self.assertNotIn("src/framework/hook.ts", res_fail.stderr)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestCheckGuardrails)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    if result.wasSuccessful():
        print("test_guardrails: ok")
        raise SystemExit(0)
    raise SystemExit(1)
