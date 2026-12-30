#!/usr/bin/env bats

# Review round 1 of the turpin tool: each finding has a test that fails without
# its fix. The number in each name is the finding's.

setup() {
  bats_load_library bats-support
  bats_load_library bats-assert
  load turpin_world
  world_new
}

# F1 --------------------------------------------------------------------------
@test "F1 the release copier makes the copies and pushes the record, on its own machine (S40, R33)" {
  land_commit "a feature" 12
  release_ready "12|Project||0|Production Release"
  : > "$W/logs/where.log"
  run d release --expect 0.10.2
  assert_success
  # every registry write of the release ran on the copier, none on the controller
  [ -s "$W/logs/where.log" ]
  run grep -vc '^copy copier$' "$W/logs/where.log"
  assert_output 0
  assert_regex "$(cat "$W/logs/ssh.log")" "ssh copier: .*turpin promote acme"
  # and --unrecorded is the copier's copy too
  git -C "$W/work" pull -q --ff-only origin main
  commit_change two; build_ok "$SHA"
  : > "$W/logs/where.log"
  run d deploy production "$SHA" --unrecorded "record tooling down"
  assert_success
  [ -s "$W/logs/where.log" ]
  run grep -vc '^copy copier$' "$W/logs/where.log"
  assert_output 0
}

# F2 --------------------------------------------------------------------------
@test "F2 a host's prune keeps every environment's current and previous images (R14)" {
  printf '\n[environments.checks]\nrole = "test"\nssh = "rehearsal"\nlogin = "docker-config"\n' >> "$W/work/app-profile.toml"
  host_env rehearsal checks     # the environment's own .env, which the host reads its registry from
  commit_change a; local A="$SHA"; build_ok "$A"
  run d deploy checks "$A"; assert_success
  commit_change b; local B="$SHA"; build_ok "$B"; deploy_rehearsal "$B"; assert_success
  commit_change c; local C="$SHA"; build_ok "$C"; deploy_rehearsal "$C"; assert_success
  commit_change d; local D="$SHA"; build_ok "$D"; deploy_rehearsal "$D"; assert_success
  local imgs="$W/hosts/rehearsal/.docker/images" h
  # A is held by `checks`, B by nobody now
  for h in $(cand "$A-server" "$A-web"); do [ -f "$imgs/${h#sha256:}.json" ]; done
  for h in $(cand "$B-server"); do [ ! -f "$imgs/${h#sha256:}.json" ]; done
  for h in $(cand "$C-server") $(cand "$D-server"); do [ -f "$imgs/${h#sha256:}.json" ]; done
}

# F3 --------------------------------------------------------------------------
@test "F3 a failed restore is a failure: the state stays interrupted and the next deploy refuses" {
  commit_change a; build_ok "$SHA"; local A="$SHA"; deploy_rehearsal "$A"; assert_success
  commit_change b; build_ok "$SHA"; local B="$SHA"
  hook_exit smoke 1; hook_exit restore-state 1
  run d deploy rehearsal "$B"
  assert_failure 1
  assert_output --partial "the restore failed"
  local st; st="$(host_state rehearsal rehearsal)"
  [ "$st" != finished ]; [ "$st" != restored ]
  assert_regex "$st" "^failed: the restore did not complete"
  hook_clear smoke; hook_clear restore-state
  commit_change c; build_ok "$SHA"
  run d deploy rehearsal "$SHA"
  assert_failure 1
  assert_output --partial "refused at gate state"
  assert_output --partial "turpin rollback"
  refute_output --partial "redeploy the previous version"
  # the rollback is the way out, and it works once the restore can
  run d rollback rehearsal
  assert_success
  assert_equal "$(host_state rehearsal rehearsal)" restored
}

@test "F3 the previous containers not coming back is a failure too" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  commit_change b; build_ok "$SHA"
  hook_exit smoke 1
  STUB_COMPOSE_UP_FAIL_ALL=1 run d deploy rehearsal "$SHA"
  assert_failure 1
  assert_regex "$(host_state rehearsal rehearsal)" "^failed: the restore did not complete"
  hook_clear smoke
  run d rollback rehearsal
  assert_success
  assert_equal "$(host_state rehearsal rehearsal)" restored
}

