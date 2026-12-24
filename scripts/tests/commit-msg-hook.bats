#!/usr/bin/env bats

# .githooks/commit-msg. git invokes hooks directly, so a hook that aborts on an
# unset variable fails the commit with no explanation at all; the hook runs as
# its own process here, under its own `set -euo pipefail`.
#
# The hook is a convenience rather than a gate: it lives in a working copy and
# `--no-verify` skips it, which is why check-commit-stamp.sh still runs in CI.
# What it must not do is refuse a correct commit, because a hook that cries wolf
# gets disabled and then protects nothing. So the accept cases matter as much as
# the refusals.

setup() {
  bats_load_library bats-support
  bats_load_library bats-assert
  load fixtures
  use_fake_profiles
  HOOK="$BATS_TEST_DIRNAME/../../.githooks/commit-msg"
  # A scratch repository carrying the two files the hook reads versions from.
  R="$BATS_TEST_TMPDIR/repo"
  git init -q "$R"
  mkdir -p "$R/crates/api/src" "$R/scripts"
  printf '[workspace.package]\nversion = "0.5.2"\n' > "$R/Cargo.toml"
  printf 'pub const API_VERSION: ApiVersion = ApiVersion { major: 2, minor: 10 };\n' > "$R/crates/api/src/lib.rs"
  fake_api_version_script "$R/scripts/read-api-version.sh"
}

hook() {   # <message> [CLAUDECODE value]: run the hook on it, in the scratch repository
  printf '%s\n' "$1" > "$R/msg"
  if [[ -n "${2:-}" ]]; then
    run bash -c 'cd "$1" && CLAUDECODE=1 "$2" "$1/msg"' _ "$R" "$HOOK"
  else
    run bash -c 'cd "$1" && env -u CLAUDECODE "$2" "$1/msg"' _ "$R" "$HOOK"
  fi
}

# The mistake that prompted the hook: a stamp with the colon missing. CI caught
# it six minutes later, by which time the commit was no longer the tip and
# fixing it needed a rebase rather than an amend.
@test "it refuses the missing colon" {
  hook "app 0.5.2 api 2.10 no colon here"; assert_failure
}

@test "it refuses a stamp with no subject after it" {
  hook "app 0.5.2 api 2.10:"; assert_failure
}

@test "it refuses no stamp at all" {
  hook "docs: a bare scope prefix"; assert_failure
}

@test "it refuses versions the tree disagrees with" {
  hook "app 0.5.1 api 2.10: wrong app"; assert_failure
  hook "app 0.5.2 api 2.9: wrong api"; assert_failure
}

@test "it accepts a correct stamp" {
  hook "app 0.5.2 api 2.10: a real subject"; assert_success
}

# An application with no api of its own: its stamp is one version, group 2 of its
# pattern is the rest of the subject, and its profile has no `versions.api`.
@test "a stamp with no api version is checked on the app version alone" {
  cat > "$BATS_TEST_TMPDIR/one-version.toml" <<'PROFILE'
application = "gadget"
[versions]
stamp = '^gad ([0-9]+\.[0-9]+\.[0-9]+): (.+)'
stamp_form = "gad <X.Y.Z>: <subject>"
[versions.app]
file = "Cargo.toml"
pattern = '^version\s*=\s*"([^"]+)"'
PROFILE
  export PROGRAMME_PROFILE="$BATS_TEST_TMPDIR/one-version.toml"
  hook "gad 0.5.2: a real subject"; assert_success
  hook "gad 0.5.1: wrong version"; assert_failure
  assert_output --partial "subject says app 0.5.1, Cargo.toml says 0.5.2"
  hook "app 0.5.2: another application's stamp"; assert_failure
  assert_output --partial "wanted: gad <X.Y.Z>: <subject>"
}

@test "it accepts the subjects git writes: merge, revert, fixup, squash" {
  hook "Merge branch 'x' into y"; assert_success
  hook 'Revert "app 0.5.2 api 2.10: x"'; assert_success
  hook "fixup! app 0.5.2 api 2.10: x"; assert_success
  hook "squash! app 0.5.2 api 2.10: x"; assert_success
}

# The hook adds `Co-Authored-By: Claude` when CLAUDECODE is set, so the absence
# of one means the owner typed the commit himself. Adding it when it should not
# be there would make his own commits claim Claude wrote them, which is the
# failure this convention exists to avoid.
@test "no trailer when the owner commits" {
  hook "app 0.5.2 api 2.10: x"
  run grep -c '^Co-Authored-By: Claude' "$R/msg"
  assert_output 0
}

@test "a trailer when Claude commits" {
  hook "app 0.5.2 api 2.10: x" yes
  run grep -c '^Co-Authored-By: Claude' "$R/msg"
  assert_output 1
}

# The hook cannot know the model, and the history distinguishes Opus 5, Sonnet 5
# and Opus 4.8.
@test "a hand-written model-specific trailer is not duplicated or replaced" {
  hook $'app 0.5.2 api 2.10: x\n\nCo-Authored-By: Claude Opus 5 <noreply@anthropic.com>' yes
  run grep -c '^Co-Authored-By:' "$R/msg"
  assert_output 1
  run grep -q 'Claude Opus 5' "$R/msg"
  assert_success
}

