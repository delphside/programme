<!-- markdownlint-disable-file MD041 -->
<!--
The rules for the body are in *Open or land a pull request* in
[the programme's `CLAUDE.md`](https://github.com/delphside/programme/blob/main/CLAUDE.md#open-or-land-a-pull-request).
Who reviews, and when Claude merges, is
[1.2 §2.2](https://github.com/delphside/programme/blob/main/docs/1.2-change-lifecycle.md#22-when-to-branch-and-what-pre-approved-means).

The `Refs #N` line:

- for an issue, replace `N` with the number of the issue this is about, and
  write `Delivers` for `Refs` where the pull request lands a work package
  finished;
- for business-as-usual work, replace the line with `Activity: <id>`,
  and add `Initiative: <id>` on a line of its own where there is one.

Never write `Closes #N`.

The `Claims:` line names the files this pull request expects to change, in
the form
[1.2](https://github.com/delphside/programme/blob/main/docs/1.2-change-lifecycle.md#naming-the-files-a-change-will-touch)
gives, so that another thread's `board-overlap.py` lists it before that thread
edits one; keep it current.

*Review* says whether the owner's review is owed:

- not owed, the default here: keep the `No review owed:` line, and open the
  pull request with `create-pr.sh --no-review`;
- owed: replace the line with what he is to check, add him as reviewer when
  opening it (`create-pr.sh` does by default), and ask for the review in the
  chat.

*Review rounds* is the review record, which `board-review-record.py` writes
([1.1](https://github.com/delphside/programme/blob/main/docs/1.1-programme-tooling.md#the-review-record)):
add the section with the helper and never by hand. Whether a pull request may
leave it out is
[1.1](https://github.com/delphside/programme/blob/main/docs/1.1-programme-tooling.md#how-a-review-runs)'s
*what owes none*.

The board tooling reads these, so keep them as written
([1.6](https://github.com/delphside/programme/blob/main/docs/1.6-github-project-board.md#what-the-tooling-reads-and-would-break-on)
says what reads each):

- the `##` headings;
- the `No review owed` opening;
- the `Claims:` line.
-->

Refs #N

Claims:

## What is being requested

<!--
Which part of its issue's or activity's scope this pull request delivers.
-->

## What is deliberately left out

<!--
Scope this pull request does not carry, and why. Where nothing is left out,
write *Nothing*.
-->

## Review

No review owed: the programme's records, documents, process and tooling ([1.2 §2.2](https://github.com/delphside/programme/blob/main/docs/1.2-change-lifecycle.md#22-when-to-branch-and-what-pre-approved-means)).
