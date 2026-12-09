#!/usr/bin/env python3
"""Unit tests for check-diff-invariants.py."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check-diff-invariants.py"


def run_diff_check(diff_text: str, *extra_args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--stdin", *extra_args],
        input=diff_text,
        capture_output=True,
        text=True,
        check=False,
    )


class TestCheckDiffInvariants(unittest.TestCase):
    def test_clean_diff_passes(self) -> None:
        diff = (
            "diff --git a/src/math.py b/src/math.py\n"
            "+++ b/src/math.py\n"
            "+def add(a, b):\n"
            "+    return a + b\n"
            "diff --git a/tests/test_math.py b/tests/test_math.py\n"
            "+++ b/tests/test_math.py\n"
            "+def test_add():\n"
            "+    assert add(1, 2) == 3\n"
        )
        res = run_diff_check(diff)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("OK:", res.stdout)

    def test_policy_tamper_rejected_unless_allowed(self) -> None:
        diff = (
            "diff --git a/.agents/guardrails.json b/.agents/guardrails.json\n"
            "+++ b/.agents/guardrails.json\n"
            "+{}\n"
        )
        res_fail = run_diff_check(diff)
        self.assertNotEqual(res_fail.returncode, 0)
        self.assertIn("policy-tamper", res_fail.stderr)

        res_ok = run_diff_check(diff, "--allow-policy-edit")
        self.assertEqual(res_ok.returncode, 0, res_ok.stderr)

    def test_test_skip_detected(self) -> None:
        diff = (
            "diff --git a/tests/test_login.py b/tests/test_login.py\n"
            "+++ b/tests/test_login.py\n"
            "+@pytest.mark.skip(reason='flaky')\n"
            "+def test_login():\n"
            "+    pass\n"
        )
        res = run_diff_check(diff)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("test-skip-pytest", res.stderr)

    def test_scoped_allow_paths_enforced(self) -> None:
        diff = (
            "diff --git a/src/app.ts b/src/app.ts\n"
            "+++ b/src/app.ts\n"
            "+export const x = 1;\n"
            "diff --git a/tests/app.test.ts b/tests/app.test.ts\n"
            "+++ b/tests/app.test.ts\n"
            "+test('ok', () => expect(1).toBe(1));\n"
        )
        res = run_diff_check(diff, "--allow-paths", "tests/**")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("out-of-scope-path", res.stderr)
        self.assertIn("src/app.ts", res.stderr)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestCheckDiffInvariants)
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    if result.wasSuccessful():
        print("test_check_diff_invariants: ok")
        raise SystemExit(0)
    raise SystemExit(1)
