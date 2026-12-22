import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import handoff
import cross_claude
import install
import loop
from temp_cleanup import RetryingTemporaryDirectory


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test")
        (self.root / "source.txt").write_text("version 1")
        self.git("add", "source.txt")
        self.git("commit", "-qm", "initial")
        self.brief = {"goal": "continue", "next_steps": ["test"], "constraints": [],
                      "checks": [], "open_issues": []}

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return handoff.git(self.root, *args)

    def test_round_trip_both_providers(self):
        for target in ("claude", "codex"):
            baton = handoff.create(self.root, self.brief, target)
            self.assertEqual(handoff.validate(self.root, baton)["commit"], baton["commit"])

    def test_dirty_create_rejected(self):
        (self.root / "source.txt").write_text("dirty")
        with self.assertRaisesRegex(ValueError, "Commit"):
            handoff.create(self.root, self.brief, "codex")

    def test_new_commit_invalidates_baton(self):
        baton = handoff.create(self.root, self.brief, "codex")
        self.git("commit", "--allow-empty", "-qm", "changed")
        with self.assertRaisesRegex(ValueError, "Stale"):
            handoff.validate(self.root, baton)

    def test_untracked_changes_rejected(self):
        baton = handoff.create(self.root, self.brief, "claude")
        (self.root / "unknown.txt").write_text("preserve me")
        with self.assertRaises(ValueError):
            handoff.validate(self.root, baton)

    def test_wrong_root_rejected(self):
        folder = self.root / "nested"
        folder.mkdir()
        with self.assertRaisesRegex(ValueError, "actual"):
            handoff.state(folder)


class ReviewTests(unittest.TestCase):
    def test_error_and_empty_are_not_approval(self):
        for raw in ('{}', '{"is_error":true}', 'invalid', '{"structured_output":{"verdict":"APPROVE"}}'):
            with self.assertRaises(ValueError):
                cross_claude.parse_result(raw)

    def test_three_verdicts(self):
        for verdict in ("APPROVE", "REQUEST_CHANGES", "UNVERIFIED"):
            result = {"verdict": verdict, "summary": "Reviewed packet", "findings": [], "limitations": []}
            self.assertEqual(cross_claude.parse_result(json.dumps({"structured_output": result})), result)

    def test_tools_hooks_mcp_disabled_without_permission_bypass(self):
        args = cross_claude.command("claude")
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", args)
        self.assertIn('{"disableAllHooks":true}', args)
        self.assertNotIn("--dangerously-skip-permissions", args)
        self.assertNotIn("--model", args)

    def fake_cli(self, directory, verdict="APPROVE", exit_code=0):
        path = Path(directory) / "claude"
        payload = json.dumps({"structured_output": {"verdict": verdict, "summary": "fixture",
                                                    "findings": [], "limitations": []}})
        path.write_text("#!/usr/bin/env python3\nimport sys\nsys.stdin.read()\nprint(" + repr(payload) +
                        ")\nsys.exit(" + str(exit_code) + ")\n")
        path.chmod(0o755)
        return str(path)

    def test_process_success_and_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            cli = self.fake_cli(folder)
            self.assertEqual(cross_claude.run(cli, "packet", "review", None, 5)["verdict"], "APPROVE")
            self.fake_cli(folder, exit_code=1)
            with self.assertRaisesRegex(ValueError, "failed"):
                cross_claude.run(cli, "packet", "review", None, 5)

    def test_timeout_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            cli = Path(folder) / "claude"
            cli.write_text("#!/usr/bin/env python3\nimport time\ntime.sleep(20)\n")
            cli.chmod(0o755)
            with self.assertRaisesRegex(ValueError, "timeout"):
                cross_claude.run(str(cli), "packet", "review", None, 0.05)

    def test_missing_cli_creates_unverified_report(self):
        with tempfile.TemporaryDirectory() as folder:
            packet = Path(folder) / "packet.md"
            output = Path(folder) / "report.json"
            packet.write_text("review this")
            with patch.object(sys, "argv", ["cross_claude.py", "--packet", str(packet), "--output", str(output)]), \
                    patch.object(cross_claude.shutil, "which", return_value=None):
                self.assertEqual(cross_claude.main(), 2)
            self.assertEqual(json.loads(output.read_text())["verdict"], "UNVERIFIED")


