#!/usr/bin/env bash
# common.sh: what `turpin`, `turpin-host` and the payload's steps share.
# Sourced, never executed. Design: records/2.5-changes/programme-tooling/117-generic-deliver-tool/design.md
#
# It holds: messages and exits, the run log, the gates a host reports, the way a
# request sets one aside, and the hook runner. It names no application and no
# machine. The client's own are in `turpinlib`.

# Exit codes (design §6): 0 done; 1 refused or failed; 3 live, a later step failed.
EXIT_REFUSED=1
EXIT_FUNDAMENTAL=2
# shellcheck disable=SC2034  # read by payload/deploy, which sources this file
EXIT_PARTIAL=3

TURPIN_CMD="${TURPIN_CMD:-turpin}"
RUN_LOG="${RUN_LOG:-}"
SET_ASIDE=()        # "gate<TAB>reason"

EXIT_BLIP=75
EXIT_INTERRUPTED=130

# The request's notes (design section 11, the last request): on a host, turpin-host sets
# TURPIN_NOTE to a file of the running request's, and the payload's steps inherit it. One
# line each, tab separated: what the person was told (O), the gates run (G NAME RESULT) and
# the reason of the latest stop (R KIND REASON MESSAGE, KIND `gate` or `error`; F marks a
# restore that failed). turpin-host reads them once, at the end, to record the outcome and to
# send the controller the result object. Without TURPIN_NOTE nothing is noted.
note() { [[ -n "${TURPIN_NOTE:-}" ]] || return 0; local IFS=$'\t'; printf '%s\n' "$*" >> "$TURPIN_NOTE" 2>/dev/null || true; }
note_result() { note R "$1" "$2" "$(printf '%s' "$3" | tr '\t\n' '  ')"; }   # KIND REASON MESSAGE

# A write that fails (the connection dropped) is the end of the request's input, taken as an
# interruption at the next look, not as an error (design section 6).
input_ended() { if on_host; then : > "$TURPIN_INTERRUPT_FILE" 2>/dev/null || true; fi; return 0; }
say()  { printf '%s\n' "$*" || input_ended; note O "$(printf '%s' "$*" | tr '\t\n' '  ')"; }
warn() { printf '%s: %s\n' "$TURPIN_CMD" "$*" >&2 || input_ended; }
# A stop's reason is a member of the `Reason` enumeration in turpinlib/model.py, named for
# one call by a `REASON=` before `die`, `gate_fail` or `fundamental`; without one, the stop has the type's general reason.
die()  { warn "$*"; note_result error "${REASON:-HOST_REFUSED}" "$*"; exit "$EXIT_REFUSED"; }

# fundamental MESSAGE: stopped by a technical error that only a person can put right (exit 2).
fundamental() { warn "$*"; note_result error "${REASON:-HOST_FUNDAMENTAL}" "$*"; exit "$EXIT_FUNDAMENTAL"; }

# blip_stop MESSAGE: stopped by a blip, to try again later (exit 75).
blip_stop() { warn "$*"; note_result error "${REASON:-HOST_BLIP}" "$*"; exit "$EXIT_BLIP"; }

# unexpected_stop MESSAGE: stopped by something that was not expected, to raise as an issue (exit 70).
unexpected_stop() { warn "$*"; note_result error "${REASON:-HOST_UNEXPECTED}" "$*"; exit 70; }

