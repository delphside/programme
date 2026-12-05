#!/usr/bin/env bats

# Host files per environment (delphside/programme#117's G10, test-design.md S142 to S146 and S160): `{env}` in a
# destination, the allowlist's lines for each environment, the no-mutual-removal gate over what each environment has
# installed, and the names an environment may have. The jobs world of turpin_jobs_world.bash.

setup() {
  bats_load_library bats-support
  bats_load_library bats-assert
  load turpin_world
  load turpin_jobs_world
  world_new
  jobs_world
}

ship() {   # ENV [flags]
  local e="$1"; shift
  commit_change "build"; build_ok "$SHA" || return 1
  run d deploy "$e" "$SHA" "$@"
}

allow() { cat "$(hroot "${1:-e3}")/etc/turpin/acme/host_files.allow" 2>/dev/null; }   # [ENV]

# concurrent_deploy ENV SHA N: deploy in the background, its output in $W/oN and its exit status in $W/sN
concurrent_deploy() {
  ( cd "$W/work" && rc=0; "$TURPIN" deploy "$1" "$2" > "$W/o$3" 2>&1 || rc=$?; echo "$rc" > "$W/s$3" ) &
}

@test "a_deploy_to_one_environment_leaves_the_others_on_its_host_untouched (S142, R84, R14)" {
  ship e4; assert_success
  local d4 n; d4="$(rec e4 current)"
  local img; img="$(sed 's/^[^@]*@//' "$(rf e4)/current.env")"
  for n in 1 2 3; do ship e3; assert_success; [ -e "$(hroot e3)/.docker/images/${img#sha256:}.json" ]; done
  assert_equal "$(rec e4 current)" "$d4"
  [ -e "$(hroot e4)/.docker/images/${img#sha256:}.json" ]
  # both deploy at once
  commit_change "both"; build_ok "$SHA"
  concurrent_deploy e3 "$SHA" 3; local p3=$!
  concurrent_deploy e4 "$SHA" 4; local p4=$!
  wait "$p3" || true; wait "$p4" || true
  [ "$(cat "$W/s3")" = 0 ] || { cat "$W/o3" >&3; false; }
  [ "$(cat "$W/s4")" = 0 ] || { cat "$W/o4" >&3; false; }
  assert_equal "$(rec e3 state)" finished
  assert_equal "$(rec e4 state)" finished
  assert_equal "$(cat "$(rf e3)/current.env")" "$(cat "$(rf e4)/current.env")"
}

@test "a_deploy_leaves_the_images_another_environments_running_deploy_has_pulled_but_not_yet_recorded (S142, R84, R14)" {
  ship e4; assert_success
  ship e3; assert_success
  # e4 deploys build B and is held at pre-deploy (step 5): its images are pulled and not yet in its record
  commit_change "B"; build_ok "$SHA"; local B="$SHA"
  hook_hold pre-deploy
  concurrent_deploy e4 "$B" 4; local p4=$!
  local i; for i in $(seq 1 300); do [[ -e "$HOOKCTL/pre-deploy.reached" ]] && break; sleep 0.1; done
  [ -e "$HOOKCTL/pre-deploy.reached" ]
  rm -f "$HOOKCTL/pre-deploy"                     # e3's own pre-deploy runs free
  # meanwhile e3 deploys another build to its end, its prune included
  ship e3; assert_success
  hook_release pre-deploy
  wait "$p4" || true
  [ "$(cat "$W/s4")" = 0 ] || { cat "$W/o4" >&3; false; }
  assert_equal "$(rec e4 state)" finished
  assert_equal "$(rec e4 current)" 2
  assert_equal "$(rec e3 state)" finished
}

