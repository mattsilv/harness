"""Fixture tests for the harness CLI: context size, required CI check, seeds, maintenance, audit."""
import contextlib, datetime, io, json, os, subprocess, tempfile, unittest
from unittest import mock
from importlib.machinery import SourceFileLoader
from pathlib import Path

import types
harness = types.ModuleType("harness")  # load_module() was removed in Python 3.15
SourceFileLoader("harness", str(Path(__file__).parent.parent / "harness")).exec_module(harness)


class OptionalGoals(unittest.TestCase):
    def test_missing_goal_never_blocks_setup(self):
        config = (Path(__file__).parent.parent / "template/PROJECT_CONFIG.md").read_text()
        goal = next(line for line in config.splitlines() if line.startswith("- **Project goal:**"))
        self.assertNotIn(harness.UNSET_MARKER, goal.lower())
        for line in (goal, "- **Project goal:** Set during setup.", ""):
            with mock.patch.object(harness, "read", return_value=line + "\n- **Merge policy:** Set during setup."):
                self.assertEqual(harness.unset_values(), ["Merge policy"])


class ContextSizeWarning(unittest.TestCase):
    def run_in(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for name, size in files.items():
            (Path(tmp.name) / name).write_text("x" * size)
        old = os.getcwd()
        os.chdir(tmp.name)
        self.addCleanup(os.chdir, old)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            harness.report_context_size()
        return out.getvalue()

    def test_warns_over_threshold(self):
        out = self.run_in({"AGENTS.md": 9000, "CLAUDE.md": 9000, "PROJECT_CONFIG.md": 9000})
        self.assertIn("always-loaded context", out)
        self.assertIn("27000", out)

    def test_quiet_under_threshold(self):
        out = self.run_in({"AGENTS.md": 100, "CLAUDE.md": 10, "PROJECT_CONFIG.md": 100})
        self.assertEqual("", out)


WORKFLOW = "on: [pull_request]\njobs:\n  checks:\n    runs-on: ubuntu-latest\n"
NOT_PROTECTED = (1, "", "gh: Branch not protected (HTTP 404)")
NO_RULES = (0, "[]", "")


def ok(data):
    return 0, json.dumps(data), ""


class RequiredCiCheck(unittest.TestCase):
    """report_ci_gate against stubbed `gh api` replies; no network."""

    def run_gate(self, gh, config="- **Merge policy:** `auto`\n", workflow=WORKFLOW, runs=1):
        """gh maps an API path suffix to (returncode, stdout, stderr), a list of them, or an exception."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "PROJECT_CONFIG.md").write_text(config)
        if workflow:
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / ".github" / "workflows" / "ci.yml").write_text(workflow)
        old = os.getcwd()
        os.chdir(root)
        self.addCleanup(os.chdir, old)
        calls = []

        def fake_run(cmd, **kw):
            if cmd[0] != "gh":
                return subprocess.CompletedProcess(cmd, 0, "origin/main\n", "")
            calls.append(cmd[2])
            reply = next((v for k, v in gh.items() if cmd[2].endswith(k)), None)
            if reply is None and cmd[2] == "repos/{owner}/{repo}":
                reply = ok({"allow_auto_merge": True})
            if isinstance(reply, list):
                reply = reply.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return subprocess.CompletedProcess(cmd, *reply)

        outs = []
        with mock.patch.object(harness, "CACHE", root / "cache"), \
                mock.patch.object(harness.subprocess, "run", fake_run):
            for _ in range(runs):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    harness.report_ci_gate()
                outs.append(out.getvalue())
        return (outs[0] if runs == 1 else outs), calls

    def test_classic_protection_requiring_the_check_passes(self):
        out, _ = self.run_gate({"rules/branches/main": NO_RULES, "/protection": ok(
            {"required_status_checks": {"strict": False, "contexts": ["checks"],
                                        "checks": [{"context": "checks", "app_id": 15368}]}})})
        self.assertEqual("", out)

    def test_ruleset_requiring_the_check_passes_without_reading_protection(self):
        out, calls = self.run_gate({"rules/branches/main": ok([{
            "type": "required_status_checks", "ruleset_id": 7,
            "parameters": {"required_status_checks": [{"context": "checks"}]}}])})
        self.assertEqual("", out)
        self.assertFalse(any("/protection" in c for c in calls))
        self.assertEqual(2, len(calls))

    def test_unprotected_branch_prints_the_put_command(self):
        out, _ = self.run_gate({"rules/branches/main": NO_RULES, "/protection": NOT_PROTECTED})
        self.assertIn("`main` does not require the CI check `checks`", out)
        cmd = next(l for l in out.splitlines() if "gh api -X PUT" in l)
        body = json.loads(cmd.split("'")[1])
        self.assertEqual([{"context": "checks", "app_id": 15368}],
                         body["required_status_checks"]["checks"])
        self.assertFalse(body["required_status_checks"]["strict"])
        self.assertFalse(body["allow_force_pushes"])
        self.assertIn("repos/{owner}/{repo}/branches/main/protection --input -", cmd)
        self.assertIn("treat merges as `on-request`", out)

    def test_existing_required_checks_are_kept(self):
        out, _ = self.run_gate({"rules/branches/main": NO_RULES, "/protection": ok(
            {"required_status_checks": {"strict": True, "contexts": ["build"],
                                        "checks": [{"context": "build", "app_id": None}]}})})
        cmd = next(l for l in out.splitlines() if "gh api -X PATCH" in l)
        self.assertEqual({"strict": True, "checks": [{"context": "build", "app_id": -1},
                                                     {"context": "checks", "app_id": 15368}]},
                         json.loads(cmd.split("'")[1]))
        self.assertIn("(it requires `build`)", out)

    def test_ruleset_requiring_other_checks_names_the_ruleset(self):
        out, _ = self.run_gate({"rules/branches/main": ok([{
            "type": "required_status_checks", "ruleset_id": 42,
            "parameters": {"required_status_checks": [{"context": "lint"}]}}]),
            "/protection": NOT_PROTECTED})
        self.assertIn("ruleset 42", out)
        self.assertNotIn("gh api -X PUT", out)

    def test_private_repo_without_protection_on_its_plan(self):
        upgrade = (1, "", "gh: Upgrade to GitHub Pro or make this repository public to "
                          "enable this feature. (HTTP 403)")
        out, _ = self.run_gate({"rules/branches/main": upgrade, "/protection": upgrade})
        self.assertIn("plan has no branch protection or rulesets", out)
        self.assertIn("**Required CI check:** `none`", out)

    def test_gh_not_authenticated(self):
        out, _ = self.run_gate({"rules/branches/main": (
            4, "", "To get started with GitHub CLI, please run:  gh auth login")})
        self.assertIn("could not verify", out)
        self.assertIn("gh auth login", out)
        self.assertIn("treat merges as `on-request`", out)

    def test_gh_not_installed(self):
        out, _ = self.run_gate({"rules/branches/main": FileNotFoundError("gh")})
        self.assertIn("gh is not installed", out)

    def test_offline_sandbox_error_does_not_downgrade_auto(self):
        out, _ = self.run_gate({"rules/branches/main": (
            1, "", "error connecting to api.github.com\ncheck your internet connection")})
        self.assertIn("offline or sandboxed", out)
        self.assertIn("Rerun `harness check` with network access", out)
        self.assertNotIn("treat merges as `on-request`", out)

    def test_missing_workflow_is_reported_even_when_the_branch_requires_it(self):
        out, _ = self.run_gate({"rules/branches/main": ok([{
            "type": "required_status_checks", "ruleset_id": 7,
            "parameters": {"required_status_checks": [{"context": "checks"}]}}])}, workflow=None)
        self.assertIn("no workflow in .github/workflows runs on pull requests", out)
        self.assertIn("harness apply .github/workflows/checks.yml scripts/checks.sh", out)

    def test_on_request_still_checks_without_the_auto_note(self):
        out, _ = self.run_gate({"rules/branches/main": NO_RULES, "/protection": NOT_PROTECTED},
                               config="- **Merge policy:** `on-request`\n")
        self.assertIn("does not require the CI check", out)
        self.assertNotIn("treat merges as", out)

    def test_custom_check_name_and_opt_out(self):
        out, _ = self.run_gate({"rules/branches/main": NO_RULES, "/protection": NOT_PROTECTED},
                               config="- **Required CI check:** `ci`\n", workflow=WORKFLOW)
        self.assertIn("required check `ci`", out)
        out, calls = self.run_gate({}, config="- **Required CI check:** `none`\n")
        self.assertEqual(("", []), (out, calls))

    def test_no_github_remote_is_quiet_unless_auto(self):
        none = {"rules/branches/main": (1, "", "unable to expand placeholder in path: none of "
                                              "the git remotes configured for this repository "
                                              "point to a known GitHub host. To tell gh about a "
                                              "new GitHub host, please use `gh auth login`")}
        out, _ = self.run_gate(dict(none), config="- **Merge policy:** `on-request`\n")
        self.assertEqual("", out)
        out, _ = self.run_gate(dict(none))
        self.assertIn("could not verify", out)

    def test_linked_worktrees_share_only_the_same_remote_gate(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repo, other = root / "repo", root / "other"
            def git(*args):
                subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)
            repo.mkdir()
            git("init")
            git("remote", "add", "origin", "one")
            git("-c", "user.name=test", "-c", "user.email=test@example.test",
                "commit", "--allow-empty", "-m", "base")
            git("worktree", "add", "--detach", other)
            old = os.getcwd()
            try:
                os.chdir(repo)
                key = harness.cache_file("required-check")
                os.chdir(other)
                self.assertEqual(key, harness.cache_file("required-check"))
                git("remote", "set-url", "origin", "two")
                self.assertNotEqual(key, harness.cache_file("required-check"))
            finally:
                os.chdir(old)

    def test_only_a_passing_answer_is_cached(self):
        passing = ok([{"type": "required_status_checks", "ruleset_id": 7,
                       "parameters": {"required_status_checks": [{"context": "checks"}]}}])
        outs, calls = self.run_gate({"rules/branches/main": [NO_RULES, passing],
                                     "/protection": NOT_PROTECTED}, runs=3)
        self.assertIn("does not require", outs[0])
        self.assertEqual(["", ""], outs[1:])
        self.assertEqual(5, len(calls), "failure re-asked, then the pass served from cache")

    def test_auto_merge_off_prints_fix_and_skips_cache(self):
        passing = ok([{"type": "required_status_checks", "ruleset_id": 7,
                       "parameters": {"required_status_checks": [{"context": "checks"}]}}])
        outs, calls = self.run_gate({
            "rules/branches/main": passing,
            "repos/{owner}/{repo}": ok({"allow_auto_merge": False}),
        }, runs=2)
        for out in outs:
            self.assertIn("Merge policy is `auto`, but GitHub auto-merge is off on this repo.", out)
            self.assertIn("gh api -X PATCH repos/{owner}/{repo} -f allow_auto_merge=true", out)
            self.assertIn("treat merges as `on-request`", out)
        self.assertEqual(4, len(calls), "allow_auto_merge=false must not write the ok cache")

    def test_on_request_skips_auto_merge_check(self):
        passing = ok([{"type": "required_status_checks", "ruleset_id": 7,
                       "parameters": {"required_status_checks": [{"context": "checks"}]}}])
        out, calls = self.run_gate({"rules/branches/main": passing},
                                   config="- **Merge policy:** `on-request`\n")
        self.assertEqual("", out)
        self.assertEqual(1, len(calls))


    def test_push_only_workflow_does_not_count(self):
        out, _ = self.run_gate({"rules/branches/main": NO_RULES, "/protection": NOT_PROTECTED},
                               workflow="on: push\njobs:\n  checks:\n    runs-on: x\n")
        self.assertIn("runs on pull requests", out)

    def test_protected_without_checks_uses_put_with_a_warning(self):
        out, _ = self.run_gate({"rules/branches/main": NO_RULES, "/protection": ok(
            {"enforce_admins": {"enabled": False}})})
        self.assertIn("carry the branch's current protection settings", out)
        self.assertIn("gh api -X PUT", out)

    def test_corrupt_cache_is_ignored(self):
        cache = Path(tempfile.mkdtemp()) / "c.json"
        self.addCleanup(cache.unlink, missing_ok=True)
        cache.write_text("{not json")
        with mock.patch.object(harness, "cache_file", lambda n: cache):
            out, _ = self.run_gate({"rules/branches/main": NO_RULES,
                                    "/protection": NOT_PROTECTED})
        self.assertIn("does not require", out)


class WorkflowCheckNames(unittest.TestCase):
    def test_job_name_overrides_id_and_step_names_do_not_count(self):
        text = """name: checks
on: push
jobs:
    build:
        name: "Build"
        steps:
            - uses: x
              name: checks
    test:  # comment
        runs-on: x
        steps:
            - name: checks
permissions: {}
"""
        self.assertEqual(["Build", "test"], harness.workflow_check_names(text))

    def test_template_workflow_provides_checks(self):
        text = (Path(__file__).parent.parent / "template/.github/workflows/checks.yml").read_text()
        self.assertEqual(["checks"], harness.workflow_check_names(text))


class SeededCiFiles(unittest.TestCase):
    """The default CI workflow is added only when no workflow provides the required check."""

    def init_in(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        src = root / "harness" / "template"
        for p, text in {".github/workflows/checks.yml": WORKFLOW, "scripts/checks.sh": "x\n",
                        "AGENTS.md": "rules\n",
                        "PROJECT_CONFIG.md": "- **Required CI check:** `checks`\n"}.items():
            (src / p).parent.mkdir(parents=True, exist_ok=True)
            (src / p).write_text(text)
        repo = root / "repo"
        for p, text in files.items():
            (repo / p).parent.mkdir(parents=True, exist_ok=True)
            (repo / p).write_text(text)
        repo.mkdir(exist_ok=True)
        old = os.getcwd()
        os.chdir(repo)
        self.addCleanup(os.chdir, old)
        with mock.patch.object(harness, "SOURCE", str(src)), \
                contextlib.redirect_stdout(io.StringIO()):
            harness.cmd_init()
            return repo, harness.changed(harness.fetch())

    def test_seeded_when_absent_then_managed(self):
        repo, changed = self.init_in({})
        self.assertEqual(WORKFLOW, (repo / ".github/workflows/checks.yml").read_text())
        self.assertTrue((repo / ".harness/base/scripts/checks.sh").exists())
        self.assertEqual([], changed)

    def test_existing_workflow_is_left_alone(self):
        own = "on: pull_request\njobs:\n  lint:\n    name: checks\n    runs-on: x\n"
        repo, changed = self.init_in({".github/workflows/ci.yml": own})
        self.assertFalse((repo / ".github/workflows/checks.yml").exists())
        self.assertFalse((repo / "scripts/checks.sh").exists())
        self.assertEqual([], changed, "skipped seeds must not show as harness changes")

    def test_existing_checks_sh_skips_both_seeds(self):
        repo, changed = self.init_in({"scripts/checks.sh": "mine\n"})
        self.assertFalse((repo / ".github/workflows/checks.yml").exists())
        self.assertEqual("mine\n", (repo / "scripts/checks.sh").read_text())
        self.assertEqual([], changed)

    def test_existing_checks_yml_is_never_overwritten(self):
        own = "jobs:\n  build:\n    runs-on: x\n"
        repo, changed = self.init_in({".github/workflows/checks.yml": own})
        self.assertEqual(own, (repo / ".github/workflows/checks.yml").read_text())
        self.assertFalse((repo / ".harness/base/.github/workflows/checks.yml").exists())
        self.assertEqual([], changed)

    def test_existing_pr_workflow_skips_seeds_even_after_project_config_added(self):
        own = "on: pull_request\njobs:\n  ci:\n    runs-on: ubuntu-latest\n"
        repo, changed = self.init_in({".github/workflows/ci.yml": own})
        self.assertFalse((repo / ".github/workflows/checks.yml").exists())
        self.assertFalse((repo / "scripts/checks.sh").exists())
        self.assertEqual([], changed)


class InitPermissionsAndClaudeMd(unittest.TestCase):
    def run_init(self, existing=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        src = root / "harness" / "template"
        for p, text in {
            "AGENTS.md": "# Rules\n",
            "scripts/pr-wait.sh": "#!/usr/bin/env bash\necho ok\n",
        }.items():
            (src / p).parent.mkdir(parents=True, exist_ok=True)
            (src / p).write_text(text)
        repo = root / "repo"
        repo.mkdir()
        for p, text in (existing or {}).items():
            (repo / p).parent.mkdir(parents=True, exist_ok=True)
            (repo / p).write_text(text)
        old = os.getcwd()
        os.chdir(repo)
        self.addCleanup(os.chdir, old)
        out = io.StringIO()
        with mock.patch.object(harness, "SOURCE", str(src)), \
                contextlib.redirect_stdout(out):
            harness.cmd_init()
        return repo, out.getvalue()

    def test_shebang_scripts_get_0755_only_outside_harness_dir(self):
        repo, _ = self.run_init()
        self.assertEqual(0o755, (repo / "scripts/pr-wait.sh").stat().st_mode & 0o777)
        self.assertEqual(0, (repo / ".harness/base/scripts/pr-wait.sh").stat().st_mode & 0o111)
        self.assertEqual(0, (repo / "AGENTS.md").stat().st_mode & 0o111)

    def test_init_creates_claude_md_with_adapter_import(self):
        repo, out = self.run_init()
        self.assertEqual(
            "@AGENTS.md\n@docs/runtime-adapters/claude-code.md\n",
            (repo / "CLAUDE.md").read_text(),
        )
        self.assertIn("created CLAUDE.md", out)

    def test_init_hints_missing_claude_md_imports(self):
        _, out_missing_adapter = self.run_init({"CLAUDE.md": "@AGENTS.md\n"})
        self.assertIn("@docs/runtime-adapters/claude-code.md", out_missing_adapter)
        self.assertNotIn("`@AGENTS.md`", out_missing_adapter)

        _, out_missing_both = self.run_init({"CLAUDE.md": "custom notes\n"})
        self.assertIn("`@AGENTS.md`", out_missing_both)
        self.assertIn("`@docs/runtime-adapters/claude-code.md`", out_missing_both)

        _, out_complete = self.run_init({
            "CLAUDE.md": "@AGENTS.md\n@docs/runtime-adapters/claude-code.md\n"
        })
        self.assertNotIn("CLAUDE.md exists:", out_complete)


class MaintenanceStatus(unittest.TestCase):
    def run_checks(self, bodies):
        """Run report_maintenance once per issue body, all inside the cache window; return (outputs, gh calls)."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "PROJECT_CONFIG.md").write_text("- **Maintenance tracking issue:** acme/app#1\n")
        (root / "docs").mkdir()
        (root / "docs" / "MAINTENANCE.md").write_text(
            "## Daily: last completed 1 or more days ago\n\n- a\n")
        old = os.getcwd()
        os.chdir(root)
        self.addCleanup(os.chdir, old)
        replies = iter(b if isinstance(b, int) else json.dumps({"number": 1, "labels": [], "body": b})
                       for b in bodies)  # an int is a failing gh exit code
        calls = []

        def fake_run(cmd, **kw):
            if cmd[0] == "gh":
                calls.append(cmd)
                reply = next(replies)
                if isinstance(reply, int):
                    return subprocess.CompletedProcess(cmd, reply, "", "HTTP 403")
                return subprocess.CompletedProcess(cmd, 0, reply, "")
            return subprocess.CompletedProcess(cmd, 0, "2020-01-01\n", "")

        outs = []
        with mock.patch.object(harness, "CACHE", root / "cache"), \
                mock.patch.object(harness.subprocess, "run", fake_run):
            for _ in bodies:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    harness.report_maintenance()
                outs.append(out.getvalue())
        return outs, calls

    def test_date_is_found_anywhere_on_the_field_line(self):
        today = datetime.date.today().isoformat()
        outs, _ = self.run_checks([f"| Daily last completed: | done by agent | {today} |"])
        self.assertEqual("", outs[0])

    def test_status_edit_shows_immediately(self):
        today = datetime.date.today().isoformat()
        outs, calls = self.run_checks([
            "- **Daily last completed:** 2020-01-01 00:00 UTC",
            f"- **Daily last completed:** {today} 00:00 UTC",
        ])
        self.assertIn("daily maintenance due (last completed: 2020-01-01", outs[0])
        self.assertEqual("", outs[1])
        self.assertEqual(2, len(calls), "the status edit must be read, not served from cache")
        self.assertEqual({("gh", "api", "repos/{owner}/{repo}/issues/1")}, {tuple(c) for c in calls})

    def test_unreadable_issue_is_reported_and_empty_body_is_due(self):
        outs, _ = self.run_checks([1, None])
        self.assertIn("could not read the maintenance tracking issue", outs[0])
        self.assertIn("daily maintenance due (last completed: never", outs[1])


class AuditSignals(unittest.TestCase):
    def session(self, lines):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
        self.addCleanup(os.unlink, tmp.name)
        tmp.write("\n".join(json.dumps(x) for x in lines))
        tmp.close()
        return harness.audit_session(Path(tmp.name))

    def test_local_cli_audits_only_count_parent_tool_inputs_in_repo(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.closing(harness.sqlite3.connect(":memory:")) as db:
            root = Path(folder)
            db.executescript("""
                CREATE TABLE conversation_summaries(conversation_id, workspace_uris, nesting_depth, last_modified_time);
                INSERT INTO conversation_summaries VALUES ('a', '["file:///my%20repo"]', 0, 1);
                CREATE TABLE session(id, directory, parent_id, time_updated);
                INSERT INTO session VALUES ('a','/my repo',NULL,1), ('b','/my repo','a',2), ('c','/other',NULL,3);
                CREATE TABLE part(session_id, data);
                INSERT INTO part VALUES ('a','{"type":"text","text":"gh issue create"}'),
                    ('a','{"type":"tool","tool":"task","state":{"input":{"command":"harness-sync check"},"output":"gh pr create"}}');
            """)
            log = root / "brain/a/.system_generated/logs/transcript.jsonl"
            log.parent.mkdir(parents=True)
            log.write_text(json.dumps({"type": "PLANNER_RESPONSE", "content": "gh issue create",
                "tool_calls": [{"name": "invoke_subagent", "args": {"command": "harness check"}}]}))
            for reader in (harness.agy_sessions, harness.opencode_sessions):
                rows = list(reader(db, root, lambda path: path == "/my repo"))
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0][1], {"spawns a subagent", "mentions a harness check in tool input"})

    def test_claude_tool_calls_count(self):
        fired = self.session([
            {"cwd": "/repo"},
            {"message": {"content": [{"type": "tool_use", "name": "Task", "input": {}}]}},
            {"message": {"content": [{"type": "tool_use", "name": "Bash",
                                      "input": {"command": "gh pr create"}}]}},
        ])
        self.assertEqual({"spawns a subagent", "creates a PR"}, fired)

    def test_prose_mentions_do_not_count(self):
        # Injected AGENTS.md text mentions every behavior; it must not inflate counts.
        fired = self.session([{"message": {"content": [
            {"type": "text", "text": "read PROJECT_CONFIG.md, use a worktree, gh issue create"}]}}])
        self.assertEqual(set(), fired)

    def test_codex_tool_calls_count(self):
        fired = self.session([
            {"payload": {"type": "custom_tool_call", "name": "exec",
                         "input": 'tools.exec_command({cmd:"cat PROJECT_CONFIG.md"})'}},
            {"payload": {"type": "function_call", "name": "shell",
                         "arguments": "cat docs/languages/python.md"}},
            {"payload": {"type": "custom_tool_call_output",  # output text must not count
                         "output": "gh issue create PROJECT_CONFIG.md"}},
        ])
        self.assertEqual({"touches PROJECT_CONFIG.md", "reads language rules"}, fired)

    def test_type_confused_lines_do_not_crash(self):
        fired = self.session([
            {"message": "tool_use"}, ["tool_use"], "function_call",
            {"message": {"content": "tool_use"}}, {"payload": "function_call"},
            {"message": {"content": [{"type": "tool_use", "name": "Bash",
                                      "input": {"command": "gh issue create"}}]}},
        ])
        self.assertEqual({"creates an issue"}, fired)

    def test_session_cwd(self):
        tmp = tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False)
        self.addCleanup(os.unlink, tmp.name)
        tmp.write(json.dumps({"payload": {"cwd": "/repo/sub"}}))
        tmp.close()
        self.assertEqual("/repo/sub", harness.session_cwd(Path(tmp.name)))