# The notes, read at the end of a request (design section 11, the last request).
# result_from_notes CODE: the request's result object, docs/1.10's, from the exit status and
# the latest stop's reason noted.
result_from_notes() {
  [[ -f "${TURPIN_NOTE:-}" ]] || { printf '{}'; return 0; }
  jq -Rnc --argjson code "$1" '
    [inputs | split("\t")] as $n
    | ([$n[] | select(.[0] == "R")] | last) as $r
    | ([$n[] | select(.[0] == "O")] | last) as $o
    | (if $code == 0 then {outcome: "ok", type: null, blip: null, reason: "", message: ($o[1] // "")}
       else ({"1": "business", "2": "technical", "3": "technical", "75": "technical", "130": "technical"}[($code | tostring)] // "unexpected") as $t
         | {outcome: (if $code == 3 then "error" else "fatal" end), type: $t,
            blip: (if $t == "technical" then ($code == 75 or $code == 130) else null end),
            reason: ($r[2] // ({"1": "HOST_REFUSED", "2": "HOST_FUNDAMENTAL", "3": "HOST_PRUNE_FAILED", "75": "HOST_BLIP", "130": "HOST_INTERRUPTED"}[($code | tostring)] // "HOST_UNEXPECTED")),
            message: ($r[3] // "the host stopped with exit \($code)")}
       end)
    + {domain: "turpin", metadata: {}, violations: []}' < "$TURPIN_NOTE"
}
# gates_from_notes: the gates the request ran, as [{name, result}].
gates_from_notes() {
  [[ -f "${TURPIN_NOTE:-}" ]] || { printf '[]'; return 0; }
  jq -Rnc '[inputs | split("\t") | select(.[0] == "G") | {name: .[1], result: .[2]}]' < "$TURPIN_NOTE"
}
# notes_refusal_kind: `refused` where the latest stop was a gate's and no restore failed, else `failed`.
notes_refusal_kind() {
  [[ -f "${TURPIN_NOTE:-}" ]] || { printf failed; return 0; }
  jq -Rnr '[inputs | split("\t")] as $n
    | if any($n[]; .[0] == "F") then "failed"
      elif ([$n[] | select(.[0] == "R")] | last | .[1]) == "gate" then "refused" else "failed" end' < "$TURPIN_NOTE"
}

# on_host: running as turpin-host or its payload, which look for an interruption.
on_host() { [[ -n "${TURPIN_INTERRUPT_FILE:-}" ]]; }
# interrupted_now: the request's input has ended (design section 6, Interruption): the
# watcher wrote the request's own file, keyed by turpin-host's process id.
interrupted_now() { on_host && [[ -e "$TURPIN_INTERRUPT_FILE" ]]; }
# interrupt_stop WHERE: starts no further step; exit 130.
interrupt_stop() {
  warn "interrupted $1: no further step is started"
  note_result error HOST_INTERRUPTED "interrupted $1: no further step is started"
  exit "$EXIT_INTERRUPTED"
}
# look_for_interruption WHERE: stops if the input has ended.
look_for_interruption() { ! interrupted_now || interrupt_stop "$1"; }
# wait_unit: one wait of the `--wait` clock (TURPIN_WAIT_UNIT seconds, 60 by default), in
# slices of one second with a look at each.
wait_unit() {
  local unit="${TURPIN_WAIT_UNIT:-60}" i
  for (( i = 0; i < unit; i++ )); do sleep 1; if interrupted_now; then return 1; fi; done
  return 0
}

need_jq() { command -v jq >/dev/null 2>&1 || die "jq is required"; }

now_utc() { date -u +%Y-%m-%dT%H:%M:%SZ; }

# ---------------------------------------------------------------- run log

# run_log_start APP COMMAND [ARGS...]: one file per run on this machine, newest
# last, the last 20 per command kept. Identifiers only: never a secret.
run_log_start() {
  local app="$1" cmd="$2"; shift 2
  local dir="${TURPIN_LOG_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/turpin}/$app"
  mkdir -p "$dir" 2>/dev/null || { RUN_LOG=""; return 0; }
  RUN_LOG="$dir/$cmd-$(date -u +%Y%m%dT%H%M%S).$$.log"
  : > "$RUN_LOG"
  run_log_event start "args=$*"
  # shellcheck disable=SC2012
  ls -1t "$dir"/"$cmd"-*.log 2>/dev/null | tail -n +21 | while read -r old; do rm -f "$old"; done
  trap '_run_log_exit $?' EXIT
}
# A caller that needs its own exit work calls _run_log_exit last.

_run_log_exit() {
  local code="$1"
  run_log_event exit "code=$code"
}

run_log_event() {   # EVENT [key=value...]
  [[ -n "$RUN_LOG" ]] || return 0
  local event="$1"; shift
  local args=(--arg t "$(now_utc)" --arg event "$event")
  local expr='{t:$t,event:$event}'
  local pair key
  for pair in "$@"; do
    key="${pair%%=*}"
    args+=(--arg "k_$key" "${pair#*=}")
    expr+=" + {\"$key\": \$k_$key}"
  done
  jq -nc "${args[@]}" "$expr" >> "$RUN_LOG" 2>/dev/null || true
}

# ---------------------------------------------------------------- gates

# On a host the controller reads the gate lines from stderr (GATE_EMIT=1).
gate_emit() {
  note G "$1" "$2"
  [[ "${GATE_EMIT:-0}" != 1 ]] || printf '@gate %s %s\n' "$1" "$2" >&2 || input_ended
}

gate_ok() {        # NAME [detail]
  run_log_event gate "name=$1" "result=passed" "detail=${2:-}"
  gate_emit "$1" passed
}

gate_fail() {      # NAME message
  run_log_event gate "name=$1" "result=refused" "detail=$2"
  gate_emit "$1" refused
  warn "refused at gate $1: $2"
  note_result gate "${REASON:-HOST_GATE_REFUSED}" "refused at gate $1: $2"
  exit "$EXIT_REFUSED"
}

# gate_blip NAME message: a gate that could not be passed for now: refused as a blip (exit 75).
gate_blip() {
  run_log_event gate "name=$1" "result=refused" "detail=$2"
  gate_emit "$1" refused
  warn "refused at gate $1: $2"
  note_result gate "${REASON:-HOST_BLIP}" "refused at gate $1: $2"
  exit "$EXIT_BLIP"
}

# gate_set_aside NAME: true when --set-aside named this gate and the profile
# allows it (OVERRIDABLE is the profile's [release].overridable). Records it.
gate_set_aside() {
  local name="$1" entry
  for entry in "${SET_ASIDE[@]}"; do
    [[ "${entry%%$'\t'*}" == "$name" ]] || continue
    case " ${OVERRIDABLE:-} " in
      *" $name "*) ;;
      *) return 1 ;;
    esac
    run_log_event gate "name=$name" "result=set-aside" "reason=${entry#*$'\t'}"
    gate_emit "$name" set-aside
    SET_ASIDE_USED+=("$entry")
    return 0
  done
  return 1
}
SET_ASIDE_USED=()

set_aside_requested() {   # NAME: was it named at all (overridable or not)?
  local entry
  for entry in "${SET_ASIDE[@]}"; do [[ "${entry%%$'\t'*}" == "$1" ]] && return 0; done
  return 1
}

# The minutes a hook that says "not yet" is waited for: the request's `wait`, set by the payload's steps.
OPT_WAIT=""

# ---------------------------------------------------------------- hooks

HOOK_NOT_YET=75

# hook_env_export: the variables a hook receives (design §8), exported in hook_run's subshell. The caller sets
# H_APP H_ENV H_ROLE H_SHA H_VERSION H_STATE H_URL and H_IMAGES (name=ref lines).
hook_env_export() {
  export TURPIN_APP="$H_APP" TURPIN_ENV="$H_ENV" TURPIN_ROLE="$H_ROLE"
  export TURPIN_SHA="$H_SHA" TURPIN_VERSION="$H_VERSION" TURPIN_STATE="$H_STATE" TURPIN_URL="${H_URL:-}"
  # the deploy a hook is part of, from step 7 on (design §8): the caller sets H_DEPLOY, and the
  # folder and the Compose command line follow from it, in one place (`compose_line`). H_CURRENT
  # is `save-state`'s alone.
  if [[ -n "${H_DEPLOY:-}" ]]; then
    local dir line
    dir="$(deploy_dir "$H_DEPLOY")"
    export TURPIN_DEPLOY="$H_DEPLOY" TURPIN_DEPLOY_DIR="$dir"
    # a `jobs` workload has no Compose, so its hooks are given no command line to run it (design §8)
    if [[ "$(workload_of "$H_DEPLOY")" == "$WORKLOAD_SERVICE" ]]; then line="$(compose_line "$H_DEPLOY")"; export TURPIN_COMPOSE="$line"; else unset TURPIN_COMPOSE; fi
  else
    unset TURPIN_DEPLOY TURPIN_DEPLOY_DIR TURPIN_COMPOSE
  fi
  if [[ -n "${H_CURRENT:-}" ]]; then export TURPIN_CURRENT="$H_CURRENT"; else unset TURPIN_CURRENT; fi
  local line name
  while IFS='=' read -r name line; do
    [[ -n "$name" ]] || continue
    name="$(printf '%s' "$name" | tr 'a-z-' 'A-Z_')"
    export "TURPIN_IMAGE_$name=$line"
  done <<< "${H_IMAGES:-}"
  # a rollback's request names no images: the deploy a hook is part of says which it runs (the images of `turpin.env`)
  if [[ -n "${H_DEPLOY:-}" && -f "$TURPIN_DEPLOY_DIR/turpin.env" ]]; then
    while IFS='=' read -r name line; do
      [[ "$name" == TURPIN_IMAGE_* ]] && export "$name=$line"
    done < "$TURPIN_DEPLOY_DIR/turpin.env"
  fi
}

# hook_run NAME: run hooks/NAME from $HOOKS_DIR. Returns the hook's own exit code
# (0 passed, 75 not yet, other refused). A missing hook is a no-op (0) unless it
# is in REQUIRED_HOOKS, where missing or not executable refuses (exit 1 via die).
hook_run() {
  local name="$1" path="${HOOKS_DIR:-/nonexistent}/$1" required=0
  case " ${REQUIRED_HOOKS:-} " in *" $name "*) required=1 ;; esac
  if [[ ! -e "$path" ]]; then
    [[ $required -eq 0 ]] && { run_log_event hook "name=$name" "result=absent"; return 0; }
    run_log_event hook "name=$name" "result=missing-required"
    HOOK_REFUSAL="required hook $name is missing"; HOOK_REFUSAL_REASON=HOOK_MISSING; return 1
  fi
  if [[ ! -x "$path" ]]; then
    if [[ $required -eq 1 ]]; then
      run_log_event hook "name=$name" "result=not-executable"
      HOOK_REFUSAL="required hook $name is not executable"; HOOK_REFUSAL_REASON=HOOK_NOT_EXECUTABLE; return 1
    fi
    run_log_event hook "name=$name" "result=not-executable-optional"
    return 0
  fi
  # The variables go to the hook alone, in a subshell: left in the deploy's own environment,
  # TURPIN_IMAGE_* would outrank `turpin.env` in every later `compose`, so a restore would start
  # the previous deploy's compose files with the refused deploy's images.
  local code=0
  ( hook_env_export && exec "$path" </dev/null ) || code=$?
  run_log_event hook "name=$name" "result=exit-$code"
  return "$code"
}
HOOK_REFUSAL=""
HOOK_REFUSAL_REASON=""

# hook_gate NAME: a hook that is a gate. With --wait, 75 retries each minute.
# A set-aside hook (profile-overridable, named by --set-aside) is passed on.
hook_gate() {
  # one --wait budget covers the lock and this hook: what the lock used is spent
  local name="$1" code=0 waited="${TURPIN_WAIT_USED:-0}" limit="${OPT_WAIT:-}"
  while :; do
    look_for_interruption "before hook $name"
    code=0; hook_run "$name" || code=$?
    [[ $code -eq 0 ]] && { gate_ok "$name"; return 0; }
    if [[ -n "$HOOK_REFUSAL" ]]; then
      REASON="$HOOK_REFUSAL_REASON" gate_fail "$name" "$HOOK_REFUSAL"
    fi
    if [[ $code -eq $HOOK_NOT_YET && -n "$limit" ]]; then
      if (( waited >= limit )); then
        hook_not_yet "$name" "still not yet after waiting $limit minute(s) for hook $name"
      fi
      if ! wait_unit; then interrupt_stop "while waiting for hook $name"; fi
      waited=$((waited + 1)); continue
    fi
    if gate_set_aside "$name"; then return 0; fi
    if set_aside_requested "$name"; then
      REASON=HOOK_REFUSED gate_fail "$name" "hook $name refused (exit $code) and the profile does not list it in overridable"
    fi
    if [[ $code -eq $HOOK_NOT_YET ]]; then hook_not_yet "$name" "hook $name says not yet (exit 75); use --wait to wait"; fi
    REASON=HOOK_REFUSED gate_fail "$name" "hook $name refused (exit $code)"
  done
}

# hook_not_yet NAME MESSAGE: on a host a hook's `not yet` that is not waited for any further is a
# blip (exit 75, the request recorded interrupted, to be run again); elsewhere it refuses.
hook_not_yet() {
  if on_host; then REASON=HOOK_NOT_YET gate_blip "$1" "$2"; else gate_fail "$1" "$2"; fi
}

# hook_step NAME: a step; any non-zero exit is a failure the caller handles.
hook_step() {
  local code=0
  hook_run "$1" || code=$?
  [[ -z "$HOOK_REFUSAL" ]] || { warn "$HOOK_REFUSAL"; return 1; }
  return "$code"
}

# ---------------------------------------------------------------- compose

# Compose runs as the deploy does, from one place: the project name, `--project-directory` the
# deploy's folder, the host's `.env` then `turpin.env`, and the deploy's joined compose files
# (design §11). The deploy, a hook's TURPIN_COMPOSE and `turpin-host compose` all take it from here.
# They need ENVDIR (the state folder) and PROJECT.
deploy_dir()  { printf '%s/deploys/%s' "${ENVDIR:?}" "$1"; }

# The workload of deploy N, from its own meta.json: each step of a deploy acts as the workload of the deploy it
# applies to, a restore or a rollback as that of the deploy it ends on, and a command outside a deploy as
# `current`'s (design §11). A deploy that recorded none, or a folder with no meta.json, is a `service` one.
WORKLOAD_SERVICE=service
WORKLOAD_JOBS=jobs
# workload_from_profile: the workload a profile on standard input names; absent is the default, `service`
workload_from_profile() { jq -r --arg d "$WORKLOAD_SERVICE" '.turpin.workload // $d'; }
workload_of() {   # N
  local w; w="$(jq -r '.workload // empty' "$(deploy_dir "$1")/meta.json" 2>/dev/null || true)"
  printf '%s' "${w:-$WORKLOAD_SERVICE}"
}

compose_args() {  # N -> prints the base arguments for the deploy folder, NUL separated
  local dir; dir="$(deploy_dir "$1")"
  local args=(compose -p "$PROJECT" --project-directory "$dir")
  [[ -f "$ENVDIR/.env" ]] && args+=(--env-file "$ENVDIR/.env")
  args+=(--env-file "$dir/turpin.env")
  local f
  while read -r f; do
    case "$f" in *.yml|*.yaml) args+=(-f "$dir/$f") ;; esac
  done < <(jq -r '.join[]' "$dir/meta.json")
  printf '%s\0' "${args[@]}"
}
compose_run() {   # N ARGS...
  local n="$1"; shift
  local base=() a
  while IFS= read -r -d '' a; do base+=("$a"); done < <(compose_args "$n")
  docker "${base[@]}" "$@"
}
# compose_line N: the same as one command line, each word quoted for the shell (a hook runs it
# with `eval "$TURPIN_COMPOSE" ARGS` or `bash -c`).
compose_line() {
  local a line="docker"
  while IFS= read -r -d '' a; do line+=" $(printf '%q' "$a")"; done < <(compose_args "$1")
  printf '%s' "$line"
}

# ---------------------------------------------------------------- small helpers

# image_var NAME: TURPIN_IMAGE_<NAME> for the compose file's ${...}.
image_var() { printf 'TURPIN_IMAGE_%s' "$(printf '%s' "$1" | tr 'a-z-' 'A-Z_')"; }

# ---------------------------------------------------------------- the host's record

# state.json is the host's whole record (design §11): state, current, previous,
# pending, target, installed_host_files and last_request, a field absent where it
# has no value. Two functions touch the file, so the layout lives in one place:
# state_get reads it whole and state_save replaces it whole, by a write and a
# rename. state_put is the edit of one write: a jq filter over the record read.

state_file() { printf '%s/state.json' "${1:?}"; }

state_get_raw() {   # ENVDIR: the record as written, empty where there is none
  local f; f="$(state_file "$1")"
  if [[ -f "$f" ]]; then cat "$f"; fi
}

state_get() {   # ENVDIR: the record, {} where the host has none
  local raw; raw="$(state_get_raw "$1")"
  if [[ -n "$raw" ]]; then printf '%s\n' "$raw"; else printf '{}\n'; fi
}

state_save() {  # ENVDIR JSON: the record, replaced whole by rename; "" removes it (none)
  local f tmp; f="$(state_file "$1")"
  if [[ -z "$2" ]]; then rm -f -- "$f"; return 0; fi
  tmp="$(mktemp "$f.XXXXXX")"
  printf '%s\n' "$2" > "$tmp"
  mv -f -- "$tmp" "$f"
}

state_put() {   # ENVDIR FILTER [jq args...]: one write of the record the filter makes of the one read
  local envdir="$1" filter="$2" new; shift 2
  new="$(state_get "$envdir" | jq -c "$@" "$filter")"
  state_save "$envdir" "$new"
}

state_field() { state_get "$1" | jq -r --arg f "$2" '.[$f] // empty'; }   # ENVDIR NAME

# state_layout_what ENVDIR: what marks a folder as the Bash turpin's layout (a `state` file or a
# `current` link, and no state.json), empty where it is not.
state_layout_what() {
  local envdir="$1"
  [[ ! -f "$(state_file "$envdir")" ]] || return 0
  if [[ -e "$envdir/state" ]]; then printf 'the file %s/state' "$envdir"
  elif [[ -L "$envdir/current" ]]; then printf 'the link %s/current' "$envdir"; fi
  return 0
}

# state_layout_check ENVDIR: such a folder is refused, exit 2: nothing says what it ran.
state_layout_check() {
  local envdir="$1" what
  what="$(state_layout_what "$envdir")"
  [[ -z "$what" ]] || REASON=STATE_LAYOUT_BASH fundamental "$what is the Bash turpin's layout and there is no state.json: nothing says what it ran, so clear $envdir's state by hand"
}

# state_layout_check_all DIR...: the same for each environment folder given.
state_layout_check_all() {
  local d
  for d in "$@"; do
    [[ -d "$d" ]] || continue
    state_layout_check "${d%/}"
  done
}

# state_admits_deploy STATE: the state gate of design §9 and §11's table.
state_admits_deploy() {
  case "$1" in ""|"preparing: "*|finished|restored|"failed, no previous deploy") return 0 ;; *) return 1 ;; esac
}