# F4 --------------------------------------------------------------------------
@test "F4 the gates read the commit's profile, not the working tree's" {
  land_commit "a feature" 12
  release_ready "12|Project||0|Production Release"
  gh_checks "$RSHA" e2e=failure
  sed -i 's/^required_checks = .*/required_checks = []/' "$W/work/app-profile.toml"     # uncommitted
  run d release --check
  assert_failure 1
  assert_output --partial "refused at gate ci-passed"
  assert_output --partial "e2e is failure"
  git -C "$W/work" checkout -q app-profile.toml
}

# F5 --------------------------------------------------------------------------
@test "F5 a resumed release does not raise the retrospective issue again (S26)" {
  land_commit "a feature" 12
  build_ok "$SHA"; gh_checks "$SHA" e2e=success; gh_milestone plan-1 "12|Project||0|Production Release"
  STUB_GH_FAIL=release run d release --expect 0.10.2 --commit "$SHA" --skip-rehearsal "host down"
  assert_failure 3
  run d release --expect 0.10.2 --commit "$SHA" --skip-rehearsal "host down"
  assert_success
  assert_equal "$(grep -c 'POST repos/acme/acme/issues title=Retrospective' "$W/gh/log")" 1
}

# F6 --------------------------------------------------------------------------
@test "F6 the payload's steps come from the programme the commit pins, and the record names it" {
  mkdir -p "$W/work/programme/scripts"
  cp -R "$TURPIN_SRC" "$W/work/programme/scripts/deliver"
  echo '# PINNED-MARKER' >> "$W/work/programme/scripts/deliver/payload/deploy"
  git -C "$W/work/programme" init -q -b main
  git -C "$W/work/programme" add -A && git -C "$W/work/programme" commit -q -m pinned
  local pinned; pinned="$(git -C "$W/work/programme" rev-parse HEAD)"
  land_commit "a feature" 12
  release_ready "12|Project||0|Production Release"
  local payload="$W/registry/reg.test/ns/acme/candidates/payload/$(cand "$RSHA-server" | sed 's/^sha256://')"
  grep -q PINNED-MARKER "$payload/deploy"
  ! grep -q PINNED-MARKER "$TURPIN_SRC/payload/deploy"
  run d release --expect 0.10.2
  assert_success
  assert_equal "$(jq -r .tool.programme <<< "$(tag_record v0.10.2)")" "$pinned"
}

# F7 --------------------------------------------------------------------------
@test "F7 oci-instance-principal reads its settings from the host's .env over a bare ssh" {
  printf '#!/bin/sh\nexit 0\n' > "$W/bin/oci"; chmod +x "$W/bin/oci"
  printf 'the-token' > "$W/token"
  awk '/^\[environments.rehearsal\]/{r=1} r&&/^login = /{sub(/docker-config/,"oci-instance-principal"); r=0} {print}' "$W/work/app-profile.toml" > "$W/p.new" && mv "$W/p.new" "$W/work/app-profile.toml"
  printf 'TURPIN_OCI_TOKEN_CMD=cat %s\nTURPIN_REGISTRY_USER=tenancy/user\nOCI_CLI_AUTH=instance_principal\n' "$W/token" >> "$(host_state_dir rehearsal rehearsal)/.env"
  commit_change a; build_ok "$SHA"
  : > "$W/logs/login.log"
  deploy_rehearsal "$SHA"
  assert_success
  assert_regex "$(cat "$W/logs/login.log")" "login ok bytes=9"
  # without the lines the adapter says what it lacks
  sed -i '/^TURPIN_OCI_TOKEN_CMD=/d' "$(host_state_dir rehearsal rehearsal)/.env"
  commit_change b; build_ok "$SHA"
  run d deploy rehearsal "$SHA"
  assert_failure 1
  assert_output --partial "needs TURPIN_OCI_TOKEN_CMD"
}