class HarnessUpdatesPolicy(unittest.TestCase):
    def policy(self, config):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        if config is not None:
            (Path(tmp.name) / "PROJECT_CONFIG.md").write_text(config)
        old = os.getcwd()
        os.chdir(tmp.name)
        self.addCleanup(os.chdir, old)
        return harness.updates_policy()

    def test_update_merge_requires_verified_auto_policy(self):
        for verified in (True, False):
            out = io.StringIO()
            with mock.patch.object(harness, "STATE", Path(".")), \
                    mock.patch.object(harness, "fetch", return_value={"new": "change"}), \
                    mock.patch.object(harness, "report_ci_gate", return_value=verified), \
                    mock.patch.object(harness, "update_deferred", return_value=False), \
                    contextlib.redirect_stdout(out):
                harness.cmd_check()
            self.assertIn("Defer on read-only tasks", out.getvalue())
            self.assertEqual("merge after CI passes" in out.getvalue(), verified)
            self.assertEqual("leave the PR open" in out.getvalue(), not verified)

    def test_defaults_to_auto(self):
        self.assertEqual("auto", self.policy(None))
        self.assertEqual("auto", self.policy("- **Merge policy:** `auto`\n"))
        self.assertEqual("auto", self.policy("- **Harness updates:** `auto`: apply...\n"))

    def test_approve_opts_out(self):
        self.assertEqual("approve", self.policy("- **Harness updates:** `approve`\n"))

    def test_conflict_message_follows_updates_policy(self):
        for cfg, expected in (
            ("- **Harness updates:** `auto`\n", "keeping local edits"),
            ("- **Harness updates:** `approve`\n", "resolve them with the operator"),
        ):
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            root = Path(tmp.name)
            (root / ".harness" / "base").mkdir(parents=True)
            (root / ".harness" / "base" / "PROJECT_CONFIG.md").write_text("base\n")
            (root / "PROJECT_CONFIG.md").write_text(cfg + "<<<<<<< local\n")
            old = os.getcwd()
            os.chdir(root)
            self.addCleanup(os.chdir, old)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                harness.report_local()
            self.assertIn(expected, out.getvalue())