@test "a refused commit gains no trailer" {
  hook "no stamp here" yes
  run grep -c '^Co-Authored-By:' "$R/msg"
  assert_output 0
}

# What the stamp looks like, and where its versions are read, are the technical
# profile's (#485): the same hook, a different profile, a different rule.
@test "the stamp the hook wants is the profile's, and it says so" {
  hook "docs: a bare scope prefix"
  assert_failure
  assert_output --partial "wanted: app <X.Y.Z> api <M.N>: <subject>"
  PROGRAMME_PROFILE="$FAKES/programme-other.toml" hook "docs: a bare scope prefix"
  assert_failure
  assert_output --partial "wanted: v<N> / <M.N>: <subject>"
}

@test "under another profile its stamp is accepted and the first one's is not" {
  printf 'app=7\n' > "$R/VERSION"
  printf '#!/bin/sh\necho 8\n' > "$R/scripts/api-version.sh"; chmod +x "$R/scripts/api-version.sh"
  printf 'x\n' > "$R/API"
  PROGRAMME_PROFILE="$FAKES/programme-other.toml" hook "v7 / 8: a real subject"
  assert_success
  PROGRAMME_PROFILE="$FAKES/programme-other.toml" hook "app 0.5.2 api 2.10: a real subject"
  assert_failure
  PROGRAMME_PROFILE="$FAKES/programme-other.toml" hook "v6 / 8: wrong app"
  assert_failure
  assert_output --partial "subject says app 6, VERSION says 7"
  PROGRAMME_PROFILE="$FAKES/programme-other.toml" hook "v7 / 9: wrong api"
  assert_failure
  assert_output --partial "subject says api 9, API says 8"
}

@test "a version the tree disagrees on names the profile's file" {
  hook "app 0.5.1 api 2.10: wrong app"
  assert_failure
  assert_output --partial "Cargo.toml says 0.5.2"
  hook "app 0.5.2 api 2.9: wrong api"
  assert_failure
  assert_output --partial "crates/api/src/lib.rs says 2.10"
}

@test "a profile that cannot be read refuses the commit, saying which file" {
  PROGRAMME_PROFILE="$BATS_TEST_TMPDIR/nowhere.toml" hook "app 0.5.2 api 2.10: a real subject"
  assert_failure
  assert_output --partial "$BATS_TEST_TMPDIR/nowhere.toml"
}

# --- the branch check does not skip when its rule did not run -------------------------
# `board-refs.py branch` once ran with `|| true`: a crash, which Python reports as
# a status and nothing on stdout, read as "this branch is for no issue" and the
# check was skipped without a word. `profile.run` makes a crash exit 70.

refs_hook() {   # <stub body> <message>: the hook beside a board-refs.py that does this
  local pg="$BATS_TEST_TMPDIR/pg"
  rm -rf "$pg"; mkdir -p "$pg/.githooks" "$pg/scripts/board"
  cp "$HOOK" "$pg/.githooks/commit-msg"
  ln -s "$BATS_TEST_DIRNAME/../board/board-profile.py" "$pg/scripts/board/board-profile.py"
  printf '%s\n' "$1" > "$pg/scripts/board/board-refs.py"
  git -C "$R" -c user.email=t@t -c user.name=t commit -q --allow-empty -m base
  git -C "$R" switch -q -c 399-x
  printf '%s\n' "$2" > "$R/msg"
  run bash -c 'cd "$1" && env -u CLAUDECODE "$2" "$1/msg"' _ "$R" "$pg/.githooks/commit-msg"
}

@test "branch check: a board-refs.py that crashes (status 70) refuses the commit, saying what it said" {
  refs_hook 'import sys
print("Traceback: boom", file=sys.stderr)
sys.exit(70)' "app 0.5.2 api 2.10: a real subject"
  assert_failure
  assert_output --partial "board-refs.py branch could not run (status 70)"
  assert_output --partial "boom"
}

@test "branch check: a board-refs.py that is not there refuses it too" {
  refs_hook 'raise SystemExit(0)' "app 0.5.2 api 2.10: a real subject"
  rm "$BATS_TEST_TMPDIR/pg/scripts/board/board-refs.py"
  run bash -c 'cd "$1" && env -u CLAUDECODE "$2" "$1/msg"' _ "$R" "$BATS_TEST_TMPDIR/pg/.githooks/commit-msg"
  assert_failure
  assert_output --partial "(status 2)"
}

@test "branch check: no issue found is still advisory, and a correct commit goes through" {
  refs_hook 'raise SystemExit(0)' "app 0.5.2 api 2.10: a real subject"
  assert_success
}

@test "branch check: the real board-refs.py, crashing, exits 70 with its traceback" {
  run python3 "$BATS_TEST_DIRNAME/../board/board-refs.py" count HEAD not-a-number
  assert_equal "$status" 70
  assert_output --partial "Traceback"
  assert_output --partial "the command crashed"
}