# F8 --------------------------------------------------------------------------
@test "F8 --expect and --commit with no value refuse and do not loop" {
  cd "$W/work"
  run timeout 10 "$TURPIN" release --expect
  assert_failure 64
  assert_output --partial "--expect needs a value"
  run timeout 10 "$TURPIN" release --commit
  assert_failure 64
  assert_output --partial "--commit needs a value"
}

# F11 -------------------------------------------------------------------------
@test "F11 a host file moved to a longer path is removed from the old one" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  [ -f "$W/hosts/rehearsal/opt/acme/backup.sh" ]
  sed -i 's|dest = "/opt/acme/backup.sh"|dest = "/srv/opt/acme/backup.sh"|' "$W/work/app-profile.toml"
  commit_change b; build_ok "$SHA"
  # the new destination is not on the host's root-owned allowlist until host-install is rerun
  run d deploy rehearsal "$SHA"
  assert_failure 1
  assert_output --partial "refused at gate allowed-host-files"
  assert_output --partial "run turpin host-install rehearsal"
  run d host-install rehearsal
  assert_success
  run d deploy rehearsal "$SHA"
  assert_success
  [ -f "$W/hosts/rehearsal/srv/opt/acme/backup.sh" ]
  [ ! -e "$W/hosts/rehearsal/opt/acme/backup.sh" ]
}

# F12 -------------------------------------------------------------------------
@test "F12 a registry failure reaches the screen and the log as a summary, never the registry's words or address" {
  commit_change a
  STUB_REGISTRY_DOWN=1 run d build "$SHA"
  assert_failure 75
  assert_output --partial "the registry did not answer in time or is busy"
  refute_output --partial "dial tcp"
  refute_output --partial "reg.test"
  land_commit "a feature" 12
  release_ready "12|Project||0|Production Release"
  STUB_WRITE_ONLY='/candidates$' run d release --expect 0.10.2
  assert_failure 2
  assert_output --partial "the registry refused"
  refute_output --partial "requested access"
  refute_output --partial "reg.test"
  # the log keeps the tool's own text as the cause (design §3), but never the registry's address
  run grep -rl "reg.test" "$XDG_STATE_HOME/turpin/acme"
  [ "$status" -ne 0 ] || { echo "the run log holds: $output" >&2; false; }
}

# F13 -------------------------------------------------------------------------
@test "F13 one --wait budget covers the lock and the hook" {
  commit_change a; build_ok "$SHA"
  hook_exit pre-deploy 75
  lock_hold rehearsal rehearsal
  # release the lock once this test's deploy is waiting on it (a `flock -w` holding this lock file
  # on fd 9), not at a fixed time: the deploy may start late on a busy machine
  local lockfile; lockfile="$(host_state_dir rehearsal rehearsal)/lock"
  (
    for _ in $(seq 300); do
      for p in $(pgrep -f 'flock -w 1 9'); do
        [ "$(readlink "/proc/$p/fd/9" 2>/dev/null)" = "$lockfile" ] && break 2
      done
      sleep 0.1
    done
    sleep 1.5; kill "$LOCK_PID"
  ) &
  run d deploy rehearsal "$SHA" --off-level first --wait=4
  assert_failure 75
  assert_output --partial "still not yet after waiting 4 minute(s)"
  # the minutes the lock took are the hook's too: it is asked 4 - used + 1 times
  local used; used="$(sed -n 's/^TURPIN_WAIT_USED=//p' "$HOOKLOG" | head -1)"
  [ "$used" -ge 1 ]
  assert_equal "$(grep -c '^== pre-deploy' "$HOOKLOG")" "$((5 - used))"
  hook_clear pre-deploy
}

