#!/usr/bin/env bash
# Commit this run's data snapshot to the data branch worktree (./data), squashed to one commit.
#
#   scripts/commit_data.sh ok      the run, its publish gate AND the claim guards all passed:
#                                  commit everything (public files, raw files, state, run log)
#   scripts/commit_data.sh failed  anything required failed, timed out or was skipped: put public/,
#                                  raw/ and state.json back exactly as the last good snapshot had them,
#                                  and commit only the run log, so the failure is on record but the
#                                  site's data, source timestamps and freshness do not move (audit 03).
#
# Prints the new commit's sha on stdout's last line ("sha=<sha>"), or "sha=" when nothing was committed.
# The caller pushes. Run from the repo root; DATA defaults to ./data.
set -euo pipefail
outcome="${1:?ok or failed}"
DATA="${DATA:-data}"
cd "$DATA"
if [ "$outcome" != "ok" ]; then
  # This run published nothing: record it as such, so it can never become the completeness baseline.
  python3 -c "import json;r=json.load(open('run_report.json'));r.update(published=False,status='failed');json.dump(r,open('run_report.json','w'),indent=2,default=str)" 2>/dev/null || true
  # Put each path back as the last good snapshot had it (absent if it had none), one at a time so one
  # missing path can't stop the others from being restored.
  for p in public raw state.json; do
    rm -rf "$p"
    if git rev-parse -q --verify HEAD >/dev/null && git cat-file -e "HEAD:$p" 2>/dev/null; then git checkout -q HEAD -- "$p"; fi
  done
fi
tail -n 2000 run_log.jsonl > run_log.tmp 2>/dev/null || true
python3 -c "import json;print(json.dumps(json.load(open('run_report.json'))))" >> run_log.tmp 2>/dev/null || true
mv run_log.tmp run_log.jsonl
git add -A
git checkout -q --orphan data-squash-$$
if git commit -q -m "data snapshot $(date -u +%Y-%m-%dT%H:%MZ) ($outcome)${RUN_ID:+ run $RUN_ID}"; then
  echo "sha=$(git rev-parse HEAD)"
else
  echo "sha="
fi
