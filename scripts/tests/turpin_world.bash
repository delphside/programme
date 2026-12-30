# Shared by scripts/tests/turpin-*.bats: builds, per test, the world the
# turpin tool runs in (test-design.md part 8), with nothing from the network.
#
#   - a git repository "work" with a bare remote, holding a dummy application,
#     "acme": two images, a payload image, stub hooks that log what they are
#     given and exit as each test sets, a second environment `join`, host files;
#   - stubs on PATH for skopeo, docker, ssh, gh, sudo, systemctl, useradd,
#     userdel and curl (scripts/tests/turpin-stubs/), answering from folders;
#   - three "machines" as folders: the controller (`local`), `rehearsal` and
#     `prod`, reached through the ssh stub, each with its own docker state.
#
# `load turpin_world`, then `world_new` in setup.

TURPIN_SRC="$(cd "$BATS_TEST_DIRNAME/../deliver" && pwd)"
TURPIN="$TURPIN_SRC/turpin"
TURPIN_HOST="$TURPIN_SRC/turpin-host"
STUBS_SRC="$(cd "$BATS_TEST_DIRNAME/turpin-stubs" && pwd)"

world_new() {
  W="$BATS_TEST_TMPDIR"
  mkdir -p "$W/gh/fix" "$W/gh/state" "$W/bin" "$W/registry" "$W/hosts/local" "$W/hosts/rehearsal" "$W/hosts/prod" "$W/logs" "$W/gh" "$W/home" "$W/hookctl" "$W/xdg"
  cp "$STUBS_SRC"/* "$W/bin/"
  ln -sf "$TURPIN_HOST" "$W/bin/turpin-host"
  ln -sf "$TURPIN" "$W/bin/turpin"
  export PATH="$W/bin:$PATH"
  export HOME="$W/home" XDG_STATE_HOME="$W/xdg"
  export STUB_REGISTRY="$W/registry" STUB_LOG_DIR="$W/logs" STUB_HOSTS="$W/hosts" STUB_LOCAL_ROOT="$W/hosts/local" STUB_GH="$W/gh"
  export TURPIN_HOST_ROOT="$W/hosts/local" TURPIN_STATE_DIR=/var/lib/turpin
  export TURPIN_REPO="$W/work" TURPIN_GH_REPO=acme/acme TURPIN_WAIT_UNIT=1
  export HOOKLOG="$W/hook.log" HOOKCTL="$W/hookctl"
  export GIT_AUTHOR_NAME=Test GIT_AUTHOR_EMAIL=t@example.test GIT_COMMITTER_NAME=Test GIT_COMMITTER_EMAIL=t@example.test
  export TURPIN_REGISTRY_VALUE="reg.test/ns"
  export STUB_AUTH_ENFORCE=1
  mkdir -p "$HOME/.config/turpin"
  # the builder also holds its removal credential: the compartment that holds candidates, and an API key
  # (the oci stub reads the key's owner from `role=`)
  printf 'TURPIN_REGISTRY=%s\nTURPIN_OCI_COMPARTMENT=ocid1.compartment.oc1..acme\n' "$TURPIN_REGISTRY_VALUE" > "$HOME/.config/turpin/acme.env"
  mkdir -p "$HOME/.oci"; printf '[DEFAULT]\nrole=builder\n' > "$HOME/.oci/config"
  # each skopeo component's own auth file, made once as the owner would
  local c
  for c in controller builder copier; do seed_login "$HOME/.config/turpin/auth/acme/$c.json" "$c"; done
  : > "$HOOKLOG"
  local h
  for h in local rehearsal prod; do
    mkdir -p "$W/hosts/$h/var/lib/turpin/acme"
  done
  host_env local preview; host_env rehearsal rehearsal; host_env prod production
  : > "$W/gh/log"
  git init -q --bare "$W/remote.git"
  git init -q -b main "$W/work"
  git -C "$W/work" remote add origin "$W/remote.git"
  write_app
  cd "$W/work" || return 1
  git add -A && git commit -q -m "app 0.10.2 api 1.0: first" && git push -q origin main
  SHA="$(git rev-parse HEAD)"
  # the machines are installed as an owner would: this writes the root-owned allowlist
  local e
  for e in preview rehearsal production; do "$TURPIN" host-install "$e" >/dev/null 2>&1 || { echo "host-install $e failed" >&2; return 1; }; done
}

# seed_login FILE ROLE: a skopeo login already made into FILE; the stub registry reads ROLE from it.
seed_login() {
  mkdir -p "$(dirname "$1")"
  jq -nc --arg h "${TURPIN_REGISTRY_VALUE%%/*}" --arg r "$2" '{auths:{($h):{auth:$r}}}' > "$1"
}

# host_env HOST ENVNAME: the machine's .env, holding its registry (and a canary secret).
# The machine user's own docker login is the stub's <root>/.docker/login.json: the
# laptop's is the builder's, which preview shares; the VMs' are the hosts' own.
host_env() {
  local d="$W/hosts/$1/var/lib/turpin/acme/$2"
  mkdir -p "$d" "$W/hosts/$1/.docker"
  local role=host; [[ "$1" == local ]] && role=builder
  jq -nc --arg r "$role" '{role:$r}' > "$W/hosts/$1/.docker/login.json"
  printf 'TURPIN_REGISTRY=%s\nCANARY_SECRET=%s\n' "$TURPIN_REGISTRY_VALUE" "${CANARY:-hunter2-canary}" > "$d/.env"
}

# write_app: the dummy application, in the work tree.
write_app() {
  cd "$W/work" || return 1
  mkdir -p turpin/hooks ops
  cat > app-profile.toml <<'EOF'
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
line = '^[-+]version = "[0-9.]+"$'

[ships]
non_shipping = ['docs/']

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
candidates = "acme/candidates"
releases = "acme/releases"
images = ["server", "web"]
payload_image = "server"
join = ["docker-compose.yml", "Caddyfile"]
fallback = "stop the turpin project, restore the snapshot, run the old script"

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
src = "ops/backup.sh"
dest = "/opt/acme/backup.sh"
mode = "0755"

[[turpin.host_files]]
src = "ops/acme-backup.timer"
dest = "/etc/systemd/system/acme-backup.timer"
mode = "0644"
enable = true

[environments.preview]
role = "preview"
host = "control-node"
join = ["docker-compose.preview.yml", "Caddyfile.preview"]

[environments.rehearsal]
role = "rehearsal"
ssh = "rehearsal"
login = "docker-config"
pull_timeout = 60

[environments.production]
role = "production"
ssh = "prod"
login = "docker-config"
url = "http://prod.test"
EOF
  printf 'version = "0.10.2"\n' > app.toml
  printf 'api = "1.0"\n' > api.txt
  printf 'content one\n' > src.txt
  printf 'services: {}\n' > docker-compose.yml
  printf 'services: {preview: {}}\n' > docker-compose.preview.yml
  printf ':80 { respond "acme" }\n' > Caddyfile
  printf ':8080 { respond "preview" }\n' > Caddyfile.preview
  printf '#!/bin/sh\necho backup\n' > ops/backup.sh
  printf '[Timer]\nOnCalendar=daily\n' > ops/acme-backup.timer
  local hook
  for hook in pre-deploy save-state migrate smoke restore-state release-check post-deploy env-create env-destroy; do
    cat > "turpin/hooks/$hook" <<'EOF'
#!/usr/bin/env bash
# A stub hook: logs its name, its TURPIN_* environment and its arguments, then
# exits as $HOOKCTL/<name> says: empty or absent = 0; "N" = exit N; "N COUNT" =
# exit N for the first COUNT calls, then 0; "kill" = kill the parent (a deploy
# interrupted at this step); "hold" = say so in "$ctl.reached" and wait for "$ctl.release"
# (a test acts, such as closing the host's input, while this step runs).
name="$(basename "$0")"
{ echo "== $name $*"; env | grep '^TURPIN_' | grep -v '^TURPIN_REQUEST' | sort; } >> "${HOOKLOG:-/dev/null}"
ctl="${HOOKCTL:-/nonexistent}/$name"
[[ -s "$ctl" ]] || exit 0
read -r mode count < "$ctl"
if [[ "$mode" == kill ]]; then kill -9 "$PPID"; sleep 1; exit 137; fi
if [[ "$mode" == hold ]]; then
  : > "$ctl.reached"
  for _ in $(seq 1 300); do [[ -e "$ctl.release" ]] && exit 0; sleep 0.1; done
  exit 1
fi
if [[ -n "$count" ]]; then
  seen="$ctl.seen"; n=0; [[ -f "$seen" ]] && n="$(cat "$seen")"
  if (( n >= count )); then exit 0; fi
  echo $((n + 1)) > "$seen"
fi
exit "$mode"
EOF
    chmod +x "turpin/hooks/$hook"
  done
}

# commit_all MESSAGE: commit the work tree and push main; SHA is the commit.
commit_all() {
  git -C "$W/work" add -A && git -C "$W/work" commit -q --allow-empty -m "$1" && git -C "$W/work" push -q origin main
  SHA="$(git -C "$W/work" rev-parse HEAD)"
}

# commit_change MESSAGE: a change to src.txt (a new image content), pushed.
commit_change() {
  printf '%s\n' "$1 $RANDOM" > "$W/work/src.txt"
  commit_all "$1"
}

set_version() {   # VERSION: in app.toml (the work tree; not committed)
  printf 'version = "%s"\n' "$1" > "$W/work/app.toml"
}

hook_exit() { printf '%s\n' "$2" > "$HOOKCTL/$1"; rm -f "$HOOKCTL/$1.seen"; }   # NAME "N [COUNT]" | kill
hook_clear() { rm -f "${HOOKCTL:?}/$1" "${HOOKCTL:?}/$1.seen" "${HOOKCTL:?}/$1.reached" "${HOOKCTL:?}/$1.release"; }
hook_hold() { hook_clear "$1"; printf 'hold\n' > "$HOOKCTL/$1"; }   # NAME: the step waits until hook_release
hook_release() { : > "$HOOKCTL/$1.release"; }

# ---- running the tool

d() { ( cd "$W/work" && "$TURPIN" "$@" ); }

build_ok() {      # [REF]: build, expect success
  run d build "${1:-HEAD}"
  # shellcheck disable=SC2154
  [ "$status" -eq 0 ] || { echo "build failed: $output" >&2; return 1; }
}

# ---- reading what the stubs recorded

reg_tag_digest() { cat "$W/registry/reg.test/ns/$1/tags/$2" 2>/dev/null; }   # REPO TAG
cand() { reg_tag_digest acme/candidates "$1"; }                               # SHA-IMAGE
rel() { reg_tag_digest acme/releases "$1"; }
reg_meta() { cat "$W/registry/reg.test/ns/$1/meta/${2#sha256:}.json"; }       # REPO DIGEST

host_state_dir() { printf '%s/hosts/%s/var/lib/turpin/acme/%s' "$W" "$1" "$2"; }   # HOST ENV
# the host's record is state.json (design §11); these read one field of it, empty where absent
host_field() { jq -r --arg f "$3" '.[$f] // empty' "$(host_state_dir "$1" "$2")/state.json" 2>/dev/null; }   # HOST ENV FIELD
host_state() { host_field "$1" "$2" state; }
host_current() { host_field "$1" "$2" current; }
host_previous() { host_field "$1" "$2" previous; }
host_pending() { host_field "$1" "$2" pending; }
host_target() { host_field "$1" "$2" target; }
# host_record_set HOST ENV FILTER [jq args]: edit the record the way a test needs it left
host_record_set() {
  local f filter="$3"; f="$(host_state_dir "$1" "$2")/state.json"; shift 3
  [[ -f "$f" ]] || echo '{}' > "$f"
  jq -c "$@" "$filter" "$f" > "$f.new" && mv "$f.new" "$f"
}

hook_calls() { grep '^== ' "$HOOKLOG" | awk '{print $2}'; }
hook_log_for() { awk -v n="$1" '/^== /{p=($2==n)} p' "$HOOKLOG"; }
gh_log() { cat "$W/gh/log"; }
run_log_latest() { ls -1t "$XDG_STATE_HOME"/turpin/acme/"$1"-*.log | head -1; }
run_log_gates() { jq -r 'select(.event=="gate") | .name' "$(run_log_latest "$1")" | sort -u | tr '\n' ' '; }

# snapshot of everything a refused command must leave alone (outcome O1)
snapshot() {
  {
    (cd "$W/registry" && find . -type f | sort | xargs -r sha256sum)
    (cd "$W/hosts" && find . -path '*/.docker' -prune -o -path '*/log' -prune -o -type f -not -name '.systemctl.log' -not -name '.systemctl.failed' -not -name lock -not -name state.json -print | sort | xargs -r sha256sum 2>/dev/null)
    # a request's temp files (payload.PID, request.PID, note.PID, interrupted.PID) are in the snapshot: a request that
    # ends leaves none, so a leftover is a change
    # the host's record, without `last_request` (a refusal after the lock records itself there,
    # design section 11); a record that is nothing else is no record
    local f norm
    for f in $(cd "$W/hosts" && find . -name state.json | sort); do
      norm="$(jq -cS 'del(.last_request)' "$W/hosts/$f")"
      [[ "$norm" == "{}" ]] || printf '%s %s\n' "$f" "$norm"
    done
    (cd "$W/hosts" && find . -path '*/.docker/compose/*' -type f | sort | xargs -r sha256sum 2>/dev/null)
    git -C "$W/work" for-each-ref
    git -C "$W/remote.git" for-each-ref
    cat "$W/gh/log"
  } 2>/dev/null | sha256sum
}

