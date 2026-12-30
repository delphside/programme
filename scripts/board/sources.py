"""The only place that talks to GitHub.

Option ids and GraphQL live here and nowhere else. Everything above this layer
works in field *names*, because an option id is a fact about the GitHub
instance and not about the process.

Measured 2026-09-18: the whole open board with bodies is one query at 4.6s;
without bodies, 1.9s. Per-issue fetching, which the bash scripts do, is 0.6s
each — `status.sh` spends 46s building a picture this builds in under five.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Callable, Sequence

from . import profile
from .claims import Pull, parse_claims
from .refs import pull_names
from .model import (PR_STATE, Comment, Link, MergedPull, Milestone, Observed,
                    OpenItem, RawBoardItem, RawIssue, RawPullRequest, RawSubIssue)
from .vocabulary import (
    PR_APPROVED, PR_AWAITING_REVIEW, PR_CHANGES_REQUESTED, PR_CLOSED,
    PR_DRAFTING, PR_MERGED, TYPE_PROJECT, TYPE_PULL_REQUEST)


def _repository() -> tuple[str, str]:
    """(owner, name) of this application's repository: its programme profile's."""
    return profile.repository()


def _project_id() -> str:
    """The one programme board. Its fields and options are looked up by name per
    call; only the board itself is named by id, in the programme file."""
    return profile.project_id()

_QUERY = """
query($owner:String!, $repo:String!, $cursor:String, $states:[IssueState!]) {
  repository(owner:$owner, name:$repo) {
    issues(first:100, after:$cursor, states:$states,
           orderBy:{field:CREATED_AT, direction:DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number title state createdAt updatedAt closedAt %(body)s
        issueType { name }
        milestone { title }
        parent { number }
        labels(first:20) { nodes { name } }
        subIssues(first:50) { nodes { number issueType { name } } }
        blockedBy(first:20) { nodes { number title repository { nameWithOwner } } }
        blocking(first:20) { nodes { number title repository { nameWithOwner } } }
        issueFieldValues(first:20) {
          nodes { ... on IssueFieldSingleSelectValue {
                    value field { ... on IssueFieldCommon { name } } } }
        }
      }
    }
  }
}
"""


_PR_QUERY = """
query($owner:String!, $repo:String!, $cursor:String) {
  repository(owner:$owner, name:$repo) {
    pullRequests(first:50, after:$cursor, states:%(pr_states)s,
                 orderBy:{field:CREATED_AT, direction:DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number title state body createdAt updatedAt headRefName
        author { __typename }
        isDraft reviewDecision headRefOid
        latestOpinionatedReviews(first:20, writersOnly:true) { nodes { state commit { oid } } }
        reviewRequests(first:1) { totalCount }
        milestone { title }
        labels(first:20) { nodes { name } }
      }
    }
  }
}
"""


# The branch a merge delivers to.
DEFAULT_BRANCH = "main"


def _flow_setting(name: str) -> int:
    """A tuning figure of the daily sweep's reads, from the programme file's
    `[flow]` section (`config/programme.toml`)."""
    return profile.programme_file().integer(f"flow.{name}")


def _repository_query(parts: str) -> str:
    owner, name = _repository()
    return f'{{ repository(owner:"{owner}", name:"{name}") {{ {parts} }} }}'


def approval_is_stale(review: str | None, head: str | None,
                      approved_commits: Iterable[str | None]) -> bool:
    """Whether an approval does not cover the head: the decision is approved,
    the head is known, and no approving review is of the head commit. An
    approval covers the commit approved (owner, 2026-12-07). Both readers
    compute it here from what GitHub gives them: the commits their latest
    approving reviews are of, and the head's.
    """
    return review == "APPROVED" and bool(head) and head not in set(approved_commits)


def pr_state(draft: bool, review: str | None, reviewers: int,
             state: str | None = None, stale_approval: bool = False) -> str:
    """GitHub's own state, read as the board's `PR State`: the one ladder.

    The model reads pull requests with it and `programme/scripts/board/board-pr-state.py`
    writes the field with it, so the board and the action list cannot disagree
    about whose turn it is. Merged and closed come before anything else, then
    draft, approval, whether a review is requested, then changes requested.
    An approval that does not cover the head (`stale_approval`) is not one: the
    pull request is awaiting review, the owner's turn.
    """
    if state == "MERGED":
        return PR_MERGED
    if state == "CLOSED":
        return PR_CLOSED
    if draft:
        return PR_DRAFTING
    if review == "APPROVED":
        return PR_AWAITING_REVIEW if stale_approval else PR_APPROVED
    if reviewers:
        # A review re-requested after changes were requested is awaiting
        # review again, though GitHub keeps the old decision (#251).
        return PR_AWAITING_REVIEW
    if review == "CHANGES_REQUESTED":
        return PR_CHANGES_REQUESTED
    return PR_DRAFTING


class Unavailable(Exception):
    """A source did not answer. Never returns a default — a gate that cannot
    see the data must refuse, not report that it found no problem.

    `transient` is true for a failure that may pass by itself: a timeout, a
    connection error, rate limiting or a 5xx (`_blip`). `turpin` exits 75 for it
    and 2 for the rest (design §4)."""

    def __init__(self, message: str = "", transient: bool = False):
        super().__init__(message)
        self.transient = transient


class Refused(Unavailable):
    """`gh` ran and exited non-zero: a refusal, which is what a cloud session gets
    from GraphQL, refused by the session's proxy, while REST answers, but also a
    network failure, a rate limit or an error in the answer. A caller with a REST
    route for the same facts may take it on this and on nothing else, and REST
    must then answer or raise: a read that could not be made at all stays
    `Unavailable`."""


class NotFound(Unavailable):
    """A REST read GitHub answered with 404: what was asked for is not there (or
    not visible to this token). A caller whose user named the thing may say so;
    to every other caller it is an `Unavailable`."""


# What `gh` and `git` print for a failure that may pass by itself: a connection
# that failed or timed out, rate limiting, or a server error.
_TRANSIENT = re.compile(
    r"HTTP (?:5\d\d|429)|rate limit|timed? ?out|timeout|connection (?:reset|refused|closed|error)|"
    r"dial tcp|no such host|could not resolve host(?!name)|network is unreachable|"
    r"error connecting to \S+|check your internet connection|"
    r"temporary failure|TLS handshake|unexpected EOF|broken pipe", re.IGNORECASE)
# (`Could not resolve hostname` is ssh's, for a host name wrong in a configuration: not a blip.)


def _blip(exc: BaseException | None = None, stderr: str = "") -> bool:
    """Whether a failure of `gh` or `git` is transient: it timed out, or its text says
    the connection, the rate limit or the server failed. A tool that is missing, or
    refuses (401, 403, 404, 422), is not."""
    if isinstance(exc, subprocess.TimeoutExpired):
        return True
    return exc is None and bool(_TRANSIENT.search(stderr or ""))


# A caller that holds a Ctrl+C (`turpin settle`) sets this to say that no further `gh` or `git`
# is to be started: the call under way ends, and the actions after it are left for a rerun.
refuse_new_calls: Callable[[], bool] = lambda: False


def run_detached(args, **kwargs) -> subprocess.CompletedProcess:
    """`subprocess.run` for every `gh` and `git` the board model starts, in a session
    (and so a process group) of its own: a Ctrl+C reaches `turpin` alone, and the call
    already running runs to its end (design §4, §6 *Interruption*)."""
    if refuse_new_calls():
        raise Unavailable("interrupted: no further call is started")
    return subprocess.run(args, start_new_session=True, **kwargs)


@dataclass(frozen=True)
class Snapshot:
    """One fetch. Every fact a consumer uses comes from one of these.

    `pages` matters: a single page is an instant, several are a window during
    which the board can move. 45 open issues fit one page today, which is a
    fact about the current size and not a property of the design.
    """

    issues: tuple[RawIssue, ...]
    started_at: float
    finished_at: float
    pages: int
    with_bodies: bool

    @property
    def age(self) -> float:
        return time.time() - self.finished_at

    @property
    def window(self) -> float:
        return self.finished_at - self.started_at


def _gh_graphql(query: str, partial: bool = False, **variables) -> dict:
    """Run a GraphQL query through `gh`.

    `partial` allows a query whose *fields* can fail while the response still
    carries data -- an aliased lookup of several issues where one number does
    not exist returns every other one beside the error, and `gh` still exits
    non-zero. Without it the whole answer is thrown away because one field was
    absent, which for R9 is the very case being asked about.

    It is off by default: everywhere else, a refusal is a refusal.
    """
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        if value is None:
            continue
        args += ["-F" if isinstance(value, (int, bool)) else "-f", f"{key}={value}"]
    try:
        out = run_detached(args, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"GitHub did not answer: {exc}", transient=_blip(exc)) from exc
    if out.returncode != 0:
        if partial and out.stdout.strip():
            try:
                payload = json.loads(out.stdout)
            except json.JSONDecodeError:
                raise Refused(f"GitHub refused: {out.stderr.strip()[:300]}", transient=_blip(stderr=out.stderr)) from None
            if payload.get("data"):
                return payload
        raise Refused(f"GitHub refused: {out.stderr.strip()[:300]}", transient=_blip(stderr=out.stderr))
    try:
        return json.loads(out.stdout)
    except json.JSONDecodeError as exc:
        raise Unavailable(f"GitHub returned no JSON: {exc}", transient=_blip(exc)) from exc


def _split_links(links) -> tuple[frozenset[int], frozenset[tuple[str, int, str]]]:
    """Dependency links as this repository's numbers, and the rest as
    (owner/repo, number, title). A link that does not name its repository is
    this repository's."""
    ours = "/".join(_repository()).lower()
    here, away = set(), set()
    for repo, number, title in links:
        if not repo or repo.lower() == ours:
            here.add(number)
        else:
            away.add((repo, number, title))
    return frozenset(here), frozenset(away)


def _rest_repo(item: dict) -> str | None:
    """`owner/repo` from a REST issue's `repository_url`, or None."""
    url = item.get("repository_url") or ""
    if "/repos/" not in url:
        return None
    return url.rstrip("/").split("/repos/", 1)[1]