# F14 -------------------------------------------------------------------------
@test "F14 a record pushed by an earlier run is the record the tag carries (O10)" {
  land_commit "a feature" 12
  release_ready "12|Project||0|Production Release"
  printf '#!/bin/sh\necho "tags rejected" >&2\nwhile read -r old new ref; do case "$ref" in refs/tags/*) exit 1;; esac; done\n' > "$W/remote.git/hooks/pre-receive"
  chmod +x "$W/remote.git/hooks/pre-receive"
  run d release --expect 0.10.2
  assert_failure 2
  assert_output --partial "cannot push tag"
  [ -n "$(rel 0.10.2-record)" ]
  rm "$W/remote.git/hooks/pre-receive"
  rm -f "$XDG_STATE_HOME/turpin/acme/release-0.10.2.json"
  sleep 1.2
  run d release --expect 0.10.2
  assert_success
  assert_equal "$(tag_record v0.10.2 | jq -S .)" "$(registry_record 0.10.2 | jq -S .)"
}

# F15 -------------------------------------------------------------------------
@test "F15 a release with rehearsal skipped does not describe another commit's rehearsal" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  land_commit "a feature" 12
  build_ok "$SHA"; gh_checks "$SHA" e2e=success; gh_milestone plan-1 "12|Project||0|Production Release"
  run d release --expect 0.10.2 --commit "$SHA" --skip-rehearsal "rehearsal host down"
  assert_success
  assert_equal "$(jq -c .rehearsal <<< "$(tag_record v0.10.2)")" '{"environment":"rehearsal","deployed":null,"smoke":null}'
}

# F16 -------------------------------------------------------------------------
@test "F16 old deploy folders are pruned, keeping the current and the previous" {
  local i
  for i in a b c d; do commit_change $i; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success; done
  local dirs; dirs="$(ls "$(host_state_dir rehearsal rehearsal)/deploys" | sort | tr '\n' ' ')"
  assert_equal "$dirs" "1 2 3 4 "      # the two oldest are cut to their meta.json (S82), not removed
  assert_equal "$(host_current rehearsal rehearsal)" 4
  assert_equal "$(host_previous rehearsal rehearsal)" 3
}

# sudo rule -------------------------------------------------------------------
@test "root-ops trusts only what root wrote: forged files under the state folder change nothing" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  local root="$W/hosts/rehearsal" st="$W/hosts/rehearsal/var/lib/turpin/acme/rehearsal"
  local src="$st/deploys/1/payload/host_files/ops/backup.sh"
  # the real allowlist permits the real destination, and root-ops records it in its own file
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$src" /opt/acme/backup.sh 0755
  assert_success
  grep -qx /opt/acme/backup.sh "$root/etc/turpin/acme/installed"
  [ "$(stat -c %a "$root/etc/turpin/acme")" = 755 ]
  # attack 1: a hand-written profile.json in the payload names a destination of its own
  jq '.turpin.host_files += [{src:"ops/backup.sh",dest:"/etc/sudoers.d/x",mode:"0440"}]' "$st/deploys/1/payload/profile.json" > "$W/pj" && cp "$W/pj" "$st/deploys/1/payload/profile.json"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$src" /etc/sudoers.d/x 0440
  assert_failure 1
  assert_output --partial "not on the host's allowlist"
  [ ! -e "$root/etc/sudoers.d/x" ]
  # attack 2: a hand-written installed list in the state folder names a file that is not ours
  mkdir -p "$root/etc"; echo secret > "$root/etc/shadow"
  printf '/etc/shadow\t\n' > "$st/host_files.installed"; printf '/etc/shadow\n' > "$st/installed"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops rm /etc/shadow
  assert_failure 1
  assert_output --partial "not a file root-ops installed"
  [ -f "$root/etc/shadow" ]
  # attack 3: a hand-written prefix in the state folder makes any user "ours"
  printf '\n' > /dev/null; printf 'ro\n' > "$st/ephemeral.prefix"; printf 'ro\n' > "$root/var/lib/turpin/acme/ephemeral.prefix"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops userdel root
  assert_failure 1
  assert_output --partial "ephemeral user_prefix"
  # what it installed it may remove, and then it forgets it
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops rm /opt/acme/backup.sh
  assert_success
  ! grep -qx /opt/acme/backup.sh "$root/etc/turpin/acme/installed"
}