@test "a_prune_lets_go_of_the_images_of_a_request_that_died (S142, R84, R14)" {
  ship e4; assert_success
  ship e3; assert_success
  # e4 deploys build B and is held at pre-deploy, its images pulled; the host process is then killed outright
  commit_change "B"; build_ok "$SHA"; local B="$SHA"
  hook_hold pre-deploy
  concurrent_deploy e4 "$B" 4; local p4=$!
  local i; for i in $(seq 1 300); do [[ -e "$HOOKCTL/pre-deploy.reached" ]] && break; sleep 0.1; done
  [ -e "$HOOKCTL/pre-deploy.reached" ]
  local req pid digest
  req="$(ls "$(sf e4)"/request.* | head -1)"; pid="${req##*/request.}"
  digest="$(jq -r '.images | to_entries[0].value' "$req")"
  [ -e "$(hroot e4)/.docker/images/${digest#sha256:}.json" ]
  kill -9 "$pid"
  rm -f "$HOOKCTL/pre-deploy"
  hook_release pre-deploy
  wait "$p4" || true
  [ -e "$req" ]                                   # its request file is left behind by the kill
  # e3's deploy prunes: nothing live names the dead request's image, so it goes
  ship e3; assert_success
  [ ! -e "$(hroot e4)/.docker/images/${digest#sha256:}.json" ]
}

@test "a_dest_naming_env_is_installed_at_the_environments_own_path (S143, C51, R88)" {
  mkdir -p "$W/work/ops"; printf 'literal\n' > "$W/work/ops/{env}.sh"
  retarget 'workload = "jobs"' '' '[[turpin.host_files]]
src = "ops/{env}.sh"
dest = "/opt/acme/{env}/literal-{env}.sh"
mode = "0755"'
  host_install e3
  ship e3; assert_success
  local r; r="$(hroot e3)"
  [ -f "$r/etc/systemd/system/acme-hourly@e3.service" ]
  [ -x "$r/opt/acme/e3/run-e3.sh" ]
  assert_equal "$(cat "$r/opt/acme/e3/literal-e3.sh")" literal
  [ ! -e "$r/opt/acme/{env}" ]
  grep -q "enable acme-hourly@e3.service" "$r/.systemctl.log"
  assert_equal "$(jq -r '.installed_host_files | map(.dest) | sort | join(" ")' "$(sf e3)/state.json")" \
    "/etc/systemd/system/acme-hourly@e3.service /opt/acme/e3/literal-e3.sh /opt/acme/e3/run-e3.sh"
  run d status e3; assert_success
  assert_output --partial "host file /opt/acme/e3/run-e3.sh: equal"
  refute_output --partial differs
  printf 'edited\n' >> "$r/opt/acme/e3/run-e3.sh"
  run d status e3; assert_success
  assert_output --partial "host file /opt/acme/e3/run-e3.sh: differs"
  # a deploy that drops it removes the expanded file; a rollback puts it back
  retarget 'workload = "jobs"'
  host_install e3
  ship e3; assert_success
  [ ! -e "$r/opt/acme/e3/literal-e3.sh" ]
  run d rollback e3; assert_success
  [ -f "$r/opt/acme/e3/literal-e3.sh" ]
}

@test "an_expanded_destination_off_the_allowlist_refuses_until_host_install (S144, R88)" {
  commit_change one; build_ok "$SHA"
  # the allowlist as an older host-install wrote it: no line for e3
  sed -i '/acme-hourly@e3/d; /run-e3/d' "$(hroot e3)/etc/turpin/acme/host_files.allow"
  local before; before="$(runs)"
  run d deploy e3 "$SHA"
  assert_failure 1
  assert_output --partial "/etc/systemd/system/acme-hourly@e3.service"
  assert_output --partial "turpin host-install"
  assert_equal "$(runs)" "$before"
  host_install e3
  run d deploy e3 "$SHA"; assert_success
  [ -f "$(hroot e3)/etc/systemd/system/acme-hourly@e3.service" ]
}