def _to_raw(node: dict) -> RawIssue:
    fields = {
        n["field"]["name"]: n["value"]
        for n in node.get("issueFieldValues", {}).get("nodes", [])
        if n and n.get("field", {}).get("name")
    }
    subs = tuple(
        RawSubIssue(s["number"], (s.get("issueType") or {}).get("name"))
        for s in node.get("subIssues", {}).get("nodes", [])
        if s
    )
    here, away = _split_links(
        ((n.get("repository") or {}).get("nameWithOwner"), n["number"], n.get("title") or "")
        for n in (node.get("blockedBy") or {}).get("nodes", []) if n)
    here_blocks, away_blocks = _split_links(
        ((n.get("repository") or {}).get("nameWithOwner"), n["number"], n.get("title") or "")
        for n in (node.get("blocking") or {}).get("nodes", []) if n)
    return RawIssue(
        number=node["number"],
        title=node.get("title") or "",
        state=node.get("state") or "",
        body=node.get("body") or "",
        issue_type=(node.get("issueType") or {}).get("name"),
        fields=fields,
        sub_issues=subs,
        parent=(node.get("parent") or {}).get("number"),
        milestone=(node.get("milestone") or {}).get("title"),
        labels=frozenset(
            n["name"] for n in node.get("labels", {}).get("nodes", []) if n
        ),
        # `blockedBy` is {nodes: [...]}, not a list. The shape crashed
        # roadmap-diagram.py the first time it ran, so it is named here once
        # and never guessed at again.
        blocked_by=here,
        blocks=here_blocks,
        blocked_by_elsewhere=away,
        blocks_elsewhere=away_blocks,
        created_at=node.get("createdAt"),
        updated_at=node.get("updatedAt"),
        closed_at=node.get("closedAt"),
    )


def _ladder_inputs(node: dict) -> tuple[bool, str | None, int]:
    """(draft, review decision, reviews requested) from a pull request node:
    how GitHub's answer is read as three of `pr_state`'s inputs, in one place.
    The fourth, whether an approval is stale, is `_graphql_stale_approval`.

    No decision comes back as null from GraphQL and as "" through
    `gh pr list`; both mean nobody has decided.
    """
    return (bool(node.get("isDraft")),
            node.get("reviewDecision") or None,
            (node.get("reviewRequests") or {}).get("totalCount", 0))


def _graphql_stale_approval(node: dict) -> bool:
    """Whether a pull request node's approval is older than its head.
    `writersOnly` matches GitHub's `reviewDecision`; the REST reader counts all
    reviewers, as it cannot tell who may write."""
    reviews = ((node.get("latestOpinionatedReviews") or {}).get("nodes")) or []
    return approval_is_stale(
        node.get("reviewDecision") or None, node.get("headRefOid"),
        [(r.get("commit") or {}).get("oid") for r in reviews
         if r and r.get("state") == "APPROVED"])


def _pr_to_raw(node: dict) -> RawIssue:
    state = pr_state(*_ladder_inputs(node), node.get("state"),
                     _graphql_stale_approval(node))
    return RawIssue(
        number=node["number"],
        title=node.get("title") or "",
        state=node.get("state") or "",
        body=node.get("body") or "",
        # A pull request carries no issue type -- GitHub does not offer one --
        # so the model supplies it. Without this the fourth type is a class
        # nothing ever instantiates.
        issue_type=TYPE_PULL_REQUEST,
        fields={PR_STATE: state},
        sub_issues=(),
        parent=None,
        milestone=(node.get("milestone") or {}).get("title"),
        labels=frozenset(
            n["name"] for n in node.get("labels", {}).get("nodes", []) if n
        ),
        created_at=node.get("createdAt"),
        updated_at=node.get("updatedAt"),
        closed_at=node.get("closedAt"),
        head_ref=node.get("headRefName"),
        bot=(node.get("author") or {}).get("__typename") == "Bot",
    )


def step_ages(wanted: Sequence[tuple[int, str, str]]) -> dict[int, float]:
    """Days since each issue's field last became the value the caller asks for.

    **The value is a parameter, not the current one.** R1 passes the step an
    issue holds now, which is what this was written for; `overtaken.py` passes
    `Post-deployment` for projects that have since moved to `Project Closedown`,
    and gets the date it shipped rather than the date it stopped. The docstring
    said "the value it holds now" until 2026-09-21 and the second caller had to
    read the loop to be sure.

    **The clock is GitHub's, not ours.** A field *value* carries no timestamp,
    but the issue records every change: `IssueFieldChangedEvent` and
    `IssueFieldAddedEvent` are timeline items with `createdAt`. So nothing has
    to be stored, and a field moved by hand is dated exactly like one moved by
    `deploy.sh`.

    **Matched on the value moved *to*, as it was named at the time.** The
    events keep the old option name and renaming does not rewrite them -- the
    `Scope and design` option became `Scope` on 2026-08-31, so anything
    matching against the current option list would silently miss every event
    before that date.

    Asked only for the issues a caller actually needs, which is a handful:
    widening the whole-board query with timelines would cost far more than it
    returns. Taken from `actions.py`, which had the only correct answer to
    "how long has it been that way" in the repository.
    """
    ages: dict[int, float] = {}
    wanted = [w for w in wanted if w[1] and w[2]]
    for start in range(0, len(wanted), 25):
        chunk = wanted[start:start + 25]
        parts = " ".join(
            f'i{n}: issue(number:{n}) {{ number timelineItems(last:40, '
            "itemTypes:[ISSUE_FIELD_CHANGED_EVENT, ISSUE_FIELD_ADDED_EVENT]) { nodes { "
            "... on IssueFieldChangedEvent { createdAt newValue "
            "issueField { ... on IssueFieldSingleSelect { name } } } "
            "... on IssueFieldAddedEvent { createdAt value "
            "issueField { ... on IssueFieldSingleSelect { name } } } } } }"
            for n, _, _ in chunk)
        query = _repository_query(parts)
        try:
            payload = _gh_graphql(query)
        except Unavailable:
            # A clock we cannot read is not an age we should invent.
            return ages
        # **Partial data is still data.** One bad alias -- a pull request
        # number handed to `issue(number:)`, which is the shape that broke
        # this -- makes GitHub answer with `errors` and null that entry while
        # every other one comes back fine. Returning early on `errors` threw
        # away the ages it did fetch, so R1 said "today" about something that
        # had waited twelve days.
        block = ((payload.get("data") or {}).get("repository") or {})
        by_number = {n: (field, value) for n, field, value in chunk}
        for node in block.values():
            if not isinstance(node, dict) or "number" not in node:
                continue
            field, value = by_number.get(node["number"], (None, None))
            when = None
            for event in node.get("timelineItems", {}).get("nodes", []):
                if not event or (event.get("issueField") or {}).get("name") != field:
                    continue
                if (event.get("newValue") or event.get("value")) == value:
                    when = event.get("createdAt")
            if when:
                moved = datetime.fromisoformat(when.replace("Z", "+00:00"))
                ages[node["number"]] = (
                    datetime.now(timezone.utc) - moved).total_seconds() / 86400
    return ages


@dataclass(frozen=True)
class Remark:
    """One thing somebody said, on an issue or on a diff."""

    number: int
    when: str
    who: str          # "owner" | "claude" | "deploy" | "bot"
    text: str
    on_diff: bool
    # When it was first written, to the second. `when` is the *updated* time, so
    # an edit moves it; whether Claude answered must not move with an edit.
    created: str = ""
    # GitHub's id for the comment, which names it where a time cannot: two
    # comments can share a second. Empty where a source does not give one.
    id: str = ""


def history_announcements() -> list[str]:
    """The announcement with each `release.history_prefixes` in place of `tag_prefix`.

    Settle writes the announcement and the version; releases announced before a
    prefix change carry the old prefix in the same place. An announcement that
    does not end in the tag prefix has nothing to substitute.
    """
    tech = profile.technical()
    if not tech.has_table("release"):
        return []
    announcement, prefix = tech.string("release.announcement"), tech.string("release.tag_prefix")
    if not announcement.endswith(prefix):
        return []
    if "history_prefixes" not in tech.data.get("release", {}):
        return []
    old = tech.strings("release.history_prefixes")
    return [announcement[: -len(prefix)] + p for p in old]


# The last line of every comment a cloud session posts (#455 R9).
FOOTER = r"(^|\n)_Generated by \[Claude Code\]\([^)]*\)_\s*$"


def comment_jq(url_key: str) -> str:
    """The jq that turns GitHub's comments into Remark rows: number, when, who,
    text, created, id. Who is decided here, in this order: deploy.sh's announcement, then
    Claude's account, then a comment ending in the Claude Code footer, then any
    bot, then the owner. A function so the rule can be tested with the real jq
    rather than only read.

    **The footer is the cloud session's mark, not the account's replacement.**
    A cloud session posts through the GitHub connector as the owner's account,
    so the account alone reads its comments as his to-dos and never as answers
    (#455 R9). Its comments end with `_Generated by [Claude Code](...)_` on a
    line of its own, which the cloud app adds to every comment. The account is
    still tested first, so a local comment needs no footer."""
    # No `[release]` table: nothing is announced, so no comment is a deploy's.
    if profile.technical().has_table("release"):
        announcement = json.dumps(profile.technical().string("release.announcement"))
        earlier = "".join(f' or (.body | startswith({json.dumps(a)}))' for a in history_announcements())
        deploy = f'(if ((.body | startswith({announcement})){earlier}) then "deploy" elif '
    else:
        deploy = "(if "
    machine = json.dumps(profile.programme_file().string("accounts.machine_user"))
    return (f'.[] | [(.{url_key} | split("/") | last), .updated_at[0:16], '
            f'{deploy}(.user.login == {machine}) then "claude" '
            f'elif (.body | test({json.dumps(FOOTER)})) then "claude" '
            "elif (.user.type == \"Bot\") then \"bot\" "
            'else "owner" end), (.body | gsub("[\n\r]"; " ") | .[0:150]), '
            '.created_at[0:19], (.id | tostring)] | @tsv')


PAGE_SIZE = 100
# A page limit no board comes near: a read that reaches it has lost count.
MAX_PAGES = 500


def _read_remarks(path: str, what: str, url_key: str, on_diff: bool,
                  timeout: int) -> list[Remark]:
    """The one comment read: `path` under this repository, through `comment_jq`,
    parsed into remarks. `comments_since` (the board) and `comments_on` (one
    issue) both read through it, so they cannot disagree about who typed what
    or about which comments exist.

    **It pages by hand, with `&page=N`, on the `repos/<owner>/<repo>/...` path**
    until a page returns fewer rows than `PAGE_SIZE`. `gh api --paginate`
    follows GitHub's `Link` header, which names the next page as
    `repositories/<numeric id>/...`, and the cloud proxy refuses that path. The
    `timeout` is for the whole read, not for a page."""
    deadline = time.monotonic() + timeout
    lines: list[str] = []
    for page in range(1, MAX_PAGES + 1):
        left = deadline - time.monotonic()
        if left <= 0:
            raise Unavailable(f"could not read {what}: timed out after {timeout}s", transient=True)
        sep = "&" if "?" in path else "?"
        url = f"repos/{'/'.join(_repository())}/{path}{sep}per_page={PAGE_SIZE}&page={page}"
        try:
            run = run_detached(
                ["gh", "api", url,
                 "--jq", comment_jq(url_key)],
                capture_output=True, text=True, timeout=left)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Unavailable(f"could not read {what}: {exc}", transient=_blip(exc)) from exc
        if run.returncode != 0:
            raise Unavailable(f"could not read {what}: {run.stderr.strip()[:200]}", transient=_blip(stderr=run.stderr))
        rows = [ln for ln in run.stdout.splitlines() if ln.strip()]
        lines += rows
        if len(rows) < PAGE_SIZE:
            break
    else:
        raise Unavailable(f"could not read {what}: more than {MAX_PAGES} pages")
    out = []
    for line in lines:
        parts = line.split("\t")
        if len(parts) not in (5, 6):
            continue
        number, when, who, text, created = parts[:5]
        try:
            out.append(Remark(int(number), when, who, text, on_diff, created,
                              parts[5] if len(parts) == 6 else ""))
        except ValueError:
            continue
    return out