@test "an ephemeral environment's user is created and removed only under the installed prefix" {
  mkdir -p "$W/payload"; cp -a "$W/work/turpin/hooks" "$W/payload/hooks"
  export TURPIN_PAYLOAD="$W/payload"
  run bash -c "printf 's\n' | '$TURPIN' env create e9"
  assert_success
  run "$TURPIN" env destroy e9
  assert_success
  assert_equal "$(cat "$W/hosts/local/.users")" ""
  rm -rf "$W/hosts/local/etc/turpin"
  run bash -c "printf 's\n' | '$TURPIN' env create e8"
  assert_failure 1
  assert_output --partial "ephemeral user_prefix"
}

# round 2 ---------------------------------------------------------------------
@test "R2-2 a retrospective issue on a later page of the listing is found, and a pull request is not one" {
  land_commit "a feature" 12
  build_ok "$SHA"; gh_checks "$SHA" e2e=success; gh_milestone plan-1 "12|Project||0|Production Release"
  local title="Retrospective: 0.10.2 released with rehearsal skipped"
  gh_issue_extra "{\"number\":900,\"title\":\"$title\",\"state\":\"open\",\"pull_request\":{}}"
  run d release --expect 0.10.2 --commit "$SHA" --skip-rehearsal "host down"
  assert_success
  assert_equal "$(grep -c 'POST repos/acme/acme/issues title=Retrospective' "$W/gh/log")" 1
  # another release: the issue is on page 2
  git -C "$W/work" pull -q --ff-only origin main
  fake_production 0.10.2 "$(git -C "$W/work" rev-parse "v0.10.2^{commit}")"
  land_commit two 12; build_ok "$SHA"; gh_checks "$SHA" e2e=success; gh_milestone plan-1 "12|Project||0|Production Release"
  rm -f "$W/gh/state/issues-new"
  gh_issue_extra '{"number":901,"title":"filler","state":"closed"}'
  jq -c '. + [range(100) | {number:(2000 + .), title:"filler", state:"closed"}]' "$(gh_issues_file)" > "$W/i.json" && mv "$W/i.json" "$(gh_issues_file)"
  gh_fixture repos_acme_acme_issues_page2 '[{"number":3000,"title":"Retrospective: 0.10.3 released with rehearsal skipped","state":"closed"}]'
  : > "$W/gh/log"
  run d release --expect 0.10.3 --commit "$SHA" --skip-rehearsal "host down"
  assert_success
  assert_equal "$(grep -c 'POST repos/acme/acme/issues title=Retrospective' "$W/gh/log")" 0
}

@test "R2-3 a commit that is not in this repository is refused, not read from the working tree" {
  run d deploy rehearsal aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa --off-level first
  assert_failure 1
  assert_output --partial "is not in this repository"
  assert_output --partial "git fetch"
}

@test "R2-4 host-install takes the release copier, which gets the command and its libraries but no sudo rule" {
  run d host-install copier
  assert_success
  local root="$W/hosts/copier"
  [ -x "$root/usr/local/bin/turpin-host" ]
  [ -f "$root/usr/local/lib/turpin/registry.sh" ]
  [ ! -e "$root/etc/sudoers.d/turpin-host" ]
  [ ! -e "$root/etc/turpin" ]
  run d host-install nowhere
  assert_failure 1
  assert_output --partial "not the release copier"
}

