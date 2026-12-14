<!-- markdownlint-disable-file MD041 -->
# Post-deployment review: API errors to the scheme

Work package: `delphside/tile-lite-elite#606` *#402 WP A: API errors to the
scheme* · delivery: `0.11.0` · reviewed: 2026-12-14

## 1. Was the intended scope delivered?

Checked against the work package's post-deployment table, answered on
2026-12-12 from reads of production after Turpin deploy #2.

| In scope | Delivered | Note |
| --- | --- | --- |
| R1, R7 errors as Problem Details, with a correlation id | Yes | An unauthenticated `GET /games` answered 401, `application/problem+json`, `SIGN_IN_REQUIRED`, with an `x-request-id` |
| R2 the detail names the next step | Yes | "Sign in to see your games" |
| R6 the reasons table matches the code | Yes | 4.4.3's *Reasons* table lists `SIGN_IN_REQUIRED` (401), and `check-api-errors.py` holds the two together in CI |
| R8 a refusal keeps the session | Not yet checked | The owner's check on production is open |
| R9 the admin tool's exit codes | Not yet checked | The owner's check on production is open |

**Anything deferred**: nothing from the scope. WP B (counters) shipped in the
same release; WP C (alarms on the server's symptoms) is at Q1.

## 2. What happened that was not planned for?

- The change waited 18 days between its merge (2026-11-24) and production
  (2026-12-12). The release was held for the error scheme's second package and
  the host metrics, as the owner scoped it on 2026-11-24.
- The merge needed a force-push: the branch was squashed into one commit on
  `main`, with the owner's written approval, and the generated doc map was
  regenerated. The code matched the tested commit, `cf12413`.
- R8 and R9 were written as the owner's checks but in a form the board does not
  read as an owner ask (`**owner:**` at the start of the check, the last cell
  empty), so they sat as "waiting on the owner" with nothing listing them.
- Easier than planned: the rehearsal tests needed no rerun after the merge, as
  the release's regression run at `72d5ffc` covered the API and passed.

## 3. Why — what was the cause?

- The hold was a scoping choice, *proven and unshipped* as the programme
  intends, not a delay.
- The two owner rows were written before docs/1.2 §2.24 set the form the board
  reads, and nothing checks an owner row's form.

## 4. What happens next?

| Finding | Pre-approved change, requirement or project | Or why no change |
| --- | --- | --- |
| R8 and R9 were invisible to the board | Pre-approved: the two rows rewritten as `**owner:**` checks on 2026-12-14, so the daily sweep lists them | |
| Nothing checks an owner row's form | | A first occurrence; left to the weekly review, as 1.11 says |

## 5. Areas to consider

- **The milestone**: settled with 0.11.0 as shipped; nothing in it had not
  shipped.
- **Testing**: the 62 conditions came from docs/1.10 and the design through
  the `test-designer` agent, not from the code; nothing was deferred.
- **The deploy itself**: no gate was skipped and no rollback needed. The API
  version moved to 2.17 with this package and to 2.18 with WP B.
- **Environments**: rehearsal ran the same digests production got.
- **Data**: nothing irreversible.

## 6. Lessons learnt

A check that needs the owner must be written in the form the board reads, or it
waits on nobody: R8 and R9 were the owner's from the start and nothing listed
them. A package that shares a release with others can rely on the release's
regression run for what its own rehearsal tests already covered.