# ---- a deployed world

deploy_rehearsal() {   # REF [more args]: deploy to rehearsal, off level (the first cycle)
  local ref="$1"; shift
  run d deploy rehearsal "$ref" --off-level "test world" "$@"
}

gh_fixture() { printf '%s\n' "$2" > "$W/gh/fix/$1.json"; }    # NAME JSON
gh_checks() {   # SHA name=state...: the commit statuses the world's verdict source reads (#348)
  local sha="$1"; shift
  local json='[]' kv
  for kv in "$@"; do json="$(jq -c --arg n "${kv%%=*}" --arg c "${kv#*=}" '. += [{context:$n,state:$c,creator:{login:"ci-runner"}}]' <<< "$json")"; done
  gh_fixture "repos_acme_acme_commits_${sha}_statuses" "$json"
}
# The issues are one fixture, an array in REST's shape, which the gh stub serves and
# overlays; the helpers below put an issue in it.
gh_issues_file() { printf '%s/gh/fix/repos_acme_acme_issues.json' "$W"; }

# a work package's test approach, every box ticked (the tests-passed gate reads it)
TESTS_TICKED='## Test approach

### Functional user tests — Preview

- [x] **Claude** — looked at it

### Technical tests — Rehearsal

- [x] **Claude** — ran it
'

# gh_issue N type parent milestone subs route [state]: an issue as GitHub holds it. A
# project's body ticks its tests; its sub-issues are projects, so subs > 0 makes it a
# parent. An existing issue's Project State is kept.
gh_issue() {
  local n="$1" t="$2" p="$3" m="$4" s="$5" r="$6" st="${7:-OPEN}" f body=""
  f="$(gh_issues_file)"; [[ -f "$f" ]] || echo '[]' > "$f"
  [[ "$t" != Project ]] || body="$TESTS_TICKED"
  jq -c --argjson n "$n" --arg t "$t" --arg p "$p" --arg m "$m" --argjson s "$s" --arg r "$r" --arg st "$st" --arg b "$body" '
    ([.[] | select(.number == $n)][0].issue_field_values // [] | map(select(.issue_field_name == "Project State"))) as $kept
    | [.[] | select(.number != $n)] + [{number:$n, title:("issue \($n)"), state:($st | ascii_downcase), body:$b,
        type:(if $t == "" then null else {name:$t} end), milestone:(if $m == "" then null else {title:$m} end),
        parent_issue_url:(if $p == "" then null else "https://api.github.com/repos/acme/acme/issues/\($p)" end),
        sub_issues_summary:{total:$s}, issue_dependencies_summary:{}, labels:[],
        issue_field_values:($kept + (if $r == "" then [] else [{issue_field_name:"Route", single_select_option:{name:$r}}] end))}]' \
    "$f" > "$f.new" && mv "$f.new" "$f"
  jq -nc --argjson n "$n" --argjson s "$s" '[range($s) | {number:($n * 1000 + .), type:{name:"Project"}}]' > "$W/gh/fix/repos_acme_acme_issues_${n}_sub_issues.json"
}
# gh_issue_extra JSON: any other item of the issues listing (a pull request, a filler)
gh_issue_extra() {
  local f; f="$(gh_issues_file)"; [[ -f "$f" ]] || echo '[]' > "$f"
  jq -c --argjson x "$1" '. + [$x]' "$f" > "$f.new" && mv "$f.new" "$f"
}
# gh_milestone TITLE "number|type|parent|subs|route" ...: the only milestone, open, and its open issues are these
gh_milestone() {
  local version="$1"; shift
  rm -f "$W"/gh/state/ms-*
  local f row n t p s r; f="$(gh_issues_file)"; [[ -f "$f" ]] || echo '[]' > "$f"
  jq -c --arg v "$version" 'map(select(.milestone.title != $v or .state != "open"))' "$f" > "$f.new" && mv "$f.new" "$f"
  for row in "$@"; do
    IFS='|' read -r n t p s r <<< "$row"
    gh_issue "$n" "$t" "$p" "$version" "$s" "$r"
  done
  jq -nc --arg v "$version" '[{number:7,title:$v,state:"open"}]' > "$W/gh/fix/repos_acme_acme_milestones.json"
}
# gh_project N [STATE]: a work package whose Project State is STATE
gh_project() {
  local f; f="$(gh_issues_file)"
  jq -c --argjson n "$1" --arg s "${2:-Development}" 'map(if .number == $n then
    .issue_field_values = ((.issue_field_values // []) | map(select(.issue_field_name != "Project State"))
      + [{issue_field_name:"Project State", single_select_option:{name:$s}}]) else . end)' "$f" > "$f.new" && mv "$f.new" "$f"
}

# ---- more helpers

# image_content SHA IMAGE: the content of the layer of the image the registry holds, which the stub's bake
# writes from the build's own working directory (src.txt), as a real image's layer holds its files.
image_content() {
  local c="$W/registry/reg.test/ns/acme/candidates" top man
  top="$(cand "$1-$2")"
  man="$top"
  # an index: its first platform image
  [[ "$(jq -r '.manifests // empty | length' "$c/blobs/${top#sha256:}")" == "" ]] || man="$(jq -r '.manifests[0].digest' "$c/blobs/${top#sha256:}")"
  cat "$c/blobs/$(jq -r '.layers[0].digest' "$c/blobs/${man#sha256:}" | sed 's/^sha256://')"
}

bake_count() { grep -c . "$W/logs/bake.log" 2>/dev/null || echo 0; }

# lock_hold HOST ENV: hold that environment's lock in the background (LOCK_PID).
lock_hold() {
  local f; f="$(host_state_dir "$1" "$2")/lock"; mkdir -p "$(dirname "$f")"
  ( exec 9>>"$f"; flock -n 9 && exec sleep 60 ) &
  LOCK_PID=$!
  sleep 0.3
}
lock_release() { kill "$LOCK_PID" 2>/dev/null; wait "$LOCK_PID" 2>/dev/null || true; }

# drop_timer_from_profile: the profile without the second host file (the timer).
drop_timer_from_profile() {
  awk 'BEGIN{n=0} /^\[\[turpin.host_files\]\]/{n++} n==2 && /^\[environments/{n=3} n!=2{print}' "$W/work/app-profile.toml" > "$W/work/app-profile.new"
  mv "$W/work/app-profile.new" "$W/work/app-profile.toml"
}

# a built and deployed commit: new content, pushed, built, deployed to REHEARSAL (off level)
new_build() {   # MESSAGE -> SHA
  commit_change "${1:-change}"
  build_ok "$SHA" || return 1
}

# the numbers in the host's `docker` compose state for a project
running_digests_of() {   # HOST PROJECT
  local f
  for f in "$W/hosts/$1/.docker/compose/$2".*; do [[ -f "$f" ]] && sed 's/^.*@//' "$f"; done | sort | tr '\n' ' '
}
digests_of() {   # SHA -> sorted candidate digests of both images
  { cand "$1-server"; cand "$1-web"; } | sort | tr '\n' ' '
}

# registry_record VERSION: the record held by the VERSION-record scratch image in releases.
registry_record() {
  local d="$W/registry/reg.test/ns/acme/releases/oci/$1-record" man layer
  man="$(jq -r '.manifests[0].digest' "$d/index.json")"
  layer="$(jq -r '.layers[0].digest' "$d/blobs/sha256/${man#sha256:}")"
  tar -xOf "$d/blobs/sha256/${layer#sha256:}" record.json
}
tag_record() { git -C "$W/remote.git" tag -l "$1" --format='%(contents)'; }   # the annotated tag's message
remote_version() { git -C "$W/remote.git" show main:app.toml | sed -n 's/^version = "\(.*\)"/\1/p'; }

# fake_production VERSION SHA: production's host state as a turpin deploy left it.
# VERSION "" = a build with no record (deployed before the tool).
fake_production() {
  local version="$1" sha="$2" d images record
  d="$(host_state_dir prod production)"
  mkdir -p "$d/deploys/1"
  local ds dw; ds="$(cand "$sha-server" || true)"; dw="$(cand "$sha-web" || true)"   # a commit never built has no digest: any valid one
  [[ -n "$ds" ]] || ds="sha256:$(printf '1%.0s' {1..64})"
  [[ -n "$dw" ]] || dw="sha256:$(printf '2%.0s' {1..64})"
  images="$(jq -nc --arg s "$ds" --arg w "$dw" '{server:$s,web:$w}')"
  if [[ -n "$version" ]]; then
    record="$(jq -nc --arg v "$version" --arg c "$sha" --argjson i "$images" '{record:1,application:"acme",version:$v,commit:$c,images:$i,made:"2026-10-01T00:00:00Z"}')"
  else record=null; fi
  jq -nc --arg sha "$sha" --argjson i "$images" --argjson r "$record" --arg v "$version" \
    '{n:1,sha:$sha,version:$v,images:$i,role:"production",record:$r,join:[],host_files:false,deployed:"2026-10-01T00:00:00Z",smoke:"passed"}' > "$d/deploys/1/meta.json"
  printf 'TURPIN_IMAGE_SERVER=%s/acme/releases@%s\nTURPIN_IMAGE_WEB=%s/acme/releases@%s\n' "$TURPIN_REGISTRY_VALUE" "$ds" "$TURPIN_REGISTRY_VALUE" "$dw" > "$d/deploys/1/turpin.env"
  printf '{"state":"finished","current":1,"installed_host_files":[]}\n' > "$d/state.json"
}

# text_tag TAG COMMIT: a release made before the tool (no JSON message), pushed.
text_tag() {
  git -C "$W/work" tag -a -m "Release ${1#v}" "$1" "$2" && git -C "$W/work" push -q origin "refs/tags/$1"
}

# a commit with a Refs trailer for each number: ref_commit "subject" 12 14
ref_commit() { trailer_commit Refs "$@"; }
# a commit that lands each number finished: land_commit "subject" 12 14
land_commit() { trailer_commit Delivers "$@"; }
trailer_commit() {
  local word="$1" subject="$2"; shift 2
  local trailer="" n
  for n in "$@"; do trailer+="$word #$n"$'\n'; done
  commit_change "$subject"$'\n\n'"$trailer"
}

# release_ready [issues...]: the current SHA built, deployed to rehearsal (off level),
# CI green, and a planned release plan-1 holding the open issues given as "n|type|parent|subs|route".
release_ready() {
  build_ok "$SHA" || return 1
  RSHA="$SHA"
  deploy_rehearsal "$RSHA"
  [ "$status" -eq 0 ] || { echo "deploy failed: $output" >&2; return 1; }
  gh_checks "$RSHA" e2e=success
  gh_milestone plan-1 "$@"
}

# contract_hooks: save-state, migrate and restore-state that do what design §8 says of
# them, on a "database" file $W/data/db: save-state removes any snapshot under
# TURPIN_DEPLOY, takes the snapshot, marks it complete, then removes every snapshot but
# TURPIN_DEPLOY's and TURPIN_CURRENT's; migrate (given no deploy number) appends m<pending> to the database;
# restore-state restores TURPIN_DEPLOY's snapshot if it is complete, else does nothing.
# Each logs as the stub hooks do and follows $HOOKCTL (`1` fails, `kill` kills the step);
# save-state looks at its control after the snapshot is begun and before it is complete.
contract_hooks() {
  local hook
  for hook in save-state migrate restore-state; do
    {
      cat <<'EOF2'
#!/usr/bin/env bash
name="$(basename "$0")"
{ echo "== $name $*"; env | grep '^TURPIN_' | grep -v '^TURPIN_REQUEST' | sort; } >> "${HOOKLOG:-/dev/null}"
data="$(dirname "$HOOKLOG")/data"; mkdir -p "$data/snaps"
ctl() {
  local f="${HOOKCTL:-/nonexistent}/$name" mode count seen n
  [[ -s "$f" ]] || return 0
  read -r mode count < "$f"
  if [[ "$mode" == kill ]]; then kill -9 "$PPID"; sleep 1; exit 137; fi
  if [[ -n "$count" ]]; then
    seen="$f.seen"; n=0; [[ -f "$seen" ]] && n="$(cat "$seen")"
    (( n >= count )) && return 0
    echo $((n + 1)) > "$seen"
  fi
  exit "$mode"
}
EOF2
      case "$hook" in
        save-state) cat <<'EOF2'
rm -rf "${data:?}/snaps/$TURPIN_DEPLOY"
mkdir -p "$data/snaps/$TURPIN_DEPLOY"
if [[ -f "$data/db" ]]; then cp "$data/db" "$data/snaps/$TURPIN_DEPLOY/db"; fi
ctl
touch "$data/snaps/$TURPIN_DEPLOY/complete"
for s in "$data"/snaps/*; do
  [[ "$(basename "$s")" == "$TURPIN_DEPLOY" || "$(basename "$s")" == "${TURPIN_CURRENT:-}" ]] || rm -rf "$s"
done
EOF2
        ;;
        migrate) cat <<'EOF2'
echo "m$(jq -r .pending "$TURPIN_STATE/state.json")" >> "$data/db"
ctl
EOF2
        ;;
        restore-state) cat <<'EOF2'
ctl
s="$data/snaps/$TURPIN_DEPLOY"
if [[ -f "$s/complete" ]]; then
  if [[ -f "$s/db" ]]; then cp "$s/db" "$data/db"; else rm -f "$data/db"; fi
fi
EOF2
        ;;
      esac
    } > "$W/work/turpin/hooks/$hook"
    chmod +x "$W/work/turpin/hooks/$hook"
  done
}
data_db() { cat "$W/data/db" 2>/dev/null | tr '\n' ' '; }   # the "database", on one line
