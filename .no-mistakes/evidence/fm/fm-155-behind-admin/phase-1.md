# Phase 1

Listed changed suites with `bin/fm-test-run.sh --list --changed` and narrowed to the changed executable's existing suite, `tests/fm-pr-merge.test.sh`.

Ran once: `bin/fm-test-run.sh --jobs 1 --per-script-timeout-secs 300 tests/fm-pr-merge.test.sh`.

Result: time bound, not an assertion failure. The runner terminated the script after 300 seconds (child exit 124; runner exit 1). Initial cases passed, including the new mocked behind-unrelated matrix; the complete suite did not finish. No rerun. Broader regression belongs to CI.

The first listing attempt was affected by a temporary timer file; removed it immediately and successfully repeated listing. No source changes.

See targeted-suite.log for retained output. Prior author-supplied full-pass evidence is historical, not validation executed in this run.
