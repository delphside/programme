# Shared by scripts/tests/turpin-jobs*.bats: the jobs application of test-design.md G10, `acme-jobs`, made over
# turpin_world's `acme` (the same application name, registry and machines, so the one world serves both).
#
#   - `workload = "jobs"`, one image, `{env}` host files, no `join`;
#   - environments e3 and e4 (role test, host_files true) and e5 (host_files false) on the machine `rehearsal`,
#     and e6 on the machine `prod`;
#   - a probe hook that logs the state.json `state` and the run folder's `state` of the environment being changed.
#
# `load turpin_world; load turpin_jobs_world`, then `world_new` and `jobs_world` in setup.

# jobs_profile [WORKLOAD_LINE]: the profile of the jobs application
jobs_profile() {
  cat <<EOF
application = "acme"

[versions]
stamp = '^app ([0-9]+\.[0-9]+\.[0-9]+) api ([0-9]+\.[0-9]+): (.+)'
stamp_form = "app <X.Y.Z> api <M.N>: <subject>"

[versions.app]
file = "app.toml"
pattern = '^version = "([^"]+)"'

[versions.api]
file = "api.txt"
pattern = '^api = "([^"]+)"'

[versions.bump]
files = ["app.toml"]
required = ["app.toml"]

[versions.deployed]
path = "/health"
field = "app_version"

[release]
tag_prefix = "v"
history_prefixes = ["prod-"]
announcement = "Released in v"
deploy_marker = "[turpin]"
required_checks = ["e2e"]
required_hooks = ["pre-deploy", "save-state", "migrate", "smoke", "restore-state", "release-check"]
overridable = ["milestone", "pre-deploy", "release-check"]

[release.verdict]
source = "status"
poster = "ci-runner"

[turpin]
${1-workload = \"jobs\"}
candidates = "acme/candidates"
releases = "acme/releases"
images = ["server"]
payload_image = "server"
fallback = "stop the jobs, restore the snapshot, run the old script"
${JOBS_EXTRA:-}

[turpin.build]
on = "controller"
login = "docker-config"

[turpin.release]
copy_on = "copier"
copy_login = "docker-config"

[turpin.ephemeral]
user_prefix = "acme-"
home = "/srv/acme"
secrets = ["ACME_SECRET"]

[[turpin.host_files]]
src = "ops/acme-hourly.service"
dest = "/etc/systemd/system/acme-hourly@{env}.service"
mode = "0644"
enable = true

[[turpin.host_files]]
src = "ops/run.sh"
dest = "/opt/acme/{env}/run-{env}.sh"
mode = "0755"
${JOBS_HOST_FILES:-}

[environments.e3]
role = "test"
ssh = "rehearsal"
login = "docker-config"
host_files = true

[environments.e4]
role = "test"
ssh = "rehearsal"
login = "docker-config"
host_files = true

[environments.e5]
role = "test"
ssh = "rehearsal"
login = "docker-config"
host_files = false

[environments.e6]
role = "test"
ssh = "prod"
login = "docker-config"
host_files = true

[environments.preview]
role = "preview"
host = "control-node"
EOF
}

# jobs_world: the work tree becomes the jobs application, committed; the hosts hold the state folders of e3 to e6;
# `turpin host-install` is run for each, as the owner would. SHA is the commit.
jobs_world() {
  cd "$W/work" || return 1
  printf '[Unit]\nDescription=hourly %%i\n' > ops/acme-hourly.service
  printf '#!/bin/sh\necho run\n' > ops/run.sh
  jobs_profile > app-profile.toml
  rm -f docker-compose.yml Caddyfile docker-compose.preview.yml Caddyfile.preview
  mkdir -p "$W/hosts/rehearsal/var/lib/turpin/acme" "$W/hosts/prod/var/lib/turpin/acme"
  host_env rehearsal e3; host_env rehearsal e4; host_env rehearsal e5; host_env prod e6; host_env local preview
  probe_hook
  commit_all "app 0.10.2 api 1.0: jobs"
  local e
  for e in e3 e4 e5 e6 preview; do host_install "$e" || return 1; done
}

host_install() { run d host-install "$1"; [ "$status" -eq 0 ] || { echo "host-install $1: $output" >&2; return 1; }; }

# the machine an environment is on
machine_of() { case "$1" in e6) echo prod ;; preview) echo local ;; *) echo rehearsal ;; esac; }
# erun ENV: the state folder of an environment of the jobs world; rf: its run folder
sf() { host_state_dir "$(machine_of "$1")" "$1"; }
rf() { printf '%s/hosts/%s/var/lib/turpin-run/acme/%s' "$W" "$(machine_of "$1")" "$1"; }
# never CMD...: a test line that fails where CMD succeeds. A bare `! CMD` part-way through a test checks nothing:
# bats runs with `set -e`, which ignores a negated command.
never() { if "$@"; then return 1; fi; }