class PrWaitScript(unittest.TestCase):
    SCRIPT = str(Path(__file__).parent.parent / "template/scripts/pr-wait.sh")

    def run_pr_wait(self, args, gh_script):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        bin_dir = Path(tmp.name)
        for name, body in (("gh", gh_script), ("sleep", "#!/usr/bin/env bash\nexit 0\n")):
            p = bin_dir / name
            p.write_text(body)
            p.chmod(0o755)
        env = dict(os.environ, PATH=f"{bin_dir}:{os.environ.get('PATH', '')}")
        r = subprocess.run(
            ["bash", self.SCRIPT, *args],
            capture_output=True, text=True, env=env, timeout=10,
        )
        r.bin_dir = bin_dir
        return r

    # A stub `gh` backed by files beside it: `pr` holds what the PR read prints, `checks` the
    # failed check names, `runs` the post-merge runs. $MERGE and $REST_MERGE act as the merges.
    GH = """#!/usr/bin/env bash
cd "$(dirname "$0")"; echo "$*" >> calls
merged() { echo "MERGED main UNKNOWN false false head1 abc123" > pr; }
blocked() { echo "HTTP 403: GitHub GraphQL is not available from this session" >&2; exit 1; }
denied() { echo "permission denied" >&2; exit 1; }
case "$*" in
  "pr merge"*) MERGE ;;
  *"-X PUT"*/merge*) REST_MERGE ;;
  "run list"*) echo -e "completed\\tRESULT\\tdeploy" ;;
  *"-X GET"*/pulls*) echo "166 feature" ;;
  */check-runs*completed*) echo RUNNING ;;
  */check-runs*) cat checks 2>/dev/null || true ;;
  */status*) ;;
  *"/pulls/166 "*) cat pr; [ ! -f next ] || mv next pr ;;
  *) echo "unexpected: $*" >&2; exit 1 ;;
esac
"""

    def wait(self, *args, pr="OPEN main CLEAN false false head1 test1", then=None, checks="",
             merge="merged", rest_merge="denied", result="success", running=""):
        """Run the script against GH; returns (completed process, gh calls)."""
        setup = "".join(f"[ -f {name}.set ] || {{ echo '{text}' > {name}; touch {name}.set; }}\n"
                        for name, text in (("pr", pr), ("next", then), ("checks", checks)) if text)
        gh = (self.GH.replace("REST_MERGE", rest_merge)
              .replace("MERGE ;;", merge + " ;;").replace("RESULT", result).replace("echo RUNNING", f"printf '%s' '{running}'")
              .replace("merged() {", setup + "merged() {", 1))
        r = self.run_pr_wait(args, gh)
        return r, (Path(r.bin_dir) / "calls").read_text().splitlines()

    def test_accepts_pr_number_before_squash_flag(self):
        r, calls = self.wait("166", "--squash")
        self.assertEqual(0, r.returncode, r.stderr + r.stdout)
        self.assertIn("merged abc123", r.stdout)
        self.assertIn("pr merge 166 --squash", calls)

    def test_finds_the_pr_from_a_branch(self):
        r, calls = self.wait("feature", pr="MERGED main UNKNOWN false false head1 abc123")
        self.assertEqual(0, r.returncode, r.stderr + r.stdout)
        self.assertIn("head={owner}:feature", calls[0])

    def test_never_acts_on_another_branchs_pr(self):
        r, calls = self.wait("other", "--squash")
        self.assertEqual(1, r.returncode)
        self.assertIn("no PR found for branch other", r.stderr)
        self.assertEqual(1, len(calls))

    def test_detached_head_needs_a_pr_number(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        git = ["git", "-C", tmp.name, "-c", "user.name=T", "-c", "user.email=t@example.invalid"]
        for args in (["init", "-q"], ["commit", "-q", "--allow-empty", "-m", "x"], ["checkout", "-q", "--detach"]):
            subprocess.run(git + args, check=True, capture_output=True)
        r = subprocess.run(["bash", self.SCRIPT, "--squash"], cwd=tmp.name, capture_output=True, text=True, timeout=10)
        self.assertEqual(2, r.returncode)
        self.assertIn("detached HEAD", r.stderr)

    def test_direct_merge_race_still_checks_deploy(self):
        for result, code in [("success", 0), ("failure", 1)]:
            with self.subTest(result=result):
                r, _ = self.wait("--squash", "166", merge="merged; denied", result=result)
                self.assertEqual(code, r.returncode, r.stderr + r.stdout)
                self.assertIn("merged abc123", r.stdout)

    def test_failed_direct_merge_stops_if_still_open(self):
        r, calls = self.wait("--squash", "166", merge="denied")
        self.assertEqual(1, r.returncode)
        self.assertEqual(1, r.stderr.count("permission denied"))
        self.assertFalse([c for c in calls if "PUT" in c], "only a GraphQL block may use the REST merge")

    def test_rejected_auto_merge_stops_with_reason(self):
        r, _ = self.wait("--squash", "166", pr="OPEN main BLOCKED false false head1 test1", merge="denied")
        self.assertEqual(1, r.returncode)
        self.assertEqual(3, r.stderr.count("permission denied"))

    def test_blocked_graphql_waits_then_merges_the_checked_commit_over_rest(self):
        r, calls = self.wait("--squash", "166", pr="OPEN main BLOCKED false false head0 test1",
                             then="OPEN main CLEAN false false head1 test1",
                             merge="blocked", rest_merge="merged")
        self.assertEqual(0, r.returncode, r.stderr + r.stdout)
        self.assertIn("merges the PR once it is clean", r.stdout)
        put = [c for c in calls if "PUT" in c]
        self.assertEqual(1, len(put))
        self.assertIn("merge_method=squash -f sha=head1", put[0])

    def test_blocked_graphql_stops_when_an_optional_check_ends_without_passing(self):
        pr = "OPEN main UNSTABLE false false head1 test1"
        r, calls = self.wait("--squash", "166", pr=pr, merge="blocked")
        self.assertEqual(1, r.returncode, r.stderr + r.stdout)
        self.assertIn("optional check ended without passing", r.stdout)
        self.assertFalse([c for c in calls if "PUT" in c])
        r, _ = self.wait("--squash", "166", pr=pr, then="OPEN main CLEAN false false head1 test1",
                         merge="blocked", rest_merge="merged", running="lint")
        self.assertEqual(0, r.returncode, "a running check is still worth waiting for")

    def test_failed_check_is_named(self):
        r, calls = self.wait("--squash", "166", checks="lint")
        self.assertEqual(1, r.returncode)
        self.assertIn("A check failed on PR 166: lint", r.stdout)
        self.assertFalse([c for c in calls if "merge" in c.split()[:2]])

    def test_draft_stops_instead_of_waiting_forever(self):
        r, _ = self.wait("166", pr="OPEN main DRAFT false true head1 test1")
        self.assertEqual(1, r.returncode)
        self.assertIn("draft", r.stdout)

    def test_cancelled_deploy_points_to_replacement_and_still_fails(self):
        r, _ = self.wait("166", pr="MERGED trunk UNKNOWN false false head1 abc", result="cancelled")
        self.assertEqual(1, r.returncode)
        self.assertIn("gh run list --branch trunk", r.stdout)

    def test_rejects_unknown_option(self):
        r = self.run_pr_wait(["--bogus"], "#!/usr/bin/env bash\nexit 0\n")
        self.assertEqual(2, r.returncode)
        self.assertIn("unknown option", r.stderr)

    def test_retries_transient_gh_error(self):
        flaky = self.GH.replace('case "$*" in', '[ -f seen ] || { touch seen; echo "HTTP 502" >&2; exit 1; }\ncase "$*" in', 1)
        with mock.patch.object(type(self), "GH", flaky):
            r, _ = self.wait("166", pr="MERGED main UNKNOWN false false head1 def456")
        self.assertEqual(0, r.returncode, r.stderr + r.stdout)
        self.assertIn("merged def456", r.stdout)


class OverlapScript(unittest.TestCase):
    SCRIPT = Path(__file__).parent.parent / "template/scripts/overlap-check.sh"

    def overlap(self, files_reply):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "bin").mkdir()
        gh = root / "bin/gh"
        gh.write_text(f"""#!/usr/bin/env bash
case "$*" in
  */files*) {files_reply} ;;
  *"/pulls?state=open"*) printf '7\\tother\\n8\\tmine\\n' ;;
  *) exit 1 ;;
esac
""")
        gh.chmod(0o755)
        repo = root / "repo"
        (repo / "scripts").mkdir(parents=True)
        script = repo / "scripts/overlap-check.sh"
        script.write_text(self.SCRIPT.read_text())
        git = ["git", "-C", str(repo), "-c", "user.name=T", "-c", "user.email=t@example.invalid"]
        for args in (["init", "-q", "-b", "main"], ["add", "."], ["commit", "-qm", "x"],
                     ["remote", "add", "origin", str(repo)], ["fetch", "-q"], ["checkout", "-qb", "mine"]):
            subprocess.run(git + args, check=True, capture_output=True)
        return subprocess.run(["bash", str(script), "a.txt"], capture_output=True, text=True, timeout=20,
                              env=dict(os.environ, PATH=f"{root / 'bin'}:{os.environ['PATH']}"))

    def test_lists_files_another_pr_changes_and_skips_its_own(self):
        r = self.overlap("printf 'a.txt\\nb.txt\\n'")
        self.assertEqual(0, r.returncode, r.stderr + r.stdout)
        self.assertIn("open PR #7 (other):\n  a.txt\n", r.stdout)
        self.assertNotIn("#8", r.stdout)

    def test_unreadable_pr_files_are_unverified(self):
        r = self.overlap("exit 1")
        self.assertEqual(2, r.returncode)
        self.assertIn("could not read the files of PR #7", r.stdout)


if __name__ == "__main__":
    unittest.main()
