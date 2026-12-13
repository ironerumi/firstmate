#!/usr/bin/env bash
set -euo pipefail
ROOT=$PWD
D=$(mktemp -d "$ROOT/.warm-compact-live.XXXXXX")
trap 'rm -rf "$D"' EXIT
mkdir -p "$D/secondmate/config"
export FM_HOME="$D/secondmate"
unset FM_INHERITABLE_CONFIG
. "$ROOT/bin/fm-warm-compact-lib.sh"
hash() { sha256sum "$1" | awk '{print $1}'; }
receiver() { "$ROOT/bin/fm-remote-inherit.sh" "$@"; }
printf 'elapsed=%sm; scenario: absent primary does not enable compaction\n' "$(( ($(date +%s) - 1797169648) / 60 ))"
: > "$D/empty"
receiver absent config/warm-compact 0 "$(hash "$D/empty")" 1
if fm_warm_compact_config "$FM_HOME/config"; then echo 'FAIL: gate enabled without opt-in'; exit 1; fi
printf 'Observed: no config/warm-compact file; real compaction gate disabled\n'
printf 'elapsed=%sm; scenario: primary tunables transfer byte-exact and override a secondmate preference\n' "$(( ($(date +%s) - 1797169648) / 60 ))"
printf '# captain-owned tuning\nidle-seconds=901\nmin-context-tokens=100007\n\n' > "$D/primary-warm-compact"
printf 'idle-seconds=77\nmin-context-tokens=1234\n' > "$FM_HOME/config/warm-compact"
receiver put config/warm-compact "$(wc -c < "$D/primary-warm-compact" | tr -d ' ')" "$(hash "$D/primary-warm-compact")" 2 < "$D/primary-warm-compact"
cmp "$D/primary-warm-compact" "$FM_HOME/config/warm-compact"
fm_warm_compact_config "$FM_HOME/config"
test "$FM_WARM_COMPACT_IDLE" = 901
test "$FM_WARM_COMPACT_MIN" = 100007
printf 'Observed persisted bytes (cmp matched primary):\n'
cat "$FM_HOME/config/warm-compact"
printf 'Real gate: enabled; idle-seconds=%s min-context-tokens=%s\n' "$FM_WARM_COMPACT_IDLE" "$FM_WARM_COMPACT_MIN"
printf 'elapsed=%sm; scenario: clearing primary removes secondmate opt-in even after local edit\n' "$(( ($(date +%s) - 1797169648) / 60 ))"
printf 'idle-seconds=55\nmin-context-tokens=999\n' > "$FM_HOME/config/warm-compact"
receiver absent config/warm-compact 0 "$(hash "$D/empty")" 3
test ! -e "$FM_HOME/config/warm-compact"
if fm_warm_compact_config "$FM_HOME/config"; then echo 'FAIL: gate remains enabled'; exit 1; fi
printf 'Observed: local opt-in removed; real compaction gate disabled\n'
printf 'All live receiver scenarios completed; disposable home cleaned on exit.\n'
