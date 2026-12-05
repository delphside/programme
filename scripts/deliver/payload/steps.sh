#!/usr/bin/env bash
# steps.sh: the host-side steps of a deploy and a rollback (design §11). Sourced
# by `deploy` and `rollback`, which `turpin-host` starts from the payload taken
# out of the image, with the environment's lock already held. Names no
# application: the profile (profile.json in the payload) and the hooks say.

host_ctx_load() {   # reads the request and the payload's profile into shell variables
  REQ="$TURPIN_REQUEST"
  H_APP="$(jq -r .app "$REQ")"; H_ENV="$(jq -r .env "$REQ")"; H_ROLE="$(jq -r .role "$REQ")"
  H_SHA="$(jq -r '.sha // ""' "$REQ")"; H_VERSION="$(jq -r '.version // ""' "$REQ")"
  # shellcheck disable=SC2034 # lib/common.sh (hook_env_export) reads it
  H_URL="$(jq -r '.url // ""' "$REQ")"
  H_STATE="$ENVDIR"
  # each image by digest, as the compose file and the hooks name it
  if [[ "$(jq -r '.local' "$REQ")" == true ]]; then
    H_IMAGES="$(jq -r '(.images // {}) | to_entries[] | "\(.key)=\(.value)"' "$REQ")"
  else
    H_IMAGES="$(jq -r --arg r "$TURPIN_REGISTRY/$(jq -r '.repo // ""' "$REQ")" '(.images // {}) | to_entries[] | "\(.key)=\($r)@\(.value)"' "$REQ")"
  fi
  PROJECT="$(jq -r '.project // empty' "$REQ")"; PROJECT="${PROJECT:-$H_APP-$H_ENV}"
  PJSON="$PAYLOAD/profile.json"
  jq -e . "$PJSON" >/dev/null 2>&1 || REASON=HOST_PAYLOAD_UNREADABLE die "$PJSON is not valid JSON: repair or restore it, then run turpin rollback ENV again"
  REQUIRED_HOOKS="$(jq -r '(.release.required_hooks // [])[]' "$PJSON" | tr '\n' ' ')"
  OVERRIDABLE="$(jq -r '(.release.overridable // [])[]' "$PJSON" | tr '\n' ' ')"
  HOOKS_DIR="$PAYLOAD/hooks"
  mapfile -t SET_ASIDE < <(jq -r '(.set_aside // [])[] | "\(.gate)\t\(.reason)"' "$REQ")
  OPT_WAIT="$(jq -r '.wait // empty' "$REQ")"
  case "$(jq -r '.host_files' "$REQ")" in
    true) HOST_FILES=1 ;; false) HOST_FILES=0 ;;
    *) case "$H_ROLE" in rehearsal|production) HOST_FILES=1 ;; *) HOST_FILES=0 ;; esac ;;
  esac
  FALLBACK="$(jq -r '.turpin.fallback // "the application has named no fallback"' "$PJSON")"
}

# The host's record is state.json (common.sh's state_get and state_save, the only two
# that touch the file). These read and edit it for this environment.
st()      { state_field "$ENVDIR" "$1"; }        # NAME -> a field's value, empty where absent
st_put()  { state_move "$ENVDIR" "$@"; }         # FILTER [jq args]: one write of the record, and the run folder's `state` in its order (common.sh)
st_installed() { state_get "$ENVDIR" | jq -c '.installed_host_files // []'; }   # the host files `current` installed
st_step() { st_put '.state = $s' --arg s "$1"; } # TEXT: the state alone, as each step writes it

# finished_request MESSAGE: the `last_request` of a request that has passed its pivot or run to
# its end, written in the same write as the state it ends in (design section 11).
finished_request() {
  jq -nc --arg id "$(jq -r .request_id "$REQ")" --arg m "$1" --argjson g "$(gates_from_notes)" \
    '{request_id: $id, outcome: "finished", exit: 0, gates: $g,
      result: {outcome: "ok", type: null, blip: null, reason: "", domain: "turpin", message: $m, metadata: {}, violations: []}}'
}