def comments_since(since_iso: str) -> tuple[Remark, ...]:
    """Every comment on an issue or a pull request updated since `since_iso`.

    **Two endpoints, because a review on a diff is not an issue comment.**
    Inline code comments live on `pulls/comments` and would otherwise be
    invisible -- which is the half `inbox.sh` had to learn twice.

    **`since` is on *updated*, so an edited older comment surfaces**, and that
    is right: an edit is a change you have not seen.

    **Who typed it is the account.** Claude posts through `gh`, which
    authenticates as the programme file's `accounts.machine_user`; the owner
    types in a browser as himself. Owner, 2026-09-21: *"We no longer use the
    footer in comments, we rely on the different GitHub accounts."* A cloud
    session cannot: it posts as the owner's account, so its footer is what
    marks it (`comment_jq`, owner 2026-11-13).

    **This was settled on 2026-09-03 and re-learned here.** `.claude/turn-check.sh`
    had already dropped the `Typed by Claude` test, having checked the thirty
    most recent comments and found the marker on **none** of them -- every
    comment Claude had written qualified as the owner's. Written footer-first
    here anyway, it mislabelled 46 of Claude's comments, and the whole value of
    this report is that `>` marks what the owner typed.
    **A bot is not the owner.** Everything not Claude's account was the owner's
    until 2026-09-27, so a comment from Dependabot or a workflow read as
    something he typed, and counted towards what he had said.
    **`deploy.sh` is tested first, and that is a fix.** It announces its own
    releases through the same account, so an account-first test labelled them
    Claude's and `inbox.sh`'s dimmed `[deploy.sh]` branch could never fire --
    dead since it was written.

    Raises `Unavailable` rather than returning nothing: a window that reports no
    comments because the call failed reads exactly like a quiet week, which
    `inbox.sh` did on a day four issues opened and four closed.
    """
    out: list[Remark] = []
    for endpoint, url_key, on_diff in (
        ("issues/comments", "issue_url", False),
        ("pulls/comments", "pull_request_url", True),
    ):
        out.extend(_read_remarks(
            f"{endpoint}?since={since_iso}&sort=updated&direction=asc",
            endpoint, url_key, on_diff, 90))
    return tuple(sorted(out, key=lambda r: (r.number, r.when)))


def comments_on(number: int, pull_request: bool = False) -> tuple[Remark, ...]:
    """Every comment on one issue or pull request, whenever it was written.

    The single-issue read the comment-time check needs: it runs before Claude
    posts, so it cannot afford the whole board. **It reads what the board-wide
    read reads**, through `_read_remarks`: the conversation, and for a pull
    request (`pull_request`, which `one_item` says) the comments on its diff.
    """
    out = _read_remarks(f"issues/{number}/comments",
                        f"comments on #{number}", "issue_url", False, 30)
    if pull_request:
        out += _read_remarks(f"pulls/{number}/comments",
                             f"diff comments on #{number}", "pull_request_url", True, 30)
    return tuple(sorted(out, key=lambda r: r.created or r.when))


def one_item(number: int) -> tuple[RawIssue, bool]:
    """One issue or pull request as the comment read needs it: its title and
    state, and whether it is a pull request. A pull request that is merged or
    closed reads CLOSED here, as it is not OPEN in the board-wide snapshot
    either. Raises `Unavailable` when it cannot be read or is not there."""
    owner, repo = _repository()
    node = rest_get(f"repos/{owner}/{repo}/issues/{number}")
    if node is None:
        raise Unavailable(f"#{number} is not in {owner}/{repo}")
    raw = RawIssue(number=number, title=node.get("title") or "",
                   state=(node.get("state") or "").upper(), body="",
                   issue_type=(node.get("type") or {}).get("name"), fields={},
                   sub_issues=(), parent=None, milestone=None, labels=frozenset())
    return raw, "pull_request" in node


@dataclass(frozen=True)
class Report:
    """An issue a scheduled workflow wrote or updated: its report."""

    number: int
    title: str
    state: str
    when: str


def reports_since(since_iso: str) -> tuple[Report, ...]:
    """Issues the github-actions bot opened, updated or closed since `since_iso`.

    **The workflows report by writing an issue**, `advisories.yml` and
    `programme-activities.yml` both: they open one, edit its body on later runs
    and close it when clean. An edit leaves no comment, so the comment listing
    never shows a report arriving; the issue's own `updated` date does. Owner,
    2026-09-27: *"can you add a hook so you notice a new report?"*

    Raises `Unavailable` rather than returning nothing, for the reason
    `comments_since` gives.
    """
    bot = profile.programme_file().string("accounts.bot")
    query = (f"repo:{'/'.join(_repository())} is:issue author:app/{bot} "
             f"updated:>={since_iso[:10]}")
    try:
        run = run_detached(
            ["gh", "api", "-X", "GET", "search/issues", "-f", f"q={query}",
             "--jq", '.items[] | [.number, .state, .updated_at[0:16], .title] | @tsv'],
            capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"could not search for reports: {exc}", transient=_blip(exc)) from exc
    if run.returncode != 0:
        raise Unavailable(f"could not search for reports: {run.stderr.strip()[:200]}", transient=_blip(stderr=run.stderr))
    out = []
    for line in run.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 4 and parts[0].isdigit():
            out.append(Report(int(parts[0]), parts[3], parts[1], parts[2]))
    return tuple(sorted(out, key=lambda r: r.when))


@dataclass(frozen=True)
class MergedPullRequest:
    """A pull request merged in the digest's window, with its body: where a
    document change records its review rounds (the programme's docs/1.1)."""

    repository: str
    number: int
    title: str
    body: str
    bot: bool = False
    # Whether its repository is private, so the digest, which is committed to a
    # public repository, leaves its title and files out.
    private: bool = False


class MergedPullRequests(tuple):
    """The merged pull requests found, and in `unread` the repositories that
    could not be read, so their silence is never taken for a quiet week."""

    unread: tuple[str, ...] = ()


def _merged_repositories() -> list[str]:
    """This application's repository, then every one the programme file names."""
    return list(dict.fromkeys([profile.repository_name(), *profile.watched_repositories()]))


def visibility(repos: Sequence[str]) -> dict[str, bool | None]:
    """Whether each repository is private, from `repos/{r}`; None where it could
    not be read. This application's own repository is never private here, and
    never unread. A
    repository whose answer names no `private` is private. Read once, so every
    use of a run agrees."""
    own = profile.repository_name()
    rest = _Rest()
    out: dict[str, bool | None] = {}
    for r in repos:
        try:
            private = bool(rest.get(f"repos/{r}").get("private", True))
        except Unavailable:
            # Never private, so still searched: a failed read must not drop it.
            out[r] = False if r == own else None
        else:
            out[r] = False if r == own else private
    return out


def removed_files(found: Sequence[MergedPullRequest]) -> tuple[dict[tuple[str, int], tuple[str, ...]],
                                                               tuple[tuple[str, int], ...]]:
    """The files each of these merged pull requests removed, by (repository,
    number), and the pull requests whose files could not be read, so a failed
    read is never taken for nothing removed."""
    rest = _Rest()
    removed: dict[tuple[str, int], tuple[str, ...]] = {}
    unread = []
    for p in found:
        try:
            removed[(p.repository, p.number)] = tuple(
                f["filename"] for f in rest.items(f"repos/{p.repository}/pulls/{p.number}/files")
                if f.get("status") == "removed")
        except Unavailable:
            unread.append((p.repository, p.number))
    return removed, tuple(unread)


def pull_files(repository: str, number: int) -> tuple[str, ...]:
    """The paths a pull request changes, every page: each file's name, and the
    name it had where it was renamed. Raises `Unavailable` where GitHub does not
    answer, so a failed read is never taken for a pull request with no files."""
    out: list[str] = []
    for f in _Rest().items(f"repos/{repository}/pulls/{number}/files"):
        out += [f["filename"], *([f["previous_filename"]] if f.get("previous_filename") else [])]
    return tuple(out)


def changed_files(found: Sequence[MergedPullRequest]) -> tuple[dict[tuple[str, int], tuple[str, ...]],
                                                               tuple[tuple[str, int], ...]]:
    """The files each of these merged pull requests changed, by (repository,
    number), and the pull requests whose files could not be read: the same
    reading as `removed_files`, for every file rather than the removed ones."""
    changed: dict[tuple[str, int], tuple[str, ...]] = {}
    unread = []
    for p in found:
        try:
            changed[(p.repository, p.number)] = pull_files(p.repository, p.number)
        except Unavailable:
            unread.append((p.repository, p.number))
    return changed, tuple(unread)


_SEARCH_PAGES = 10


def stamp(at: datetime) -> str:
    """`at` as GitHub writes a time, `YYYY-MM-DDTHH:MM:SSZ`, so the two compare
    as text."""
    return at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def earlier(at: str, **by) -> str:
    """The time `at`, in `stamp`'s form, moved back by a `timedelta` of `by`."""
    return stamp(datetime.fromisoformat(at.replace("Z", "+00:00")) - timedelta(**by))


