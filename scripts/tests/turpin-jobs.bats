#!/usr/bin/env bats

# A jobs application (`workload = "jobs"`): what a deploy, a rollback and a restore do when no container is to run
# (delphside/programme#117's G10, test-design.md S131 to S138, S147 to S150 and S152), on the `acme-jobs` world of
# turpin_jobs_world.bash. Outcomes O30 and O31 are checked by `jobs_ok` and `run_folder_ok`.

setup() {
  bats_load_library bats-support
  bats_load_library bats-assert
  load turpin_world
  load turpin_jobs_world
  world_new
  jobs_world
}

# a new build, deployed to ENV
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
    assert_regex "$(cat "$(rf "$e")/current.env")" '^TURPIN_IMAGE_SERVER=.*sha256:[0-9a-f]{64}$'
  else
    [ ! -e "$(rf "$e")/current.env" ]
  fi
  assert_equal "$(cat "$(rf "$e")/state")" "$(rec "$e" state)"
  [ "$(stat -c %a "$(rf "$e")/state")" = 644 ]
  assert_equal "$(stat -c %a "$(sf "$e")")" 700
  for f in "$(rf "$e")"/.*.??????; do [ ! -e "$f" ]; done
}

# O30: a jobs deploy ended finished, with no Compose call
jobs_ok() {   # ENV
  assert_equal "$(rec "$1" state)" finished
  assert_equal "$(jq -r .workload "$(sf "$1")/deploys/$(rec "$1" current)/meta.json")" jobs
  [ ! -e "$(sf "$1")/deploys/$(rec "$1" current)/running" ]
  [ ! -e "$(sf "$1")/deploys/$(rec "$1" current)/compose-up" ]
  ! grep -q "project=acme-$1\$" "$(hroot "$1")/.docker/compose.log" 2>/dev/null
  run_folder_ok "$1"
}

@test "an_absent_or_service_workload_is_a_service_and_jobs_runs_no_compose_and_a_malformed_one_exits_2 (S131, C47)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  retarget '' 'join = ["docker-compose.yml"]'
  ship e3; assert_success
  assert_equal "$(jq -r .workload "$(sf e3)/deploys/1/meta.json")" service
  assert_equal "$(grep -c '^compose up project=acme-e3' "$(hroot e3)/.docker/compose.log")" 1
  retarget 'workload = "service"' 'join = ["docker-compose.yml"]'
  ship e3; assert_success
  assert_equal "$(grep -c '^compose up project=acme-e3' "$(hroot e3)/.docker/compose.log")" 2
  retarget 'workload = "jobs"'
  ship e4; assert_success; jobs_ok e4
  commit_change "bad"; build_ok "$SHA"
  local built="$SHA" bad
  for bad in 'workload = "job"' 'workload = ""' 'workload = 5'; do
    retarget "$bad"
    local before; before="$(runs)"
    run d deploy e4 "$built"
    assert_failure 2
    assert_output --partial "turpin.workload"
    assert_equal "$(runs)" "$before"
  done
  retarget 'workload = "jobs"'
  run d deploy e4 "$built"; assert_success; jobs_ok e4
}

@test "three_jobs_deploys_in_a_row_keep_exactly_current_and_previous_images_present (S132, C47, R14)" {
  local n shas=()
  for n in 1 2 3; do
    ship e3; assert_success; jobs_ok e3
    shas+=("$SHA")
    assert_equal "$(rec e3 current)" "$n"
  done
  assert_equal "$(rec e3 previous)" 2
  local d1 d2 d3
  d1="$(cand "${shas[0]}-server")"; d2="$(cand "${shas[1]}-server")"; d3="$(cand "${shas[2]}-server")"
  [ ! -e "$(hroot e3)/.docker/images/${d1#sha256:}.json" ]
  [ -e "$(hroot e3)/.docker/images/${d2#sha256:}.json" ]
  [ -e "$(hroot e3)/.docker/images/${d3#sha256:}.json" ]
  grep -q "@$d3\$" "$(rf e3)/current.env"
  run d status e3; assert_success
  assert_output --partial "workload: jobs"
  assert_output --partial "images on the host: the current digests"
}