host_root() { printf '%s' "${TURPIN_HOST_ROOT:-}"; }

# ---------------------------------------------------------------- environment names

# An environment's name is a path component of its state folder and run folder and of a host file's
# destination (design §11, *Host files per environment*), so it holds no `/` or `..`. A bad name in a
# profile is the controller's fundamental error (exit 2); one given as an argument is a usage error here.
# (the one definition: `turpinlib/settings.py` reads this line, as it reads `ENV_PLACEHOLDER` and `WORKLOAD_SERVICE`)
ENV_NAME_PATTERN='[a-z0-9][a-z0-9-]*'
ENV_PLACEHOLDER='{env}'
EXIT_USAGE=64
env_name_ok() { [[ "$1" =~ ^$ENV_NAME_PATTERN$ ]]; }
# expand_dest DEST ENV: every `{env}` in a host file's destination is the environment's name; a `src` is never expanded
expand_dest() { printf '%s' "${1//"$ENV_PLACEHOLDER"/$2}"; }
# the same expansion for a `jq` filter: `jq --arg ph "$ENV_PLACEHOLDER" "$JQ_EXPAND_DEST"' ... expand_dest($ph; $name) ...'`
JQ_EXPAND_DEST='def expand_dest($ph; $name): split($ph) | join($name);'