# round 3: the guards against mistakes -----------------------------------------
@test "R3 root-ops install: a link or another file is refused, and the mode is the allowlist's" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  local root="$W/hosts/rehearsal" hf="$W/hosts/rehearsal/var/lib/turpin/acme/rehearsal/deploys/1/payload/host_files/ops"
  ln -s /etc/passwd "$hf/link.sh"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$hf/link.sh" /opt/acme/backup.sh 0755
  assert_failure 1
  assert_output --partial "not a regular file"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$hf/acme-backup.timer" /opt/acme/backup.sh 0755
  assert_failure 1
  assert_output --partial "not on the host's allowlist"
  # the caller can only name the mode the allowlist has for that destination and source
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$hf/backup.sh" /opt/acme/backup.sh 4777
  assert_failure 1
  assert_output --partial "not on the host's allowlist"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$hf/backup.sh" /opt/acme/backup.sh 0755
  assert_success
  assert_equal "$(stat -c %a "$root/opt/acme/backup.sh")" 755
  # an allowlisted mode with setuid, or writable by others, is refused
  local allow="$root/etc/turpin/acme/host_files.allow"
  sed -i 's|^\(/opt/acme/backup.sh\t[^\t]*\t\)0755|\14755|' "$allow"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$hf/backup.sh" /opt/acme/backup.sh 4755
  assert_failure 1
  assert_output --partial "is not allowed"
  sed -i 's|\t4755\t|\t0666\t|' "$allow"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$hf/backup.sh" /opt/acme/backup.sh 0666
  assert_failure 1
}

@test "R3 root-ops systemctl: daemon-reload, and one allowlisted unit with no extra arguments" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  local root="$W/hosts/rehearsal"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops systemctl daemon-reload
  assert_success
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops systemctl restart acme-backup.timer
  assert_success
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops systemctl enable evil.service
  assert_failure 1
  assert_output --partial "not a unit the allowlist derives"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops systemctl restart acme-backup.timer --now
  assert_failure 1
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops systemctl disable --now acme-backup.timer
  assert_failure 1
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops systemctl restart ssh.service
  assert_failure 1
}

@test "R3 host-install keeps a destination with a space in it as one field" {
  cat >> "$W/work/app-profile.toml" <<'EOF'

[[turpin.host_files]]
src = "ops/backup.sh"
dest = "/opt/acme/two words.sh"
EOF
  run d host-install rehearsal
  assert_success
  run awk -F'\t' '$1 == "/opt/acme/two words.sh" && $2 == "ops/backup.sh" && $3 == "0644" {print "ok"}' "$W/hosts/rehearsal/etc/turpin/acme/host_files.allow"
  assert_output ok
}

# round 4 ---------------------------------------------------------------------
@test "R4 host-install merges: a rollback across a moved host file still finds its entry" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  sed -i 's|dest = "/opt/acme/backup.sh"|dest = "/srv/opt/acme/backup.sh"|' "$W/work/app-profile.toml"
  commit_change b; build_ok "$SHA"
  run d host-install rehearsal; assert_success
  run d deploy rehearsal "$SHA"; assert_success
  [ -f "$W/hosts/rehearsal/srv/opt/acme/backup.sh" ]; [ ! -e "$W/hosts/rehearsal/opt/acme/backup.sh" ]
  run d rollback rehearsal
  assert_success
  assert_equal "$(host_state rehearsal rehearsal)" restored
  [ -f "$W/hosts/rehearsal/opt/acme/backup.sh" ]
  # nothing uses the new destination now, so the next install drops it; the restored one stays
  run d host-install rehearsal; assert_success
}

@test "R4 host-install merges: a dropped unit is stopped and disabled by the deploy that drops it" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  drop_timer_from_profile
  commit_change b; build_ok "$SHA"
  run d host-install rehearsal; assert_success
  grep -q acme-backup.timer "$W/hosts/rehearsal/etc/turpin/acme/host_files.allow"      # still in use until the deploy has run
  run d deploy rehearsal "$SHA"; assert_success
  run cat "$W/hosts/rehearsal/.systemctl.log"
  assert_regex "$output" "systemctl stop acme-backup.timer"
  assert_regex "$output" "systemctl disable acme-backup.timer"
  [ ! -e "$W/hosts/rehearsal/etc/systemd/system/acme-backup.timer" ]
  # and once nothing uses it, the next install drops the entry
  commit_change c; build_ok "$SHA"; run d deploy rehearsal "$SHA"; assert_success
  run d host-install rehearsal; assert_success
  ! grep -q acme-backup.timer "$W/hosts/rehearsal/etc/turpin/acme/host_files.allow"
}

