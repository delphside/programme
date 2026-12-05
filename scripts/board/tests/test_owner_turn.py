"""What waits on the owner, and which thread to ask: the sweep fills `Waiting on`
and `Claimed by` (delphside/programme#303, work package #306).

Written from #306's test boxes and the design's *The model*, *The simple core* and
*Claims* (`records/2.5-changes/process-definition/303-owner-turn/design.md`), not
from the code. Each test is named with the box it proves: `ci1` to `ci5` are the
CI rows of *Technical tests*, `a1` to `a11` the test manager's conditions, and
`tt2` the part of TT2 that CI can show. The world is `world.py`'s."""

from datetime import timedelta
from unittest import mock

from board import flow, turn
from board.model import Comment, classify

from .test_flow import (Flow, INF, OWNER_LOGIN, PRG, SD, THREAD, TLE, D, name)
from .world import NOW, ago

SCOPE = "Scope, Options and Dependencies"
ROWS = ("## Post-deployment checks against requirements\n\n"
        "| Requirement | How the check is done | |\n| --- | --- | --- |\n"
        "| R1 | **owner:** every row of the view says what waits | |\n")
PREVIEW = "## Functional user tests — Preview\n\n"
LINK = "https://claude.ai/code/project/abc123?thread=cmsg_9Zy"
MARKED = "**For the owner:** approve the options on this issue"


