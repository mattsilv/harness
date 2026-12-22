#!/usr/bin/env bash
# Waits on the current branch's PR (or the PR number given) until it merges and the merge
# commit's runs on the base branch (the deploy) finish. With --squash, --merge, or --rebase
# (in any argument position), enables auto-merge (or merges directly when already clean);
# without a flag, strictly read-only. Exits 1 when the PR can't merge on its own (conflicts,
# a failed check, a draft, closed) or a post-merge run did not succeed, and 2 on invalid
# arguments. [pr] is a number or a branch. Reads use GitHub's REST API, because some cloud
# sandboxes block GraphQL (`gh pr`, `gh issue`).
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
case "$pr" in *://*) echo "pass the PR number, not its URL" >&2; exit 2 ;; esac
repo='repos/{owner}/{repo}'  # gh fills in the current repository
branch=""
if ! [[ "$pr" =~ ^[0-9]+$ ]]; then branch=${pr:-$(git branch --show-current)}; pr=""; fi
# GitHub ignores an empty head filter and lists every PR, so never look up without a branch.
if [ -z "$pr$branch" ]; then echo "detached HEAD: pass the PR number" >&2; exit 2; fi

find_pr() { # sets pr from the branch, preferring an open PR; exits when there is none
  local found
  found=$(gh api -X GET "$repo/pulls" -F head="{owner}:$branch" -f state=all \
    --jq '(map(select(.state == "open")) + .)[0] | select(.) | "\(.number) \(.head.ref)"') || return 1
  if [ "${found#* }" != "$branch" ]; then echo "no PR found for branch $branch" >&2; exit 1; fi
  pr=${found%% *}
}

read_pr() { # state, base, merge state, auto-merge on, draft, head commit, merge commit
  gh api "$repo/pulls/$pr" --jq '"\(if .merged then "MERGED" else .state | ascii_upcase end) \(.base.ref) \(
    .mergeable_state // "unknown" | ascii_upcase) \(.auto_merge != null) \(.draft) \(.head.sha) \(.merge_commit_sha // "-")"'
}

failed_checks() { # names of the failed check runs and commit statuses on commit $1
  gh api --paginate "$repo/commits/$1/check-runs?per_page=100" --jq '.check_runs[]
    | select(.conclusion | IN("failure","timed_out","action_required","startup_failure")) | .name' &&
  gh api "$repo/commits/$1/status?per_page=100" --jq '.statuses[]
    | select(.state | IN("failure","error")) | .context'
}

unfinished_checks() { # names of the check runs and commit statuses on commit $1 still in progress
  gh api --paginate "$repo/commits/$1/check-runs?per_page=100" --jq '.check_runs[]
    | select(.status != "completed") | .name' &&
  gh api "$repo/commits/$1/status?per_page=100" --jq '.statuses[] | select(.state == "pending") | .context'
}

gh_merge() { # merge with the given flags; returns 3 when GraphQL, which this needs, is blocked
  local err
  if err=$(gh pr merge "$pr" "$@" 2>&1); then return 0; fi
  if [[ "$err" == *"GraphQL is not available"* ]]; then return 3; fi
  echo "$err" >&2; return 1
}

idle=0
merge_errs=0
errs=0
auto_blocked=""
stuck=0
failed=""
while :; do
  # Retry transient GitHub API errors up to 3 consecutive polls before aborting.
  if { [ -z "$pr" ] && ! find_pr; } || ! out=$(read_pr) ||
     { [[ "$out" == OPEN* ]] && ! failed=$(failed_checks "$(cut -d' ' -f6 <<<"$out")"); }; then
    errs=$((errs + 1))
    [ "$errs" -lt 3 ] || exit 1
    sleep 30
    continue
  fi
  errs=0
  read -r state base merge auto draft head sha <<<"$out"
  case "$state/$merge" in
    MERGED/*)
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
  if [ -n "$failed" ]; then echo "A check failed on PR $pr: $(sort -u <<<"$failed" | paste -sd, -)"; exit 1; fi
  if [ "$draft" = true ]; then echo "PR is a draft, so it cannot merge. Mark it ready for review first."; exit 1; fi
  if [ -n "$mode" ] && [ "$state" = OPEN ] && [ "$merge" != UNKNOWN ]; then
    if [ "$merge" = CLEAN ] || [ "$merge" = HAS_HOOKS ]; then
      rc=0; gh_merge "$mode" || rc=$?
      if [ "$rc" = 3 ]; then  # REST merges only the commit just checked, under the same branch rules
        rc=0; gh api -X PUT "$repo/pulls/$pr/merge" -f merge_method="${mode#--}" -f sha="$head" >/dev/null || rc=1
      fi
      if [ "$rc" != 0 ]; then
        # Auto-merge can win between the status read and our merge attempt.
        [[ "$(read_pr)" == MERGED* ]] || exit 1
      fi
      sleep 2
      continue
    elif [ "$auto" = false ] && [ -z "$auto_blocked" ]; then
      rc=0; gh_merge --auto "$mode" || rc=$?
      if [ "$rc" = 3 ]; then
        auto_blocked=1
        echo "Auto-merge needs GraphQL, which is blocked here. This script merges the PR once it is clean."
      elif [ "$rc" != 0 ]; then
        merge_errs=$((merge_errs + 1))
        [ "$merge_errs" -lt 3 ] || { echo "Auto-merge failed three times. Check PR permissions and repository settings." >&2; exit 1; }
      else merge_errs=0; fi
    elif [ "$merge" = UNSTABLE ] && [ -n "$auto_blocked" ] && running=$(unfinished_checks "$head") && [ -z "$running" ]; then
      stuck=$((stuck + 1))  # twice in a row, since the last check may finish between our two reads
      if [ "$stuck" -ge 2 ]; then
        echo "PR $pr is mergeable, but an optional check ended without passing (for example, cancelled)."
        echo "Rerun that check, or merge per the merge policy."; exit 1
      fi
    else stuck=0; fi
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
