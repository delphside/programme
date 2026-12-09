<!-- markdownlint-disable-file MD041 -->
# Post-deployment review: deploy tooling builds once and promotes

Work package: `delphside/tile-lite-elite#555` *#545 WP B Del 3 of 4: deploy
tooling builds once and promotes* · delivery: `2026.11.18-1`, the merge of
`delphside/tile-lite-elite#622` *Tile Lite Elite on Turpin: build once,
promote* · reviewed: 2026-11-20, before 0.10.2's production deploy, and
completed 2026-12-09 from that deploy

## 1. Was the intended scope delivered?

Checked against the work package's post-deployment table. 0.10.2 went to
production on 2026-11-23 as Turpin deploy #1.

| In scope | Delivered | Note |
| --- | --- | --- |
| R3 the release step | Yes, with one step by hand | `turpin release` made 0.10.2's record and the tag `v0.10.2` (commit `64179e7`, both digests). The `main` bump failed (Turpin gap T17), and the owner made it by hand (`86f16357`) |
| R4 production deploys a recorded version by digest | Yes | Production's deploy record reads `deploy 1 commit 64179e793de0 version 0.10.2 record 0.10.2 smoke passed`, and it runs the record's two digests |
| R5 checks against the build, not `main` | Yes | The regression ran on rehearsal at `64179e7` (deploy #12: 56 passed, 0 failed, 12 skipped); after the production deploy, `verify.sh` reported rehearsal and production each running its record |
| R6 emergencies from the last tag, through rehearsal | Built; not yet used | No emergency has been shipped since. The emergency-gates rehearsal test, moved to after 0.10.2's production deploy, is still owed |
| R8, `verify.sh`'s half | Yes | After the deploy, its `deploys` check found all ten host files equal to the release's |
| R9 the milestone check informs | Built, not exercised | The milestone gate was set aside at the release (T16), so no issue was asked about and the record has no `carries.confirmed` |
| R10 no retired milestone names | Yes | `turpin release --check` ran the mentioned-issue report (Turpin gap T14), naming one Docs and Programme Tooling commit as expected |

**Anything deferred**: the emergency-gates test, and the two production
refusals checked with `--check`. Both are reads that need rehearsal or
production, so the local session runs them. Nothing was dropped.

## 2. What happened that was not planned for?

- Four Turpin gaps showed up only in the first real release, all logged on
  `delphside/programme#117` *Generic build, release and deploy tool*:
  - T16: the milestone gate refused packages that commits only mention;
  - T17: the bump commit was refused in a worktree without the programme
    submodule;
  - T18: the release check needs every issue field readable, and the owner's
    token cannot read `Turn`;
  - T19: a resumed release refused at `ci-passed`, on the tag's own CI run.
- A rollback hook found that a rollback's images were not exported. Tile Lite
  Elite worked around it in its hook, so 0.10.2 was not blocked.
- Easier than feared: the first rehearsal deploy by digest, the regression run
  and the record went through in one evening; the production deploy five days
  later passed every check that evening.
- The two owed reads waited 16 days. Neither had an owner who could reach the
  environment: the cloud threads cannot, and the box for the refusals was
  labelled for the owner before production reads became Claude's on
  2026-11-18.

## 3. Why — what was the cause?

- Turpin's own tests run against stub hooks and a local registry, and against
  a set of commit messages chosen for the tests. They could not show how real
  commit history (subjects that mention issues, a bump commit after a
  release), a real hook shim or a real token behaves. The first customer is
  where those meet, which is why a mechanism ships with its first customer.
- The bump step's worktree is a fresh checkout, which skips what the main
  checkout's setup does (submodules, hooks).
- A check that needs a host the writer cannot reach waits for whoever can, and
  nothing named that session on the box.

## 4. What happens next?

| Finding | Pre-approved change, requirement or project | Or why no change |
| --- | --- | --- |
| T16 to T19 | `delphside/programme#117`, where these gaps are part of the work | |
| The rollback hook's missing images | `delphside/programme#117`: export them, or document it in Turpin's §8 | |
| The emergency-gates test and the production refusals | | The local session runs them; a note on `delphside/tile-lite-elite#643` *Notes for the local session* asks it |

## 5. Areas to consider

- **The milestone**: 0.10.2's milestone was right.
  `delphside/tile-lite-elite#519` and `delphside/tile-lite-elite#546` were
  named by commits but not shipped, and the gate was set aside for them (T16)
  rather than putting them in the milestone.
- **Testing**: two boxes moved to after the production deploy, each saying
  why. Neither was marked deferred and then released.
- **Tooling**: two steps were finished by hand (the bump, and the resume after
  the tag). Each is a gap on `delphside/programme#117`, not a silent failure.

## 6. Lessons learnt

A mechanism's first real customer finds what stub tests cannot (real commit
history, a fresh worktree, a real token), so its first release needs time for
steps finished by hand, each logged where the mechanism is owned. A check that
needs a host its writer cannot reach should name, on its box, the session that
can.
