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
  never grep -q "project=acme-$1\$" "$(hroot "$1")/.docker/compose.log" 2>/dev/null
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
    never grep -q '^TURPIN_COMPOSE=' <<< "$env"
  done
  hook_clear migrate
  : > "$HOOKLOG"
  run d rollback e3; assert_success
  hook_log_for restore-state | grep -q "^TURPIN_DEPLOY=2$"
  [ "$(hook_log_for restore-state | grep -c '^TURPIN_COMPOSE=')" = 0 ]
  hook_log_for restore-state | grep -q '^TURPIN_IMAGE_SERVER='
  [ "$(hook_log_for pre-deploy | grep -cE '^TURPIN_(DEPLOY|DEPLOY_DIR|IMAGE_SERVER)=')" = 0 ]
}

@test "a_jobs_image_gone_by_step_9_fails_the_exact_bytes_check_and_restores (S135, C49)" {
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

@test "a_local_jobs_deploy_checks_the_image_id_and_label (S136, C49)" {
  commit_change one; build_ok "$SHA" >/dev/null; run d build "$SHA" --local; assert_success
  run d deploy preview "$SHA"; assert_success; jobs_ok preview
  # a local deploy names its image by id: status finds it present, not a difference (S148)
  run d status preview; assert_success
  assert_output --partial "images on the host: the current digests"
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

@test "a_local_jobs_deploy_whose_image_changes_after_the_pull_is_refused_at_step_9_and_restored (S136, C49)" {
  commit_change one; run d build "$SHA" --local; assert_success
  run d deploy preview "$SHA"; assert_success; jobs_ok preview
  # the revision gate at the pull passes; the migrate hook then re-labels the loaded image, which only step 9's check sees
  printf '%s\n' '#!/usr/bin/env bash' 'echo "== migrate" >> "${HOOKLOG:-/dev/null}"' \
    "for f in \"$W\"/hosts/local/.docker/local/*.json; do jq -c '.Config.Labels[\"org.opencontainers.image.revision\"] = \"0000000000000000000000000000000000000000\"' \"\$f\" > \"\$f.new\" && mv \"\$f.new\" \"\$f\"; done" \
    > "$W/work/turpin/hooks/migrate"
  chmod +x "$W/work/turpin/hooks/migrate"; commit_all "app 0.10.2 api 1.0: migrate re-labels"
  commit_change two; run d build "$SHA" --local; assert_success
  run d deploy preview "$SHA"
  assert_failure 1
  assert_output --partial "carries revision"
  assert_equal "$(rec preview state)" restored
  assert_equal "$(rec preview current)" 1
  run_folder_ok preview
}

@test "a_jobs_first_deploys_restore_neither_brings_down_nor_starts_a_container (S137, R79, R83, R68)" {
  mkdir -p "$(hroot e3)/opt/acme/e3"; printf 'hand\n' > "$(hroot e3)/opt/acme/e3/run-e3.sh"
  mkdir -p "$(hroot e3)/.docker/compose"; printf 'other@sha256:0\n' > "$(hroot e3)/.docker/compose/other.TURPIN_IMAGE_X"
  local at
  cp "$W/work/turpin/hooks/migrate" "$W/migrate.keep"
  for at in migrate check smoke; do
    if [[ "$at" == check ]]; then
      # the step-9 check fails: the migrate hook removes the image the deploy is to run
      printf '%s\n' '#!/usr/bin/env bash' 'echo "== migrate" >> "${HOOKLOG:-/dev/null}"' \
        'docker image rm "$(sed "s/^[^=]*=//" "$TURPIN_STATE/deploys/$TURPIN_DEPLOY/turpin.env")" >/dev/null' > "$W/work/turpin/hooks/migrate"
      chmod +x "$W/work/turpin/hooks/migrate"; commit_all "app 0.10.2 api 1.0: migrate removes the image"
    else
      hook_exit "$at" 1
    fi
    : > "$HOOKLOG"
    ship e3
    assert_failure 1
    assert_output --partial "stop the jobs, restore the snapshot, run the old script"
    assert_equal "$(rec e3 state)" "failed, no previous deploy"
    hook_log_for restore-state | grep -q .
    [ ! -e "$(rf e3)/current.env" ]
    never grep -qE '^docker (compose|start|stop)' "$(hroot e3)/.docker/log"
    [ -e "$(hroot e3)/.docker/compose/other.TURPIN_IMAGE_X" ]
    assert_equal "$(cat "$(hroot e3)/opt/acme/e3/run-e3.sh")" hand
    [[ "$at" != check ]] || assert_output --partial "exact"
    hook_clear "$at"
    if [[ "$at" == check ]]; then cp "$W/migrate.keep" "$W/work/turpin/hooks/migrate"; commit_all "app 0.10.2 api 1.0: migrate back"; fi
    rm -f "$(sf e3)/state.json"; rm -rf "$(sf e3)/deploys"; echo none > "$(rf e3)/state"
  done
  ship e3; assert_success; jobs_ok e3
}

@test "turpin_host_compose_refuses_a_jobs_workload_with_exit_1 (S147, C55, R78, R85)" {
  ship e3; assert_success
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' compose acme e3 ps"
  assert_failure 1
  assert_output --partial "jobs"
  never grep -q '^docker compose' "$(hroot e3)/.docker/log"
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

@test "status_shows_the_workload_and_a_jobs_environments_images_on_the_host (S148, C56, R86)" {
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

# the containers a service deploy of ENV left up, and the Compose calls since `quiet`
up_of() { ls "$(hroot "$1")/.docker/compose" 2>/dev/null | grep -c "^acme-$1\." || true; }
quiet() { : > "$(hroot "$1")/.docker/compose.log"; : > "$(hroot "$1")/.docker/log"; }
as_service() { retarget '' 'join = ["docker-compose.yml"]'; }
as_jobs() { retarget 'workload = "jobs"' 'join = ["docker-compose.yml"]'; }

@test "a_jobs_deploy_leaves_the_containers_alone_whether_or_not_they_were_taken_down (S149 1 and 2, C48, R78, R87)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  # (1) the containers taken down with turpin-host compose ... down, then a jobs deploy: no containers
  as_service; ship e3; assert_success
  [ "$(up_of e3)" -gt 0 ]
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' compose acme e3 down"; assert_success
  [ "$(up_of e3)" -eq 0 ]
  quiet e3
  as_jobs; ship e3; assert_success; jobs_ok e3
  [ "$(up_of e3)" -eq 0 ]
  # (2) a jobs deploy without the down: the old containers are untouched
  as_service; ship e4; assert_success
  local ids; ids="$(ls "$(hroot e4)/.docker/compose" | sort)"
  [ -n "$ids" ]
  quiet e4
  as_jobs; ship e4; assert_success; jobs_ok e4
  assert_equal "$(ls "$(hroot e4)/.docker/compose" | sort)" "$ids"
  never grep -qE '^docker (stop|compose down)|^compose down' "$(hroot e4)/.docker/log" "$(hroot e4)/.docker/compose.log"
  [ ! -e "$(hroot e4)/.docker/stopped" ] || [ -z "$(ls "$(hroot e4)/.docker/stopped")" ]
}

@test "a_jobs_deploy_after_a_service_one_stops_nothing_and_a_service_deploy_after_jobs_starts_its_containers (S149 3 and 4, C48, R78)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  as_jobs; ship e3; assert_success; jobs_ok e3
  quiet e3
  as_service; ship e3; assert_success
  assert_equal "$(rec e3 state)" finished
  grep -q '^compose up project=acme-e3' "$(hroot e3)/.docker/compose.log"
  [ "$(up_of e3)" -gt 0 ]
  quiet e3
  run d rollback e3; assert_success
  assert_equal "$(rec e3 state)" restored
  grep -q '^compose down project=acme-e3' "$(hroot e3)/.docker/compose.log"
  never grep -q '^compose up' "$(hroot e3)/.docker/compose.log"
  [ "$(up_of e3)" -eq 0 ]
  assert_equal "$(rec e3 current)" 1
  run_folder_ok e3
}

@test "a_restore_or_rollback_acts_as_the_workload_it_ends_on_and_brings_down_the_service_deploy_it_leaves (S149 5, C48, R83)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  as_jobs; ship e3; assert_success; jobs_ok e3
  local before; before="$(cat "$(rf e3)/current.env")"
  as_service; hook_exit smoke 1
  quiet e3
  ship e3; assert_failure 1
  hook_clear smoke
  assert_equal "$(rec e3 state)" restored
  grep -q '^compose up project=acme-e3' "$(hroot e3)/.docker/compose.log"        # the failed deploy's containers were up ...
  grep -q '^compose down project=acme-e3' "$(hroot e3)/.docker/compose.log"      # ... and the restore took them down
  [ "$(up_of e3)" -eq 0 ]
  assert_equal "$(rec e3 current)" 1
  assert_equal "$(cat "$(rf e3)/current.env")" "$before"
  run_folder_ok e3
}

@test "a_jobs_deploy_over_a_service_current_that_fails_is_restored_to_the_service_by_compose_up (S149 6, C48, R83)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  as_service; ship e3; assert_success
  [ "$(up_of e3)" -gt 0 ]
  local before; before="$(cat "$(rf e3)/current.env")"
  as_jobs; hook_exit smoke 1
  quiet e3
  ship e3; assert_failure 1
  hook_clear smoke
  assert_equal "$(rec e3 state)" restored
  assert_equal "$(rec e3 current)" 1
  grep -q '^compose up project=acme-e3' "$(hroot e3)/.docker/compose.log"        # current's containers up again, from current
  never grep -q '^compose down' "$(hroot e3)/.docker/compose.log"
  [ "$(up_of e3)" -gt 0 ]
  assert_equal "$(cat "$(rf e3)/current.env")" "$before"
  run_folder_ok e3
}

