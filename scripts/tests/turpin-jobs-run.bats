#!/usr/bin/env bats

# The run folder (`current.env` and `state`), the order of the writes to it, and the per-process files of a request
# (delphside/programme#117's G10, test-design.md S138 to S141, S159, S161 to S164): planted state folders stand for
# a kill between two writes, which cannot be provoked. The jobs world of turpin_jobs_world.bash.

setup() {
  bats_load_library bats-support
  bats_load_library bats-assert
  load turpin_world
  load turpin_jobs_world
  world_new
  jobs_world
  ID1=11111111-1111-4111-8111-111111111111
  ID2=22222222-2222-4222-8222-222222222222
  ID3=33333333-3333-4333-a333-333333333333
}

teardown() {
  local f
  for f in "$W"/*.holder; do [[ -f "$f" ]] && kill "$(cat "$f")" 2>/dev/null; done
  return 0
}

ship() {   # ENV [flags]
  local e="$1"; shift
  commit_change "build"; build_ok "$SHA" || return 1
  run d deploy "$e" "$SHA" "$@"
}

# O31: the run folder of ENV holds the current deploy's images and the record's state, nothing else
run_folder_ok() {   # ENV
  local e="$1" f cur; cur="$(rec "$e" current)"
  assert_equal "$(stat -c %a "$(rf "$e")")" 755
  if [[ -n "$cur" ]]; then
    cmp "$(sf "$e")/deploys/$cur/turpin.env" "$(rf "$e")/current.env"
    [ "$(stat -c %a "$(rf "$e")/current.env")" = 644 ]
  else
    [ ! -e "$(rf "$e")/current.env" ]
  fi
  assert_equal "$(cat "$(rf "$e")/state")" "$(rec "$e" state)"
  [ "$(stat -c %a "$(rf "$e")/state")" = 644 ]
  assert_equal "$(stat -c %a "$(sf "$e")")" 700
  for f in "$(rf "$e")"/.*.??????; do [ ! -e "$f" ]; done
}
inode() { stat -c %i "$1"; }
workloads() { printf 'services: {}\n' > "$W/work/docker-compose.yml"; }

@test "current_env_names_the_current_deploys_images_after_every_deploy_restore_and_rollback (S138, C50, R82, R83)" {
  local kind
  for kind in jobs service; do
    workloads
    if [[ "$kind" == jobs ]]; then retarget 'workload = "jobs"'; else retarget 'workload = "service"' 'join = ["docker-compose.yml"]'; fi
    local e=e3; [[ "$kind" == service ]] && e=e4
    [ ! -e "$(rf "$e")/current.env" ]
    ship "$e"; assert_success; run_folder_ok "$e"; assert_equal "$(rec "$e" current)" 1
    local i1; i1="$(inode "$(rf "$e")/current.env")"
    ship "$e"; assert_success; run_folder_ok "$e"; assert_equal "$(rec "$e" current)" 2
    [ "$(inode "$(rf "$e")/current.env")" != "$i1" ]
    hook_exit migrate 1
    ship "$e"; assert_failure 1
    assert_equal "$(rec "$e" current)" 2; run_folder_ok "$e"        # the restore leaves current's
    hook_clear migrate
    run d rollback "$e"; assert_success
    assert_equal "$(rec "$e" current)" 1; assert_equal "$(rec "$e" state)" restored; run_folder_ok "$e"
    hook_exit migrate 1; hook_exit restore-state "1 1"
    ship "$e"; assert_failure 1
    assert_equal "$(rec "$e" state)" "failed: the restore did not complete"
    cmp "$(sf "$e")/deploys/1/turpin.env" "$(rf "$e")/current.env"      # unchanged while the restore did not complete
    assert_equal "$(cat "$(rf "$e")/state")" "failed: the restore did not complete"
    hook_clear migrate; hook_clear restore-state
    run d rollback "$e"; assert_success
    assert_equal "$(rec "$e" state)" restored; run_folder_ok "$e"
    cmp "$(sf "$e")/deploys/$(rec "$e" current)/turpin.env" "$(rf "$e")/current.env"
  done
}

# plant_hook HOOK WHAT: the hook, as well as what it did, plants WHAT at the run folder when $HOOKCTL/plant-HOOK exists:
# `dir:NAME` a directory at NAME, `ro` the folder unwritable, `state-dir` a directory at `state`
plant_hook() {
  cat > "$W/work/turpin/hooks/$1" <<'EOF'
#!/usr/bin/env bash
name="$(basename "$0")"
echo "== $name $*" >> "${HOOKLOG:-/dev/null}"
ctl="${HOOKCTL}/plant-$name"
if [[ -s "${HOOKCTL}/$name" ]]; then          # as the stub hooks: "N" exits N, "N COUNT" exits N for the first COUNT calls
  read -r mode count < "${HOOKCTL}/$name"
  if [[ -n "$count" ]]; then
    seen="${HOOKCTL}/$name.seen"; n=0; [[ -f "$seen" ]] && n="$(cat "$seen")"
    if (( n < count )); then echo $((n + 1)) > "$seen"; exit "$mode"; fi
  else
    exit "$mode"
  fi
fi
[[ -s "$ctl" ]] || exit 0
r="${TURPIN_STATE/\/var\/lib\/turpin\//\/var\/lib\/turpin-run\/}"
what="$(cat "$ctl")"
case "$what" in
  state-dir) rm -f "$r/state"; mkdir "$r/state" ;;
  current.env-dir) rm -f "$r/current.env"; mkdir "$r/current.env" ;;
  ro) chmod 0555 "$r" ;;
esac
[[ -z "${EXIT:-}" ]] || exit "$EXIT"
exit "$(cat "${ctl}.exit" 2>/dev/null || echo 0)"
EOF
  chmod +x "$W/work/turpin/hooks/$1"
}
plant() { printf '%s\n' "$2" > "$HOOKCTL/plant-$1"; }          # HOOK WHAT
unplant() { rm -f "$HOOKCTL/plant-$1" "$HOOKCTL/plant-$1.exit"; }

@test "a_directory_where_current_env_goes_fails_the_pivot_and_the_restore_and_a_rollback_ends_it (S140, C50, R82, R96)" {
  ship e3; assert_success
  plant_hook migrate; plant migrate current.env-dir
  ship e3
  assert_failure 1
  assert_equal "$(rec e3 state)" "failed: the restore did not complete"
  assert_equal "$(lr e3 outcome)" failed
  [ -d "$(rf e3)/current.env" ]
  unplant migrate
  commit_change again; build_ok "$SHA"
  # with the directory still there the step-1 re-sync of any request fails first (exit 70), naming the run folder
  local found; found="$(cat "$(sf e3)/state.json")"
  run d deploy e3 "$SHA"
  assert_failure 70
  assert_output --partial "$(rf e3)"
  assert_equal "$(cat "$(sf e3)/state.json")" "$found"      # state.json, last_request included, as found
  rmdir "$(rf e3)/current.env"
  run d deploy e3 "$SHA"
  assert_failure 1
  assert_output --partial "turpin rollback ENV"
  run d rollback e3; assert_success
  assert_equal "$(rec e3 state)" restored
  run_folder_ok e3
}

@test "the_host_is_preparing_while_the_pull_and_pre_deploy_run_and_changing_from_step_7 (S141, C54, R92)" {
  ship e3; assert_success; ship e3; assert_success
  : > "$W/logs/pull-probe.log"; rm -f "$HOOKLOG.probe"
  ship e3; assert_success
  assert_equal "$(cat "$HOOKLOG.probe")" "probe pre-deploy preparing: 5 / preparing: 5
probe save-state changing: deploy 7 / changing: deploy 7
probe migrate changing: deploy 7 / changing: deploy 7
probe smoke changing: deploy 9 / changing: deploy 9"
  head -1 "$W/logs/pull-probe.log" | grep -q '^pull preparing: [0-9]* / preparing'
  assert_equal "$(rec e3 state)" finished
  # a failing deploy: the restore sees changing, and the run ends restored
  rm -f "$HOOKLOG.probe"; hook_exit smoke 1
  ship e3; assert_failure 1
  grep -q "^probe restore-state changing: deploy 9 / changing: deploy 9$" "$HOOKLOG.probe" || grep -q "^probe restore-state changing: deploy [0-9]* / changing: deploy [0-9]*$" "$HOOKLOG.probe"
  assert_equal "$(rec e3 state)" restored
  hook_clear smoke
  # a rollback
  rm -f "$HOOKLOG.probe"
  ship e3; assert_success
  rm -f "$HOOKLOG.probe"
  run d rollback e3; assert_success
  grep -q "^probe restore-state changing: rollback 2 / changing: rollback 2$" "$HOOKLOG.probe"
  # a pre-deploy answering 75 without --wait leaves the state as found
  hook_exit pre-deploy 75
  local before; before="$(rec e3 state)"
  ship e3; assert_failure 75
  assert_equal "$(rec e3 state)" "$before"
  run_folder_ok e3
}

@test "a_first_deploy_failing_at_migrate_shows_the_hooks_changing_and_ends_failed_with_no_previous_deploy (S141, C54, R92)" {
  rm -f "$HOOKLOG.probe"; hook_exit migrate 1
  ship e4; assert_failure 1
  assert_equal "$(grep -c . "$HOOKLOG.probe")" 4
  grep -q '^probe migrate changing: deploy [0-9]* / changing: deploy [0-9]*$' "$HOOKLOG.probe"
  grep -q '^probe pre-deploy preparing: [0-9]* / preparing: [0-9]*$' "$HOOKLOG.probe"
  grep -q '^probe save-state changing: deploy [0-9]* / changing: deploy [0-9]*$' "$HOOKLOG.probe"
  grep -q '^probe restore-state changing: deploy [0-9]* / changing: deploy [0-9]*$' "$HOOKLOG.probe"
  assert_equal "$(rec e4 state)" "failed, no previous deploy"
  run_folder_ok e4
}

@test "a_waiting_deploy_changes_nothing_that_runs_while_it_is_preparing (S141, C54, R92)" {
  ship e3; assert_success
  local root; root="$(hroot e3)"
  # the pre-deploy also logs a digest of everything on the host that a deploy changes, at each entry
  awk -v r="$root" '{print} /^name=/{print "find " r "/.docker/images " r "/.docker/compose " r "/var/lib/turpin-run " r "/opt " r "/etc -type f 2>/dev/null | sort | xargs -r sha256sum | sha256sum | sed \"s/^/snap /\" >> \"${HOOKLOG}.snap\""}' \
    "$W/work/turpin/hooks/pre-deploy" > "$W/work/turpin/hooks/pre-deploy.new"
  mv "$W/work/turpin/hooks/pre-deploy.new" "$W/work/turpin/hooks/pre-deploy"; chmod +x "$W/work/turpin/hooks/pre-deploy"
  commit_all "app 0.10.2 api 1.0: snapshot hook"
  rm -f "$HOOKLOG.probe" "$HOOKLOG.snap"
  hook_exit pre-deploy "75 2"
  local env_before; env_before="$(cat "$(rf e3)/current.env")"
  ship e3 --wait=5; assert_success
  assert_equal "$(grep -c '^probe pre-deploy' "$HOOKLOG.probe")" 3
  assert_equal "$(grep '^probe pre-deploy' "$HOOKLOG.probe" | sort -u | wc -l)" 1
  grep -q '^probe pre-deploy preparing: [0-9]* / preparing: [0-9]*$' "$HOOKLOG.probe"
  assert_equal "$(grep -c '^snap' "$HOOKLOG.snap")" 3
  assert_equal "$(sort -u "$HOOKLOG.snap" | wc -l)" 1
  assert_equal "$(rec e3 state)" finished
  [ "$(cat "$(rf e3)/current.env")" != "$env_before" ]
  run_folder_ok e3
}

@test "a_request_that_writes_no_state_leaves_the_run_folders_state_untouched (S163, C50, R96)" {
  ship e3; assert_success
  host_record_set rehearsal e3 '.state = "failed: the restore did not complete" | .pending = 1'
  echo "failed: the restore did not complete" > "$(rf e3)/state"
  local i_s i_c m_s m_c
  i_s="$(inode "$(rf e3)/state")"; i_c="$(inode "$(rf e3)/current.env")"
  m_s="$(stat -c %Y.%y "$(rf e3)/state")"; m_c="$(stat -c %Y.%y "$(rf e3)/current.env")"
  commit_change again; build_ok "$SHA"
  run d deploy e3 "$SHA"
  assert_failure 1
  assert_equal "$(lr e3 outcome)" refused
  assert_equal "$(inode "$(rf e3)/state")" "$i_s"; assert_equal "$(inode "$(rf e3)/current.env")" "$i_c"
  assert_equal "$(stat -c %Y.%y "$(rf e3)/state")" "$m_s"; assert_equal "$(stat -c %Y.%y "$(rf e3)/current.env")" "$m_c"
}

# plant_run ENV STATE [CURRENT_ENV_FROM_DEPLOY]: the run folder's `state` (and `current.env`) as a kill between two writes leaves them
plant_run() {
  printf '%s\n' "$2" > "$(rf "$1")/state"
  [[ -z "${3:-}" ]] || cp "$(sf "$1")/deploys/$3/turpin.env" "$(rf "$1")/current.env"
}

@test "a_kill_between_current_env_and_the_state_is_ended_by_rollback_rewriting_it (S139, C50, R94, R96)" {
  # (a) state.json finished, the run folder still changing, and current.env another deploy's
  ship e3; assert_success; ship e3; assert_success; ship e3; assert_success
  host_record_set rehearsal e3 '.current = 2 | .state = "finished"'
  plant_run e3 "changing: deploy 9" 3
  run d status e3; assert_success
  assert_output --partial "state: finished"
  assert_output --partial "run folder state: changing: deploy 9"
  assert_output --partial "--resync"
  ship e3; assert_success                                   # re-synced after the lock, then runs to O4
  run_folder_ok e3; assert_equal "$(rec e3 state)" finished; assert_equal "$(rec e3 current)" 4
  # (b) both changing: a deploy killed after current.env's write and before the pivot; a deploy is refused, a rollback ends it
  hook_exit smoke kill
  ship e3; assert_failure
  hook_clear smoke
  local pend cur; pend="$(rec e3 pending)"; cur="$(rec e3 current)"
  assert_equal "$(rec e3 state)" "changing: deploy 9"
  cp "$(sf e3)/deploys/$pend/turpin.env" "$(rf e3)/current.env"
  commit_change again; build_ok "$SHA"
  run d deploy e3 "$SHA"; assert_failure 1; assert_output --partial "turpin rollback ENV"
  run d rollback e3; assert_success
  assert_equal "$(rec e3 current)" "$cur"; assert_equal "$(rec e3 state)" restored; run_folder_ok e3
  cmp "$(sf e3)/deploys/$cur/turpin.env" "$(rf e3)/current.env"
  # (c) a first deploy killed with no current: the rollback removes current.env and ends failed, no previous deploy
  ship e5; assert_success
  host_record_set rehearsal e5 '.state = "changing: deploy 9" | .pending = 1 | .target = 1 | del(.current) | del(.previous)'
  plant_run e5 "changing: deploy 9"
  run d rollback e5; assert_success
  assert_equal "$(rec e5 state)" "failed, no previous deploy"
  [ ! -e "$(rf e5)/current.env" ]
  assert_equal "$(cat "$(rf e5)/state")" "failed, no previous deploy"
  # (d) state.json preparing, the run folder changing: the deploy brings it back to preparing and runs
  ship e4; assert_success
  host_record_set rehearsal e4 '.state = "preparing: 6"'
  plant_run e4 "changing: deploy 7"
  ship e4; assert_success
  run_folder_ok e4; assert_equal "$(rec e4 state)" finished
  # (e) a rollback killed at step 5 with current.env already the previous's: run again from step 5
  ship e4; assert_success
  host_record_set rehearsal e4 '.state = "changing: rollback 5"'
  local prev; prev="$(rec e4 previous)"
  plant_run e4 "changing: rollback 5" "$prev"
  run d rollback e4; assert_success
  assert_equal "$(rec e4 current)" "$prev"; assert_equal "$(rec e4 state)" restored; run_folder_ok e4
}

@test "state_in_the_run_folder_follows_state_json_and_a_lag_is_corrected_by_the_next_request (S161, C60, C61, R96)" {
  ship e3; assert_success; ship e3; assert_success
  local st
  for st in "preparing: 6" finished restored; do
    host_record_set rehearsal e3 '.state = $s' --arg s "$st" 
    plant_run e3 "changing: deploy 9" 1
    run d status e3; assert_success
    assert_output --partial "--resync"
    local before; before="$(cat "$(sf e3)/state.json")"
    run d status e3 --resync; assert_success
    assert_equal "$(cat "$(sf e3)/state.json")" "$before"          # state.json byte-equal
    assert_equal "$(cat "$(rf e3)/state")" "$st"
    cmp "$(sf e3)/deploys/$(rec e3 current)/turpin.env" "$(rf e3)/current.env"
  done
  # current.env missing
  host_record_set rehearsal e3 '.state = "finished"'
  rm -f "$(rf e3)/current.env"; echo finished > "$(rf e3)/state"
  run d status e3; assert_output --partial "--resync"
  run d status e3 --resync; assert_success; run_folder_ok e3
  # on a lag: a rollback and a repeat of a recorded deploy re-sync; lock-held, --check, compose and a `running` repeat leave it
  plant_run e3 "changing: deploy 9"
  run d rollback e3; assert_success; run_folder_ok e3
  plant_run e3 "changing: deploy 9"
  local lag; lag="$(cat "$(rf e3)/state")"
  commit_change one; build_ok "$SHA"
  lock_hold rehearsal e3
  run d deploy e3 "$SHA"; assert_failure
  lock_release
  assert_equal "$(cat "$(rf e3)/state")" "$lag"
  run d deploy e3 "$SHA" --check; assert_success
  assert_equal "$(cat "$(rf e3)/state")" "$lag"
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' compose acme e3 ps"
  assert_equal "$(cat "$(rf e3)/state")" "$lag"
  mkreq_e e3 "$SHA" "$ID1"
  host_record_set rehearsal e3 '.last_request = {request_id: $id, outcome: "running"}' --arg id "$ID1" 
  mkreq_e e3 "$SHA" "$ID1" true
  hcall e3 deploy; assert_failure
  assert_equal "$(cat "$(rf e3)/state")" "$lag"
  # a deploy re-syncs, and so does the repeat of a recorded one
  host_record_set rehearsal e3 'del(.last_request)'
  mkreq_e e3 "$SHA" "$ID2"; hcall e3 deploy; assert_success
  run_folder_ok e3
  plant_run e3 "changing: deploy 9"
  mkreq_e e3 "$SHA" "$ID2" true; hcall e3 deploy; assert_success
  run_folder_ok e3
}

@test "status_names_what_a_request_that_died_part_way_needs_in_each_state_and_a_live_deploy_nothing_else (S161, C60, R96)" {
  ship e3; assert_success
  local d; d="$(sf e3)"
  dead() { : > "$d/holder.99991"; printf 'boot-none 1\n' > "$d/process.99991"; }       # a holder whose process is dead
  # (a) preparing, run state changing, running
  host_record_set rehearsal e3 '.state = "preparing: 6" | .last_request = {request_id: $id, outcome: "running"}' --arg id "$ID1" 
  plant_run e3 "changing: deploy 7"; dead
  run d status e3; assert_success
  assert_output --partial "died part-way"; assert_output --partial "a new deploy of e3"; refute_output --partial "--resync"
  # (b) finished, run state changing, running
  host_record_set rehearsal e3 '.state = "finished"'
  run d status e3; assert_output --partial "died part-way"; assert_output --partial "--resync"
  # (c) both changing: deploy 8
  host_record_set rehearsal e3 '.state = "changing: deploy 8"'; plant_run e3 "changing: deploy 8"
  run d status e3; assert_output --partial "died part-way"; assert_output --partial "turpin rollback e3"; refute_output --partial "--resync"
  # (d) changing: rollback 3, last_request failed
  host_record_set rehearsal e3 '.state = "changing: rollback 3" | .last_request = {request_id: $id, outcome: "failed"}' --arg id "$ID1" 
  plant_run e3 "changing: rollback 3"
  run d status e3; assert_output --partial "turpin rollback e3"; refute_output --partial "is running"; refute_output --partial "died part-way"
  # (e) preparing both, running, no lag
  host_record_set rehearsal e3 '.state = "preparing: 3" | .last_request = {request_id: $id, outcome: "running"}' --arg id "$ID1" 
  plant_run e3 "preparing: 3"
  run d status e3; assert_output --partial "died part-way"; assert_output --partial "a new deploy of e3"; refute_output --partial "--resync"
  # (f) failed: the restore did not complete
  host_record_set rehearsal e3 '.state = "failed: the restore did not complete" | .last_request = {request_id: $id, outcome: "failed"}' --arg id "$ID1" 
  plant_run e3 "failed: the restore did not complete"
  run d status e3; assert_output --partial "turpin rollback e3"
  # (g) finished, in step, running
  host_record_set rehearsal e3 '.state = "finished" | .last_request = {request_id: $id, outcome: "running"}' --arg id "$ID1" 
  plant_run e3 finished
  run d status e3; assert_output --partial "died part-way"; refute_output --partial "--resync"; refute_output --partial "turpin rollback"
}

@test "status_with_a_live_deploy_shows_it_running_and_names_nothing_else (S161, C61)" {
  ship e3; assert_success
  commit_change live; build_ok "$SHA"
  hook_hold migrate
  mkreq_e e3 "$SHA" "$ID3"
  mkfifo "$W/l.in"
  ( env TURPIN_HOST_ROOT="$(hroot e3)" "$TURPIN_HOST" deploy acme e3 < "$W/l.in" > "$W/l.out" 2>&1 & echo $! > "$W/l.pid"; wait ) &
  ( cat "$W/request.json"; exec sleep 600 ) > "$W/l.in" &
  echo $! > "$W/l.holder"
  local i; for i in $(seq 1 300); do [[ -e "$HOOKCTL/migrate.reached" ]] && break; sleep 0.1; done
  printf 'finished\n' > "$(rf e3)/state"          # a lag a live deploy leaves by design
  run d status e3; assert_success
  assert_output --partial "a request is running"
  refute_output --partial "--resync"; refute_output --partial "turpin rollback"
  hook_release migrate
  for i in $(seq 1 300); do kill -0 "$(cat "$W/l.pid")" 2>/dev/null || break; sleep 0.1; done
  kill "$(cat "$W/l.holder")" 2>/dev/null || true
}

@test "a_run_folder_write_that_fails_before_state_json_stops_the_request_and_one_after_it_is_an_error_exit_3 (S162, C50, R96)" {
  ship e3; assert_success
  plant_hook pre-deploy; plant_hook smoke; plant_hook restore-state; plant_hook save-state
  local d; d="$(sf e3)"
  # case A: the stub pre-deploy plants a directory at `state`: step 6's write of state fails as a warning, step 7's before state.json moves
  plant pre-deploy state-dir
  : > "$HOOKLOG"
  ship e3
  assert_failure 70
  assert_output --partial "$(rf e3)"
  assert_equal "$(rec e3 state)" finished
  assert_equal "$(lr e3 outcome)" failed
  never grep -q '^== save-state' "$HOOKLOG"
  # case B: removed; the stub smoke of another deploy plants it: the pivot stands and the error is exit 3
  unplant pre-deploy; rm -rf "$(rf e3)/state"; echo finished > "$(rf e3)/state"
  plant smoke state-dir
  local before_cur; before_cur="$(rec e3 current)"
  ship e3
  assert_failure 3
  assert_output --partial "$(rf e3)"
  assert_output --partial "turpin status e3 --resync"
  [ "$(rec e3 current)" != "$before_cur" ]
  assert_equal "$(rec e3 state)" finished
  cmp "$d/deploys/$(rec e3 current)/turpin.env" "$(rf e3)/current.env"
  assert_equal "$(lr e3 exit)" 3
  assert_equal "$(lr e3 outcome)" finished
  # case C: left in place, a new deploy stops at its step-1 re-sync, and so does --resync
  unplant smoke
  local before; before="$(cat "$d/state.json")"
  commit_change again; build_ok "$SHA"; : > "$HOOKLOG"
  run d deploy e3 "$SHA"
  assert_failure 70; assert_output --partial "$(rf e3)"
  [ ! -s "$HOOKLOG" ]
  assert_equal "$(jq -cS 'del(.last_request)' "$d/state.json")" "$(jq -cS 'del(.last_request)' <<< "$before")"
  run d status e3 --resync; assert_failure 70
  # case D: removed, --resync brings `state` back
  rm -rf "$(rf e3)/state"
  run d status e3 --resync; assert_success
  assert_equal "$(cat "$(rf e3)/state")" finished
}

@test "a_rollbacks_pivot_and_a_restores_end_write_that_fail_are_exit_3_with_the_state_written (S162 F G, C50, R96)" {
  plant_hook restore-state
  ship e3; assert_success; ship e3; assert_success
  # case F: the stub restore-state of a rollback plants the directory: the pivot's write stands
  plant restore-state state-dir
  run d rollback e3
  assert_failure 3
  assert_output --partial "$(rf e3)"; assert_output --partial "the rollback is done, but a step after it failed"
  assert_output --partial "turpin status e3 --resync"      # the controller's message names the rerun
  assert_equal "$(rec e3 state)" restored
  assert_equal "$(lr e3 exit)" 3; assert_equal "$(lr e3 outcome)" finished
  unplant restore-state; rm -rf "$(rf e3)/state"; echo restored > "$(rf e3)/state"
  # case G: state `failed: the restore did not complete` and the rollback that runs the restore again plants the directory
  ship e3; assert_success
  hook_exit migrate 1; hook_exit restore-state "1 1"
  ship e3; assert_failure 1
  assert_equal "$(rec e3 state)" "failed: the restore did not complete"
  hook_clear migrate; hook_clear restore-state
  plant restore-state state-dir
  run d rollback e3
  assert_failure 3
  assert_output --partial "--resync"
  assert_equal "$(rec e3 state)" restored
  assert_equal "$(lr e3 exit)" 3; assert_equal "$(lr e3 outcome)" finished
  [ -d "$(rf e3)/state" ]
}

@test "a_failed_state_write_before_state_json_at_a_rollbacks_step_1_leaves_the_state_as_found (S162 E, C50, R96)" {
  [ "$(id -u)" != 0 ] || skip "root writes into a read-only folder: the case needs a deploy user other than root"
  ship e3; assert_success; ship e3; assert_success
  chmod 0555 "$(rf e3)"
  : > "$HOOKLOG"
  run d rollback e3
  chmod 0755 "$(rf e3)"
  assert_failure 70; assert_output --partial "$(rf e3)"
  assert_equal "$(rec e3 state)" finished
  [ "$(jq -r 'has("rollback_from")' "$(sf e3)/state.json")" = false ]
  assert_equal "$(lr e3 outcome)" failed
  never grep -q '^== restore-state' "$HOOKLOG"
}

# kind_world KIND: the environment (e3 for jobs, e4 for service) with two finished deploys of that workload, in $E
kind_world() {
  workloads
  E=e3
  if [[ "$1" == jobs ]]; then retarget 'workload = "jobs"'; else E=e4; retarget 'workload = "service"' 'join = ["docker-compose.yml"]'; fi
  ship "$E"; assert_success; ship "$E"; assert_success
}
nodrift() {   # ENV: the record is as it was but for last_request
  assert_equal "$(jq -cS 'del(.last_request)' "$(sf "$1")/state.json")" "$2"
}
norm_rec() { jq -cS 'del(.last_request)' "$(sf "$1")/state.json"; }

@test "a_rollbacks_restore_state_exit_1_refuses_and_writes_the_state_back (S157 cases 1 to 7, C57, R93)" {
  local kind
  for kind in jobs service; do
    kind_world "$kind"
    local before; before="$(norm_rec "$E")"
    # case 1
    hook_exit restore-state 1
    run d rollback "$E"
    assert_failure 1
    assert_output --partial "restore-state"
    refute_output --partial "Fallback"
    assert_equal "$(lr "$E" outcome)" refused
    assert_equal "$(norm_rec "$E")" "$before"
    run_folder_ok "$E"
    # case 6: the repeat of case 1 under its request_id is answered with the recorded refusal, nothing run
    local id; id="$(lr "$E" request_id)"
    : > "$HOOKLOG"
    mkrb_e "$E" "$id" true; hcall "$E" rollback
    assert_failure 1
    [ -z "$(hook_calls)" ]
    # case 7: a new deploy rolls forward
    hook_clear restore-state
    ship "$E"; assert_success
    assert_equal "$(rec "$E" state)" finished
    # case 2: a deploy killed in step 6 (preparing), restore-state exit 1: refused with preparing and pending as found
    commit_change killed; build_ok "$SHA"
    STUB_CP=kill run d deploy "$E" "$SHA"; assert_failure
    assert_equal "$(rec "$E" state)" "preparing: 6"
    before="$(norm_rec "$E")"
    hook_exit restore-state 1
    run d rollback "$E"
    assert_failure 1
    assert_equal "$(lr "$E" outcome)" refused
    assert_equal "$(rec "$E" state)" "preparing: 6"
    assert_equal "$(norm_rec "$E")" "$before"
    hook_clear restore-state
    ship "$E"; assert_success
    # case 3 then case 5: exit 2 leaves changing: rollback 2; the run again from its second step with exit 1 is refused
    before="$(norm_rec "$E")"
    hook_exit restore-state 2
    run d rollback "$E"
    assert_failure 1
    assert_equal "$(lr "$E" outcome)" failed
    assert_equal "$(rec "$E" state)" "changing: rollback 2"
    assert_equal "$(rec "$E" current)" "$(jq -r .current <<< "$before")"
    hook_exit restore-state 1
    run d rollback "$E"
    assert_failure 1
    assert_equal "$(lr "$E" outcome)" refused
    assert_equal "$(rec "$E" state)" finished
    assert_equal "$(norm_rec "$E")" "$before"                    # `changing` and `rollback_from` are gone
    hook_clear restore-state
  done
}

@test "a_failed_restore_of_a_deploy_ends_failed_and_refuses_a_new_deploy_and_a_rollback_failing_at_step_3_resumes_there (S157 cases 4 and 8, C57, R93)" {
  local kind
  for kind in jobs service; do
    kind_world "$kind"
    # case 4: a deploy fails at migrate and its restore's restore-state exits 1: a failure, not a refusal
    hook_exit migrate 1; hook_exit restore-state "1 1"
    ship "$E"; assert_failure 1
    assert_equal "$(lr "$E" outcome)" failed
    assert_equal "$(rec "$E" state)" "failed: the restore did not complete"
    hook_clear migrate; hook_clear restore-state
    commit_change next; build_ok "$SHA"
    run d deploy "$E" "$SHA"; assert_failure 1; assert_output --partial "turpin rollback ENV"
    run d rollback "$E"; assert_success
    assert_equal "$(rec "$E" state)" restored
    # case 8: a rollback failing at step 3 (a host file's install) is run again; restore-state is not called again
    ship "$E"; assert_success; ship "$E"; assert_success
    local cur; cur="$(rec "$E" current)"
    mv "$(hroot "$E")/etc/turpin/acme/host_files.allow" "$W/allow.keep"
    : > "$HOOKLOG"
    run d rollback "$E"; assert_failure
    assert_equal "$(rec "$E" state)" "changing: rollback 3"
    mv "$W/allow.keep" "$(hroot "$E")/etc/turpin/acme/host_files.allow"
    hook_exit restore-state 1                                   # would refuse, were it called
    : > "$HOOKLOG"
    run d rollback "$E"; assert_success
    [ -z "$(hook_calls)" ]
    assert_equal "$(rec "$E" state)" restored
    [ "$(rec "$E" current)" != "$cur" ]
    run_folder_ok "$E"
    hook_clear restore-state
  done
}

@test "a_rollback_killed_during_restore_state_is_refused_before_the_copy_and_fails_after_it_began (S157 cases 9 and 10, C57, R93)" {
  local kind
  for kind in jobs service; do
    kind_world "$kind"
    # case 9: killed before the stub copied anything, then run again with the stub exiting 1: refused
    hook_exit restore-state kill
    run d rollback "$E"; assert_failure
    hook_clear restore-state
    assert_equal "$(rec "$E" state)" "changing: rollback 2"
    hook_exit restore-state 1
    run d rollback "$E"
    assert_failure 1
    assert_equal "$(lr "$E" outcome)" refused
    assert_equal "$(rec "$E" state)" finished
    hook_clear restore-state
  done
  # case 10: killed after the stub began its copy (a marker), run again: the stub finds the marker and exits 2
  cat > "$W/work/turpin/hooks/restore-state" <<'EOF'
#!/usr/bin/env bash
echo "== restore-state $*" >> "${HOOKLOG:-/dev/null}"
m="${HOOKCTL}/copy-begun"
if [[ -e "$m" ]]; then exit 2; fi
if [[ -e "${HOOKCTL}/begin-and-die" ]]; then : > "$m"; kill -9 "$PPID"; sleep 1; exit 137; fi
exit 0
EOF
  chmod +x "$W/work/turpin/hooks/restore-state"
  for kind in jobs service; do
    rm -f "$HOOKCTL/copy-begun"
    kind_world "$kind"
    : > "$HOOKCTL/begin-and-die"
    run d rollback "$E"; assert_failure
    rm -f "$HOOKCTL/begin-and-die"
    assert_equal "$(rec "$E" state)" "changing: rollback 2"
    local cur; cur="$(rec "$E" current)"
    run d rollback "$E"
    assert_failure 1
    assert_equal "$(lr "$E" outcome)" failed
    assert_equal "$(rec "$E" state)" "changing: rollback 2"
    assert_equal "$(rec "$E" current)" "$cur"
    commit_change next; build_ok "$SHA"
    run d deploy "$E" "$SHA"; assert_failure 1; assert_output --partial "turpin rollback ENV"
  done
}

@test "a_write_back_and_an_outcome_that_both_fail_leave_changing_rollback_2_and_running_and_exit_70_and_a_rerun_tries_again (S157 case 11, C57, R93)" {
  [ "$(id -u)" != 0 ] || skip "root writes into a read-only folder: the case needs a deploy user other than root"
  cat > "$W/work/turpin/hooks/restore-state" <<'EOF'
#!/usr/bin/env bash
echo "== restore-state $*" >> "${HOOKLOG:-/dev/null}"
if [[ -e "${HOOKCTL}/lock-folder" ]]; then chmod 0555 "$TURPIN_STATE"; fi
exit 1
EOF
  chmod +x "$W/work/turpin/hooks/restore-state"
  local kind
  for kind in jobs service; do
    kind_world "$kind"
    : > "$HOOKCTL/lock-folder"
    run d rollback "$E"
    chmod 0700 "$(sf "$E")"
    assert_failure 70
    assert_output --partial "$(sf "$E")"
    assert_equal "$(lr "$E" outcome)" running
    assert_equal "$(rec "$E" state)" "changing: rollback 2"
    rm -f "$HOOKCTL/lock-folder"
    run d rollback "$E"
    assert_failure 1
    assert_equal "$(lr "$E" outcome)" refused
  done
}

@test "the_run_folder_is_made_by_host_install_and_env_create_and_removed_by_env_destroy (S159, C58, C50, R82, R94, R96)" {
  ship e3; assert_success
  # an ephemeral environment made before the change, and a host with none of the run folders
  mkdir -p "$W/payload"; cp -a "$W/work/turpin/hooks" "$W/payload/hooks"
  mkdir -p "$(hroot e3)/var/lib/turpin/acme/e7"; : > "$(hroot e3)/var/lib/turpin/acme/e7/.env"
  rm -rf "$(hroot e3)/var/lib/turpin-run"
  host_install e3
  local root="$(hroot e3)/var/lib/turpin-run"
  assert_equal "$(stat -c %a "$root")" 755
  assert_equal "$(stat -c '%a %u' "$root/acme")" "755 $(id -u)"
  run_folder_ok e3
  local e
  for e in e4 e5 e7; do
    assert_equal "$(cat "$root/acme/$e/state")" none
    [ ! -e "$root/acme/$e/current.env" ]
    assert_equal "$(stat -c %a "$root/acme/$e")" 755
  done
  # the second host-install changes no file of an existing folder
  local before; before="$(find "$root" -type f -printf '%p %i %T@\n' | sort)"
  host_install e3
  assert_equal "$(find "$root" -type f -printf '%p %i %T@\n' | sort)" "$before"
  # env create makes its own folder, with state none and no root-ops call
  export TURPIN_PROFILE="$W/work/app-profile.toml" TURPIN_PAYLOAD="$W/payload"
  run bash -c "printf 's\n' | '$TURPIN' env create e8"; assert_success
  assert_equal "$(cat "$W/hosts/local/var/lib/turpin-run/acme/e8/state")" none
  # a deploy, a failing deploy and a rollback in the first: the run folder follows each
  ship e3; assert_success; run_folder_ok e3
  hook_exit migrate 1
  ship e3; assert_failure 1; run_folder_ok e3
  hook_clear migrate
  run d rollback e3; assert_success; run_folder_ok e3
  # destroy removes the folder of the fourth and touches no other
  before="$(find "$root" -type f -printf '%p %i %T@\n' | sort)"
  run "$TURPIN" env destroy e8; assert_success
  [ ! -e "$W/hosts/local/var/lib/turpin-run/acme/e8" ]
  assert_equal "$(find "$root" -type f -printf '%p %i %T@\n' | sort)" "$before"
}

@test "host_install_fills_a_new_run_folder_from_state_json_and_the_current_deploy (S159, C58, R82, R94)" {
  ship e3; assert_success; ship e4; assert_success
  local before after
  # e4's run folder lags its record by a planted write, and e4's lock is held by a request in progress
  echo "changing: deploy 9" > "$(rf e4)/state"
  before="$(find "$(rf e4)" -type f -printf '%p %i %T@ %s\n' | sort; cat "$(rf e4)/state")"
  # e3 (deployed) has no run folder; e5 (a profile environment) has neither a run folder nor a state folder
  rm -rf "$(rf e3)" "$(rf e5)" "$(sf e5)"
  lock_hold rehearsal e4
  host_install e3
  lock_release
  # an existing folder's files are left alone, a lagging one included
  after="$(find "$(rf e4)" -type f -printf '%p %i %T@ %s\n' | sort; cat "$(rf e4)/state")"
  assert_equal "$after" "$before"
  # the deployed environment's folder is filled from its record and its current deploy
  run_folder_ok e3
  assert_equal "$(cat "$(rf e3)/state")" finished
  # the profile environment with no state folder gets a run folder reading none, and no state folder is made
  [ ! -e "$(sf e5)" ]
  assert_equal "$(cat "$(rf e5)/state")" none
  [ ! -e "$(rf e5)/current.env" ]
  assert_equal "$(stat -c %a "$(rf e5)")" 755
  # a state folder that has its `.env` and no run folder (an ephemeral environment) is given one, with no lock taken
  mkdir -p "$(sf e7)"; : > "$(sf e7)/.env"
  lock_hold rehearsal e7
  host_install e3
  lock_release
  assert_equal "$(cat "$(rf e7)/state")" none
  # a state folder without its `.env` is not an environment's, and is not in the profile: nothing is made for it
  mkdir -p "$(hroot e3)/var/lib/turpin/acme/e9"
  host_install e3
  [ ! -e "$(hroot e3)/var/lib/turpin-run/acme/e9" ]
}

# rec_of PID: what `process.PID` holds for a live process: the boot ID and the start time
rec_of() {
  local stat f; stat="$(cat "/proc/$1/stat")"; stat="${stat##*) }"; read -ra f <<< "$stat"
  printf '%s %s' "$(cat /proc/sys/kernel/random/boot_id)" "${f[19]}"
}
per_pid_files() { ls -A "$(sf "$1")" | grep -E '^(process|note|request|interrupted|payload|holder)\.' || true; }

@test "a_process_id_is_live_only_where_its_process_file_exists_and_its_boot_id_and_start_time_match (S164 a b, C62, R97)" {
  ship e3; assert_success
  local d; d="$(sf e3)"
  sleep 600 & local x=$!
  local boot; boot="$(cat /proc/sys/kernel/random/boot_id)"
  # (a) a start time that differs
  : > "$d/holder.$x"; printf '%s 1\n' "$boot" > "$d/process.$x"
  host_record_set rehearsal e3 '.last_request = {request_id: $id, outcome: "running"}' --arg id "$ID1"
  run d status e3; assert_success; assert_output --partial "died part-way"; refute_output --partial "a request is running"
  ship e3; assert_success
  [ ! -e "$d/holder.$x" ]; [ ! -e "$d/process.$x" ]
  # (b) the start time matches and only the boot ID differs (a reboot)
  local start; start="$(rec_of "$x" | cut -d' ' -f2)"
  : > "$d/holder.$x"; printf 'another-boot %s\n' "$start" > "$d/process.$x"
  host_record_set rehearsal e3 '.last_request = {request_id: $id, outcome: "running"}' --arg id "$ID2"
  run d status e3; assert_success; assert_output --partial "died part-way"
  ship e3; assert_success
  [ ! -e "$d/holder.$x" ]; [ ! -e "$d/process.$x" ]
  kill "$x" 2>/dev/null || true
}

@test "only_a_deploy_or_rollback_holding_the_lock_and_running_writes_a_holder_file_and_removes_it_on_exit (S164 c d e g, C62, R97)" {
  ship e3; assert_success; ship e3; assert_success
  local d; d="$(sf e3)"
  # (e) none left after an ordinary deploy and rollback
  [ -z "$(per_pid_files e3)" ]
  run d rollback e3; assert_success; [ -z "$(per_pid_files e3)" ]
  # (d) a check holds the lock and writes no holder
  commit_change chk; build_ok "$SHA"
  hook_hold pre-deploy
  ( cd "$W/work" && "$TURPIN" deploy e3 "$SHA" --check > "$W/chk.out" 2>&1 ) &
  local i; for i in $(seq 1 300); do [[ -e "$HOOKCTL/pre-deploy.reached" ]] && break; sleep 0.1; done
  [ -e "$HOOKCTL/pre-deploy.reached" ]
  [ "$(ls "$d" | grep -c '^holder\.')" = 0 ]
  ls "$d" | grep -q '^process\.'
  hook_release pre-deploy; wait
  hook_clear pre-deploy
  # a repeat refused as recorded running writes none; one answered from the record writes none
  mkreq_e e3 "$SHA" "$ID1"
  host_record_set rehearsal e3 '.last_request = {request_id: $id, outcome: "running"}' --arg id "$ID1"
  mkreq_e e3 "$SHA" "$ID1" true; hcall e3 deploy; assert_failure
  [ -z "$(per_pid_files e3)" ]
  host_record_set rehearsal e3 '.last_request = {request_id: $id, outcome: "finished", exit: 0, gates: [], result: {outcome: "ok", message: "x"}}' --arg id "$ID1"
  hcall e3 deploy; assert_success
  [ -z "$(per_pid_files e3)" ]
  # (c) a live deploy's own holder: status shows it running
  hook_hold migrate
  mkreq_e e3 "$SHA" "$ID3"
  mkfifo "$W/l.in"
  ( env TURPIN_HOST_ROOT="$(hroot e3)" "$TURPIN_HOST" deploy acme e3 < "$W/l.in" > "$W/l.out" 2>&1 & echo $! > "$W/l.pid"; wait ) &
  ( cat "$W/request.json"; exec sleep 600 ) > "$W/l.in" &
  echo $! > "$W/l.holder"
  for i in $(seq 1 300); do [[ -e "$HOOKCTL/migrate.reached" ]] && break; sleep 0.1; done
  ls "$d" | grep -q '^holder\.'
  run d status e3; assert_output --partial "a request is running"
  hook_release migrate
  for i in $(seq 1 300); do kill -0 "$(cat "$W/l.pid")" 2>/dev/null || break; sleep 0.1; done
  kill "$(cat "$W/l.holder")" 2>/dev/null || true
  # (g) a rollback on a host with no state.json refuses, naming the fallback, and leaves none of the files
  mkrb_e e5 "$ID2"
  [ ! -e "$(sf e5)/state.json" ]
  hcall e5 rollback
  assert_failure 1; assert_output --partial "Fallback"
  [ ! -e "$(sf e5)/state.json" ]
  [ -z "$(per_pid_files e5)" ]
}

@test "cleanup_removes_the_files_of_each_dead_process_id_so_a_waiters_interrupt_survives (S164 f, C62, R97)" {
  ship e3; assert_success
  local d; d="$(sf e3)"
  sleep 600 & local live=$!
  printf '%s\n' "$(rec_of "$live")" > "$d/process.$live"; : > "$d/interrupted.$live"
  # a second set under a process ID whose process.PID is dead, and a third under one with none
  local dead=999991 none=999992
  : > "$d/interrupted.$dead"; mkdir "$d/payload.$dead"; : > "$d/note.$dead"; printf 'x 1\n' > "$d/process.$dead"
  : > "$d/interrupted.$none"; mkdir "$d/payload.$none"; : > "$d/note.$none"
  ship e3; assert_success
  [ -e "$d/interrupted.$live" ]; [ -e "$d/process.$live" ]
  local k; for k in interrupted payload note process; do [ ! -e "$d/$k.$dead" ]; [ ! -e "$d/$k.$none" ]; done
  kill "$live" 2>/dev/null || true
}

@test "a_cleanup_leaves_a_dead_process_ids_files_that_are_newer_than_it_and_removes_the_temporary_files_and_marks_it_finds (S164 i, C62, R97)" {
  ship e3; assert_success
  local d; d="$(sf e3)"
  # a request that began after the cleanup did writes under a process ID whose old record is stale: its files, dated
  # ahead of the cleanup, are never judged by that record
  local fresh=999993 old=999994
  printf 'x 1\n' > "$d/process.$fresh"; : > "$d/note.$fresh"; : > "$d/.process-new.$fresh.abcdef"
  touch -d '+1 hour' "$d/process.$fresh" "$d/note.$fresh" "$d/.process-new.$fresh.abcdef"
  # a dead request's leftovers: a half-written record, and the mark of a cleanup that was killed
  printf 'x 1\n' > "$d/process.$old"; : > "$d/.process-new.$old.abcdef"; : > "$d/.cleanup.abcdef"
  ship e3; assert_success
  [ -e "$d/process.$fresh" ]; [ -e "$d/note.$fresh" ]; [ -e "$d/.process-new.$fresh.abcdef" ]
  [ ! -e "$d/process.$old" ]; [ ! -e "$d/.process-new.$old.abcdef" ]
  [ ! -e "$d/.cleanup.abcdef" ]
  [ -z "$(ls -A "$d" | grep '^\.cleanup\.' || true)" ]
  # the file a request writes its record to before the rename is not one that cleanup removes under a process ID
  run bash -c '. "$1/lib/common.sh"; mv() { shopt -s nullglob; local m=("$D/process.$$".*); echo "matching ${#m[@]}"; command mv "$@"; }; D="$2"; proc_write "$2"' _ "$(dirname "$TURPIN_HOST")" "$d"
  assert_success; assert_output "matching 0"
  # a temporary record alone (a kill inside proc_write leaves no `process.PID` beside it) is found and removed
  local lone=999995
  : > "$d/.process-new.$lone.abcdef"
  ship e3; assert_success
  [ ! -e "$d/.process-new.$lone.abcdef" ]
  # a file from the cleanup mark's own clock tick counts as new, whatever the file
  : > "$d/.mark"; : > "$d/note.$lone"; touch -r "$d/.mark" "$d/note.$lone"
  run bash -c '. "$1/lib/common.sh"; proc_fresh "$2" "$3" "$2/.mark"' _ "$(dirname "$TURPIN_HOST")" "$d" "$lone"
  assert_success
  touch -d '-1 hour' "$d/note.$lone"
  run bash -c '. "$1/lib/common.sh"; proc_fresh "$2" "$3" "$2/.mark"' _ "$(dirname "$TURPIN_HOST")" "$d" "$lone"
  assert_failure
  # a temporary record a request began after the mark is not removed, though the cleanup judged its process ID dead
  : > "$d/.process-new.$lone.new"; touch -d '+1 hour' "$d/.process-new.$lone.new"
  : > "$d/.process-new.$lone.old"; touch -d '-1 hour' "$d/.process-new.$lone.old"
  run bash -c '. "$1/lib/common.sh"; proc_rm_old_temps "$2" "$3" "$2/.mark"' _ "$(dirname "$TURPIN_HOST")" "$d" "$lone"
  assert_success
  [ -e "$d/.process-new.$lone.new" ]; [ ! -e "$d/.process-new.$lone.old" ]
  rm -f "$d/.mark" "$d/note.$lone" "$d/.process-new.$lone.new"
  # proc_clear takes a request's own temporary record away with the rest of its files
  : > "$d/.process-new.$lone.xyz"; : > "$d/note.$lone"
  run bash -c '. "$1/lib/common.sh"; proc_clear "$2" "$3"' _ "$(dirname "$TURPIN_HOST")" "$d" "$lone"
  assert_success
  [ ! -e "$d/.process-new.$lone.xyz" ]; [ ! -e "$d/note.$lone" ]
}

@test "a_request_whose_process_files_were_removed_by_a_cleanup_that_judged_a_stale_record_dead_writes_them_again (S164 h, C62, R97)" {
  ship e3; assert_success
  local d; d="$(sf e3)"
  commit_change race; build_ok "$SHA"
  mkreq_e e3 "$SHA" "$ID1"
  # a deploy holds the lock; a second request waits for it, its process ID known ahead because a wrapper execs turpin-host
  hook_hold migrate
  mkfifo "$W/a.in"
  ( env TURPIN_HOST_ROOT="$(hroot e3)" "$TURPIN_HOST" deploy acme e3 < "$W/a.in" > "$W/a.out" 2>&1 & echo $! > "$W/a.pid"; wait ) &
  ( cat "$W/request.json"; exec sleep 600 ) > "$W/a.in" &
  echo $! > "$W/a.holder"
  local i; for i in $(seq 1 300); do [[ -e "$HOOKCTL/migrate.reached" ]] && break; sleep 0.1; done
  # the waiter: planted files under its process ID, before it starts (h), are removed as it starts
  mkreq_e e3 "$SHA" "$ID2" ; jq -c '.lock_wait = 5' "$W/request.json" > "$W/request.b.json"
  rm -f "$W/go"
  cat > "$W/wrap" <<EOF
#!/usr/bin/env bash
echo \$\$ > "$W/b.pid"
while [ ! -e "$W/go" ]; do sleep 0.05; done
exec env TURPIN_HOST_ROOT="$(hroot e3)" TURPIN_WAIT_UNIT=1 "$TURPIN_HOST" deploy acme e3
EOF
  chmod +x "$W/wrap"
  mkfifo "$W/b.in"
  ( "$W/wrap" < "$W/b.in" > "$W/b.out" 2>&1; echo $? > "$W/b.status" ) &
  ( cat "$W/request.b.json"; exec sleep 600 ) > "$W/b.in" &
  echo $! > "$W/b.holder"
  for i in $(seq 1 100); do [[ -s "$W/b.pid" ]] && break; sleep 0.05; done
  local p; p="$(cat "$W/b.pid")"
  : > "$d/holder.$p"; mkdir "$d/payload.$p"
  : > "$W/go"
  for i in $(seq 1 100); do [[ -e "$d/process.$p" ]] && break; sleep 0.05; done
  [ ! -e "$d/holder.$p" ]; [ ! -d "$d/payload.$p" ]              # both gone while it waits for the lock
  run d status e3; assert_success
  assert_output --partial "last request: $ID1 running"      # the deploy holding the lock is the one running ...
  refute_output --partial "$ID2"                            # ... and the waiting request is not shown as running
  # the cleanup that judged the waiter's own record stale: its record is overwritten with a dead one and its request file removed
  printf 'x 1\n' > "$d/process.$p"; rm -f "$d/request.$p" "$d/note.$p"
  hook_release migrate
  for i in $(seq 1 600); do [[ -f "$W/b.status" ]] && break; sleep 0.1; done
  assert_equal "$(cat "$W/b.status")" 0
  assert_equal "$(rec e3 state)" finished
  kill "$(cat "$W/a.holder")" "$(cat "$W/b.holder")" 2>/dev/null || true
}

@test "a_waiter_whose_dropped_input_was_recorded_in_a_file_a_cleanup_removed_still_stops_when_it_gets_the_lock (S164 h, C62, R97)" {
  ship e3; assert_success
  local d; d="$(sf e3)"
  commit_change race; build_ok "$SHA"
  mkreq_e e3 "$SHA" "$ID1"
  # a deploy holds the lock; a second request waits for it, its process ID known ahead because a wrapper execs turpin-host
  hook_hold migrate
  mkfifo "$W/a.in"
  ( env TURPIN_HOST_ROOT="$(hroot e3)" "$TURPIN_HOST" deploy acme e3 < "$W/a.in" > "$W/a.out" 2>&1 & echo $! > "$W/a.pid"; wait ) &
  ( cat "$W/request.json"; exec sleep 600 ) > "$W/a.in" &
  echo $! > "$W/a.holder"
  local i; for i in $(seq 1 300); do [[ -e "$HOOKCTL/migrate.reached" ]] && break; sleep 0.1; done
  # the waiter: planted files under its process ID, before it starts (h), are removed as it starts
  mkreq_e e3 "$SHA" "$ID2" ; jq -c '.lock_wait = 5' "$W/request.json" > "$W/request.b.json"
  rm -f "$W/go"
  cat > "$W/wrap" <<EOF
#!/usr/bin/env bash
echo \$\$ > "$W/b.pid"
while [ ! -e "$W/go" ]; do sleep 0.05; done
exec env TURPIN_HOST_ROOT="$(hroot e3)" TURPIN_WAIT_UNIT=1 "$TURPIN_HOST" deploy acme e3
EOF
  chmod +x "$W/wrap"
  mkfifo "$W/b.in"
  ( "$W/wrap" < "$W/b.in" > "$W/b.out" 2>&1; echo $? > "$W/b.status" ) &
  ( cat "$W/request.b.json"; exec sleep 600 ) > "$W/b.in" &
  echo $! > "$W/b.holder"
  for i in $(seq 1 100); do [[ -s "$W/b.pid" ]] && break; sleep 0.05; done
  local p; p="$(cat "$W/b.pid")"
  : > "$d/holder.$p"; mkdir "$d/payload.$p"
  : > "$W/go"
  for i in $(seq 1 100); do [[ -e "$d/process.$p" ]] && break; sleep 0.05; done
  [ ! -e "$d/holder.$p" ]; [ ! -d "$d/payload.$p" ]              # both gone while it waits for the lock
  run d status e3; assert_success
  assert_output --partial "last request: $ID1 running"      # the deploy holding the lock is the one running ...
  refute_output --partial "$ID2"                            # ... and the waiting request is not shown as running
  # its input ends while it waits, and a cleanup that judged its record stale removes the file that recorded it
  kill -STOP "$p"
  kill "$(cat "$W/b.holder")" 2>/dev/null || true
  for i in $(seq 1 100); do [[ -e "$d/interrupted.$p" ]] && break; sleep 0.05; done
  [ -e "$d/interrupted.$p" ]
  printf 'x 1\n' > "$d/process.$p"; rm -f "$d/request.$p" "$d/note.$p" "$d/interrupted.$p"
  kill -CONT "$p"
  hook_release migrate
  for i in $(seq 1 600); do grep -q '^@result' "$W/b.out" 2>/dev/null && break; sleep 0.1; done
  grep -q "interrupted before" "$W/b.out"                    # it stopped at its first look: its deploy was not run
  for i in $(seq 1 100); do [[ "$(rec e3 state)" == finished ]] && break; sleep 0.1; done
  assert_equal "$(rec e3 current)" 2                        # only the first deploy ran
  kill "$(cat "$W/a.holder")" "$(cat "$W/b.holder")" 2>/dev/null || true
}
