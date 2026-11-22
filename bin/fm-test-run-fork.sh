# shellcheck shell=bash
# fm-test-run-fork.sh - fork-owned test classification and balance hints.
#
# Usage: sourced by bin/fm-test-run.sh when present. It owns the family mapping
# and the serial-weight hints for the fork's own test files, so the tracked
# runner keeps one hook for them instead of a growing list of fork entries.
# Each table holds one line per fork suite, added by the fork commit that adds
# the suite, so dropping that commit drops its lines.
#
# fm_fork_family_for_basename <basename>: print the family for a fork test file,
# or return 1 when the name is not one this fork owns.
# fm_fork_serial_weight_hints: print extra `<path> <milliseconds>` hint lines.

fm_fork_family_for_basename() {  # <basename>
  case "$1" in
    fm-fork-runner-local.test.sh) printf '%s\n' pure-contract-unit ;;
    fm-nm-guard.test.sh) printf '%s\n' pure-contract-unit ;;
    fm-fork-ci-workflow.test.sh) printf '%s\n' pure-contract-unit ;;
    fm-worker-slot-safety.test.sh) printf '%s\n' backend-dispatch ;;
    fm-worker-pool-safety.test.sh) printf '%s\n' backend-dispatch ;;
    fm-doorbell-recovery.test.sh) printf '%s\n' watcher-wake-lock ;;
    fm-spawn-claude-attribution.test.sh) printf '%s\n' backend-dispatch ;;
    fm-classify-decision-key-extra.test.sh) printf '%s\n' pure-contract-unit ;;
    *)
      return 1
      ;;
  esac
}

# Fork suite weights are local macOS measurements until fork CI measures them
# on Ubuntu; newer entries use the slowest of at least three clean runs plus
# 10%, rounded up to 100 ms. Without hints each file packs at the 45000 ms
# default and overfills the serial shards. A reader that stops at its first
# match closes the pipe early, so cat stays quiet.
fm_fork_serial_weight_hints() {
  cat 2>/dev/null <<'HINTS'
tests/fm-fork-runner-local.test.sh 3100
tests/fm-nm-guard.test.sh 38800
tests/fm-fork-ci-workflow.test.sh 2100
tests/fm-worker-slot-safety.test.sh 10453
tests/fm-worker-pool-safety.test.sh 28070
tests/fm-worker-role-inert.test.sh 6100
tests/fm-doorbell-recovery.test.sh 15200
tests/fm-spawn-claude-attribution.test.sh 25800
tests/fm-classify-decision-key-extra.test.sh 1200
HINTS
}
