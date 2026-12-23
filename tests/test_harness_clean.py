"""`harness clean` against a real scratch repo and a stub `gh`."""
import json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[1] / "harness"
GH = """#!/usr/bin/env python3
import os, sys
path = next(a for a in sys.argv[1:] if a.startswith("repos/"))
if os.path.exists(os.environ["STUB"] + "/fail"):
    sys.exit("HTTP 502")
if "/pulls" in path:
    print(open(os.environ["STUB"] + "/prs").read(), end="")
elif "/branches" in path:
    print('"guarded"')
elif os.path.exists(os.environ["STUB"] + "/badhint"):
    print("not json")
else:
    print('{"delete_branch_on_merge": false}')
"""


class Clean(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "repo"
        stub = self.root / "bin"
        stub.mkdir()
        (stub / "gh").write_text(GH)
        (stub / "gh").chmod(0o755)
        self.env = {**os.environ, "PATH": f"{stub}:{os.environ['PATH']}", "STUB": str(self.root),
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        self.prs = []
        self.git("init", "-q", "--bare", "-b", "main", str(self.root / "origin"), cwd=self.root)
        self.git("clone", "-q", str(self.root / "origin"), str(self.repo), cwd=self.root)
        self.git("switch", "-q", "-c", "main")
        (self.repo / ".gitignore").write_text(".env\nnode_modules/\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.git("push", "-q", "-u", "origin", "main")
        self.git("remote", "set-head", "origin", "main")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, env=self.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def branch(self, name, pr=None, worktree=False, idle=True, commit=True, push=True):
        """A branch with one commit; `pr` is None, "merged" (as a squash, so not an ancestor) or "open"."""
        path = self.root / name.replace("/", "-")
        self.git("worktree", "add", "-q", "-b", name, str(path), "main")
        if commit:
            self.git("commit", "-q", "--allow-empty", "-m", name, cwd=path)
        if push:
            self.git("push", "-q", "origin", name, cwd=path)
        if pr:
            self.prs.append({"number": len(self.prs) + 1, "open": pr == "open", "merged": pr == "merged",
                             "ours": True, "head": name, "sha": self.git("rev-parse", name), "base": "main"})
        if not worktree:
            self.git("worktree", "remove", str(path))
        elif idle:
            self.age(path)
        return path

    def age(self, path):
        old = time.time() - 3 * 86400
        gitdir = Path(self.git("rev-parse", "--absolute-git-dir", cwd=path))
        for p in (path, gitdir / "HEAD", gitdir / "logs/HEAD"):
            os.utime(p, (old, old))

    def clean(self, *args, code=0):
        (self.root / "prs").write_text("\n".join(map(json.dumps, self.prs)))
        r = subprocess.run([sys.executable, str(HARNESS), "clean", *args], cwd=self.repo, env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def local(self):
        return set(self.git("for-each-ref", "--format=%(refname:short)", "refs/heads").split())

    def remote(self):
        return {x.split("refs/heads/")[1] for x in self.git("ls-remote", "--heads", "origin").splitlines()}

    def test_preview_deletes_nothing_and_apply_removes_only_merged(self):
        done = self.branch("done", "merged", worktree=True)
        self.branch("old", "merged")
        self.branch("empty", commit=False, push=False)
        self.branch("unmerged")
        self.branch("review", "open")
        before = self.local(), self.remote()
        self.assertIn("would remove branch old", self.clean())
        self.assertEqual(before, (self.local(), self.remote()))
        self.assertTrue(done.is_dir())
        out = self.clean("--apply")
        self.assertFalse(done.exists())
        self.assertEqual(self.local(), {"main", "unmerged", "review"})
        self.assertEqual(self.remote(), {"main", "unmerged", "review"})
        self.assertIn("kept branch unmerged: commits not merged", out)
        self.assertIn("delete_branch_on_merge=true", out)

    def test_uncommitted_work_survives_on_a_branch_that_looks_merged(self):
        path = self.branch("lost", commit=False, push=False, worktree=True)
        (path / "new.py").write_text("work\n")
        self.age(path)
        out = self.clean("--apply")
        self.assertTrue((path / "new.py").is_file())
        self.assertIn("lost", self.local())
        self.assertIn("UNCOMMITTED WORK in 1 path(s)", out)

    def test_keeps_recent_locked_detached_and_secret_holding_worktrees(self):
        recent = self.branch("recent", "merged", worktree=True, idle=False)
        locked = self.branch("locked", "merged", worktree=True)
        self.git("worktree", "lock", str(locked))
        secret = self.branch("secret", "merged", worktree=True)
        (secret / ".env").write_text("X=1\n")
        self.age(secret)
        detached = self.root / "detached"
        self.git("worktree", "add", "-q", "--detach", str(detached), "main")
        self.age(detached)
        out = self.clean("--apply")
        for path in (recent, locked, secret, detached):
            self.assertTrue(path.is_dir(), out)
        self.assertLessEqual({"recent", "locked", "secret"}, self.local())
        self.assertIn("a build may not recreate: .env", out)

    def test_rebuildable_ignored_files_do_not_keep_a_worktree(self):
        path = self.branch("deps", "merged", worktree=True)
        (path / "node_modules").mkdir()
        (path / "node_modules/x").write_text("x")
        self.age(path)
        self.clean("--apply")
        self.assertFalse(path.exists())

    def test_commits_after_the_merge_and_reused_names_survive(self):
        path = self.branch("more", "merged", worktree=True)
        self.git("commit", "-q", "--allow-empty", "-m", "later", cwd=path)
        self.git("push", "-q", "origin", "more", cwd=path)
        self.age(path)
        self.clean("--apply")
        self.assertTrue(path.is_dir())
        self.assertIn("more", self.local() & self.remote())

    def test_protected_long_lived_and_new_remote_branches_survive(self):
        for name in ("guarded", "staging", "release/1"):
            self.branch(name, "merged")
        self.branch("fresh", commit=False)  # just pushed elsewhere, no commits or PR yet
        self.clean("--apply")
        self.assertLessEqual({"guarded", "staging", "release/1", "fresh"}, self.remote())

    def test_base_of_an_open_fork_pr_survives(self):
        self.branch("next", "merged")
        self.prs.append({"number": 9, "ours": False, "open": True, "merged": False, "head": "main",
                         "sha": "0" * 40, "base": "next"})
        self.clean("--apply")
        self.assertIn("next", self.local() & self.remote())

    def test_work_that_git_status_hides_survives(self):
        untracked = self.branch("untracked", commit=False, push=False, worktree=True)
        self.git("config", "status.showUntrackedFiles", "no")
        (untracked / "new.py").write_text("work\n")
        hidden = self.branch("hidden", "merged", worktree=True)
        self.git("update-index", "--skip-worktree", ".gitignore", cwd=hidden)
        (hidden / ".gitignore").write_text("edited\n")
        database = self.branch("database", "merged", worktree=True)
        (database / ".gitignore").write_text(".wrangler/\n")
        self.git("commit", "-qam", "ignore", cwd=database)
        self.prs[-1]["sha"] = self.git("rev-parse", "database")
        (database / ".wrangler").mkdir()
        (database / ".wrangler/a.sqlite").write_text("rows")
        for path in (untracked, hidden, database):
            self.age(path)
        out = self.clean("--apply")
        for path in (untracked, hidden, database):
            self.assertTrue(path.is_dir(), out)
        self.assertIn("UNCOMMITTED WORK", out)
        self.assertIn("recreate: .wrangler/", out)

    def test_failed_settings_hint_does_not_fail_the_cleanup(self):
        self.branch("old", "merged")
        (self.root / "badhint").touch()
        self.assertIn("harness clean: 2 removed", self.clean("--apply"))

    def test_unreadable_github_removes_nothing(self):
        self.branch("old", "merged")
        (self.root / "fail").touch()
        self.assertIn("nothing was removed", self.clean("--apply", code=1))
        self.assertIn("old", self.local() & self.remote())

    def test_unknown_argument_is_refused(self):
        self.branch("old", "merged")
        self.clean("--aply", code=1)
        self.assertIn("old", self.local())


if __name__ == "__main__":
    unittest.main()
