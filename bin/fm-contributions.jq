# Projection for fm-contributions.sh; its header owns the record contract.
def supported_url:
  type == "string" and test("^https://github[.]com/[A-Za-z0-9-]+/[A-Za-z0-9._-]+/(pull|issues)/[1-9][0-9]*$");
def contribution_kind: if split("/")[-2] == "issues" then "issue" else "pr" end;
def unobserved_record:
  {url:.,kind:contribution_kind,checked_at:null,error:null,observation:null,verdict:null,seen:[],pending:[],notified:[]};
# Preserve legacy ownership and saved-record compatibility, including lookalike
# hosts accepted by the historical regex; supported_url alone gates observation.
# tests/fm-contributions.test.sh covers fresh, retained and mixed saved ownership.
def canonical_url:
  type == "string" and (test("^https://github.com/[A-Za-z0-9-]+/[A-Za-z0-9._-]+/(pull|issues)/[1-9][0-9]*$")
    or test("^https://[A-Za-z0-9.-]+/[A-Za-z0-9._/-]+/-/merge_requests/[1-9][0-9]*$"));
def sha: type == "string" and test("^[a-fA-F0-9]{40}$");
def valid_record:
  try (.schema == "fm-contributions.v1" and (.task | type == "string")
  and (.records | type == "array")
  and all(.records[]; (.url | canonical_url) and (.kind == "pr" or .kind == "issue")
    and (.pending | type == "array") and (.seen | type == "array")
    and all(.pending[]; (.token | type == "string" and length > 0))
    and all(.seen[]; type == "string")
    and ((.notified // []) | type == "array" and all(.[]; type == "string"))
    and ((.threads // []) | type == "array" and all(.[]; (.key | type == "string")
      and (.raised == null or (.raised | fromdateiso8601 | type == "number"))
      and (.acked == null or (.acked | fromdateiso8601 | type == "number"))))
    and ((.unanswered // null) == null or (.unanswered | type == "object"
      and (.source | type == "string") and (.author | type == "string")
      and (.at | fromdateiso8601 | type == "number")
      and (.raised == null or (.raised | fromdateiso8601 | type == "number"))
      and (.acked == null or (.acked | fromdateiso8601 | type == "number"))))
    and (.error == null or (.error | type == "string"))
    and (.checked_at == null or (.checked_at | fromdateiso8601 | type == "number"))
    and (.retired == null or (.retired | (.actor == "captain")
      and (.reason | type == "string" and length > 0) and (.at | fromdateiso8601 | type == "number")))
    and (.verdict == null or (.verdict | (.head | sha) and (.source | type == "string")
      and (.actor | IN("captain","fleet","maintainer","nobody")) and (.summary | type == "string")))
    and (.observation == null or (.kind as $kind | .observation |
      (.state | IN("open","closed","merged")) and (.checks | type == "array")
      and (.reviews | type == "array") and (.events | type == "array")
      and all(.checks[]; (.name | type == "string" and length > 0)
        and (.status | type == "string") and (.conclusion == null or (.conclusion | type == "string")))
      and (if $kind == "pr" then (.head | sha) and (.draft | type == "boolean")
        and (.mergeable | IN("mergeable","conflicting","unknown")) and (.can_merge | type == "boolean")
        and (.review_decision | IN("","APPROVED","CHANGES_REQUESTED","REVIEW_REQUIRED"))
        and ((.fixes // []) | type == "array" and all(.[]; type == "string"))
        else (.ready | type == "boolean") end))))) catch false;
def duration_text($seconds):
  if $seconds < 3600 then "\($seconds / 60 | floor)m" else "\($seconds / 3600 | floor)h" end;
# Unanswered pull-request threads of one observation, keyed by event kind and id
# so an edited comment stays one thread. A signal raised in this poll counts as
# the thread's first raise.
def tracked_threads($previous; $events; $new_tokens; $now_iso):
  [$events[] | select(.unanswered == true)
    | (.token | split(":") | .[:2] | join(":")) as $key
    | {key:$key,type,source,author,at:(.at // null),
       raised:(([$previous[]? | select(.key == $key) | .raised] | first)
         // (if .token | IN($new_tokens[]) then $now_iso else null end)),
       acked:([$previous[]? | select(.key == $key) | .acked] | first // null)}
      + (if .review_bot == true then {review_bot:true} else {} end)];
def due_threads($threads; $now; $age):
  [$threads[] | (.at | try fromdateiso8601 catch null) as $at
    | (([(.acked | try fromdateiso8601 catch null), (.raised | try fromdateiso8601 catch null)] | map(select(. != null)) | max) // null) as $ref
    | ($ref == null or ($now - $ref) >= $age) as $snoozed
    | select($at != null and ($now - $at) >= $age and $snoozed)];
def reraise_event($thread; $now; $now_iso):
  duration_text($now - ($thread.at | fromdateiso8601)) as $age
  | {token:("unanswered:" + $thread.key + ":" + $now_iso),type:"unanswered",thread:$thread.key,
     source:$thread.source,head:null,author:$thread.author,age:$age,
     body:("no reply from the contribution author for " + $age)}
    + (if $thread.review_bot == true then {review_bot:true} else {} end);
def known($input; $saved):
  ([($input.tasks // [])[] | select(.kind != "secondmate")
     | select(.pr.url | canonical_url) | {task:.id,url:.pr.url}]
   + [($input.backlog.records // [])[] | select(.structured == true) as $task
      | ($task.links // [])[] | select(canonical_url) | {task:$task.id,url:.}]
   + [$saved[] | .task as $task | .records[] | {task:$task,url}])
  | unique_by([.task,.url])
  # A retired record ends that task's ownership even while a backlog link remains.
  | [$saved[] | .task as $task | .records[] | select(.retired != null) | {task:$task,url}] as $retired
  | map(select(. as $pair | any($retired[]; . == $pair) | not));
def latest_checks:
  group_by(.name) | map(sort_by([(.started_at // ""),(.id // 0)]) | last);
# One error-free terminal observation settles the URL across owners.
def settled($saved):
  reduce ($saved[]?.records[]? | select(.error == null and (.observation.state | IN("merged","closed"))) | .url)
    as $url ({}; .[$url] = true);
def projected($input; $saved; $now; $max_age):
  settled($saved) as $settled
  # Settled URLs leave the projection; their durable records stay.
  | [known($input; $saved)[] | select($settled[.url] | not)] as $known
  # Eight URLs are observed per 300-second sweep; one extra sweep is margin.
  # This is the rotation-derived coverage window for the current live set.
  | ([$known[].url | select(supported_url)] | unique | length) as $open
  | (((($open + 7) / 8 | floor) + 1) * 300) as $rotation_age
  | ([$max_age,$rotation_age] | max) as $coverage_age
  # Fix links suppress duplicate issue work even after a merged PR leaves the projection.
  | [$saved[] | .records[]
      | select(.kind == "pr" and .retired == null and .error == null
          and (.observation.state | IN("open","merged")))
      | {pr:.url,fixes:(.observation.fixes // [])}] as $fix_prs
  | ([$saved[] | .task as $task | .records[]
      | select(.observation != null and .retired == null)
      | select({task:$task,url:.url} as $pair | $known | index($pair))]
      | group_by(.url)
      | map(. as $owners | map(select(.error == null))
          | group_by(.checked_at // "") | last | first | select(. != null)
          | .observation.absent_checks = (([$owners[].observation
              | (.absent_checks // [])[], .checks[].name]
              - [.observation.checks[].name]) | unique)
          | {key:.url,value:.})
      | from_entries) as $observations
  | [$known[] as $k
    | ([$saved[] | select(.task == $k.task) | .records[] | select(.url == $k.url)] | first) as $record
    | ([$input.backlog.records[]? | select(.structured and
         (.id == $k.task or ((.links // []) | index($k.url)) != null))
         | select(.hold_bucket == "live")] | first) as $hold
    | ([$input.backlog.records[]? | select(.structured and .id == $k.task
         and (.state | IN("queued","in_flight")))] | first) as $active
    | ([$input.tasks[]? | select(.id == $k.task and .pr.url == $k.url)
       | {head:(.pr.head | select(. != null and . != "")), merge_authority:(.merge_authority // "unknown")}] | first) as $task
    | ($task.head // null) as $recorded_head
    | ($task.merge_authority // "unknown") as $merge_authority
    | ($observations[$k.url] // $record) as $evidence
    | ($evidence.observation // {}) as $o
    | ($record.kind // ($k.url | contribution_kind)) as $kind
    | (if $evidence.error == null and $evidence.observation != null and ($o.head | sha) then $o.head else null end) as $observed_head
    | (($evidence.checked_at // "") | try fromdateiso8601 catch null) as $checked
    | (($checked != null and ($now - $checked) >= 0 and ($now - $checked) <= $coverage_age)
       and (if $kind == "pr" then $observed_head != null
            else $evidence.error == null and $evidence.observation != null end)
       and ($k.url | supported_url)) as $fresh
    | (($checked != null and ($now - $checked) >= 0 and ($now - $checked) <= $max_age)
       and (if $kind == "pr" then $observed_head != null
            else $evidence.error == null and $evidence.observation != null end)
       and ($k.url | supported_url)) as $evidence_fresh
    | ([$fix_prs[] | select(any(.fixes[]; . == $k.url)) | .pr] | first) as $fix_pr
    | (($o.checks // []) | latest_checks) as $checks
    | [$checks[] | select(.status == "completed" and (.conclusion == null or .conclusion == ""))] as $no_verdict
    | [$checks[] | select(.status != "completed")] as $pending
    | [$checks[] | select(.status == "completed" and .conclusion != null
        and .conclusion != "" and (.conclusion | IN("success","skipped","neutral") | not))] as $failed
    | (($record.verdict != null) and $observed_head != null and ($record.verdict.head != $observed_head)) as $stale
    | (if $record.verdict == null then null
       else $record.verdict + {freshness:(if $stale then "STALE" elif $evidence_fresh then "current" else "unverified" end)} end) as $verdict
    | ([$o.reviews[]? | select(.state != "COMMENTED")] | group_by(.user.login)
       | map(sort_by([.submitted_at,.id]) | last)
       | map(. + {freshness:(if $observed_head != null and .commit_id != $observed_head then "STALE" elif $evidence_fresh then "current" else "unverified" end)})) as $reviews
    | (if ($k.url | supported_url | not) then
         {actor:"unmeasured",reason:"unsupported forge; coverage is unmeasured"}
       # A terminal observation still here carries an error, so it is not settled.
       elif $o.state == "merged" or $o.state == "closed" then
         {actor:"fleet",reason:"terminal observation needs refresh",priority:1}
       elif $hold != null then {actor:"captain",reason:$hold.hold_reason,hold:$hold.id,priority:0}
       elif $record.error != null then {actor:"fleet",reason:$record.error,priority:1}
       elif $stale then {actor:"fleet",reason:"STALE maintainer verdict; reassess the current head",priority:1}
       elif ($record.pending | length) > 0 then {actor:"fleet",priority:1,reason:(if all($record.pending[]; .review_bot == true)
         then "incoming review-bot finding needs triage"
         elif any($record.pending[]; .outside_reply == true) then "incoming issue reply needs triage"
         else "incoming maintainer signal needs triage" end)}
       # Same-head responsibility survives coverage expiry, not a failed read or
       # an untriaged signal. Readiness is still projected independently below.
       elif $verdict != null and $observed_head != null then
         if $verdict.actor == "captain" then
           {actor:"fleet",reason:"record the unresolved arbitration as a captain hold",priority:1}
         else {actor:$verdict.actor,reason:$verdict.summary,priority:2} end
       elif $active != null then {actor:"fleet",reason:("owning task is " + $active.state),priority:3}
       elif ($fresh | not) then
         {actor:"not_recently_checked",reason:"contribution not recently checked"}
       elif $kind == "issue" then
         if $o.ready and $fix_pr != null then {actor:"nobody",reason:("ready-for-pr work is carried by fix PR " + $fix_pr)}
         elif $o.ready then {actor:"fleet",reason:"filed issue is ready-for-pr"}
         else {actor:"maintainer",reason:"awaiting issue triage"} end
       elif $o.draft then {actor:"fleet",reason:"draft delivery"}
       elif $o.mergeable != "mergeable" then {actor:"fleet",reason:("mergeability " + ($o.mergeable // "unknown"))}
       elif ($failed | length) > 0 then {actor:"fleet",reason:"checks failed"}
       elif ($no_verdict | length) > 0 or (($o.absent_checks // []) | length) > 0 then
         {actor:"fleet",reason:"check lane has no verdict"}
       elif ($checks | length) == 0 then {actor:"fleet",reason:"no reported checks; readiness unconfirmed"}
       elif ($pending | length) > 0 then {actor:"fleet",reason:"checks still running"}
       elif $o.review_decision == "CHANGES_REQUESTED" then {actor:"fleet",reason:"forge requests changes"}
       elif $o.review_decision == "REVIEW_REQUIRED" then {actor:"maintainer",reason:"review required"}
       elif $o.can_merge == true and $merge_authority == "away" then
         {actor:"fleet",reason:"checks green; merge is authorized by delivery posture"}
       elif $o.can_merge == true then {actor:"captain",reason:"checks green; merge approval needed"}
       else {actor:"maintainer",reason:"delivery awaits the maintainer"} end) as $action
    | $k + {kind:$kind,
         checked_at:$evidence.checked_at,checked:$fresh,head:($observed_head // $recorded_head // $o.head),verdict:$verdict,reviews:$reviews,
         draft:$o.draft,mergeable:$o.mergeable,review_decision:$o.review_decision,
         distinct_checks:($checks | length),missing_verdicts:(($no_verdict | length) + (($o.absent_checks // []) | length)),
         pending_checks:($pending | length),failed_checks:($failed | length),
         stale_verdicts:((if $stale then 1 else 0 end) + ([$reviews[] | select(.freshness == "STALE")] | length)),
         signals:($record.pending // [])} + $action]
  # Keep every owner, count once: holds and triage beat explicit responsibility,
  # which beats local lifecycle, then readiness/age-only duplicate rows.
  | group_by(.url)
  | map(. as $owners | sort_by([(.priority // 4),
        (if .actor == "captain" then 0 elif .actor == "fleet" then 1 elif .actor == "not_recently_checked" then 3 else 2 end)]) | first
      | del(.priority) | . + {tasks:($owners | map(.task) | unique)});
def summary($all_rows; $errors; $max_age):
  ([$all_rows[] | select(.actor != "unmeasured")] | length) as $open
  | (((($open + 7) / 8 | floor) + 1) * 300) as $rotation_age
  | ([$max_age,$rotation_age] | max) as $coverage_age
  | [$all_rows[] | select(.actor != "nobody")] as $rows
  | {known:($rows | length),checked:([$rows[] | select(.checked)] | length),
   counts:{captain:([$rows[] | select(.actor == "captain")] | length),
     fleet:([$rows[] | select(.actor == "fleet")] | length),
     maintainer:([$rows[] | select(.actor == "maintainer")] | length)},
   unmeasured:([$rows[] | select(.actor == "unmeasured")] | length),
   not_recently_checked:([$rows[] | select(.actor == "not_recently_checked")] | length),
   complete:($errors == 0 and all($rows[]; .checked)),
   proven_clear:($errors == 0 and all($rows[]; .checked and .actor != "captain")),
   stale_verdicts:([$rows[].stale_verdicts] | add // 0),
   missing_verdicts:([$rows[].missing_verdicts] | add // 0),
   unreadable_records:$errors,
   valid_until:([$rows[].checked_at | try (fromdateiso8601) catch 0] | min // 0),
   coverage_age:$coverage_age,
   captain:[$rows[] | select(.actor == "captain") | {task,url,kind,head,reason:(.reason[:240]),hold,
     verdict_freshness:.verdict.freshness,verdict_head:.verdict.head,verdict_source:.verdict.source,checked_at}]};