class OwnerTurn(Flow):

    def waiting(self, repo, n):
        return self.w.field(repo, n, "Waiting on")

    def turn_of(self, repo, n):
        return self.w.field(repo, n, "Turn")

    def writes_to(self, field):
        return [w for w in self.fields_written() if w[2] == field]

    def owner_box_project(self, n, state="User testing", body=None, **kw):
        body = PREVIEW + "- [ ] **owner** — try the view\n" if body is None else body
        return self.proj(n, state, D(hours=1), body=body, **kw)

    def sources_world(self):
        """One item due on each source of the table, and one near-miss each."""
        self.decision(10, "Asked", D(days=1), title="Which option")
        self.proj(11, "Development", D(days=1), title="Waits on a review")
        self.w.add_pull(TLE, 70, reviewers=1, body="Refs #11", commit_age=D(hours=1))
        self.proj(12, "Development", D(days=1),
                  body="**Next review due:** 2026-11-10 — **owner**\n")
        self.owner_box_project(13)
        self.proj(14, "Post-deployment", D(days=8), body=ROWS)
        self.ticket(15, "New", D(days=1))
        self.req(16, "Triage", D(days=1), ws=None)
        self.req(17, SCOPE, D(days=1), comments=(("a-thread", MARKED, D(hours=3)),))
        # the near misses: nothing is due
        self.proj(20, "Development", D(days=1),
                  body="**Next review due:** 2026-12-30 — **owner**\n")
        self.proj(21, "Scope", D(days=1), body=PREVIEW + "- [ ] **owner** — too early\n")
        self.proj(22, "Post-deployment", D(days=3), body=ROWS)
        self.req(23, SCOPE, D(days=1), comments=(("a-thread", MARKED, D(hours=3)),
                                                 (OWNER_LOGIN, "yes", D(hours=1))))
        self.decision(24, "Decided", D(days=1))

    DUE = {(TLE, 10): "Which option", (TLE, 11): "review PR #70",
           (TLE, 12): "Next review due: 2026-11-10 — owner",
           (TLE, 13): "try the view",
           (TLE, 14): "R1: every row of the view says what waits",
           (SD, 15): "read it", (TLE, 16): "comment first: triage",
           (TLE, 17): "approve the options on this issue"}

    def release_check_world(self, closed_ago, turn="Hold", state="Post-deployment"):
        """A Release Check package whose own release 1.0.0 shipped, and a next
        release 1.1.0 (`closed_ago` before now, or open when None)."""
        self.w = type(self.w)()
        self.proj(1, state, D(days=90), turn=turn, labels=("Release Check",),
                  milestone=("1.0.0", "closed"))
        self.w.add_milestone(TLE, "1.0.0", "closed", D(days=100))
        if closed_ago is None:
            self.w.add_milestone(TLE, "1.1.0", "open")
        else:
            self.w.add_milestone(TLE, "1.1.0", "closed", closed_ago)

    # -- the CI rows ------------------------------------------------------

    def test_ci1_each_source_makes_turn_owner_and_writes_its_waiting_on_only_while_due(self):
        """R2: a source due sets `Turn` = `Owner` and its text, whatever role holds
        the phase; the near misses (a future date, a box at Scope, day 3 of the
        post-deployment row, an answered comment, a decided decision) stay quiet."""
        self.sources_world()
        self.go()
        for (repo, n), text in self.DUE.items():
            self.expect(f"#{n} turn", "Owner", self.turn_of(repo, n))
            self.expect(f"#{n} waiting on", text, self.waiting(repo, n))
        for n in (20, 21, 22, 23, 24):
            self.expect(f"#{n} not waiting", (None, True),
                        (self.waiting(TLE, n), self.turn_of(TLE, n) != "Owner"))

    def test_ci2_each_sources_clearing_event_clears_both_fields(self):
        """R3, R4: the box ticked, the decision moved to Claude, the review given,
        the next date written, the row filled, the state moved and the owner's
        reply each take `Owner` and `Waiting on` off; the holder's value returns."""
        self.sources_world()
        self.go()
        for (repo, n) in self.DUE:
            self.expect(f"#{n} was waiting", True, self.waiting(repo, n) is not None)
        w = self.w
        w.issues[(TLE, 10)]["_fields"]["Decision State"] = "Feedback Provided"
        w.pulls[(TLE, 70)].update(requested_reviewers=[], _review="APPROVED")
        w.issues[(TLE, 12)]["body"] = "**Next review due:** 2026-12-30 — **owner**\n"
        w.issues[(TLE, 13)]["body"] = PREVIEW + "- [x] **owner** — try the view\n"
        w.issues[(TLE, 14)]["body"] = ROWS.replace("| |\n", "| passed |\n")
        w.issues[(SD, 15)]["_fields"]["Ticket State"] = "Closed"
        w.issues[(TLE, 16)]["_fields"]["Workstream"] = "Tooling"
        w.issues[(TLE, 17)]["_comments"].append(
            {"user": {"login": OWNER_LOGIN}, "body": "approved", "created_at": ago(minutes=1)})
        self.go()
        for (repo, n) in self.DUE:
            self.expect(f"#{n} waiting on cleared", None, self.waiting(repo, n))
            self.expect(f"#{n} not the owner's", True, self.turn_of(repo, n) != "Owner")

    def test_ci3_an_owner_with_no_due_source_is_rewritten_never_left_blank(self):
        """R6: a thread's `Owner` with nothing behind it becomes the holder's value,
        or a `Hold` with a valid reason."""
        self.req(1, SCOPE, D(days=1), turn="Owner",
                 comments=(("a-thread", "Please approve X", D(hours=1)),))
        self.proj(2, "Deployment", D(days=1), turn="Owner", milestone=("1.0.0", "open"))
        self.go()
        self.expect("the holder's", "Claude", self.turn_of(TLE, 1))
        self.expect("a valid hold", "Hold", self.turn_of(TLE, 2))

    def test_ci4_two_due_sources_show_the_first_and_one_more_and_a_long_text_is_cut(self):
        """F3: a decision and a box are due: the decision's title, `(+1 more)`."""
        self.decision(1, "Asked", D(days=1), title="Which option")
        self.w.issues[(TLE, 1)]["body"] = "**Next review due:** 2026-11-10 — **owner**\n"
        self.go()
        self.expect("first, then the count", "Which option (+1 more)", self.waiting(TLE, 1))

    def test_ci5_the_sweep_writes_the_role_alone_on_an_unclaimed_item_and_keeps_a_threads_link(self):
        """R5: an unclaimed item gets its holding role; a thread's link under the
        same role is never touched."""
        self.proj(1, "Development", D(days=1))
        self.w.add_issue(TLE, 2, "Project", since=D(days=1),
                         fields={"Project State": "Development", "Workstream": "Tooling",
                                 "Turn": "Claude", "Route": "Production Release",
                                 "Claimed by": f"technical-lead {LINK}"})
        self.go()
        self.expect("role alone", "technical-lead", self.w.field(TLE, 1, "Claimed by"))
        self.expect("the link is kept", f"technical-lead {LINK}",
                    self.w.field(TLE, 2, "Claimed by"))
        self.expect("one write", [(TLE, 1, "Claimed by", "technical-lead")],
                    self.writes_to("Claimed by"))

    def test_ci5_a_part_holders_claim_is_kept_and_a_role_left_is_replaced(self):
        """C8: at `Design and Test Approach` the test manager has a part, so a claim
        of its is not rewritten to the design authority; a role with no part is."""
        for n, role in ((1, "test-manager"), (2, "technical-lead")):
            self.w.add_issue(TLE, n, "Project", since=D(days=1),
                             fields={"Project State": "Design and Test Approach",
                                     "Workstream": "Tooling", "Turn": "Claude",
                                     "Claimed by": f"{role} {LINK}"})
        self.go()
        self.expect("the part-holder's kept", f"test-manager {LINK}",
                    self.w.field(TLE, 1, "Claimed by"))
        self.expect("a role with no part replaced", "design-authority",
                    self.w.field(TLE, 2, "Claimed by"))

    def test_a_stale_claim_is_offered_only_where_a_thread_holds_it(self):
        """C4: a claim of a role alone has no thread to offer the item to."""
        for n, claim in ((1, "technical-lead"), (2, f"technical-lead {LINK}")):
            self.w.add_issue(TLE, n, "Project", since=D(days=9),
                             fields={"Project State": "Development", "Workstream": "Tooling",
                                     "Turn": "Claude", "Route": "Production Release",
                                     "Claimed by": claim})
        sweep = self.survey()
        got = {v.obs.raw.number: v.offered for v in sweep.verdicts}
        self.expect("role alone is not offered", {1: False, 2: True}, got)

    def test_a_list_cuts_a_boxs_text_at_60_and_waiting_on_does_not(self):
        """C6: `board-actions.py` shows 60 characters of a box; `Waiting on`, more."""
        import os
        os.environ["BOARD_REPOSITORY"] = TLE
        text = "confirm " + "the long wording " * 5
        self.owner_box_project(1, body=PREVIEW + f"- [ ] **owner** — {text}\n")
        self.go()
        self.expect("the field holds it whole", text.strip(), self.waiting(TLE, 1))
        out = self.actions("--quick", "--no-colour").out
        self.expect("the list cuts it", (True, False), (text[:60] in out, text[:61] in out))

    # -- the test manager's conditions -----------------------------------

    def test_a1_a_failed_reader_keeps_its_items_fields_and_the_run_exits_2_then_recovers(self):
        """A1: the comment read of #1 fails. #1 keeps `Owner` and its `Waiting on`,
        #2 is still judged and written, the exit is 2; the next run, with the
        read back, writes the right values."""
        self.req(1, SCOPE, D(days=1), turn="Owner",
                 comments=(("a-thread", MARKED, D(hours=3)),))
        self.w.issues[(TLE, 1)]["_fields"]["Waiting on"] = "an older ask"
        self.decision(2, "Asked", D(days=1), title="Which option")
        self.w.fail_reads["issues/1/comments"] = "HTTP 502"
        first = self.go()
        self.expect("exit 2", 2, first.code)
        self.expect("#1 as it was", ("Owner", "an older ask"),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))
        self.expect("no Turn or Waiting on write to #1", [],
                    [w for w in self.fields_written()
                     if w[1] == 1 and w[2] in ("Turn", "Waiting on")])
        self.expect("#2 written", ("Owner", "Which option"),
                    (self.turn_of(TLE, 2), self.waiting(TLE, 2)))
        self.expect("the failure is named", True, "reading comment" in first.err)
        del self.w.fail_reads["issues/1/comments"]
        second = self.go()
        self.expect("exit 0 or 1", True, second.code in (0, 1))
        self.expect("right values", ("Owner", "approve the options on this issue"),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))

    def test_a1_an_unreadable_source_never_clears_an_owner(self):
        """A1: nothing is due among what could be read, and the comment read fails:
        the `Owner` and the text stay."""
        self.req(1, SCOPE, D(days=1), turn="Owner")
        self.w.issues[(TLE, 1)]["_fields"]["Waiting on"] = "an older ask"
        self.w.fail_reads["issues/1/comments"] = "HTTP 502"
        self.expect("exit 2", 2, self.go().code)
        self.expect("kept", ("Owner", "an older ask"),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))

    def test_a2_a_failing_comment_or_state_reader_leaves_a_due_box_and_decision_as_before(self):
        """A2: with the comment reader failing, then the owner-held-state reader
        failing, a due owner box and a due decision set `Turn` and `Waiting on`
        exactly as a run with every reader working does."""
        def build():
            self.w = type(self.w)()
            self.decision(1, "Asked", D(days=1), title="Which option")
            self.owner_box_project(2)
            self.req(3, SCOPE, D(days=1), comments=(("a-thread", MARKED, D(hours=3)),))
            self.ticket(4, "New", D(days=1), repo=TLE)

        def values():
            return {n: (self.turn_of(TLE, n), self.waiting(TLE, n)) for n in (1, 2)}

        build()
        self.expect("a clean run", True, self.go().code in (0, 1))
        clean = values()
        self.expect("both are his", ("Owner", "Which option"), clean[1])

        build()
        for n in (1, 2, 3):
            self.w.fail_reads[f"issues/{n}/comments"] = "HTTP 502"
        run = self.go()
        self.expect("comment reader failing: exit 2", 2, run.code)
        self.expect("comment reader failing: as before", clean, values())

        build()
        def unreadable(issue, facts):
            raise turn.Unavailable("the state could not be read")

        broken = tuple((n, unreadable) if n == "state" else (n, r) for n, r in turn.SOURCES)
        with mock.patch.object(turn, "SOURCES", broken):
            run = self.go()
        self.expect("state reader failing: exit 2", 2, run.code)
        self.expect("state reader failing: as before", clean, values())

    def test_a3_a_second_run_with_nothing_changed_writes_nothing_and_a_failed_write_is_made_next(self):
        """A3: the ledger is all that is carried between runs."""
        self.sources_world()
        self.go()
        self.w.log.clear()
        self.go()
        self.expect("nothing written to an item", [], self.fields_written())
        self.w = type(self.w)()
        self.decision(1, "Asked", D(days=1), title="Which option")
        self.w.refuse_writes.add("issue-field-values")
        self.expect("a refused write fails the run", 2, self.go().code)
        self.expect("and leaves the old value", None, self.waiting(TLE, 1))
        self.w.refuse_writes.clear()
        self.go()
        self.expect("the next run makes it", ("Owner", "Which option", "owner"),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1),
                     self.w.field(TLE, 1, "Claimed by")))

    def test_a4_an_ask_that_fits_no_other_source_written_as_a_plain_owner_box_shows(self):
        """A4: a plain **owner** box at a step where boxes are due is a record like
        any other, and is listed by `board-actions.py`."""
        import os
        os.environ["BOARD_REPOSITORY"] = TLE
        self.owner_box_project(1, body=PREVIEW + "- [ ] **owner** — confirm the wording\n")
        self.go()
        self.expect("on the view", ("Owner", "confirm the wording"),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))
        self.expect("and on the list", True,
                    "confirm the wording" in self.actions("--quick", "--no-colour").out)

    def test_a5_a_box_after_an_unticked_box_is_not_due_until_the_earlier_is_ticked(self):
        """A5, F1: only the first unticked box of a section is due; a box in
        another section is not held back by it."""
        body = (PREVIEW + "- [ ] **Claude** — deploy the preview\n"
                "- [ ] **owner** — try it\n\n## Test approach\n\n"
                "- [x] **Claude** — written\n- [ ] **owner** — approve\n")
        self.proj(1, "User testing", D(hours=1), body=body)
        self.go()
        self.expect("the second box waits; the next section's does not",
                    ("Owner", "approve"), (self.turn_of(TLE, 1), self.waiting(TLE, 1)))
        issue = self.w.issues[(TLE, 1)]
        issue["body"] = body.replace("- [ ] **Claude** — deploy", "- [x] **Claude** — deploy")
        self.go()
        self.expect("ticking the earlier makes it due", "try it (+1 more)", self.waiting(TLE, 1))
        issue["body"] = issue["body"].replace("- [ ] **owner** — approve", "- [x] **owner** — approve")
        self.go()
        self.expect("and the only wait", "try it", self.waiting(TLE, 1))

    def test_a6_a_due_source_sets_owner_while_a_thread_holds_and_clearing_returns_the_holder(self):
        """A6, F2: `Owner` wins while a thread holds the phase; when the source
        clears, `Turn` is the holder's value, or `Hold` with a valid reason, and
        never blank."""
        self.proj(1, "Development", D(days=1), turn="Claude",
                  body="**Next review due:** 2026-11-10 — **owner**\n")
        self.proj(2, "Deployment", D(days=1), turn="Hold", milestone=("1.0.0", "open"),
                  body="## Deployment\n\n- [ ] **owner** — approve the release\n")
        self.go()
        self.expect("owner wins", ("Owner", "Owner"),
                    (self.turn_of(TLE, 1), self.turn_of(TLE, 2)))
        self.w.issues[(TLE, 1)]["body"] = "**Next review due:** 2026-12-30 — **owner**\n"
        self.w.issues[(TLE, 2)]["body"] = "## Deployment\n\n- [x] **owner** — approve the release\n"
        self.go()
        self.expect("the holder's, or a valid Hold", ("Claude", "Hold"),
                    (self.turn_of(TLE, 1), self.turn_of(TLE, 2)))
        self.expect("never blank", (None, None), (self.waiting(TLE, 1), self.waiting(TLE, 2)))

    def test_a6_a_threads_hold_comes_back_when_the_source_that_overrode_it_clears(self):
        """A6, C1: a thread's `Hold` on a state that implies none (its reason, a
        linked open issue, holds) is overridden by a due source and restored
        once the source clears, and is never reported as an invalid hold."""
        dep = "\n## Dependencies and related work\n\nWaits on #50\n"
        due = "**Next review due:** 2026-11-10 — **owner**\n"
        later = "**Next review due:** 2026-12-30 — **owner**\n"
        self.proj(50, "Development", D(days=1))
        self.proj(1, "Development", D(days=1), turn="Hold", body=due + dep)
        self.go()
        self.expect("owner wins", "Owner", self.turn_of(TLE, 1))
        self.w.issues[(TLE, 1)]["body"] = later + dep
        self.go()
        self.expect("the Hold is back", ("Hold", None),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))
        self.expect("and no report of an invalid hold", [],
                    [a for a in self.verdict(TLE, 1).attention if a.kind == flow.INVALID_HOLD])
        self.go()
        self.expect("it stays", "Hold", self.turn_of(TLE, 1))
        self.w.issues[(TLE, 1)]["body"] = later
        self.go()
        self.expect("its reason gone, the holder's", "Claude", self.turn_of(TLE, 1))

    def test_k1_an_owner_override_restores_hold_only_for_a_hold_a_thread_set(self):
        """K1, K3: an item the holder had (`Claude`, a reason that would hold it) goes
        Owner and back to Claude, never to Hold; a thread's `Hold` goes Owner and
        back to Hold, and the ledger says what the sweep wrote."""
        dep = "\n## Dependencies and related work\n\nWaits on #50\n"
        due = "**Next review due:** 2026-11-10 — **owner**\n"
        later = "**Next review due:** 2026-12-30 — **owner**\n"
        self.proj(50, "Development", D(days=1))
        self.proj(1, "Development", D(days=1), turn="Claude", body=due + dep)
        self.proj(2, "Development", D(days=1), turn="Hold", body=due + dep)
        self.go()
        self.expect("both Owner", ("Owner", "Owner"), (self.turn_of(TLE, 1), self.turn_of(TLE, 2)))
        ledger = flow.parse_ledger(self.w.pinned_body())
        self.expect("only the thread's hold is stood in for", (False, True),
                    (ledger[name(TLE, 1)].hold, ledger[name(TLE, 2)].hold))
        for n in (1, 2):
            self.w.issues[(TLE, n)]["body"] = later + dep
        self.go()
        self.expect("Claude's item is Claude's again, the thread's is held",
                    ("Claude", "Hold"), (self.turn_of(TLE, 1), self.turn_of(TLE, 2)))
        ledger = flow.parse_ledger(self.w.pinned_body())
        self.expect("the ledger says what the sweep wrote", ("Hold", True),
                    (ledger[name(TLE, 2)].turn, ledger[name(TLE, 2)].hold))
        self.go()
        self.expect("and it stays", ("Claude", "Hold"),
                    (self.turn_of(TLE, 1), self.turn_of(TLE, 2)))
        self.w.issues[(TLE, 2)]["body"] = later
        self.go()
        self.expect("the reason gone, the holder's", "Claude", self.turn_of(TLE, 2))

    HOLD_DEP = "\n## Dependencies and related work\n\nWaits on #50\n"
    HOLD_DUE = "**Next review due:** 2026-11-10 — **owner**\n"
    HOLD_LATER = "**Next review due:** 2026-12-30 — **owner**\n"

    def overridden_hold(self):
        """A thread's `Hold` that a due recurrence overrode: the ledger stands in."""
        self.proj(50, "Development", D(days=1))
        self.proj(1, "Development", D(days=1), turn="Hold",
                  body=self.HOLD_DUE + self.HOLD_DEP)
        self.go()
        self.expect("overridden", "Owner", self.turn_of(TLE, 1))
        self.expect("the ledger stands in", True,
                    flow.parse_ledger(self.w.pinned_body())[name(TLE, 1)].hold)

    def ledger_h(self):
        """The ledger's `h` for #1, as the pinned issue holds it."""
        return flow.parse_ledger(self.w.pinned_body())[name(TLE, 1)].hold

    def test_k7_a_failed_read_while_the_reason_is_briefly_invalid_keeps_the_stand_in(self):
        """K1: with a read failing and nothing read due, the ledger keeps what it
        held (`h`), though the reason is invalid for one run; the next run, with
        the reason and the read back, brings the `Hold` back."""
        self.overridden_hold()
        self.w.issues[(TLE, 1)]["body"] = self.HOLD_LATER
        self.w.fail_reads["issues/1/comments"] = "HTTP 502"
        self.expect("exit 2", 2, self.go().code)
        self.expect("`Turn` kept", "Owner", self.turn_of(TLE, 1))
        self.expect("the ledger's `h` kept", True, self.ledger_h())
        self.w.fail_reads.clear()
        self.w.issues[(TLE, 1)]["body"] = self.HOLD_LATER + self.HOLD_DEP
        self.go()
        self.expect("the Hold is back", "Hold", self.turn_of(TLE, 1))

    def test_k8_a_refused_write_keeps_the_stand_in_the_ledger_held(self):
        """K1: the write that takes the `Owner` off is refused while the reason is
        invalid: the board still holds `Owner`, so the ledger keeps `h`; the next
        run, the reason back and the write allowed, brings the `Hold` back."""
        self.overridden_hold()
        self.w.issues[(TLE, 1)]["body"] = self.HOLD_LATER
        self.w.refuse_writes.add("fakeorg/tile-lite-elite/issues/1")
        self.expect("exit 2", 2, self.go().code)
        self.expect("`Turn` as it was", "Owner", self.turn_of(TLE, 1))
        self.expect("the ledger's `h` kept", True, self.ledger_h())
        self.w.refuse_writes.clear()
        self.w.issues[(TLE, 1)]["body"] = self.HOLD_LATER + self.HOLD_DEP
        self.go()
        self.expect("the Hold is back", "Hold", self.turn_of(TLE, 1))

    def test_k2_a_hold_on_a_state_of_the_owners_comes_back_when_another_source_clears(self):
        """K2: a thread's valid `Hold` on a Triage requirement with no workstream, and
        on an owner-held Ticket state, overridden by a marked comment, is `Hold`
        again once the comment is answered, not `Owner` asking him to triage."""
        import os
        os.environ["BOARD_REPOSITORY"] = TLE
        dep = "## Dependencies and related work\n\nWaits on #50\n"
        self.proj(50, "Development", D(days=1))
        marked = (("a-thread", MARKED, D(hours=3)),)
        self.req(1, "Triage", D(days=1), ws=None, turn="Hold", body=dep, comments=marked)
        self.ticket(2, "New", D(days=1), repo=TLE, turn="Hold", body=dep, comments=marked)
        self.go()
        self.expect("overridden", ("Owner", "Owner"),
                    (self.turn_of(TLE, 1), self.turn_of(TLE, 2)))
        for key in ((TLE, 1), (TLE, 2)):
            self.w.issues[key]["_comments"].append(
                {"user": {"login": OWNER_LOGIN}, "body": "ok", "created_at": ago(minutes=1)})
        self.go()
        self.expect("held again", (None, None, "Hold", "Hold"),
                    (self.waiting(TLE, 1), self.waiting(TLE, 2),
                     self.turn_of(TLE, 1), self.turn_of(TLE, 2)))

    def test_k6_a_comment_with_the_cloud_footer_is_not_the_owners_answer(self):
        """K6: a session posting through the owner's account neither clears a marked
        comment nor has its own marked comment ignored."""
        foot = "\n\n_Generated by [Claude Code](https://claude.ai/code/session_1)_"
        self.req(1, SCOPE, D(days=1), comments=(
            ("a-thread", MARKED, D(hours=3)), (OWNER_LOGIN, "working on it" + foot, D(hours=1))))
        self.req(2, SCOPE, D(days=1), comments=((OWNER_LOGIN, MARKED + foot, D(hours=1)),))
        self.req(3, SCOPE, D(days=1), comments=(
            ("a-thread", MARKED, D(hours=3)), (OWNER_LOGIN, "yes", D(hours=1))))
        self.go()
        self.expect("not cleared by the session; the session's mark counts; his reply clears",
                    ("approve the options on this issue", "approve the options on this issue", None),
                    tuple(self.waiting(TLE, n) for n in (1, 2, 3)))

    def test_a6_a_valid_thread_hold_keeps_a_state_of_the_owners_from_waiting_on_him(self):
        """C2: a Triage Requirement with no workstream, held by a thread for a valid
        reason, is not waiting on the owner; the sweep and the list agree."""
        import os
        os.environ["BOARD_REPOSITORY"] = TLE
        dep = "## Dependencies and related work\n\nWaits on #50\n"
        self.proj(50, "Development", D(days=1))
        self.req(1, "Triage", D(days=1), ws=None, turn="Hold", body=dep)
        self.req(2, "Triage", D(days=1), ws=None)
        self.go()
        self.expect("held: not the owner's", (None, "Hold"),
                    (self.waiting(TLE, 1), self.turn_of(TLE, 1)))
        self.expect("unheld: his", "comment first: triage", self.waiting(TLE, 2))
        out = self.actions("--quick", "--no-colour").out
        self.expect("the list agrees", (False, True), ("#1 " in out, "#2 " in out))

    def test_a7_waiting_on_follows_the_tables_order_not_the_order_the_sources_were_read(self):
        """A7, F3: with the sources given in reverse order, the first shown is
        still the decision's."""
        self.decision(1, "Asked", D(days=1), title="Which option")
        self.w.issues[(TLE, 1)]["body"] = "**Next review due:** 2026-11-10 — **owner**\n"
        self.w.issues[(TLE, 1)]["_comments"] = [
            {"user": {"login": "a-thread"}, "body": MARKED, "created_at": ago(hours=1)}]
        with mock.patch.object(turn, "SOURCES", tuple(reversed(turn.SOURCES))):
            self.go()
        self.expect("the table's first, and two more", "Which option (+2 more)",
                    self.waiting(TLE, 1))
        with mock.patch.object(turn, "SOURCES", tuple(reversed(turn.SOURCES))):
            records = self.verdict(TLE, 1).waits
        self.expect("and the records in its order", ["decision", "recurrence", "comment"],
                    [w.source for w in records])

    def test_a8_a_field_of_120_characters_with_its_suffix_is_not_cut_and_121_is_cut_to_120(self):
        """A8, limits: the cap includes the `(+N more)` suffix, which is kept."""
        suffix = " (+1 more)"
        for length, cut in ((120 - len(suffix), False), (121 - len(suffix), True)):
            self.w = type(self.w)()
            title = "T" * length
            self.decision(1, "Asked", D(days=1), title=title)
            self.w.issues[(TLE, 1)]["body"] = "**Next review due:** 2026-11-10 — **owner**\n"
            self.go()
            got = self.waiting(TLE, 1)
            self.expect(f"{length}+suffix: length", 120, len(got))
            self.expect(f"{length}+suffix: suffix kept", True, got.endswith(suffix))
            self.expect(f"{length}+suffix: cut", cut, "…" in got)
        self.w = type(self.w)()
        self.decision(1, "Asked", D(days=1), title="U" * 121)
        self.go()
        self.expect("no suffix: 121 is cut to 120", ("…", 120),
                    (self.waiting(TLE, 1)[-1], len(self.waiting(TLE, 1))))

    def test_a9_the_post_deployment_row_is_due_on_day_7_and_a_release_checks_from_its_close(self):
        """A9: day 6 no, day 7 yes; a `Release Check` package: not before its
        milestone closes, due from the close."""
        self.proj(1, "Post-deployment", D(days=6), body=ROWS)
        self.proj(2, "Post-deployment", D(days=7), body=ROWS)
        self.go()
        self.expect("day 6 and day 7", (None, "R1: every row of the view says what waits"),
                    (self.waiting(TLE, 1), self.waiting(TLE, 2)))
        self.release_check_world(None, turn=None)
        self.w.issues[(TLE, 1)]["body"] = ROWS
        self.go()
        self.expect("release open: not due", None, self.waiting(TLE, 1))
        self.release_check_world(D(days=1), turn=None)
        self.w.issues[(TLE, 1)]["body"] = ROWS
        self.go()
        self.expect("from the close", ("Owner", "R1: every row of the view says what waits"),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))
        self.proj(5, "Post-deployment", D(days=9),
                  body=ROWS.replace("| |\n", "| passed |\n"))
        self.go()
        self.expect("an answered row is not due", None, self.waiting(TLE, 5))

    def test_a9_an_owner_row_is_due_at_once_at_project_closedown(self):
        """A9, C10: at `Project Closedown` the 7 days are over, so an unanswered
        row is due however recently the item arrived."""
        self.proj(1, "Project Closedown", D(hours=2), body=ROWS)
        self.go()
        self.expect("due", ("Owner", "R1: every row of the view says what waits"),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))

    def test_a10_a_reply_from_another_leaves_a_marked_comment_due_and_the_marker_must_open_it(self):
        """A10, R4, F4: only the owner's comment answers; the marker is on the
        first line."""
        self.req(1, SCOPE, D(days=1), comments=(("a-thread", MARKED, D(hours=3)),
                                                ("another-thread", "noted", D(hours=1))))
        self.req(2, SCOPE, D(days=1), comments=(
            ("a-thread", "Thinking about it.\n" + MARKED, D(hours=3)),))
        self.req(3, SCOPE, D(days=1), comments=(("a-thread", "  " + MARKED, D(hours=3)),
                                                (OWNER_LOGIN, "ok", D(hours=1))))
        self.go()
        self.expect("a non-owner reply leaves it due", ("Owner", "approve the options on this issue"),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))
        self.expect("a later line is no source", (None, "Claude"),
                    (self.waiting(TLE, 2), self.turn_of(TLE, 2)))
        self.expect("his reply answers it", (None, "Claude"),
                    (self.waiting(TLE, 3), self.turn_of(TLE, 3)))

    def test_a11_a_changed_holding_role_replaces_a_claim_naming_the_old_one(self):
        """A11, R5: the claim names the design authority and its thread, and the
        item is now the technical lead's; the new role stands alone."""
        self.w.add_issue(TLE, 1, "Project", since=D(days=1),
                         fields={"Project State": "Development", "Workstream": "Tooling",
                                 "Turn": "Claude", "Route": "Production Release",
                                 "Claimed by": f"design-authority {LINK}"})
        self.go()
        self.expect("replaced", "technical-lead", self.w.field(TLE, 1, "Claimed by"))

    def test_a11_pull_claim_reads_a_project_thread_link_and_a_session_link(self):
        """A11: both forms of a thread's link."""
        self.expect("project thread", f"author {LINK}",
                    str(flow.pull_claim(f"Refs #1\n\nhttps://claude.ai/code/x\n{LINK}\n")))
        self.expect("session", f"author {THREAD}", str(flow.pull_claim(f"{THREAD}\n")))
        self.expect("the last", f"author {THREAD}", str(flow.pull_claim(f"{LINK}\n{THREAD}\n")))
        self.expect("none", None, flow.pull_claim("no link"))

    def test_a11_board_actions_and_the_sweep_report_the_same_owner_waits(self):
        """A11, T1: given the same world, the list and the sweep name the same
        items, each with its first record and the count of the rest."""
        import os
        os.environ["BOARD_REPOSITORY"] = TLE
        self.decision(1, "Asked", D(days=2), title="Which option")
        self.w.issues[(TLE, 1)]["body"] = "**Next review due:** 2026-11-10 — **owner**\n"
        self.owner_box_project(2)
        self.proj(3, "Development", D(days=1), title="Reviewed")
        self.w.add_pull(TLE, 70, reviewers=1, body="Refs #3", commit_age=D(hours=1))
        self.req(4, SCOPE, D(days=1), comments=(("a-thread", MARKED, D(hours=3)),))
        self.req(5, SCOPE, D(days=1))
        self.proj(6, "Development", D(days=1))
        self.req(7, "Triage", D(days=1), ws=None, turn="Hold",
                 body="## Dependencies and related work\n\nWaits on #6\n")
        self.req(8, "Triage", D(days=1), ws=None)
        self.go()
        sweep = self.survey()
        out = self.actions("--quick", "--no-colour").out
        listed = {int(line.split()[0][1:]) for line in out.splitlines()
                  if line.startswith("  #")}
        swept = {v.obs.raw.number for v in sweep.verdicts if v.waits}
        self.expect("the same items", swept, listed)
        for v in sweep.verdicts:
            if v.waits:
                text = turn.waiting_text(v.waits)
                first = v.waits[0]
                more = f" (+{len(v.waits) - 1} more)" if len(v.waits) > 1 else ""
                self.expect(f"#{v.obs.raw.number} the same first record",
                            True, f"{first.said or first.asked}{more}" in out)
                if not v.obs.pull:
                    self.expect(f"#{v.obs.raw.number} Waiting on", text,
                                self.w.field(TLE, v.obs.raw.number, "Waiting on"))

    # -- more of the design ----------------------------------------------

    def test_a_pull_request_awaiting_review_shows_on_each_issue_it_names(self):
        """The sources table: `review PR #N` on every issue a `Refs` names."""
        self.proj(1, "Development", D(days=1))
        self.proj(2, "Development", D(days=1))
        self.w.add_pull(TLE, 70, reviewers=1, body="Refs #1\nRefs #2", commit_age=D(hours=1))
        self.w.add_pull(TLE, 71, draft=True, body="Refs #2", commit_age=D(hours=1))
        self.go()
        self.expect("both name it", ("review PR #70", "review PR #70"),
                    (self.waiting(TLE, 1), self.waiting(TLE, 2)))

    def test_a_tickets_waiting_on_sender_is_not_the_owners_state(self):
        """The sources table: every owner-held Ticket state but `Waiting on sender`."""
        self.ticket(1, "Waiting on sender", D(days=1), blocked_by=())
        self.ticket(2, "Pending", D(days=1))
        self.go()
        self.expect("waiting on sender", None, self.waiting(SD, 1))
        self.expect("pending", True, self.waiting(SD, 2) is not None)

    def test_tt2_item_judges_and_writes_just_that_item_and_records_its_ledger(self):
        """T2: `--item` refreshes one item after the answer is recorded; every other
        item is left as it was, and the stalled list is not rewritten."""
        self.owner_box_project(1)
        self.owner_box_project(2)
        self.go()
        self.w.issues[(TLE, 1)]["body"] = PREVIEW + "- [x] **owner** — try the view\n"
        self.w.issues[(TLE, 2)]["body"] = PREVIEW + "- [x] **owner** — try the view\n"
        before = self.w.pinned_body()
        self.w.log.clear()
        self.w.read_paths.clear()
        code = flow.run(NOW, item=name(TLE, 1), say=lambda t: None, complain=lambda t: None)
        self.expect("exit 0", 0, code)
        self.expect("this one cleared", ("Claude", None),
                    (self.turn_of(TLE, 1), self.waiting(TLE, 1)))
        self.expect("the other as it was", ("Owner", "try the view"),
                    (self.turn_of(TLE, 2), self.waiting(TLE, 2)))
        timelines = [p for p in self.w.read_paths if "/timeline" in p]
        self.expect("only its own reads", 1, len(timelines))
        self.expect("the ledger entry is recorded under the same list",
                    ("Claude", flow.strip_ledger(before)),
                    (flow.parse_ledger(self.w.pinned_body())[name(TLE, 1)].turn,
                     flow.strip_ledger(self.w.pinned_body())))
        self.expect("no such item", 2, flow.run(NOW, item=name(TLE, 999),
                                                 say=lambda t: None, complain=lambda t: None))
        self.expect("a bad name is a usage error", 64,
                    flow.run(NOW, item="nonsense", say=lambda t: None,
                             complain=lambda t: None))
