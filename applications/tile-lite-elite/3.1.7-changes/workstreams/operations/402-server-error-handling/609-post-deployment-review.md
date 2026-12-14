<!-- markdownlint-disable-file MD041 -->
# Post-deployment review: symptom counters

Work package: `delphside/tile-lite-elite#609` *#402 WP B: symptom counters* ·
delivery: `0.11.0` · reviewed: 2026-12-14

## 1. Was the intended scope delivered?

Checked against the work package's post-deployment table, answered on
2026-12-12 from `sa metrics` on production after Turpin deploy #2.

| In scope | Delivered | Note |
| --- | --- | --- |
| R3 the server counts its symptoms on a loopback endpoint | Yes | `started_at` matched the container's start; `client_error` rose from 3 to 5 across two unauthenticated requests |
| R6 (counting) each reason is counted where 4.4.3 says | Yes | `check-api-errors.py` exits 0 at `v0.11.0`; `SIGN_IN_REQUIRED` was counted in `client_error`, as 4.4.3 says |

**Anything deferred**: nothing. The alarms that read these counters are WP C,
`delphside/tile-lite-elite#610`, at Q1.

## 2. What happened that was not planned for?

- The test manager's first look at the test approach (2026-11-24) asked for the
  rehearsal tests to run at the branch tip rather than on the release build.
  The design was changed the same day and approved.
- The rehearsal runbook had two errors found while running it: a `POST /games`
  with no body is refused 415 before sign-in is checked, so it counted as a
  business error, and a `jq` filter needed brackets. Both were fixed in the
  runbook during the run; the counts matched what the server answered.
- Easier than planned: every production check passed first time, on two
  requests and two reads.

## 3. Why — what was the cause?

- The design placed the rehearsal tests where the release model used to put
  them; the programme had since moved to *proven and unshipped*, which tests at
  the branch tip before the merge.
- The runbook's requests were written from the design, not run once before the
  test, so the order of axum's extractors surprised it.

## 4. What happens next?

| Finding | Pre-approved change, requirement or project | Or why no change |
| --- | --- | --- |
| The runbook's requests were wrong | | Fixed in the run; the runbook was a one-off, kept in the project's files |
| Deliveries step 5 (the release) was unticked | Pre-approved: ticked on 2026-12-14 from the delivery log's 0.11.0 row | |

## 5. Areas to consider

- **The milestone**: settled with 0.11.0 as shipped.
- **Testing**: the tests derived from the design's rules; T15 to T19 ran on
  rehearsal at the branch tip, `d31cc4d`, before the merge.
- **The deploy itself**: no gate skipped, no rollback.
- **Environments**: rehearsal held what production got.
- **Data**: nothing irreversible; the counters live in memory and reset on a
  restart, as designed.

## 6. Lessons learnt

A test manager's review of where the tests run caught a design written to the
old release model before any code; it is worth asking early. A runbook whose
requests have never been run will be corrected during the test, so run each
request once while writing it.
