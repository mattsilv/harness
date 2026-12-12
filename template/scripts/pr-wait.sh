#!/usr/bin/env bash
# Waits on the current branch's PR (or the PR number given) until it merges and the merge
# commit's runs on the base branch (the deploy) finish. With --squash, --merge, or --rebase
# (in any argument position), enables auto-merge (or merges directly when already clean);
# without a flag, strictly read-only. Exits 1 when the PR can't merge on its own (conflicts,
# a failed check, closed) or a post-merge run did not succeed, and 2 on invalid arguments.
set -euo pipefail
mode=""
pr=""
for arg in "$@"; do
  case "$arg" in
    --squash|--merge|--rebase)
      if [ -n "$mode" ]; then echo "usage: pr-wait.sh [--squash|--merge|--rebase] [pr]" >&2; exit 2; fi
      mode=$arg ;;
    -*)
      echo "unknown option: $arg (usage: pr-wait.sh [--squash|--merge|--rebase] [pr])" >&2; exit 2 ;;
    *)
      if [ -n "$pr" ]; then echo "unexpected argument: $arg (usage: pr-wait.sh [--squash|--merge|--rebase] [pr])" >&2; exit 2; fi
      pr=$arg ;;
  esac
done
idle=0
merge_errs=0
errs=0
while :; do
  # Retry transient GitHub API errors up to 3 consecutive polls before aborting.
  if ! out=$(gh pr view ${pr:+"$pr"} --json state,baseRefName,mergeStateStatus,autoMergeRequest,statusCheckRollup --jq '"\(.state) \(.baseRefName) \(.mergeStateStatus) \(.autoMergeRequest != null) \(
    [(.statusCheckRollup // [])[] | select((.conclusion // .state) | IN("FAILURE","ERROR","TIMED_OUT","ACTION_REQUIRED","STARTUP_FAILURE"))] | length)"'); then
    errs=$((errs + 1))
    [ "$errs" -lt 3 ] || exit 1
    sleep 30
    continue
  fi
  errs=0
  read -r state base merge auto failed <<<"$out"
  case "$state/$merge" in
    MERGED/*)
      sha=$(gh pr view ${pr:+"$pr"} --json mergeCommit --jq .mergeCommit.oid)
      n=0
      settled=0
      run_errs=0
      while :; do  # runs take a moment to appear; give up after 2 minutes if none do
        if ! runs=$(gh run list --commit "$sha" --json status,conclusion,name,url \
          --jq '.[] | "\(.status)\t\(.conclusion)\t\(.name)\t\(.url)"'); then
          run_errs=$((run_errs + 1))
          [ "$run_errs" -lt 3 ] || exit 1
          sleep 30
          continue
        fi
        run_errs=0
        if [ -z "$runs" ]; then
          n=$((n + 1)); [ "$n" -lt 4 ] || { echo "merged $sha; no run on $base for it"; exit 0; }
        elif ! grep -qv '^completed' <<<"$runs"; then
          if [ "$settled" = 0 ] && ! cut -f2 <<<"$runs" | grep -qx 'success'; then
            settled=1
          else
            echo "merged $sha; runs on $base:"; echo "$runs"
            if cut -f2 <<<"$runs" | grep -qx cancelled; then
              printf 'Cancelled run. Verify whether a newer run superseded it: gh run list --branch %q\n' "$base"
            fi
            ! cut -f2 <<<"$runs" | grep -qvE '^(success|skipped|neutral)$'; exit
          fi
        fi
        sleep 30
      done ;;
    CLOSED/*) echo "PR closed without merging"; exit 1 ;;
    */DIRTY) echo "PR conflicts with $base; CI will not run and auto-merge will wait forever."
             echo "Rebase onto origin/$base and push."; exit 1 ;;
    */BEHIND) echo "PR refused as not up to date with $base: the ruleset's up-to-date requirement drifted on."
              echo "Turn that requirement off (harness INSTALL.md step 6) instead of updating the branch."; exit 1 ;;
  esac
  if [ "$failed" != 0 ]; then echo "A check failed: gh pr checks $pr"; exit 1; fi
  if [ -n "$mode" ] && [ "$state" = OPEN ] && [ "$merge" != UNKNOWN ]; then
    if [ "$merge" = CLEAN ] || [ "$merge" = HAS_HOOKS ]; then
      if ! gh pr merge ${pr:+"$pr"} "$mode"; then
        # Auto-merge can win between the status read and our merge attempt.
        [ "$(gh pr view ${pr:+"$pr"} --json state --jq .state)" = MERGED ] || exit 1
      fi
      sleep 2
      continue
    elif [ "$auto" = false ]; then
      if ! gh pr merge ${pr:+"$pr"} --auto "$mode"; then
        merge_errs=$((merge_errs + 1))
        [ "$merge_errs" -lt 3 ] || { echo "Auto-merge failed three times. Check PR permissions and repository settings." >&2; exit 1; }
      else merge_errs=0; fi
    fi
  fi
  # Nothing merges a clean PR without auto-merge; give a just-pushed PR one more poll first.
  if [ "$state/$merge/$auto" = OPEN/CLEAN/false ]; then
    idle=$((idle + 1))
    if [ "$idle" -ge 2 ]; then
      echo "PR is mergeable but auto-merge is off. Enable it (gh pr merge --auto; retry once if"
      echo "it says not mergeable right after a push) or merge per the merge policy."; exit 1
    fi
  else idle=0; fi
  sleep 30
done