def _search_merged(repos: Sequence[str], since: str, until: str = "") -> tuple[list[MergedPullRequest] | None, str]:
    """The merged list by search, every page, or None and the refusal where the
    search does not answer or its last page is full, which a search cannot go
    past (1000 results)."""
    # A search range includes both its ends and GitHub's times are whole
    # seconds, so the last second in the window is the one before `until`.
    merged = f"{since}..{earlier(until, seconds=1)}" if until else f">={since}"
    query = " ".join(f"repo:{r}" for r in repos) + f" is:pr is:merged merged:{merged}"
    out: list[MergedPullRequest] = []
    for page in range(1, _SEARCH_PAGES + 1):
        try:
            run = run_detached(
                ["gh", "api", "-X", "GET", "search/issues", "-f", f"q={query}",
                 "-f", "per_page=100", "-f", f"page={page}",
                 "--jq", ".items[] | [.repository_url, .number, .title, (.body // \"\"), .user.type == \"Bot\"] | @json"],
                capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Unavailable(f"could not search for merged pull requests: {exc}", transient=_blip(exc)) from exc
        if run.returncode != 0:
            return None, run.stderr.strip()[:200]
        lines = run.stdout.splitlines()
        for line in lines:
            url, number, title, body, bot = json.loads(line)
            out.append(MergedPullRequest("/".join(url.split("/")[-2:]), number, title, body, bot))
        if len(lines) < 100:
            return out, ""
    return None, f"more than {_SEARCH_PAGES * 100} results"


def merged_pull_requests(since: str, seen: dict[str, bool | None] | None = None,
                         until: str = "") -> MergedPullRequests:
    """Pull requests merged on or after `since` (YYYY-MM-DD or a full UTC time)
    and, where `until` (a full UTC time) is given, before it, in this
    application's repository and every repository the programme file names.

    Each repository is read first (`seen`, from `visibility`, where the caller
    has it), and one that cannot be read is in the result's `unread` and
    searched for no more, as a search ignores a repository it cannot see.

    Raises `Unavailable` rather than returning nothing, so a search that did not
    answer never reads as a week with no reviews. Where the search API is
    refused, as it is to a cloud session, or cannot give every result, the same
    list is read from each repository's closed pull requests over REST.
    """
    repos = _merged_repositories()
    seen = visibility(repos) if seen is None else seen
    readable = [r for r in repos if seen.get(r) is not None]
    found: list[MergedPullRequest] = []
    if readable:
        found, refusal = _search_merged(readable, since, until)
        if found is None:
            found = _rest_merged_pull_requests(readable, since, refusal, until)
    out = MergedPullRequests(sorted((replace(p, private=bool(seen[p.repository])) for p in found),
                                    key=lambda p: (p.repository, p.number)))
    out.unread = tuple(r for r in repos if seen.get(r) is None)
    return out


def _merged_pulls(rest: "_Rest", repo: str, since: str):
    """The pull requests of `repo` merged since `since` (a date or a full ISO
    time: each is compared as far as it goes), newest update first. The listing
    is by last update, which is never earlier than the merge, so it stops at the
    first pull request not updated since."""
    width = len(since)
    for p in rest.items(f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc"):
        if (p.get("updated_at") or "")[:width] < since:
            break
        merged = p.get("merged_at")
        if merged and merged[:width] >= since:
            yield p


def _rest_merged_pull_requests(repos: Sequence[str], since: str,
                               refusal: str, until: str = "") -> list[MergedPullRequest]:
    """The merged list over `repos/{r}/pulls?state=closed`, newest update first.

    A pull request cannot be merged after it was last updated, so the listing
    stops at the first one last updated before `since`.
    """
    rest = _Rest()
    out = []
    try:
        for full in repos:
            for p in _merged_pulls(rest, full, since):
                if until and p["merged_at"] >= until:
                    continue
                out.append(MergedPullRequest(
                    full, p["number"], p.get("title") or "", p.get("body") or "",
                    (p.get("user") or {}).get("type") == "Bot"))
    except Unavailable as exc:
        raise Unavailable(f"could not search for merged pull requests ({refusal}), "
                          f"nor list them over REST: {exc}", transient=exc.transient) from None
    return out


def issues_by_number(numbers: Sequence[int]) -> dict[int, RawIssue]:
    """Just these issues, whatever state they are in.

    **For R9, which needs one or two and not the closed board.** Fetching every
    closed issue to resolve a handful of branch names took `board-check.py` from
    3.4s to 15s -- and this module's own note says a check nobody waits for is a
    check nobody runs. One aliased query, one round trip.

    A number that resolves to nothing is simply absent from the result, which is
    the case R9 reports as *names #N, which does not exist*.
    """
    if not numbers:
        return {}
    parts = " ".join(f'i{n}: issue(number:{n}) {{ number title state '
                     f'issueType {{ name }} }}' for n in sorted(set(numbers)))
    query = _repository_query(parts)
    payload = _gh_graphql(query, partial=True)
    # Errors here are per-field -- a missing issue is an error beside the data,
    # not instead of it -- so the data is read even when `errors` is present.
    repo = (payload.get("data") or {}).get("repository") or {}
    out: dict[int, RawIssue] = {}
    for node in repo.values():
        if not node:
            continue
        out[node["number"]] = RawIssue(
            number=node["number"], title=node.get("title") or "",
            state=node.get("state") or "", body="",
            issue_type=(node.get("issueType") or {}).get("name"),
            fields={}, sub_issues=(), parent=None, milestone=None,
            labels=frozenset())
    return out


_FULL_FIELDS = """number title state createdAt updatedAt closedAt
  issueType { name } milestone { title } parent { number }
  labels(first:20) { nodes { name } }
  subIssues(first:50) { nodes { number issueType { name } } }
  blockedBy(first:20) { nodes { number title repository { nameWithOwner } } } blocking(first:20) { nodes { number title repository { nameWithOwner } } }
  issueFieldValues(first:20) { nodes { ... on IssueFieldSingleSelectValue {
    value field { ... on IssueFieldCommon { name } } } } }"""


def issues_in_full(numbers: Sequence[int]) -> dict[int, RawIssue]:
    """These issues with their fields and milestone, whatever their state.

    For a closed work package that still belongs in its family's context
    header: the snapshot holds only open issues, and `issues_by_number` only
    titles. No bodies -- the header never reads one.
    """
    if not numbers:
        return {}
    parts = " ".join(f"i{n}: issue(number:{n}) {{ {_FULL_FIELDS} }}"
                     for n in sorted(set(numbers)))
    query = _repository_query(parts)
    try:
        payload = _gh_graphql(query, partial=True)
    except Refused:
        return _rest_issues_in_full(numbers)
    # A number that is not an issue answers NOT_FOUND and is absent. Any other
    # error on an alias (a timeout, a rate limit, a permission) is an issue that
    # could not be read, and must not read as one that does not exist.
    unread = [e for e in payload.get("errors") or [] if e.get("type") != "NOT_FOUND"]
    if unread:
        raise Unavailable("GitHub could not read some issues: "
                          + "; ".join(str(e.get("message") or e.get("type") or e)[:120] for e in unread[:3]))
    repo = (payload.get("data") or {}).get("repository") or {}
    return {node["number"]: _to_raw(node) for node in repo.values() if node}


def _rest_issues_in_full(numbers: Sequence[int]) -> dict[int, RawIssue]:
    """`issues_in_full` over REST, one issue a call, where GraphQL is refused.

    A number that is not an issue, or a pull request, is absent, as it is from
    the GraphQL answer; any other failure raises `Unavailable`.
    """
    owner, repo = _repository()
    rest = _Rest()
    out: dict[int, RawIssue] = {}
    for n in sorted(set(numbers)):
        node = rest_get(f"repos/{owner}/{repo}/issues/{n}")
        if node is None or "pull_request" in node:
            continue
        out[n] = _rest_to_raw(rest, owner, repo, node)
    return out


def pull_request_for(branch: str) -> tuple[int, str, str] | None:
    """(number, title, body) of the newest pull request from `branch`, any state.

    Any state, because the post-merge hook runs after the local fast-forward
    and before the push that marks the pull request merged.
    """
    query = """query($owner:String!, $repo:String!, $head:String!) {
      repository(owner:$owner, name:$repo) {
        pullRequests(headRefName:$head, first:1, orderBy:{field:CREATED_AT, direction:DESC}) {
          nodes { number title body } } } }"""
    payload = _gh_graphql(query, owner=_repository()[0], repo=_repository()[1], head=branch)
    nodes = (((payload.get("data") or {}).get("repository") or {})
             .get("pullRequests") or {}).get("nodes") or []
    if not nodes:
        return None
    node = nodes[0]
    return node["number"], node.get("title") or "", node.get("body") or ""


def _issue_selects() -> list[dict]:
    """The organisation's single-select issue fields: id, name and options (id
    and name). The one read of `issueFields`: `set_field` and the vocabulary
    check both use it. A field that is not a single-select comes back as an
    empty node and is dropped."""
    payload = _gh_graphql(f"""{{ organization(login:"{profile.organisation()}") {{ issueFields(first:50) {{
      nodes {{ ... on IssueFieldSingleSelect {{ id name options {{ id name }} }} }} }} }} }}""")
    nodes = ((((payload.get("data") or {}).get("organization") or {})
              .get("issueFields") or {}).get("nodes") or [])
    return [f for f in nodes if f and f.get("name")]


def issue_field_names() -> dict[str, tuple[str, ...]]:
    """{field name: option names} of the single-select issue fields. A text field
    is not a key; `vocabulary.TEXT_FIELDS` names those the tooling matches."""
    return {f["name"]: tuple(o["name"] for o in f.get("options") or [])
            for f in _issue_selects()}


def set_field(number: int, field: str, value: str) -> None:
    """Set an issue field by NAME and option NAME.

    The ids are looked up here, per call, rather than written into the
    caller -- the rule this module exists to keep. A name that does not exist
    raises, rather than setting nothing and looking as if it worked.
    """
    chosen = next((f for f in _issue_selects() if f["name"] == field), None)
    if chosen is None:
        raise Unavailable(f"no issue field named {field!r}")
    option = next((o for o in chosen["options"] if o["name"] == value), None)
    if option is None:
        raise Unavailable(f"field {field!r} has no option {value!r}")
    issue = _gh_graphql(f"""{{ repository(owner:"{_repository()[0]}", name:"{_repository()[1]}") {{
      issue(number:{number}) {{ id }} }} }}""")
    issue_id = (((issue.get("data") or {}).get("repository") or {})
                .get("issue") or {}).get("id")
    if not issue_id:
        raise Unavailable(f"#{number} not found")
    _gh_graphql(f"""mutation {{ setIssueFieldValue(input:{{issueId:"{issue_id}",
      issueFields:[{{fieldId:"{chosen['id']}", singleSelectOptionId:"{option['id']}"}}]}})
      {{ clientMutationId }} }}""")


def project_field_options(field: str) -> dict[str, str]:
    """{option name: option id} of the project board's single-select `field`.

    Raises `Unavailable` when the field is absent, and when it cannot be read,
    as for a token that cannot see the project. The two raise alike, and the
    message says which.
    """
    return _project_field(field)[1]


def _project_selects() -> list[dict]:
    """Every single-select field on the project board: id, name and options."""
    payload = _gh_graphql("""query($project:ID!) { node(id:$project) {
      ... on ProjectV2 { fields(first:50) { nodes {
        ... on ProjectV2SingleSelectField { id name options { id name } } } } } } }""",
                          project=_project_id())
    nodes = ((((payload.get("data") or {}).get("node") or {})
              .get("fields") or {}).get("nodes") or [])
    return [f for f in nodes if f and f.get("name")]


def project_field_names() -> dict[str, tuple[str, ...]]:
    """{field name: option names} of the project board's single-select fields.
    An absent field is simply not a key, which `project_field_options` raises on:
    this is for the vocabulary check, which reports an absent one."""
    return {f["name"]: tuple(o["name"] for o in f.get("options") or [])
            for f in _project_selects()}


def _project_field(field: str) -> tuple[str, dict[str, str]]:
    """(field id, {option name: option id}) of a board single-select field."""
    chosen = next((f for f in _project_selects() if f["name"] == field), None)
    if chosen is None or not chosen.get("options"):
        raise Unavailable(f"no {field!r} field on the project")
    return chosen["id"], {o["name"]: o["id"] for o in chosen["options"]}


def pull_requests() -> tuple[RawPullRequest, ...]:
    """Every pull request, in every state, with what the `PR State` writer reads."""
    query = """query($owner:String!, $repo:String!, $cursor:String) {
      repository(owner:$owner, name:$repo) {
        pullRequests(first:100, after:$cursor, states:[OPEN, MERGED, CLOSED]) {
          pageInfo { hasNextPage endCursor }
          nodes { id number state isDraft reviewDecision body headRefOid
                  latestOpinionatedReviews(first:20, writersOnly:true) { nodes { state commit { oid } } }
                  reviewRequests { totalCount } reviews { totalCount } } } } }"""
    out: list[RawPullRequest] = []
    cursor = None
    while True:
        payload = _gh_graphql(query, owner=_repository()[0], repo=_repository()[1], cursor=cursor)
        if "errors" in payload:
            raise Unavailable(str(payload["errors"])[:300])
        block = payload["data"]["repository"]["pullRequests"]
        for n in block["nodes"]:
            if not n:
                continue
            draft, review, reviewers = _ladder_inputs(n)
            out.append(RawPullRequest(
                number=n["number"], node_id=n["id"], state=n.get("state") or "",
                draft=draft, review=review, reviewers=reviewers,
                stale_approval=_graphql_stale_approval(n),
                reviews=(n.get("reviews") or {}).get("totalCount", 0),
                body=n.get("body") or ""))
        if not block["pageInfo"]["hasNextPage"]:
            return tuple(out)
        cursor = block["pageInfo"]["endCursor"]


def board_pull_requests(field: str = PR_STATE) -> tuple[RawBoardItem, ...]:
    """Every pull request on the project board from this application's
    repository, with its value of `field`.

    Every page, because a partial read looks exactly like an absent item --
    which is how "no pull requests are on the board" was once reported when
    three were. Only this application's repository: the board holds every
    repository's pull requests (`board-add.py`), and their numbers overlap, so
    a number alone would match another repository's item.
    """
    query = """query($project:ID!, $cursor:String) { node(id:$project) {
      ... on ProjectV2 { items(first:100, after:$cursor) {
        pageInfo { hasNextPage endCursor }
        nodes { id content { ... on PullRequest { number repository { nameWithOwner } } }
          fieldValues(first:25) { nodes { ... on ProjectV2ItemFieldSingleSelectValue {
            name field { ... on ProjectV2FieldCommon { name } } } } } } } } } }"""
    out: list[RawBoardItem] = []
    mine = "/".join(_repository())
    cursor = None
    while True:
        payload = _gh_graphql(query, project=_project_id(), cursor=cursor)
        if "errors" in payload:
            raise Unavailable(str(payload["errors"])[:300])
        block = (((payload.get("data") or {}).get("node") or {}).get("items")
                 or None)
        if block is None:
            raise Unavailable("the project board could not be read")
        for n in block["nodes"]:
            content = (n or {}).get("content") or {}
            number = content.get("number")
            if number is None:
                continue
            if (content.get("repository") or {}).get("nameWithOwner") != mine:
                continue
            value = next((v.get("name") for v in n["fieldValues"]["nodes"]
                          if v and (v.get("field") or {}).get("name") == field), None)
            out.append(RawBoardItem(number, n["id"], value or None))
        if not block["pageInfo"]["hasNextPage"]:
            return tuple(out)
        cursor = block["pageInfo"]["endCursor"]


def organisation_repositories() -> tuple[str, ...]:
    """Every repository the organisation holds, archived ones aside, by name."""
    names: list[str] = []
    cursor = None
    while True:
        try:
            payload = _gh_graphql("""query($org:String!, $cursor:String) {
              organization(login:$org) {
                repositories(first:100, after:$cursor, isArchived:false) {
                  nodes { name } pageInfo { hasNextPage endCursor } } } }""",
                                  org=profile.organisation(), cursor=cursor)
        except Unavailable as exc:
            raise Unavailable(f"the organisation's repositories: {exc}", transient=exc.transient) from None
        block = (((payload.get("data") or {}).get("organization") or {})
                 .get("repositories"))
        if block is None:
            raise Unavailable("the organisation's repositories could not be read")
        names += [n["name"] for n in block["nodes"] if n]
        if not block["pageInfo"]["hasNextPage"]:
            return tuple(names)
        cursor = block["pageInfo"]["endCursor"]


def open_items(repo: str) -> list[OpenItem]:
    """A repository's open issues and pull requests, each saying whether the
    board holds it."""
    project = _project_id()
    out = []
    for connection, kind in (("issues", "issue"), ("pullRequests", "pull request")):
        cursor = None
        while True:
            try:
                payload = _gh_graphql(f"""query($owner:String!, $repo:String!, $cursor:String) {{
                  repository(owner:$owner, name:$repo) {{
                    {connection}(first:100, after:$cursor, states:OPEN) {{
                      nodes {{ number id projectItems(first:100) {{ nodes {{ project {{ id }} }} }} }}
                      pageInfo {{ hasNextPage endCursor }} }} }} }}""",
                                      owner=profile.organisation(), repo=repo, cursor=cursor)
            except Unavailable as exc:
                # Name the read, so a refused token says which repository it lacks.
                raise Unavailable(f"{repo}'s {connection}: {exc}", transient=exc.transient) from None
            block = (((payload.get("data") or {}).get("repository") or {})
                     .get(connection))
            if block is None:
                raise Unavailable(f"{repo}'s {connection} could not be read")
            for n in block["nodes"]:
                if not n:
                    continue
                projects = {((p or {}).get("project") or {}).get("id")
                            for p in n["projectItems"]["nodes"]}
                out.append(OpenItem(repo, kind, n["number"], n["id"], project in projects))
            if not block["pageInfo"]["hasNextPage"]:
                break
            cursor = block["pageInfo"]["endCursor"]
    return out


def add_to_project(content_id: str) -> str:
    """Put a pull request or issue on the project board; its item id.

    Idempotent: an item already there comes back with its own id rather than a
    duplicate. Raises unless the answer is an item id, because a failed
    mutation yields nothing useful and counting it as added is how "2 added"
    was once reported for two adds that did not happen.
    """
    payload = _gh_graphql("""mutation($project:ID!, $content:ID!) {
      addProjectV2ItemById(input:{projectId:$project, contentId:$content}) {
        item { id } } }""", project=_project_id(), content=content_id)
    item = ((((payload.get("data") or {}).get("addProjectV2ItemById") or {})
             .get("item") or {}).get("id") or "")
    if not item.startswith("PVTI_"):
        raise Unavailable(f"no item came back for {content_id}")
    return item


def set_project_field(item_id: str, field: str, value: str) -> None:
    """Set a project board item's single-select `field` by NAME and option NAME.

    The ids are looked up here, per call, as `set_field` does for an issue
    field. A renamed option raises rather than writing nothing and saying it
    worked.
    """
    field_id, options = _project_field(field)
    if value not in options:
        raise Unavailable(f"field {field!r} has no option {value!r}")
    _gh_graphql("""mutation($project:ID!, $item:ID!, $field:ID!, $option:String!) {
      updateProjectV2ItemFieldValue(input:{projectId:$project, itemId:$item,
        fieldId:$field, value:{singleSelectOptionId:$option}}) {
        projectV2Item { id } } }""",
                project=_project_id(), item=item_id, field=field_id, option=options[value])


def remote_branches(remote: str = "origin") -> tuple[str, ...]:
    """Branch names on the remote.

    **The remote, not the local checkout.** A local branch is one person's
    working state; a branch on the remote is the shared record, and R9 is about
    the relationship between that record and the board. `verify.sh` already
    reports merged locals left behind, which is a different question.

    Raises `Unavailable` rather than returning nothing, for the reason the whole
    module does: no branches and could-not-ask must not read alike.
    """
    try:
        run = run_detached(["git", "ls-remote", "--heads", remote],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"could not list branches on {remote}: {exc}", transient=_blip(exc)) from exc
    if run.returncode != 0:
        raise Unavailable(f"could not list branches on {remote}: "
                          f"{run.stderr.strip()[:200]}", transient=_blip(stderr=run.stderr))
    names = []
    for line in run.stdout.splitlines():
        _, _, ref = line.partition("\t")
        if ref.startswith("refs/heads/"):
            names.append(ref[len("refs/heads/"):])
    return tuple(sorted(names))


def token_days_left() -> int | None:
    """Days until the token `gh` runs on expires; None if it does not, if the
    header is missing, or in a cloud session.

    A countdown rather than a warning under a threshold -- owner, 2026-09-04:
    there is no right number of days to start caring, and a figure that is
    always there needs no decision about when to appear.

    #309: the fine-grained token expires 2026-11-24 and nothing warns. GitHub
    emails 45 days ahead about 2FA and says nothing at all about this, so the
    first symptom would be a command failing in the middle of something else.

    UTC on both sides. The header is UTC and a local `today()` is not, so
    between midnight BST and midnight UTC they are different days and the
    countdown is out by one -- which is exactly when the test caught it.

    **None in a cloud session.** There `gh` runs on the session's own token,
    whose expiry header reads within the hour, not on the machine token
    delphside/tile-lite-elite#309 is about; counting down to it told the
    owner his token expired today when it had been renewed to 2027-02-16
    (2026-12-11). Claude Code sets `CLAUDE_CODE_REMOTE` to `true` in a cloud
    session.
    """
    if os.environ.get("CLAUDE_CODE_REMOTE") == "true":
        return None
    try:
        out = run_detached(["gh", "api", "-i", "user", "--silent"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    for line in (out.stdout + out.stderr).splitlines():
        if line.lower().startswith("github-authentication-token-expiration:"):
            when = line.split(":", 1)[1].strip()
            for fmt in ("%Y-%m-%d %H:%M:%S %Z", "%Y-%m-%d %H:%M:%S UTC"):
                try:
                    expiry = datetime.strptime(when, fmt)
                except ValueError:
                    continue
                return (expiry.date() - datetime.now(timezone.utc).date()).days
    return None


def _graphql_pull_requests(owner: str, repo: str, pr_states: str) -> tuple[list[RawIssue], int]:
    issues: list[RawIssue] = []
    cursor = None
    pages = 0
    while True:
        payload = _gh_graphql(_PR_QUERY % {"pr_states": pr_states},
                              owner=owner, repo=repo, cursor=cursor)
        if "errors" in payload:
            raise Unavailable(str(payload["errors"])[:300])
        block = payload["data"]["repository"]["pullRequests"]
        issues += [_pr_to_raw(n) for n in block["nodes"] if n]
        pages += 1
        if not block["pageInfo"]["hasNextPage"]:
            return issues, pages
        cursor = block["pageInfo"]["endCursor"]


class _Rest:
    """Reads over REST, which a cloud session's proxy lets through where it
    refuses GraphQL. Counts the pages it fetched."""

    PER_PAGE = 100

    def __init__(self) -> None:
        self.pages = 0
        self._lock = threading.Lock()

    def _read(self, path: str, url: str):
        try:
            run = run_detached(["gh", "api", url], capture_output=True, text=True,
                                 timeout=_flow_setting("rest_timeout_seconds"))
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise Unavailable(f"GitHub did not answer: {exc}", transient=_blip(exc)) from exc
        if run.returncode != 0:
            if _not_found(run.stderr):
                raise NotFound(f"GitHub has no {path}: {run.stderr.strip()[:300]}")
            raise Unavailable(f"GitHub refused {path}: {run.stderr.strip()[:300]}", transient=_blip(stderr=run.stderr))
        try:
            data = json.loads(run.stdout)
        except json.JSONDecodeError as exc:
            raise Unavailable(f"GitHub returned no JSON for {path}: {exc}", transient=_blip(exc)) from exc
        with self._lock:
            self.pages += 1
        return data

    def get(self, path: str) -> dict:
        """One object, such as a repository."""
        data = self._read(path, path)
        if not isinstance(data, dict):
            raise Unavailable(f"{path} did not return an object")
        return data

    def items(self, path: str):
        """The items of a list endpoint, a page at a time, so a caller that has
        read enough can stop before the next page is asked for."""
        page = 1
        sep = "&" if "?" in path else "?"
        while True:
            data = self._read(path, f"{path}{sep}per_page={self.PER_PAGE}&page={page}")
            if not isinstance(data, list):
                raise Unavailable(f"{path} did not return a list")
            yield from data
            if len(data) < self.PER_PAGE:
                return
            page += 1

    def list(self, path: str) -> list:
        return list(self.items(path))


def _rest_to_raw(rest: _Rest, owner: str, repo: str, n: dict) -> RawIssue:
    """`_to_raw`'s facts from a REST issue. The sub-issues and both dependency
    directions are separate endpoints, asked only where the issue's own summary
    says there is something to list."""
    base = f"repos/{owner}/{repo}/issues/{n['number']}"
    subs: tuple[RawSubIssue, ...] = ()
    if (n.get("sub_issues_summary") or {}).get("total"):
        subs = tuple(RawSubIssue(s["number"], (s.get("type") or {}).get("name"))
                     for s in rest.list(f"{base}/sub_issues"))
    summary = n.get("issue_dependencies_summary") or {}
    blocked_by = blocks = frozenset()
    blocked_by_elsewhere = blocks_elsewhere = frozenset()
    if summary.get("total_blocked_by"):
        blocked_by, blocked_by_elsewhere = _split_links(
            (_rest_repo(i), i["number"], i.get("title") or "")
            for i in rest.list(f"{base}/dependencies/blocked_by"))
    if summary.get("total_blocking"):
        blocks, blocks_elsewhere = _split_links(
            (_rest_repo(i), i["number"], i.get("title") or "")
            for i in rest.list(f"{base}/dependencies/blocking"))
    parent = None
    if n.get("parent_issue_url"):
        parent = int(n["parent_issue_url"].rstrip("/").split("/")[-1])
    # GraphQL's `value` of a single-select is the option's name.
    # Single-select only, as the GraphQL query reads, so both routes give one snapshot.
    fields = {v["issue_field_name"]: v["single_select_option"]["name"]
              for v in n.get("issue_field_values") or []
              if v.get("issue_field_name") and (v.get("single_select_option") or {}).get("name")}
    return RawIssue(
        number=n["number"], title=n.get("title") or "", state=(n.get("state") or "").upper(),
        body=n.get("body") or "", issue_type=(n.get("type") or {}).get("name"),
        fields=fields, sub_issues=subs, parent=parent,
        milestone=(n.get("milestone") or {}).get("title"),
        labels=frozenset(label["name"] for label in n.get("labels") or []),
        blocked_by=blocked_by, blocks=blocks,
        blocked_by_elsewhere=blocked_by_elsewhere, blocks_elsewhere=blocks_elsewhere,
        created_at=n.get("created_at"), updated_at=n.get("updated_at"),
        closed_at=n.get("closed_at"))


def _rest_review(rest: _Rest, owner: str, repo: str, number: int,
                 head: str | None) -> tuple[str | None, bool]:
    """(decision, approval is stale): GraphQL's `reviewDecision`, from each
    reviewer's latest decisive review, a change requested winning, then
    approval; a dismissed one stands for no decision, and a comment is not a
    decision. The approval is stale where no approving review is of `head`."""
    latest: dict[str, tuple[str, str | None]] = {}
    for r in rest.list(f"repos/{owner}/{repo}/pulls/{number}/reviews"):
        if r.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            latest[(r.get("user") or {}).get("login") or ""] = (r["state"], r.get("commit_id"))
    states = {state for state, _ in latest.values()}
    if "CHANGES_REQUESTED" in states:
        return "CHANGES_REQUESTED", False
    if "APPROVED" in states:
        return "APPROVED", approval_is_stale(
            "APPROVED", head, [c for state, c in latest.values() if state == "APPROVED"])
    return None, False


def _rest_pull_requests(rest: _Rest, owner: str, repo: str, pr_states: str) -> list[RawIssue]:
    wanted = {w.strip() for w in pr_states.strip("[]").split(",")}
    listing = "open" if wanted == {"OPEN"} else "all"
    out = []
    for p in rest.items(f"repos/{owner}/{repo}/pulls?state={listing}"):
        state = "MERGED" if p.get("merged_at") else (p.get("state") or "").upper()
        if state not in wanted:
            continue
        decision, stale = None, False
        if state == "OPEN":
            decision, stale = _rest_review(rest, owner, repo, p["number"],
                                           (p.get("head") or {}).get("sha"))
        reviewers = len(p.get("requested_reviewers") or []) + len(p.get("requested_teams") or [])
        out.append(RawIssue(
            number=p["number"], title=p.get("title") or "", state=state,
            body=p.get("body") or "", issue_type=TYPE_PULL_REQUEST,
            fields={PR_STATE: pr_state(bool(p.get("draft")), decision, reviewers, state, stale)},
            sub_issues=(), parent=None, milestone=(p.get("milestone") or {}).get("title"),
            labels=frozenset(label["name"] for label in p.get("labels") or []),
            created_at=p.get("created_at"), updated_at=p.get("updated_at"),
            closed_at=p.get("closed_at") or p.get("merged_at"),
            head_ref=(p.get("head") or {}).get("ref"),
            bot=(p.get("user") or {}).get("type") == "Bot"))
    return out


def open_pull_requests(repo: str, pr_states: str = "OPEN") -> tuple[RawIssue, ...]:
    """The pull requests of `repo` (`owner/name`), each with its `PR State`.

    Raises `Unavailable` rather than returning nothing: a repository that could
    not be read must not read as one with nothing waiting. Over REST where
    GraphQL is refused.
    """
    owner, _, name = repo.partition("/")
    try:
        return tuple(_graphql_pull_requests(owner, name, pr_states)[0])
    except Refused:
        return tuple(_rest_pull_requests(_Rest(), owner, name, pr_states))


def _graphql_fetch(states: str, with_bodies: bool, with_pull_requests: bool,
                   pr_states: str) -> tuple[list[RawIssue], int]:
    owner, repo = _repository()
    query = _QUERY % {"body": "body" if with_bodies else ""}
    issues: list[RawIssue] = []
    cursor = None
    pages = 0
    while True:
        payload = _gh_graphql(query, owner=owner, repo=repo, cursor=cursor, states=states)
        if "errors" in payload:
            raise Unavailable(str(payload["errors"])[:300])
        block = payload["data"]["repository"]["issues"]
        issues += [_to_raw(n) for n in block["nodes"] if n]
        pages += 1
        if not block["pageInfo"]["hasNextPage"]:
            break
        cursor = block["pageInfo"]["endCursor"]
    if with_pull_requests and states == "OPEN":
        found, more = _graphql_pull_requests(owner, repo, pr_states)
        issues += found
        pages += more
    return issues, pages


def _rest_fetch(states: str, with_bodies: bool, with_pull_requests: bool,
                pr_states: str) -> tuple[list[RawIssue], int]:
    """The same snapshot over REST. **The board's own project fields are not
    here**: they are GraphQL-only. The issue fields (`Type of change`,
    `Decision State`, `Project State`, ...) are what the model reads and REST
    carries them, so nothing the snapshot holds is missing."""
    owner, repo = _repository()
    rest = _Rest()
    listing = [n for n in rest.items(
        f"repos/{owner}/{repo}/issues?state={'open' if states == 'OPEN' else 'closed'}")
        if "pull_request" not in n]
    # Each issue's own reads (sub-issues, dependencies) are independent, so
    # they run `read_workers` at a time; `map` keeps the listing's order and
    # raises the first failed read, which fails the whole fetch.
    with ThreadPoolExecutor(max_workers=_flow_setting("read_workers")) as pool:
        issues = list(pool.map(lambda n: _rest_to_raw(rest, owner, repo, n), listing))
    if not with_bodies:
        issues = [replace(i, body="") for i in issues]
    if with_pull_requests and states == "OPEN":
        issues += _rest_pull_requests(rest, owner, repo, pr_states)
    return issues, rest.pages


def fetch(states: str = "OPEN", with_bodies: bool = True,
          with_pull_requests: bool = True,
          pr_states: str = "OPEN") -> Snapshot:
    """One snapshot of the board.

    Bodies are 2.7s of the 4.6s and 92% of the payload, so a consumer that
    reads no body headings should ask for none.

    Where GraphQL is refused, as a cloud session's proxy refuses it, the
    same snapshot is read over REST. Only a refusal does that: any other
    failure raises `Unavailable`, and so does a refusal REST shares.
    """
    # **Pull requests are not issues.** GraphQL's `issues` connection excludes
    # them, so a snapshot built from it alone contains no `PullRequest` at all
    # -- `classify` never reaches that branch, both PR obligations apply to
    # nothing, and R1 cannot see a review waiting on the owner. Every one of
    # those reads as "nothing to report", which is the defect family this model
    # exists to remove: a consumer asking a source for something it never
    # carried, and taking the silence for good news.
    started = time.time()
    try:
        issues, pages = _graphql_fetch(states, with_bodies, with_pull_requests, pr_states)
    except Refused:
        issues, pages = _rest_fetch(states, with_bodies, with_pull_requests, pr_states)
    return Snapshot(
        issues=tuple(issues),
        started_at=started,
        finished_at=time.time(),
        pages=pages,
        with_bodies=with_bodies,
    )


# --------------------------------------------------------------------------
# a release's reads and writes (moved from `scripts/deliver/lib/github.sh`)
# --------------------------------------------------------------------------
#
# Every call `turpin` makes to GitHub is here, so the tool keeps no GitHub
# code and its tests stub the one command, `gh`. Reads take GraphQL where it is
# allowed and REST where it is refused; a write is REST (the milestone, the
# issue, the Release) except a field, which only GraphQL sets (`set_field`).
# **No read returns a default**: one that could not be made raises
# `Unavailable`, so a gate that cannot see refuses.


def _not_found(stderr: str) -> bool:
    """Whether `gh api` failed because GitHub answered 404."""
    return "HTTP 404" in stderr or "Not Found" in stderr


def rest_get(path: str):
    """One REST GET as JSON. None only when GitHub answers 404; any other
    failure raises `Unavailable`, so *absent* and *unreadable* are never merged."""
    try:
        run = run_detached(["gh", "api", path], capture_output=True, text=True,
                                 timeout=_flow_setting("rest_timeout_seconds"))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"GitHub did not answer: {exc}", transient=_blip(exc)) from exc
    if run.returncode != 0:
        if _not_found(run.stderr):
            return None
        raise Unavailable(f"GitHub refused {path}: {run.stderr.strip()[:300]}", transient=_blip(stderr=run.stderr))
    try:
        return json.loads(run.stdout) if run.stdout.strip() else {}
    except json.JSONDecodeError as exc:
        raise Unavailable(f"GitHub returned no JSON for {path}: {exc}", transient=_blip(exc)) from exc


def rest_patch(path: str, payload: dict) -> None:
    """One REST PATCH with a JSON body. Any failure raises `Unavailable`, `transient` where a retry
    may work; a write that raised changed nothing the caller may rely on."""
    _write_json("PATCH", path, payload)


def rest_list(path: str) -> list:
    """Every item of a REST list endpoint, a hundred to a page. A failure,
    a missing endpoint included, raises `Unavailable`."""
    return _Rest().list(path)


class NoSuch(Exception):
    """The pull request or repository the user named is not there."""


def pull_of(repo: str, raw: dict) -> Pull:
    """A pull request from GitHub's REST form, its files read. A renamed file
    counts under both its names."""
    number = raw["number"]
    changed = []
    for f in rest_list(f"repos/{repo}/pulls/{number}/files"):
        changed += [f["filename"], *([f["previous_filename"]] if f.get("previous_filename") else [])]
    return Pull(repo, number, raw.get("title") or "", tuple(dict.fromkeys(changed)),
                parse_claims(raw.get("body")))


def open_pulls(repo: str, named: bool = False, leaving_out: int | None = None) -> list[Pull]:
    """Every open pull request of `repo` (`owner/name`) with its files, except
    number `leaving_out`, whose files are not read. `named` says the user named
    the repository, so that its absence is `NoSuch`."""
    try:
        raws = rest_list(f"repos/{repo}/pulls?state=open")
    except NotFound as exc:
        if named:
            raise NoSuch(f"there is no repository {repo}, or this token cannot see it") from exc
        raise
    return [pull_of(repo, raw) for raw in raws if raw["number"] != leaving_out]


def _rest_write(method: str, path: str, **fields) -> None:
    """A REST write. A string field goes as text (`-f`), a number or null as
    typed (`-F`), in the order given."""
    args = ["gh", "api", "-X", method, path]
    for key, value in fields.items():
        if value is None or isinstance(value, (int, bool)):
            args += ["-F", f"{key}={'null' if value is None else value}"]
        else:
            args += ["-f", f"{key}={value}"]
    try:
        run = run_detached(args, capture_output=True, text=True,
                             timeout=_flow_setting("rest_timeout_seconds"))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"GitHub did not answer: {exc}", transient=_blip(exc)) from exc
    if run.returncode != 0:
        raise Unavailable(f"GitHub refused {method} {path}: {run.stderr.strip()[:300]}", transient=_blip(stderr=run.stderr))


def _repo_path(tail: str) -> str:
    owner, name = _repository()
    return f"repos/{owner}/{name}/{tail}"


def full_sha(sha: str) -> str:
    """The commit's full 40-character SHA, as GitHub knows it. The runs and statuses
    reads match `head_sha` exactly, so a short SHA would read as a commit with none.
    Only a SHA is taken: a branch or tag name moves, so a verdict read through one
    could judge a commit other than the one later shipped."""
    if not re.fullmatch(r"[0-9a-fA-F]{4,40}", sha):
        raise Unavailable(f"{sha!r} is not a commit SHA: give 4 to 40 hex digits of the commit, "
                          "not a branch or tag name")
    if len(sha) == 40:
        return sha.lower()
    data = rest_get(_repo_path(f"commits/{sha}"))
    full = (data or {}).get("sha") or ""
    if not full.startswith(sha.lower()):
        raise Unavailable(f"no commit {sha} to read CI on")
    return full


def workflow_runs(sha: str, event: str) -> list[dict]:
    """The GitHub Actions runs on a commit started by `event`, newest first, as
    {id, workflow, branch}: `branch` is the branch or tag the run was started on."""
    data = rest_get(_repo_path(f"actions/runs?head_sha={sha}&event={event}&per_page=100"))
    if data is None:
        raise Unavailable(f"no commit {sha[:12]} to read workflow runs on")
    runs = sorted(data.get("workflow_runs", []), key=lambda r: r.get("created_at") or "", reverse=True)
    # GitHub answers an unknown commit with no runs, not an error: ask after the
    # commit itself, which it refuses (HTTP 422, so `rest_get` raises Unavailable),
    # so a SHA it does not know is unreadable, never "no runs".
    if not runs and rest_get(_repo_path(f"commits/{sha}")) is None:
        raise Unavailable(f"no commit {sha[:12]} to read workflow runs on")
    return [{"id": r["id"], "workflow": str(r.get("workflow_id")), "branch": r.get("head_branch")} for r in runs]


def run_jobs(run_id: int) -> list[tuple[str, str]]:
    """(job name, conclusion) for each job of a run's latest attempt, as listed; a job not
    finished is `pending`. Names can repeat (a matrix with a fixed `name:`)."""
    data = rest_get(_repo_path(f"actions/runs/{run_id}/jobs?filter=latest&per_page=100"))
    if data is None:
        raise Unavailable(f"no workflow run {run_id} to read jobs of")
    return [(job["name"], job.get("conclusion") or "pending") for job in data.get("jobs", [])]


def status_conclusions(sha: str, poster: str) -> dict[str, str]:
    """{context: state} of the commit statuses `poster` (a GitHub login) set on a commit,
    the newest of each context: `success`, `failure`, `error` or `pending`. Another
    poster's status is not read."""
    data = rest_get(_repo_path(f"commits/{sha}/statuses?per_page=100"))
    if data is None:
        raise Unavailable(f"no commit {sha[:12]} to read statuses on")
    out: dict[str, str] = {}
    for status in data:     # GitHub lists them newest first
        if (status.get("creator") or {}).get("login") == poster:
            out.setdefault(status["context"], status.get("state") or "pending")
    return out


def milestones() -> list[dict]:
    """Every milestone, open and closed: {number, title, state, description}."""
    return _Rest().list(_repo_path("milestones?state=all"))


def create_milestone(title: str) -> None:
    _rest_write("POST", _repo_path("milestones"), title=title)


def rename_milestone(number: int, title: str, description: str) -> None:
    _rest_write("PATCH", _repo_path(f"milestones/{number}"), title=title, description=description)


def close_milestone(number: int) -> None:
    _rest_write("PATCH", _repo_path(f"milestones/{number}"), state="closed")


def set_milestone(issue: int, milestone: int | None) -> None:
    """Put an issue in a milestone (by its number), or take it out (None)."""
    _rest_write("PATCH", _repo_path(f"issues/{issue}"), milestone=milestone)


def comment_bodies(issue: int) -> list[str]:
    """The full text of every comment on an issue, whenever written."""
    return [c.get("body") or "" for c in _Rest().list(_repo_path(f"issues/{issue}/comments"))]


def add_comment(issue: int, body: str) -> None:
    _rest_write("POST", _repo_path(f"issues/{issue}/comments"), body=body)


def close_issue(issue: int) -> None:
    """Close as completed."""
    _rest_write("PATCH", _repo_path(f"issues/{issue}"), state="closed", state_reason="completed")


def issue_titled(title: str) -> bool:
    """Is there an issue, open or closed, with exactly this title? Every page is
    read; a pull request is listed with the issues and is not one."""
    return any(i.get("title") == title and i.get("pull_request") is None
               for i in _Rest().items(_repo_path("issues?state=all")))


def open_issue_titled(repo: str, title: str) -> dict | None:
    """The open issue of `repo` (`owner/name`) with exactly this title, as
    REST gives it, or None. Pages are read until it is found; a pull request is
    listed with the issues and is not one."""
    for issue in _Rest().items(f"repos/{repo}/issues?state=open"):
        if issue.get("title") == title and issue.get("pull_request") is None:
            return issue
    return None


@dataclass(frozen=True)
class Note:
    """One comment as REST gives it: when it was made, who by, its whole text
    and where to read it."""

    number: int
    created: str
    author: str
    text: str
    url: str


def comments_with_authors(repo: str, number: int, since_iso: str) -> tuple[Note, ...]:
    """The comments on one issue of `repo` (`owner/name`) updated since
    `since_iso`, with their authors and addresses, which `comments_on` does not
    carry. Raises `Unavailable` when a read fails."""
    path = f"repos/{repo}/issues/{number}/comments?since={since_iso}"
    return tuple(Note(number, c.get("created_at") or "", (c.get("user") or {}).get("login") or "",
                      c.get("body") or "", c.get("html_url") or "")
                 for c in _Rest().items(path))


def create_issue(title: str, body: str) -> None:
    _rest_write("POST", _repo_path("issues"), title=title, body=body)


def release_exists(tag: str) -> bool:
    return rest_get(_repo_path(f"releases/tags/{tag}")) is not None


def create_release(tag: str, notes_start_tag: str | None) -> None:
    """The GitHub Release for a pushed tag, its notes generated from the
    previous release tag."""
    owner, name = _repository()
    args = ["gh", "release", "create", tag, "--repo", f"{owner}/{name}", "--verify-tag",
            "--title", tag, "--generate-notes"]
    if notes_start_tag:
        args += ["--notes-start-tag", notes_start_tag]
    try:
        run = run_detached(args, capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"GitHub did not answer: {exc}", transient=_blip(exc)) from exc
    if run.returncode != 0:
        raise Unavailable(f"GitHub refused the Release {tag}: {run.stderr.strip()[:300]}", transient=_blip(stderr=run.stderr))


# --------------------------------------------------------------------------
# the daily sweep's reads and writes (`flow.py`, `board-flow.py`)
# --------------------------------------------------------------------------
#
# **All REST**, so they run from a cloud session whose token GitHub refuses
# GraphQL (implementation.md, *The daily sweep*). Every function takes the
# repository it is about as `owner/name`, because the sweep reads five and
# the module's other readers are about the application's own. A read that could
# not be made raises `Unavailable` naming the call: an item that could not be
# read must never read as one with nothing to report.

# REST's timeline carries no field name or value (checked 2026-11-15), only that
# a field was added, changed or removed.
_FIELD_EVENTS = ("issue_field_added", "issue_field_changed", "issue_field_removed")
_REVIEW_EVENTS = ("review_requested", "review_request_removed", "ready_for_review",
                  "convert_to_draft", "reviewed")


def _field_values(item: dict) -> tuple[dict[str, str], dict[str, int], bool]:
    """(values by field name, ids by field name, whether they could be read).

    A single-select reads as its option's name, any other kind as its value.
    An item that carries no `issue_field_values` at all is *not visible*: an
    empty list means no field is set, the key's absence means nobody can say."""
    raw = item.get("issue_field_values")
    if raw is None:
        return {}, {}, False
    values: dict[str, str] = {}
    ids: dict[str, int] = {}
    for v in raw:
        name = v.get("issue_field_name")
        if not name:
            continue
        if v.get("issue_field_id") is not None:
            ids[name] = v["issue_field_id"]
        option = (v.get("single_select_option") or {}).get("name")
        value = option if option else v.get("value")
        if value is not None and value != "":
            values[name] = str(value)
    return values, ids, True


def _latest(events: Sequence[dict], names: Sequence[str]) -> str | None:
    """The latest time among the timeline events of the given kinds."""
    times = [e.get("submitted_at") or e.get("created_at") for e in events
             if e.get("event") in names]
    times = [t for t in times if t]
    return max(times) if times else None


def _observe_issue(rest: _Rest, repo: str, n: dict) -> Observed:
    base = f"repos/{repo}/issues/{n['number']}"
    values, ids, visible = _field_values(n)
    subs: tuple[RawSubIssue, ...] = ()
    open_packages = 0
    if (n.get("sub_issues_summary") or {}).get("total"):
        listed = rest.list(f"{base}/sub_issues")
        subs = tuple(RawSubIssue(s["number"], (s.get("type") or {}).get("name"))
                     for s in listed)
        open_packages = sum(1 for s in listed
                            if (s.get("type") or {}).get("name") == TYPE_PROJECT
                            and (s.get("state") or "").lower() == "open")
    links: tuple[Link, ...] = ()
    if (n.get("issue_dependencies_summary") or {}).get("total_blocked_by"):
        links = tuple(Link(_rest_repo(i) or repo, i["number"], (i.get("state") or "").lower())
                      for i in rest.list(f"{base}/dependencies/blocked_by"))
    parent = None
    if n.get("parent_issue_url"):
        parent = int(n["parent_issue_url"].rstrip("/").split("/")[-1])
    events = rest.list(f"{base}/timeline")
    milestone = n.get("milestone") or {}
    raw = RawIssue(
        number=n["number"], title=n.get("title") or "", state=(n.get("state") or "").upper(),
        body=n.get("body") or "", issue_type=(n.get("type") or {}).get("name"),
        fields=values, sub_issues=subs, parent=parent, milestone=milestone.get("title"),
        labels=frozenset(label["name"] for label in n.get("labels") or []),
        created_at=n.get("created_at"), updated_at=n.get("updated_at"),
        closed_at=n.get("closed_at"))
    return Observed(repo=repo, raw=raw, fields_visible=visible, field_ids=ids,
                    changed_at=_latest(events, _FIELD_EVENTS), links=links,
                    open_packages=open_packages,
                    milestone_state=(milestone.get("state") or "").lower() or None)


def _observe_pull(rest: _Rest, repo: str, p: dict) -> Observed:
    """A pull request, its `PR State` derived from REST as `_rest_pull_requests`
    does: it is never read from the board (GraphQL only), and never typed."""
    owner, _, name = repo.partition("/")
    decision, stale = _rest_review(rest, owner, name, p["number"],
                                   (p.get("head") or {}).get("sha"))
    reviewers = len(p.get("requested_reviewers") or []) + len(p.get("requested_teams") or [])
    events = rest.list(f"repos/{repo}/issues/{p['number']}/timeline")
    milestone = p.get("milestone") or {}
    raw = RawIssue(
        number=p["number"], title=p.get("title") or "", state="OPEN",
        body=p.get("body") or "", issue_type=TYPE_PULL_REQUEST,
        fields={PR_STATE: pr_state(bool(p.get("draft")), decision, reviewers, "OPEN", stale)},
        sub_issues=(), parent=None, milestone=milestone.get("title"),
        labels=frozenset(label["name"] for label in p.get("labels") or []),
        created_at=p.get("created_at"), updated_at=p.get("updated_at"),
        head_ref=(p.get("head") or {}).get("ref"),
        bot=(p.get("user") or {}).get("type") == "Bot")
    return Observed(repo=repo, raw=raw, pull=True,
                    changed_at=_latest(events, _REVIEW_EVENTS),
                    head_sha=(p.get("head") or {}).get("sha"), draft=bool(p.get("draft")))


def _listed(kind: str, entry: dict, repo: str) -> Observed:
    """An item as its listing shows it: no field, timeline or review read. Enough
    to say it is open and, for a pull request, what it names."""
    raw = RawIssue(
        number=entry["number"], title=entry.get("title") or "", state="OPEN",
        body=entry.get("body") or "", issue_type=(
            TYPE_PULL_REQUEST if kind == "pull" else (entry.get("type") or {}).get("name")),
        fields={}, sub_issues=(), parent=None, milestone=None, labels=frozenset(),
        head_ref=(entry.get("head") or {}).get("ref"))
    return Observed(repo=repo, raw=raw, pull=kind == "pull", fields_visible=False)


def observe(repo: str, only: tuple[str, int] | None = None) -> list[Observed]:
    """Every open issue and pull request of `repo` (`owner/name`) over REST.

    The listings are read first, then each item's own reads (sub-issues,
    dependencies, timeline, reviews) a few at a time: they are independent, and a
    board of a hundred items made one after another took over two minutes. The
    order of the result is the listings'. A failed read names the item.

    Given `only` (a repository and a number), the own reads are made for that
    item alone, and for the pull requests of its repository that name it; every
    other item is as its listing shows it (`fields_visible` false)."""
    listing = _Rest()
    jobs = [("issue", n) for n in listing.items(f"repos/{repo}/issues?state=open")
            if "pull_request" not in n]
    jobs += [("pull", p) for p in listing.items(f"repos/{repo}/pulls?state=open")]

    def wanted(job) -> bool:
        if only is None:
            return True
        if only[0].lower() != repo.lower():
            return False
        kind, entry = job
        if entry["number"] == only[1]:
            return True
        return kind == "pull" and only[1] in pull_names(
            entry.get("title") or "", entry.get("body") or "",
            (entry.get("head") or {}).get("ref"))

    def one(job):
        kind, entry = job
        if not wanted(job):
            return _listed(kind, entry, repo)
        try:
            return (_observe_issue if kind == "issue" else _observe_pull)(_Rest(), repo, entry)
        except Unavailable as exc:
            raise Unavailable(f"{repo}#{entry['number']}: {exc}") from None

    with ThreadPoolExecutor(max_workers=_flow_setting("read_workers")) as pool:
        return list(pool.map(one, jobs))


def comments_of(repo: str, number: int) -> tuple[Comment, ...]:
    """Every comment on an issue or pull request, oldest first."""
    return tuple(Comment((c.get("user") or {}).get("login") or "", c.get("created_at") or "",
                         c.get("body") or "")
                 for c in _Rest().list(f"repos/{repo}/issues/{number}/comments"))


def milestones_of(repo: str) -> tuple[Milestone, ...]:
    """Every milestone of `repo`, open and closed."""
    return tuple(Milestone(m.get("title") or "", (m.get("state") or "").lower(),
                           m.get("closed_at"))
                 for m in _Rest().list(f"repos/{repo}/milestones?state=all"))


def merged_since(repo: str, since_iso: str) -> tuple[MergedPull, ...]:
    """The pull requests merged into the default branch of `repo` since
    `since_iso`, newest first. A pull request counts by when it merged, not by
    when it was last touched. The listing is by last update, which is never
    earlier than the merge, so it is read a page at a time and stopped at the
    first one not updated since: the whole history is never read."""
    return tuple(MergedPull(p["number"], p.get("title") or "", p.get("body") or "", p["merged_at"])
                 for p in _merged_pulls(_Rest(), repo, since_iso)
                 if (p.get("base") or {}).get("ref") == DEFAULT_BRANCH)


def commit_time(repo: str, sha: str) -> str:
    """When a commit was made (its committer date, ISO)."""
    data = rest_get(f"repos/{repo}/commits/{sha}")
    when = ((((data or {}).get("commit") or {}).get("committer") or {}).get("date"))
    if not when:
        raise Unavailable(f"no commit {sha[:12]} in {repo} to date")
    return when


def _write_json(method: str, path: str, payload: dict) -> None:
    """A REST write whose body is JSON, which the issue-field endpoint takes."""
    args = ["gh", "api", "-X", method, path, "--input", "-"]
    try:
        run = run_detached(args, input=json.dumps(payload), capture_output=True, text=True,
                             timeout=_flow_setting("rest_timeout_seconds"))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unavailable(f"GitHub did not answer: {exc}", transient=_blip(exc)) from exc
    if run.returncode != 0:
        raise Unavailable(f"GitHub refused {method} {path}: {run.stderr.strip()[:300]}", transient=_blip(stderr=run.stderr))


def write_issue_field(repo: str, number: int, field_id: int, value: str) -> None:
    """Set an issue field: a single-select by its option's NAME, a text field by
    its text. Issues only: a pull request's value can be written but never
    cleared (docs/1.6), so the sweep never calls this for one."""
    _write_json("POST", f"repos/{repo}/issues/{number}/issue-field-values",
                {"issue_field_values": [{"field_id": field_id, "value": value}]})


def clear_issue_field(repo: str, number: int, field_id: int) -> None:
    """Take a field's value off an issue (204)."""
    _rest_write("DELETE", f"repos/{repo}/issues/{number}/issue-field-values/{field_id}")


def set_issue_type(repo: str, number: int, name: str) -> None:
    _rest_write("PATCH", f"repos/{repo}/issues/{number}", type=name)


def rewrite_body(repo: str, number: int, body: str) -> None:
    _rest_write("PATCH", f"repos/{repo}/issues/{number}", body=body)


def dispatch_workflow(repo: str, workflow_file: str) -> None:
    """Start `workflow_file` (a name under `.github/workflows/`) in `repo` on the
    repository's default branch, which is read first. A repository-scoped REST
    write, so a cloud session's token may make it. Raises `Unavailable` where the
    read or the dispatch is refused or times out."""
    found = rest_get(f"repos/{repo}")
    branch = found.get("default_branch") if isinstance(found, dict) else None
    if not branch:
        raise Unavailable(f"GitHub gave no default branch for {repo}")
    _rest_write("POST", f"repos/{repo}/actions/workflows/{workflow_file}/dispatches",
                ref=branch)