@test "two_environments_on_one_host_may_both_install_host_files_only_where_every_dest_names_env (S145, C52, R89)" {
  local installed
  # (a) every dest names its environment: both deploy, each at its own path
  ship e3; assert_success
  ship e4; assert_success
  [ -f "$(hroot e3)/opt/acme/e3/run-e3.sh" ]; [ -f "$(hroot e4)/opt/acme/e4/run-e4.sh" ]
  # O34: e4's deploy left e3's record, run folder and files as e3's deploy made them
  assert_equal "$(rec e3 current)" 1; assert_equal "$(rec e3 state)" finished
  assert_equal "$(cat "$(rf e3)/state")" finished
  cmp "$(sf e3)/deploys/1/turpin.env" "$(rf e3)/current.env"
  [ -f "$(hroot e3)/etc/systemd/system/acme-hourly@e3.service" ]
  # (b) one dest without {env}: both refuse, naming the environments and the dest, through deploy and host-install
  retarget 'workload = "jobs"' '' '[[turpin.host_files]]
src = "ops/run.sh"
dest = "/opt/acme/shared.sh"
mode = "0755"'
  local before; before="$(runs)"
  commit_change one; build_ok "$SHA"
  run d deploy e3 "$SHA"
  assert_failure 1; assert_output --partial "e3 e4"; assert_output --partial "/opt/acme/shared.sh"
  run d deploy e4 "$SHA"
  assert_failure 1; assert_output --partial "e3 e4"; assert_output --partial "/opt/acme/shared.sh"
  run d host-install e3
  assert_failure 1; assert_output --partial "/opt/acme/shared.sh"
  run d host-install e4
  assert_failure 1
  # (c) the dest renamed with {env}: as (a)
  retarget 'workload = "jobs"' '' '[[turpin.host_files]]
src = "ops/run.sh"
dest = "/opt/acme/shared-{env}.sh"
mode = "0755"'
  host_install e3; host_install e4
  ship e3; assert_success
  ship e4; assert_success
  [ -f "$(hroot e3)/opt/acme/shared-e3.sh" ]; [ -f "$(hroot e4)/opt/acme/shared-e4.sh" ]
}

@test "a_dest_without_env_is_fine_where_the_other_environment_installs_no_host_files (S145 d, C52, R89)" {
  retarget 'workload = "jobs"' '' '[[turpin.host_files]]
src = "ops/run.sh"
dest = "/opt/acme/shared.sh"
mode = "0755"'
  sed -i '/^\[environments.e4\]/,/^$/ s/host_files = true/host_files = false/' "$W/work/app-profile.toml"
  commit_all "app 0.10.2 api 1.0: e4 off"
  host_install e3
  ship e3; assert_success
  [ -f "$(hroot e3)/opt/acme/shared.sh" ]
}

@test "an_older_installed_set_without_env_refuses_the_other_environment (S145 e, R89)" {
  ship e3; assert_success
  ship e4; assert_success
  # e4's current deploy, from an older profile, installed a dest with no {env}
  host_record_set rehearsal e4 '.installed_host_files += [{dest: "/opt/acme/old.sh", src: "ops/run.sh", mode: "0755", enable: false}]'
  commit_change two; build_ok "$SHA"
  run d deploy e3 "$SHA"
  assert_failure 1
  assert_output --partial "e4"
  assert_output --partial "/opt/acme/old.sh"
  run d host-install e3
  assert_failure 1
  assert_output --partial "/opt/acme/old.sh"
}

