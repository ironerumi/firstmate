#!/usr/bin/env bash
set -euo pipefail
ROOT=$PWD
HOME_FIXTURE="$ROOT/.test-phase-tmp/live-queue-home"
mkdir -p "$HOME_FIXTURE/state"
export FM_HOME="$HOME_FIXTURE" FM_STATE_OVERRIDE="$HOME_FIXTURE/state"
unset FM_ROOT_OVERRIDE FM_DATA_OVERRIDE FM_CONFIG_OVERRIDE FM_PROJECTS_OVERRIDE
. "$ROOT/bin/fm-wake-lib.sh"
for task in foo foo-bar other; do
  fm_wake_append check "parked-gate-$task-01SYNTHETIC-ci-abc123" "check: ask-user gate parked: task=$task run=01SYNTHETIC step=ci"
done
printf '%s\n' 'Local synthetic queue BEFORE pruning foo:'
cat "$FM_WAKE_QUEUE"
fm_wake_queue_prune_task "$STATE" foo
printf '%s\n' 'Local synthetic queue AFTER pruning foo:'
cat "$FM_WAKE_QUEUE"
python3 - "$FM_WAKE_QUEUE" <<'PY'
import sys
from pathlib import Path
rows=[line.split('\t') for line in Path(sys.argv[1]).read_text().splitlines()]
assert len(rows)==2, rows
assert {r[4] for r in rows} == {
 'check: ask-user gate parked: task=foo-bar run=01SYNTHETIC step=ci',
 'check: ask-user gate parked: task=other run=01SYNTHETIC step=ci',
}, rows
print('Exact-task result: foo removed; foo-bar and unrelated task other preserved.')
PY