# check_env_arg NAME: a name given as a command's argument; nothing has changed when it stops
check_env_arg() {
  env_name_ok "$1" && return 0
  warn "environment name '$1' does not match $ENV_NAME_PATTERN: nothing was changed"
  # this stop is before any request's files exist, so its result line is made here, as every host stop has one
  local keep="${TURPIN_NOTE:-}" tmp; tmp="$(mktemp)"; TURPIN_NOTE="$tmp"
  note_result error HOST_USAGE "environment name '$1' does not match $ENV_NAME_PATTERN"
  printf '@result %s\n' "$(result_from_notes "$EXIT_USAGE")" >&2 || true
  rm -f -- "$tmp"; TURPIN_NOTE="$keep"
  exit "$EXIT_USAGE"
}

# ---------------------------------------------------------------- the files of each process

# Each `deploy` and `rollback` keeps files in the state folder named for its process ID (design §11):
# `process.PID`, its own record, written first; `note`, `request`, `interrupted`, `payload` and `holder`. A kill
# leaves them, and the next request, with the lock, removes those of each process that is not live. A process is
# live where its `process.PID` exists, the process exists and the boot ID and start time match the file's.
PROCESS_KINDS=(note request interrupted payload holder process)    # `process` last: removing it makes the rest unjudgeable