# next_n: one above the highest folder in deploys/ (1 where there is none). Pruned
# folders keep their meta.json, so a number is never used twice.
next_n() {
  local d n=0 b
  for d in "$ENVDIR"/deploys/*; do
    [[ -d "$d" ]] || continue
    b="$(basename "$d")"
    [[ "$b" =~ ^[0-9]+$ ]] && (( b > n )) && n="$b"
  done
  printf '%s' $((n + 1))
}

drop_dir()    { local d="${1:?}"; [[ -d "$d" ]] && rm -rf -- "$d"; return 0; }

# running_digests: the image digests of the project's running containers (their RepoDigests)
running_digests() {
  local id img
  for id in $(docker ps -q --filter "label=com.docker.compose.project=$PROJECT" 2>/dev/null); do
    img="$(docker inspect --format '{{.Image}}' "$id" 2>/dev/null)" || continue
    docker image inspect "$img" --format '{{json .RepoDigests}}' 2>/dev/null | jq -r '.[]? | sub("^.*@"; "")' || true
    printf '%s\n' "$img"
  done | sort -u
}

# exact_bytes_failed MESSAGE: step 9's check refused: the gate `digests` again, now at step 9 (design §9)
exact_bytes_failed() {
  run_log_event gate "name=digests" "result=refused" "detail=$1"; gate_emit digests refused
  warn "refused at gate digests (the exact-bytes check of step 9): $1"
  note_result gate HOST_DIGEST_REFUSED "refused at gate digests (the exact-bytes check of step 9): $1"
  return 1
}

# verify_images N: the exact-bytes check of step 9 (design §9). A `service` workload's running containers hold every
# digest of the deploy; a `jobs` workload has no container, so each image must be on the host under its digest
# (`docker image inspect REF@DIGEST`, run once for each). Under `--local` either workload's image has the id the
# request names and the commit's revision label.
verify_images() {
  local n="$1" d have missing="" line ref
  if [[ "$(workload_of "$n")" == "$WORKLOAD_JOBS" ]]; then
    while IFS= read -r line; do
      ref="${line#*=}"; [[ -n "$ref" ]] || continue
      if docker image inspect "$ref" >/dev/null 2>&1; then run_log_event check "name=digests" "image=$ref" "result=present"
      else run_log_event check "name=digests" "image=$ref" "result=missing"; missing+="$ref "; fi
    done < "$(deploy_dir "$n")/turpin.env"
    [[ -z "$missing" ]] || { exact_bytes_failed "the images are not on the host under their digests: $missing"; return 1; }
  else
    have="$(running_digests)"
    for d in $(jq -r '.images[]' "$(deploy_dir "$n")/meta.json"); do
      grep -qxF "$d" <<< "$have" || missing+="$d "
    done
    [[ -z "$missing" ]] || { exact_bytes_failed "the running containers do not match the deploy's digests: $missing"; return 1; }
  fi
  if [[ "$(jq -r '.local' "$REQ")" == true ]]; then
    local id rev
    while IFS= read -r line; do
      ref="${line#*=}"; [[ -n "$ref" ]] || continue
      id="$(docker image inspect "$ref" --format '{{.Id}}' 2>/dev/null)" && [[ "$id" == "$ref" ]] \
        || { exact_bytes_failed "the local image $ref is not the image the request names"; return 1; }
      rev="$(docker image inspect "$ref" --format '{{json .Config.Labels}}' 2>/dev/null | jq -r '.["org.opencontainers.image.revision"] // empty')"
      [[ "$rev" == "$H_SHA" ]] || { exact_bytes_failed "the local image $ref carries revision ${rev:-none}, not $H_SHA"; return 1; }
    done < "$(deploy_dir "$n")/turpin.env"
  fi
  return 0
}

# compose_down N: `compose down` for deploy N's project, from its own folder: what a move from a `service` deploy to a
# `jobs` one leaves running, since a `jobs` workload starts and stops nothing (design §11)
compose_down() {
  local outer="$PROJECT" code=0
  PROJECT="$(jq -r --arg p "$H_APP-$H_ENV" '.project // $p' "$(deploy_dir "$1")/meta.json")"
  compose_run "$1" down >/dev/null || code=1
  PROJECT="$outer"
  return "$code"
}

# hook_numbered NAME DEPLOY [CURRENT]: save-state and restore-state are told which deploy they are for
# (design §8), which may not be the one the other hooks of this run are told; `save-state` is also given
# `current`'s number.
hook_numbered() {
  local code=0 outer="${H_DEPLOY:-}"
  H_DEPLOY="$2" H_CURRENT="${3:-}" hook_step "$1" || code=$?
  H_DEPLOY="$outer" H_CURRENT=""
  return "$code"
}

# ------------------------------------------------------------------ host files

root_ops() {   # ARGS...: through the one sudo rule, unless already root
  if [[ "$(id -u)" -eq 0 ]]; then turpin-host root-ops "$@"; else sudo -n turpin-host root-ops "$@"; fi
}

# host_files_list N: the host files deploy N's payload lists, as [{src, dest, mode, enable}], each `dest` with every `{env}`
# replaced by this environment's name; a `src` is read literally (design §11, *Host files per environment*)
host_files_list() {
  jq -c --arg env "$H_ENV" --arg ph "$ENV_PLACEHOLDER" "$JQ_EXPAND_DEST"'[(.turpin.host_files // [])[]
    | {src: .src, dest: (.dest | expand_dest($ph; $env)), mode: (.mode // "0644"), enable: (.enable // false)}]' \
    "$(deploy_dir "$1")/payload/profile.json"
}

# host_files_allowed_gate: a deploy that installs host files finds the line of each, its `dest` with `{env}` expanded,
# its `src` and its mode, on the host's allowlist (design §9, *allowed host files*); one that does not refuses before
# anything is changed, naming the destination, since only `turpin host-install` writes the allowlist
host_files_allowed_gate() {
  local allow src dest mode d s m e missing=""
  if [[ "$HOST_FILES" -ne 1 ]]; then gate_ok allowed-host-files "host files are not installed"; return 0; fi
  allow="$(host_root)/etc/turpin/$H_APP/host_files.allow"
  while IFS=$'\t' read -r src dest mode; do
    [[ -n "$dest" ]] || continue
    local found=0
    if [[ -f "$allow" ]]; then
      while IFS=$'\t' read -r d s m e; do
        if [[ "$d" == "$dest" && "$s" == "$src" && "$m" =~ ^[0-7]+$ && "$mode" =~ ^[0-7]+$ ]] && (( 8#$m == 8#$mode )); then found=1; break; fi
      done < "$allow"
    fi
    [[ $found -eq 1 ]] || missing+="${missing:+ }$dest"
  done < <(jq -r --arg env "$H_ENV" --arg ph "$ENV_PLACEHOLDER" "$JQ_EXPAND_DEST"'(.turpin.host_files // [])[] | [.src, (.dest | expand_dest($ph; $env)), (.mode // "0644")] | @tsv' "$PJSON")
  [[ -z "$missing" ]] || REASON=HOST_FILE_NOT_ALLOWED gate_fail allowed-host-files "$missing is not on the host's allowlist for $H_APP: run turpin host-install $H_ENV, then deploy again"
  gate_ok allowed-host-files
}

# host_files_of N: the host files deploy N installs, as [{dest, enable}], `dest` expanded; none where
# its host_files is false.
host_files_of() {
  local dir; dir="$(deploy_dir "$1")"
  if [[ "$(jq -r '.host_files' "$dir/meta.json")" != true ]]; then printf '[]'; return 0; fi
  host_files_list "$1" | jq -c '[.[] | {dest: .dest, enable: .enable}]'
}

# running_save N: the project's running containers, one id a line, kept in N's folder before
# `save-state` can stop one. A first deploy's restore starts them again where `compose up` never
# ran (design §11, *A restore*).
running_save() { docker ps -q --filter "label=com.docker.compose.project=$PROJECT" > "$(deploy_dir "$1")/running"; }

# restart_running N: start each container N's `running` lists. A container already running is
# started again harmlessly; one that is gone is left, since nothing can start it.
restart_running() {
  local id f; f="$(deploy_dir "$1")/running"
  [[ -f "$f" ]] || return 0
  while read -r id; do
    [[ -n "$id" ]] || continue
    docker start "$id" >/dev/null 2>&1 && continue
    docker inspect "$id" >/dev/null 2>&1 || { warn "container $id is gone, so it is not started again"; continue; }
    return 1
  done < "$f"
  return 0
}

# host_files_before N: which of N's host files are on the host before N installs any, as JSON, kept in
# N's folder, with a copy of each in `host_files_old/` under the source's name. A first deploy's restore
# puts those back and removes only what N put there. A file that cannot be copied fails the deploy.
host_files_before() {
  local src dest enable list="[]" units="{}" old unit on active; old="$(deploy_dir "$1")/host_files_old"
  while IFS=$'\t' read -r src dest enable; do
    [[ -n "$dest" ]] || continue
    [[ -e "$(host_root)$dest" ]] || continue
    mkdir -p "$(dirname "$old/$src")" && cp -p "$(host_root)$dest" "$old/$src" || return 1
    list="$(jq -c --arg d "$dest" '. + [$d]' <<< "$list")"
    if [[ "$enable" == true ]]; then   # a unit the deploy enables and restarts: how it stood is kept
      unit="$(basename "$dest")"; on=false; active=false
      ! systemctl is-enabled --quiet "$unit" 2>/dev/null || on=true
      ! systemctl is-active --quiet "$unit" 2>/dev/null || active=true
      units="$(jq -c --arg u "$unit" --argjson e "$on" --argjson a "$active" '.[$u] = {enabled: $e, active: $a}' <<< "$units")"
    fi
  done < <(host_files_list "$1" | jq -r '.[] | [.src, .dest, (.enable | tostring)] | @tsv')
  printf '%s\n' "$units" > "$(deploy_dir "$1")/host_units_before.json"
  printf '%s\n' "$list" > "$(deploy_dir "$1")/host_files_before.json"
}

# host_files_put_back N: install again each file N overwrote, with the content it had, reload systemd, and
# return each of those units to whether it was enabled and whether it was running. root-ops installs only
# a deploy's own host file at its allowlisted mode, so the copy goes over N's, which a failed N no longer needs.
host_files_put_back() {
  local dir src dest mode f unit on active put=0; dir="$(deploy_dir "$1")"; f="$dir/host_files_before.json"
  [[ -f "$f" ]] || return 0
  while IFS=$'\t' read -r src dest mode; do
    [[ -e "$dir/host_files_old/$src" ]] || continue
    cp "$dir/host_files_old/$src" "$dir/payload/host_files/$src" || return 1
    root_ops install "$dir/payload/host_files/$src" "$dest" "$mode" || return 1
    put=1
  done < <(host_files_list "$1" | jq -r --slurpfile before "$f" '.[] | select(.dest as $d | $before[0] | index($d)) | [.src, .dest, .mode] | @tsv')
  [[ $put -eq 1 ]] || return 0
  root_ops systemctl daemon-reload || return 1
  [[ -f "$dir/host_units_before.json" ]] || return 0
  while IFS=$'\t' read -r unit on active; do
    if [[ "$on" == true ]]; then root_ops systemctl enable "$unit" || return 1; else root_ops systemctl disable "$unit" || return 1; fi
    if [[ "$active" == true ]]; then root_ops systemctl restart "$unit" || return 1; else root_ops systemctl stop "$unit" || return 1; fi
  done < <(jq -r 'to_entries[] | [.key, (.value.enabled | tostring), (.value.active | tostring)] | @tsv' "$dir/host_units_before.json")
}

# host_files_added_by N: N's host files that were not on the host before N: all of N's where
# `host_files_before` never ran (the deploy stopped before step 8), so none.
host_files_added_by() {
  local f; f="$(deploy_dir "$1")/host_files_before.json"
  [[ -f "$f" ]] || { printf '[]'; return 0; }
  host_files_of "$1" | jq -c --slurpfile before "$f" '[.[] | select(.dest as $d | ($before[0] | index($d)) | not)]'
}

# host_files_apply N REMOVE: make the host's installed files N's set (N empty: install
# none), then take away each file of REMOVE ([{dest, enable}]) that N lacks. Safe to run again: an install rewrites
# the file, and a file already gone is done.
host_files_apply() {
  local n="$1" remove="$2" payload dest src mode enable changed=0 mine="[]"
  jq -e 'type == "array"' <<< "$remove" >/dev/null 2>&1 || { warn "cannot tell which host files to remove"; return 1; }
  if [[ -n "$n" ]]; then
    payload="$(deploy_dir "$n")/payload"
    mine="$(host_files_of "$n")"
  fi
  while IFS=$'\t' read -r src dest mode enable; do
    [[ -n "$src" ]] || continue
    [[ "$(jq -r --arg d "$dest" 'any(.[]; .dest == $d)' <<< "$mine")" == true ]] || continue
    root_ops install "$payload/host_files/$src" "$dest" "${mode:-0644}" || return 1
    changed=1
  done < <([[ -z "$n" ]] || host_files_list "$n" | jq -r '.[] | [.src, .dest, .mode, (.enable | tostring)] | @tsv')
  while IFS=$'\t' read -r dest enable; do
    [[ -n "$dest" ]] || continue
    [[ "$(jq -r --arg d "$dest" 'any(.[]; .dest == $d)' <<< "$mine")" != true ]] || continue
    [[ -e "$(host_root)$dest" ]] || continue
    if [[ "$enable" == true ]]; then
      root_ops systemctl stop "$(basename "$dest")" || { warn "cannot stop $(basename "$dest"), which this deploy no longer carries"; return 1; }
      root_ops systemctl disable "$(basename "$dest")" || { warn "cannot disable $(basename "$dest"), which this deploy no longer carries"; return 1; }
    fi
    root_ops rm "$dest" || return 1
    changed=1
  done < <(jq -r '.[] | [.dest, (.enable | tostring)] | @tsv' <<< "$remove")
  if [[ $changed -eq 1 ]]; then
    root_ops systemctl daemon-reload || return 1
    while IFS=$'\t' read -r dest enable; do
      [[ "$enable" == true ]] || continue
      root_ops systemctl enable "$(basename "$dest")" || return 1
      root_ops systemctl restart "$(basename "$dest")" || return 1
    done < <(jq -r '.[] | [.dest, (.enable | tostring)] | @tsv' <<< "$mine")
  fi
  return 0
}

# ------------------------------------------------------------------ restore

# restore: put `current`, the last finished deploy, back after the deploy `pending` (design
# §11). The state stays as it is until the one write that ends it. It acts as the workload of the deploy it ends on
# (`current`'s): a `service` one is started again by `compose up`, a `jobs` one has nothing to start, and where it
# leaves a `service` deploy (`pending`) for it, that deploy's project is brought down. It writes `current.env` from
# `current`, before the end write, and a first deploy's restore removes it. Returns 1 when the
# restore itself failed: the state is then `failed: the restore did not complete`, with
# `pending` and `target` kept, so nothing deploys over it until `turpin rollback` runs
# the restore again.
restore() {
  local cur pend pend_wl
  cur="$(st current)"; pend="$(st pending)"
  [[ -n "$pend" ]] || { warn "there is no deploy under way to restore from"; note F; note_result error HOST_RESTORE_FAILED "there is no deploy under way to restore from"; return 1; }
  restore_failed() { warn "$1"; note F; note_result error HOST_RESTORE_FAILED "$1"; st_put '.state = "failed: the restore did not complete"'; return 1; }
  if [[ -d "$(deploy_dir "$pend")/payload/hooks" ]]; then HOOKS_DIR="$(deploy_dir "$pend")/payload/hooks"; fi
  pend_wl="$(workload_of "$pend")"
  # each step is run only if the one before it worked: `current`'s build is never started
  # on data that was not restored
  hook_numbered restore-state "$pend" || { restore_failed "restore-state failed; the saved state may need restoring by hand"; return 1; }
  if [[ -z "$cur" ]]; then
    # a first deploy: nothing to go back to, and what was there before it stays. Where `compose up`
    # ran, its containers are stopped; where it never did, the old ones are untouched, less any that
    # `save-state` stopped, which are started again. A `jobs` deploy wrote neither `compose-up` nor `running`:
    # it started and stopped nothing. Only the host files this deploy put there are removed.
    if [[ "$pend_wl" == "$WORKLOAD_JOBS" ]]; then
      # shellcheck disable=SC2034 # payload/deploy and payload/rollback say it
      FIRST_DEPLOY_RESTORED="nothing that runs was changed"
    elif [[ -e "$(deploy_dir "$pend")/compose-up" ]]; then
      compose_down "$pend" || { restore_failed "stopping the failed deploy's containers failed"; return 1; }
      # shellcheck disable=SC2034 # payload/deploy and payload/rollback say it
      FIRST_DEPLOY_RESTORED="the new containers are stopped"
    else
      restart_running "$pend" || { restore_failed "starting the containers the deploy stopped failed"; return 1; }
      # shellcheck disable=SC2034 # payload/deploy and payload/rollback say it
      FIRST_DEPLOY_RESTORED="the new containers were never started, and any the deploy stopped are running again"
    fi
    host_files_apply "" "$(host_files_added_by "$pend")" || { restore_failed "removing the host files the failed deploy added failed"; return 1; }
    host_files_put_back "$pend" || { restore_failed "putting back the host files the failed deploy overwrote failed"; return 1; }
    run_current_env_remove "$ENVDIR" || { restore_failed "removing current.env failed"; return 1; }
    st_put 'del(.pending, .target) | .state = "failed, no previous deploy"' || { restore_failed "recording the restore failed"; return 1; }
    return 0
  fi
  host_files_apply "$cur" "$(host_files_of "$pend")" || { restore_failed "reinstalling the last good host files failed"; return 1; }
  if [[ "$(workload_of "$cur")" == "$WORKLOAD_SERVICE" ]]; then
    compose_run "$cur" up -d --no-build --remove-orphans >/dev/null || { restore_failed "bringing the last good deploy back failed"; return 1; }
  elif [[ "$pend_wl" == "$WORKLOAD_SERVICE" ]]; then
    compose_down "$pend" || { restore_failed "stopping the failed deploy's containers failed"; return 1; }
  fi
  run_current_env_write "$ENVDIR" "$cur" || { restore_failed "writing current.env for the last good deploy failed"; return 1; }
  st_put 'del(.pending, .target) | .state = "restored"' || { restore_failed "recording the restore failed"; return 1; }
}

# ------------------------------------------------------------------ pruning, after the pivot

# prune_host_images: keep the current, previous and pending sets of every environment on
# this host (and of every application), and the images of every request that is running on it; remove the rest. Only images from the registry
# are considered, so a local image such as a fallback's `:latest` is never touched.
prune_host_images() {
  local keep="" line repo digest id f st n state_root rc=0
  state_root="$(dirname "$(dirname "$ENVDIR")")"
  for st in "$state_root"/*/*/; do
    [[ -d "$st" ]] || continue
    if [[ -n "$(state_layout_what "${st%/}")" ]]; then warn "the image prune skips ${st%/}, in the Bash turpin's layout: its images are not kept"; continue; fi
    for n in $(state_get "${st%/}" | jq -r '[.current, .previous, .pending] | map(select(. != null)) | .[]'); do
      f="${st%/}/deploys/$n/meta.json"
      [[ -f "$f" ]] && keep+="$(jq -r '.images[]?' "$f")"$'\n'
    done
    # a request still running on this host has pulled its images at step 3 and records them in `meta.json` only at
    # step 6: its `request.PID` names them, and a process that is live is judged as the cleanup judges it
    for f in "${st%/}"/request.*; do
      [[ -f "$f" ]] || continue
      n="${f##*/request.}"
      [[ "$n" =~ ^[0-9]+$ ]] && proc_live "${st%/}" "$n" && keep+="$(jq -r '.images[]?' "$f" 2>/dev/null)"$'\n'
    done
  done
  while read -r line; do
    [[ -n "$line" ]] || continue
    read -r repo digest id <<< "$line"
    [[ "$repo" == "$TURPIN_REGISTRY/"* ]] || continue
    grep -qxF "$digest" <<< "$keep" && continue
    # an image already gone is done: only one still there after the rmi is a failure
    docker rmi "${repo%:*}@$digest" >/dev/null 2>&1 || {
      if docker image inspect "${repo%:*}@$digest" >/dev/null 2>&1; then warn "cannot remove the image ${repo%:*}@$digest"; rc=1; fi
    }
  done < <(docker image ls --digests --format '{{.Repository}}:{{.Tag}} {{.Digest}} {{.ID}}' 2>/dev/null)
  : "${id:-}"
  return "$rc"
}

# prune_deploys: each deploy folder other than the current and previous is cut to its
# meta.json, the whole record of what the host tried; one without a meta.json is removed.
prune_deploys() {
  local d n cur prev rc=0
  cur="$(st current)"; prev="$(st previous)"
  for d in "$ENVDIR"/deploys/*; do
    [[ -d "$d" ]] || continue
    n="$(basename "$d")"
    [[ "$n" == "$cur" || "$n" == "$prev" ]] && continue
    if [[ -f "$d/meta.json" ]]; then
      find "$d" -mindepth 1 ! -path "$d/meta.json" -delete || rc=1
    else
      rm -rf -- "$d" || rc=1
    fi
  done
  return "$rc"
}