@test "a_jobs_profile_with_a_join_copies_the_files_and_with_none_deploys_too (S133, R79)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"; mkdir -p "$W/work/ops"; printf 'x=1\n' > "$W/work/ops/jobs.conf"
  retarget 'workload = "jobs"' 'join = ["docker-compose.yml", "ops/jobs.conf"]'
  ship e3; assert_success; jobs_ok e3
  cmp "$(sf e3)/deploys/1/docker-compose.yml" "$W/work/docker-compose.yml"
  cmp "$(sf e3)/deploys/1/ops/jobs.conf" "$W/work/ops/jobs.conf"
  retarget 'workload = "jobs"'
  ship e3; assert_success; jobs_ok e3
  assert_equal "$(rec e3 current)" 2
}

@test "every_hook_of_a_jobs_deploy_and_a_restore_is_given_the_environment_of_a_service_one (S134, R80, R64)" {
  ship e3; assert_success; ship e3; assert_success
  : > "$HOOKLOG"
  hook_exit migrate 1
  ship e3; assert_failure
  local h
  for h in save-state migrate; do hook_log_for "$h" | grep -q "^TURPIN_DEPLOY=3$" || { echo "$h not given TURPIN_DEPLOY=3" >&3; false; }; done
  hook_log_for save-state | grep -q "^TURPIN_CURRENT=2$"
  hook_log_for restore-state | grep -q "^TURPIN_DEPLOY=3$"
  local env
  for h in save-state migrate smoke restore-state; do
    env="$(hook_log_for "$h")"; [[ -n "$env" || "$h" == smoke ]] || { echo "$h did not run" >&3; false; }
    [[ -z "$env" ]] && continue
    grep -q '^TURPIN_DEPLOY=' <<< "$env"; grep -q '^TURPIN_DEPLOY_DIR=' <<< "$env"; grep -q '^TURPIN_IMAGE_SERVER=' <<< "$env"
    ! grep -q '^TURPIN_COMPOSE=' <<< "$env"
  done
  hook_clear migrate
  : > "$HOOKLOG"
  run d rollback e3; assert_success
  hook_log_for restore-state | grep -q "^TURPIN_DEPLOY=2$"
  ! hook_log_for restore-state | grep -q '^TURPIN_COMPOSE='
  hook_log_for restore-state | grep -q '^TURPIN_IMAGE_SERVER='
  ! hook_log_for pre-deploy | grep -qE '^TURPIN_(DEPLOY|DEPLOY_DIR|IMAGE_SERVER)='; true
}

