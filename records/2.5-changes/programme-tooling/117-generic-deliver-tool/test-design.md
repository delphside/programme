<!-- markdownlint-disable-file MD013 -->

# Test design specification: Turpin

Project: delphside/programme#117 · type of change: `tooling` · route: `Docs and Programme Tooling` · release: not applicable

This specification derives the tests for `turpin` from its stated rules, without reading the implementation. Its sources are:

- the design, `records/2.5-changes/programme-tooling/117-generic-deliver-tool/design.md` (2026-11-14 revision, with G10 of 2026-12-04, G11 of 2026-12-09, G12 of 2026-12-10, G13 of 2026-12-04, G14 of 2026-12-11, G16 of 2026-12-24, and G17 and G18 of 2026-12-28);
- #117's body;
- delphside/tile-lite-elite#545, #555 and #556;
- docs/1.2 *Making a release, then deploying it* and §2.5;
- G10 in #117's body, the job-only application (R77 to R97);
- G11 in #117's body, which checkout a run acts on (R98), and #336 *Turpin acts on the wrong application*;
- G12 in #117's body, renewing an `oci-*` login (R99), and #339 *Turpin: renew an oci login before the push*;
- G14 in #117's body, whether a run reads `TURPIN_PROFILE` (R100), and #338 *Turpin profile override at a shell*;
- G13 in #117's body, the production tag (R101), and #297 *Production tag names what production runs*;
- G16 in #117's body, no release loses an earlier one (R103 to R105), and docs/1.2's third release rule;
- G17 and G18 in #117's body, planned releases and `Delivers #N` (R106 to R110, with R20, R71 and R76 changed), and docs/1.2 *What a release contains*;
- docs/1.9.

**(H)** marks a rule taken from the agreed handover rather than from a document.

**†** marks a rule, scenario or test that reads production: its host state over ssh, or, for `turpin release` only, its `/health` where it has no `turpin` state. It is the source of production's level (R15), of the release production runs (R17, R104) and of the commit a production deploy or rollback leaves (R103, R105). The owner decided on 2026-10-29 that this read is a scripted check, named in each application's CLAUDE.md beside `verify.sh`, `check-hosts.sh` and the `/health` reads (X2).

Each test has one of two kinds:

- **[CI]** is a `unittest` test in `scripts/tests/test_turpin_*.py` for the client, `turpinlib`, or a Bats test in `scripts/tests/turpin-*.bats` for `turpin-host` and the payload. It uses a dummy application, stub hooks, `registry:2`, and stubbed `ssh`, `gh` and `oci`; a `unittest` test replaces the registry adapter's bottom-layer functions with stubs.
- **[REH]** is a technical test on Tile Lite Elite's rehearsal.

The gates for the `production` role are tested in CI only. On real hosts they are shown only by 0.10.2's first production deploy and by the owner's `--check` runs, which are post-deployment checks and not tests (part 8).

## 1. Rules

