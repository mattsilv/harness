"""Offline CLI tests using disposable projects and upstreams."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "harness"


class Sync(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project"
        self.project.mkdir()
        self.repo = self.root / "repo"
        self.src = self.repo / "template"
        self.src.mkdir(parents=True)
        self.version = self.repo / "VERSION"
        self.version.write_text("1")
        self.rules = self.src / "AGENTS.md"
        self.rules.write_text("one\n")
        (self.src / "extra").write_text("extra\n")
        self.state = self.project / ".harness"
        self.applied = self.state / "version"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("HARNESS_SYNC_")}
        self.env.update(HOME=str(self.root), GIT_ALLOW_PROTOCOL="file",
                        HARNESS_SYNC_SOURCE=str(self.src))

    def cli(self, *args, fail=False):
        r = subprocess.run([sys.executable, CLI, *args], cwd=self.project, env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode != 0, fail, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def test_invalid_template_never_removes_files(self):
        self.cli("init")
        for name in ("missing", "empty", "unrelated", "link", "blank"):
            src = self.root / name
            if name != "missing":
                src.mkdir()
            if name == "unrelated":
                (src / "README").write_text("unrelated")
            if name == "link":
                (src / "AGENTS.md").symlink_to(self.rules)
            if name == "blank":
                (src / "AGENTS.md").write_text("   ")
            self.env["HARNESS_SYNC_SOURCE"] = str(src)
            self.cli("apply", fail=True)
            self.assertEqual((self.project / "extra").read_text(), "extra\n")
            self.assertTrue((self.state / "base/extra").exists())
        self.env["HARNESS_SYNC_SOURCE"] = ""
        self.cli("init", fail=True)

    def test_partial_and_edited_removal(self):
        self.cli("init")
        self.version.write_text("2")
        self.rules.write_text("two\n")
        (self.src / "extra").unlink()
        self.cli("apply", "AGENTS.md")
        self.assertEqual(self.applied.read_text(), "1\n")
        (self.project / "extra").write_text("local")
        self.cli("apply", fail=True)
        self.assertEqual(self.applied.read_text(), "1\n")
        (self.project / "extra").unlink()
        self.cli("apply")
        self.assertEqual(self.applied.read_text(), "2\n")

    def test_conflict_blocks_completion_until_resolved(self):
        self.cli("init")
        self.version.write_text("2")
        self.rules.write_text("two\n")
        local = self.project / "AGENTS.md"
        local.write_text("local\n")
        self.cli("apply", fail=True)
        self.cli("apply", fail=True)
        self.assertEqual(self.applied.read_text(), "1\n")
        local.write_text("resolved\n")
        self.cli("apply")
        self.assertEqual(self.applied.read_text(), "2\n")

    def test_init_preserves_existing_rules_without_claiming_completion(self):
        (self.project / "AGENTS.md").write_text("existing\n")
        self.cli("init")
        self.assertFalse(self.applied.exists())
