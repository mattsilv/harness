#!/usr/bin/env python3
"""Code map trial: run the same real tasks with and without a map, then compare.

Each run is a fresh headless Claude Code session in a throwaway git worktree at the
commit just before a merged PR. The session cannot edit, and it names the files it
would change. The score is how well that list matches the files the PR changed.
See README.md beside this file for the protocol and the file formats.

  trial.py run --repo <checkout> --config <trial.json> --out <dir> [--model opus]
               [--effort medium] [--budget 3] [--only <arm>/<task>] ...
  trial.py report --out <dir>
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PROMPT = """{task}

Do not change any file. Find the existing files that this change must modify.
End your answer with one line of JSON and nothing after it:
{{"files": ["<repo-relative path>", ...]}}
List at most {cap} files, most important first. Leave out files the change would create."""


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def apply_arm(tree, arm, source_dir):
    """Turn a checkout into one arm: remove paths, drop matching lines, copy files, append lines."""
    tree = Path(tree)
    for rel in arm.get("remove", []):
        target = tree / rel
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
    for rel, pattern in arm.get("drop_lines", {}).items():
        target = tree / rel
        if target.exists():
            kept = [line for line in target.read_text().splitlines(True) if not re.search(pattern, line)]
            target.write_text("".join(kept))
    for rel, source in arm.get("copy", {}).items():
        target = tree / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(source_dir) / source, target)
    for rel, lines in arm.get("append", {}).items():
        target = tree / rel
        text = target.read_text() if target.exists() else ""
        target.write_text(text + ("" if text.endswith("\n") or not text else "\n") + "\n".join(lines) + "\n")


def named_files(answer):
    """The file list from the last JSON object in the answer that has a "files" list."""
    for match in reversed(re.findall(r"\{[^{}]*\"files\"[^{}]*\}", answer or "", re.S)):
        try:
            files = json.loads(match).get("files")
        except ValueError:
            continue
        if isinstance(files, list):
            return [str(f).strip().removeprefix("./") for f in files if str(f).strip()]
    return None


def score(named, expected):
    """Recall, precision and F1 of the named files against the files the PR changed."""
    named, expected = set(named or []), set(expected)
    hit = len(named & expected)
    recall = hit / len(expected) if expected else 0.0
    precision = hit / len(named) if named else 0.0
    f1 = 2 * recall * precision / (recall + precision) if hit else 0.0
    return {"recall": round(recall, 3), "precision": round(precision, 3), "f1": round(f1, 3)}


def usage_of(result):
    models = (result.get("modelUsage") or {}).values()
    keys = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")
    return {
        "tokens": sum(m.get(k, 0) for m in models for k in keys),
        "fresh_tokens": sum(m.get(k, 0) for m in models for k in keys if k != "cacheReadInputTokens"),
        "cost_usd": result.get("total_cost_usd"),
        "seconds": round(result.get("duration_ms", 0) / 1000),
        "turns": result.get("num_turns"),
    }


def run_one(repo, out, config, config_dir, arm, task, args):
    name = f"{arm['name']}/{task['id']}"
    record_path = out / arm["name"] / f"{task['id']}.json"
    if record_path.exists():
        print(f"{name}: already recorded, skipped", file=sys.stderr)
        return
    record_path.parent.mkdir(parents=True, exist_ok=True)
    tree = out / "trees" / f"{arm['name']}-{task['id']}"
    git(repo, "worktree", "add", "--detach", str(tree), task["base"])
    try:
        expected = [f for f in task["expected"] if (tree / f).exists()]
        apply_arm(tree, arm, config_dir)
        cap = config.get("max_files", 12)
        allowed = ["Read", "Grep", "Glob", *[f"Bash({rule})" for rule in config.get("allowed_bash", [])]]
        command = ["claude", "-p", PROMPT.format(task=task["prompt"], cap=cap), "--model", args.model,
                   "--effort", args.effort, "--tools", "Read,Grep,Glob,Bash", "--allowedTools", *allowed,
                   "--setting-sources", "project", "--strict-mcp-config", "--no-chrome",
                   "--max-budget-usd", str(args.budget), "--output-format", "json"]
        started = time.time()
        done = subprocess.run(command, cwd=tree, capture_output=True, text=True)
        try:
            result = json.loads(done.stdout)
        except ValueError:
            result = {"result": "", "error": (done.stderr or done.stdout)[-2000:]}
        if isinstance(result, list):  # some CLI versions print every event as one array
            result = next((e for e in reversed(result) if e.get("type") == "result"), {})
        named = named_files(result.get("result"))
        record = {"arm": arm["name"], "task": task["id"], "model": args.model, "effort": args.effort,
                  "expected": expected, "named": named, "answered": named is not None,
                  **score((named or [])[:cap], expected), **usage_of(result),
                  "wall_seconds": round(time.time() - started), "error": result.get("error") or result.get("is_error") or None}
        record_path.write_text(json.dumps(record, indent=1) + "\n")
        (record_path.with_suffix(".answer.md")).write_text(result.get("result") or "")
        print(f"{name}: f1 {record['f1']}, {record['tokens']} tokens, {record['seconds']}s", file=sys.stderr)
    finally:
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(tree)], capture_output=True)


def run(args):
    config_path = Path(args.config).resolve()
    config = json.loads(config_path.read_text())
    out = Path(args.out).resolve()
    only = set(args.only or [])
    # Task by task, arms in turn, so a drift in the service or the cache hits every arm alike.
    for task in config["tasks"]:
        for arm in config["arms"]:
            if only and f"{arm['name']}/{task['id']}" not in only:
                continue
            run_one(Path(args.repo).resolve(), out, config, config_path.parent, arm, task, args)
    report(args)


def report(args):
    out = Path(args.out).resolve()
    records = [json.loads(p.read_text()) for p in sorted(out.glob("*/*.json")) if p.parent.name != "trees"]
    arms = list(dict.fromkeys(r["arm"] for r in records))
    tasks = list(dict.fromkeys(r["task"] for r in records))
    cell = {(r["arm"], r["task"]): r for r in records}
    lines = ["# Code map trial", "", "## Per task (F1 / total tokens / seconds)", "",
             "| Task | " + " | ".join(arms) + " |", "| --- |" + " --- |" * len(arms)]
    for task in tasks:
        row = [f"{c['f1']:.2f} / {c['tokens']:,} / {c['seconds']}" if (c := cell.get((a, task))) else "missing" for a in arms]
        lines.append(f"| {task} | " + " | ".join(row) + " |")
    lines += ["", "## Per arm (mean over its tasks)", "",
              "| Arm | Runs | F1 | Recall | Precision | Total tokens | Fresh tokens | Cost USD | Seconds | Turns |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for arm in arms:
        rows = [r for r in records if r["arm"] == arm]
        mean = lambda key: sum(r.get(key) or 0 for r in rows) / len(rows)
        lines.append(f"| {arm} | {len(rows)} | {mean('f1'):.2f} | {mean('recall'):.2f} | {mean('precision'):.2f} | "
                     f"{mean('tokens'):,.0f} | {mean('fresh_tokens'):,.0f} | {mean('cost_usd'):.2f} | {mean('seconds'):.0f} | {mean('turns'):.0f} |")
    failed = [f"{r['arm']}/{r['task']}" for r in records if not r["answered"] or r.get("error")]
    if failed:
        lines += ["", "Runs with no file list or an error: " + ", ".join(failed) + "."]
    text = "\n".join(lines) + "\n"
    (out / "report.md").write_text(text)
    print(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run")
    r.add_argument("--repo", required=True)
    r.add_argument("--config", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--model", default="opus")
    r.add_argument("--effort", default="medium")
    r.add_argument("--budget", type=float, default=3.0, help="USD cap for one run")
    r.add_argument("--only", action="append", help="<arm>/<task>; repeat for more")
    r.set_defaults(func=run)
    p = sub.add_parser("report")
    p.add_argument("--out", required=True)
    p.set_defaults(func=report)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
