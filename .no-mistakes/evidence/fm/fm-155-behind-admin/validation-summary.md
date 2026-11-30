# Targeted validation

- The only suite executed was `bin/fm-test-run.sh --jobs 1 --per-script-timeout-secs 300 tests/fm-pr-merge.test.sh`, once. It reached the configured time bound (300179 ms, script exit 124). This is untested completion, not a product assertion failure. No rerun, lint, broad suite, publication, or merge was performed.
- Its new mocked scenario matrix completed successfully before the timeout, covering green BEHIND acceptance, missing override/admin, disabled admin, unchanged default refusal, red checks, conflicts, away posture, and conflicting update consent. Mocked forge evidence is not a live GitHub merge.
- Directly ran the real `bin/fm-pr-merge.sh` executable against an isolated disposable local home and a synthetic PR URL, bounded with `fm_run_timed 240`. Missing override, missing admin, disabled admin, and conflicting update consent all returned exit 2 with the expected refusal and left task state empty. These are live local argument-guard checks only; no GitHub behavior is inferred.
- The disposable local home was removed in the same command. No source changes were made.
- The authorized BEHIND merge, unchanged PR head, and accepted metadata assertion cannot be demonstrated without executing a GitHub merge. That action is blocked by a caller restriction. No remote proof repository was created, and no merge was attempted. An authorized disposable remote repository and permission to execute the merge are needed for that end-to-end proof; a local forge mock cannot substitute for it.
- Existing author-supplied full-suite proof was treated as historical evidence, not a pass from this run.

Verdict: inconclusive. Local guards passed and the targeted mocked matrix passed, but the core live merge remains unproven and the full targeted suite timed out. No UI surface changed, so visual evidence is not applicable.