@test "host_install_writes_a_line_for_each_environment_on_the_host_and_keeps_the_others (S146, C53, R90)" {
  # after host-install e3 (the world's): lines for e3 and e4 only, none for e5 (host_files = false) or e6 (another host)
  run allow e3
  assert_output --partial "/etc/systemd/system/acme-hourly@e3.service"
  assert_output --partial "/etc/systemd/system/acme-hourly@e4.service"
  refute_output --partial "@e5"
  refute_output --partial "@e6"
  # host-install e4 keeps e3's lines
  host_install e4
  run allow e3
  assert_output --partial "acme-hourly@e3.service"
  # a profile that drops the {env} dests: e3's and e4's deploys list them still, so the lines stay
  ship e3; assert_success; ship e4; assert_success
  retarget 'workload = "jobs"' '' ''
  sed -i '/^\[\[turpin.host_files\]\]/,/^$/d' "$W/work/app-profile.toml"
  grep -q 'host_files' "$W/work/app-profile.toml" && sed -i '/^src = /d; /^dest = /d; /^mode = /d; /^enable = /d' "$W/work/app-profile.toml"
  commit_all "app 0.10.2 api 1.0: no host files"
  host_install e3
  run allow e3
  assert_output --partial "acme-hourly@e3.service"
  assert_output --partial "acme-hourly@e4.service"
  # both deploy twice more; the deploys no longer list them, and the next host-install drops the lines
  ship e3; assert_success; ship e3; assert_success
  ship e4; assert_success; ship e4; assert_success
  host_install e3
  run allow e3
  refute_output --partial "acme-hourly"
  [ ! -e "$(hroot e3)/etc/systemd/system/acme-hourly@e3.service" ]
  grep -q "stop acme-hourly@e3.service" "$(hroot e3)/.systemctl.log"
  grep -q "disable acme-hourly@e3.service" "$(hroot e3)/.systemctl.log"
}

@test "root_ops_enables_the_unit_of_an_expanded_line_and_refuses_another_environments_name (S146, R90)" {
  ship e3; assert_success
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' root-ops systemctl enable acme-hourly@e3.service"
  assert_success
  run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' root-ops systemctl enable acme-hourly@e9.service"
  assert_failure
  assert_output --partial "not a unit the allowlist derives"
}

@test "an_environment_name_outside_lower_case_letters_digits_and_hyphens_exits_2_for_a_key_and_64_for_an_argument (S160, C59, R95, R88)" {
  local ok bad before
  for ok in e8 e3-a 3e; do
    sed "s/^\[environments.e5\]/[environments.$ok]/" "$W/work/app-profile.toml" > "$W/p.toml"
    run bash -c "cd '$W/work' && TURPIN_PROFILE='$W/p.toml' python3 -c 'import sys; sys.path.insert(0, \"$TURPIN_SRC\"); from turpinlib import profile; profile.parse(open(\"$W/p.toml\").read(), \"p\")'"
    assert_success
  done
  commit_change one; build_ok "$SHA"
  for bad in E3 e_3 -e3 'e3/../x'; do
    sed "s|^\[environments.e5\]|[environments.\"$bad\"]|" "$W/work/app-profile.toml" > "$W/work/p.new"
    cp "$W/work/app-profile.toml" "$W/profile.keep"; mv "$W/work/p.new" "$W/work/app-profile.toml"
    before="$(runs)"
    run d deploy e3 "$SHA"
    assert_failure 2
    assert_output --partial "environments."
    assert_equal "$(runs)" "$before"
    cp "$W/profile.keep" "$W/work/app-profile.toml"
  done
  # as an argument: turpin exits 64 naming it, and turpin-host refuses, creating nothing
  for bad in E3 e_3 -e3 'e3/../x' ''; do
    before="$(runs)"
    run d deploy "$bad" "$SHA"
    assert_failure 64
    run d status "$bad"
    assert_failure 64
    run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' status acme '$bad' --json"
    assert_failure 64
    assert_output --partial "@result"                       # a stop of the host has its result line, as every one does
    run bash -c "env TURPIN_HOST_ROOT='$(hroot e3)' '$TURPIN_HOST' deploy acme '$bad' < /dev/null"
    assert_failure 64
    assert_output --partial "@result"
    assert_equal "$(runs)" "$before"
  done
  run bash -c "printf 's\n' | '$TURPIN' env create 'E3'"; assert_failure 64
  [ ! -e "$W/hosts/local/var/lib/turpin/acme/E3" ]
  run d deploy e3 "$SHA"; assert_success
}
