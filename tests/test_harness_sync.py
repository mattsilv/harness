"""Offline CLI tests using disposable projects and upstreams."""
import datetime
import json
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
        self.root = Path(tmp.name).resolve()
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
        self.src.rename(self.repo / "original")
        for name in ("missing", "empty", "unrelated", "link", "blank"):
            src = self.src
            if name != "missing":
                src.mkdir()
            if name == "unrelated":
                (src / "README").write_text("unrelated")
            if name == "link":
                (src / "AGENTS.md").symlink_to(self.repo / "original/AGENTS.md")
            if name == "blank":
                (src / "AGENTS.md").write_text("   ")
            self.env["HARNESS_SYNC_SOURCE"] = str(src)
            self.cli("apply", fail=True)
            self.assertEqual((self.project / "extra").read_text(), "extra\n")
            self.assertTrue((self.state / "base/extra").exists())
            if src.exists():
                src.rename(self.root / name)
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

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, "-c", "user.name=Test",
                                        "-c", "user.email=test@example.invalid", *args],
                                       env=self.env, text=True).strip()

    def commit(self, version):
        self.version.write_text(version)
        self.rules.write_text(version + "\n")
        self.git("add", ".")
        self.git("commit", "-qm", version)
        return self.git("rev-parse", "HEAD")

    def upstream(self):
        self.env.pop("HARNESS_SYNC_SOURCE")
        self.env["HARNESS_SYNC_REPO"] = str(self.repo)
        self.git("init", "-q")
        (self.src / "PROJECT_CONFIG.md").write_text("- **Harness updates:** `auto`\n")
        return self.commit("1")

    def test_review_binds_commit_even_with_same_version(self):
        self.upstream()
        self.cli("init", "--approve")
        self.assertIn("`approve`", (self.project / "PROJECT_CONFIG.md").read_text())
        second = self.commit("2")
        self.cli("apply", fail=True)
        self.assertIn(second, self.cli("diff"))
        self.git("commit", "--allow-empty", "-qm", "different commit")
        self.cli("apply", fail=True)
        self.assertEqual(self.applied.read_text(), "1\n")
        self.cli("diff")
        self.cli("apply")
        self.assertEqual(self.applied.read_text(), "2\n")

    def test_auto_updates_wait_a_week_unless_urgent(self):
        self.upstream()
        self.cli("init")
        installed = self.state / "installed.json"
        fresh = json.loads(installed.read_text())
        self.assertEqual(datetime.date.today().isoformat(), fresh["date"])
        self.commit("2")
        notice = "harness changed (v1 → v2"

        def check(days=0, **changes):
            for stamp in (self.root / ".cache/harness-sync/sources").glob("*/*"):
                if stamp.is_file() and len(stamp.name) == 64:
                    stamp.unlink()  # drop the one-hour freshness stamp
            date = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
            installed.write_text(json.dumps({**fresh, "date": date, **changes}))
            return self.cli("check")

        self.assertNotIn(notice, check(days=6))
        self.assertIn(notice, check(days=7))
        self.assertIn(notice, check(date=None), "installs from before v72 have no date")
        self.assertIn(notice, check(date="garbage"))
        self.assertIn(notice, check(days=-30), "a far-future date must not silence updates")
        changelog = self.repo / "CHANGELOG.md"
        changelog.write_text("- **1** · 2026-01-01 · #1 · Urgent: old\n- **2** · 2026-01-02 · #2 · Not urgent\n")
        self.git("add", "."); self.git("commit", "-qm", "log")
        self.assertNotIn(notice, check(), "an urgent release already applied does not count")
        changelog.write_text("- **2** · 2026-01-02 · #2 · Urgent: fix\n")
        self.git("add", "."); self.git("commit", "-qm", "urgent")
        self.assertIn(notice, check())
        config = self.project / "PROJECT_CONFIG.md"
        config.write_text(config.read_text().replace("`auto`", "`approve`"))
        changelog.write_text("")
        self.git("add", "."); self.git("commit", "-qm", "clear")
        self.assertIn(notice, check(), "approve keeps reporting every release")

    def test_auto_still_honors_diff(self):
        self.upstream()
        self.cli("init")
        self.commit("2")
        self.cli("diff")
        self.commit("3")
        self.cli("apply", fail=True)
        self.assertEqual((self.project / "AGENTS.md").read_text(), "1\n")

    def test_lock_bootstraps_clean_home_and_offline(self):
        first = self.upstream()
        self.git("tag", "v1")
        self.commit("2")
        self.env["HARNESS_SYNC_REF"] = "v1"
        self.cli("init", "--lock", "--approve")
        lock = self.state / "lock.json"
        self.assertEqual(json.loads(lock.read_text()), {"repo": str(self.repo), "commit": first})
        self.env.pop("HARNESS_SYNC_REF")
        self.env.pop("HARNESS_SYNC_REPO")
        self.repo.rename(self.root / "offline")
        self.assertIn(first, self.cli("diff"))
        (self.root / "offline").rename(self.repo)
        self.env["HOME"] = str(self.root / "clean")
        (self.root / "clean").mkdir()
        self.assertIn(first, self.cli("diff"))
        self.repo.rename(self.root / "offline")
        self.cli("apply")
        self.assertEqual(json.loads((self.state / "installed.json").read_text())["commit"], first)
        lock.unlink()
        self.cli("apply", fail=True)

    def test_source_or_ref_disappears(self):
        self.upstream()
        self.git("tag", "release")
        self.env["HARNESS_SYNC_REF"] = "release"
        self.cli("init")
        self.env.pop("HARNESS_SYNC_REF")
        self.assertIn("ref", self.cli("apply", fail=True))
        self.env.pop("HARNESS_SYNC_REPO")
        self.assertIn("source", self.cli("apply", fail=True))
        self.assertEqual(self.applied.read_text(), "1\n")

    def test_invalid_pin_and_offline_miss(self):
        self.upstream()
        self.cli("init", "--lock")
        lock = self.state / "lock.json"
        self.env["HARNESS_SYNC_REPO"] = str(self.root / "other")
        self.cli("apply", fail=True)
        self.env.pop("HARNESS_SYNC_REPO")
        for commit in ("", "HEAD", "1" * 40):
            lock.write_text(json.dumps({"repo": str(self.repo), "commit": commit}))
            self.cli("apply", fail=True)
        lock.write_text("{}")
        self.cli("apply", fail=True)
        lock.write_text(json.dumps({"repo": str(self.repo), "commit": self.commit("2")}))
        self.repo.rename(self.root / "offline")
        self.cli("apply", fail=True)
        self.assertEqual(self.applied.read_text(), "1\n")

    def test_partial_keeps_last_installed_commit(self):
        first = self.upstream()
        self.cli("init")
        (self.src / "extra").write_text("changed")
        second = self.commit("2")
        self.cli("apply", "extra")
        installed = self.state / "installed.json"
        self.assertEqual(json.loads(installed.read_text())["commit"], first)
        self.cli("apply")
        self.assertEqual(json.loads(installed.read_text())["commit"], second)

    def test_local_review_is_bound_to_content(self):
        self.cli("init")
        self.cli("diff")
        self.rules.write_text("unreviewed")
        self.cli("apply", fail=True)
        self.assertEqual((self.project / "AGENTS.md").read_text(), "one\n")

    def test_clean_install_from_lock_alone(self):
        first = self.upstream()
        self.commit("2")
        self.env.pop("HARNESS_SYNC_REPO")
        self.state.mkdir()
        (self.state / "lock.json").write_text(json.dumps({"repo": str(self.repo), "commit": first}))
        self.cli("init", "--approve")
        self.assertEqual(self.applied.read_text(), "1\n")
        self.assertEqual((self.project / "AGENTS.md").read_text(), "1\n")

    def test_invalid_git_source_and_failed_refresh(self):
        self.upstream()
        self.cli("init")
        self.rules.unlink()
        self.git("add", ".")
        self.git("commit", "-qm", "missing rules")
        self.cli("apply", fail=True)
        self.repo.rename(self.root / "offline")
        self.cli("diff", fail=True)
        self.cli("apply", fail=True)
        self.assertTrue((self.project / "AGENTS.md").exists())
        self.assertEqual(self.applied.read_text(), "1\n")

    def test_legacy_auto_and_existing_baseline(self):
        self.upstream()
        self.cli("init")
        (self.state / "installed.json").unlink()
        second = self.commit("2")
        self.cli("apply")
        self.assertEqual(json.loads((self.state / "installed.json").read_text())["commit"], second)

    def test_lock_change_requires_new_review(self):
        first = self.upstream()
        self.cli("init", "--lock", "--approve")
        self.cli("diff")
        lock = self.state / "lock.json"
        second = self.commit("2")
        lock.write_text(lock.read_text().replace(first, second))
        self.cli("apply", fail=True)
        self.assertEqual(self.applied.read_text(), "1\n")
        self.cli("diff")
        self.cli("apply")
        self.assertEqual(self.applied.read_text(), "2\n")

    def test_reject_credentials_in_lock(self):
        self.state.mkdir()
        (self.state / "lock.json").write_text(json.dumps({
            "repo": "https://user:example@example.invalid/template", "commit": "1" * 40}))
        error = self.cli("init", fail=True)
        self.assertIn("credential-free", error)
        self.assertNotIn("user:example", error)

    def test_review_before_initial_install(self):
        self.upstream()
        self.cli("diff")
        self.commit("2")
        self.cli("init", "--lock", "--approve", fail=True)
        self.assertFalse(self.state.exists())

    def test_local_preview_cannot_replace_locked_source(self):
        self.upstream()
        self.cli("init", "--lock")
        self.env["HARNESS_SYNC_SOURCE"] = str(self.src)
        self.cli("diff")
        self.cli("apply", fail=True)
        self.env.pop("HARNESS_SYNC_SOURCE")
        self.cli("apply", fail=True)
        self.cli("diff")
        self.cli("apply")