@test "a_rollback_from_a_jobs_current_to_a_service_previous_starts_the_service_containers (S149 7, C48, R78)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  as_service; ship e3; assert_success
  as_jobs; ship e3; assert_success; jobs_ok e3
  quiet e3
  run d rollback e3; assert_success
  assert_equal "$(rec e3 state)" restored
  assert_equal "$(rec e3 current)" 1
  grep -q '^compose up project=acme-e3' "$(hroot e3)/.docker/compose.log"
  never grep -q '^compose down' "$(hroot e3)/.docker/compose.log"
  [ "$(up_of e3)" -gt 0 ]
  run_folder_ok e3
}

@test "the_acme_suite_with_no_workload_key_and_with_service_leaves_identical_docker_logs_and_state_folders (S150, R87)" {
  printf 'services: {}\n' > "$W/work/docker-compose.yml"
  local out=() st=()
  for line in '' 'workload = "service"'; do
    retarget "$line" 'join = ["docker-compose.yml"]'
    rm -rf "$(sf e5)/deploys" "$(sf e5)/state.json" "$(hroot e5)/.docker/log" "$(hroot e5)/.docker/compose.log" "$(hroot e5)/.docker/images" "$(hroot e5)/.docker/compose"
    ship e5; assert_success
    out+=("$(sed -E 's/sha256:[0-9a-f]{64}/D/g; s/c[0-9]+-[0-9]+/C/g; s/payload\.[0-9]+/payload.N/' "$(hroot e5)/.docker/log" | sort | uniq -c)")
    # the state folder: the files it holds, the record's fields that name a deploy, and each deploy's workload
    st+=("$(cd "$(sf e5)" && find . -not -path './log/*' | sed -E 's/(process|note|request|interrupted|holder|payload)\.[0-9]+/\1.N/' | sort
            jq -S '{state, current, previous, pending}' state.json
            jq -r .workload deploys/*/meta.json
            cat "$(rf e5)/state"; sed -E 's/sha256:[0-9a-f]{64}/D/' "$(rf e5)/current.env")")
  done
  [ "${out[0]}" = "${out[1]}" ] || { diff <(echo "${out[0]}") <(echo "${out[1]}") >&3; false; }
  [ "${st[0]}" = "${st[1]}" ] || { diff <(echo "${st[0]}") <(echo "${st[1]}") >&3; false; }
}

@test "env_create_for_jobs_makes_no_compose_project (S152, R91)" {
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
  never grep -q '^docker compose' "$W/hosts/local/.docker/log" 2>/dev/null
}
