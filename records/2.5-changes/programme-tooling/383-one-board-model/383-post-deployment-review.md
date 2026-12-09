<!-- markdownlint-disable-file MD041 -->
# Post-deployment review: Project Board tooling, one shared model

Work package: `delphside/tile-lite-elite#383` *Project Board tooling: one
shared model* (one continuous delivery, so the project is its own work
package) · delivery: `main` · reviewed: 2026-12-09

## 1. Was the intended scope delivered?

Checked against the project's *Deliveries* table and its measure for
closedown: nothing builds its own picture of the board.

| In scope | Delivered | Note |
| --- | --- | --- |
| R1 to R8, the reports, on one model in `scripts/board/` | Yes | Every report ran against the live board on 2026-11-16 and exited 0. `board-check.py` ran from a cloud session again on 2026-12-09 |
| R6 (`delphside/tile-lite-elite#375`), R7 (`delphside/tile-lite-elite#378`), R9 (`delphside/tile-lite-elite#342`), folded in | Yes | Answered in the model: `milestone.py` and `release.py` for a package built under its parent, `branches.py` for a branch against the project it names. All three source issues are closed as completed |
| R10 the context header, R11 dependencies as links | Yes | Live since 2026-09-24 |
| R14 references as `owner/repo#N` | Yes | `RawIssue.repo` and `BoardItem.repo`; the board holds four repositories |
| R18, R19 to R22, the vocabulary | Yes | `board-check.py --vocabulary` passed live on 2026-11-16; 1.6's table is generated and checked |
| `deploy.sh` asking the model | Yes, by replacement | `turpin` took over the deploy for 0.10.2, and every board read it makes is `board-release.py`'s |
| Retire more than it adds | Yes | `status.sh`, `check-transitions.sh`, `board-diff.py`, `actions.py` and `inbox.sh` are gone; the five issues it set out to absorb (`delphside/tile-lite-elite#326`, `delphside/tile-lite-elite#342`, `delphside/tile-lite-elite#346`, `delphside/tile-lite-elite#375`, `delphside/tile-lite-elite#378`) are closed |
| Nothing builds its own picture of the board | Mostly | Two callers still query GitHub for board facts themselves: `.claude/hooks/turn-check.sh` (the owner's field moves, by GraphQL) and Tile Lite Elite's `turpin/hooks/post-deploy` (the issues labelled `Release Check`). Tile Lite Elite's fallback `deploy.sh` and `check-release-version.sh` still do too, and retire in 0.10.3 |

**Anything deferred**: R12 and R13 went to `delphside/programme#214` *Pull
request checks for Refs and version*, on hold until needed; R15 to R17 went to
`delphside/programme#176` *Project Board flow*. The two callers left are
requirement `delphside/programme#328` *Board reads outside the board model*.

## 2. What happened that was not planned for?

- Cloud sessions lost GraphQL. Because `sources.py` was the only thing that
  talked to GitHub, the reports moved to REST in one module, and since
  2026-11-09 they run whole from a cloud thread.
- The parallel-running diff (R7 of the reports) found five disagreements
  between the old and new pictures before `status.sh` retired.
- Working from the existing scripts nearly deleted `roadmap-diagram.py`, before
  the report it serves (R8) was named.
- The project ran eleven weeks, from 2026-09-13 to 2026-11-28, and took in
  `delphside/tile-lite-elite#326`'s vocabulary along the way.

## 3. Why — what was the cause?

- The single-source rule held: one module owned every call to GitHub, so a
  change in how GitHub could be reached was one change.
- The design started from what each report is for (`reports.md`), not from
  the scripts, which is what caught the missing report.
- The two callers left were never on the list: the *Impacted artefacts* table
  counted scripts, and a hook in `.claude/hooks/` and an application's deploy
  hook were outside it.

## 4. What happens next?

| Finding | Pre-approved change, requirement or project | Or why no change |
| --- | --- | --- |
| `turn-check.sh` and the `post-deploy` hook read the board themselves | requirement `delphside/programme#328` *Board reads outside the board model* | |
| The fallback scripts read the board themselves | | They retire in 0.10.3, as Tile Lite Elite's 4.3.3 says |

## 5. Areas to consider

- **Scope**: it grew by folding (R6, R7, R9, R14, R18 to R22) and shrank by
  moving (R12, R13, R15 to R17); each was recorded in the body, with where it
  went.
- **Testing**: the reports' tests derive from `obligations.md` and
  `flows.md`; the vocabulary check was shown to fail first.
- **Tooling**: a report that cannot reach GitHub says so rather than reporting
  an empty board, as designed.
- **The process**: the rule that a mechanism has one owner and every use is a
  customer kept the model from growing a second copy.

## 6. Lessons learnt

One module that alone talks to GitHub turned a lost API into a change in one
place. An inventory of what builds its own picture of the board has to cover
hooks and workflows, not only `scripts/`, or the last callers are found at the
review.