host_boot_id() { cat /proc/sys/kernel/random/boot_id 2>/dev/null || true; }

# proc_start PID: the process's start time, field 22 of /proc/PID/stat (clock ticks since the boot); fails where it is gone
proc_start() {
  local stat f
  stat="$(cat "/proc/$1/stat" 2>/dev/null)" || return 1
  stat="${stat##*) }"            # the command name may hold spaces; the fields after it begin at field 3
  read -ra f <<< "$stat"
  printf '%s' "${f[19]}"
}
# proc_record PID: what `process.PID` holds, the boot ID and the process's start time
proc_record() { printf '%s %s' "$(host_boot_id)" "$(proc_start "$1" || true)"; }

# proc_write ENVDIR: this process's `process.PID`, by rename so that cleanup never reads a partial file
proc_write() {
  # not `process.PID.*`: a cleanup that judges a stale record under a reused process ID removes those
  local tmp; tmp="$(mktemp "$1/.process-new.$$.XXXXXX")"
  proc_record "$$" > "$tmp"; mv -fT -- "$tmp" "$1/process.$$"
}

# proc_live ENVDIR PID: is that process ID's `process.PID` there, the process there and the record the same
proc_live() {
  local rec; [[ -f "$1/process.$2" && -r "/proc/$2/stat" ]] || return 1
  rec="$(cat "$1/process.$2" 2>/dev/null)" || return 1
  [[ "$rec" == "$(proc_record "$2")" ]]
}