@test "R4 a refused stop of a dropped unit fails the deploy and names the unit" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  drop_timer_from_profile
  commit_change b; build_ok "$SHA"
  run d host-install rehearsal; assert_success
  STUB_SYSTEMCTL_FAIL=once run d deploy rehearsal "$SHA"
  assert_failure 1
  assert_output --partial "cannot stop acme-backup.timer"
}

@test "R4 settle matches the exact version: a 0.10.20 comment is not 0.10.2's" {
  land_commit "a feature" 12
  release_ready "12|Project||0|Production Release"
  run d release --expect 0.10.2
  assert_success
  gh_fixture repos_acme_acme_issues_12_comments '[{"body":"Released in v0.10.20 (deployed to production)"}]'
  gh_issue 12 Project "" 0.10.2 0 "Production Release"
  run d settle 0.10.2
  assert_success
  assert_regex "$(gh_log)" "POST repos/acme/acme/issues/12/comments body=Released in v0.10.2 \(deployed"
}

@test "R4 the rehearsal environment's name is data in the record, not part of a jq program" {
  sed -i 's/^\[environments.rehearsal\]/[environments."re-hearsal"]/' "$W/work/app-profile.toml"
  land_commit a 12; build_ok "$SHA"; gh_checks "$SHA" e2e=success; gh_milestone plan-1 "12|Project||0|Production Release"
  run d release --check --expect 0.10.2 --commit "$SHA" --skip-rehearsal "no host"
  assert_success
  run d release --expect 0.10.2 --commit "$SHA" --skip-rehearsal "no host"
  assert_success
  assert_equal "$(jq -r .rehearsal.environment <<< "$(tag_record v0.10.2)")" 're-hearsal'
}

@test "R4 prune names only registry images and leaves local ones" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  mkdir -p "$W/hosts/rehearsal/.docker/local"
  jq -nc '{Id:"sha256:local1",RepoDigests:[],Config:{Labels:{}}}' > "$W/hosts/rehearsal/.docker/local/acme-server_latest.json"
  commit_change b; build_ok "$SHA"; run d deploy rehearsal "$SHA"; assert_success
  commit_change c; build_ok "$SHA"; run d deploy rehearsal "$SHA"; assert_success
  [ -f "$W/hosts/rehearsal/.docker/local/acme-server_latest.json" ]
}

# round 5 ---------------------------------------------------------------------
@test "R5 a host file that keeps its destination and changes its source rolls back" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  git -C "$W/work" mv ops/backup.sh ops/backup2.sh
  sed -i 's|src = "ops/backup.sh"|src = "ops/backup2.sh"|' "$W/work/app-profile.toml"
  printf '#!/bin/sh\necho backup two\n' > "$W/work/ops/backup2.sh"
  commit_change b; build_ok "$SHA"
  run d host-install rehearsal; assert_success
  run d deploy rehearsal "$SHA"; assert_success
  grep -q "two" "$W/hosts/rehearsal/opt/acme/backup.sh"
  run d rollback rehearsal
  assert_success
  assert_equal "$(host_state rehearsal rehearsal)" restored
  run cat "$W/hosts/rehearsal/opt/acme/backup.sh"
  assert_output "#!/bin/sh
echo backup"
}

@test "R5 a mode change on the same destination rolls back to the old mode" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  assert_equal "$(stat -c %a "$W/hosts/rehearsal/opt/acme/backup.sh")" 755
  sed -i '/dest = "\/opt\/acme\/backup.sh"/{n;s/mode = "0755"/mode = "0700"/}' "$W/work/app-profile.toml"
  commit_change b; build_ok "$SHA"
  run d host-install rehearsal; assert_success
  run d deploy rehearsal "$SHA"; assert_success
  assert_equal "$(stat -c %a "$W/hosts/rehearsal/opt/acme/backup.sh")" 700
  run d rollback rehearsal
  assert_success
  assert_equal "$(stat -c %a "$W/hosts/rehearsal/opt/acme/backup.sh")" 755
}

