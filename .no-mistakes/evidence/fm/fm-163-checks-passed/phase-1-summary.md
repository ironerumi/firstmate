# Targeted validation

Selected only the two changed suites; no gate configuration changes.

- `bin/fm-test-run.sh --list --changed`: initial invocation rejected the temporary clock file; removed that file and repeated successfully. Narrowed the over-selected list to the changed scripts.
- `TMPDIR="$PWD/.test-tmp" bin/fm-test-run.sh --jobs 1 --per-script-timeout-secs 300 --json <evidence>/crew-suite.json tests/fm-crew-state.test.sh`: time bound. The enclosing tool timed out after 330 seconds; no final runner marker or JSON was retained. The log stops after `R3 historical inventory yields to the current busy pane`, before the new checks_passed case. Remaining owned crew-suite processes were terminated; subsequent process checks found none.
- `TMPDIR="$PWD/.test-tmp" bin/fm-test-run.sh --jobs 1 --per-script-timeout-secs 300 --json <evidence>/teardown-suite.json tests/fm-teardown.test.sh`: exit 1, assertion in existing record-export case, before the new checks_passed case. Product refused export because the fixture export root under this worktree overlapped the effective home root. Worktree-local TMPDIR was used to preserve the requested workspace boundary. This is a fixture/setup conflict, not demonstrated failure of checks_passed handling. No rerun or debugging, per runbook.

Neither suite completed successfully. Phase 2 skipped because phase 1 failed. No live success claim is made: these suites use mocked no-mistakes and backend boundaries, and did not reach the added checks_passed regressions.

Scenario list: checks_passed resolves to done via run detail/status-only/ledger; newer live runs remain authoritative; park-on-review accepts a resolved successful lane; teardown never aborts a terminal checks_passed run even with leftover gate text. All remain untested live in this run.

Cleaned the disposable `.test-tmp` directory; final git status was clean. No tracked changes, pipeline control, lint, push, PR, or CI actions were performed.