# proc_clear ENVDIR PID: every file under that process ID
proc_clear() { local k; for k in "${PROCESS_KINDS[@]}"; do rm -rf -- "${1:?}/$k.$2"; done; rm -f -- "$1/.process-new.$2".*; }

# proc_pids ENVDIR: the process IDs the state folder holds files for, one a line
proc_pids() {
  local f b
  for f in "$1"/{process,note,request,interrupted,payload,holder}.*; do
    [[ -e "$f" ]] || continue
    b="${f##*/}"; b="${b#*.}"; b="${b%%.*}"
    [[ "$b" =~ ^[0-9]+$ ]] && printf '%s\n' "$b"
  done | sort -u
  for f in "$1"/.process-new.*; do      # a request killed between writing its record and renaming it
    [[ -e "$f" ]] || continue
    b="${f##*/.process-new.}"; b="${b%%.*}"
    [[ "$b" =~ ^[0-9]+$ ]] && printf '%s\n' "$b"
  done | sort -u
}

# proc_cleanup ENVDIR: with the lock held, remove the files of each process ID that is not live. A reused
# process ID may have left a stale `process.PID` that a new request is about to replace, so each removal is
# judged again just before it, and the new request checks its own files once it holds the lock
# (`proc_reassert`).
proc_cleanup() {
  local pid k mark
  rm -f -- "$1"/.cleanup.*      # a cleanup that was killed left its mark: they run under the lock, so none is in use
  mark="$(mktemp "$1/.cleanup.XXXXXX")"
  for pid in $(proc_pids "$1"); do
    proc_live "$1" "$pid" && continue
    proc_fresh "$1" "$pid" "$mark" && continue
    for k in "${PROCESS_KINDS[@]}"; do
      proc_live "$1" "$pid" && break
      proc_fresh "$1" "$pid" "$mark" && break
      rm -rf -- "${1:?}/$k.$pid"
    done
    # only temporary records the cleanup found: one a request under a reused ID has begun since is not older than the mark
    proc_live "$1" "$pid" || proc_rm_old_temps "$1" "$pid" "$mark"
  done
  rm -f -- "$mark"
  return 0
}