| | rule | source |
| --- | --- | --- |
| R1 | The tool names no application and no machine. Anything that differs comes from `app-profile.toml` or a hook. | G1; §2 |
| R2 | The registry address is never in the profile. Each component reads `TURPIN_REGISTRY` from its own local configuration. | §3 |
| R3 | `build [REF]` is non-interactive and refuses a REF that is not a commit on the remote. It builds from a clean worktree with the `build` hook, or `docker buildx bake` by default. It labels each image `org.opencontainers.image.revision` = SHA, `.version` = the version file and `.created` = the build's start, which `build` sets once per build, in RFC 3339 form, UTC, and gives the hook as `TURPIN_CREATED`; the hook writes the labels (the default hook by `--set IMAGE.labels...` on its `bake`, and the same under `--load`), and `build` reads them, before any push, from the configuration of each platform image in each layout, passing over attestation manifests, which carry none, and refuses an image whose labels differ, exit 1, pushing nothing. The hook writes each image as an OCI image layout, which the builder pushes as `SHA-IMAGE` with its own `skopeo` login; it prints the digests, an index digest for a multi-arch build, each equal to the digest the registry stores. | §6; §8 |
| R4 | An image whose `SHA-IMAGE` is already present is not rebuilt. A failed registry query stops the build, exit by type (75 or 2). A version tag or `VERSION-record` that releases already holds with other contents is never written; a copy of the same digest is a no-op. | §6; §9; §3 |
| R5 | The payload goes into `payload_image` at `/turpin/`, from the pinned submodule and the app repository. It holds nothing secret, and its `profile.json` only the profile keys a host reads (R74). Joined files come from the payload and never from a working tree. An environment may name its own `join`. | §3; §8 |
| R6 | `deploy ENV REF` checks REF against the environment's role. For preview, test and rehearsal, REF is a full or short SHA or a version, resolved in candidates. A short SHA that matches more than one candidate refuses. For production it is a version with a record, pulled from releases. The deploy runs over ssh, or locally where `host = "controller"`, and then `settle` for production. Gates key on the role, never the name. | §2; §6 |
| R7 | Every image is pulled by digest. Its revision label must equal the SHA, and, for a `service` workload, the running containers' `RepoDigests` must match (a `jobs` workload's check is R81). | §9 |
| R8 | The environment's lock (`flock`) must be free and is held to the end. `--wait[=MINUTES]` waits for the lock and for a hook's exit 75, checking each minute, for at most 60 minutes by default. At the limit it stops as a blip, exit 75, naming what it waited for, with nothing changed. | §6; §9; §11 |
| R9 | A deploy refuses unless `state.json` shows the last deploy finished. Exceptions: no state (a first deploy), `preparing` (a deploy stopped before `save-state`, nothing that runs changed), `restored` and `failed, no previous deploy` (a first deploy that failed and was restored) do not refuse, and the next deploy is the way forward. The way out of any other unfinished state is `turpin rollback`; a redeploy refuses until then. This is the deploy column of §11's state table; R57 has the rollback column. | §9; §11 |
| R10 | `pre-deploy` is a gate. It can be set aside with `--set-aside`, where the profile marks it overridable. | §8; §9 |
| R11 | A deploy runs these steps in order: lock, then state, then pull by digest, then payload, then `pre-deploy`, then the new deploy folder, then `changing: deploy` recorded, then `save-state`, then `migrate`, then host files, then `compose up` from `pending` (a `service` workload; R79), then `smoke`, then the pivot (one write of `state.json`: `current`, `previous`, finished), then pruning host images. Compose runs with a fixed project name, `--project-directory` the deploy's own folder `deploys/N`, the host `.env` and then `deploys/N/turpin.env`, and `--no-build`. | §11 |
| R12 | A failure from `save-state` on runs `restore-state`, given `pending`'s number, reinstalls `current`'s host files, runs `compose up` from `current` and clears `pending`, keeping its folder; `current` and `previous` move only at the pivot. It then exits by the error's type: 1 for a hook's refusal or failure. On a host's first `turpin` deploy there is no `current`: the failure runs `restore-state`, then leaves every host file that existed before the deploy and removes those it added, runs `compose down` only where its `compose up` was started and otherwise starts again the containers that were running when the deploy began, clears `pending`, keeping its folder, marks the state `failed, no previous deploy`, and exits by the error's type, naming the application's fallback (R68). | §8; §9; §11 |
| R13 | Host files are installed with their modes, followed by `systemctl daemon-reload`. Units marked `enable` are enabled and restarted. A host file the previous deploy installed and this one does not carry is removed. `turpin status` compares the host's copies with the payload, as a check. | §9; §11 |
| R14 | A host keeps only its current and previous image sets. | §11; §13 |
| R15 † | A rehearsal cycle is the deploys to a rehearsal-role environment since the last release was made. Its first deploy must be production's current record, read from the production host's state over ssh and pulled from candidates by the same digests. Production running a build with no record refuses. `--off-level REASON` sets this aside. | §9 |
| R16 | `release` releases the commit that the rehearsal-role environment runs. It refuses unless that environment's last deploy finished and its `smoke` passed. The owner confirms by typing the version, or with `--expect VERSION`. `--skip-rehearsal REASON` sets this aside, is recorded, and raises the retrospective issue. | §6; §9; §10 |
| R17 † | The release commit must be on `origin/main`. With `--emergency REASON` it must instead descend from the tag of the release production runs (its record, read from production's host state; where production has no `turpin` state, the version its `/health` reports, whose tag is the release's, the one naming the commit `/health` reports where two tags carry the version; the carried range of R42 reads it the same way and does not refuse, R70), and none of its commits after that tag may be on `main`. The newest tag is not the test: a release made but not yet run in production does not count. | §9 |
| R18 | Only the source `[release.verdict]` names counts: every check in `required_checks` must conclude `success` there on the commit. | §9 |
| R19 | The version is read from the version file at the commit. No tag or record may exist for it, and it must be higher than the newest release tag of any prefix. | §6; §9 |
| R20 | The release refuses unless its plan, its commits and the files that ship agree (R106 to R109). `--set-aside milestone REASON` sets the gate aside where the profile's `[release].overridable` lists `milestone`; the plan's work packages are then carried as they stand. | §9; docs/1.2 |
| R20a | Every work package in the planned release has a *Functional user tests* or a *Technical tests* heading, and every box under the headings it has is ticked (`release.outstanding`); a package with neither heading refuses. With `--emergency` it is a check: reported, not refused. | §9 |
| R21 | `release-check` is a gate. It can be set aside with `--set-aside` where overridable. | §9 |
| R22 | The release runs in this order: gates and confirmation, then copy, then `VERSION-record`, then the annotated tag `vVERSION`, then the GitHub Release, then the bump, then the milestone. A copy already present with the same digest is a no-op. The version is spent at the tag. A rerun after the tag checks that the tag's record matches and resumes at the GitHub Release. The tag is the release's pivot: a failure before it stops the run, exit by its type, with nothing spent; a failure after it is an error, the later steps still run, and the exit is 3, the message naming `turpin release`. | §10; §6 |
| R23 | The record has the §10 fields, `record: 1`, and the tag's message is the record. A reader refuses an unknown record version. A tag without JSON is history only. | §10 |
| R24 | The bump goes to the next patch above both the released version and `main`'s own. An emergency that holds `main`'s number moves `main` on. | §10 |
| R25 | The GitHub Release notes run from the previous release tag of any prefix. The planned release's milestone is renamed to the version, and its description gains `Planned as plan-N`; a rerun finishes it. | §10 |
| R26 | A production deploy needs a record for VERSION, with its digests pulled from releases. `--unrecorded REASON` instead copies `SHA-IMAGE` to releases with no record. No version is spent, and settle moves nothing. | §6; §9 |
| R27 | `settle` acts only on what the record carries. A carried work package goes to Post-deployment with a comment. Only Production Release work packages are carried, because the milestone gate counts no other route. A carried non-project issue is closed as completed with a comment. The milestone is closed. Each action checks first, so settle is safe to rerun, and it has no pivot. An action that fails is an error: the other actions still run, the items left are listed, the deploy stands, and the exit is 3, the message naming `turpin settle VERSION`. | §12; §9; §6 |
| R28 | Rollback switches to `previous` and runs `restore-state`, given `current`'s number, and restores the previous deploy's host-file set, removing the current deploy's extra files. With no previous deploy it refuses and names the fallback. R57 has the other states. A `restore-state` that exits 1 refuses the rollback, nothing changed (R93). | §11 |
| R29 | A hook listed in `required_hooks` that is missing or not executable refuses. Any other missing hook is a no-op. A hook's exit means 0 passed; 75 not yet, which without `--wait` stops the run, exit 75; and anything else refused or failed, a business error naming the hook, exit 1. Hooks receive `TURPIN_APP`, `_ENV`, `_ROLE`, `_SHA`, `_VERSION`, `_STATE` and `_IMAGE_<NAME>`; `_URL` (the environment's `url`, empty where it has none); `build` also `_CREATED` and `_SHORT_SHA`; from the deploy's step 6 on every hook on the host also `_DEPLOY`, `_DEPLOY_DIR` and `_COMPOSE` (R64), `save-state` also `_CURRENT`, and `restore-state` the `_DEPLOY` of the deploy it undoes (§8). Every hook on a host runs with its input from `/dev/null`. A hook of kind check (`post-deploy`) that exits non-zero is reported as a warning, changes nothing else, and leaves the exit code as it was. | §8; §9 |
| R30 | Every override takes a reason. The reason goes into the record where there is one, and always into the run log. | §6 |
| R31 | Every command writes a run log on its own machine, naming each gate it ran. A command that ends with a gate unrun refuses. Exits are 0 done, with at most warnings; 1 a gate refused or a business error; 2 a fundamental technical error; 75 a blip whose retries ran out, or `--wait` at its limit; a blip over `ssh` is retried where a retry is safe, a deploy or rollback repeated under its `request_id` and so taking effect at most once, and a build not retried; 70 an unexpected error; 3 done with errors, a step after the command's pivot having failed; 64 a usage error (a bad flag or a missing argument); 130 interrupted, the message naming the rerun and, for a command with a pivot, saying whether its change is live. A run that stops before its pivot has undone what it changed, except a rollback, which is run again (R55). A call that reads data changes something only once its data has arrived whole. | §6 |
| R32 | `--check` runs every gate and changes nothing. | §6 |
| R33 | Each component has its own registry access, and no component's credential can do another role's writes: the builder alone writes and removes candidates, the copier alone writes releases, the controller and the hosts write nothing. | §5; §3; §13 |
| R34 | Nothing secret is written to a profile, record, tag or log. | §13 |
| R35 | Every pull completes within the environment's `pull_timeout`, or the deploy refuses before any change. | §11; §13 |
| R36 | `prune` removes candidates whose `created` label (the build's start) is before the newest release was made, not released, and not in any environment's current or previous deploy. It never removes releases. The controller chooses; R46 says who removes. | §6 |
| R37 | `env create\|destroy NAME` works from the profile's template: a user, a state folder, a `.env` with secrets at a hidden prompt, a Compose project, and the hooks. `env list` shows the profile's environments, each with its name, role, host and its URL where it has one, and reads no host; `env list` takes no name, and `env create` and `env destroy` need one. | §6 |
| R38 | `host-install ENV` installs or updates `turpin-host` and its libraries and the single `sudo` rule on an environment's host, makes its state folder (mode 0700, the deploy user's) and an empty `.env` (mode 0600) where there is none, never overwriting one (R73), installs `jq` where it is missing, and checks that `flock` and the credential kind's tools (`oci`) are present, refusing when one is not. | §6; §11 |
| R39 | The credential kinds are `oci-instance-principal`, `oci-api-key` and `docker-config`. Hosts log in by instance principal. | §3; owner 2026-10-28 |
| R42 | The carried range starts at the release production runs, so a release made while an earlier one is undeployed carries both; an item named only by a commit a later commit in the range reverts is not carried, and a revert of a commit outside the range has no effect. | §9; §10 |
| R43 | Settling a record settles the items of the earlier releases it carries (comment `..., deployed with vV`), closes their milestones, and takes a dropped item out of its milestone with a comment, leaving its state alone; a rerun changes nothing. | §12 |
| R40 | `status ENV` shows the digests, the matching record, the `workload` (R86), the deploy state and host-file equality. `list ENV` shows the records beside what ENV runs. `list` with no ENV shows every release with the environments that run it, reading each host once, then the environments that run no listed release or have nothing deployed; an environment whose host cannot be read is listed with the error after the releases, and the exit is 3. | §6 |
| R44 | Each component has a registry login of its own. A component that only calls `skopeo` (the controller's reads, the copier, the builder's reads and pushes) uses its own auth file, `~/.config/turpin/auth/APP/COMPONENT.json` (directory 0700, file 0600), chosen by `REGISTRY_AUTH_FILE` alone; a component that calls `docker` (a deployer's pull) uses the machine user's own `docker` login; the builder pushes with its own auth file. `DOCKER_CONFIG` is never set, so contexts and builders stay. Components sharing a machine never replace one another's login. The one exception is an environment on the builder's machine (preview on the laptop), which shares the builder's `docker` login: `turpin login` refuses it and names `turpin login builder`, as does a refused pull. A `docker-config` auth file that is missing is refused, naming `turpin login COMPONENT`; a registry refusal names it too. | §3 |
| R45 | The controller reads candidates and releases (digests, tags, records) with its own login, `[turpin].login`, and with no other. | §5; §3 |
| R46 | `prune`: the controller chooses what to remove, and sends `turpin remove` on `[turpin.build].on` a request listing each candidate (commit, image) with its digest (`removes`) and the digests releases holds (`keep`). The builder removes each through the Artifacts API with its removal credential, only while the tag still has the digest sent, and refuses any digest in `keep`. A candidate it fails to remove, or refuses, is an error: the others are removed and the exit is 3. A tag moved to another digest, a tag already gone, and an image that carries a tag outside `removes` (a digest shared with a commit that is kept) are left, which is no error. The controller never removes. `--dry-run` sends nothing. | §6; §3 |
| R47 | `turpin login COMPONENT` makes the `docker-config` login on the component's machine: `skopeo login --authfile` for the controller and copier, that for the builder too, and its `docker login` only where an environment on its machine pulls with that login, each by `turpin login` (passed on by `ssh` where the machine is another); `docker login` for an environment's deployer, by `turpin-host login`. The token is read at a hidden prompt and passed on standard input only: never printed, logged or an argument. | §6; §3; R34 |
| R48 | A domain type checks its own form where the value is made: a `Digest` is `sha256:` and 64 hexadecimal characters, a `Version` is semver, a `Build`'s `commit` is a full 40-character SHA, a `Repository`'s kind is candidates or releases. A value that fails its form, from an argument or the version file, is refused before any registry call, as a business error, exit 1, naming where it came from, with each bad value in its result's `violations` (field, value, limit and reason); a field that fails its form in a request sent to `turpin-host`, or to `turpin` on any machine, is an unexpected error, exit 70. A setting missing or malformed, in a profile, the reading machine's `APP.env` or a host's `.env`, is a fundamental technical error, exit 2, naming the key or the line where the file does not parse, found where it is read. A short SHA is resolved to a full one by *list versions* before it reaches a `Build`; one resolving to no build or to several is a business error then, exit 1, naming the argument. The request's rules (no overwrite, the keep list) are checked before any write. | §3 *Validation and errors*; §8 |
| R49 | The middle layer, through the translators, reads Oracle's answers: a manifest unknown is *absent* on a read and a business error (exit 1) where the operation needed it; a reply that arrives whole but is invalid (an unknown media type, a missing field, a digest other than the one asked for, an OCID of the wrong kind) is an unexpected error, never *absent*. Output not in the tool's format at all (not JSON, no envelope) is an unexpected error the bottom layer finds. An unexpected error exits 70, its message saying it was not expected and is to be raised as an issue, its cause in the log. | §3 *Validation and errors* |
| R50 | An error reaches the user as one of three types. It is raised where it is found (a business error by the top or the middle, a technical error and an unexpected error of output not in its format by the bottom, an unexpected error of an invalid reply by the middle), with the registry address, namespace and OCIDs removed, translated once and keeping its type when wrapped. Where it stops the run it exits by type: business 1, naming which input to fix; technical 75 for a blip, saying to try again later, and 2 for a fundamental one, naming its next step (`turpin login COMPONENT`, the policy, installing the tool or the setting to fix); unexpected 70. A usage error (64) and an interruption (130) are outside the three types. | §3 *Operations*, *Validation and errors*; §6 |
| R51 | The bottom layer retries a blip (a network error, a timeout, HTTP 429 or 5xx), and only in reads (a login's token command among them), a login, copy, push and delete: three attempts, waiting 2 seconds then 4, each retry logged; retries run out as a technical error, a blip that kept failing, exit 75. A fundamental technical error (authorisation, a missing tool) is never retried. Every `oci` call carries `--no-retry`. `skopeo`'s status is read from its error text; its exit status 2 is never taken as absence. | §3 *Validation and errors*; §13 |
| R52 | Promote writes every image, then the record: a failure before the record leaves no record, and a resumed release copies only what is missing. A remove that fails between its check and its delete leaves the image, and the next `prune` removes it. | §3 *Validation and errors*; §10 |
| R53 | A delete answered `NotAuthorizedOrNotFound` is a fundamental technical error naming the builder's policy, an error in `prune` (R46), unless an earlier attempt of the same delete in this run timed out or got a 5xx; then a fresh find of the image by digest that finds nothing counts as removed. | §3 *Validation and errors* |
| R54 | Pruning a host's deploy folders other than current and previous leaves only each folder's `meta.json`, holding the whole record. | §11 |
| R55 | Each command that changes something has a pivot. `deploy`'s is marking the state `finished`, once `smoke` has passed, so a `smoke` failure after `compose up` from `pending` still restores; `release`'s is the tag; `rollback`'s is the write that ends it (step 5's, or the end of a restore it runs), its earlier steps being resumed, not undone, except that `restore-state`'s exit 1 undoes step 1's write; `settle` and `prune` have none. Before the pivot an error stops the run, undoes what changed and exits by its type. After it, or at an action of `settle` or a delete of `prune`, an error is logged at severity *error*, the steps that do not need the failed one still run, and the exit is 3, the message naming the command that reruns what failed. | §6 *Errors, results and the pivot*; §10; §11; §12 |
| R56 | Each error and warning in the run log, and `turpin-host status --json`'s output, is docs/1.10's result object: `outcome` (ok, warning, error or fatal); for an error or a fatal one, `type` and, for a technical one, `blip`; `reason`, upper snake case and unique in its domain; `domain`, `turpin`, or `oracle` for a registry call's cause; `message`, one sentence naming the next step, holding no tool's text and no registry address, namespace or OCID; `metadata`; `violations` for a refused value (field, value, limit and reason); `cause`, the result from below, nested. | §2 *Domain model*; §3 *Validation and errors*; §6 |
| R41 | An application's move to Turpin takes `--off-level` for its first deploy to rehearsal, and the board reads the release prefix as released and the history prefixes as history. The steps are [§14](design.md#14-moving-tile-lite-elite-to-it); Tile Lite Elite's own move, its fallback and its first release are in [its design](https://github.com/delphside/programme/blob/main/applications/tile-lite-elite/3.1.7-changes/workstreams/delivery-tooling/545-build-once/design.md). | §14; (H) |
| R57 | `turpin rollback` acts by `state.json`'s state, as §11's state table gives in its rollback column. None: refuses, naming the fallback. `preparing: STEP`: switches to `previous`, clearing `pending`, or, with no `previous`, refuses, naming the fallback. `changing: deploy`: a restore. `changing: rollback STEP`: the rollback again from STEP. `finished` and `restored`: switches to `previous`, or refuses, naming the fallback, where there is none, so a second rollback after a finished one refuses, `previous` having been cleared. `failed, no previous deploy`: refuses, naming the fallback. `failed: the restore did not complete`: the restore again, a first deploy's where there is no `current`. A rollback that switches to `previous` and fails is recorded `failed` and, like one killed part-way, leaves `changing: rollback STEP` (a failure of step 1's write of `state` leaves the state as found instead, R96), and is run again by `turpin rollback`; a rollback that runs a restore (from `changing: deploy`) and fails marks `failed: the restore did not complete` and is recorded `failed`, and `turpin rollback` runs the restore again; a new deploy refuses meanwhile (R9). A rollback whose `restore-state` exits 1 is the one exception to the failure rule (R93). A refusal is a gate's, exit 1. | §11 |
| R58 | On taking the lock, before any other step, `turpin-host deploy` and `rollback` read `state.json`'s `last_request` and follow R96's order, then act by its outcome when the request's `request_id` is the last one's. `finished`: answered with the recorded result, running nothing, the exit kept (3 where the prune or the run folder's `state` write failed). `failed` and `refused` (a rollback's `restore-state` exit 1 included, R93): answered with the recorded result, running nothing. `interrupted` (a deploy only; a rollback is never interrupted): run again. `running` (the request died part-way): the repeat refused, exit 1, running nothing, `last_request` left as found, the message naming `turpin status ENV`. Any other `request_id` runs as a new request, which writes its id with `running`. A request refused because the lock is held, and any under `--check`, write nothing. A repeat waits for the lock up to the `--wait` limit, else 60 minutes, and at the limit exits 75; it waits for a hook's *not yet* only where the command's own `wait` says so. A `request_id` is a version 4 UUID, which the host validates before it takes the lock, so a malformed one changes nothing; one that is not is an unexpected error (R48). A repeat answered from the record is, for `turpin`, the request's own result: after a `finished` deploy with exit 3, `turpin` goes on to `settle` on production as it would have. | §11 *The last request*; §6 |
| R59 | `turpin-host` owns the held-open input. It reads the request line, then starts a watcher that reads on to the end of input and there writes that file in the state folder. The file is keyed by process id, not by `request_id`, since a repeat shares its `request_id` with a request that may still be running, and two requests to one environment can run at once, one waiting for the lock. A deploy's steps look for their own file before each step and while they wait: the lock is taken in waits of one second (`flock -w 1`), and a hook's *not yet* is retried, each with a look between. A rollback looks only while it waits for the lock, so one holding the lock runs to its end. On exit, by a trap, `turpin-host` stops its watcher and removes its file; a file left by a killed request is never read. Every hook runs with its input from `/dev/null`, so a hook that reads its input gets end of file at once. | §6 *Interruption*; §11 |
| R60 | A state folder with no `state.json` but a `state` file or a `current` link, the layout of the Bash `turpin`, is refused by every `turpin-host` command that reads the state folder (`deploy`, `rollback`, `status` and `allowlist`), exit 2, naming it, since nothing says what it ran. The owner clears it by hand. | §11 |
| R61 | A gate run on a host is reported to `turpin` as one line on standard error, `@gate NAME RESULT` (`passed`, `refused` or `set-aside`), which `hosts.py` copies into the controller's run log and leaves out of what the operator sees. | §6 |
| R62 | A read of the board or git that cannot be made is never read as refused or as empty. The board model's `Unavailable` carries `transient`, true for a connection error, a timeout, 429 or a 5xx, which `turpin` maps to exit 75, and otherwise exit 2. A `ProfileError` is exit 2; any other exception is unexpected, exit 70. | §4 |
| R63 | The board model starts each `gh` and `git` it runs in a process group of its own, so a Ctrl+C reaches `turpin` alone and a read already running runs to its end. | §4; §6 *Interruption* |
| R64 | A hook on a host, from the deploy's step 7 on, is given `TURPIN_DEPLOY` (the deploy's number; for `restore-state` that of the deploy it undoes), `TURPIN_DEPLOY_DIR` and `TURPIN_COMPOSE`, a command line that runs Compose exactly as the deploy does: the project name, `--project-directory`, the env files and the compose files. `pre-deploy` and `post-deploy` are given none of the three. A `jobs` workload's hooks have no `TURPIN_COMPOSE` set (R80). `TURPIN_CURRENT` is `save-state`'s alone. | §8 |
| R65 | `turpin-host compose APP ENV ARGS...` runs Compose against `current`'s folder with the same arguments as the deploy's (one function makes them), holds the environment's lock, the deploy's own, while it runs, refuses at once where the lock is held, refuses where there is no `current` and, exit 1, for a `jobs` workload (R85), and needs no `sudo` rule. | §6; §11 |
| R66 | A hook is given `TURPIN_URL`, its environment's `url`, empty where there is none, on the host and on the controller. | §8 |
| R67 | Where an environment names no `ssh` alias, it is `[hosts.ENV].ssh`; its own `ssh` wins; with neither the profile is refused naming `environments.ENV.ssh`. | §8 |
| R68 | On a host's first deploy the restore (R12) puts back, with its old content, every host file the deploy overwrote, removes only those the deploy added, runs `compose down` only where `compose up` was started, and otherwise starts again each container that was running when the deploy began, after `restore-state`. A container that is gone is left. | §11 |
| R69 | `[turpin.build].args` names build arguments, each taken from `SHA`, `SHORT_SHA`, `VERSION` or `CREATED`; any other source is refused naming the key. The default `build` hook passes each to every image, under `--local` too. | §8 |
| R70 | Where production has no `turpin` state, `turpin release` reads `/health` through `[versions.deployed]` and the environment's `url` for the carried range, the *contains releases* gate and the emergency gate, and does not refuse; it takes the tag of the version naming the commit `/health` (or the host's record) reports, and refuses, naming each tag and its commit, where no tag of the version names it; with no commit reported, the release prefix's. A `/health` it cannot read refuses. | §9 |
| R71 | A difference that can be right as it stands is a question: `turpin release` asks for the reason, once for each, unless `--expect` or `--check` is given; `--confirm N=REASON`, repeatable, answers it without a terminal. With no reason it refuses, naming it. The record keeps each number and reason: in `carries.confirmed` for a package in the plan, which is carried and settled like any other, and in `carries.parts` for one that is not, which is not settled. A confirmation nothing needs is a note. The board model decides which differences can be confirmed. | §9; §10; owner 2026-12-28 |
| R72 | Where the technical profile sets `ships.carries_payload = true`, a move of the `programme` pin counts as reaching the image only where it changes a file the payload carries (`scripts/deliver/payload/`, and `common.sh`, `toml.sh`, `toml.awk` of `scripts/deliver/lib/`, named once in `board/shipping.py`) between the old pin and the new one, in `commit`, `range`, `ships` and, for the staged move, `paths`; a pin that cannot be compared ships. Without the key the pin is a path like any other and `ships.non_shipping` decides it. | §3 |
| R73 | `host-install ENV` makes `/var/lib/turpin/APP/` and `/var/lib/turpin/APP/ENV/` owned by the deploy user, mode 0700, and an empty `.env`, mode 0600, where none exists, and never overwrites an existing `.env`; a copier or builder gets neither. | §11 |
| R74 | The payload's `profile.json` holds only the keys a host reads (`application`, `release.required_hooks`, `release.overridable`, `turpin.fallback`, `turpin.workload`, `host_files`, `join`, `ephemeral`), so a change to another key changes nothing the image carries. | §3; §8 |
| R75 | Where the technical profile sets `ships.carries_payload = true`, an edit to the profile file (`app-profile.toml`) counts as reaching the image only where the profile cut to the keys a host reads (`HOST_READS` of `board/shipping.py`, the cut R74 makes the payload's `profile.json`) differs between the two commits, in `commit`, `range`, `ships` and, for the staged edit, `paths`; a profile that cannot be read or parsed at either commit, or is added or removed, ships. Without the key the profile is a path like any other. | §3 |
| R76 | Withdrawn: the plan and the commits are compared by work package (R107), so an issue with no milestone is not reported. | §9 |
| R77 | `[turpin].workload` is `"service"` or `"jobs"`. Where it is absent the workload is `service`. A malformed value is a fundamental technical error, exit 2, naming the key, found where it is read. It is a key a host reads (in `HOST_READS`, so it goes into the payload's `profile.json`), and each deploy's `meta.json` keeps it. | §2 *Application environments*; §8 *Also*, two profiles; §11 layout |
| R78 | Each step of a deploy acts as the workload of the deploy it applies to, read from that deploy's `meta.json`. A restore or a rollback acts as the workload of the deploy it ends on, and where it leaves a `service` deploy for a `jobs` one it runs `compose down` for the deploy it leaves. A command outside a deploy acts as `current`'s workload. | §11 |
| R79 | A `jobs` deploy runs no Compose: it writes no `running` and no `compose-up`, and runs no `compose up` or `down`. `join` may name files, which are copied and never run, or none; a `project` is unused. The deploy leaves no container running. | §2; §8 *A jobs application* table; §11 steps 7 and 9 |
| R80 | A `jobs` workload's hooks have no `TURPIN_COMPOSE` set. They do get `TURPIN_DEPLOY`, `TURPIN_DEPLOY_DIR` and `TURPIN_IMAGE_<NAME>`, as a `service` workload's do. | §8 |
| R81 | The exact-bytes check runs at step 9. For `service`, the running containers' `RepoDigests` must match. For `jobs`, each image must be on the host under its digest (`docker image inspect REF@DIGEST`). Under `--local`, either workload checks the image id and label. A failed step-9 check restores, as a failed `migrate` or `smoke` does. | §9 exact bytes, failure keeps previous; §11 step 9; §6 pivot row |
| R82 | `current.env`, in the environment's run folder (R94), is a copy of the `turpin.env` of the deploy that is then `current`: one line `TURPIN_IMAGE_<NAME>=REGISTRY/REPO@sha256:...` per image. It is written to a new file and renamed over the old, mode 0644, at the pivot, before the state's write. A restore's last write and a rollback's last write write it again, from the deploy they end on. A first deploy's restore removes it. It is written for `service` too. The state, not the file's presence, says whether a deploy finished. A failed write of it at the pivot is a failure before the pivot, so a restore; a restore whose own write fails ends `failed: the restore did not complete`. | §11 *The run folder* |
| R83 | For `jobs`, a restore and a rollback run no `compose up`. A first deploy's restore for `jobs` runs no `compose down` and no `docker start`. Host files and `restore-state` are handled as for `service`. | §11 *A restore*, *Rollback*; §8 *What a hook may leave stopped* |
| R84 | Turpin's side of *a job never starts while the host is changing*: from step 3 (the pull) to step 6 `state.json` is `preparing`, and nothing a job runs on changes: no container, host file or `current.env`. From step 7 of a deploy, and from step 1 of a rollback, until the request ends, it is `changing`. `pre-deploy` runs under `preparing`; `save-state`, `migrate`, `smoke` and `restore-state` run under `changing`. The run ends in `finished`, `restored` or a failed state. Other environments on the host are unaffected. The check, made by the application's timer script or its job, belongs to the application. | §8 *A jobs application*; §11 state table |
| R85 | `turpin-host compose` refuses a `jobs` workload, exit 1. | §6; §11 |
| R86 | `turpin status` and `turpin-host status --json` show the `workload`. For `jobs` they show the digests of `current`'s images that are on the host, and a missing image is reported as a difference, as a host file's is. | §6; §2 `Deployed`; §8 table |
| R87 | The workload is opt-in. With no key, a profile deploys as `service` and gains only `current.env` and `state` in the run folder, `workload` in `meta.json` and `workload` in status. To move from `service` to `jobs`, the owner first runs `turpin-host compose APP ENV down`, because a deploy neither stops containers a `service` deploy left nor starts any. Moving from `jobs` to `service` needs nothing brought down. | §8 *A jobs application* |
| R88 | A `dest` may contain `{env}`, and every `{env}` in it is expanded to the environment's name before the allowlist check and the install. The allowlist and root-ops hold the literal path, and `installed_host_files` holds the expanded `dest`. The `src` is never expanded, and a `{env}` in it is not refused. An expansion holds no `/` or `..`, by R95. `turpin status` compares host files with `{env}` expanded. | §11 *Host files per environment*; §9 allowed host files, release's host files |
| R89 | The *no mutual removal* gate (deploy and host-install) refuses two environments on one host that both install host files, unless every installed `dest` contains `{env}`. The set judged is the deploying environment's payload and every other environment's `installed_host_files` on the host; `host-install` judges the profile as installed and the others' installed sets. | §9; §11 *Host files per environment* |
| R90 | `host-install ENV` writes one line for each `{env}` destination, expanded for each environment of the profile on ENV's host that installs host files, so it keeps every other environment's lines. When the merge keeps lines for deploys, it expands each deploy's `dest` with the name of the state folder it reads. | §11 *The allowlist is merged*, *Host files per environment* |
| R91 | `turpin env create` makes a Compose project only for a `service` workload. | §6 |
| R92 | An application's scripts read the environment's image and state from its run folder (R94): `current.env`, and `state`, one line, the value of `state.json`'s `state`, beginning `none`, `preparing`, `changing`, `failed`, `finished` or `restored`. That is the supported interface; the application mounts the folder, not a file, read-only, so it sees each rename. | §8 *A jobs application*; §11 *The run folder* |
| R93 | In a rollback from `finished`, `restored`, `preparing` or `changing: rollback 2`, `restore-state` exiting 1 means *refused*, and it exits 1 only where nothing has changed since the rollback began, by this call or an earlier one; a hook killed part-way that finds its own partial restore exits 2 or more. The host writes back the `state`, `pending` and `target` that step 1 recorded as `rollback_from`, the rollback ends `refused` (exit 1, a gate's refusal, `last_request` `refused`), the release that was live keeps running, and the owner rolls forward. A write-back that fails leaves `changing: rollback 2`, and `turpin rollback ENV` tries again; where the host cannot record the outcome either, `last_request` stays `running` and it exits 70, naming the state folder. Any other non-zero exit leaves `changing: rollback STEP`, and `turpin rollback ENV` resumes at STEP; `restore-state` runs again only where STEP is 2. In a restore after a failed deploy, exit 1 is a failure like any other: `failed: the restore did not complete`. | §8; §11 *Rollback* |
| R94 | The run folder `/var/lib/turpin-run/APP/ENV/` is mode 0755 and owned by the deploy user, under `/var/lib/turpin-run` (root) and `/var/lib/turpin-run/APP` (the deploy user), each 0755. `host-install` makes the two parents and a folder for every environment of APP on the host that lacks one, ephemeral ones included; it leaves the files of an existing folder alone, and fills a new one from `state.json` and the `turpin.env` of its `current` deploy where they exist. `turpin env create` makes its own and writes `none`; `turpin env destroy` removes it. It holds `current.env` and `state`, each mode 0644, each written to a new file and renamed over the old; `state` holds `none` where `state.json` has no state or there is no `state.json`. Any user reads both files; only the deploy user and root read `state.json`. | §11 *The run folder*; §6 |
| R95 | Every environment name, in the profile and for an ephemeral environment, matches `^[a-z0-9][a-z0-9-]*$`. A name in the profile that does not match is a fundamental technical error, exit 2, naming the key; one given as a command argument, to `turpin` or `turpin-host`, is a usage error, exit 64, naming the argument. Nothing changes. | §8; §11 *Host files per environment*; docs/1.10 exit statuses |
| R96 | The run folder is at least as restrictive as `state.json`. `state` is written first, then `state.json`, on a move from `preparing`, `finished` or `restored` into `changing`, and after `state.json` on every other write that changes `state`; a write that leaves `state` as it is writes no `state`; a kill between the two leaves the run folder holding jobs off. `deploy` and `rollback` take the lock and clean up, removing the files of each process ID that is not live; read `last_request` and refuse a repeat recorded `running`; re-sync the run folder, except under `--check`; write `holder.PID` and `running` for a request that runs, except the requests R97 lists; and act, answering a repeat from the record or running the steps (under `--check`, the gates). `turpin status ENV --resync` takes the lock and re-syncs, and writes nothing else. The re-sync rewrites each file that is out of step, `current.env` (from `current`'s `turpin.env`, removed where there is no `current`) then `state`, and writes nothing to `state.json`; a request that fails it wrote no `running` and records no outcome. A request refused because the lock is held and `turpin-host compose` (which writes no `state.json`) do not re-sync. A failed write of `state` before `state.json`'s (step 7, a rollback's step 1) stops the request, exit 70 naming the run folder, outcome `failed`: at step 7 as a stop before step 7 (the state found written back, no restore, nothing a job runs on changed), at a rollback's step 1 with the state left as found. After it, from a state that holds jobs off (`changing`, or `failed: the restore did not complete`) into one that lets jobs run (a deploy's or rollback's pivot, a restore's end, a refused rollback's write-back): the host logs an error naming the run folder and `turpin status ENV --resync`; a request that would exit 0 exits 3, with `last_request` rewritten with exit 3 as for a failed prune and the outcome `finished`, and one that exits non-zero keeps its exit. After it in any other case (steps 3 to 6, `changing` to `changing`, a move into a failed state, a write-back before step 7): a logged warning. A failed re-sync stops the request before any other step, exit 70 naming the run folder; `--resync` failing exits 70. `turpin status ENV` shows both states and compares `current.env` with `current`'s `turpin.env`, taking no lock, and tests whether a request is live (R97). A live request is shown as running and nothing more. With none live: `last_request` `running` is shown as a request that died part-way or could not record its outcome; `state.json` at `changing` or `failed: the restore did not complete` names `turpin rollback ENV`; `preparing` with `last_request` `running` names a new deploy, which re-syncs first; a lag, unless `state.json` is at `preparing` and `last_request` `running`, names `--resync`, which makes the run folder match `state.json` whatever that holds and holds the lock. | §11 *The run folder*; §6 |
| R97 | Every `deploy` and `rollback`, a waiting one and `--check` included, writes `process.PID` in the state folder first, by rename as `state.json` is, so cleanup never reads a partial file, and then sets the trap that removes it on exit. It holds the boot ID and the process's start time. Before it writes it, the request removes every file under its own process ID. `request.PID` is the request line, written when it is read, `--check` and a waiting request included, and the payload steps read it through `TURPIN_REQUEST`. `note.PID` holds the request's notes for its result. `interrupted.PID` records nothing. A request that holds the lock and runs writes `holder.PID` with its `running` write, at step 4 of R96's order, and the same trap removes it; it records nothing. A repeat refused as recorded `running` or answered from the record, a request waiting for the lock, a rollback on a host with no `state.json`, `--check`, `turpin-host compose` and `--resync` write no `holder.PID`. A process ID is live where its `process.PID` exists, the process exists, and the boot ID and start time match; cleanup, run by the next `deploy` or `rollback` at step 1 as the lock is taken (`compose` does not), removes the per-process-ID files (`process`, `note`, `request`, `interrupted`, `payload`, `holder`) of each that is not, a file with no `process.PID` beside it counting as dead, so a waiting request's `interrupted.PID` stays. A request is live where its `holder.PID` exists and its process ID is live, which is what `turpin status` tests. | §11 *The last request*; §6 |
| R98 | The checkout a run acts on depends on how it was started. A run typed at a shell acts on the working tree of the current folder and ignores `TURPIN_REPO`, with a note on standard error where it names another checkout, which advises unsetting it in the shell's start-up file; outside a checkout it refuses, exit 2, advising to run from the application's checkout. A run passed on by another `turpin` (`TURPIN_CALLED=1`) or a build a timer starts on the builder (`TURPIN_ON_BUILD_HOST=1`) acts on `TURPIN_REPO`, else the current folder's working tree; outside a checkout it refuses, exit 2, advising to set `TURPIN_REPO`. Every command that reads the profile writes one line to standard error, once and before it changes anything, naming the application, the checkout and how it was chosen (`the current folder`, `TURPIN_REPO, passed on or timed`, or `the current folder, passed on or timed`), except a run another `turpin` called, whose standard error is that caller's protocol; the run log's `checkout` event records the application, the path and the way chosen; standard output carries none of these lines. | §6 *Which checkout* |
| R99 | An `oci-*` registry login (`oci-instance-principal`, `oci-api-key`) that the port makes (the controller's, builder's or copier's) is made when the component's credentials are ensured and made again at an age check once it is `OCI_LOGIN_RENEW_AFTER` old: the token command runs again, the login is made with its new token and the age counts from when the renewal started. The age is checked at the start of each registry operation, before each image's calls in an operation over several images (a build's pushes, a release's copies) and before a build's inspect. A `docker-config` login is made once, by `turpin login`, whatever its age. A renewal's token command and login are retried after a blip, as R51 says; a renewal that fails gives the error a failed first login gives, with the operation and, where it has them, the image and step it stopped at; a refusal names `turpin login COMPONENT`. | §3 *Logins*, *Validation and errors* |
| R100 | No `turpin` run takes its profile from `TURPIN_PROFILE`: a run reads the profile in the checkout's own `app-profile.toml`, whether a shell typed it or another `turpin` passed it on or a timer started it. A run typed at a shell writes one note on standard error where `TURPIN_PROFILE` names a file other than the checkout's own profile, advising unsetting it in the shell's start-up file, and none where it names that profile. A run passed on by another `turpin` (`TURPIN_CALLED=1`) or a build a timer starts on the builder (`TURPIN_ON_BUILD_HOST=1`) writes none. `turpin env create\|destroy` gives `turpin-host env` the profile of the checkout the run acts on in `TURPIN_PROFILE`, in the call's environment alone, and refuses a checkout with no profile, exit 2, before calling `turpin-host`. | §6 *Which checkout* |
| R101 | The tag `deployed/production` (`settings.DEPLOYED_TAG`) is an annotated tag that names the commit of production's last deploy or rollback that moved it, in the repository of every application Turpin deploys to production, with a version or without; only an environment whose role is production moves it. `turpin deploy` moves it once the deploy is live, after settle has run where the deploy has a record, whatever its result, and the application's `post-deploy` check exits 0 or the commit has no `post-deploy` hook; never under `--check`. It points at the deployed commit, its message one `key: value` per line: `action` (`deploy`), `deployed` (UTC, ISO 8601), `version` (only where there is one), `commit` and `image NAME` with each image's digest. `turpin rollback` on production moves it, once the rollback is done (done, or done with errors, exit 3), to the commit the host's state says production runs, its message saying `action: rollback`; a rollback that is refused, whose restore failed or that was interrupted leaves it; one interrupted after it began ends by the host's result (done: exit 0; done with errors: exit 3, the host's error kept; a failure: its exit), the message saying the interruption came after the rollback began, and, for done and done with errors, that the tag was left where it was, with the hand commands (the commands that move the tag by hand, given at the end of this row), but for a failure nothing of the tag, and a refusal of the first attempt before the host held the lock is only that refusal. A Ctrl+C whose host call then ends in an `ssh` blip is retried under the same request ID and the run ends by the retry's result (a deploy or rollback that the retry completes ends exit 0 with the tag moved), the message not saying the interruption came after the rollback began. On production, a deploy or rollback whose host call ends in a failure that leaves the host's outcome unseen, with or without a Ctrl+C before it (the retries run out, exit 75; an `ssh` error not retried, exit 70; or a repeat's end), keeps its own error and exit and adds the warning that the tag was left where it was, with the hand commands. For a deploy the commands are to be run only where `turpin status` shows the commit, with `turpin settle VERSION` run first where it shows the deploy live and the deploy has a record; a rollback's carry the placeholder `COMMIT`, to be replaced by what `turpin status` shows, and no settle. A Ctrl+C that ends the call as an interruption with its outcome unseen exits 130 with the tag not moved and the hand commands; an `ssh` error after a Ctrl+C is a failure that leaves the outcome unseen, and ends as the sentence on it says. A repeat after a blip that ends in the host's interruption (exit 130) or in an error (a refusal, with its own exit such as the lock wait limit, exit 75, or a failure of the host's own, such as exit 2) does not tell what the first attempt did, so it is unseen too, and the message of a `deploy` or `rollback` says the call may have reached the host, never that nothing changed or that the change is not live; the interruption says only that, and the error adds the earlier-attempt note, that an earlier attempt may have reached the host, unless it is an `ssh` failure already unseen; every other repeated call keeps its error's message. On production, a rollback's error that is both unseen and after the interruption gives the tag's warning and the earlier-attempt note where it has one, without the text that the interruption came after the rollback began; in a non-production rollback it gives that text, with the note where it has one and nothing of the tag. These cases say nothing of the tag: a failure of the first attempt that ends by the host's own exit, with or without a result; an `ssh` error of the first attempt that shows the call never connected (the key refused, the host key refused, the name not found, whereas a refused connection or a connect timeout is a blip, unseen once the retries run out); a non-production run; `--check`; `build` and `promote`. Moving it is `git tag -f -a` and a forced push of that one ref, with no tag followed; only `deployed/production` moves, and it is spent where `origin` holds the new tag; after a push that fails or is interrupted, `turpin` asks `origin`, and puts the local tag back unless `origin` is known to hold the new tag. A Ctrl+C during the move says the deploy is live or the rollback done, names the `git ls-remote` and gives the hand commands and, where the local tag cannot be put back, the `git fetch` that mends it; a first move interrupted before the tag is made leaves no tag; a second Ctrl+C that arrives while the local tag is put back says the local tag could not be put back, as does a failed put-back after an operating-system error or after a tag made but not read back; a Ctrl+C in the push followed by a second while `origin` is asked puts the local tag back; a Ctrl+C elsewhere, once the call may have reached the host and is not retried after a blip, in a production deploy or rollback says the tag was not moved and gives the hand commands. A Ctrl+C before the host call, one the host read and undid, one under `--check` and a deploy's whose host call then ends in the host's own error say nothing of the tag, and nor does one in a non-production run. A Ctrl+C during a production rollback's read of the host's state is honoured where the read returns: exit 130, the tag not moved, the message saying the rollback is done; a read retried after a blip ends by the retry's result, and a read that then fails ends as the warning that the host's state could not be read. A failure to move it (the check did not pass or could not run, exit 75 *not yet* included; the push failed, or git or the operating system failed the move; the host's state could not be read or has no `current`; a rollback was interrupted after it began) is a warning: the deploy or rollback stands with its exit, the tag is where it was (where `origin` could not be read after a failed push, the tag may have been left where it was), and the warning gives the commands that move it by hand, once the application's verification passes, in the form: the message `printf`'d into `git tag -f -a -F -`, then the push, the commit a placeholder only where it is not known, with the version and images to be added from `turpin status`. A commit that is not in the checkout is a warning naming `git fetch origin`. The run log records `deployed-tag` where it moved, `tag-held-back` where the check did not pass or could not run and `check-failed` with `name: deployed-tag` where the push or another git step failed, or the operating system failed the move; the other warnings log no event. `fetch_tags` takes a moved tag that a plain `git fetch --tags` refuses. `deployed/production` is no release tag to a reader of `tag_prefix` or `history_prefixes`: the profile reader and the board model's refuse a prefix it begins with and an empty one (which lists every tag), and `pin.py` does not count a checkout detached at it as kept on purpose. | §9 *The production tag*, §6 *Errors, results and the pivot*, §4 *Credentials used*, §13 |
| R102 | `turpin deploy` sends a build's source in its request as `source`, `{"branches": [...], "work_packages": [...]}`, worked out once per command, after the controller's gates and before the first call to the host, after a `git fetch origin` whose failure is logged and does not stop it; a Ctrl+C while it is worked out is an interruption before the host was called. `branches` holds the branches of `origin` and of the checkout whose tip is the commit, by name without `origin/`, each once, in name order; where none has it as its tip, the branches holding it, or `main` alone where `main` holds it. `work_packages` holds each issue named on a line beginning `Refs #N`, `Refs: #N` or `Delivers #N` anywhere in the message of a commit in `origin/main..COMMIT`, oldest first, each once, as written (`#N` or `OWNER/REPO#N`); it is empty for a commit on `main`. A git failure while working out either list leaves that list empty and is logged; it never stops the deploy. A missing or `null` `source`, or a missing or `null` list in it, names nothing; any other `source` that is not an object of lists of names makes the host's status unreadable. `turpin status` adds `(branch B, work package #N)` to each deploy's line, and `list` adds `, branch B, work package #N` inside the brackets of an environment's `runs no listed release` line, after its commit; a list of several reads `branches B1, B2` or `work packages #N1, #N2`, and an empty list or no `source` adds nothing. `list ENV` ends with ENV's `runs no listed release` line where ENV runs a build that is no listed release. | §6 *A build's source*, §11 |
| R103 † | `turpin deploy` to production refuses, at gate `valid-release` and before any image is copied: (1) a commit that lacks the commit production runs, or cannot be compared with it because the checkout lacks it; `--downgrade REASON`, kept in the run log, passes it, withdrawn or not; (2) a withdrawn release that contains what production runs; `--downgrade` does not pass it. A production with no `current` passes a release that is not withdrawn. A Ctrl+C during the read of production ends the deploy, however the read ends. Tags that cannot be fetched are said, and do not stop it. `--downgrade` is for the production role only. | docs/1.2 rule 3; §9 *Valid releases* |
| R104 † | `turpin release` refuses, at gate `contains-releases`, a commit that does not contain every valid release with a lower version (one that contains what production runs and is not withdrawn), or the release production runs, judged by its commit, naming each. A version with two tags is contained where either is. `--emergency` passes, and so does a release whose tag is pushed. Tags that cannot be fetched are said, and do not stop it. | docs/1.2 rule 3; §9 *Valid releases* |
| R105 † | `withdrawn/VERSION`, an annotated tag on `origin` at the release's commit with its version, time and reason, records a withdrawn release: one removed from production, or to be replaced or abandoned. A production deploy that is live records each release that left production, after settle and before the `post-deploy` check, and a production rollback records them once it is done; the tags are fetched first, and a deploy that goes forward records nothing. A release that waits and lacks what production runs is not valid, and is never recorded: it is valid again once that leaves production. `turpin withdraw VERSION REASON` records one, refuses an unknown version or an empty reason, and changes nothing on a rerun. A tag deleted on `origin` is dropped from a checkout at its next fetch. A failure to record, a failed fetch and a full disk included, is a warning that names the releases left and the command, and leaves the exit as it was, and the steps after it run. A Ctrl+C while recording exits 130 and says the same, with the production tag's note (R101); so do a production deploy that is interrupted once live or whose outcome is unseen, and a production rollback interrupted after it began or unseen. A read that fails before a rollback does not stop it, and a Ctrl+C during that read does, however the read ends. | docs/1.2 rule 3; §9 *Valid releases* |
| R106 | A planned release is an open milestone `plan-N`, whose number is one more than any in a milestone's title or description, open or closed. `turpin release` makes the one `--plan` names, or the only one open; with none open, several open and none named, or one named that is not open, it refuses and lists those open. With a plan to make it from, it refuses too where a milestone has the version's name already. The record's `plan` names it and the `release-check` hook reads it as `TURPIN_PLAN`. | §9; §10 |
| R107 | A commit delivers a package where it says `Delivers #N`; `Refs #N` is about it only. A reverted commit and its revert say nothing. A package with Route Production Release that the release's commits deliver is in the plan, or the release refuses, and no confirmation passes that. A planned package that no commit delivers refuses until confirmed. An open issue in the plan that is not a Production Release work package refuses. A package of another route, an issue and a closed number that is none are passed over; a closed package in the plan that a commit delivers refuses until it is reopened, and a package with no Route, planned or delivered and shipped, until it has one. A line that is nearly `Delivers #N` names its package, delivers nothing and is shown. | §9; docs/1.2 |
| R108 | A package that ships (a commit naming it by either trailer changes a file that reaches the image) and is neither delivered nor planned refuses until confirmed; so does a planned package that is delivered by commits that ship nothing. A shipping commit that names only a parent is a note. Every finding is listed at once. | §9; docs/1.2 |
| R109 | The commits compared are those from the release production runs that no other valid release contains; a withdrawn release's count as this one's. What an earlier valid release in the range carried is carried too, less a package whose delivery was reverted since; `--set-aside milestone` carries it too. An overtaken release is not valid, so its commits count as this one's. A commit ships its difference from its first parent; a revert of a merge covers what the merge brought. A release tagged under an earlier prefix counts. A rerun that finds a `VERSION-record` with another plan or other packages refuses. A merge that brings in what a valid release contains, and nothing else that ships, says nothing, and neither does one whose every commit is reverted. A commit made after an earlier release and reverted takes nothing from it, and an item landed again and carried is not dropped. | §9; §10 |
| R110 | The pre-flights (`board-release.py plans`, `board-check.py`, `board-refs.py landing`) find what the gate finds, from the same comparison, except a milestone that has the version's name; a package not landed yet is said and is no failure. `landing` also reports a trailer line it cannot read, says so and exits 0 where the repository has no technical profile, and exits 1 where git cannot be read. | §9 |

### Checked for contradiction

- R19 against R22 (a tag exists on a rerun) is reconciled by the resume, if the record matches. The design states both exits: a different record refuses (exit 1) and every step done says so (exit 0).
- R17 against docs/1.2 §1.0 is closed: the design says "a commit on `main`" and corrects §1.0 (design §5).
- R17's release production runs against docs/1.2's "last released tag" is closed by the design's wording. S50 is the case where they differ.
- R27 against docs/1.2 §2.5 is closed: a carried work package of any route advances.
- R87's "gains only" agrees with R82, R86 and R94.
- R93 against R57's "a rollback that switches to `previous` and fails leaves `changing: rollback`" is reconciled: exit 1 from `restore-state` at a rollback's step 2 is a refusal, not a failure, and changes only the state record; every other failure stays as R57 has it, resuming at its step.
- R84 against R9 is the same fact seen twice: `preparing` admits a new deploy and lets a job run because nothing a job runs on changed.

## 2. Conditions, grouped into dimensions

- **C1 command** (complete over §6): build · deploy · release · settle · rollback · status · list · prune · env create · env destroy · env list · host-install
- **C2 environment role** (complete): preview · test · rehearsal · production
- **C3 host placement** (complete): over ssh · local (`controller`)
- **C4 REF form** (complete): full SHA · short SHA (unique) · short SHA (ambiguous, refused: X12) · version with record · version without record · other name · absent
- **C5 REF on the remote** (complete): pushed · not pushed
- **C6 candidates for the SHA** (complete): all images present · some · none · registry query fails
- **C7 lock** (complete): free · held · held beyond the `--wait` limit
- **C8 `state.json` state** (complete): `finished` · `restored` · `preparing: STEP` · `changing: STEP` (killed by SIGKILL, or cut off by a reboot), before and after `compose up` from `pending` · `changing` from a rollback (killed part-way) · absent (first deploy) · `failed, no previous deploy` · `failed: the restore did not complete`
- **C9 hook** (complete, per hook): required and absent · required and not executable · optional and absent · exit 0 · exit 75 · other non-zero
- **C10 hook kind** (complete): gate · step · check
- **C11 deploy failure point** (complete): none · before `save-state` · `save-state` · `migrate` · host files · `compose up` · `smoke`
- **C12 previous deploy on ENV** (complete): exists · none
- **C13 rehearsal cycle position** (complete): first deploy of the cycle · later deploy
- **C14 the first deploy's target** (complete): production's current record, read from its host state · other · production runs a build with no record (†)
- **C15 rehearsal state against the release commit** (complete): runs its digests, finished, smoke passed · runs them, smoke failed · runs them, unfinished · runs another commit · never deployed
- **C16 commit ancestry** (complete): on `origin/main` · not on `main`, descends from the release production runs with no post-tag `main` commit · descends but holds a post-tag `main` commit · does not descend from the release production runs
- **C16a newest tag against the release production runs** (complete): the same tag · the newest tag is a release made but not run (0.10.1 made, 0.10.0 runs)
- **C17 required checks** (complete): all `success` · one failing · one missing
- **C18 version** (complete): new and higher · tag exists · record exists · equal to or lower than the newest tag of any prefix
- **C19 plan against commits and files** (complete over the design's table): agree · planned, not delivered, nothing of it shipped · planned, not delivered, part of it shipped · delivered, not planned · shipped, neither · planned and delivered, not shipped · planned, and a parent, an issue or a package of another route · named only by commits that ship nothing · a commit that ships and names only a parent · delivered only on `main` (emergency)
- **C20 release progress on a rerun** (complete): nothing done · copied, no tag · tag present with a matching record · tag present with a different record · all steps done
- **C21 owner confirmation** (complete): typed correctly · typed wrongly · `--expect` matching · `--expect` not matching
- **C22 override** (complete over §6): none · `--emergency` · `--skip-rehearsal` · `--unrecorded` · `--off-level` · `--set-aside` (overridable, including `milestone`) · `--set-aside` (not overridable) · flag without reason · `--wait` · `--check`
- **C23 settle item** (complete over the record): Production Release work package · non-project issue · milestone · work package of another route, referenced in the release's commits but in its own date milestone · parent
- **C24 settle progress** (complete): none done · some done · all done · `gh` fails
- **C25 registry credential** (complete): the component's own · another component's
- **C26 image arch** (complete): single · multi-arch index
- **C27 record version** (complete): 1 · unknown · tag without JSON
- **C28 host file** (complete): equal · edited · missing · new in this release · dropped in this release · on rollback, extra in the current release
- **C29 the version on `main` at an emergency** (complete): above the emergency · equal to it
- **C30 post-deploy check** (complete): exit 0 · non-zero, with the deploy otherwise exit 0 · non-zero, with the deploy otherwise exit 3
- **C31 source of production's level** (complete, †): host state over ssh, agreeing with the last settled record · host state over ssh, differing from it
- **C32 test boxes of a work package in the plan** (complete): all ticked · one unticked · neither heading · one unticked, with `--emergency`
- **C33 a value's form, in an argument or the version file** (complete over the two forms an argument carries): valid · a bad version · a non-hexadecimal commit · a short commit resolving to one build · a short commit resolving to none or to several
- **C34 Oracle's reply** (complete): valid · whole but invalid (an unknown media type, a missing field, a digest other than the one asked for, an OCID of the wrong kind) · not in the tool's format at all · a manifest unknown on a read · a manifest unknown where the operation needed it
- **C35 one call's attempts** (complete over the retry rule): success · a network error then success · 503 then success · 429 on every attempt · 503 on every attempt · a timeout on every attempt · authorisation refused · `skopeo` exit 2 with a network error's text
- **C36 failure part way** (complete): promote, none · promote, after some images, before the record · promote, at the record · remove, between its check and its delete
- **C37 a delete answered `NotAuthorizedOrNotFound`** (complete): on its first attempt · after an attempt that timed out or got a 5xx, the fresh find finding nothing · the same, the fresh find finding the image
- **C38 deploys on a host** (complete): two or fewer · more than two
- **C39 where a step fails, against its command's pivot** (complete over the four commands that name one): deploy, before `save-state` · deploy, after `save-state`, at `smoke` · deploy, after `finished` (the host's prune; settle on production) · release, before the tag · release, after the tag · settle, one action of several · prune, one delete of several
- **C40 the type of an error that stops the run** (complete over the types): business · technical, fundamental · technical, a blip whose retries ran out · unexpected
- **C41 a result's fields** (complete over R56): a cause nested from a registry call · `violations` on a refused value · a tool's error text holding an identifier · `turpin-host status --json` with no error
- **C42 the last request on taking the lock** (complete over §11 *The last request*): a different `request_id` · the last one's with outcome `finished` · `finished` with the exit 3 of a failed prune · `failed` · `refused` · `interrupted` (a deploy only) · `running` · a `request_id` that is not a version 4 UUID
- **C43 the repeat's wait** (complete): the lock free · the lock held beyond the limit · a hook's *not yet*, with and without `--wait`
- **C44 an image's labels in its layout, read before any push** (complete): `revision`, `version` and `created` as the build set them · `revision` another SHA · `version` not the version file · `created` not `TURPIN_CREATED`
- **C45 a read of the board or git** (complete over R62): made · a connection error · a timeout · 429 · a 5xx · authorisation refused · a `ProfileError` · another exception
- **C46 where an interruption finds the host** (complete over R59): between two steps · waiting on the lock · waiting on a hook's *not yet* · a hook reading its input
- **C47 workload key** (complete): absent · `"service"` · `"jobs"` · malformed (`"job"`, `""`, a number)
- **C48 workload of the deploy a step ends on against the deploy it leaves** (complete over the four pairs, for a deploy, a restore and a rollback): service/service · jobs/jobs · service leaving, jobs ending · jobs leaving, service ending
- **C49 step-9 check** (complete): every image on the host under its digest · one image removed after the pull · `--local` id and label match · `--local` label differs
- **C50 `current.env` and `state` after** (complete): no deploy yet · a pivot · a restore with `current` · a first deploy's restore · a rollback · a failed restore · a planted kill between the `current.env` write and the move's write, and between the two writes of `state` and `state.json`, in each order (into `changing`, out of it; deploy, first deploy, rollback) · a failed write of `current.env` at the pivot, with the restore's own write failing too · a failed write of `state` before `state.json`'s (step 7, a rollback's step 1), after it from a state that holds jobs off (`changing`, `failed: the restore did not complete`) into one that lets jobs run (a deploy's pivot, a rollback's and a restore re-run's end, with exit 0 becoming 3; a non-zero exit kept) and after it elsewhere (a warning, a write-back before step 7 included), and in the step-1 re-sync · an outcome-only write of `state.json`
- **C51 a host file's `dest`** (complete): no `{env}` · one `{env}` · `{env}` twice · a `src` containing `{env}`
- **C52 environments on one host installing host files** (complete for the gate): one · two, every `dest` with `{env}` · two, one `dest` without · two, every `dest` of the deploying payload with `{env}` and the other's installed set from an older deploy with a `dest` without
- **C53 host-install lines** (complete): ENV alone · ENV and another environment on the host installing host files · one on the host with `host_files = false` · one on another host · a rerun for the second environment · a `dest` that the profile dropped and a deploy still lists
- **C54 the state while a host hook or the pull runs** (complete over the host's hooks): the pull · `pre-deploy`, answering 0 and 75 · `save-state` · `migrate` · `smoke` · `restore-state` in a restore · in a rollback · in a first deploy's restore
- **C55 `turpin-host compose` by `current`'s workload** (complete): service · jobs · no `current`
- **C56 jobs status** (complete): every `current` image on the host · one removed by hand
- **C57 `restore-state`'s exit, against the request it runs in** (complete): 0 · 1 · another non-zero · killed before its copy · killed after its copy began, each in a rollback from `finished` · from `preparing` · from `changing: rollback 2` (a rerun) · a restore after a failed deploy · a first deploy's restore; and in a rollback's rerun at step 3 or later, where `restore-state` does not run
- **C58 the run folder** (complete): `host-install` on a host with none, making the parents · `host-install` again, files present · `host-install` for an environment that has deployed, and for one that has not, ephemeral ones included · `turpin env create` · `turpin env destroy` · read by root, the deploy user, the environment's user and another user
- **C59 an environment name** (complete): lower-case letters, digits and hyphens · a leading hyphen · upper case · an underscore · a `/` or `..` · the empty name; each as a profile environment and as an ephemeral one
- **C60 the run folder against `state.json`** (complete, each lag met by a deploy and by `--resync`, each request met on the `finished` lag): the lag, `state` at `changing` while `state.json` says `preparing`, `finished` or `restored` · `current.env` missing · `current.env` another deploy's; the request, a deploy · a rollback · a repeat answered from the record · `status ENV --resync` · a repeat recorded `running` · a request refused because the lock is held · a request under `--check` · `turpin-host compose`
- **C61 what `status` reads** (complete, each condition met with the others false where it can be): a live request · no live request and `last_request` `running` · no live request and `state.json` at `changing` · no live request and `state.json` at `failed: the restore did not complete` · no live request and `state.json` at `preparing` with `last_request` `running` · no live request and a lag, unless `state.json` is at `preparing` and `last_request` `running`
- **C62 the per-process-ID files** (complete): `process.PID` written first by a deploy, a rollback, a waiting request and a request under `--check`, which then sets the trap · `holder.PID` written at step 4 with `running`, by a request that holds the lock and runs · `holder.PID` not written by `--check`, a repeat refused as recorded `running`, a repeat answered from the record, a request waiting for the lock, a rollback on a host with no `state.json`, `compose` or `--resync` · `process.PID` or `holder.PID` removed on exit · `process.PID` whose process is alive and matches · whose process ID is alive but not `turpin-host` · whose boot ID differs (a reboot) · whose process is gone · a waiter's `interrupted.PID` whose `process.PID` is live when cleanup runs · the same with a dead `process.PID` · a file with no `process.PID` beside it · a file left under a process ID that a new request now has, removed before it writes `process.PID`

## 3. Outcomes

| | outcome |
| --- | --- |
| O1 | Exit 1. The run log and stderr name the refusing gate. A before-and-after snapshot of the registry, the host's containers and the state folder (`state.json`'s `last_request` apart, which records the outcome after the lock), git refs and the `gh` stub log shows no change. |
| O2 | Candidates holds `SHA-IMAGE` for each profile image. Stdout prints each digest. The labels `revision` = SHA, `version` = the version file and `created` = the build's start, the same on every image of the build. |
| O3 | No push reaches the registry log for an image already present, and that image's digest is unchanged. |
| O4 | Exit 0. The containers' `RepoDigests` equal the named digests. `state.json` names a new `deploys/<n>` as `current` and the earlier one as `previous`, and `state` = finished. |
| O5 | The steps ran from `/turpin/` extracted from `payload_image`. A sentinel in the operator's working-tree copy is never touched. The joined files in `current/` equal the payload's own, or the environment's own `join`. |
| O6 | Hook calls were logged in the order R11 gives, each with the R29 environment variables. |
| O7 | After a failure: `restore-state` was called with `pending`'s number and the data is as before the deploy, `current` unchanged and `pending` cleared, its folder kept, the previous digests are running, the previous host files are in place, and the exit is by the error's type (1 for a hook's refusal or failure). |
| O8 | Host files have the payload's content and mode. The stub `systemctl` saw `daemon-reload`, then enable and restart for the marked units. |
| O9 | `status` reports a host file that differs, and is quiet when the files are equal. |
| O10 | Releases holds each digest identical to candidates (skopeo inspect), and holds `VERSION-record`. The annotated tag `vVERSION`'s message parses to the same JSON. Every §10 field is present. `set_aside` is `[]` when no gate was set aside. |
| O11 | `main` holds the bumped version. The stub `gh` saw the Release, with notes from the previous tag of any prefix, and the plan's milestone renamed to the version, its description naming the plan. |
| O12 | The override's reason appears in the record field (`emergency`, `rehearsal_skipped`, `set_aside`) where there is a record, and always in the run log. |
| O13 | The stub `gh` saw a retrospective issue naming the reason and what was skipped. |
| O14 | Settle: the stub `gh` saw exactly the record's work packages moved to Post-deployment, and nothing done to a work package of another route, the issues closed as completed with a comment, and the milestone closed. A rerun makes no new mutation. |
| O15 | The deploy stands (O4 holds), and the exit is 3 with the items left listed. |
| O16 | `--wait` blocks, then proceeds once the lock frees or the hook returns 0. |
| O17 | The registry refuses another component's write. The component's own credential succeeds. |
| O18 | A canary secret, from `.env`, the credential and the hidden prompt, appears in no log, record, tag, profile or terminal echo. |
| O19 | Grep finds no application name in `scripts/deliver/`. A second dummy profile drives every CI scenario. |
| O20 | `--check` exits 0 or 1 with every gate named in the log, and the O1 snapshot shows no change. |
| O21 | The host image list holds exactly the current and previous sets. |
| O22 | Prune leaves every release, every candidate referenced by an environment's current or previous deploy, and every candidate newer than the newest release. It removes the rest. |
| O23 | The run log names every gate that §9 lists for the command. |
| O24 | After a first deploy fails past `save-state`: `restore-state` was called, `state` = `failed, no previous deploy`, `save-state` was given no `TURPIN_CURRENT`, the new containers were stopped, `pending` and `pending`'s host files were removed, its folder kept for the next prune, the exit is by the error's type, and stderr names the application's fallback. |
| O25 | The host-file set equals the intended deploy's set exactly: files the intended deploy carries have the payload's content and mode, and files it does not carry are absent. |
| O26 | Exit 3. What was done before the failed step stands, the steps that do not need it ran, the run log holds its result at severity *error*, and the message names the command that reruns it. |
| O27 | A repeat answered from `last_request`: the recorded exit, the run log saying it was answered from the record, nothing run (O1's snapshot shows no change, and `last_request` is as it was). |
| O28 | A rollback ran to its end: `restore-state` was given the number of the deploy being left, `previous`'s digests are running and its host files are in place, `current` is the former `previous`, `previous`, `pending`, `target` and `rollback_from` are cleared, the state is `restored`, exit 0. |
| O29 | The run log names each gate that ran on the host with its result (`passed`, `refused` or `set-aside`), and the operator's screen holds no `@gate` line. |
| O30 | A `jobs` deploy: O4's state holds (`current`, `previous`, `finished`), exit 0; the stub `docker` log shows no `compose` call and no container started by Turpin; `deploys/N` has no `running` and no `compose-up`; `meta.json` has `workload` = `jobs`; the step-9 check is logged once for each image's digest; O31 holds. |
| O31 | The run folder: mode 0755, owned by the deploy user; `current.env` byte-equal to `deploys/<current>/turpin.env`, one `TURPIN_IMAGE_<NAME>=REGISTRY/REPO@sha256:<64 hex>` line per profile image; `state` one line equal to `state.json`'s `state`; each file mode 0644, a new inode at each write, no temporary file left beside it; the state folder still 0700. |
| O32 | Each host hook of a `jobs` deploy: has `TURPIN_DEPLOY`, `TURPIN_DEPLOY_DIR` and `TURPIN_IMAGE_<NAME>` set; has `TURPIN_COMPOSE` unset (`${TURPIN_COMPOSE+x}` empty); `pre-deploy` has none of the deploy's three variables. |
| O33 | `{env}` expanded: the file is at the expanded path with the payload's content and mode; nothing is at the literal `{env}` path; `installed_host_files` and the allowlist hold the expanded path; the stub `systemctl` saw enable and restart of the expanded basename. |
| O34 | Every other environment on the host is byte-equal before and after: its `state.json`, run folder (`current.env` and `state`), `deploys/`, host files, allowlist lines and images. |
| O35 | The run is identical to the same run with no `workload` key, apart from the run folder, `meta.json`'s `workload` and status's `workload`. |
| O36 | A rollback refused by `restore-state`'s exit 1: exit 1 naming `restore-state`; `last_request` `refused`; the state, `current`, `previous`, `pending` and `target`, `current.env`, host files and images exactly as before the rollback (O1's snapshot, `last_request` apart); no `compose` call after `restore-state`. |

## 4. Matrix

**Deploy: C2 × C4** (✓ accepted · ✗ refused · ? gap)

| | full SHA | short SHA unique | short SHA ambiguous | version with record | version without record | other name / absent |
| --- | --- | --- | --- | --- | --- | --- |
| preview, test, rehearsal | ✓ | ✓ | ✗ (X12; S58) | ✓, resolved in candidates | ✓ if the build exists, by its SHA | ✗ |
| production | ✗; `--unrecorded` ✓ (X8) | ✗ | ✗ | ✓ from releases | ✗; `--unrecorded` ✓ | ✗ |

### Release: C15 × C22

| | none | `--skip-rehearsal` | `--emergency` |
| --- | --- | --- | --- |
| runs, finished, smoke passed | ✓ | ✓ (recorded, retrospective raised) | ✓ if C16 allows |
| smoke failed / unfinished / other commit / never | ✗ | ✓ | ✗ unless also `--skip-rehearsal` |

### Release: C16 × emergency flag

| | on `origin/main` | descends, clean | descends, holds post-tag `main` | does not descend |
| --- | --- | --- | --- | --- |
| no flag | ✓ | ✗ | ✗ | ✗ |
| `--emergency` | ✗, because it holds `main` after the tag | ✓ | ✗ | ✗ |

In this matrix "the tag" is the release production runs, not the newest tag. S50 is the case where they differ.

**Release rerun: C20.** Nothing done: full run. Copied, no tag: the copy is a no-op and the run resumes at the record. Tag with a matching record: resume at the GitHub Release. Tag with a different record: ✗, exit 1. All done: says so, exit 0.

**Failure point: C11 × C12.** Before `save-state` with a previous deploy: O1, nothing changed. Before `save-state` with none: O1. From `save-state` on, with a previous deploy: O7. With none: O24 (S57).

**The host's state against a new deploy and against `turpin rollback`** (R9 for
the first column, R57 for the second; design §11's state table). Each cell gives
the table's outcome and the scenario that shows it. A rollback's exit 0 is O28;
a refusal is exit 1, O1.

| state | a new deploy | `turpin rollback` |
| --- | --- | --- |
| none | runs: S57's first deploy to a bare environment | refuses, naming the fallback: S98 |
| `preparing: STEP` | runs, numbering past `pending`'s folder: S94, S95 | switches to `previous`, clearing `pending`: S99 case 1; with no `previous`, refuses, naming the fallback: S99 case 2; refused by `restore-state`'s exit 1, `preparing` written back: S157 case 2 |
| `changing: deploy` | refuses, naming the step and `turpin rollback ENV`: S13 | a restore: S96 cases 1 and 2; `restore-state`'s exit 1 a failure of the restore: S157 case 4 |
| `changing: rollback` | refuses, naming the step and `turpin rollback ENV`: S100 | the rollback again from its step, after a kill: S96 case 3; after a failure that did not kill it: S101; a rerun at step 2 refused by `restore-state`'s exit 1, the state written back to `rollback_from`: S157 case 5; a rerun past step 2 never runs `restore-state`: S157 case 8 |
| `finished` | runs: S16 | switches to `previous`: S31; with none, refuses, naming the fallback: S31; refused by `restore-state`'s exit 1, the state written back: S157 case 1 |
| `restored` | runs: S13, S97 | after a restore, switches to `previous`: S97 case 2; after a finished rollback, refuses, naming the fallback: S102 |
| `failed, no previous deploy` | runs: S57, S94 | refuses, naming the fallback: S103 |
| `failed: the restore did not complete` | refuses, naming `turpin rollback ENV`: S95 | the restore again, a first deploy's where there is no `current`: S96's first deploy; where there is a `current`: S104 |

**The last request: C42 outcome × kind of request** (R58; design §11 *The last
request*). The cells are what a repeat of the same `request_id` gets. A
different `request_id` runs as a new request under the table above: S93's last
case.

| outcome | a deploy | a rollback |
| --- | --- | --- |
| `finished` | answered with the recorded result, running nothing: S93 case 1; with the exit 3 of a failed prune, answered with exit 3: S105 | answered with the recorded result: S93 case 2 |
| `failed` | answered with the recorded result: S106 case 1 | answered with the recorded result: S106 case 2 |
| `refused` | answered with the recorded refusal: S94 case 1 | answered with the recorded refusal: S93 case 3, S157 case 6 |
| `interrupted` | run again: S91 case 1, S94 case 2, S108 case 2 | never written: S90's rollback |
| `running` | refused, naming `turpin status ENV`, `last_request` as found: S94 case 4 | the same: S107 |

The repeat's wait, and a `request_id` that is not a version 4 UUID, have
scenarios of their own: S108 and S109.

## 5. Scenarios

| | Scenario | Conditions | Outcomes | Kind |
| --- | --- | --- | --- | --- |
| S1 | Build an unpushed commit; push it; build; build again. | C5, C6 none→all | O1, then O2, then O3 | CI |
| S2 | Build with the operator's tree dirty. | C5 | O2; the image content is the commit's | CI |
| S3 | Build with only one of two images present; build with the registry query failing. | C6 some, fails | O3 for the present one, O2 for the other; then the build stops, exit 75 (a blip) or 2 (fundamental), with the registry unchanged | CI |
| S4 | Build with no `build` hook, then with one; each again under `--local`. | C9 | `docker buildx bake --builder turpin` with OCI output per target, its layouts pushed, then the hook is called and its layouts pushed; under `--local`, `bake --builder turpin --load` and the hook given `TURPIN_LOCAL=1`, nothing pushed | CI |
| S5 | Multi-arch build, then a deploy of it. | C26 | O2 with an index digest; O4 matches it | CI (buildx + qemu) |
| S6 | Deploy to rehearsal a SHA with no build; build; deploy over ssh. | C6, C3 ssh | O1, then O4, O5, O6, O8 | CI |
| S7 | Deploy to preview on the controller, with the preview's own `join`. | C2 preview, C3 local | O4; the joined files are `docker-compose.preview.yml` and `Caddyfile.preview` from the payload; no ssh call | CI |
| S8 | A registry tag repointed so the digest's revision label is another SHA; then a true image. | R7 | O1, then O4 | CI |
| S9 | Deploy while the lock is held; release it; deploy; `--wait` while held. | C7, C22 | O1, then O4, then O16 | CI |
| S10 | `pre-deploy` exits 1, then 75, then 75 with `--wait` returning 0 later, then 0. | C9 | O1; O1's snapshot with exit 75; O16; O4 | CI |
| S11 | A required hook missing, then not executable, then present; an optional hook missing. | C9 | O1, O1, O4; the optional one is a no-op | CI |
| S12 | `--set-aside pre-deploy R` where overridable and where not. | C22 | O4 + O12; O1 | CI |
| S13 | A deploy is killed after `save-state`, then rerun, then `turpin rollback`, then deployed. | C8 | O1 (it names the step), then O7-like restore, then O4 | CI |
| S14 | `migrate` fails; `smoke` exits non-zero; a host-file install fails; `compose up` fails. | C11, C12 exists | O7 each | CI; REH for TLE's real hooks (S33) |
| S15 | A new host file; an edited one; status before and after. | C28 | O8, then O9 then quiet | CI; REH (S34) |
| S16 | Three deploys in a row on one host. | R14 | O21 | CI |
| S17 † | A rehearsal cycle's first deploy is a SHA, not production's record; then production's record; then a SHA with `--off-level R`; a later deploy in the cycle with any SHA. | C13, C14 | O1, O4, O4 + O12, O4 | CI |
| S18 | Release while rehearsal runs another commit; with smoke failed; unfinished; then passed. | C15 | O1 ×3, then O10, O11 | CI |
| S19 | Release with `--skip-rehearsal R` against a rehearsal that never deployed. | C22 | O10, O12, O13 | CI |
| S20 † | Release a commit not on `main`; then the same commit with `--emergency R`, cut from the tag of the release production runs; then an emergency commit holding a post-tag `main` commit; then one not descending from that tag. S50 is the case where that tag is not the newest. | C16 | O1, O10 + O12, O1, O1 | CI |
| S21 | Release with a required check failing, then missing, then `success`. | C17 | O1, O1, O10 | CI |
| S22 | Release where the version file names a version whose tag exists; whose record exists; one lower than a `prod-` tag; then a new, higher version. | C18 | O1 ×3, O10 | CI |
| S23 | A package planned and not delivered; one delivered and not planned, then with `--confirm`; a parent in the plan; a landed package that only `Refs` names, confirmed without a reason and with one. | C19 | O1; O1 twice; O1; a usage error, then O10 with the number and reason in the record | CI |
| S24 | `release-check` exits 1; `--set-aside release-check R` where overridable; exits 0. | C9, C22 | O1, O10 + O12 (the record's `set_aside` names `release-check`), O10 (`set_aside` is `[]`) | CI |
| S25 | The owner types the wrong version; `--expect` mismatched; typed correctly. | C21 | O1, O1, O10 | CI (pty) |
| S26 | Release fails at the record push; rerun. Fails at the GitHub Release; rerun. Rerun when all is done. A tag holding a different record. | C20 | O1-like with nothing spent, then O10; exit 3, then O11 without a second tag; "all steps done", exit 0, no mutation; O1 | CI |
| S27 | Normal bump; an emergency when `main` holds the emergency's number. | C29 | O11; `main` moves to the next patch and no issue is changed | CI |
| S28 | A reader given record version 2; a text tag `v0.10.1`; a `prod-` tag. | C27 | O1; history only, not deployable as a record | CI |
| S29 | Production deploy of a version with no record; with `--unrecorded R` by SHA; of a recorded version; of a raw SHA without a flag. | C2 production, C4 | O1; `SHA-IMAGE` in releases, no tag, O12, settle moves nothing; O4 + O14; O1 | CI |
| S30 | Production deploy of a record carrying a Production Release work package and a non-project issue, where the release's commits also reference an Application Tooling work package in its own date milestone, and settle's `gh` fails partway; then `turpin settle VERSION` is rerun; then rerun again. | C23, C24 | O15; O14, with the Production Release work package moved and the Application Tooling one untouched; no new mutation | CI |
| S31 | Rollback with a previous deploy; with none. | C12 | `restore-state` called, `previous`'s digests and host files in place, `current` now the former `previous` and `previous` cleared, the state `restored`, exit 0; O1 naming the fallback | CI |
| S32 | Each command's run log and exit codes; `--check` on deploy and release. | R31, R32 | O23, O20 | CI |
| S33 | TLE's real hooks on rehearsal: snapshot, `--migrate-only`, `/health` within 60 s; smoke failure injected. | R12, R29 | O4; then O7 with the database restored | REH; the snapshot contract on the real hooks is delphside/tile-lite-elite#555's (S97's real half, part 8) |
| S34 | Host files on the rehearsal VM: the backup script and timer installed, the unit enabled; a file edited by hand. | R13 | O8 with real systemd; O9 | REH |
| S35 | Instance-principal pull on rehearsal; rehearsal's identity trying to read releases or write candidates. | R33, R39 | pull ✓; refused | REH |
| S36 | A measured pull on rehearsal within `pull_timeout`; in CI, a throttled pull beyond it. | R35 | REH: within; CI: O1 | REH + CI |
| S37 | A deploy waits on the lock held by the application's own heavy run (the backup). | R8 | O1, then O16 | REH |
| S38 | A reboot of the rehearsal VM mid-deploy, then rerun. | R9 | from `save-state` on, O1 naming the step reached; before it, the rerun admitted and giving O4 | REH |
| S39 † | TLE's move: the first `turpin deploy` to rehearsal with `--off-level "first turpin deploy"`; then `deploy.sh` at production's previous commit puts rehearsal back. | R41 | O4 + O12; the old compose and image names running, with `/health` | REH |
| S40 | Release copy by the copier with skopeo; another component's credential writing releases. | R33 | O10; O17 | CI (htpasswd per component) |
| S41 | `env create` with secrets at a hidden prompt, then `env destroy`. | R37 | the user, the state folder, `.env` and the project exist, then are gone; hooks called; O18 | CI (pty) |
| S42 | `host-install` on a bare host container, then again. | R38 | `turpin-host`, `jq` and the sudo rule present; then updated | CI; REH |
| S43 | Prune with a mix of candidates, including one built from a commit dated after the newest release but whose `created` label is before it. | R36 | O22; the `created` label decides | CI |
| S44 | A canary secret through every command. | R34 | O18 | CI |
| S45 | The tool contains no application name; a second dummy app runs S1, S6 and S18. | R1, R2, R48 | O19; `build` with `TURPIN_REGISTRY` missing from the dummy app's `APP.env` exits 2, naming the key; so does `turpin-host deploy` on a host whose `.env` lacks it | CI |
| S46 | `status` and `list` on an environment after two deploys. | R40 | the digests, the matched record, the state, host-file equality; the records beside the current one | CI |
| S47 | The board reads `v0.10.2` as released and `prod-*` as history. | R41 | the board scripts' output | CI |
| S48 † | The source of production's level. The stub `ssh` to production returns a host state whose record is 0.10.2, while the last settled record is 0.10.1. A rehearsal's first deploy of the cycle at the last settled record's digests; then at the host-state record's digests. | C13, C14, C31 | O1, with the run log showing the ssh read; then O4 | CI |
| S49 † | Production's host state shows a build with no record. A rehearsal's first deploy by SHA; then the same with `--off-level R`. | C14 | O1 naming the gate; then O4 + O12 | CI |
| S50 † | Emergency where 0.10.1 is made and 0.10.0 is what production runs, production having no `turpin` state, so the stub `/health` reports 0.10.0: a commit cut from `v0.10.1`; then one cut from `v0.10.0`. Then a production with `turpin` state, whose record (read from the stub ssh host state) names a release that is not the newest tag: the same two cuts. | C16, C16a | O1 (it holds `main` commits after the release production runs); O10 + O12; the same results | CI |
| S51 | A parent's `Refs` is the only evidence for its one planned work package; then for its two. | C19 | O1 for both, the parent's commit a note; then each work package delivered, O10 | CI |
| S52 | An emergency (C29 = equal to the emergency's number) whose plan holds a package that only `main` delivers; then with a plan of its own while another is open, not named and named. | C19, C29 | O1 naming the milestone gate; O1 listing both plans; then O10 + O12, and the other plan is unchanged | CI |
| S53a | The release's commits deliver an Application Tooling work package that is not in the plan; the same one in the plan; a Production Release one that is not in the plan. | C19 | O10, the tooling work package neither counted nor carried; O1; O1 naming the milestone gate | CI |
| S53b | A work package in the plan with an unticked test box; one with neither heading; all ticked; then `--emergency` with an unticked box. | C32 | O1 naming the tests-passed gate; O1; O10; O10 with the unticked box reported | CI |
| S53 | `--set-aside milestone R`, five cases: (1) the plan disagrees, no flag; (2) the flag without a reason; (3) the flag where the profile does not list `milestone` in `overridable`; (4) the flag with a reason where it is overridable; (5) the plan agreeing, no flag. | C22, C19 | O1; O1; O1; O10 + O12, with the record's `set_aside` = `[{"gate":"milestone","reason":R}]` and `carries` the plan's work packages; O10 with `set_aside` empty | CI |
| S54 | `--wait=1` with the lock held beyond the limit; with a hook returning 75 beyond it; with the lock freed within it. | C7, C9, C22 | exit 75, naming the lock, and O1's snapshot shows no change; the same, naming the hook; O16 then O4 | CI |
| S55 | A host file the previous deploy installed and this one drops; then `status`. | C28 | O25 (the dropped file is gone, the others have the payload's mode); `status` is quiet | CI; REH half of S34 |
| S56 | A rollback from a release that added a host file (and the unit it enables) to the previous release's set. | C28, C12 exists | S31's first outcome and O25 (the extra file and unit are gone, the previous set is back) | CI |
| S57 | A first deploy to a bare environment: failing at `migrate`; at `smoke`; at `compose up`; and before `save-state`. Then a fresh deploy of the same REF after the restore. | C11, C12 none, C8 | O24 for the first three; O1 for the last; the fresh deploy is not refused by the state check and gives O4 | CI |
| S58 | A short SHA matching two candidates; then the longer prefix. | C4 ambiguous | O1 naming the gate and the candidates it matched; then O4 | CI |
| S59 | The `post-deploy` check exits 1 after a deploy that is otherwise exit 0; then after one that is otherwise exit 3 (settle failed); then it exits 0. | C30 | the failure reported, exit 0 and exit 3 unchanged, no other mutation; then quiet | CI |
| S60 | Production runs 0.10.1; 0.10.2 is made with #1 #2 #3 and not deployed; 0.10.3 is made with #1 #3 #4. | R42 | the record carries #1 #2 #3 #4, `releases` holds 0.10.2 | CI |
| S61 | As S60, with #2 reverted on `main` between the releases; the release is made, then deployed. | R42, R43 | the record carries #1 #3 #4 and drops #2 with a note at release; settle comments #1 #3 as deployed with 0.10.3, comments #2 and removes it from 0.10.2, closes both milestones; 0.10.2's tag is unchanged | CI |
| S62 | A revert of a commit outside the range; a fix to an earlier release's package, by `Refs`; the settle rerun. | R42, R43, R108 | the revert's own trailer counts; the fix refuses as a part until confirmed; the rerun changes nothing | CI |
| S63 | Reverts by count (a revert of a revert, a third revert, a short sha); production's release unreadable or untagged; a resumed release. | R42 | a revert of a revert keeps the change, three leave it out, a short sha matches; the release is refused at the milestone gate; the record keeps `releases` | CI |
| S64 | An earlier release in the range made before the tool (a text tag) with open items in its milestone; an emergency cut from an undeployed release. | R42, R43 | items named in the range are carried and settled, the others dropped and removed; the emergency lists the release in its range | CI |
| S65 | A feature built, rehearsed, released and deployed to production, with the stub registry enforcing which login each call carries. | R44, R33 | the builder's login pushes, the copier's writes releases and the record, the hosts' pull, no call is made without a login, and the controller's reads carry the controller's | CI |
| S66 | The copier, builder and controller each log in with `turpin login`, in turn, with different users; then a release. A builder with no login made. | R44 | three auth files, each keeping its own user, and the builder's `docker` login made once where an environment on its machine shares it, and not otherwise; no `DOCKER_CONFIG` set; the release works; the build refuses, naming `turpin login builder`; a copier refused by the registry is told to `turpin login copier`; a refused pull on preview names `turpin login builder` | CI |
| S67 | A release with the controller's login absent; then made for the wrong role; then right. A local preview build and deploy with no controller login. | R45 | O1 naming `turpin login controller`; O1 (releases refused to it); O10; the preview deploy needs none | CI |
| S68 | `prune` with the builder on another machine; on the controller's own; a removal attempted with the controller's credential. | R46, R33 | the removal runs on the builder's machine through the Artifacts API with the builder's removal credential, the controller's calls are reads, and the controller's removal is refused | CI |
| S69 | `prune --dry-run`; a remove request whose tag has moved to another digest; one naming a tag already gone; one naming a digest in its `keep` list. | R46 | nothing sent and nothing changed (O1's snapshot); the moved tag is left, which is no error, exit 0; the gone tag is a no-op; the kept digest is refused, left in candidates, an error, exit 3 | CI |
| S70 | `turpin login` with a canary token, for the builder, for a deployer on another machine over `ssh` (the builder's file landing on its own machine), and for preview, which is refused as sharing the builder's login; then with an empty token. | R47, R34 | the canary is in no output, log, argument or file (the `ssh` log too); the auth directory is 0700 and the file 0600; the empty token is refused and writes nothing | CI |
| S71 | Each C33 value, as an argument and, for a version, in the version file; a short commit resolving to one build; then a profile with a required key missing, one with `pull_timeout` not a number and an `APP.env` with a line that does not parse; then a `turpin promote` request whose digest fails its form. | C33; R48 | each bad form refused before any bottom-layer call (the stub records none), and a short commit resolving to none or several after a `list tags` call only: a business error, exit 1, naming where the value came from; each profile fault a fundamental technical error, exit 2, naming the key or the line, before the setting is used; the request an unexpected error, exit 70; the resolving short commit reaches the `Build` as the full SHA | CI (unittest) |
| S72 | Middle layer: the stub's reply, whole but invalid in each way C34 lists; then output not in the tool's format at all. | C34 | an unexpected error each time, never *absent*: the invalid replies found by the middle layer, the malformed output by the bottom; exit 70, the message saying it was not expected and is to be raised as an issue, the cause in the log | CI (unittest) |
| S73 | Middle layer: a manifest unknown on inspect during a build; then for a digest a promote needs. | C34 | *absent*, and the build goes on to build it; then a business error with the digest in its `metadata`, exit 1 | CI (unittest) |
| S74 | Bottom layer: a read answered 503, then success; another meeting a network error, then success. | C35 | two attempts each, the second 2 seconds after the first; the read succeeds; the run log shows the retry and both attempts | CI (unittest) |
| S75 | Bottom layer: a copy answered 429 on every attempt; a read answered 503 on every attempt. | C35 | three attempts each, waiting 2 seconds then 4, each retry logged, then a technical error, a blip, saying to try again later; exit 75 | CI (unittest) |
| S76 | Bottom layer: a read whose authorisation is refused; a `skopeo` call exiting 2 with a network error's text; the argv of every `oci` call the stub records. | C35 | a fundamental technical error after one attempt, naming `turpin login COMPONENT`, exit 2; the `skopeo` exit 2 read as a blip from its text, never *absent*; every `oci` call carries `--no-retry` | CI (unittest) |
| S77 | A delete answered 503, then `NotAuthorizedOrNotFound`, the fresh find finding nothing; then the same with the find finding the image. | C37 | the first counted as removed, exit 0; the second a fundamental technical error naming the builder's policy, the other deletes made, exit 3 | CI (unittest) |
| S78 | A delete answered `NotAuthorizedOrNotFound` on its first attempt. | C37 first | a fundamental technical error naming the builder's policy; not counted as removed; the other deletes made, exit 3 | CI (unittest) |
| S79 | Every failing call of S72 to S78, with the stub's error text holding a registry address, a namespace and an OCID. | C34, C35, C37 | none of the three in the screen output, the run log or any `message`; the log keeps the cause, of domain `oracle`, the tool's text in its `metadata` with them removed | CI (unittest) |
| S80 | A promote failing after the first image, before the record; then the release rerun. | C36 promote | no `VERSION-record` in releases; the rerun copies only the missing images, then pushes the record, exit 0 | CI (unittest) |
| S81 | A remove whose delete fails after its check passed; then `prune` again. | C36 remove | the image left, an error, exit 3; the next `prune` removes it | CI (unittest) |
| S82 | Four deploys to one environment. | C38 | the two oldest folders hold only `meta.json`, each with its whole record; current and previous are whole | CI (bats) |
| S83 | Bottom layer: a read that exceeds the call's timeout on every attempt. | C35 timeout | the call stopped at the timeout and retried as a blip, three attempts, each logged; then a technical error saying to try again later, exit 75 | CI (unittest) |
| S84 | A production deploy whose `settle` fails at one item of three; then `turpin settle VERSION`. | C39 deploy after `finished`, settle one action | O4 and O26: the other two items settled, the message naming `turpin settle VERSION`; then the item settled, exit 0 | CI |
| S85 | A deploy whose `smoke` fails after `compose up` from `pending`; then one whose host prune fails after `finished`; then one whose pull fails before `save-state`. | C39 deploy | O7; O4 and O26, the next deploy's prune removing what was left; exit by type with nothing that runs changed (O1's snapshot of the containers and state) | CI (bats) |
| S86 | A release failing at the GitHub Release, after the tag; a release failing at the `VERSION-record` push, before it. | C39 release | O26: the bump and the milestone's renaming done, the message naming `turpin release`, whose rerun makes the GitHub Release only; then exit by type, no tag, nothing spent | CI |
| S87 | `prune` with three candidates chosen, the second delete answered 503 on every attempt. | C39 prune one delete | O26: the first and third removed, the second left, the message naming `turpin prune` | CI (unittest) |
| S88 | A command stopped by each C40 type: a short `--commit` resolving to no build; authorisation refused; 503 on every attempt; an Oracle reply with an unknown media type. | C40 | exits 1, 2, 75 and 70, each run log's last result `fatal` with that `type`, and `blip` true only for the third | CI (unittest) |
| S89 | A promote's missing digest answered by the registry with a manifest unknown and an error text holding a registry address; a `turpin promote` request with a bad digest; `turpin-host status --json` on a finished deploy. | C41 | the logged result's `cause` is the API error's result, of domain `oracle`, `reason` in upper snake case, its `metadata` the tool's text with the address removed, and no `message` holds tool text or the address; the bad digest's result has one `violations` entry with field, value, limit and reason; the status is one result object, `outcome` ok, the status in `metadata` | CI |
| S90 | A misspelt flag; then a production deploy given SIGINT during its gates, one given SIGINT while `turpin-host deploy` runs `smoke` and one given SIGINT during `settle`; then a `deploy --wait` given SIGINT while the host waits on the lock; then a `rollback` given SIGINT after its first step; then a `prune` given SIGINT after its first delete. | R31, R50: exits 64, 130 | exit 64 naming the flag, nothing run; exit 130, nothing that runs changed (O1's snapshot), the message saying the change is not live and naming `turpin deploy`; the host restores the previous deploy (O7-like), `settle` is not started, exit 130, the message saying the change is not live and naming `turpin deploy`; the action under way finished and no other started, exit 130, the message saying the change is live and naming `turpin settle VERSION`; the host stops waiting, nothing that runs changed, exit 130, the message saying the change is not live and naming `turpin deploy`; the rollback runs to its end, the previous deploy restored and `previous` cleared, exit 0, the message saying the interruption came after the rollback began; the first image removed and no other delete started, exit 130, the message naming `turpin prune` | CI (bats) |
| S91 | A production deploy whose `ssh` connection the stub drops while `turpin-host deploy` runs `smoke`; one whose stub `ssh` refuses the key with exit 255; one whose stub `ssh` fails host key verification; a `turpin-host allowlist` whose stub drops the connection part-way through the list; a `turpin status ENV` whose first `turpin-host status --json` call is dropped. | R31, R50: a lost connection retried where a retry is safe; exit 2 for a refused key or host key | the host restores the previous deploy and records the outcome `interrupted`; `turpin` retries with the same `request_id`, the host runs it, and it finishes, exit 0; exit 2, nothing run on the host, the message naming the key to fix; exit 2, the message naming the `known_hosts` entry; the allowlist unchanged by the dropped call, then retried and merged, exit 0; the call retried and the status shown, exit 0 | CI (bats) |
| S92 | A `turpin status ENV` whose stub `ssh` drops every `turpin-host status --json` call; one whose stub `ssh` hangs past the timeout on every attempt. | R31, R50: exit 75 | three attempts each, waiting 2 seconds then 4, each retry logged with the call's duration, then the message saying to try again later and naming `turpin status ENV` to rerun, exit 75 | CI (bats) |
| S93 | A production deploy whose stub `ssh` drops the connection after the state is marked `finished`; a `rollback` whose stub drops the connection after it took the lock; a rollback with no previous deploy whose stub drops the connection after the host refused; a second deploy of the build already current and finished, with a new `request_id`, whose stub drops the connection before the host takes the lock. | R31, R50 | the retry with the same `request_id` answered from the record, nothing run again, `turpin` carrying on to `settle`, exit 0; the retry waiting on the lock, then answered from the record, the rollback run once, exit 0; the retry answered with the recorded refusal, exit 1, naming the fallback; the retry run, the deploy run once, exit 0 | CI (bats) |
| S94 | A production deploy whose `smoke` refuses, the host restoring, its stub `ssh` dropping the connection once the outcome is recorded; a first deploy to a host whose stub drops the connection after `save-state` and before its pivot; a deploy refused because another request holds a shared lock, then the holder's connection dropped after its pivot; a deploy cut off by a reboot after step 2, `last_request` left `running`, then its repeat; a new deploy after one killed in `preparing`; a deploy under `--check`. | R31, R50 | the retry answered with the recorded refusal, nothing run again, exit 1; the retry run, the outcome `interrupted` before it, the state `failed, no previous deploy` not refusing, exit 0; the refusal writing nothing to `last_request`, the holder's retry answered from its own record, exit 0; the repeat refused, nothing run, naming `turpin status ENV`, exit 1; the new deploy not refused by the state gate, exit 0; `last_request` unchanged | CI (bats) |
| S95 | A deploy whose restore fails, then a new deploy; a deploy killed during step 6, on a host with pruned folders, then a new deploy; a deploy failing during step 6. | C8, R9 | the new deploy refused, naming the step and `turpin rollback ENV`, exit 1; the part-written folder numbered past and every pruned folder's `meta.json` kept, the new deploy giving O4, its prune removing the part-written folder, or cutting it to its `meta.json` where that was written; the failing deploy's folder removed, O1 | CI (bats) |
| S96 | A deploy killed after `save-state` and before `compose up`, then `turpin rollback`; one killed after `compose up` from `pending`, then `turpin rollback`; a rollback killed part-way, then `turpin rollback` again; a first deploy whose restore fails, then a new deploy. | R9, C8 | the first two rollbacks each a restore: `restore-state` run, `current`'s digests running and its host files in place, `current` and `previous` unchanged, `pending` removed, the state `restored`, exit 0; the rollback run again to its end, as S31's first case; the new deploy refused, naming `turpin rollback ENV`, exit 1, then `turpin rollback` running the first deploy's restore again, the state `failed, no previous deploy` | CI (bats) |
| S97 | On a host with a finished deploy, a deploy killed during `save-state`, then `turpin rollback`; on a host with two finished deploys, a deploy failing at `migrate` and restored, then `turpin rollback`; two finished deploys, then six deploys failing at `migrate` and restored, then `turpin rollback`. | R12, R28, R29, C11 `save-state` | `restore-state` given `pending`'s number finding no complete snapshot and restoring nothing, the data as before the deploy, the state `restored`; the rollback's `restore-state` given `current`'s number, restoring the snapshot taken before `current`'s `migrate`, never the restored deploy's; the same after the six, `current`'s snapshot kept by every `save-state`; in each case the stub's log showing `save-state` given `TURPIN_DEPLOY` as `pending`'s number and `TURPIN_CURRENT` as `current`'s | CI (bats), with stub hooks that do what design §8 says; the contract itself, on Tile Lite Elite's real hooks and database, is delphside/tile-lite-elite#555's (part 8) |
| S98 | `turpin rollback` on a bare host that has never deployed. | R57, C8 none | O1: exit 1, naming `[turpin].fallback`, nothing created in the state folder | CI (bats) |
| S99 | A deploy killed in step 6 (state `preparing`) on a host with two finished deploys, then `turpin rollback`; the same on a host with one finished deploy, which has no `previous`. | R57, C8 `preparing`, C12 | case 1: O28, with `restore-state` given `current`'s number and `pending` cleared; case 2: O1 naming the fallback, exit 1, the state still `preparing` | CI (bats) |
| S100 | A rollback killed part-way, then a new deploy; then `turpin rollback`; then the deploy again. | R9, R57, C8 `changing` from a rollback | the deploy refused, naming the step reached and `turpin rollback ENV`, exit 1, O1; the rollback run again to its end, O28; the deploy giving O4 | CI (bats) |
| S101 | A rollback whose `restore-state` exits 2 at its second step, not killed; then a new deploy; then the cause removed and `turpin rollback` again. | R57, C8 `changing` from a rollback | exit 1; the state left `changing: rollback` at that step, `last_request` `failed`, nothing undone; the deploy refused, naming `turpin rollback ENV`, exit 1, O1; then O28 | CI (bats) |
| S102 | Two finished deploys, then `turpin rollback`, then `turpin rollback` again, then a new deploy. | R57, C8 `restored`, C12 | O28; then O1 naming the fallback, exit 1, since the first rollback cleared `previous`, the state still `restored`; then O4 | CI (bats) |
| S103 | A first deploy to a bare environment failing at `migrate` (S57), then `turpin rollback`. | R57, C8 `failed, no previous deploy` | O1 naming the fallback, exit 1, the state still `failed, no previous deploy` | CI (bats) |
| S104 | A deploy on a host with a `current` failing at `migrate`, its restore failing too (the stub `restore-state` exits 1 once); then a new deploy; then `turpin rollback`. | R57, C8 `failed: the restore did not complete` | the state `failed: the restore did not complete`, `pending` and `target` kept; the deploy refused, naming `turpin rollback ENV`, exit 1; the restore run again: `restore-state` given `pending`'s number, `current`'s host files and digests in place, `pending` and `target` cleared, the state `restored`, `current` and `previous` unchanged, exit 0 | CI (bats) |
| S105 | A deploy whose host prune fails after the pivot, the stub `ssh` dropping the connection once the exit 3 is recorded; the repeat under the same `request_id`, the deploy being to production. | R58, C42 `finished` with exit 3 | the repeat answered with exit 3, O27: no second prune, no step run; `turpin` goes on to `settle`, once, as if the first answer had arrived, the exit staying 3 | CI (bats) |
| S106 | Case 1: a deploy whose `migrate` fails and whose restore succeeds, the stub `ssh` dropping the connection once the outcome is recorded; the repeat. Case 2: S101's failed rollback, the connection dropped the same way; the repeat. | R58, C42 `failed` | the outcome `failed`; the repeat answered with the recorded result, exit 1 naming the hook, O27, `restore-state` not called again; case 2 the same, with the rollback's recorded result | CI (bats) |
| S107 | A rollback cut off by a reboot after it took the lock, `last_request` left `running`; then its repeat. | R58, C42 `running` | the repeat refused, nothing run, exit 1, naming `turpin status ENV`, `last_request` left `running` as found (O27's snapshot) | CI (bats) |
| S108 | Case 1: a repeat of a deploy while the original holds the lock, under `--wait=1`. Case 2: a deploy whose `pre-deploy` exits 75, without `--wait`, then its repeat with the hook still answering 75, then its repeat with the hook answering 0. | R58, R8, C43 | case 1: exit 75 at the limit, naming the lock, nothing changed (O1's snapshot); case 2: exit 75 at once, the hook not waited for, nothing changed (O1's snapshot) and `last_request` `interrupted`; the repeat run again, not answered from the record, again exit 75 at once; the last repeat run again to O4. The default of 60 minutes is asserted only by review (X7) | CI (bats) |
| S109 | A request sent straight to `turpin-host deploy` with `request_id` `not-a-uuid`; one with a version 1 UUID; then one with a version 4 UUID. | R48, R58, C42 not a version 4 UUID | exit 70 each time, the message saying it was not expected and is to be raised as an issue, nothing run, the lock never taken (the stub `flock` log is empty) and `last_request` unchanged; then O4 | CI (bats) |
| S110 | An interruption on the host. Case 1: a deploy A holds the lock through a slow `migrate`; a second deploy B, with `--wait`, waits for it and is given SIGINT. Case 2: a deploy holding its own lock whose `pre-deploy` answers 75 under `--wait`, given SIGINT between two retries. Case 3: a hook that reads its input. Case 4: a rollback waiting for the lock, which a deploy holds, given SIGINT. Case 5: a rollback holding the lock, given SIGINT (S90's rollback). Case 6: after the cases, an `interrupted.PID` planted by a killed request, then a deploy. | R59, C46 | case 1: B's `interrupted.PID` written when its input ends, B stopping at its next one-second wait, never taking the lock, exit 130; A runs to O4, unaffected; case 2: the host stopping at its next look, the hook not run again, nothing changed (O1's snapshot), exit 130; case 3: the hook reads end of file at once and receives none of the request line; case 4: the rollback stops at its next wait, exit 130, the deploy running to O4; case 5: the rollback runs to its end, O28, as S90's rollback says; case 6: every `interrupted.PID` of an exited request is gone (the trap), the planted file never read, the deploy giving O4 | CI (bats) |
| S111 | A build, with `TURPIN_CREATED` an RFC 3339 UTC time. Case 1: a hook writing layouts with all three labels as set. Case 2: the default hook, with no `build` hook in the profile, and again under `--local`. Case 3: a multi-arch layout whose index holds two platform images, each labelled, and an attestation manifest with no labels. Case 4: the same with one platform image's `revision` another SHA. Case 5: a hook whose layout has `version` not the version file; one whose `created` is not `TURPIN_CREATED`. | R3, R29, C44 | case 1: O2, with `created` equal on both images and equal to the `TURPIN_CREATED` the hook logged; case 2: the same, the labels set by the `bake` call's `--set IMAGE.labels...` arguments (the stub's log), and the loaded images carrying them under `--local`; case 3: O2, the attestation manifest passed over, not refused; cases 4 and 5: exit 1 naming the image and the label, nothing pushed (the registry log empty) | CI (unittest) |
| S112 | A state folder holding the Bash `turpin`'s `state` file and no `state.json`; the same with a `current` link; then the folder cleared by hand. Each tried with `turpin-host deploy`, `rollback`, `status` and `allowlist`. | R60 | exit 2 for each request, naming the file or link, nothing changed (O1's snapshot); then the deploy giving O4 | CI (bats) |
| S113 | A deploy to rehearsal over ssh, where `pre-deploy` passes; then one where it refuses; then one with `--set-aside pre-deploy R`. | R61, R31 | O29: the controller's run log names each host gate with `passed`, `refused` and `set-aside`; the operator's stderr holds no `@gate` line | CI (bats) |
| S114 | A release whose stub `gh` read fails with a connection error; with a timeout; with 429; with a 503; with authorisation refused; with a `ProfileError` from a malformed profile key; with an unexpected exception. | R62, C45 | exit 75 for the first four, naming the read, the gate neither refused nor passed and nothing changed (O1's snapshot); exit 2 for the authorisation and the `ProfileError`; exit 70 for the last | CI (unittest) |
| S115 | A release given SIGINT to `turpin`'s process group while its stub `gh` read is running. | R63, R62, C45 | the stub `gh` is in a process group other than `turpin`'s, is not signalled, and runs to its end; `turpin` then stops before the pivot, exit 130, nothing changed (O1's snapshot) | CI (unittest) |
| S116 | On a host with a `current`, a deploy killed after `save-state` (state `changing: deploy`), then `turpin rollback` whose `restore-state` exits 1; the failed rollback's repeat under its `request_id`; then a new deploy; then the cause removed and `turpin rollback` again. | R57, R58, C8 `changing: deploy`, C42 `failed` | exit 1; the state `failed: the restore did not complete`, `pending` and `target` kept, `last_request` `failed`; the repeat answered with its recorded result, O27; the deploy refused, naming `turpin rollback ENV`, exit 1; then the restore run again, `restore-state` given `pending`'s number, the state `restored`, exit 0 | CI (bats) |
| S117 | Two commits whose `web` image has one digest, one of them pruned; then both pruned in one `prune`. | R46 | the first: the image is left, which is no error, the other commit's tag still in candidates and named in the run log; the second: the image is removed with both tags, exit 0 | CI (unittest) |
| S118 | A deploy to rehearsal: the hooks' environments. Case 1: `save-state`, `migrate` and `smoke` are given `TURPIN_DEPLOY`, `TURPIN_DEPLOY_DIR` and `TURPIN_COMPOSE`; `pre-deploy` none; `TURPIN_CURRENT` only on `save-state`. Case 2: a `migrate` hook that runs `eval "$TURPIN_COMPOSE config"`. Case 3: a rollback's `restore-state`. | R64 | Case 2: Compose is run with the project and compose files of the deploy's own `compose up`. Case 3: the undone deploy's number and folder. | CI |
| S119 | `turpin-host compose` on a host with a `current`; with none; with `current` removed from the record; with the environment's lock held by another process. | R65 | runs Compose with the deploy's project and compose files; refuses naming no current deploy, exit 1; refuses for the lock, running nothing | CI |
| S120 | A deploy to an environment with a `url`, then one with none; the controller's `post-deploy`. | R66 | every hook is told `TURPIN_URL`, empty for none | CI |
| S121 | A profile whose production names no `ssh` and has `[hosts.production].ssh`; one that names both; one that names neither; a `[hosts]` entry of another name. | R67 | the hosts alias; the environment's own; refused naming the key; refused | CI |
| S122 | A first deploy to a host that runs the old server and has hand-installed files. Case 1: `migrate` fails. Case 2: `compose up` fails, one file hand-installed, one not. Case 3: the host-file step fails before any file is installed. Case 4: `compose up` fails, a timer hand-installed, enabled and running; and one disabled and stopped. | R68, R12 | Case 1: the files untouched, the stopped server started again, no `compose down`. Case 2: the hand-installed file stays with its old content, the other is removed, `compose down` runs. Case 3: every file stays, the server runs, no `compose down`. Case 4: the file has its old content, the timer is enabled and running as it was, or disabled and stopped as it was | CI |
| S123 | A build with `[turpin.build].args` naming `SHORT_SHA`, `SHA` and `VERSION`; one naming another source; none. | R69 | each image's bake is given the arguments, under `--local` too; refused naming the key; none passed | CI |
| S124 | A release where production has no `turpin` state, `/health` reporting `0.10.0+SHA`; with two tags of one version, `/health` naming the commit of the second; with the host's record naming it; with a commit that no tag of the version names; with no commit reported; with `/health` unreadable. | R70, R17, R42 | the range starts at the tag of the release `/health` names, not refused; the tag naming the commit; the tag naming the commit; refused naming each tag and its commit; the release prefix's; refused | CI |
| S125 | A package planned and not delivered. Case 1: `--expect`. Case 2: `--expect --confirm N=REASON`; without a reason; with no number. Case 3: no `--expect`, a reason typed; then an empty one, spaces and end of input. Case 4: `--confirm` for a package that needs none, and for one that is delivered and not planned. | R71, R20 | Case 1: refused naming it. Case 2: released, the record holding number and reason; a usage error; a usage error. Case 3: asked once for each; released, or refused naming it, with nothing changed. Case 4: a note; refused | CI |
| S126 | A commit moving the `programme` pin over a programme commit that changes only documents; one changing `scripts/deliver/payload/`; one changing `lib/common.sh`; one changing only `lib/registry.sh`; a pin that cannot be compared; the same with a shipping path in the commit; the payload move without the key; the staged move through `paths`. | R72 | does not reach the image; reaches it; reaches it; does not reach it; reaches it; reaches it by the path; does not reach it (`non_shipping` decides); `paths` names `programme` only with the key and a carried file | CI |
| S127 | `turpin host-install` for an environment on an empty host; again with an existing `.env` of other content and mode; for a copier. | R73 | the folder 0700 and an empty `.env` 0600; the `.env` unchanged; neither | CI |
| S128 | A build of a commit whose profile has board keys, `environments` and `versions` as well as the host's keys. | R74 | the payload's `profile.json` holds only the keys a host reads | CI |
| S129 | With the key: an edit to board keys only (an environment's host, `release.tag_prefix`) and one that only adds a comment, in `range`, `commit` and `ships`; an edit to each of `application`, `release.required_hooks`, `turpin.fallback`, and one removing `turpin.fallback`; a profile that does not parse after, and before, the edit; a profile added and removed; a board-key edit staged, a host-read edit staged and an unparsable one staged, through `paths`. Without the key: a staged board-key edit through `paths`. | R75 | do not reach the image; reach it; reaches it; reach it; `paths` omits the profile for the board-key edit and names it for the others; names it without the key | CI |
| S130 | Withdrawn with R76. | R76 | none | none |
| S131 | A deploy with no `workload`; then `"service"`; then `"jobs"`; then `"job"`, `""` and `5`; then `"jobs"` again. | C47 | O35 for the first two; O30 for `jobs`; for the malformed values, exit 2 naming `turpin.workload`, with O1's snapshot of the containers and state unchanged; the last deploy O30 | CI (bats) |
| S132 | Three `jobs` deploys in a row; then `turpin status`. | C47 jobs, R14 | O30 each time, with `current`/`previous` moving; the host keeps exactly `current`'s and `previous`'s images (O21), so `current.env`'s image is present | CI (bats) |
| S133 | A `jobs` profile with `join = ["docker-compose.yml", "ops/jobs.conf"]`; then one with no `join` and no per-environment `project`. | R79 | both files copied into `deploys/N` at their paths and no `compose` call; the second deploys, giving O30 | CI (bats) |
| S134 | A `jobs` deploy, then a deploy failing at `migrate` (a restore), then `turpin rollback`. Every stub hook logs its environment. | R80 | O32 for `save-state`, `migrate`, `smoke` and both `restore-state` calls; `TURPIN_DEPLOY` as R64 says | CI (bats) |
| S135 | A `jobs` deploy over a `current` whose stub `migrate` runs `docker image rm` of the new image. Then the same with a `migrate` that leaves it. | C49 | exit 1 naming the exact-bytes gate; O7: `current`'s host files and `current.env` (O31 naming `current`), state `restored`, no `compose` call. Then O30. | CI (bats) |
| S136 | A `jobs` deploy to preview on the controller under `--local`; then one whose loaded image's `revision` label is another SHA; then the first again. | C49 local | O30 with the id and label checked; then refused, nothing that runs changed; then O30 | CI (bats) |
| S137 | A `jobs` first deploy to a bare environment that has hand-installed host files and a running container of another project. It fails at `migrate`, at the step-9 check and at `smoke`; then a fresh deploy. | R79, R83, R68 | O24 without its container parts: `restore-state` called, no `compose down`, no `docker start`, no `docker stop`, the other container untouched, host files back as R68 says, no `current.env`, state `failed, no previous deploy`, the fallback named. The fresh deploy gives O30. | CI (bats) |
| S138 | The life of `current.env`, run once for `jobs` and once for `service`: bare; deploy 1; deploy 2; deploy 3 failing at `migrate`; `turpin rollback`; deploy 4 failing at `migrate` whose restore's `restore-state` exits 1 once (a restore's exit 1 is a failure, R93), then `turpin rollback`. | C50 | absent; O31 naming 1; O31 naming 2 with a new inode; still 2; O31 naming 1; unchanged while the state is `failed: the restore did not complete`, then O31 naming `current` | CI (bats) |
| S139 | Planted kill windows (as X9c, a kill between two writes cannot be provoked): (a) `state.json` `finished` and `last_request` `finished`, the run folder's `state` `changing: deploy 9` and `current.env` = deploy 3's; `turpin status`, then a new deploy. (b) `state.json` and `state` both `changing: deploy 9`, `current` 2, `pending` 3, `current.env` = deploy 3's; a new deploy, then `turpin rollback`. (c) The same on a first deploy, with no `current`. (d) `state.json` `preparing`, `state` `changing: deploy 7` (killed after the first write of a move into `changing`); a new deploy. (e) `state.json` `changing: rollback 5` with `current.env` = `previous`'s; `turpin rollback`. | C50, R94, R96 | (a) status shows both and names `--resync`; the deploy re-syncs `state` to `finished` after taking the lock, then runs to O4. (b) the deploy refused, naming `turpin rollback ENV`; then O31 naming 2, `restored`. (c) `current.env` removed, `failed, no previous deploy`. (d) the run folder re-synced to `preparing`, and the deploy runs. (e) the rollback run again from step 5 to O28, with O31 naming the former `previous`. | CI (bats) |
| S140 | A directory planted at `current.env`'s path, so that the pivot's write fails and the restore's own write fails too; a new deploy; the directory removed; a new deploy; `turpin rollback`. | C50, R96 | the state never `finished`; the deploy fails before the pivot and its restore runs, ending `failed: the restore did not complete`, exit 1, `last_request` `failed`; the second deploy, with the directory still there, stops at its step-1 re-sync, exit 70 naming the run folder, `state.json` and `last_request` as found; after the removal the third deploy is refused, naming `turpin rollback ENV`, and `turpin rollback` runs the restore again, to `restored` with O31 naming `current` | CI (bats) |
| S141 | Stub hooks and the stub `docker pull` log `state.json`'s `state` and the run folder's `state` on entry, for: a deploy; one failing at `smoke`; a rollback; a first deploy failing at `migrate`; one whose `pre-deploy` answers 75 twice under `--wait` before passing, with the containers, images, host files and `current.env` compared between the waits; one whose `pre-deploy` answers 75 without `--wait`. | C54, R92 | pull `preparing` (step 3); `pre-deploy` `preparing`; `save-state`, `migrate` and `smoke` `changing: deploy 7`, `changing: deploy 7` and `changing: deploy 9`; `restore-state` `changing: deploy`, or `changing: rollback` in the rollback. Never `finished`, `restored` or absent while a hook runs, and the run folder's `state` equal to `state.json`'s at each entry. The state values begin as R92 lists. The runs end `finished`, `restored`, `restored` and `failed, no previous deploy`; the waiting deploy reads `preparing` at each wait with O1's snapshot unchanged, then `changing` from step 7; the 75 without `--wait` leaves the state as found. | CI (bats) |
| S142 | `jobs` environments e3 and e4 on one stub host, with no `lock` key: deploy e3 three times while e4 sits at an old build; deploy e3 and e4 at once; e4 deploying one build, held at `pre-deploy`, while e3 deploys another to its end; a `request.PID` naming an image under a dead process ID beside an e3 deploy. | R84, R14 | O34 for e4 after each e3 deploy, and e4's `current` and `previous` images still present; both concurrent deploys reach O30; the held e4 deploy's pulled images survive e3's prune and it finishes on its build; the dead request's image is pruned | CI (bats) |
| S143 | Host files `/etc/systemd/system/acme-hourly@{env}.service` (enable), `/opt/acme/{env}/run-{env}.sh` and one whose `src` is `ops/{env}.sh` (a file literally so named in the payload), deployed to e3. Then `status`; the file edited by hand, `status`; a deploy dropping it; `turpin rollback`. | C51, R88 | O33, every `{env}` of a `dest` replaced and the `src` read literally, never expanded and not refused; `status` quiet, then reporting the edit; the expanded file removed; the expanded file back | CI (bats) |
| S144 | A deploy to e3 whose expanded line no `host-install` has written; `turpin host-install e3`; the deploy again. | R88 | refused, naming the expanded destination and `turpin host-install`; then O33 | CI (bats) |
| S145 | e3 and e4 on one host, both `host_files = true`: (a) every `dest` contains `{env}`; (b) one `dest` without it; (c) that `dest` renamed with `{env}`; (d) (b) with `host_files = false` on e4; (e) as (a), but e4's `installed_host_files` holds, from an older deploy, a `dest` without `{env}`. Each case through `host-install` and through deploy. | C52, R89 | (a) both succeed, each set at its own path, e4's deploy giving O34 for e3; (b) both refuse, naming the environments and the `dest`; (c) as (a); (d) succeeds; (e) the deploy to e3 refuses, naming e4 and the `dest`, and `host-install`, judging the profile as installed and the others' installed sets, refuses the same | CI (bats) |
| S146 | Profile environments: e3 and e4 on host A with host files, e5 on A with `host_files = false`, e6 on host B. `host-install e3`; `host-install e4`; then the `{env}` `dest` dropped from the profile while e3's and e4's deploys list it; then both deploy twice more and `host-install` again. root-ops asked to `systemctl enable acme-hourly@e3.service`, then `@e9.service`. | C53, R90 | after `host-install e3`, lines for e3 and e4 only; after `host-install e4`, e3's lines kept; the dropped `dest` kept for each environment while its deploys list it; then the lines dropped, the files removed and the units stopped and disabled; root-ops accepts e3's unit and refuses e9's | CI (bats) |
| S147 | `turpin-host compose APP e3 ps` where `current` is `jobs`; where `current` is `service` but the working tree says `jobs`; with no `current`. | C55, R78, R85 | refused, exit 1, Compose not run, the lock released; runs as `current`'s `service` deploy; refused as S119 | CI (bats) |
| S148 | `turpin status` and `turpin-host status --json` on a `jobs` environment and on a `service` one; then one of the `jobs` environment's `current` images is removed by hand. | C56, R86 | `workload` shown; digests of `current`'s images on the host, or `RepoDigests` for `service`, in one result object; the removed image reported as a difference, as a host file's is | CI (bats) |
| S149 | Cases over a `service` and a `jobs` environment, each deploy or rollback with its containers up: (1) `turpin-host compose APP ENV down`, then a `jobs` deploy; (2) a `jobs` deploy without the down; (3) a `service` deploy over the `jobs` `current`; (4) `turpin rollback` from (3); (5) a `service` deploy over a `jobs` `current` failing at `smoke`; (6) a `jobs` deploy over a `service` `current` failing at `smoke`; (7) `turpin rollback` from a `jobs` `current` to a `service` `previous`. | C48, R78, R83, R87 | (1) O30 with no containers; (2) O30, the old containers untouched (no stop or down in the log); (3) O4 with `compose up` starting them; (4) the rollback ends on `previous`'s `jobs`: `compose down` for the `service` `current`'s project, no `compose up`, `restored`, O31 naming `previous`; (5) the restore ends on `current`'s `jobs`: `compose down` for `pending`'s project, no `compose up`, `restored`, O31 naming `current`; (6) the restore ends on `current`'s `service`: `compose up` from `current`, no `compose down`, `restored`; (7) as (6) from `previous`, O28 | CI (bats) |
| S150 | The `acme` suite with no `workload` key, then with `workload = "service"`. | R87 | O35: identical docker logs and state folders | CI (bats) |
| S151 | A build whose profile sets `workload`; a commit editing only `[turpin].workload`. | R77, R74, R75 | `profile.json` holds `turpin.workload`; the edit reaches the image in `commit`, `range`, `ships` and `paths` | CI (unittest) |
| S152 | `turpin env create` and `destroy` for a `jobs` profile. | R91 | the user, state folder, `.env` and `env-*` hooks as in S41; no Compose project | CI (bats) |
| S153 | A Dark Portal `jobs` deploy to E6 of a real multi-arch image by index digest, pulled by instance principal. | R81 | real `docker image inspect REF@DIGEST` passes on the index digest; O30 | REH |
| S154 | `dp-hourly@{env}.service` installed for E5 beside a hand-installed template `dp-hourly@.service`; then dropped; then rolled back. | R88 | `systemctl cat dp-hourly@e5.service` shows the installed file; enabled through root-ops; removed; back | REH |
| S155 | E4 to E6 on the VM: deploy E6 three times, and deploy E4 and E5 at once. | R84, R14 | E4 and E5's `current.env` images still in the real shared image store; O34 | REH |
| S156 | A throwaway unit run as root, one as the deploy user, one as the environment's user and one as a user with no part in Turpin each read E6's `current.env` and `state` in the run folder; each also tries `state.json`. | R82, R92, R94 | all four read both files; root and the deploy user read `state.json`, and the other two are refused | REH |
| S157 | Rollbacks whose `restore-state` fails, each on a `service` and on a `jobs` environment. Case 1: two finished deploys, `restore-state` exiting 1. Case 2: a deploy killed in step 6 (state `preparing`), `restore-state` exiting 1. Case 3: `restore-state` exiting 2 (S101). Case 4: a deploy failing at `migrate` whose restore's `restore-state` exits 1. Case 5: case 3's rollback run again from its second step, `restore-state` now exiting 1. Case 6: the repeat of case 1 under its `request_id`. Case 7: after case 1, a new deploy. Case 8: a rollback failing at step 3 (a host file's install), run again, `restore-state` stubbed to exit 1 if called. Case 9: a rollback killed while `restore-state` runs, before the stub has copied anything, then run again with the stub exiting 1. Case 10: the same kill after the stub has begun its copy (it leaves a marker), then run again, the stub finding the marker and exiting 2. Case 11: `restore-state` stubbed to make the state folder unwritable and then exit 1; then the folder made writable and `turpin rollback` run again with the stub exiting 1. | C57, R93 | case 1: O36, the fallback not named; case 2: O36 with `preparing` and `pending` as found; case 3: exit 1, `last_request` `failed`, the state `changing: rollback 2`, nothing undone; case 4: exit 1, `last_request` `failed`, the state `failed: the restore did not complete`, a new deploy refused naming `turpin rollback ENV`; case 5: O36 with the state as the rollback found it before case 3 (`rollback_from`), `changing` gone; case 6: answered with the recorded refusal, nothing run (O27); case 7: O4, rolling forward; case 8: `restore-state` not called again, the rollback resumes at step 3 to O28; case 9: O36; case 10: exit 1, `last_request` `failed`, the state `changing: rollback 2`, nothing written back, a new deploy refused naming `turpin rollback ENV`; case 11: exit 70 naming the state folder, `last_request` `running`, the state `changing: rollback 2`, then, the folder writable, the rerun ends O36 | CI (bats) |
| S158 | A throwaway unit that runs a container with E6's run folder mounted read-only, left running; a deploy of E6 whose `migrate` hook waits; the container reads `state` and `current.env` before, during the wait and after the deploy; a write from inside is tried. | R92, R94, R84 | `state` reads `finished`, then `changing: deploy 7` while the hook waits, then `finished`; `current.env` names the old image, then the new one after the pivot, with no remount; the write is refused | REH |
| S159 | `turpin-host host-install` on a host with none of the folders and three environments of the profile: one that has deployed (a `current` deploy, `state.json` `finished`), one that has not and an ephemeral environment made before the change; again; `turpin env create` for a fourth as the deploy user; a deploy, a failing deploy and a rollback in the first; `turpin env destroy` of the fourth. | C58, C50, R82, R94, R96 | `/var/lib/turpin-run` root 0755 and `APP` the deploy user 0755; each environment's run folder filled from its `state.json` and `current` deploy, so `state` `finished` and `current.env` the deploy's for the first, `none` and no `current.env` for the others; the second `host-install` changes no file of an existing folder; `env create` makes its folder with `state` `none` and no `root-ops` call; O31 after each request of the first; the destroyed environment's folder gone, the others untouched (O34) | CI (bats) |
| S160 | The names `e3`, `e3-a`, `3e` as profile environments and as ephemeral ones; then `E3`, `e_3`, `-e3`, `e3/../x` and the empty name, in the profile, as the argument of `turpin env create`, and passed straight to `turpin-host deploy`; then `e3` again. | C59, R95, R88 | the first three accepted; in the profile each of the others exits 2 naming the key, as an argument exits 64 naming it; nothing changed (O1's snapshot), no host file or run folder made; then `e3` accepted | CI (bats) |
| S161 | A lag planted as S139 (a), with `state.json` `preparing`, `finished` and `restored` in turn, and then with `current.env` missing and with another deploy's on `finished`: `turpin status`; `turpin status ENV --resync`; the lag again, then a deploy. Then, on the `finished` lag: a rollback; a repeat of a recorded deploy under its `request_id`; a deploy refused because another process holds the lock; a deploy under `--check`; `turpin-host compose`; a repeat, under its `request_id`, of a request recorded `running`. Then `turpin status` with a dead-request plant (a `holder.PID` whose `process.PID` is dead, no live request) in each case: (a) `state.json` `preparing`, the run folder's `state` `changing`, `last_request` `running` (S139 (d)); (b) `state.json` `finished`, the run folder's `state` `changing`, `last_request` `running`; (c) `state.json` and `state` `changing: deploy 8`, `last_request` `running`; (d) `state.json` `changing: rollback 3`, `state` the same, `last_request` `failed`; (e) `state.json` and `state` `preparing: 3`, `last_request` `running`, no lag; (f) `state.json` and `state` `failed: the restore did not complete`, `last_request` `failed`; (g) `state.json` `finished`, the run folder in step, `last_request` `running`. Then `turpin status` while a deploy is live (a stub `migrate` waiting, having rewritten the run folder's `state` to `finished` to plant a lag). | C60, C61, R96 | status shows both states and, for the S139 (a) lag plants, which record no `last_request` `running`, names `--resync` each time; `--resync` rewrites the files out of step, `current.env` then `state`, and leaves everything else byte-equal, `state.json` included (O1's snapshot); the deploy, the rollback and the repeat answered from the record re-sync; the lock-held, `--check`, `compose` and `running` repeat requests leave the lag; status of the dead-request plants: (a) says the request died part-way and names a new deploy, not `--resync`; (b) says it died part-way and names `--resync`; (c) says it died part-way and names `turpin rollback ENV`, not `--resync`; (d) shows the `failed` outcome, names `turpin rollback ENV`, and does not say a request is running; (e) says it died part-way and names a new deploy, not `--resync`; (f) names `turpin rollback ENV`; (g) says it died part-way and names nothing else; status with a live deploy shows it running and names nothing else | CI (bats) |
| S162 | A directory planted at `state`'s path in the run folder, so a rename onto it fails, and removed again between cases. Case A: the stub `pre-deploy` of a deploy from `finished` plants it. Case B: removed; the stub `smoke` of another deploy plants it. Case C: left in place, a new deploy, then `turpin status ENV --resync`. Case D: removed, `turpin status ENV --resync`. Case E: the run folder in step with `state.json` but made unwritable (mode 0555), a rollback from `finished` with a `previous`. Case F: the run folder made writable again (mode 0755); the stub `restore-state` of a rollback plants the directory. Case G: state `failed: the restore did not complete`, planted as S140 leaves it, with the run folder's `state` equal to it and no directory; the stub `restore-state` of the rollback that runs the restore again plants the directory. | C50, R96 | case A: the step-6 write of `state` fails and is logged as a warning; step 7's write of `state` fails before `state.json` moves, so the deploy stops as a stop before step 7 does, exit 70 naming the run folder, `state.json` written back to `finished` (the write-back's own `state` failure a warning), `last_request` `failed`, no `save-state` call; case B: the pivot's `state.json` write stands, `current` the new deploy, `current.env` the new one's, a logged error naming the run folder and `turpin status ENV --resync`, exit 3, `last_request` exit 3 with outcome `finished`; case C: the deploy stops at its step-1 re-sync, exit 70 naming the run folder, no hook run, `state.json` and `last_request` as found, and `--resync` exits 70; case D: `state` reads `finished`, exit 0; case E: the re-sync rewrites nothing, then the step-1 write of `state` fails, exit 70 naming the run folder, `state.json` as found (`finished`, no `rollback_from`), `last_request` `failed`, no `restore-state` call; case F: the rollback's pivot write stands, `state.json` `restored`, a logged error naming the run folder and `--resync`, exit 3, the writes of `state` at steps 2 to 4 logged as warnings, `last_request` exit 3 with outcome `finished`; case G: the restore's end write stands, `state.json` `restored`, a logged error naming the run folder and `--resync`, exit 3, `last_request` exit 3 with outcome `finished`, the run folder's `state` still `failed: the restore did not complete` | CI (bats) |
| S163 | A deploy refused by the state gate (state `failed: the restore did not complete`) with the run folder in step, `state`'s inode and modification time recorded first. | C50, R96 | `last_request` `refused`, exit 1; `state`'s and `current.env`'s inodes and modification times unchanged | CI (bats) |
| S164 | `process.PID` and `holder.PID` files planted in the state folder: (a) a `holder.PID` whose `process.PID` names a live process that is not `turpin-host` (a stub `sleep`), with a start time that differs, and `last_request` `running`; (b) the same, the start time matching the stub and only the boot ID differing (a reboot); (c) a live deploy's own, a stub `migrate` waiting; (d) the files, if any, left by `--check`, a repeat refused as recorded `running`, a repeat answered from the record, a request waiting for the lock, `turpin-host compose` and `--resync`; (e) after an ordinary deploy and rollback; (f) a waiter's `interrupted.PID` with a `process.PID` matching a live stub `sleep`, planted before a deploy, and beside it a second set of files (`interrupted.PID`, `payload.PID` and `note.PID`) under another process ID whose `process.PID` is dead, and a third set under a process ID with no `process.PID`; (g) a rollback on a host with no `state.json`, which refuses; (h) a `holder.PID` and a `payload.PID` planted under the process ID a new deploy is given, known ahead because a wrapper `exec`s `turpin-host`, the deploy then waiting for the lock; (i) a dead process ID's files dated after the cleanup starts, a dead request's leftover `.process-new.PID.*` record and a stale `.cleanup.*` mark. Then `turpin status`, and a new deploy. | C62, R97 | (a) and (b) count as dead: status says the request died part-way, and the next deploy removes the files; (c) live, so status shows it running; (d) no `holder.PID` ever appears, and a refused or answered repeat writes none; (e) none left; (f) the deploy's cleanup at step 1 leaves the live process ID's files and removes the others; (g) the refusal names the fallback the request carries, `state.json` is still absent, and no per-process-ID file is left after it exits; (h) both are gone while the deploy waits for the lock, and status does not show it running; (i) the newer files are left, the leftover record and the stale mark are removed, and a request's temporary record never matches `process.PID.*` | CI (bats) |
| S165 | `list` with no environment, on the dummy profile: (a) after two deploys to rehearsal and a history tag, then `list rehearsal nope`; (b) after a release that rehearsal and preview run; (c) after one deploy to rehearsal and a history tag, with `ssh` to production's host failing ("Permission denied (publickey)"). | R40 | the release lines first, a release that environments run marked `<- runs on: ENV, …`, by name (b: `<- runs on: preview, rehearsal`); then, by name, a line for each other environment: `ENV: runs no listed release (commit …)`, `ENV: nothing deployed` or (c) `ENV: its host could not be read: …`; (a) and (b) exit 0, and `list rehearsal nope` is a usage error, exit 64; (c) exits 3, the message naming `turpin list` to rerun | CI (bats) |
| S166 | `env list` on the dummy profile, counting the `ssh` calls; then `env list x`, `env create` and `env nonsense x`. | R37 | one line for each environment, by name, with its role, its host and its URL where it has one; no `ssh` call is made; a name given to `list`, none to `create` and an unknown subcommand are usage errors, exit 64 | CI (bats) |
| S167 | Two checkouts, `a` (application `acme`) and `b` (`other`), and a folder in none: (a) at a shell in `a` with `TURPIN_REPO` naming `b`, `env list`; (b) run from `a` with `TURPIN_REPO` naming `b` and `TURPIN_ON_BUILD_HOST=1`, then the same with `TURPIN_CALLED=1`; (c) at a shell in the folder in no checkout with `TURPIN_REPO` naming `b`, then with `TURPIN_ON_BUILD_HOST=1` and `TURPIN_REPO` unset; (d) (a)'s run, then the same run with `TURPIN_CALLED=1`, comparing standard output; (e) (a)'s run, reading its run log. | R98 | (a) acts on `a`: the profile read is `a`'s, standard error names `acme` at `a`, `the current folder`, and says `TURPIN_REPO` is ignored; (b) both act on `b`: the profile read is `b`'s, and the `TURPIN_ON_BUILD_HOST=1` run names `other` at `b`, `TURPIN_REPO, passed on or timed`, while the `TURPIN_CALLED=1` run writes no naming line; (c) both exit 2, the shell run advising to run from the application's checkout with no advice to set `TURPIN_REPO`, the other advising to set it; (d) standard output is identical in both runs and holds no `turpin:` line; (e) one `checkout` event holds `acme`, `a`'s path and `the current folder` | CI (unittest) |
| S168 | An adapter whose login was made at a time the test's clock names: (a) an `oci-instance-principal` adapter, two operations before the renewal age has passed, then one at the age, then another straight after, then one a further age on; (b) the same with `oci-api-key`; (c) a `docker-config` adapter, three operations with the clock hours past the age, its auth file emptied after the login, which only the ensuring of credentials checks; (d) a build of two images, the clock reaching the age while the first image is pushed; (e) a release copy of two images, the clock reaching the age while the first is copied. | R99 | (a) the token command runs again at the first operation at or past the age, ahead of its registry call, the login is made with the new token and the call follows it, the age counts from when the renewal started, and the token command runs once more a further age on; (b) as (a); (c) no login is made again and no error is raised; (d) the token command and the login run once during the build, between the first image's push and its inspect; (e) the token command and the login run once during the release, before the second image's copy | CI (unittest) |
| S169 | A builder's `oci-instance-principal` login due to be made again: (a) its token command refused, then an operation, its error compared with that of a first login refused the same way; (b) its token command refused, then a build of two images, the age passing once the first is inspected; (c) the token command and the login a renewal runs, each failing once with a network error, then succeeding. | R51, R99 | (a) the operation fails with the reason and message of the first login's refusal, which names `turpin login builder`, with `operation` in its context, and makes no registry call; (b) the build fails with the operation `store build` (the build's pushes), the second image and its `push` step in its context, after one push; (c) each is retried once and succeeds, with no error | CI (unittest) |
| S170 | Two checkouts as S167, and the elsewhere profile, a copy of `a`'s with application `other`: (a) at a shell in `a` with `TURPIN_PROFILE` naming the elsewhere profile, `env list`; (b) the same with `TURPIN_PROFILE` naming `a`'s own profile; (c) run from `a` with `TURPIN_PROFILE` naming the elsewhere profile and `TURPIN_ON_BUILD_HOST=1`, then the same with `TURPIN_CALLED=1`; (d) in one checkout, `acme`, at a shell, `turpin env create e3` with a stub `turpin-host` that writes its `TURPIN_PROFILE`, once with the variable unset and once naming the elsewhere profile, reading the caller's environment after each call; (e) the same call with the checkout's profile removed. | R100 | (a) the profile read is `a`'s, standard error names `acme` at `a` and says once that `TURPIN_PROFILE` is ignored; (b) no note; (c) both read `a`'s profile and write no note, the `TURPIN_ON_BUILD_HOST=1` run naming `acme` and the `TURPIN_CALLED=1` run naming nothing; (d) the stub's `TURPIN_PROFILE` names the checkout's profile both times, the note is written once, the second time only, and the caller's environment holds no `TURPIN_PROFILE` after either call; (e) the `turpin env create` run exits 2, saying there is no readable profile, and the stub is not called | CI (unittest) |
| S171 | A deploy, production unless an item says otherwise: (a) of a version with a record, whose host and `post-deploy` check pass, its tag, made in a real repository with a bare `origin`; (b) the same, a later deploy of another commit after it; (c) the same where settle leaves work (exit 3); (d) Ctrl+C while the tag is moved, in a real repository: (i) after the push reached `origin`, (ii) before it did, (iii) while the local tag is made; (e) Ctrl+C elsewhere in the deploy: the call may have reached the host, after it went live, while settling, during the check; (f) the first of these under `--check`; (g) Ctrl+C while the tag is moved after settle left work; (h) Ctrl+C where the local tag cannot be put back; (i) Ctrl+C during settle or the check after the host ended with errors (exit 3); (j) Ctrl+C during the look for the commit in the checkout, in a deploy and in a rollback (S176 f); (k) Ctrl+C while `origin` is asked after a failed push; (l) a second Ctrl+C that arrives while the local tag is put back after a failed push, in a first move and in a later one; (m) a first move interrupted before the tag is made; (n) a second Ctrl+C that arrives while the local tag is put back after an interrupted push, in `gitrepo.move_tag` and through `deployed.move`; (o) a Ctrl+C in the push and a second while `origin` is asked; (p) Ctrl+C during the host call, which then ends in an `ssh` blip; (q) the host call's three attempts end in blips; (r) Ctrl+C during the host call, which then ends in an `ssh` error that is not retried; (s) the same as (q) in a non-production deploy; (t) the host call fails with the host's own result; (u) the first attempt of the host call ends in a blip and the repeat in the host's interruption; (v) the first ends in a blip and the repeat in a refusal (the lock wait limit, exit 75); (w) the same as (u) and (v) in a non-production deploy; (x) the same as (q) under `--check`; (y) Ctrl+C during the host call, which then ends in the host's own error; (z) a Ctrl+C in the wait between two attempts after a blip; (aa) the first attempt ends in a blip and the repeat in an error of the host's own that is not a refusal (exit 2). | R101 | (a) `origin` holds an annotated `deployed/production` at the deployed commit, its message `action: deploy`, `deployed` as UTC ISO 8601, `version`, `commit` and each `image NAME` digest, one per line, and the command asked for the move once; (b) the tag names the new commit and its message the new digests; (c) the tag is moved and the exit stays 3; (d) exit 130, the message saying the deploy is live, naming the `git ls-remote` that says where the tag is and giving the hand commands; the local tag stays at the new commit in (i) and is put back as it was in (ii) and (iii); (e) exit 130, the tag not moved, the message saying so and giving the deployed commit's hand commands, and for the first case saying to run them only where `turpin status` shows the commit runs and to run `turpin settle VERSION` first where it shows the deploy live; (f) exit 130 with no word of the tag; (g) exit 130, the message keeping what settle left to do; (h) exit 130, the message saying the local tag could not be put back and giving the `git fetch` that makes it agree with `origin`; (i) exit 130, the message keeping the host's error; (j) exit 130 with the same message as (d), saying the rollback is done for the rollback; (k) exit 130, the local tag as it was; (l) exit 130, the message saying the local tag could not be put back and giving the `git fetch` that mends it; (m) `gitrepo.move_tag` raises `KeyboardInterrupt`, and no local tag is left; (n) `gitrepo.move_tag` raises `TagNotPutBack`, and `deployed.move` exits 130 with the message saying the local tag could not be put back and giving the `git fetch` that mends it; (o) `gitrepo.move_tag` raises `KeyboardInterrupt`, not `TagNotPutBack`, and the local tag is as it was; (p) the call is retried under the same request ID with `repeat` true, and the deploy ends as one not interrupted does, exit 0 with the tag moved; (q) exit 75, the tag not moved and the message adding the warning that the tag was left where it was, with the hand commands, to be run only where `turpin status` shows the commit, with `turpin settle VERSION` run first where it shows the deploy live, and no word of an earlier attempt, since retries that run out on blips have no earlier attempt to note; (r) exit 70 with the same text and the same two conditions on the commands; (s) exit 75 after three requests to the host, with no word of the tag; (t) the host's exit with no word of the tag; (u) exit 130, the message saying the call may have reached the host and to run `turpin status`, never that the change is not live or that nothing changed, with the tag's warning and the hand commands as in (q); (v) exit 75 and the refusal's message, kept with the note that an earlier attempt may have reached the host, and the tag's warning with the commands to run only where `turpin status` shows the commit, as in (q); (w) exit 130 for the interruption and the refusal's exit for the refusal, each with the same note and no word of the tag, nor that nothing changed or the change is not live; (x) exit 75 with no word of the tag; (y) the host's exit and error with no word of the tag and no move; (z) exit 130, the message saying the call may have reached the host, never that the change is not live, the tag not moved and the hand commands as in (q); (aa) exit 2 and the host's message, with the note that an earlier attempt may have reached the host and the tag's warning with the commands as in (q) | CI (unittest) |
| S172 | A production deploy, through the real `post_deploy`, of a commit with no `post-deploy` hook: (a) one that holds no `turpin/hooks`; (b) one whose `turpin/hooks` has no `post-deploy` file. | R101 | the tag is moved once the deploy is live | CI (unittest) |
| S173 | A production deploy whose `post-deploy` check (a) exits 1, (b) exits 75, *not yet*; each from a real hook and in the flow; (c) git failing where the hooks are looked for. | R101 | for each the tag is not moved, the deploy stands with exit 0, and the warning says the tag was left where it was and gives, for the deployed commit, the `printf` of the message (`action: deploy`) piped into `git tag -f -a -F -` and the `git push --force --no-follow-tags origin refs/tags/deployed/production`, in the flow and in a real repository, and a run-log event `tag-held-back`; for (c) the check is a warning that it could not run, and the tag is not moved | CI (unittest) |
| S174 | A production deploy, its check passing, whose tag push fails (the remote unreachable). | R101 | a warning, exit 0, settle done once, the warning saying the tag was left where it was and why | CI (unittest) |
| S175 | A move of the tag that fails, (a) to (c), (e), (g), (i), (j), (k), (l), (m) and (n) in a real repository: (a) with the tag already on `origin`; (b) with none; (c) the commands the warning gives, run once the remote works; (d) a production rollback whose host state cannot be read; (e) git failing to make the tag; (f) a rollback whose host reports no `current`; (g) a push that fails after it landed on `origin`, and one that fails with `origin` holding the old tag or unreadable; (h) an operating-system error from the move; (i) git making the tag but failing to read it back; (j) a commit that is not in the checkout; (k) a push that fails where the local tag then cannot be put back; (l) as (k), in a first move; (m) an operating-system error from the push where the local tag then cannot be put back; (n) git making the tag but failing to read it back, where the local tag then cannot be put back. | R101 | (a) `origin` and the local tag are as they were; (b) no local tag is left; (c) they make an annotated tag on `origin` at the commit, with the message; (d) a warning naming the tag as left where it was, giving the commands with `action: rollback` and a `COMMIT` placeholder with the `turpin status` that shows it, exit 0; (e) a warning carrying git's own error, no local tag left, no second error from deleting one and no note that a tag could not be put back; (f) the same commands, naming that the host reports no current deploy; (g) the first is a move done, the others a warning saying what `origin` holds or that it could not be read, and, where it could not be read, that the tag may have been left where it was; (h) a warning saying git could not run, the deploy standing; (i) the local tag is as it was and the result a warning; (j) a warning saying the commit is not in this checkout and to run `git fetch origin`, nothing pushed; (k) a warning keeping the push's error, saying the local tag could not be put back and giving the `git fetch` that mends it; (l) the same; (m) a warning saying git could not run, that the local tag could not be put back and giving the `git fetch` that mends it; (n) a warning keeping git's error and saying the local tag could not be put back | CI (unittest) |
| S176 | A rollback, production unless an item says otherwise: (a) done, the host then reporting `current` as another commit with a version and an image; (b) done with errors after the pivot (exit 3); (c) the host reporting the rollback interrupted after it began, with its exit, where it is done, done with errors, refused or failed to restore; (d) Ctrl+C while the host's state is read, through the host call itself; (e) Ctrl+C where the call may have reached the host; (f) Ctrl+C while the tag is moved; (g) a rollback the host refuses; (h) a rollback whose restore failed; (i) Ctrl+C during the host call, which then ends in an `ssh` blip; (j) Ctrl+C during the host call, which then ends in an `ssh` error that is not retried; (k) the host call's three attempts end in blips; (l) Ctrl+C during the host call, which then ends in an `ssh` error with no result of the host's; (m) the same as (k) in a non-production rollback; (n) Ctrl+C during a host call that fails with no result line; (o) Ctrl+C during a host call that refuses before it holds the lock; (p) Ctrl+C during a host call to a controller-run environment that exits 255; (q) the first attempt of the host call ends in a blip and the repeat in the host's interruption; (r) the first ends in a blip and the repeat in a refusal (the lock wait limit, exit 75); (s) the same as (q) and (r) in a non-production rollback; (t) the read of the host's state after the rollback, whose first attempt ends in a blip and its repeat in a refusal; (u) a repeat that ends in a refusal after a Ctrl+C past the lock, in `hosts._unseen_after_a_repeat`, with and without the note; (v) a production rollback whose first attempt ends in a blip and whose repeat, after the lock is held, ends in a refusal with a Ctrl+C during it, through `hosts.call_host`; (w) the same in a rehearsal rollback; (x) a Ctrl+C in the wait between two attempts after a blip; (y) the first attempt ends in a blip and the repeat in an error of the host's own that is not a refusal (exit 2). | R101 | (a) the tag is moved to that commit, its message `action: rollback` with the version and digest, after the rollback's call and one read of the host's status; (b) the tag is moved and the exit stays 3; (c) the tag is not moved; `turpin` exits by the host's result, the message saying the interruption came after the rollback began and, for a host done or done with errors, the warning saying the tag was left where it was, giving its hand commands: for a host done, exit 0; for a host that ended with exit 3, exit 3 with the host's error kept; for a host that failed (it refused, or its restore failed), that failure's exit with its message kept and nothing of the tag; (d) exit 130, the host's read having returned, the tag not moved, the message saying the rollback is done and giving the commands with the placeholder; (e) exit 130, the message saying the call may have reached the host, the tag not moved, giving the placeholder commands; (f) exit 130, the message saying the rollback is done, naming the `git ls-remote`, giving the commands and keeping what the host left to do; (g) and (h) exit non-zero, the tag not moved, the host's state not read and no word that the interruption came after the rollback began; (i) the call is retried under the same request ID with `repeat` true, the rollback ends exit 0, the tag is moved and the message does not say the interruption came after the rollback began; (j) the `ssh` error's exit, with no word that the interruption came after the rollback began, and the tag's not-moved text with its hand commands; (k) exit 75, the tag not moved and the message adding the not-moved text with the placeholder `COMMIT` commands and no word of an earlier attempt, since retries that run out on blips have none to note; (l) exit 70 with the same text; (m) exit 75 with no word of the tag; (n) the host's exit with no word that the interruption came after the rollback began and none of the tag; (o) the host's refusal alone, with no word that the interruption came after the rollback began and none of the tag; (p) exit 70, the message saying the interruption came after the rollback began, with no word of the tag; (q) exit 130, the message saying the call may have reached the host and to run `turpin status`, never that nothing changed, the tag not moved and the commands given with the placeholder; (r) exit 75 and the refusal's message, kept with the note that an earlier attempt may have reached the host, the tag not moved and the commands given with the placeholder; (s) exit 130 for the interruption and the refusal's exit for the refusal, each with the same note and no word of the tag, nor that nothing changed; (t) exit 0, the tag not moved, the warning saying the host's state could not be read, with the refusal's own message and no word of an earlier attempt; (u) the error keeps `after_interruption` and `outcome_unseen`, and with the note says an earlier attempt may have reached the host, without it keeps its message; (v) exit 1 and the refusal's message, with the note that an earlier attempt may have reached the host and the tag's not-moved text, and no word that the interruption came after the rollback began; (w) exit 1 and the refusal's message, with the note and the text that the interruption came after the rollback began, and nothing of the tag; (x) exit 130, the message saying the call may have reached the host, never that nothing changed, the tag not moved and the commands given with the placeholder; (y) exit 2 and the host's message, with the note and the commands given with the placeholder | CI (unittest) |
| S177 | An application with no version (a production deploy of a full SHA with `--unrecorded`; a move with no version). | R101 | the tag is moved, and its message has no `version` line | CI (unittest) |
| S178 | A move of the tag where `origin` holds the release tags `v0.10.1` and `prod-0.10.0`, and a local `deployed/rehearsal` and other local-only tags exist, then two moves. | R101 | no other tag on `origin` or here is moved or deleted, only `deployed/production` is pushed, and the release tags a reader of `v` and `prod-` lists (`v0.10.1`, `prod-0.10.0`) are the same before and after the tag exists | CI (unittest) |
| S179 | A production deploy under `--check`. | R101 | the tag is not moved, nor is the check run | CI (unittest) |
| S180 | A deploy to a non-production environment (preview), and a rollback of one, each also with a Ctrl+C where the call may have reached the host. | R101 | the tag is not moved; the rollback reads no host state beyond its own call; the Ctrl+C says nothing of the tag | CI (unittest) |
| S181 | A move of the tag with `push.followTags` set and an unpushed annotated tag reachable. | R101 | the other tag is not pushed | CI (unittest) |
| S182 | A second clone holding the old tag, after the tag moved: (a) `git fetch --tags`; (b) the command §9 gives; (c) `fetch_tags`; (d) `fetch_tags` where `origin` has no production tag. | R101 | (a) refused, exit 1, `would clobber existing tag`; (b) takes the new tag; (c) takes it, however often it moves; (d) no error | CI (unittest) |
| S183 | A profile, read by Turpin's reader and by the board model's, whose `tag_prefix` or a history prefix is `deployed/`, `d`, `deployed/prod` or empty; Tile Lite Elite's prefixes. | R101 | all four are refused as a malformed key (the empty one lists every tag), and Tile Lite Elite's are read | CI (unittest) |
| S184 | `pin.kept_on_purpose` on a checkout detached at `deployed/production`, then at a release tag; the pin's pattern against the setting. | R101 | not kept at the production tag, kept at a release tag; the pattern matches the tag | CI (unittest) |
| S185 | A real repository with an `origin`: `main` with commits; branch `feature` off it with three commits carrying `Refs #12`, `Refs: #13` and `Refs delphside/other#3`, each followed by an attribution paragraph, the first also with a prose line beginning `Refs` and naming `#99`, pushed. The source of (a) `feature`'s tip; (b) `feature`'s second commit, which no branch has as its tip; (c) a commit below `main`'s tip that `feature` also holds; (d) a commit that is the tip of both `feature` and `feature-b`; (e) a commit on a local branch `local-only` never pushed, with a `Refs #7` trailer; (f) (a) with `origin` unreachable for the fetch; (g) (a) in a checkout with no `origin/main`; (h) `feature`'s second commit once it is also the tip of `feature-b`. Then (i) a deploy interrupted by a Ctrl+C while its source is worked out. | R102 | (a) branches `feature`, work packages `#12`, `#13`, `delphside/other#3`, never `#99`; (b) branches `feature`, work packages `#12`, `#13`; (c) branches `main`, no work packages; (d) branches `feature`, `feature-b`; (e) branches `local-only`, work packages `#7`; (f) as (a), and the failed fetch is logged; (g) branches `feature`, no work packages, the failure logged; none of (a) to (g) raises; (h) branches `feature-b` alone; (i) the deploy stops before the host is called, exit 130, saying nothing that runs changed and naming the rerun | CI (unittest) |
| S186 | A deploy to rehearsal of a commit whose source is branch `claude/x` and work package `#684`, then `turpin status rehearsal`; then a second deploy whose `meta.json` holds no `source` (a payload from before G15), and `status` again; then a rollback and `status`. | R102 | the first deploy's `meta.json` holds the `source` sent; `status` shows `current: … (branch claude/x, work package #684)`; after the second, `current`'s line adds nothing and `previous`'s keeps the source; after the rollback, `current`'s line shows the source again | CI (bats) |
| S187 | `list` with no environment, on the dummy profile, rehearsal running a non-release build: (a) whose source is branch `claude/x` and work package `#684`; (b) with two branches and two work packages; (c) with empty lists; (d) with no `source`, a `null` one, or a `null` `branches` list; then (e) `list rehearsal` for (a); (f) a malformed `source`. | R102 | (a) `rehearsal: runs no listed release (commit …, branch claude/x, work package #684)`; (b) `…, branches a, b, work packages #1, #2)`; (c) and (d) `rehearsal: runs no listed release (commit …)`; (e) the release lines, then (a)'s line; (f) reading the host's status fails as unreadable for a `source` of `[]`, `""`, `0` or `false`, or a `branches` key set to `""`, `0` or `false`, so `list` names the host as one that could not be read | CI (unittest) |
| S188 † | Releases 0.11.0 and 0.12.0 made in order from `main` and deployed in order; then 0.11.0 deployed, without and with `--downgrade`. | R103, R104, R105 | neither is withdrawn; 0.11.0 is refused, then goes with the flag, and 0.12.0 is then withdrawn; before that, 0.13.0 leaves none out | CI (unittest) |
| S189 † | Production on 0.11.0, 0.12.0 waiting, emergency 0.12.1 cut from 0.11.0: (a) 0.12.1 is deployed, and `main` releases 0.12.2 before and after 0.12.1 is merged back; (b) 0.12.1 is deployed, then rolled back; (c) 0.12.1 is deployed, and 0.12.2, cut from it without 0.12.0, is released before and after 0.12.1 is deployed; (d) 0.12.0 is deployed instead; (e) a second emergency, 0.12.3, cut from 0.11.0 waits too, and 0.12.1 is deployed. | R103, R104, R105 | only (b) withdraws one; (a) 0.12.1 alone is valid, and 0.12.0 is refused; 0.12.2 is refused, naming 0.12.1, until the merge; (b) 0.12.1 is withdrawn, and 0.12.0 is valid and is deployed; (c) refused, naming 0.12.0, then passes; (d) 0.12.1 is not valid and is refused; (e) 0.12.1 alone is valid | CI (unittest) |
| S190 † | Production changes: (a) rolled back from 0.12.0 to 0.11.0; (b) back past several releases, one never deployed itself; (c) with a later release waiting; (d) with no release taken out; (e) onto a release that is itself withdrawn; (f) and then an emergency cut from 0.11.0; (g) a build that is no release deployed, beside a waiting release and then in place of a live one; (h) with a stale `withdrawn/` tag that `origin` no longer has; (i) forward, and from nothing; (j) off a release already withdrawn; (k) from nothing to nothing. | R105 | (a), (b) each release that left production is withdrawn; (c) the waiting one stays valid; (d) none; (e) the rollback goes ahead; (f) the next release contains both; (g) none, then the one taken out; (h) recorded; (i) none, and `origin` is not asked; (j) recorded once, with no warning; (k) nothing said of a release | CI (unittest) |
| S191 † | (a) A first production deploy; (b) the same release again; (c) a commit production runs that the checkout lacks; (d) a withdrawn release with `--downgrade`, going forward; (e) the same, going back; (f) its commit with `--unrecorded`; (g) a Ctrl+C during the read; (h) tags that cannot be fetched. | R103, R105 | (a), (b) pass; (c), (d) refused; (e), (f) pass; (g) interrupted with nothing changed; (h) said, and the deploy goes on | CI (unittest) |
| S192 † | Recording fails or is cut short: (a) the push refused, or `origin` not reached, with two releases to record; (b) a full disk; (c) the host unread before the rollback; (d) a Ctrl+C during that read, which ends in a blip then a good read, in an `ssh` error or in the host's error; (e) a Ctrl+C while a rollback or a deploy records, the fetch included; (f) a deploy interrupted once live, during settle, with its outcome unseen or during its check; (g) a rollback interrupted after it began, or unseen. | R103, R105, R101 | (a), (b) a warning naming each release left and its command, the later steps run; (c) the rollback runs, with a warning; (d) exit 130, the rollback never sent; (e) exit 130, the releases left, the tag's note; (f) the releases named, except during the check, when they are recorded; (g) the message says to record them; nothing outside production | CI (unittest) |
| S193 | `turpin withdraw`: (a) on a release; (b) again; (c) on an unknown version; (d) with an empty reason; (e) with a Ctrl+C; (f) the tag then deleted on `origin`. | R105 | (a) recorded with its reason, the release's own tag unchanged; (b) nothing changed; (c), (d) refused; (e) says to run it again; (f) forgotten at the next fetch | CI (unittest) |
| S194 † | `turpin release` with: (a) an earlier emergency not merged back, then merged; (b) a version with two tags, production running the commit it contains; (c) the same, production running the other; (d) a withdrawn release left out; (e) the same while production runs it; (f) an emergency that leaves out a waiting release; (g) tags that cannot be fetched. | R104 | (a) refused naming it, then passes; (b) passes; (c) refused; (d) passes; (e) refused; (f) passes; (g) said, and the release goes on | CI (unittest) |
| S195 † | Through the command line, on the dummy application: (a) a release deployed, rolled back and deployed again; (b) a deploy that lacks the running emergency, two other releases waiting, with `--unrecorded`; (c) with `--check`; (d) with `--downgrade`; (e) `turpin withdraw`, then a deploy. | R103, R105 | (a) `withdrawn/0.10.2` on `origin`, then O1 at `valid-release`; (b) O1 with nothing copied to releases; (c) O1; (d) O4 + O12, the emergency withdrawn and neither of the others; (e) O1 | CI |
| S196 | Plans: none yet; a gap; one since renamed, its number in the description; look-alikes. Naming one: with and without a description; again; the version taken; the plan gone; GitHub refusing or unreadable. | R106, R25 | the next number each time; the title and description as stated; nothing on a rerun; each failure named | CI (unittest) |
| S197 | Which plan: the only one; one named; none; several; unknown; a version's name; set aside with none open, and with several; the version's name taken. | R106 | made; made; refused listing what is open for each of the next four; made with nothing carried; refused; refused | CI (unittest) |
| S198 | Each row of C19, alone and three at once, with and without a reason, and an empty reason; a package with no Route, planned or delivered; a title after the number. | R107, R108, R71 | as the design's table says | CI (unittest) |
| S199 | The range: a delivery before it; a delivery reverted, and reverted again; an earlier release that is valid, withdrawn, or has no record; one of its packages reverted while another commit still names it; its package fixed by `Refs`, and reopened, planned and delivered again; a merge that ships; the reverts of a merge and of several commits; an overtaken release; an earlier prefix; a closed package; a `VERSION-record` of another plan; a plan step 7 did not rename, this release's or an earlier one's, and one whose name is taken; and, each with its result: an emergency merged back, released or waiting, alone, with a commit after its tag that ships nothing, with `main` merged into it, and inside another merge (nothing said); a merge whose every commit is reverted (nothing said); an item reverted, landed again by `Refs` and confirmed (carried, not dropped); two releases made from one plan (settled at once, a dropped item out of this version's milestone, commented once however often it runs); a file moved out of the image (a part); a later delivery reverted (the package is carried); a part and a package that only reverted commits name (dropped). | R109, R25 | its own is not asked about; planned and not delivered, then delivered; carried, asked for in this plan, its milestone's items carried; dropped and noted; a part, then carried; shipped; nothing delivered; asked for in this plan; counted; refused, naming the reopening; refused; renamed by settle and closed, or listed as left; the rest as given | CI (unittest) |
| S200 | The pre-flights: two plans against `main`, from production's tag and from the newest release, a release since then valid and withdrawn; a branch that ships and does not deliver, delivers and ships nothing, and does both; a line that cannot be read; no technical profile; no git. | R110 | the gate's findings for each plan; a line for each branch finding, exit 0; reported; exit 0 saying so; exit 1 | CI (unittest) |

## 6. Refusals and successes

| gate (design §9) | refusal | then success | kind |
| --- | --- | --- | --- |
| build: clean worktree of a commit on the remote | unpushed commit → O1 (S1) | pushed → O2 | CI |
| build: never overwritten | registry query fails → O1 (S3) | query answers → O3 for present images, O2 for missing ones | CI |
| deploy: by digest, revision label, `RepoDigests` | label ≠ SHA → O1 (S8) | true image → O4 | CI |
| deploy: lock | held → O1 (S9) | freed → O4; `--wait` → O16 | CI; REH S37 |
| deploy: killed or rebooted, not built upon | state shows a step → O1 (S13); a rollback left part-way (S100); a restore that failed (S95) | after rollback, deploy → O4 | CI; REH S38 |
| rollback: there is a deploy to go back to | none, a first deploy's failure, a second rollback, or a `previous` absent → O1 naming the fallback (S98, S99 case 2, S102, S103; S31) | `previous` present → O28 (S31, S99 case 1) | CI |
| deploy and rollback: a failed restore | a new deploy → O1, exit 1, naming `turpin rollback ENV` (S95, S104, S116) | the restore again → the state `restored` (S104, S116); `failed, no previous deploy` for a first deploy's (S96's first deploy) | CI |
| deploy and rollback: a repeat recorded `running` | the repeat → O1, exit 1, naming `turpin status ENV` (S94 case 4, S107) | once the owner has judged with `status`, a new command (a new `request_id`) runs under the state table (S94's new deploy) | CI |
| deploy: `pre-deploy` | exit 1 or 75 → O1 (S10) | exit 0 → O4; `--set-aside` where overridable → O4 + O12 | CI |
| deploy: failure keeps the previous running | `migrate`/`smoke` fails → O7 (S14) | both pass → O4 | CI; REH S33 |
| rehearsal deploy: starts at production's level † | first deploy ≠ production's record, or production runs a build with no record → O1 (S17, S48, S49) | production's record from its host state → O4; `--off-level` → O4 + O12 | CI; REH S39 |
| deploy: a short SHA is unambiguous | matches two candidates → O1 (S58) | longer prefix → O4 | CI |
| deploy: `--wait` is bounded | beyond the limit → O1 (S54) | within it → O16 | CI |
| deploy: a first deploy's failure | no `previous` → O24 (S57) | — (a failure case, not a gate) | CI |
| release: rehearsal passed | another commit, smoke failed, or unfinished → O1 (S18) | passed and confirmed → O10; `--skip-rehearsal` → O10 + O12 + O13 | CI |
| release: commit on `origin/main` | not on `main` → O1 (S20) | on `main` → O10; `--emergency` → O10 + O12 | CI |
| release: emergency ships nothing unreleased | holds a post-tag `main` commit, or does not descend from the release production runs → O1 (S20, S50) | clean cut from that tag → O10 | CI |
| release: CI passed | a check failing or missing → O1 (S21) | `success` → O10 | CI |
| release: version spent once and forward | tag, record, or not higher → O1 (S22) | new and higher → O10 | CI |
| release: tests passed | a work package with an unticked box, or with neither heading → O1 (S53b) | all ticked → O10; `--emergency` with an unticked box → O10, the box reported (S53b) | CI |
| release: the plan, the commits and the files agree | each row of C19 that refuses → O1 (S23, S51, S198); no plan to make → O1 (S52, S197) | put right, then rerun → O10; each work package delivered → O10 (S51); an emergency with its own plan → O10 (S52); a reason → O10 (S23, S125); `--set-aside milestone R` → O10 (S53) | CI |
| release: `release-check` | exit 1 → O1 (S24) | exit 0 → O10; `--set-aside` → O10 + O12 | CI |
| release: the owner's confirmation (§6) | wrong version typed → O1 (S25) | right → O10 | CI |
| production deploy: a record exists | no record → O1 (S29) | recorded version → O4; `--unrecorded` → O4 + O12 | CI only; real: the owner's `--check` runs and 0.10.2's first production deploy (part 8) |
| after a production deploy: settle (check) | `gh` fails → O15 (S30) | rerun → O14 | CI only; real: 0.10.2's post-deployment check |
| `post-deploy` (check) | exit non-zero → reported, exit unchanged (S59) | exit 0 → quiet | CI |
| build: the image's labels are the commit's | `revision`, `version` or `created` differs in a layout → O1, nothing pushed (S111) | all three true → O2 | CI |
| deploy and rollback: the state folder is this tool's | `state` file or `current` link without `state.json` → O1's snapshot, exit 2, naming it, for `deploy`, `rollback`, `status` and `allowlist` (S112) | cleared by hand → O4 | CI |
| any gate that reads the board or git: the read can be made | cannot be made → 75 for a blip, 2 otherwise, never refused nor empty (S114) | made → the gate answers | CI |
| any time: host files dropped by a release | a dropped file left on the host (not provokable from outside; S55's O25 assertion is the evidence) | removed → O25 (S55) | CI; REH half of S34 |
| any time: host files (check) | edited file → O9 report (S15) | restored → quiet | CI; REH S34 |
| required hook present (§8) | missing or not executable → O1 (S11) | present → O4 | CI |
| gate count (§6) | not provokable from outside (X9b) | O23 on every run | CI |
| `state.json` written whole by rename | not provokable from outside (X9c): a kill falls between two writes, never inside one | S13, S94 and S96 find a whole record after a kill | CI, reviewed |
| exact bytes (`jobs`, step 9) | image gone → O7 (S135); `--local` label differs (S136) | image present → O30 | CI; REH S153 |
| allowed host files, `{env}` expanded | no line for the expansion (S144) | after `host-install` → O33 | CI |
| no mutual removal | one `dest` without `{env}` (S145 b), or another environment's older installed set (S145 e) | every `dest` with `{env}`, or `host_files = false` (S145 a, c, d) | CI |
| workload well formed | malformed → exit 2 (S131) | `jobs` or `service` → O30 / O35 | CI |
| `turpin-host compose` for `jobs` | `jobs` `current` → refused, exit 1 (S147) | `service` `current` → runs | CI |
| host files check, `{env}` expanded | edited expanded file reported (S143) | quiet when equal | CI |
| rollback: `restore-state` | exit 1 at step 2 → O36 (S157 cases 1, 2, 5, 9) | exit 0 → O28 | CI |
| environment name | a name outside `^[a-z0-9][a-z0-9-]*$` → exit 2 for a profile key, 64 for an argument (S160) | a conforming name → accepted | CI |
| production deploy: valid release † | withdrawn, or lacks what production runs → O1 (S188, S189, S195) | contains it → O4; `--downgrade` for the second → O4 + O12 | CI |
| release: contains releases | a valid release left out → refused before anything changes (S194) | merged back → passes | CI |

## 7. Coverage, both ways

| rule | scenarios |
| --- | --- |
| R1 | S45 |
| R2 | S45 |
| R3 | S1, S2, S4, S5, S111 |
| R4 | S1, S3, S40 |
| R5 | S6, S7, S44 |
| R6 | S6, S7, S29, S58 |
| R7 | S5, S8, S135, S136, S153 |
| R8 | S9, S10, S37, S54, S108 |
| R9 | S13, S38, S57, S95, S96, S100 |
| R10 | S10, S12, S53 |
| R11 | S6 |
| R12 | S14, S33, S57, S85, S97, S122 |
| R13 | S15, S34, S55, S56, S143 |
| R14 | S16, S132, S142, S155 |
| R15 † | S17, S39, S48, S49 |
| R16 | S18, S19, S25 |
| R17 † | S20, S50, S52, S124 |
| R18 | S21 |
| R19 | S22 |
| R20 | S23, S51, S52, S53, S53a, S125 |
| R20a | S53b |
| R21 | S24 |
| R22 | S26, S86 |
| R23 | S26, S28 |
| R24 | S27 |
| R25 | S18 |
| R26 | S29 |
| R27 | S29, S30, S84 |
| R28 | S31, S56, S97, S102, S157 |
| R29 | S6, S10, S11, S33, S57, S59, S97, S111 |
| R30 | S12, S17, S19, S20, S29, S49, S53 |
| R31 | S32, S59, S88, S90, S91, S92, S93, S94, S113 |
| R32 | S32 |
| R33 | S35, S40, S65, S68 |
| R34 | S41, S44, S70 |
| R35 | S36 |
| R36 | S43, S68 |
| R37 | S41, S166 |
| R38 | S42 |
| R39 | S35 |
| R42 | S60, S61, S62, S63, S64, S124 |
| R43 | S61, S62, S64 |
| R40 | S46, S148, S165 |
| R41 | S39, S47 |
| R44 | S65, S66 |
| R45 | S65, S67 |
| R46 | S68, S69, S87, S117 |
| R47 | S70 |
| R48 | S45, S71, S89, S109 |
| R49 | S72, S73 |
| R50 | S75, S76, S79, S88, S90, S91, S92, S93, S94 |
| R51 | S74, S75, S76, S83, S169 |
| R52 | S80, S81 |
| R53 | S77, S78 |
| R54 | S82 |
| R55 | S84, S85, S86, S87 |
| R56 | S79, S89 |
| R57 | S31, S96, S97, S98, S99, S100, S101, S102, S103, S104, S116, S157 |
| R58 | S93, S94, S105, S106, S107, S108, S109, S116, S157 |
| R59 | S90, S110 |
| R60 | S112 |
| R61 | S113 |
| R62 | S114, S115 |
| R63 | S115 |
| R64 | S118, S134 |
| R65 | S119, S147 |
| R66 | S120 |
| R67 | S121 |
| R68 | S122, S137 |
| R69 | S123 |
| R70 | S124 |
| R71 | S125 |
| R72 | S126 |
| R73 | S127 |
| R74 | S128, S151 |
| R75 | S129, S151 |
| R76 | S130 |
| R77 | S131, S151 |
| R78 | S147, S149 |
| R79 | S132, S133, S137 |
| R80 | S134 |
| R81 | S135, S136, S153 |
| R82 | S138, S139, S140, S156, S159 |
| R83 | S135, S137, S138, S149 |
| R84 | S141, S142, S155, S158 |
| R85 | S147 |
| R86 | S148 |
| R87 | S131, S149, S150 |
| R88 | S143, S144, S154, S160 |
| R89 | S145 |
| R90 | S146 |
| R91 | S152 |
| R92 | S141, S156, S158 |
| R93 | S157 |
| R94 | S139, S156, S158, S159 |
| R95 | S160 |
| R96 | S139, S140, S159, S161, S162, S163 |
| R97 | S161, S164 |
| R98 | S167 |
| R99 | S168, S169 |
| R100 | S170 |
| R101 | S171, S172, S173, S174, S175, S176, S177, S178, S179, S180, S181, S182, S183, S184, S192 |
| R102 | S185, S186, S187 |
| R103 † | S188, S189, S191, S192, S195 |
| R104 † | S188, S189, S194 |
| R105 † | S188, S189, S190, S191, S192, S193, S195 |

| scenario | rules |
| --- | --- |
| S1 | R3, R4 |
| S2 | R3 |
| S3 | R4 |
| S4 | R3 |
| S5 | R3, R7 |
| S6 | R5, R6, R11, R29 |
| S7 | R5, R6 |
| S8 | R7 |
| S9 | R8 |
| S10 | R8, R10, R29 |
| S11 | R29 |
| S12 | R10, R30 |
| S13 | R9 |
| S14 | R12 |
| S15 | R13 |
| S16 | R14 |
| S17 † | R15, R30 |
| S18 | R16, R25 |
| S19 | R16, R30 |
| S20 † | R17, R30 |
| S21 | R18 |
| S22 | R19 |
| S23 | R20 |
| S24 | R21 |
| S25 | R16 |
| S26 | R22, R23 |
| S27 | R24 |
| S28 | R23 |
| S29 | R6, R26, R27, R30 |
| S30 | R27 |
| S31 | R28, R57 |
| S32 | R31, R32 |
| S33 | R12, R29 |
| S34 | R13 |
| S35 | R33, R39 |
| S36 | R35 |
| S37 | R8 |
| S38 | R9 |
| S39 † | R15, R41 |
| S40 | R4, R33 |
| S41 | R34, R37 |
| S42 | R38 |
| S43 | R36 |
| S44 | R5, R34 |
| S45 | R1, R2, R48 |
| S46 | R40 |
| S47 | R41 |
| S48 † | R15 |
| S49 † | R15, R30 |
| S50 † | R17 |
| S51 | R20 |
| S52 | R20, R17 |
| S53 | R20, R30, R10 |
| S53a | R20 |
| S53b | R20a |
| S54 | R8 |
| S55 | R13 |
| S56 | R28, R13 |
| S57 | R12, R9, R29 |
| S58 | R6 |
| S59 | R29, R31 |
| S60 | R42 |
| S61 | R42, R43 |
| S62 | R42, R43 |
| S63 | R42 |
| S64 | R42, R43 |
| S65 | R33, R44, R45 |
| S66 | R44 |
| S67 | R45 |
| S68 | R33, R36, R46 |
| S69 | R46 |
| S70 | R34, R47 |
| S71 | R48 |
| S72 | R49 |
| S73 | R49 |
| S74 | R51 |
| S75 | R50, R51 |
| S76 | R50, R51 |
| S77 | R53 |
| S78 | R53 |
| S79 | R50, R56 |
| S80 | R52 |
| S81 | R52 |
| S82 | R54 |
| S83 | R51 |
| S84 | R27, R55 |
| S85 | R12, R55 |
| S86 | R22, R55 |
| S87 | R46, R55 |
| S88 | R31, R50 |
| S89 | R48, R56 |
| S90 | R31, R50, R59 |
| S91 | R31, R50 |
| S92 | R31, R50 |
| S93 | R31, R50, R58 |
| S94 | R31, R50, R58 |
| S95 | R9 |
| S96 | R9, R57 |
| S97 | R12, R28, R29, R57 |
| S98 | R57 |
| S99 | R57 |
| S100 | R9, R57 |
| S101 | R57 |
| S102 | R28, R57 |
| S103 | R57 |
| S104 | R57 |
| S105 | R58 |
| S106 | R58 |
| S107 | R58 |
| S108 | R8, R58 |
| S109 | R48, R58 |
| S110 | R59 |
| S111 | R3, R29 |
| S112 | R60 |
| S113 | R31, R61 |
| S114 | R62 |
| S115 | R62, R63 |
| S116 | R57, R58 |
| S117 | R46 |
| S118 | R64 |
| S119 | R65 |
| S120 | R66 |
| S121 | R67 |
| S122 | R68, R12 |
| S123 | R69 |
| S124 | R70, R17, R42 |
| S125 | R71, R20 |
| S126 | R72 |
| S127 | R73 |
| S128 | R74 |
| S129 | R75 |
| S130 | withdrawn |
| S131 | R77, R87 |
| S132 | R79, R14 |
| S133 | R79 |
| S134 | R80, R64 |
| S135 | R81, R83, R7 |
| S136 | R81, R7 |
| S137 | R79, R83, R68 |
| S138 | R82, R83 |
| S139 | R82, R94, R96 |
| S140 | R82, R96 |
| S141 | R84, R92 |
| S142 | R84, R14 |
| S143 | R88, R13 |
| S144 | R88 |
| S145 | R89 |
| S146 | R90 |
| S147 | R78, R85, R65 |
| S148 | R86, R40 |
| S149 | R78, R83, R87 |
| S150 | R87 |
| S151 | R77, R74, R75 |
| S152 | R91 |
| S153 | R81, R7 |
| S154 | R88 |
| S155 | R84, R14 |
| S156 | R82, R92, R94 |
| S157 | R93, R28, R57, R58 |
| S158 | R84, R92, R94 |
| S159 | R82, R94, R96 |
| S160 | R95, R88 |
| S161 | R96 |
| S162 | R96 |
| S163 | R96 |
| S164 | R97, R96 |
| S165 | R40 |
| S166 | R37 |
| S167 | R98 |
| S168 | R99 |
| S169 | R51, R99 |
| S170 | R100 |
| S171 | R101 |
| S172 | R101 |
| S173 | R101 |
| S174 | R101 |
| S175 | R101 |
| S176 | R101 |
| S177 | R101 |
| S178 | R101 |
| S179 | R101 |
| S180 | R101 |
| S181 | R101 |
| S182 | R101 |
| S183 | R101 |
| S184 | R101 |
| S185 | R102 |
| S186 | R102 |
| S187 | R102 |
| S188 † | R103, R104, R105 |
| S189 † | R103, R104, R105 |
| S190 † | R105 |
| S191 † | R103, R105 |
| S192 † | R101, R103, R105 |
| S193 | R105 |
| S194 † | R104 |
| S195 † | R103, R105 |
| S196 | R106, R25 |
| S197 | R106 |
| S198 | R107, R108, R71 |
| S199 | R109, R25 |
| S200 | R110 |

## 8. Approach

**CI.** Every test builds its own world and leaves nothing behind. That world is:

- a temp git repository with a bare remote, and a version file;
- a dummy application, "acme", with two images, `payload_image`, a `required_hooks` list and a second environment `join`;
- stub hooks that log their argv and environment and exit as each test sets;
- `registry:2` as a CI service. For S40 it runs with an htpasswd user per component and a proxy that refuses writes outside each component's repositories;
- a "host" container reached through a stub `ssh` that runs `turpin-host` inside it, with Docker-in-Docker for compose, `RepoDigests` and pulls;
- stub `systemctl` and `sudo` inside the host container;
- a stub `gh` that answers checks, milestones and issues (one fixture, in REST's shape) from files and logs every mutation. It refuses GraphQL, as a cloud session's token is refused, except the three calls that set an issue field, so the board model's REST route is the one these tests drive; its GraphQL route is read in `scripts/board/tests/test_release_sources.py`.

S13 kills the run with a hook that sends SIGKILL to its parent. S90's interruption is SIGINT sent to the `turpin` process's group, as Ctrl+C at a terminal sends it; the stub `ssh` passes standard input through, so a call sees its input close. `pull_timeout` is tested through a throttling proxy, and time is not otherwise manipulated. Confirmation prompts and hidden prompts run under a pty. Each gate's test is first shown to fail by disabling the reason, as docs/1.9 requires. Each check's test includes its quiet case.

**[REH].** Claude runs S33 to S39 and the real halves of S14, S15, S42 and S55 on Tile Lite Elite's rehearsal VM. The real half of S97 is delphside/tile-lite-elite#555's, run with its keyed hooks. They use the real OCI registry, instance-principal login, systemd and TLE's own hooks, and they run before the merge (docs/1.9 *What tests the tooling*).

**Production role.** The production-role gates (S29, S30, and R26 and R27 generally) are tested in CI only. On a real host they are shown by the owner's `--check` runs and by 0.10.2's first production deploy, post-deployment checks against #555 and #556. Production access is the owner's to run, so each of these is a check the owner runs, and Claude works from what comes back:

- **owner** — `turpin deploy production <raw SHA> --check` refuses, naming the production record gate, and changes nothing (R32, R26). Run it before the deploy;
- **owner** — `turpin deploy production <an unrecorded version> --check` refuses, naming the same gate, and changes nothing (R32, R26). Run it before the deploy;
- **Claude** — read the deploy log of 0.10.2's first production deploy: it names the version and digests;
- **Claude** — read the board after settle: it moved exactly the record's work packages;
- **owner** — run `turpin status production` (a production read): it matches the record.

The refusal is shown first and the successful deploy follows, as the other gates do. These checks match the post-deployment box of delphside/tile-lite-elite#555. Work package #555's test-approach box "exercised against rehearsal standing in for production" is replaced by the CI tests and these checks.

**G10.** The CI world gains:

- a second dummy application, `acme-jobs`, with `workload = "jobs"`, one image and `{env}` host files. Its environments are e3 and e4 (role test, `host_files = true`) and e5 (`host_files = false`) on one stub host, and e6 on another;
- a stub `docker` with an image store: `pull` adds an image, `image rm` removes it, `image inspect REF@DIGEST` answers from the store, and every `compose`, `start` and `stop` call is logged. Whether `turpin-stubs/docker` already models a store is for the implementation to check;
- a probe hook that logs `jq .state state.json`;
- planted state folders, as for X9c, wherever a kill between two writes cannot be provoked.

S153 to S156 and S158 run on Dark Portal's non-production VM, under delphside/dark-portal#15 *#11 WP B Del 2 of 3: Build, release and deploy tooling*, once delivery 2 has merged and Dark Portal's pin has moved (X38).

Some G10 rules are left without a Turpin test, as the application's own:

- **`lock` names a different file from the jobs' own lock**, and `pre-deploy`'s test of the jobs' lock: Turpin cannot know the jobs' lock (X37);
- **the check of `state` under the jobs' lock**, its bound, its exit 75 and systemd's handling of 75: the application's timer script or job makes them;
- **the image comparison** a job that waited or retried makes when it takes the lock, and **the probe's exemption from the check**: the application's script (X37);
- **`restore-state` taking the lock its application's jobs take**, which makes its check and its copy atomic against jobs: the application's hook (X37).

### Only a real host can show

- instance-principal login and the OCI IAM split;
- the pull time, measured by delphside/tile-lite-elite#555's first deploy, and the 1 GB footprint, including the OCI CLI's peak (#554);
- systemd units really enabled;
- the state surviving a reboot;
- the lock shared with the backup;
- TLE's database snapshot, restore and migration;
- the snapshot contract on Tile Lite Elite's real hooks and database (design
  §8): `save-state` keys the snapshot to `TURPIN_DEPLOY`, marks it complete and
  keeps `TURPIN_CURRENT`'s, and `restore-state` restores nothing without a
  complete one. S97's first two cases are run against the real hooks. The real
  keyed hooks are written in delphside/tile-lite-elite#555, which owns the test;
  CI's S97 uses stub hooks that do what the contract says;
- the `deploy.sh` fallback;
- real Docker answering `docker image inspect REF@DIGEST` for a multi-arch image pulled by its index digest (R81, S153);
- systemd preferring the instance-named unit file to the template, and enabling an `@` unit through root-ops (R88, S154);
- environments sharing a VM's real image store, each keeping its `current` images through the others' prunes (R84 with R14, S155);
- any user reading `current.env` and `state` in the run folder, and only root and the deploy user `state.json`, and a container's read-only mount of the folder seeing each rename (R82, R92, R94, S156, S158).

Everything else runs in CI.

## 9. Test names

A test of what `turpin` decides is a `unittest` test; one of what a host does (`turpin-host` and the payload's deploy steps) is a Bats test.

### Build

- `build_refuses_an_image_whose_labels_differ_and_pushes_nothing` (S111)
- `build_gives_every_image_the_same_created_label` (S111)
- `the_default_hook_sets_the_labels_by_bake_and_under_load` (S111)
- `build_passes_over_an_attestation_manifest_and_checks_each_platform_image` (S111)
- `build_refuses_a_commit_not_on_the_remote`
- `build_ignores_the_operators_dirty_tree`
- `build_labels_revision_and_version`
- `build_pushes_each_image_as_sha_dash_image`
- `build_never_pushes_over_an_image_already_stored`
- `build_refuses_when_the_registry_cannot_be_queried`
- `build_without_a_hook_bakes_oci_layouts_or_loads_them_under_local`
- `multi_arch_build_deploys_by_index_digest`

### Deploy

- `deploy_refuses_an_image_whose_label_is_another_sha`
- `deploy_runs_the_payload_from_the_image_not_the_tree`
- `preview_joins_its_own_files_from_the_payload`
- `deploy_refuses_while_the_lock_is_held`
- `deploy_with_wait_proceeds_when_the_lock_frees`
- `pre_deploy_not_yet_refuses_without_wait_and_waits_with_it`
- `missing_required_hook_refuses_and_missing_optional_hook_is_skipped`
- `set_aside_works_only_for_an_overridable_hook`
- `killed_deploy_is_refused_until_rolled_back`
- `failed_migrate_restores_state_previous_images_and_host_files`
- `failed_smoke_restores_state_previous_images_and_host_files`
- `host_files_installed_with_modes_and_units_enabled`
- `status_reports_a_host_file_that_differs`
- `host_keeps_only_current_and_previous_images`
- `rehearsal_cycle_must_start_from_productions_record` †
- `off_level_override_is_recorded`
- `rehearsal_level_is_read_from_production_host_state_over_ssh` †
- `rehearsal_first_deploy_refuses_when_production_runs_a_build_with_no_record` †
- `deploy_wait_gives_up_at_the_limit_and_refuses`
- `dropped_host_file_is_removed`
- `rollback_removes_the_current_releases_extra_host_files`
- `first_deploy_failing_after_save_state_restores_and_names_the_fallback`
- `first_deploy_failing_before_save_state_changes_nothing`
- `deploy_after_a_failed_first_deploy_proceeds`
- `ambiguous_short_sha_refuses`
- `post_deploy_check_failure_is_reported_and_leaves_the_exit_code`
- `list_with_no_environment_shows_each_release_with_the_environments_running_it_and_those_running_none` (S165)
- `list_with_no_environment_lists_an_environment_whose_host_cannot_be_read_and_exits_3` (S165)
- `env_list_lists_each_environment_of_the_profile_with_its_role_host_and_url_and_asks_no_host` (S166)
- `list shows each release record beside what the environment runs, and marks the one it runs`, in `turpin-release.bats` (S46, S165)

### Hooks, `compose`, adopted hosts and the payload

- `every_hook_from_step_7_on_is_told_its_deploy_its_folder_and_the_compose_command_the_deploy_runs` (S118, T1)
- `a_hook_running_turpin_compose_runs_compose_as_the_deploy_does` (S118)
- `rollbacks_restore_state_is_told_the_deploy_it_undoes_with_that_deploys_compose_command` (S118)
- `a_hook_is_told_its_environments_url_and_empty_where_it_has_none` (S120, T3)
- `turpin_host_compose_runs_compose_against_currents_folder_as_the_deploy_does` (S119, T2)
- `turpin_host_compose_refuses_where_there_is_no_current_deploy` (S119)
- `turpin_host_compose_refuses_while_the_environments_lock_is_held` (S119)
- `an_environment_with_no_ssh_alias_takes_the_one_in_hosts` (S121, T4)
- `build_arguments_name_a_turpin_value_each` (S123, T5)
- `the_default_hook_passes_the_profiles_build_arguments_taken_from_turpin_values` (S123)
- `a_first_deploy_failing_before_the_host_files_leaves_the_hand_installed_files_and_starts_the_stopped_server_again` (S122, T7)
- `a_first_deploy_failing_after_the_host_files_keeps_what_was_there_and_removes_only_what_it_added` (S122)
- `a_failure_at_the_host_files_before_any_is_installed_leaves_every_file_there` (S122)
- `a_release_reads_health_where_production_has_no_turpin_state_and_does_not_refuse` (S124, T10)
- `two_tags_of_one_version_the_one_naming_the_commit_health_reports_is_taken` (S124)
- `two_tags_of_one_version_the_one_naming_the_hosts_record_commit_is_taken` (S124)
- `two_tags_of_one_version_with_no_commit_to_go_by_take_the_release_prefix` (S124)
- `an_unconfirmed_issue_refuses_naming_it_and_asks_nobody_under_expect` (S125, T9)
- `confirm_answers_the_question_without_a_terminal_and_the_record_keeps_it` (S125)
- `confirm_is_repeatable_and_takes_a_number_and_a_reason` (S125)
- `without_expect_each_difference_is_asked_about_and_a_reason_confirms_it` (S125)
- `without_expect_no_reason_leaves_it_unconfirmed_and_refuses` (S125)
- `a_pin_move_changing_only_documents_ships_nothing`, `a_pin_move_changing_the_payload_ships`, `a_pin_move_changing_a_library_the_payload_carries_ships` (S126, T6)
- `a_pin_move_changing_a_library_the_payload_does_not_carry_ships_nothing`, `without_the_key_the_profile_decides_the_pin_and_a_payload_move_ships_nothing` (S126)
- `the_pre_commit_paths_judge_the_staged_move_where_the_key_is_set`, `the_pre_commit_paths_pass_a_staged_documents_move`, `the_pre_commit_paths_without_the_key_pass_a_payload_move` (S126)
- `the_payload_carries_the_libraries_the_board_model_names_and_no_others` (S128)
- `a_first_deploy_failing_after_the_host_files_puts_a_hand_installed_timer_back_enabled_and_running_as_it_was` (S122, T7)
- `a_hand_installed_timer_that_was_disabled_and_stopped_is_left_disabled_and_stopped` (S122)
- `a_commit_health_reports_that_no_tag_of_the_version_names_refuses_naming_the_tags` (S124, T10)
- `a_custom_build_hook_is_given_turpin_short_sha_the_commits_first_seven_characters` (S123, T5)
- `the_request_carries_the_environments_url_for_the_hooks` (the rollback's, S120)
- `an_environment_gets_its_state_folder_for_the_deploy_user_and_an_empty_env` (S127, T11)
- `a_rerun_never_overwrites_an_existing_env` (S127)
- `the_payload_carries_only_the_profile_keys_a_host_reads` (S128, T6)
- `a_board_key_edit_ships_nothing`, `an_edit_that_only_reorders_or_comments_ships_nothing`, `a_host_read_key_edit_ships`, `without_the_key_the_profile_path_is_judged_as_before` (S129, T13)
- `a_profile_that_does_not_parse_ships`, `a_profile_that_did_not_parse_before_ships`, `a_profile_added_or_removed_ships` (S129)
- `the_pre_commit_paths_pass_a_staged_board_key_edit`, `the_pre_commit_paths_name_a_staged_host_read_edit`, `the_pre_commit_paths_without_the_key_name_a_staged_board_key_edit`, `an_unreadable_staged_profile_is_named` (S129)

### Release

- `release_refuses_a_commit_rehearsal_did_not_pass`
- `skip_rehearsal_records_reason_and_raises_retrospective`
- `release_refuses_a_commit_not_on_main`
- `emergency_must_descend_from_the_release_production_runs`
- `emergency_cut_from_the_release_production_runs_passes_when_a_newer_tag_exists`
- `emergency_refuses_a_commit_carrying_unreleased_main`
- `release_refuses_while_a_required_check_is_not_green`
- `release_refuses_a_spent_or_lower_version`
- `release_refuses_a_plan_that_disagrees_with_the_commits`
- `a parent's Refs is a note, and never counted for its only work package`
- `parent_refs_does_not_count_with_two_work_packages`
- `an unticked test box refuses the release; an emergency reports it; ticked, it is made`
- `the tests-passed gate is a check under --emergency: the release is made and says what was not ticked`
- `set_aside_milestone_needs_a_reason_and_an_overridable_profile`
- `release_check_refusal_stops_the_release`
- `release_refuses_a_mistyped_confirmation`
- `release_record_in_registry_equals_the_tag_message`
- `release_rerun_resumes_after_the_tag_without_repeating`
- `release_failure_before_the_tag_spends_nothing`
- `an emergency moves main on, and is compared with its own commits alone: what only main delivers is left where it is planned`
- `unknown_record_version_is_refused`
- `pre_tool_tags_are_read_as_history_only`

### Production and settle

- `production_refuses_a_version_without_a_record`
- `unrecorded_override_copies_without_spending_a_version`
- `production_refuses_a_raw_sha`
- `settle_acts_on_exactly_what_the_record_carries`
- `a package of another route in the plan refuses: its own merge delivers it`
- `settle_failure_exits_3_and_the_deploy_stands`
- `settle_rerun_changes_nothing`
- `rollback_without_a_previous_deploy_names_the_fallback`

### Range and carried releases

- `a release made while an earlier one is undeployed carries both`
- `an earlier release's package is its own: a fix to it is confirmed as a part, or it is planned and delivered again`
- `deploying it settles both, closes both milestones; a rerun changes nothing`
- `the owner's scenario: #2 reverted between the releases is not carried, is removed from 0.10.2 and its state left alone`
- `a revert of a commit outside the range has no effect`
- `a revert of a revert keeps the change`, `three reverts leave the change out`, `a revert naming the commit by a short sha is matched`
- `production's release unreadable, or without a tag, refuses the release`
- `a rerun that resumes the release keeps carries.releases`
- `a release made before the tool, in the range, has its milestone's open items gated, settled and closed`
- `an emergency range still starts at production's tag, and lists a release made in it`

### Logs, access and housekeeping

- `every_run_log_names_each_gate_it_ran`
- `check_mode_changes_nothing`
- `only_the_release_copier_can_write_releases`
- `no_secret_reaches_a_log_record_tag_or_screen`
- `pull_beyond_timeout_refuses_before_change`
- `prune_keeps_releases_and_deployed_candidates`
- `env_create_and_destroy_leave_nothing_behind`
- `host_install_installs_dependencies_and_sudo_rule`
- `tool_names_no_application`
- `registry_address_never_comes_from_the_profile`
- `board_reads_v_tags_as_released_and_prod_tags_as_history`

### Registry adapter

- `a_bad_value_is_refused_before_any_call_and_a_short_sha_resolves_first`
- `an_invalid_oracle_reply_is_unexpected_and_found_in_the_middle_layer`
- `manifest_unknown_is_absent_on_a_read_and_a_business_error_where_needed`
- `a_503_then_success_is_retried_and_logged`
- `429_or_503_three_times_runs_out_as_a_technical_error`
- `a_call_past_its_timeout_is_retried_then_technical`
- `a_refused_authorisation_is_never_retried_and_oci_calls_carry_no_retry`
- `not_authorized_or_not_found_after_a_5xx_is_removed_only_if_the_image_is_gone`
- `not_authorized_or_not_found_on_a_first_delete_names_the_policy`
- `no_registry_address_namespace_or_ocid_in_any_error`
- `a_promote_failing_before_the_record_leaves_none_and_resumes`
- `a_remove_failing_after_its_check_is_retried_by_the_next_prune`
- unittest `LoginRenewal`, in `scripts/tests/test_turpin_registry.py` (R99):
  - `test_an_instance_principal_login_is_made_again_once_it_is_old_enough` (S168 a)
  - `test_an_api_key_login_is_made_again_once_it_is_old_enough` (S168 b)
  - `test_a_docker_config_login_is_never_run_again` (S168 c)
  - `test_a_build_pushing_many_images_renews_before_the_call_the_age_falls_on` (S168 d)
  - `test_a_release_copy_renews_before_each_image_too` (S168 e)
  - `test_a_renewal_that_fails_gives_the_first_logins_error_with_the_operations_context` (S169 a)
  - `test_a_renewal_refused_in_a_loop_names_the_image_and_step_it_stopped` (S169 b)
- unittest `BottomLayer.test_a_token_command_and_a_login_that_blip_once_are_retried`, in the same file (R51, R99, S169 c)

### Host state, interruption and repeated requests

Bats tests, in `scripts/tests/turpin-*.bats`.

- `a_pruned_deploy_folder_keeps_only_its_meta_json` (S82)
- `a_misspelt_flag_exits_64_naming_it_and_runs_nothing` (S90)
- `sigint_during_the_gates_changes_nothing_and_says_the_change_is_not_live` (S90)
- `sigint_before_the_pivot_restores_and_says_the_change_is_not_live` (S90)
- `sigint_during_settle_finishes_the_action_and_says_the_change_is_live` (S90)
- `sigint_while_the_host_waits_for_the_lock_changes_nothing` (S90)
- `sigint_during_a_rollback_lets_it_run_to_its_end` (S90)
- `sigint_during_prune_finishes_the_delete_and_starts_no_other` (S90)
- `a_dropped_connection_is_retried_under_the_same_request_id` (S91)
- `a_refused_key_or_host_key_exits_2_naming_the_fix` (S91)
- `a_dropped_allowlist_or_status_call_is_retried_and_merged_once` (S91)
- `a_status_call_that_keeps_failing_exits_75_naming_the_rerun` (S92)
- `a_repeat_after_the_pivot_is_answered_from_the_record` (S93)
- `a_repeat_of_a_rollback_waits_for_the_lock_then_is_answered` (S93)
- `a_repeat_of_a_refused_rollback_gets_the_recorded_refusal` (S93)
- `a_new_request_id_for_the_current_build_runs_as_new` (S93)
- `a_repeat_of_a_refused_deploy_gets_the_recorded_refusal` (S94)
- `a_repeat_of_an_interrupted_first_deploy_runs_again` (S94)
- `a_request_refused_for_the_lock_writes_nothing_to_last_request` (S94)
- `a_repeat_of_a_request_left_running_is_refused_naming_status` (S94)
- `a_new_deploy_after_a_kill_in_preparing_runs` (S94)
- `check_mode_leaves_last_request_alone` (S94)
- `a_failed_restore_refuses_the_next_deploy_naming_rollback` (S95)
- `a_kill_in_step_6_leaves_a_folder_the_next_deploy_numbers_past` (S95)
- `a_failure_in_step_6_removes_its_folder` (S95)
- `rollback_restores_a_deploy_killed_before_or_after_compose_up` (S96)
- `a_rollback_killed_part_way_is_run_again` (S96)
- `rollback_reruns_a_first_deploys_failed_restore` (S96)
- `restore_state_finds_no_complete_snapshot_and_restores_nothing` (S97)
- `rollback_restores_currents_snapshot_never_the_restored_deploys` (S97)
- `save_state_keeps_currents_snapshot_through_six_failed_deploys` (S97)
- `rollback_on_a_bare_host_refuses_naming_the_fallback` (S98)
- `rollback_from_preparing_switches_to_previous_or_refuses_without_one` (S99)
- `a_new_deploy_after_a_rollback_left_part_way_is_refused_naming_rollback` (S100)
- `a_rollback_that_fails_is_run_again_and_blocks_a_deploy_meanwhile` (S101)
- `a_second_rollback_refuses_naming_the_fallback` (S102)
- `rollback_after_a_failed_first_deploy_refuses_naming_the_fallback` (S103)
- `rollback_after_a_failed_restore_runs_the_restore_again_from_current` (S104)
- `a_repeat_of_a_finished_request_whose_prune_failed_is_answered_with_exit_3` (S105)
- `a_repeat_of_a_failed_deploy_or_rollback_gets_the_recorded_result` (S106)
- `a_repeat_of_a_rollback_left_running_is_refused_naming_status` (S107)
- `a_repeat_waiting_for_the_lock_past_the_limit_exits_75` (S108)
- `a_repeat_does_not_wait_for_a_hooks_not_yet_without_wait` (S108)
- `a_request_id_that_is_not_a_version_4_uuid_is_an_unexpected_error` (S109)

- `an_interruption_while_the_host_waits_for_the_lock_stops_at_the_next_wait` (S110)
- `an_interruption_between_hook_retries_stops_at_the_next_look` (S110)
- `a_hook_reading_its_input_gets_end_of_file_at_once` (S110)
- `an_interrupted_request_waiting_for_the_lock_leaves_the_holder_to_finish` (S110)
- `a_rollback_waiting_for_the_lock_stops_and_one_holding_it_runs_to_its_end` (S110)
- `an_interrupted_file_is_removed_on_exit_and_a_stale_one_is_never_read` (S110)
- `a_hook_not_yet_past_the_wait_is_recorded_interrupted_and_its_repeat_runs` (S108)
- `a_rollback_that_runs_a_restore_and_fails_marks_the_restore_incomplete` (S116)
- `a_state_folder_in_the_bash_turpins_layout_is_refused_by_deploy_rollback_status_and_allowlist` (S112)
- `a_host_gate_is_reported_to_the_controllers_run_log_only` (S113)

### Jobs workload and host files per environment (G10)

Bats tests unless marked.

- `a_jobs_image_gone_by_step_9_fails_the_exact_bytes_check_and_restores` (S135)
- `a_local_jobs_deploy_checks_the_image_id_and_label` (S136)
- `a_jobs_first_deploys_restore_neither_brings_down_nor_starts_a_container` (S137)
- `current_env_names_the_current_deploys_images_after_every_deploy_restore_and_rollback` (S138)
- `a_kill_between_current_env_and_the_state_is_ended_by_rollback_rewriting_it` (S139)
- `a_directory_where_current_env_goes_fails_the_pivot_and_the_restore_and_a_rollback_ends_it` (S140)
- `the_host_is_preparing_while_the_pull_and_pre_deploy_run_and_changing_from_step_7` (S141)
- `a_waiting_deploy_changes_nothing_that_runs_while_it_is_preparing` (S141)
- `a_deploy_to_one_environment_leaves_the_others_on_its_host_untouched` (S142)
- `a_deploy_leaves_the_images_another_environments_running_deploy_has_pulled_but_not_yet_recorded` (S142)
- `a_prune_lets_go_of_the_images_of_a_request_that_died` (S142)
- `a_dest_naming_env_is_installed_at_the_environments_own_path` (S143)
- `an_expanded_destination_off_the_allowlist_refuses_until_host_install` (S144)
- `two_environments_on_one_host_may_both_install_host_files_only_where_every_dest_names_env` (S145)
- `an_older_installed_set_without_env_refuses_the_other_environment` (S145)
- `host_install_writes_a_line_for_each_environment_on_the_host_and_keeps_the_others` (S146)
- `turpin_host_compose_refuses_a_jobs_workload_with_exit_1` (S147)
- `status_shows_the_workload_and_a_jobs_environments_images_on_the_host` (S148)
- `a_jobs_deploy_after_a_service_one_stops_nothing_and_a_service_deploy_after_jobs_starts_its_containers` (S149)
- `a_restore_or_rollback_acts_as_the_workload_it_ends_on_and_brings_down_the_service_deploy_it_leaves` (S149)
- `env_create_for_jobs_makes_no_compose_project` (S152)
- `a_rollbacks_restore_state_exit_1_refuses_and_writes_the_state_back` (S157)
- `a_write_back_and_an_outcome_that_both_fail_leave_changing_rollback_2_and_running_and_exit_70_and_a_rerun_tries_again` (S157 case 11)
- `a_rollback_killed_during_restore_state_is_refused_before_the_copy_and_fails_after_it_began` (S157 cases 9, 10)
- `the_run_folder_is_made_by_host_install_and_env_create_and_removed_by_env_destroy` (S159)
- `state_in_the_run_folder_follows_state_json_and_a_lag_is_corrected_by_the_next_request` (S161)
- `an_environment_name_outside_lower_case_letters_digits_and_hyphens_exits_2_for_a_key_and_64_for_an_argument` (S160)
- `a_failed_state_write_before_state_json_at_a_rollbacks_step_1_leaves_the_state_as_found` (S162 case E)
- `a_request_that_writes_no_state_leaves_the_run_folders_state_untouched` (S163)
- `host_install_fills_a_new_run_folder_from_state_json_and_the_current_deploy` (S159)
- `a_process_id_is_live_only_where_its_process_file_exists_and_its_boot_id_and_start_time_match` (S164)
- `only_a_deploy_or_rollback_holding_the_lock_and_running_writes_a_holder_file_and_removes_it_on_exit` (S164)
- `cleanup_removes_the_files_of_each_dead_process_id_so_a_waiters_interrupt_survives` (S164 case f)
- `a_dest_without_env_is_fine_where_the_other_environment_installs_no_host_files` (S145 d)
- `a_failed_restore_of_a_deploy_ends_failed_and_refuses_a_new_deploy_and_a_rollback_failing_at_step_3_resumes_there` (S157 cases 4 and 8)
- `a_first_deploy_failing_at_migrate_shows_the_hooks_changing_and_ends_failed_with_no_previous_deploy` (S141)
- `a_jobs_deploy_leaves_the_containers_alone_whether_or_not_they_were_taken_down` (S149 1 and 2)
- `a_jobs_deploy_over_a_service_current_that_fails_is_restored_to_the_service_by_compose_up` (S149 6)
- `a_jobs_profile_with_a_join_copies_the_files_and_with_none_deploys_too` (S133)
- `a_local_jobs_deploy_whose_image_changes_after_the_pull_is_refused_at_step_9_and_restored` (S136)
- `a_request_whose_process_files_were_removed_by_a_cleanup_that_judged_a_stale_record_dead_writes_them_again` (S164 h)
- `a_rollback_from_a_jobs_current_to_a_service_previous_starts_the_service_containers` (S149 7)
- `a_rollbacks_pivot_and_a_restores_end_write_that_fail_are_exit_3_with_the_state_written` (S162 F G)
- `a_run_folder_write_that_fails_before_state_json_stops_the_request_and_one_after_it_is_an_error_exit_3` (S162)
- `a_waiter_whose_dropped_input_was_recorded_in_a_file_a_cleanup_removed_still_stops_when_it_gets_the_lock` (S164 h)
- `an_absent_or_service_workload_is_a_service_and_jobs_runs_no_compose_and_a_malformed_one_exits_2` (S131)
- `every_hook_of_a_jobs_deploy_and_a_restore_is_given_the_environment_of_a_service_one` (S134)
- `root_ops_enables_the_unit_of_an_expanded_line_and_refuses_another_environments_name` (S146)
- `status_names_what_a_request_that_died_part_way_needs_in_each_state_and_a_live_deploy_nothing_else` (S161)
- `status_with_a_live_deploy_shows_it_running_and_names_nothing_else` (S161)
- `the_acme_suite_with_no_workload_key_and_with_service_leaves_identical_docker_logs_and_state_folders` (S150)
- `three_jobs_deploys_in_a_row_keep_exactly_current_and_previous_images_present` (S132)
- `a_cleanup_leaves_a_dead_process_ids_files_that_are_newer_than_it_and_removes_the_temporary_files_and_marks_it_finds` (S164 i)
- unittest `WorkloadKey`: `test_absent_is_service`, `test_service_and_jobs`, `test_a_value_that_is_neither_names_the_key` (S131)
- unittest `EnvironmentNames`: `test_conforming_names_are_accepted`, `test_the_others_are_refused_naming_the_key`, `test_an_argument_that_does_not_match_is_a_usage_error_naming_it` (S160), `test_an_optional_name_is_checked_only_where_it_is_given` (S165), `test_env_takes_a_name_for_create_and_destroy_and_none_for_list` (S166)
- unittest `NoMutualRemoval`: its six tests (S145)
- unittest `WorkloadReachesTheHost.test_the_host_reads_it` (S151)
- unittest `AProfileEdit.test_an_edit_of_the_workload_alone_ships`, in `scripts/board/tests/test_shipping.py` (S151)
- unittest `OneDefinitionForTheHostAndTheController`: its two tests (S160)

### Which checkout (G11, G14)

unittest `WhichCheckout`, in `scripts/tests/test_turpin_core.py`:

- `test_a_shell_run_acts_on_the_folder_and_ignores_turpin_repo` (S167 a)
- `test_a_passed_on_or_timed_run_acts_on_turpin_repo` (S167 b)
- `test_a_shell_run_outside_a_checkout_refuses_even_with_turpin_repo_set` (S167 c)
- `test_a_passed_on_or_timed_run_outside_a_checkout_says_to_set_turpin_repo` (S167 c)
- `test_the_run_log_records_the_checkout_and_how_it_was_chosen` (S167 e)
- `test_the_run_names_the_application_and_changes_no_standard_output` (S167 d)
- `test_a_shell_run_reads_the_checkouts_profile_and_ignores_turpin_profile` (S170 a)
- `test_a_shell_run_with_turpin_profile_naming_its_own_profile_says_nothing` (S170 b)
- `test_a_passed_on_or_timed_run_reads_the_checkouts_profile_too` (S170 c)

unittest `Env`, in `scripts/tests/test_turpin_install.py`:

- `test_it_gives_the_host_the_checkouts_profile_whatever_the_shell_names` (S170 d)
- `test_it_refuses_a_checkout_with_no_profile_before_calling_the_host` (S170 e)

### The production tag (G13)

unittest `DeployMovesIt`, in `scripts/tests/test_turpin_deployed_tag.py`:

- `test_a_passing_check_moves_it_to_the_deployed_commit_with_the_builds_digests` (S171 a)
- `test_a_settle_that_left_work_does_not_keep_the_tag_from_moving` (S171 c)
- `test_a_ctrl_c_while_moving_it_says_the_deploy_is_live` (S171 d)
- `test_a_ctrl_c_where_the_call_may_have_reached_the_host_says_the_tag_was_not_moved` (S171 e)
- `test_a_ctrl_c_after_the_host_went_live_says_the_tag_was_not_moved` (S171 e)
- `test_a_ctrl_c_while_settling_says_the_tag_was_not_moved` (S171 e)
- `test_a_ctrl_c_during_the_post_deploy_check_says_the_tag_was_not_moved` (S171 e)
- `test_an_application_with_no_hook_has_it_moved_once_the_deploy_is_live` (S172 a)
- `test_a_commit_with_hooks_but_no_post_deploy_has_it_moved_once_the_deploy_is_live` (S172 b)
- `test_a_check_that_fails_or_says_not_yet_leaves_it_and_warns_with_the_commands` (S173)
- `test_a_real_hook_that_says_not_yet_holds_the_tag_back_with_a_warning` (S173 b)
- `test_a_git_that_fails_where_the_check_is_looked_for_holds_the_tag_back` (S173 c)
- `test_a_check_that_did_not_pass_is_logged_as_the_tag_held_back` (S173)
- `test_a_ctrl_c_while_moving_it_keeps_what_settle_left_to_do` (S171 g)
- `test_a_ctrl_c_during_the_look_for_the_commit_says_the_deploy_is_live` (S171 j)
- `test_a_ctrl_c_while_settling_keeps_what_the_host_left_to_do` (S171 i)
- `test_a_ctrl_c_during_the_check_keeps_what_the_host_left_to_do` (S171 i)
- `test_an_os_error_from_the_move_is_a_warning_and_the_deploy_stands` (S175 h)
- `test_a_push_that_fails_is_a_warning_and_the_deploy_stands` (S174)
- `test_a_deploy_with_no_version_has_a_message_without_a_version_line` (S177)
- `test_check_asks_for_nothing` (S179)
- `test_a_non_production_deploy_asks_for_nothing` (S180)
- `test_a_ctrl_c_in_a_non_production_deploy_says_nothing_of_the_tag` (S180)
- `test_a_ctrl_c_then_an_ssh_blip_is_retried_under_the_same_request_id_and_ends_as_a_deploy_does` (S171 p)
- `test_a_production_deploy_whose_retries_run_out_keeps_exit_75_and_says_the_tag_was_not_moved` (S171 q)
- `test_a_ctrl_c_then_an_ssh_error_that_is_not_retried_keeps_exit_70_and_says_the_tag_was_not_moved` (S171 r)
- `test_a_non_production_deploy_whose_retries_run_out_says_nothing_of_the_tag` (S171 s)
- `test_a_production_deploy_whose_host_call_fails_with_the_hosts_own_result_says_nothing_of_the_tag` (S171 t)
- `test_a_ctrl_c_under_check_says_nothing_of_the_tag` (S171 f)
- `test_a_blip_then_the_hosts_interruption_on_the_repeat_is_not_a_change_that_is_not_live` (S171 u)
- `test_a_blip_then_a_refusal_on_the_repeat_keeps_the_refusal_and_says_the_tag_was_not_moved` (S171 v)
- `test_a_non_production_blip_then_the_hosts_interruption_on_the_repeat_says_nothing_of_the_tag` (S171 w)
- `test_a_non_production_blip_then_a_refusal_on_the_repeat_says_nothing_of_the_tag` (S171 w)
- `test_a_production_check_whose_three_attempts_end_in_blips_says_nothing_of_the_tag` (S171 x)
- `test_a_ctrl_c_whose_host_call_then_ends_in_the_hosts_own_error_gives_that_error_and_nothing_of_the_tag` (S171 y)
- `test_a_ctrl_c_in_the_wait_between_attempts_says_the_call_may_have_reached_the_host_and_moves_no_tag` (S171 z)
- `test_a_repeat_that_ends_in_the_hosts_own_error_gets_the_earlier_attempt_note_and_the_tag_note` (S171 aa)

unittest `AfterTheHost` and `PostDeployCheck`, in `scripts/tests/test_turpin_deploy.py`:

- `AfterTheHost.test_check_runs_the_gates_and_stops_before_anything_changes` (S179)
- `PostDeployCheck.test_a_hook_that_exits_non_zero_is_a_warning_naming_the_exit_and_the_deploy_standing` (S173 a)
- `PostDeployCheck.test_a_hook_that_says_not_yet_is_a_warning_naming_exit_75` (S173 b)

unittest `MovingTheTag`, in `scripts/tests/test_turpin_deployed_tag.py`, in a real repository with a bare `origin`:

- `test_the_first_move_makes_an_annotated_tag_on_origin_at_the_commit_with_the_message_form` (S171 a)
- `test_a_later_move_takes_the_tag_to_the_new_commit_and_the_new_message` (S171 b)
- `test_a_ctrl_c_after_the_push_reached_origin_leaves_the_new_local_tag` (S171 d i)
- `test_a_ctrl_c_before_the_push_reached_origin_puts_the_local_tag_back` (S171 d ii)
- `test_a_ctrl_c_while_the_local_tag_is_made_leaves_the_local_tag_as_it_was` (S171 d iii)
- `test_a_check_that_did_not_pass_moves_nothing_and_gives_the_commands` (S173)
- `test_a_push_that_fails_is_a_warning_with_the_commands_and_the_tag_is_where_it_was` (S175 a)
- `test_a_first_push_that_fails_leaves_no_local_tag` (S175 b)
- `test_the_commands_the_warning_gives_make_the_tag_as_the_tool_does` (S175 c)
- `test_a_git_that_cannot_make_the_tag_is_a_warning_not_an_error` (S175 e)
- `test_a_ctrl_c_where_the_local_tag_cannot_be_put_back_says_so_and_stays_a_ctrl_c` (S171 h)
- `test_a_tag_made_but_not_read_back_is_put_back` (S175 i)
- `test_a_ctrl_c_in_the_push_and_a_second_while_origin_is_asked_puts_the_local_tag_back` (S171 o)
- `test_an_os_error_whose_local_tag_cannot_be_put_back_says_so_in_the_warning` (S175 m)
- `test_a_tag_made_but_not_read_back_whose_put_back_fails_says_so_in_the_warning` (S175 n)
- `test_a_failed_push_whose_local_tag_cannot_be_put_back_says_so_and_keeps_the_pushs_error` (S175 k)
- `test_a_ctrl_c_held_during_the_look_for_the_commit_is_raised_after_the_call` (S171 j)
- `test_a_ctrl_c_during_the_look_for_the_commit_says_what_to_do` (S171 j)
- `test_a_ctrl_c_while_origin_is_asked_after_a_failed_push_is_a_ctrl_c` (S171 k)
- `test_a_ctrl_c_during_the_put_back_after_a_failed_push_says_the_local_tag_was_not_put_back` (S171 l)
- `test_a_first_move_interrupted_before_the_tag_is_made_leaves_no_tag` (S171 m)
- `test_a_second_ctrl_c_lost_in_the_put_back_is_reported_as_not_put_back` (S171 n)
- `test_a_first_moves_failed_push_whose_tag_cannot_be_deleted_says_so` (S175 l)
- `test_a_commit_that_is_not_in_this_checkout_is_a_warning_naming_the_fetch` (S175 j)
- `test_a_push_that_fails_but_landed_is_a_move_done` (S175 g)
- `test_a_push_that_fails_says_what_origin_holds` (S175 g)
- `test_a_rollback_says_so_in_the_message` (S176 a)
- `test_an_application_with_no_version_has_a_message_without_a_version_line` (S177)
- `test_no_other_tag_is_moved_or_deleted_and_only_this_one_is_pushed` (S178)
- `test_the_tag_is_not_a_release_tag_to_any_reader_of_the_prefixes` (S178)
- `test_a_push_does_not_follow_other_tags_even_where_git_is_set_to` (S181)
- `test_another_clone_holding_the_old_tag_takes_the_moved_one_by_fetch_tags` (S182 a to c)
- `test_fetch_tags_where_origin_has_no_production_tag_is_quiet` (S182 d)

unittest `RollbackMovesIt`, in the same file:

- `test_it_moves_the_tag_to_the_commit_the_host_runs_with_a_rollback_message` (S176 a)
- `test_a_rollback_with_errors_still_moves_it_and_keeps_exit_3` (S176 b)
- `test_a_rollback_interrupted_after_it_began_says_the_tag_was_not_moved_and_gives_the_commands` (S176 c)
- `test_a_rollback_interrupted_after_it_began_and_ending_with_errors_keeps_the_error_and_exit_3` (S176 c)
- `test_a_rollback_interrupted_after_it_began_and_failing_keeps_the_failure_and_the_text` (S176 c)
- `test_a_rollback_the_host_refuses_after_a_ctrl_c_past_the_lock_keeps_the_refusal_and_says_nothing_of_the_tag` (S176 c)
- `test_a_ctrl_c_then_an_ssh_blip_is_retried_and_does_not_claim_the_interruption_came_after_it_began` (S176 i)
- `test_a_ctrl_c_then_an_ssh_error_that_is_not_retried_does_not_claim_the_interruption_came_after_it_began` (S176 j)
- `test_a_production_rollback_whose_retries_run_out_keeps_exit_75_and_says_the_tag_was_not_moved` (S176 k)
- `test_a_ctrl_c_then_an_ssh_error_that_is_not_retried_keeps_exit_70_and_says_the_tag_was_not_moved` (S176 l)
- `test_a_non_production_rollback_whose_retries_run_out_says_nothing_of_the_tag` (S176 m)
- `test_a_host_that_fails_after_a_ctrl_c_with_no_result_is_not_marked_as_after_the_interruption` (S176 n)
- `test_a_host_that_refuses_before_it_holds_the_lock_after_a_ctrl_c_does_not_claim_the_rollback_began` (S176 o)
- `test_a_255_on_a_controller_run_environment_after_a_ctrl_c_is_the_hosts_failure_and_says_the_interruption_came_after_the_rollback_began` (S176 p)
- `test_a_ctrl_c_while_the_hosts_state_is_read_through_the_call_moves_no_tag` (S176 d)
- `test_a_blip_then_the_hosts_interruption_on_the_repeat_is_not_nothing_changed` (S176 q)
- `test_a_blip_then_a_refusal_on_the_repeat_keeps_the_refusal_and_says_the_tag_was_not_moved` (S176 r)
- `test_a_non_production_blip_then_the_hosts_interruption_on_the_repeat_says_nothing_of_the_tag` (S176 s)
- `test_a_non_production_blip_then_a_refusal_on_the_repeat_says_nothing_of_the_tag` (S176 s)
- `test_a_state_read_whose_first_attempt_ends_in_a_blip_and_its_repeat_in_a_refusal_has_no_earlier_attempt_note` (S176 t)
- `test_a_repeat_that_ends_in_a_refusal_after_a_ctrl_c_past_the_lock_keeps_after_interruption` (S176 u)
- `test_a_production_blip_then_a_refusal_after_a_ctrl_c_past_the_lock_gives_the_tag_note_alone` (S176 v)
- `test_a_non_production_blip_then_a_refusal_after_a_ctrl_c_past_the_lock_says_it_came_after_it_began` (S176 w)
- `test_a_ctrl_c_in_the_wait_between_attempts_says_the_call_may_have_reached_the_host_and_moves_no_tag` (S176 x)
- `test_a_repeat_that_ends_in_the_hosts_own_error_gets_the_earlier_attempt_note_and_the_tag_note` (S176 y)
- `test_a_ctrl_c_where_the_call_may_have_reached_the_host_says_the_tag_was_not_moved` (S176 e)
- `test_a_host_state_that_cannot_be_read_is_a_warning_and_the_rollback_stands` (S175 d)
- `test_a_host_with_no_current_deploy_is_a_warning_with_the_commands` (S175 f)
- `test_a_ctrl_c_while_the_tag_is_moved_says_the_rollback_is_done_and_gives_the_commands` (S176 f)
- `test_a_ctrl_c_during_the_look_for_the_commit_says_the_rollback_is_done` (S176 f)
- `test_a_refused_rollback_leaves_the_tag_and_reads_no_state` (S176 g)
- `test_a_rollback_whose_restore_failed_leaves_the_tag_and_reads_no_state` (S176 h)
- `test_a_non_production_rollback_reads_nothing_and_moves_nothing` (S180)
- `test_a_ctrl_c_in_a_non_production_rollback_says_nothing_of_the_tag` (S180)

unittest `HooksPresent`, in the same file, in a real repository:

- `test_it_tells_no_hooks_and_no_commit_from_hooks_and_from_a_git_failure` (S173 c)

unittest `PrefixesAndPin`, in the same file:

- `test_a_release_or_history_prefix_the_tag_begins_with_is_refused_by_the_profile` (S183)
- `test_an_empty_prefix_is_refused_since_it_lists_every_tag_the_production_tag_too` (S183)
- `test_the_board_models_reader_refuses_the_same_prefixes_and_holds_the_same_tag_name` (S183)
- `test_the_board_models_history_prefixes_are_refused_and_accepted_the_same_way` (S183)
- `test_the_prefixes_of_the_applications_are_accepted` (S183)
- `test_a_checkout_detached_at_the_production_tag_is_not_kept_on_purpose_but_one_at_a_release_is` (S184)
- `test_the_pins_pattern_matches_the_production_tag` (S184)

### A build's source (G15)

unittest `BuildSource`, in `scripts/tests/test_turpin_deploy.py`:

- `test_a_branch_tip_names_the_branch_and_its_work_packages` (S185 a)
- `test_a_commit_below_a_tip_names_the_branch_holding_it` (S185 b)
- `test_a_commit_on_main_names_main_alone_and_no_work_package` (S185 c)
- `test_a_commit_at_two_tips_names_both_branches` (S185 d)
- `test_an_unpushed_commit_names_the_local_branch` (S185 e)
- `test_a_failed_fetch_is_logged_and_the_local_view_is_used` (S185 f)
- `test_a_checkout_with_no_origin_main_names_no_work_package` (S185 g)
- `test_a_tip_comes_before_the_branches_holding_it` (S185 h)

unittest `Interruption`, in `scripts/tests/test_turpin_deploy.py`:

- `test_an_interruption_while_the_source_is_worked_out_changes_nothing_and_names_the_rerun` (S185 i)

unittest `DeployRequest`, in `scripts/tests/test_turpin_deploy.py`:

- `test_the_source_is_sent_and_worked_out_once_however_often_the_request_is_repeated` (S185)

unittest `ListSource`, in `scripts/tests/test_turpin_deploy.py`:

- `test_a_non_release_line_names_the_branch_and_work_package` (S187 a)
- `test_several_branches_and_work_packages_read_as_plurals` (S187 b)
- `test_an_empty_or_absent_source_adds_nothing` (S187 c, d)
- `test_list_env_ends_with_the_environments_line` (S187 e)
- `test_a_malformed_source_is_an_unexpected_error` (S187 f)

bats, in `turpin-deploy.bats`:

- `a deploy keeps its source and status shows it, through a rollback` (S186)

### Valid releases (G16)

unittest, in `scripts/tests/test_turpin_validity.py`:

- `Scenarios` (S188, S189, S190 a and f)
- `EndingARelease` (S190 b to e and g to k; S191 a; S192 a to c and e)
- `TheGate` (S191 b to g)
- `DeployRecords` (S191 h; S192 a, e and f)
- `ReadBeforeTheRollback` (S192 d)
- `RollbackNotes` (S192 g)
- `Withdraw` (S193)

unittest, in `scripts/tests/test_turpin_release.py`:

- `test_a_release_without_an_earlier_emergency_is_refused_until_it_is_merged_back` (S194)
- `test_a_release_with_two_tags_is_contained_where_either_is` (S194)
- `test_a_release_need_not_contain_a_withdrawn_one` (S194)
- `test_a_release_contains_the_one_production_runs_though_it_is_withdrawn` (S194)
- `test_the_release_production_runs_is_judged_by_the_commit_it_runs` (S194)
- `test_an_emergency_may_leave_out_a_release_production_does_not_run` (S194)
- `test_tags_that_cannot_be_fetched_are_said_and_do_not_stop_it` (S194)

bats, in `turpin-production.bats`:

- `a_rollback_withdraws_the_release_and_a_deploy_of_it_is_refused` (S195)
- `a_production_deploy_that_lacks_what_runs_is_refused_unless_it_says_downgrade` (S195)
- `withdraw_records_a_release_to_be_replaced` (S195)

### The plan, the commits and the files (G17, G18)

unittest, in `scripts/board/tests/`:

- `test_release_gate.py`: `Agreement` (S198), `TheRange` and `AnEarlierReleaseInTheRange` (S199), `WhichPlan` (S197), `ThePreFlight` (S200)
- `test_milestone.py`: `HowAPlanReads` and `WhatCountsAsAMention` (S198, S200)
- `test_release_steps.py`: `ThePlannedReleases` (S196)
- `test_refs.py`: `TheLanding` (S200)

unittest, in `scripts/tests/test_turpin_release.py`:

- `test_the_plan_named_is_asked_for_and_the_one_made_is_recorded_and_given_to_the_hook` (S197)
- `test_the_valid_releases_the_commit_contains_are_named_and_a_withdrawn_one_is_not` (S199)
- `test_a_release_with_no_plan_names_no_milestone` (S197)

### Errors, results and the pivot

- `each_error_type_stops_the_run_with_its_own_exit`
- `a_settle_failure_after_a_live_deploy_exits_3_and_names_the_rerun`
- `a_smoke_failure_after_the_switch_still_restores`
- `a_release_failure_after_the_tag_carries_on_and_exits_3`
- `one_failed_delete_in_prune_leaves_the_others_removed_and_exits_3`
- `a_registry_error_nests_its_oracle_cause_in_the_result`
- `a_refused_value_is_listed_in_violations`
- `no_tool_text_or_identifier_reaches_a_message`
- `host_status_json_is_one_result_object`
- `a_board_or_git_read_that_cannot_be_made_exits_75_or_2_never_refused_or_empty` (S114)
- `an_unexpected_exception_in_a_read_exits_70` (S114)
- `a_gh_read_runs_in_its_own_process_group_and_finishes_when_turpin_is_interrupted` (S115)

### [REH]

- `rehearsal_pulls_by_instance_principal_and_cannot_read_releases`
- `rehearsal_smoke_failure_restores_the_database`
- `rehearsal_backup_timer_installed_and_enabled`
- `deploy_waits_for_the_backup_lock`
- `recorded_step_survives_a_reboot`
- `first_turpin_deploy_takes_off_level_and_deploy_sh_can_return`
- `tle_real_hooks_key_snapshots_to_the_deploy_and_restore_nothing_without_a_complete_one` (S97's real half, owned by delphside/tile-lite-elite#555)
- `a_jobs_deploy_checks_a_multi_arch_image_by_its_index_digest_on_real_docker` (S153, Dark Portal's VM)
- `systemd_runs_the_environments_instance_unit_over_the_template` (S154, Dark Portal's VM)
- `environments_sharing_a_vm_keep_their_current_images_through_each_others_prunes` (S155, Dark Portal's VM)
- `any_user_reads_current_env_and_state_and_only_root_reads_state_json` (S156, Dark Portal's VM)
- `a_read_only_mount_of_the_run_folder_sees_changing_after_a_rename` (S158, Dark Portal's VM)

## 10. Gaps

**Status, 2026-11-15.** The design was revised after this list was drawn up, and the scenarios now assert its wording. Closed in the design, and by these scenarios:

- The design's answers to the build questions: the host-side interruption by
  S110, the old layout by S112, the build's labels by S111, a gate on a host in
  the controller's run log by S113, and the board read by S114 and S115; and the
  request's own result after a repeat, by S105 and S109.
- #185's material: the interruption of §6 by S90; the keyed snapshots of §8 by
  S97, whose real half is X24; the host's state table by part 4's two matrices
  (R9, R57, S98 to S104); and *The last request* by R58 and its matrix (S93,
  S94, S105 to S109).

- X1 by S30 (a carried work package of another route is in the fixture) and the settle test `settle_advances_a_carried_work_package_of_any_route`.
- X3 by S20: "on `main`" stands, and docs/1.2 §1.0 is corrected (design §5).
- X4 by S20 and S50: an emergency descends from the release production runs, not the newest tag.
- X5 by S57 and the C11 × C12 matrix cell: `restore-state`, state `failed, no previous deploy`, exit by the error's type, naming the fallback.
- X6 by S12 and S53: `[release].overridable` names the gates, and `milestone` is the tool's own.
- X7 by S54: the 60-minute limit is tested at `--wait=1`; the default of 60 is asserted only by review.
- X8 by S29: `--unrecorded` takes a full SHA, and a copy already present is a no-op where the digests match. Not yet covered: another digest refuses (no test reaches it).
- X9 by S26: a different record refuses (exit 1), and all steps done exits 0. The gate count (X9b) stays untestable from outside.
- X10 by S55 and S56.
- X11 by S43, which asserts the `created` label, the build's start time
  (design §6).
- X12 by S58 and X13 by S59.
- X17 (the next deploy after a failed first deploy proceeds) by S57, and X18 (`--wait` at its limit stops, exit 75, naming what it waited for) by S54.
- X16 no longer applies: #117's body now has a decisions list.
- G10's questions, closed on 2026-12-04 by the design's answers and S131 to S160:
  - X25 (what a restore or rollback does across a workload change) by S149 cases 4 to 7: it acts as the workload of the deploy it ends on, and brings down the `service` deploy it leaves;
  - X26 (whether `turpin-host compose` serves a `jobs` workload) by S147: it refuses with exit 1, and containers a forgotten `down` left are brought down by hand;
  - X27 (which `{env}` are expanded, and what a name may hold) by S143 and S160: every `{env}` in a `dest` is replaced, the `src` is read literally and every environment name matches `^[a-z0-9][a-z0-9-]*$`;
  - X28 (which set the no-mutual-removal gate judges) by S145 case (e): the deploying payload and every other environment's installed set;
  - X29 (whether the `state` field is a supported interface) by S141, S158 and S159: `state`, in the run folder, begins as R92 lists and equals `state.json`'s;
  - X30 (a failed write of `current.env` at the pivot) by S140: a failure before the pivot, so a restore;
  - X31 (`TURPIN_COMPOSE` for `jobs`) by S134: it is unset;
  - X32 (a missing image in `status`) by S148: reported as a difference;
  - X33 (a `jobs` profile with no `join` and no `project`) by S133: accepted;
  - X35 (what says a deploy finished) by S139: the state, not the file's presence;
  - X34 was never assigned.

Still open, each a question for the owner:

| gap | what it would take to close it | why it is acceptable for now |
| --- | --- | --- |
| X2 † Production's level, and the release production runs, are read from production's host state over ssh; `turpin release` alone reads its `/health` where it has no `turpin` state. | Closed: the owner decided on 2026-10-29 that the read is a scripted check, named in each application's CLAUDE.md. | S17, S20, S39, S48, S49 and S50 (R15 and R17) stand as written. |
| X9b A command "ending with a gate unrun refuses" cannot be provoked from outside, and §6 gives no per-command gate list beyond §9. | A test hook or a documented gate list. | The run log is asserted against §9 (O23). The self-check is reviewed, not tested. |
| X9c `state.json` is replaced whole by rename, so a kill leaves the old record or the new one (design §11). | A way to kill the host between the write and the rename, or inside the rename. | The test is not provokable from outside. Reviewed, not tested; S13, S94 and S96 show a whole record after a kill. |
| X14 The `oci-api-key` adapter (Dark Portal's copier) is exercised by no Tile Lite Elite test. | Dark Portal's adoption, delphside/dark-portal#15 *#11 WP B Del 2 of 3: Build, release and deploy tooling*, carries the test: the key missing, then present, with the refusal shown before the success. | Dark Portal is out of scope here. |
| X15 The production-role gates are shown on a real host only by the owner's `--check` runs and 0.10.2's first production deploy (part 8), not before the merge. The real-host statement is: `turpin deploy production <raw SHA> --check` and `turpin deploy production <unrecorded version> --check` both refuse, naming the gate, and change nothing. It matches the post-deployment box of delphside/tile-lite-elite#555. | #555's test-approach box is changed to point at the CI tests and the post-deployment check. | Accepted at the test manager's sign-off on #117, 2026-10-28: production reads and deploys are the owner's, and the rehearsal identity cannot read releases. |
| X36 Rename atomicity of the run folder's files, and the order of `state`'s write against `state.json`'s, cannot be provoked from outside, as X9c. | A way to kill the host between the two writes. | S138 and S159 check the inode and that no temporary file is left; S139 plants the windows in each order; S162 fails the write. Reviewed, not tested. |
| X37 The jobs' lock rule, `pre-deploy`'s test of that lock, `restore-state` taking it, the timer script's or job's check of `state`, a job's comparison of its image with `current.env` and the probe's exemption from the check belong to the application. | Dark Portal's test approach, delphside/dark-portal#15 *#11 WP B Del 2 of 3: Build, release and deploy tooling*. | Out of Turpin's scope. |
| X38 S153 to S156 and S158 need Dark Portal's VM, so they run when Dark Portal's pin moves (delphside/dark-portal#15 *#11 WP B Del 2 of 3: Build, release and deploy tooling*), after delivery 2 has merged to `main`, not before the merge as docs/1.9 asks. | Run S153 to S156 and S158 before Dark Portal merges, and say so in its test approach. | Delivery 2 changes no running application until the pin moves. |

Accepted gaps, closed by the rehearsal run rather than by CI (part 8). The
stubs stand in for the real tools; what a stub cannot show, the rehearsal run
on the real stack does.

| gap | what would close it | why it is acceptable |
| --- | --- | --- |
| X19 The CI world is stubs, not `registry:2` and Docker-in-Docker: `skopeo`, `oci`, `docker`, `ssh`, `gh`, `curl`, `sudo`, `systemctl`, `useradd` and `userdel` are PATH stubs over folders, and the "machines" are folders. | A rehearsal run of the real tool against a real registry and host. | The rehearsal run (part 8) covers what a stub cannot show. |
| X20 S5 (multi-arch: a real `buildx` build and the index digest kept by the copy) is stubbed only through `STUB_ARCH`, which salts the digest. | The same rehearsal run: a multi-arch build, copy and pull on the real stack. | The copy is `skopeo copy --all --preserve-digests`, whose behaviour the stub cannot vouch for. |
| X21 S36 (a slow pull) is a delayed-pull stub, not a throttling proxy. | The rehearsal run's measured pull on a real host (`pull_timeout`). | The timeout path is exercised; the number is measured on the host. |
| X22 S40 (each component's registry credential writes only its own repositories) uses the stub's `STUB_WRITE_ONLY`, not a registry's access control; the stub also records which machine each registry write ran on (`where.log`), so a copy made on the wrong machine fails the test. | The rehearsal run, with the real credentials of the builder, the copier and the hosts. | The tool's part (which machine, which login) is asserted; the registry's enforcement is not the tool's. |
| X23 S65 to S70 (each component's login is its own, the controller cannot remove) rest on the stub registry reading a role from the auth file a `skopeo` call names and from the stub machine's `docker` login, not on a registry's policy or the real tools' handling of `REGISTRY_AUTH_FILE`, `~/.docker` contexts, `buildx` builders and credential stores. | The rehearsal run, with the laptop's real `docker` and `skopeo` and the real users and groups: `turpin login` for each component, then a build (with a `docker-container` builder named `turpin`, per design §5, the default builder unchanged), a release and a `prune`; the laptop's `docker context ls` unchanged. | The tool's part (which file, which machine, `DOCKER_CONFIG` untouched) is asserted; the registry's enforcement is not the tool's. |
| X24 S97's first two cases on Tile Lite Elite's real hooks and database: the snapshot keyed to `TURPIN_DEPLOY`, marked complete, `TURPIN_CURRENT`'s kept, nothing restored without a complete one. CI's S97 uses stub hooks that do what the contract says. | The test owned by delphside/tile-lite-elite#555, run on rehearsal with its keyed hooks. | The contract's wording is tested in CI against stubs; whether the real hooks keep it is shown only where they run (part 8). |

Derived by a fresh `test-designer` agent that read no implementation (docs/1.9).
