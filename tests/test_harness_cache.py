"""Exercise the CLI with real local upstreams and one shared home directory."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "harness"


class UpstreamCache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def project(self, version):
        project = self.home / version
        (project / ".harness").mkdir(parents=True)
        (project / "PROJECT_CONFIG.md").write_text("**Required CI check:** `none`\n")
        repo = project / "upstream"
        (repo / "template").mkdir(parents=True)
        (repo / "VERSION").write_text(version)
        (repo / "template" / "AGENTS.md").write_text("rules")
        (repo / "template" / f"rule-{version}.md").write_text(version)
        for args in (["init", "-q"], ["add", "."], ["-c", "user.name=Test",
                     "-c", "user.email=test@example.invalid", "commit", "-qm", "seed"]):
            subprocess.run(["git", *args], cwd=repo, check=True)
        return project

    def check(self, project, source):
        env = dict(os.environ, HOME=str(self.home), HARNESS_SYNC_REPO=str(source))
        env.pop("HARNESS_SYNC_SOURCE", None)
        env.pop("HARNESS_SYNC_REF", None)
        output = subprocess.check_output([sys.executable, CLI, "check"], cwd=project,
                                         env=env, text=True)
        self.assertIn(f"→ v{project.name}): AGENTS.md, rule-{project.name}.md", output)

    def test_switch_within_ttl_and_reuse_first_cache_offline(self):
        a, b = self.project("1"), self.project("2")
        self.check(a, a / "upstream")
        self.check(b, b / "upstream")
        (a / "upstream").rename(a / "offline")
        self.check(a, a / "upstream")

    def test_relative_sources_resolve_against_project(self):
        self.check(self.project("1"), "./upstream")
        self.check(self.project("2"), "./upstream")