@test "a_jobs_deploy_whose_image_is_gone_after_migrate_is_refused_at_the_exact_bytes_gate_and_restored (S135, C49)" {
  ship e3; assert_success
  local before; before="$(cat "$(rf e3)/current.env")"
  cat > "$W/work/turpin/hooks/migrate" <<'EOF'
#!/usr/bin/env bash
echo "== migrate $*" >> "${HOOKLOG:-/dev/null}"
[[ -e "${HOOKCTL}/rm-image" ]] || exit 0
for f in "$TURPIN_STATE"/../../../../.docker/images/*.json; do :; done
docker image rm "$(sed 's/^[^=]*=//' "$TURPIN_STATE/deploys/$TURPIN_DEPLOY/turpin.env")" >/dev/null
EOF
  chmod +x "$W/work/turpin/hooks/migrate"
  : > "$HOOKCTL/rm-image"
  ship e3
  assert_failure 1
  assert_output --partial "exact"
  assert_equal "$(rec e3 state)" restored
  assert_equal "$(cat "$(rf e3)/current.env")" "$before"
  run_folder_ok e3
  [ ! -e "$(sf e3)/deploys/2/running" ]
  assert_equal "$(grep -c '^docker compose' "$(hroot e3)/.docker/log" || true)" 0
  rm -f "$HOOKCTL/rm-image"
  ship e3; assert_success; jobs_ok e3
}

@test "a_jobs_deploy_to_preview_under_local_checks_the_loaded_image_and_refuses_another_sha (S136, C49)" {
  commit_change one; build_ok "$SHA" >/dev/null; run d build "$SHA" --local; assert_success
  run d deploy preview "$SHA"; assert_success; jobs_ok preview
  local before; before="$(runs)"
  commit_change two; run d build "$SHA" --local; assert_success
  local f; f="$(ls -t "$W"/hosts/local/.docker/local/*.json | head -1)"
  jq -c '.Config.Labels["org.opencontainers.image.revision"] = "0000000000000000000000000000000000000000"' "$f" > "$f.new" && mv "$f.new" "$f"
  before="$(runs)"
  run d deploy preview "$SHA"
  assert_failure
  assert_equal "$(runs)" "$before"
  jq -c '.Config.Labels["org.opencontainers.image.revision"] = "'"$SHA"'"' "$f" > "$f.new" && mv "$f.new" "$f"
  run d deploy preview "$SHA"; assert_success; jobs_ok preview
}

@test "a_first_jobs_deploy_that_fails_restores_with_no_container_touched_and_names_the_fallback (S137, R79, R83, R68)" {
  mkdir -p "$(hroot e3)/opt/acme/e3"; printf 'hand\n' > "$(hroot e3)/opt/acme/e3/run-e3.sh"
  mkdir -p "$(hroot e3)/.docker/compose"; printf 'other@sha256:0\n' > "$(hroot e3)/.docker/compose/other.TURPIN_IMAGE_X"
  local at
  for at in migrate smoke; do
    hook_exit "$at" 1; : > "$HOOKLOG"
    ship e3
    assert_failure 1
    assert_output --partial "stop the jobs, restore the snapshot, run the old script"
    assert_equal "$(rec e3 state)" "failed, no previous deploy"
    hook_log_for restore-state | grep -q .
    [ ! -e "$(rf e3)/current.env" ]
    ! grep -qE '^docker (compose|start|stop)' "$(hroot e3)/.docker/log"
    [ -e "$(hroot e3)/.docker/compose/other.TURPIN_IMAGE_X" ]
    assert_equal "$(cat "$(hroot e3)/opt/acme/e3/run-e3.sh")" hand
    hook_clear "$at"
    rm -f "$(sf e3)/state.json"; rm -rf "$(sf e3)/deploys"; : > "$(rf e3)/state"; echo none > "$(rf e3)/state"
  done
  ship e3; assert_success; jobs_ok e3
}

@test "turpin_host_compose_refuses_a_jobs_current_and_runs_a_service_one (S147, C55, R78, R85)" {
  ship e3; assert_success
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' compose acme e3 ps"
  assert_failure 1
  assert_output --partial "jobs"
  ! grep -q '^docker compose' "$(hroot e3)/.docker/log"
  run bash -c "exec 9>>'$(sf e3)/lock'; flock -n 9"; assert_success     # the lock is released
  # current is a service deploy while the working tree says jobs: runs as current's
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  retarget '' 'join = ["docker-compose.yml"]'
  ship e4; assert_success
  retarget 'workload = "jobs"'
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e4)' '$TURPIN_HOST' compose acme e4 ps"
  assert_success
  grep -q '^docker compose' "$(hroot e4)/.docker/log"
  # no current
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e5)' '$TURPIN_HOST' compose acme e5 ps"
  assert_failure
}

@test "status_names_the_workload_and_reports_a_removed_image_as_a_difference (S148, C56, R86)" {
  ship e3; assert_success
  run d status e3; assert_success
  assert_output --partial "workload: jobs"
  assert_output --partial "images on the host: the current digests"
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' status acme e3 --json"
  assert_success
  assert_equal "$(jq -r .metadata.workload <<< "$output")" jobs
  rm -f "$(hroot e3)"/.docker/images/*.json
  run d status e3; assert_success
  assert_output --partial "images on the host: DIFFERS from the current digests"
}

@test "a_deploy_or_rollback_acts_as_the_workload_it_ends_on (S149, C48, R78, R83, R87)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  # a service e4 and a jobs e3
  retarget '' 'join = ["docker-compose.yml"]'
  ship e4; assert_success
  retarget 'workload = "jobs"' 'join = ["docker-compose.yml"]'
  ship e3; assert_success; jobs_ok e3
  # (2) a jobs deploy over a jobs current leaves old containers alone: none exist; no stop or down
  ! grep -qE '^docker (stop|compose down)' "$(hroot e3)/.docker/log"
  # (3) a service deploy over the jobs current starts the containers
  retarget '' 'join = ["docker-compose.yml"]'
  ship e3; assert_success
  assert_equal "$(rec e3 state)" finished
  grep -q '^compose up' "$(hroot e3)/.docker/compose.log"
  # (4) rollback from (3) ends on previous's jobs: compose down, no compose up
  : > "$(hroot e3)/.docker/compose.log"
  run d rollback e3; assert_success
  assert_equal "$(rec e3 state)" restored
  grep -q '^compose down' "$(hroot e3)/.docker/compose.log"
  ! grep -q '^compose up' "$(hroot e3)/.docker/compose.log"
  run_folder_ok e3
  assert_equal "$(rec e3 current)" 1
}

@test "the_acme_suite_with_no_workload_key_and_with_service_leaves_identical_docker_logs_and_state_folders (S150, R87)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  local out=()
  for line in '' 'workload = "service"'; do
    retarget "$line" 'join = ["docker-compose.yml"]'
    rm -rf "$(sf e5)/deploys" "$(sf e5)/state.json" "$(hroot e5)/.docker/log" "$(hroot e5)/.docker/compose.log" "$(hroot e5)/.docker/images" "$(hroot e5)/.docker/compose"
    ship e5; assert_success
    out+=("$(sed -E 's/sha256:[0-9a-f]{64}/D/g; s/c[0-9]+-[0-9]+/C/g; s/payload\.[0-9]+/payload.N/' "$(hroot e5)/.docker/log" | sort | uniq -c)")
  done
  [ "${out[0]}" = "${out[1]}" ] || { diff <(echo "${out[0]}") <(echo "${out[1]}") >&3; false; }
}

@test "env_create_and_destroy_for_a_jobs_profile_make_the_user_state_and_hooks_and_no_compose_project (S152, R91)" {
  mkdir -p "$W/payload"; cp -a "$W/work/turpin/hooks" "$W/payload/hooks"
  export TURPIN_PROFILE="$W/work/app-profile.toml" TURPIN_PAYLOAD="$W/payload"
  run bash -c "printf 's3cret\n' | '$TURPIN' env create e7"
  assert_success
  local envdir="$W/hosts/local/var/lib/turpin/acme/e7"
  [ -d "$envdir" ]
  assert_equal "$(stat -c %a "$envdir/.env")" 600
  run cat "$envdir/.env"
  refute_output --partial COMPOSE_PROJECT_NAME
  assert_output --partial "ACME_SECRET=s3cret"
  assert_equal "$(cat "$W/hosts/local/.users")" "acme-e7"
  assert_equal "$(cat "$W/hosts/local/var/lib/turpin-run/acme/e7/state")" none
  run hook_calls; assert_output "env-create"
  run "$TURPIN" env destroy e7; assert_success
  [ ! -e "$envdir" ]
  [ ! -e "$W/hosts/local/var/lib/turpin-run/acme/e7" ]
  assert_equal "$(cat "$W/hosts/local/.users")" ""
  ! grep -q '^docker compose' "$W/hosts/local/.docker/log" 2>/dev/null
}