# proc_rm_old_temps ENVDIR PID MARK: remove that process ID's temporary records that are strictly older than the mark
proc_rm_old_temps() {
  local f
  for f in "$1/.process-new.$2".*; do
    [[ -e "$f" && "$f" -ot "$3" ]] && rm -f -- "$f"
  done
  return 0
}

# proc_fresh ENVDIR PID MARK: is a file under that process ID as new as the mark, or newer? It is then a request's
# that began since the cleanup did, and a stale record never judges it. A file written in the mark's own clock tick
# counts as new, so the judgement errs towards leaving a file for the next cleanup.
proc_fresh() {
  local f
  for f in "$1"/{process,note,request,interrupted,payload,holder}."$2" "$1/.process-new.$2".*; do
    [[ -e "$f" && ! "$f" -ot "$3" ]] && return 0
  done
  return 1
}

# ---------------------------------------------------------------- the run folder

# The run folder holds the two files an application's jobs read: `current.env`, a copy of `current`'s `turpin.env`,
# and `state`, one line, a copy of `state.json`'s `state` (design §11, *The run folder*). Each is written to a new
# file and renamed over the old, so a reader or a mounted folder sees the whole of one or the other.
RUN_DIR_DEFAULT=/var/lib/turpin-run

run_folder() {   # ENVDIR: the state folder's APP/ENV, under the run folders' root
  printf '%s%s/%s/%s' "$(host_root)" "${TURPIN_RUN_DIR:-$RUN_DIR_DEFAULT}" "$(basename "$(dirname "$1")")" "$(basename "$1")"
}

# run_put DIR NAME: standard input becomes DIR/NAME, mode 0644, by a new file and a rename; none is left on failure
run_put() {
  local dir="$1" name="$2" tmp
  tmp="$(mktemp "$dir/.$name.XXXXXX")" || return 1
  if ! { cat > "$tmp" && chmod 0644 "$tmp" && mv -fT -- "$tmp" "$dir/$name"; }; then rm -f -- "$tmp"; return 1; fi
}

run_state_text() { state_get "$1" | jq -r '.state // "none"'; }                               # ENVDIR: what `state` should hold
run_state_write() { printf '%s\n' "$2" | run_put "$(run_folder "$1")" state; }                   # ENVDIR TEXT
run_current_env_write() { run_put "$(run_folder "$1")" current.env < "$1/deploys/$2/turpin.env"; }   # ENVDIR N: from deploy N
run_current_env_remove() { rm -f -- "$(run_folder "$1")/current.env"; }                           # ENVDIR