@test "R5 an installed file no deploy lists any more is removed, and its entry dropped, by the next host-install" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  sed -i 's/^role = "rehearsal"/role = "rehearsal"\nhost_files = false/' "$W/work/app-profile.toml"
  # and the application no longer lists host files at all
  awk '/^\[\[turpin.host_files\]\]/{skip=1; next} /^\[/{skip=0} !skip{print}' "$W/work/app-profile.toml" > "$W/p.new" && mv "$W/p.new" "$W/work/app-profile.toml"
  local i; for i in b c; do commit_change $i; build_ok "$SHA"; run d deploy rehearsal "$SHA"; assert_success; done
  [ -f "$W/hosts/rehearsal/opt/acme/backup.sh" ]          # never removed: the environment runs no host-file step
  run d host-install rehearsal; assert_success
  [ ! -e "$W/hosts/rehearsal/opt/acme/backup.sh" ]
  [ ! -s "$W/hosts/rehearsal/etc/turpin/acme/host_files.allow" ] || ! grep -q "/opt/acme/backup.sh" "$W/hosts/rehearsal/etc/turpin/acme/host_files.allow"
  ! grep -q "/opt/acme/backup.sh" "$W/hosts/rehearsal/etc/turpin/acme/installed"
  run cat "$W/hosts/rehearsal/.systemctl.log"
  assert_output --partial "systemctl disable acme-backup.timer"
}

# round 7 ---------------------------------------------------------------------
@test "R7 two environments on one machine that both install host files are refused, naming them" {
  printf '\n[environments.second]\nrole = "test"\nhost_files = true\nssh = "rehearsal"\nlogin = "docker-config"\n' >> "$W/work/app-profile.toml"
  commit_change a; build_ok "$SHA"
  run d deploy rehearsal "$SHA" --off-level first
  assert_failure 1
  assert_output --partial "rehearsal second share a machine"
  run d host-install second
  assert_failure 1
  assert_output --partial "each would remove the other's"
  sed -i 's/^host_files = true/host_files = false/' "$W/work/app-profile.toml"
  run d deploy rehearsal "$SHA" --off-level first
  assert_success
}

@test "R7 root-ops rm clears the destination from the installing application's record only" {
  local root="$W/hosts/rehearsal"
  mkdir -p "$root/etc/turpin/acme" "$root/etc/turpin/other" "$root/opt/acme"
  printf '/opt/acme/backup.sh\n' > "$root/etc/turpin/acme/installed"
  printf '/opt/acme/backup.sh\n' > "$root/etc/turpin/other/installed"
  : > "$root/opt/acme/backup.sh"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops rm /opt/acme/backup.sh
  assert_success
  [ ! -s "$root/etc/turpin/acme/installed" ]
  grep -qx /opt/acme/backup.sh "$root/etc/turpin/other/installed"
}

# round 8 ---------------------------------------------------------------------
@test "R8 an ephemeral user is accepted only under the calling application's own prefix" {
  local root="$W/hosts/local"
  mkdir -p "$root/etc/turpin/other"; printf 'zz-\n' > "$root/etc/turpin/other/ephemeral.prefix"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops userdel zz-x acme
  assert_failure 1
  assert_output --partial "ephemeral user_prefix of acme"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops userdel zz-x other
  assert_success
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops userdel acme-x
  assert_failure 1
}

@test "root-ops rm of a file already deleted is done, and drops its entry (R13)" {
  commit_change a; build_ok "$SHA"; deploy_rehearsal "$SHA"; assert_success
  local root="$W/hosts/rehearsal" st="$W/hosts/rehearsal/var/lib/turpin/acme/rehearsal"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops install "$st/deploys/1/payload/host_files/ops/backup.sh" /opt/acme/backup.sh 0755
  assert_success
  rm "$root/opt/acme/backup.sh"
  grep -qx /opt/acme/backup.sh "$root/etc/turpin/acme/installed"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops rm /opt/acme/backup.sh
  assert_success
  ! grep -qx /opt/acme/backup.sh "$root/etc/turpin/acme/installed"
  run env TURPIN_HOST_ROOT="$root" "$TURPIN_HOST" root-ops rm /opt/acme/backup.sh
  assert_success
}
