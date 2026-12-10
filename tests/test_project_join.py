import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from project_join import main


class ProjectJoinTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "primary"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test")
        self.git("remote", "add", "origin", "https://git.example.invalid/bsn/bsn.ipalet.geni.git")
        (self.root / ".ai-memory.toml").write_text('workspace = "default"\nproject = "bsn-bsn.ipalet.geni"\n')
        self.report = self.root / "OPASS/branches/features/VIETIS/report_main"
        self.cost = self.root / "OPASS/branches/features/VIETIS/cost_main"
        for module in (self.report, self.cost):
            (module / "backend").mkdir(parents=True)
            (module / "backend/entry.cs").write_text("class BD13001Controller {}\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        self.commands = []

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True).strip()

    def invoke(self, directory, *args, index="hit"):
        real_run = subprocess.run

        def run(command, **kwargs):
            self.commands.append(command)
            if command[0] == "ai-memory":
                return subprocess.CompletedProcess(command, 0, '[{"path":"decisions/a.md","title":"Decision"}]', "")
            if command[0] == "xerj":
                self.assertNotIn("--", command)
                if index == "error":
                    return subprocess.CompletedProcess(command, 1, "", "index missing")
                prefix = "bsn-cost" if index == "wrong" else "bsn-report"
                path = str(self.cost / "backend/entry.cs") if index == "outside" else "backend/entry.cs"
                hits = {"hits": {"hits": [{"_index": prefix+"-docs", "_source": {"ax_path": path, "line": 2 if index == "stale" else 1}}]}}
                return subprocess.CompletedProcess(command, 0, json.dumps(hits), "")
            return real_run(command, **kwargs)

        output = io.StringIO()
        with patch("project_join.subprocess.run", side_effect=run), contextlib.redirect_stdout(output):
            code = main(["--cwd", str(directory), *args])
        return code, json.loads(output.getvalue())

    def test_nested_report_uses_explicit_scope_and_verified_path(self):
        code, result = self.invoke(self.report / "backend", "--symbol", "BD13001Controller")
        self.assertEqual(code, 0)
        self.assertEqual(result["prefix"], "bsn-report")
        self.assertEqual(result["memory_scope"], {"workspace": "default", "project": "bsn-bsn.ipalet.geni"})
        self.assertEqual(result["code"]["source"], "xerj")
        self.assertEqual(result["code"]["hits"][0]["path"], str(self.report / "backend/entry.cs"))

    def test_wrong_index_outside_path_and_unavailable_index_fall_back_locally(self):
        for index in ("wrong", "outside", "error", "stale"):
            with self.subTest(index=index):
                self.commands.clear()
                code, result = self.invoke(self.report, "--symbol", "BD13001Controller", index=index)
                self.assertEqual(code, 0)
                self.assertEqual(result["code"]["source"], "rg")
                self.assertEqual({hit["path"] for hit in result["code"]["hits"]}, {str(self.report / "backend/entry.cs")})
                self.assertEqual(sum(cmd[0] == "xerj" for cmd in self.commands), 1)

    def test_ambiguous_bsn_root_requires_module(self):
        code, result = self.invoke(self.root, "--symbol", "BD13001Controller")
        self.assertEqual(code, 2)
        self.assertIn("--module", result["error"])
        self.assertFalse(any(cmd[0] in ("xerj", "ai-memory") for cmd in self.commands))

    def test_rejects_conflicting_prefix_before_retrieval(self):
        code, result = self.invoke(self.report, "--prefix", "bsn-cost", "--symbol", "BD13001Controller")
        self.assertEqual(code, 2)
        self.assertIn("bsn-report", result["error"])
        self.assertFalse(any(cmd[0] in ("xerj", "ai-memory") for cmd in self.commands))

    def test_explicit_module_does_not_include_old_module_rules(self):
        (self.cost / "AGENTS.md").write_text("Cost instructions")
        (self.report / "AGENTS.md").write_text("Report instructions")
        code, result = self.invoke(self.cost, "--module", "report_main")
        self.assertEqual(code, 0)
        self.assertIn(str(self.report / "AGENTS.md"), result["rules"])
        self.assertNotIn(str(self.cost / "AGENTS.md"), result["rules"])

    def test_linked_worktree_reports_its_own_checkout_and_head(self):
        worktree = Path(self.tmp.name) / "linked"
        self.git("rm", "--cached", ".ai-memory.toml")
        self.git("commit", "-qm", "machine-local marker")
        self.git("worktree", "add", "-qb", "pilot", str(worktree))
        subprocess.run(["git", "-C", str(worktree), "commit", "--allow-empty", "-qm", "worktree"], check=True)
        code, result = self.invoke(worktree, "--module", "report_main", "--symbol", "BD13001Controller")
        self.assertEqual(code, 0)
        self.assertEqual(result["branch"], "pilot")
        self.assertEqual(result["memory_scope"]["project"], "bsn-bsn.ipalet.geni")
        self.assertEqual(result["root"], str(worktree))
        self.assertNotEqual(result["head"], self.git("rev-parse", "HEAD"))
        self.assertTrue(result["code"]["hits"][0]["path"].startswith(str(worktree)))

    def test_generic_repo_without_index_uses_local_search(self):
        self.git("remote", "set-url", "origin", "https://git.example.invalid/team/other.git")
        (self.root / ".ai-memory.toml").unlink()
        code, result = self.invoke(self.report, "--module", str(self.report.relative_to(self.root)), "--symbol", "BD13001Controller")
        self.assertEqual(code, 0)
        self.assertIsNone(result["prefix"])
        self.assertIsNone(result["memory_scope"])
        self.assertEqual(result["code"]["source"], "rg")
        self.assertFalse(any(cmd[0] in ("xerj", "ai-memory") for cmd in self.commands))