# run_resync ENVDIR: make the run folder match `state.json` and `current`: `current.env` first, then `state`, each
# only where it is out of step; nothing is written to `state.json`. Fails where a file cannot be written.
run_resync() {
  local envdir="$1" dir cur want
  dir="$(run_folder "$envdir")"
  mkdir -p -- "$dir" || return 1
  cur="$(state_field "$envdir" current)"
  if [[ -n "$cur" ]]; then
    [[ -f "$dir/current.env" ]] && cmp -s -- "$envdir/deploys/$cur/turpin.env" "$dir/current.env" || run_current_env_write "$envdir" "$cur" || return 1
  elif [[ -e "$dir/current.env" || -L "$dir/current.env" ]]; then
    rm -rf -- "$dir/current.env" || return 1
  fi
  want="$(run_state_text "$envdir")"
  [[ -f "$dir/state" && "$(cat "$dir/state" 2>/dev/null)" == "$want" ]] || run_state_write "$envdir" "$want"
}

# run_lags ENVDIR: what lags `state.json` and `current`, one word a line (`state`, `current.env`); none where in step
run_lags() {
  local envdir="$1" dir cur want
  dir="$(run_folder "$envdir")"; cur="$(state_field "$envdir" current)"; want="$(run_state_text "$envdir")"
  if [[ -n "$cur" ]]; then
    [[ -f "$dir/current.env" ]] && cmp -s -- "$envdir/deploys/$cur/turpin.env" "$dir/current.env" || echo current.env
  elif [[ -e "$dir/current.env" ]]; then echo current.env; fi
  [[ -f "$dir/state" && "$(cat "$dir/state" 2>/dev/null)" == "$want" ]] || echo state
}

# state_lets_jobs_run STATE / state_holds_jobs_off STATE: the run folder is at least as restrictive as `state.json`
# because a move into a state that holds jobs off writes `state` first, and a move out of one writes it last.
state_lets_jobs_run() { case "$1" in "preparing"*|finished|restored) return 0 ;; *) return 1 ;; esac; }
state_holds_jobs_off() { case "$1" in "changing"*|"failed: the restore did not complete") return 0 ;; *) return 1 ;; esac; }

# state_move ENVDIR FILTER [jq args...]: one write of `state.json` by FILTER, and the run folder's `state` in the order
# that keeps the run folder at least as restrictive (design §11): a move from a state that lets jobs run into
# `changing` writes `state` first; any other change of `state` writes it after; a write that leaves `state` writes none.
# Returns 0 done (a failed `state` write after `state.json`'s is logged here: `RUN_FOLDER_ERRORS` is set where it holds
# jobs off, which the caller turns into exit 3); 1 `state.json` could not be written; 2 `state` could not be written
# before it, and `state.json` is untouched.
RUN_FOLDER_ERRORS=0
state_move() {
  local envdir="$1" filter="$2" rec new old now; shift 2
  rec="$(state_get "$envdir")"
  new="$(jq -c "$@" "$filter" <<< "$rec")" || return 1
  old="$(jq -r '.state // "none"' <<< "$rec")"; now="$(jq -r '.state // "none"' <<< "$new")"
  if [[ "$old" == "$now" ]]; then state_save "$envdir" "$new" || return 1; return 0; fi
  if state_lets_jobs_run "$old" && [[ "$now" == "changing"* ]]; then
    run_state_write "$envdir" "$now" || return 2
    state_save "$envdir" "$new" || return 1
    return 0
  fi
  state_save "$envdir" "$new" || return 1
  run_state_write "$envdir" "$now" || run_state_failed_after "$envdir" "$old" "$now"
  return 0
}

# run_state_failed_after ENVDIR OLD NEW: `state` could not be written after `state.json` was: an error where the
# run folder keeps jobs held off though the host no longer does, otherwise a warning
run_state_failed_after() {
  local envdir="$1" env; env="$(basename "$envdir")"
  if state_holds_jobs_off "$2" && state_lets_jobs_run "$3"; then
    warn "error: the run folder $(run_folder "$envdir") could not be written, so jobs stay held off: run turpin status $env --resync"
    note_result error HOST_RUN_FOLDER_FAILED "the run folder $(run_folder "$envdir") could not be written, so jobs stay held off: run turpin status $env --resync"
    RUN_FOLDER_ERRORS=1
  else
    warn "warning: the run folder $(run_folder "$envdir") could not be written; it holds a state at least as restrictive as '$3'"
  fi
  return 0
}

# run_folder_stop ENVDIR: the stop for a `state` write that failed before `state.json`'s: exit 70, naming the run folder
run_folder_stop() {
  REASON=HOST_RUN_FOLDER_FAILED unexpected_stop "the run folder $(run_folder "$1") could not be written, so nothing was changed that a job runs on: make it writable, then run the command again"
}