class InstallerTests(unittest.TestCase):
    def test_repeatable_preserves_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            (target / "AGENTS.md").write_text("User instructions\n")
            (target / ".codex").mkdir()
            (target / ".codex/config.toml").write_text('model = "user-model"\n[agents]\nenabled = false\nmax_threads = 2\n')
            self.assertTrue(install.install(target))
            self.assertEqual(install.install(target), [])
            self.assertIn("User instructions", (target / "AGENTS.md").read_text())
            self.assertIn('model = "user-model"', (target / ".codex/config.toml").read_text())
            self.assertIn("enabled = false", (target / ".codex/config.toml").read_text())
            self.assertTrue((target / ".agents/skills/ju-orchestrator/scripts/handoff.py").exists())

    def test_conflict_causes_no_other_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            conflict = target / ".agents/skills/ju-handoff/SKILL.md"
            conflict.parent.mkdir(parents=True)
            conflict.write_text("user file")
            with self.assertRaisesRegex(ValueError, "Conflict"):
                install.install(target)
            self.assertFalse((target / "AGENTS.md").exists())
            self.assertEqual(conflict.read_text(), "user file")

    def test_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
            target = Path(folder)
            (target / ".agents").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                install.install(target)
            self.assertEqual(list(Path(outside).iterdir()), [])

    def test_installed_handoff_cli_round_trip(self):
        with RetryingTemporaryDirectory() as folder:
            target = Path(folder)
            install.install(target)
            # 임시 저장소만 격리한다. 사용자 전역 Git 설정·훅은 바꾸지 않는다.
            commands = [("init", "-q"), ("config", "core.fsmonitor", "false"),
                        ("config", "maintenance.auto", "false"), ("config", "gc.auto", "0"),
                        ("config", "core.hooksPath", str(target / '.git/no-hooks')),
                        ("config", "commit.gpgSign", "false"),
                        ("config", "user.email", "test@example.invalid"),
                        ("config", "user.name", "Test"), ("add", "."), ("commit", "-qm", "fixture")]
            for args in commands:
                subprocess.run(["git", "-C", str(target), *args], check=True, capture_output=True)
            runtime = target / ".harness"
            runtime.mkdir(exist_ok=True)
            brief = runtime / "brief.json"
            brief.write_text(json.dumps({"goal": "continue", "next_steps": ["test"],
                "constraints": [], "checks": [], "open_issues": []}))
            baton = runtime / "baton.json"
            helper = target / ".agents/skills/ju-orchestrator/scripts/handoff.py"
            common = [sys.executable, str(helper), "--project", str(target)]
            subprocess.run(common + ["create", "--brief", str(brief), "--target", "codex",
                                     "--output", str(baton)], check=True, capture_output=True)
            result = subprocess.run(common + ["validate", "--baton", str(baton)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("PASS", result.stdout)
            (target / "README-new.txt").write_text("uncommitted")
            result = subprocess.run(common + ["validate", "--baton", str(baton)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)


class LoopTests(unittest.TestCase):
    def row(self, revision="r1", verdict="REQUEST_CHANGES", findings=None, checks=False):
        return {"revision": revision, "verdict": verdict,
                "findings": ["BUG-1"] if findings is None else findings, "checks_passed": checks}

    def test_no_records_or_stale_revision_unverified(self):
        self.assertEqual(loop.judge([], "r1"), "UNVERIFIED")
        self.assertEqual(loop.judge([self.row(verdict="APPROVE", findings=[], checks=True)], "r2"), "UNVERIFIED")

    def test_done_requires_checks(self):
        self.assertEqual(loop.judge([self.row(verdict="APPROVE", findings=[])], "r1"), "UNVERIFIED")
        self.assertEqual(loop.judge([self.row(verdict="APPROVE", findings=[], checks=True)], "r1"), "DONE")

    def test_repeat_or_stall_stops_loop(self):
        self.assertEqual(loop.judge([self.row(), self.row(revision="r2")], "r2"), "OSCILLATION")
        self.assertEqual(loop.judge([self.row(), self.row(revision="r2", findings=["BUG-2"])], "r2"), "STALL")

    def test_unverified_does_not_converge(self):
        self.assertEqual(loop.judge([self.row(verdict="UNVERIFIED", findings=[])], "r1"), "UNVERIFIED")

    def test_limit_and_progress(self):
        rows = [self.row(findings=["A", "B", "C"]), self.row(revision="r2", findings=["D", "E"]),
                self.row(revision="r3", findings=["F"])]
        self.assertEqual(loop.judge(rows[:2], "r2"), "CONVERGING")
        self.assertEqual(loop.judge(rows, "r3"), "EXHAUSTED")

    def test_corrupt_ledger_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "loop.json"
            path.write_text("[]")
            with self.assertRaises(ValueError):
                loop.load(path)
            self.assertEqual(path.read_text(), "[]")


if __name__ == "__main__":
    unittest.main()