hroot() { printf '%s/hosts/%s' "$W" "$(machine_of "$1")"; }
current_env() { cat "$(rf "$1")/current.env" 2>/dev/null; }
run_state() { cat "$(rf "$1")/state" 2>/dev/null; }
rec() { jq -r --arg f "$2" '.[$f] // empty' "$(sf "$1")/state.json" 2>/dev/null; }   # ENV FIELD

# the probe hook: each hook's entry is logged with the state.json `state` and the run folder's `state` the host holds
# then, as `probe NAME STATE / RUN-STATE`, in "$HOOKLOG.probe"
probe_hook() {
  local hook line
  line='r="${TURPIN_STATE/\/var\/lib\/turpin\//\/var\/lib\/turpin-run\/}"; echo "probe $name $(jq -r .state "$TURPIN_STATE/state.json") / $(cat "$r/state" 2>/dev/null)" >> "${HOOKLOG}.probe"'
  for hook in pre-deploy save-state migrate smoke restore-state; do
    PROBE_LINE="$line" awk '{print} /^name=/{print ENVIRON["PROBE_LINE"]}' "$W/work/turpin/hooks/$hook" > "$W/work/turpin/hooks/$hook.new"
    mv "$W/work/turpin/hooks/$hook.new" "$W/work/turpin/hooks/$hook"; chmod +x "$W/work/turpin/hooks/$hook"
  done
}
probe_log() { cat "${HOOKLOG}.probe" 2>/dev/null; }

# the docker stub's log of the machine an environment is on
dlog() { cat "$(hroot "$1")/.docker/log" 2>/dev/null; }
compose_calls() { grep -c '^docker compose' <(dlog "$1") || true; }

# retarget WORKLOAD_LINE [EXTRA [HOST_FILES]]: the profile with another `workload` line (and lines for [turpin]), committed
retarget() {
  JOBS_EXTRA="${2:-}" JOBS_HOST_FILES="${3:-}" jobs_profile "$1" > "$W/work/app-profile.toml"
  commit_all "app 0.10.2 api 1.0: profile"
}

# what runs and what is recorded (O1): the containers, the records (without `last_request`) and the run folders
runs() {
  {
    find "$W/hosts" \( -path '*/.docker/compose/*' -o -path '*/turpin-run/*' \) -type f 2>/dev/null | sort | xargs -r sha256sum
    local f
    local norm
    for f in $(cd "$W/hosts" && find . -name state.json | sort); do
      norm="$(jq -cS 'del(.last_request)' "$W/hosts/$f")"; [[ "$norm" == "{}" ]] || printf '%s %s\n' "$f" "$norm"
    done
  } | sha256sum
}

# mkreq_e ENV REF ID [REPEAT]: a deploy request as the controller makes it, for any environment ($W/request.json)
mkreq_e() {
  local cache="$W/request.$1.$2.json"
  if [[ ! -e "$cache" ]]; then
    STUB_SSH_TEE="$cache.new" run d deploy "$1" "$2" --check
    [ "$status" -eq 0 ] || { echo "no request: $output" >&2; return 1; }
    mv "$cache.new" "$cache"
  fi
  jq -c --arg id "$3" --argjson r "${4:-false}" '.check = false | .request_id = $id | .repeat = $r | .lock_wait = (.lock_wait // (if $r then 60 else null end))' "$cache" > "$W/request.json"
}
# mkrb_e ENV ID [REPEAT]: a rollback request ($W/rollback.json)
mkrb_e() {
  jq -nc --arg id "$2" --argjson r "${3:-false}" --arg e "$1" \
    '{request_id:$id,repeat:$r,app:"acme",env:$e,role:"test",login:"docker-config",repo:"acme/candidates",
      lock:null,project:null,pull_timeout:60,wait:null,lock_wait:(if $r then 60 else null end),fallback:"stop the jobs; restore the snapshot"}' > "$W/rollback.json"
}
# hcall ENV KIND [REQUEST_FILE]: the host command run to its end with the request held open (`run`)
hcall() {
  local req="${3:-$W/request.json}"; [[ "$2" == rollback && -z "${3:-}" ]] && req="$W/rollback.json"
  run bash -c "env TURPIN_HOST_ROOT='$(hroot "$1")' '$TURPIN_HOST' $2 acme $1 < <(held-request '$req')"
}
result_of() { grep '^@result ' <<< "${1:-$output}" | tail -1 | sed 's/^@result //'; }
reason_of() { result_of "$@" | jq -r .reason; }
lr() { jq -r ".last_request.$2" "$(sf "$1")/state.json"; }   # ENV FIELD
