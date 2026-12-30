"""The release's board gates: tests passed, and the plan, the commits and the files that ship agree.

From the rules (docs/1.2 *What a release contains*, design §9 *The milestone gate*, §10 *The
record*), not the code. The board is a fixture (`sources.fetch`, `sources.issues_in_full` and
`sources.milestones` are replaced); git is a real history, because the evidence is git's.

  plan        the release makes the plan named, or the only one open; none, or several with none
              named, refuses and lists them
  delivered   a planned package needs a `Delivers #N` commit in the release; `Refs` alone does not
              deliver it, and neither does a commit that was reverted
  contained   a package the commits deliver is in the plan, or the release refuses: this is not
              confirmable. A package of another route, or an issue, is passed over
  part        a package that ships and is neither delivered nor planned refuses until confirmed,
              and is then recorded as a part, not carried
  nothing     a package delivered by commits that ship nothing refuses until confirmed
  parents     a parent's commits are a note, never credit for its package
  earlier     a valid release's commits are its own; a withdrawn one's are this release's. What an
              undeployed release carried is carried too, less what was reverted since
  tests       every work package in the plan has its tests ticked: a gate, and a reported check
              under `--emergency`
  unreadable  a board that cannot be read refuses; it is never read as empty"""

import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest import mock

from board import release, repo
from board.model import RawIssue, RawSubIssue
from board.release import GateRequest, gate
from board.sources import Unavailable

from .cases import Cases
from .gitrepo import History
from .profiles import inside

PLAN = "plan-3"
TICKED = ("## Test approach\n\n### Functional user tests — Preview\n\n- [x] **Claude** — a\n\n"
          "### Technical tests — Rehearsal\n\n- [x] **Claude** — b\n")
UNTICKED = TICKED.replace("[x] **Claude** — a", "[ ] **owner** — a")


def raw(n, type="Requirement", milestone=PLAN, parent=None, subs=(), route=None,
        body="", state="OPEN"):
    fields = {"Route": route} if route else {}
    return RawIssue(n, f"issue {n}", state, body, type, fields, tuple(subs), parent,
                    milestone, frozenset())


def wp(n, milestone=PLAN, parent=None, route="Production Release", body=TICKED, state="OPEN"):
    return raw(n, "Project", milestone, parent=parent if parent is not None else 9000 + n,
               route=route, body=body, state=state)


def parent(n, *packages, milestone=None):
    return raw(n, "Project", milestone=milestone, subs=tuple(RawSubIssue(p, "Project") for p in packages))


def request(sha, **kw):
    base = dict(version="0.10.2", sha=sha, range=sha, carry_from=None,
                prefixes=("v", "prod-"), emergency=False, milestone_set_aside=False)
    base.update(kw)
    return GateRequest(**base)


class Board:
    """`sources` as a fixture: the open issues, the others by number, and the open plans."""

    def __init__(self, open_issues, others=(), plans=(PLAN,)):
        self.open = list(open_issues)
        self.others = {r.number: r for r in others}
        self.plans = plans
        self.unavailable = False

    def __enter__(self):
        def answer(value):
            if self.unavailable:
                raise Unavailable("GitHub did not answer")
            return value

        calls = {"fetch": lambda *a, **k: answer(SimpleNamespace(issues=tuple(self.open))),
                 "issues_in_full": lambda numbers: answer({n: self.others[n] for n in numbers if n in self.others}),
                 "milestones": lambda: answer([{"number": i, "title": t, "state": "open", "description": None}
                                               for i, t in enumerate(self.plans)])}
        self.patches = [mock.patch.object(release.sources, k, v) for k, v in calls.items()]
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self.patches:
            p.stop()


def verdicts(result):
    return {g.name: (g.passed, g.message) for g in result.gates}


def carries(*wps, **more):
    return {"work_packages": list(wps), "issues": [], "releases": [], **more}


class Agreement(Cases):
    """One commit, or two, against a plan."""

    def judge(self, messages, issues, others=(), **kw):
        """`messages` is (ships, message) each; the gate's answer over the whole history."""
        with History() as h, inside(h.path):
            for ships, message in messages:
                sha = (h.ship if ships else h.commit)(message)
            with Board(issues, others):
                return gate(request(sha, **kw))

    def refuses(self, name, result, *parts, asks=()):
        ok, message = verdicts(result)["milestone"]
        self.expect(name, (False, []), (ok, [p for p in parts if p not in message]))
        self.expect(f"{name}: what a person can confirm", list(asks), [n for n, _ in result.unconfirmed])

    def test_planned_delivered_and_shipped_is_carried(self):
        result = self.judge([(True, "work\n\nRefs #40"), (False, "land\n\nDelivers #40")], [wp(40)])
        self.expect("passes and is carried", (True, carries(40), PLAN), (result.passed, result.carries, result.plan))

    def test_refs_alone_does_not_deliver(self):
        """fifty commits that ship are still not a delivery (delphside/dark-portal#7 had 56)"""
        work = [(True, "work\n\nRefs #40")]
        self.refuses("part of it ships", self.judge(work, [wp(40)]), "#40 is planned", "part of it ships", asks=[40])
        self.refuses("none of it does", self.judge([(False, "x\n\nRefs #9")], [wp(40)]), "#40 is planned and no commit", asks=[40])
        result = self.judge(work, [wp(40)], confirmed=((40, "landed before the rule"),))
        self.expect("a reason answers it, is recorded, and the package is carried",
                    (True, carries(40, confirmed=[{"number": 40, "reason": "landed before the rule"}])),
                    (result.passed, result.carries))
        self.expect("an empty reason does not", False, self.judge(work, [wp(40)], confirmed=((40, ""),)).passed)

    def test_a_delivered_package_must_be_in_the_plan_whatever_anybody_says(self):
        land = [(True, "land\n\nDelivers #40\nDelivers #41")]
        issues = [wp(40), wp(41, milestone="plan-4")]
        self.refuses("refused, naming where it is", self.judge(land, issues), "#41 is delivered", "in plan-4")
        self.refuses("not confirmable", self.judge(land, issues, confirmed=((41, "why not"),)), "#41 is delivered")
        self.refuses("a closed one too", self.judge(land, [wp(40)], [wp(41, milestone=None, state="CLOSED")]), "#41 is delivered")

    def test_a_closed_package_in_the_plan_is_to_be_reopened(self):
        with History() as h, inside(h.path):
            sha = h.ship("land\n\nDelivers #40")
            with Board([], [wp(40, state="CLOSED")]):
                self.expect("it says so", True, "is closed: reopen it" in verdicts(gate(request(sha)))["milestone"][1])

    def test_a_part_nobody_delivered_ships_only_when_confirmed(self):
        work = [(True, "land\n\nDelivers #40"), (True, "early\n\nRefs #41")]
        issues = [wp(40), wp(41, milestone="plan-4")]
        self.refuses("refused", self.judge(work, issues), "part of #41 ships", asks=[41])
        result = self.judge(work, issues, confirmed=((41, "switched off"),))
        self.expect("recorded as a part and not carried",
                    (True, carries(40, parts=[{"number": 41, "reason": "switched off"}])), (result.passed, result.carries))

    def test_a_delivery_that_ships_nothing_is_a_question(self):
        land = [(False, "land\n\nDelivers #40")]
        self.refuses("refused", self.judge(land, [wp(40)]), "none of its commits changes a file that ships", asks=[40])
        self.expect("confirmed", True, self.judge(land, [wp(40)], confirmed=((40, "a setting only"),)).passed)

    def test_a_line_that_is_nearly_a_delivery_is_seen(self):
        """a title after the number: the package is a part, and the line is told"""
        with History() as h, inside(h.path):
            h.ship("one\n\nDelivers #40")
            sha = h.ship("two\n\nDelivers #41: the search box")
            with Board([wp(40), wp(41, "plan-4")]):
                result = gate(request(sha))
        self.expect("it asks", (False, [41]), (result.passed, [n for n, _ in result.unconfirmed]))
        self.expect("and says why", True, any("`Delivers #41: the search box` is not read" in n for n in result.notes))

    def test_a_merge_whose_every_commit_is_reverted_says_nothing(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.branch("box")
            one = h.ship("one")
            h.git("checkout", "-q", "main")
            h.merge("box", "land it\n\nDelivers #40")
            sha = h.revert(one)
            with Board([wp(40)]):
                self.expect("not delivered", True, "no commit says Delivers #40" in verdicts(gate(request(sha)))["milestone"][1])

    def test_a_merge_of_new_work_that_ships_nothing_still_delivers(self):
        """only a merge that brings released work is left out"""
        with History() as h, inside(h.path):
            h.commit("base")
            h.branch("docs")
            h.commit("a document\n\nRefs #40")
            h.git("checkout", "-q", "main")
            sha = h.merge("docs", "land it\n\nDelivers #40")
            with Board([wp(40)]):
                self.expect("delivered, and ships nothing", (True, False), (
                    "#40 is delivered and none" in verdicts(r := gate(request(sha)))["milestone"][1],
                    "no commit says" in verdicts(r)["milestone"][1]))

    def test_a_planned_package_with_no_route_is_given_one(self):
        self.refuses("set it", self.judge([(True, "land\n\nDelivers #41")], [wp(41, route=None)]),
                     "#41 is in plan-3 and has no Route: set its Route")

    def test_a_delivered_package_with_no_route_refuses(self):
        self.refuses("set it", self.judge([(True, "land\n\nDelivers #40"), (True, "land\n\nDelivers #41")], [wp(40), wp(41, None, route=None)]),
                     "#41 is delivered by this build and has no Route")

    def test_what_is_no_release_package_is_passed_over(self):
        land = [(True, "land\n\nDelivers #40\nDelivers #42\nRefs #43\nRefs #44\nRefs #999")]
        result = self.judge(land, [wp(40), wp(42, None, route="Application Tooling"), raw(43, milestone=None)], [raw(44, milestone=None)])
        self.expect("another route, an issue, a closed one and no issue at all", (True, []), (result.passed, result.notes))

    def test_design_commits_for_a_later_package_say_nothing(self):
        result = self.judge([(True, "land\n\nDelivers #40"), (False, "design\n\nRefs #41")], [wp(40), wp(41, "plan-4")])
        self.expect("passes, unmentioned", (True, []), (result.passed, result.notes))

    def test_only_a_release_package_can_be_planned(self):
        land = [(True, "land\n\nDelivers #40\nDelivers #42\nDelivers #12")]
        issues = [wp(40), wp(42, route="Application Tooling"), raw(12), parent(60, 40, milestone=PLAN)]
        self.refuses("each is named, all at once", self.judge(land, issues),
                     "#12 is in plan-3", "#42 is in plan-3", "#60 is in plan-3 and is a parent project")

    def test_every_finding_is_listed_at_once(self):
        result = self.judge([(True, "land\n\nDelivers #41\nRefs #42")], [wp(40), wp(41, None), wp(42, None)])
        self.refuses("all three", result, "#40 is planned", "#41 is delivered", "part of #42", asks=[40, 42])

    def test_a_parent_is_a_note_and_never_credit(self):
        """#375: a parent with two packages cannot say which of them a commit belongs to"""
        result = self.judge([(True, "work\n\nRefs #301")], [parent(301, 363), wp(363, parent=301)])
        self.refuses("its only package is not delivered by it", result, "#363 is planned", asks=[363])
        self.expect("and the commit is noted", (1, True), (len(result.notes), "names only #301, a parent project" in result.notes[0]))
        own = self.judge([(True, "own\n\nDelivers #363\nRefs #301")], [parent(301, 363), wp(363, parent=301)])
        self.expect("a commit that names both is no note", (True, []), (own.passed, own.notes))

    def test_a_needless_confirmation_is_noted_and_not_recorded(self):
        result = self.judge([(True, "land\n\nDelivers #40")], [wp(40)], confirmed=((40, "x"), (77, "y")))
        self.expect("both noted, neither recorded", (True, 2, carries(40)),
                    (result.passed, len([n for n in result.notes if "needs no confirmation" in n]), result.carries))

    def test_set_aside_carries_the_plan_and_judges_nothing(self):
        result = self.judge([(True, "x\n\nDelivers #41")], [wp(40), raw(12), wp(41, None)], milestone_set_aside=True)
        self.expect("the plan's packages alone", (True, carries(40)), (result.passed, result.carries))


class TheRange(Cases):

    def test_a_commit_before_the_range_delivers_nothing(self):
        with History() as h, inside(h.path):
            h.ship("base\n\nDelivers #99")
            h.tag("v0.10.1")
            sha = h.ship("land\n\nDelivers #40")
            with Board([wp(40)], [wp(99, "0.10.1", state="CLOSED")]):
                self.expect("production's own package is not asked about", True, gate(request(sha, range=f"v0.10.1..{sha}")).passed)
            with Board([wp(40), wp(99)]):
                self.expect("and is not evidence for this plan", False, gate(request(sha, range=f"v0.10.1..{sha}")).passed)

    def test_a_revert_takes_the_delivery_away_and_its_revert_gives_it_back(self):
        with History() as h, inside(h.path):
            a = h.ship("land\n\nDelivers #40")
            b = h.revert(a, trailer="Refs #40")
            with Board([wp(40)]):
                self.expect("reverted: planned and not delivered", [40], [n for n, _ in gate(request(b)).unconfirmed])
                self.expect("reverted again: delivered", True, gate(request(h.revert(b))).passed)
            with Board([]):
                self.expect("reverted and not planned is nothing", True, gate(request(b)).passed)

    def test_an_emergency_is_compared_with_its_own_commits_alone(self):
        with History() as h, inside(h.path):
            base = h.commit("base")
            h.tag("v0.10.1")
            h.ship("on main\n\nDelivers #9")
            h.git("checkout", "-q", "-b", "emergency", base)
            sha = h.ship("the fix\n\nDelivers #30")
            with Board([wp(30, "plan-4"), wp(9)], plans=(PLAN, "plan-4")):
                result = gate(request(sha, range=f"v0.10.1..{sha}", emergency=True, plan="plan-4"))
            self.expect("main's package is not its business", (True, carries(30)), (result.passed, result.carries))


    def test_a_merge_commit_ships_what_it_brings(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.branch("work")
            h.ship("no trailer")
            sha = h.merge("work", "merge\n\nDelivers #40")
            with Board([wp(40)]):
                self.expect("its delivery ships", True, gate(request(sha)).passed)
            with Board([wp(40, "plan-4")]):
                self.expect("and is seen where it is not planned", False, gate(request(sha)).passed)

    def test_the_merge_of_a_released_emergency_back_says_nothing(self):
        """its message names a package that its release has already delivered"""
        for trailer in ("Refs #30", "Delivers #30"):
            with History() as h, inside(h.path):
                h.commit("base")
                h.tag("v0.10.1")
                h.branch("emergency")
                h.ship("the fix\n\nDelivers #30")
                h.tag("v0.10.2", json.dumps({"record": 1, "version": "0.10.2", "carries": {
                    "work_packages": [30], "issues": [], "releases": []}}))
                h.git("checkout", "-q", "main")
                h.ship("land\n\nDelivers #40")
                sha = h.merge("emergency", f"merge the emergency back\n\n{trailer}")
                with Board([wp(40), wp(30, "0.10.2")]):
                    for where, kw in (("production runs it", dict(range=f"v0.10.2..{sha}")),
                                      ("it waits", dict(range=f"v0.10.1..{sha}", carry_from="v0.10.1", valid=("v0.10.2",)))):
                        result = gate(request(sha, version="0.10.3", **kw))
                        self.expect(f"{trailer}, {where}", (True, None), (result.passed, result.carries.get("parts")))

    def test_whatever_else_comes_back_with_the_emergency(self):
        """a commit after its tag that ships nothing, `main` merged into it, and a pull request's merge around it"""
        for shape in ("bump", "main merged in", "nested"):
            with History() as h, inside(h.path):
                h.commit("base")
                h.tag("v0.10.1")
                h.git("branch", "emergency")
                h.ship("land\n\nDelivers #40")
                h.git("checkout", "-q", "emergency")
                h.ship("the fix\n\nDelivers #30")
                h.tag("v0.10.2", json.dumps({"record": 1, "version": "0.10.2", "carries": {
                    "work_packages": [30], "issues": [], "releases": []}}))
                if shape == "bump":
                    h.commit("a note")
                if shape == "main merged in":
                    h.merge("main", "take main in")
                h.git("checkout", "-q", "main")
                if shape == "nested":
                    h.branch("back")
                    h.merge("emergency", "merge the emergency back\n\nRefs #30")
                    h.git("checkout", "-q", "main")
                sha = h.merge("back" if shape == "nested" else "emergency", "land it\n\nRefs #30")
                with Board([wp(40), wp(30, "0.10.2")]):
                    result = gate(request(sha, version="0.10.3", range=f"v0.10.2..{sha}"))
                self.expect(shape, (True, None), (result.passed, result.carries.get("parts")))

    def test_new_work_beside_the_emergency_still_counts(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.branch("emergency")
            h.ship("the fix\n\nDelivers #30")
            h.tag("v0.10.2")
            h.ship("more")
            h.git("checkout", "-q", "main")
            h.ship("land\n\nDelivers #40")
            sha = h.merge("emergency", "merge it back\n\nRefs #30")
            with Board([wp(40), wp(30, "0.10.2")]):
                self.expect("a part", [30], [n for n, _ in gate(request(sha, version="0.10.3", range=f"v0.10.2..{sha}")).unconfirmed])

    def test_a_file_moved_out_of_the_image_ships(self):
        with History() as h, inside(h.path):
            h.ship("base")
            h.tag("v0.10.1")
            (h.path / "docs").mkdir()
            h.git("mv", "src/f1.rs", "docs/f1.md")
            sha = h.commit("move it\n\nRefs #41")
            with Board([wp(41, None)]):
                self.expect("a part", [41], [n for n, _ in gate(request(sha, range=f"v0.10.1..{sha}")).unconfirmed])

    def test_a_reverted_merge_delivers_nothing(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.branch("work")
            h.ship("land\n\nDelivers #40")
            sha = h.revert_merge(h.merge("work", "merge"))
            with Board([wp(40)]):
                self.expect("planned and not delivered", [40], [n for n, _ in gate(request(sha)).unconfirmed])

    def test_a_commit_git_cannot_read_refuses(self):
        """a diff that fails is not a commit that ships nothing"""
        real = repo.run_detached
        def fails(args, **kw):
            if args[1] == "diff":
                raise subprocess.TimeoutExpired(args, 1)
            return real(args, **kw)
        with History() as h, inside(h.path):
            sha = h.ship("land\n\nDelivers #40")
            with Board([wp(40)]), mock.patch.object(repo, "run_detached", side_effect=fails), self.assertRaises(Unavailable):
                gate(request(sha))


class WhichPlan(Cases):

    def choose(self, plans, named=None, **kw):
        with History() as h, inside(h.path):
            sha = h.ship("land\n\nDelivers #40")
            with Board([wp(40, plans[-1] if plans else None)], plans=plans):
                return gate(request(sha, plan=named, **kw))

    def test_the_only_one_open_or_the_one_named(self):
        self.expect("the only one", ("plan-3", True), ((r := self.choose(["0.9.0", "plan-3"])).plan, r.passed))
        self.expect("the one named", ("plan-10", True), ((r := self.choose(["plan-3", "plan-10"], "plan-10")).plan, r.passed))

    def test_a_milestone_that_has_the_version_already_refuses(self):
        """the plan could not take its name after the tag, when nothing can be undone"""
        for kw in ({}, {"milestone_set_aside": True}):
            result = self.choose(["0.10.2", "plan-3"], **kw)
            self.expect("refused", (False, True), (result.passed, "a milestone 0.10.2 exists already" in verdicts(result)["milestone"][1]))

    def test_with_the_version_taken_no_reason_is_asked_for(self):
        with History() as h, inside(h.path):
            sha = h.ship("land\n\nRefs #40")
            with Board([wp(40, "plan-3")], plans=["0.10.2", "plan-3"]):
                result = gate(request(sha))
        self.expect("both told, neither asked", (True, True, []), (
            "exists already" in verdicts(result)["milestone"][1], "#40 is planned" in verdicts(result)["milestone"][1],
            result.unconfirmed))

    def test_none_several_or_an_unknown_one_refuses_and_lists_what_is_open(self):
        for name, plans, named, says in (
                ("none open", [], None, "no planned release is open"),
                ("several", ["plan-10", "plan-3"], None, "open: plan-3, plan-10"),
                ("unknown", ["plan-3"], "plan-7", "plan-7 is not an open planned release (open: plan-3)"),
                ("a version", ["0.10.2", "plan-3"], "0.10.2", "0.10.2 is not an open planned release")):
            result = self.choose(plans, named)
            self.expect(name, (False, True), (result.passed, says in verdicts(result)["milestone"][1]))

    def test_set_aside_with_none_open_carries_nothing(self):
        result = self.choose([], milestone_set_aside=True)
        self.expect("passes", (True, None, carries()), (result.passed, result.plan, result.carries))
        self.expect("but a plan named and not there still refuses", False, self.choose([], "plan-7", milestone_set_aside=True).passed)
        self.expect("and so do several with none named", False, self.choose(["plan-3", "plan-4"], milestone_set_aside=True).passed)


class AnEarlierReleaseInTheRange(Cases):

    def history(self, h, record=True):
        h.commit("base")
        h.tag("v0.10.1")
        shas = [h.ship(f"{n}\n\nDelivers #{n}") for n in (1, 2, 3)]
        message = json.dumps({"record": 1, "version": "0.10.2", "carries": {
            "work_packages": [1, 2, 3], "issues": [], "releases": []}}) if record else "Release 0.10.2"
        h.tag("v0.10.2", message)
        return shas

    def later(self, sha, **kw):
        return request(sha, version="0.10.3", range=f"v0.10.1..{sha}", carry_from="v0.10.1", **kw)

    def test_a_valid_one_keeps_its_packages_and_they_are_carried_less_what_a_revert_took(self):
        with History() as h, inside(h.path):
            a, b, c = self.history(h)
            h.commit("notes on it\n\nRefs #2")
            h.revert(b)
            sha = h.ship("four\n\nDelivers #4")
            with Board([wp(4)], [wp(n, "0.10.2") for n in (1, 2, 3)]):
                result = gate(self.later(sha, valid=("v0.10.2",)))
            self.expect("it carries its own and the earlier release's", carries(1, 3, 4,
                        releases=[{"version": "0.10.2", "work_packages": [1, 3], "issues": [], "dropped": [2]}]),
                        result.carries)
            self.expect("the drop is reported, though another commit still names it",
                        ["#2 is in 0.10.2 but not carried by 0.10.3"], result.notes)
            self.expect("the message names the release", True,
                        "(earlier releases in the range: [\"0.10.2\"])" in verdicts(result)["milestone"][1])

    def test_set_aside_still_carries_an_earlier_release_s_packages(self):
        with History() as h, inside(h.path):
            self.history(h)
            sha = h.ship("four\n\nDelivers #4")
            with Board([wp(4)]):
                result = gate(self.later(sha, valid=("v0.10.2",), milestone_set_aside=True))
            self.expect("so production's deploy settles them", ([1, 2, 3, 4], ["0.10.2"]),
                        (result.carries["work_packages"], [r["version"] for r in result.carries["releases"]]))

    def test_a_part_an_earlier_release_shipped_is_listed_until_it_is_delivered(self):
        part = {"number": 7, "reason": "does no harm"}
        with History() as h, inside(h.path):
            h.commit("base")
            h.tag("v0.10.1")
            h.ship("half\n\nRefs #7")
            h.tag("v0.10.2", json.dumps({"record": 1, "version": "0.10.2", "carries": {
                "work_packages": [], "issues": [], "releases": [], "parts": [part]}}))
            sha = h.ship("four\n\nDelivers #4")
            with Board([wp(4)]):
                self.expect("production gains it too", [part], gate(self.later(sha, valid=("v0.10.2",))).carries["parts"])
            sha = h.ship("the rest\n\nDelivers #7")
            with Board([wp(4), wp(7)]):
                self.expect("delivered here: a package, not a part", False, "parts" in gate(self.later(sha, valid=("v0.10.2",))).carries)
            sha = h.revert(sha)
            with Board([wp(4)]):
                self.expect("that delivery reverted: a part again", [part],
                            gate(self.later(sha, valid=("v0.10.2",))).carries["parts"])

    def test_a_later_delivery_reverted_takes_nothing_from_it(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.tag("v0.10.1")
            h.ship("one\n\nRefs #1")
            h.tag("v0.10.2", json.dumps({"record": 1, "version": "0.10.2", "plan": "plan-2", "carries": {
                "work_packages": [1], "issues": [], "releases": []}}))
            h.revert(h.ship("a fix\n\nDelivers #1"))
            sha = h.ship("four\n\nDelivers #4")
            with Board([wp(4)], [wp(1, "0.10.2")]):
                result = gate(self.later(sha, valid=("v0.10.2",)))
            self.expect("still carried, with the plan it was made from",
                        [{"version": "0.10.2", "work_packages": [1], "issues": [], "dropped": [], "plan": "plan-2"}],
                        result.carries["releases"])

    def test_one_no_commit_of_it_names_outlives_a_later_revert(self):
        """a forgotten or misread line, confirmed at the release: later work on the package, reverted, is not its delivery"""
        for landed in ("one", "one\n\nDelivers #1: the box"):
            for later in ("Refs #1", "Delivers #1", "Delivers #1: again"):
                with History() as h, inside(h.path):
                    h.commit("base")
                    h.tag("v0.10.1")
                    first = h.ship(landed)
                    h.tag("v0.10.2", json.dumps({"record": 1, "version": "0.10.2", "carries": {
                        "work_packages": [1], "issues": [], "releases": []}}))
                    h.revert(h.ship(f"a fix\n\n{later}"))
                    sha = h.ship("four\n\nDelivers #4")
                    with Board([wp(4)], [wp(1, "0.10.2")]):
                        result = gate(self.later(sha, valid=("v0.10.2",)))
                        self.expect(f"{landed!r}, {later}", [1], result.carries["releases"][0]["work_packages"])
                        if "Delivers" in landed:
                            result = gate(self.later(h.revert(first), valid=("v0.10.2",)))
                            self.expect("its own misread commit reverted", [1], result.carries["releases"][0]["dropped"])

    def test_one_landed_again_and_confirmed_here_is_not_dropped(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.tag("v0.10.1")
            first = h.ship("one\n\nDelivers #1")
            h.tag("v0.10.2", json.dumps({"record": 1, "version": "0.10.2", "carries": {
                "work_packages": [1], "issues": [], "releases": []}}))
            h.revert(first)
            sha = h.ship("one again\n\nRefs #1")
            with Board([wp(1)]):
                result = gate(self.later(sha, valid=("v0.10.2",), confirmed=((1, "the line was forgotten"),)))
            self.expect("carried as this one's, dropped by none, and no note", ([1], [], False), (
                result.carries["work_packages"], result.carries["releases"][0]["dropped"],
                any("not carried" in n for n in result.notes)))

    def test_one_reverted_and_landed_again_inside_it_is_still_carried(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.tag("v0.10.1")
            h.revert(h.ship("one\n\nDelivers #1"))
            h.ship("one again\n\nRefs #1")
            h.tag("v0.10.2", json.dumps({"record": 1, "version": "0.10.2", "carries": {
                "work_packages": [1], "issues": [], "releases": []}}))
            sha = h.ship("four\n\nDelivers #4")
            with Board([wp(4)], [wp(1, "0.10.2")]):
                result = gate(self.later(sha, valid=("v0.10.2",)))
            self.expect("carried", [1], result.carries["releases"][0]["work_packages"])

    def test_a_package_or_part_that_only_reverted_commits_name_is_dropped(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.tag("v0.10.1")
            one, seven = h.ship("one\n\nRefs #1"), h.ship("seven\n\nRefs #7")
            h.tag("v0.10.2", json.dumps({"record": 1, "version": "0.10.2", "carries": {"work_packages": [1], "issues": [],
                  "releases": [], "parts": [{"number": 7, "reason": "does no harm"}]}}))
            h.revert(one, seven)
            sha = h.ship("four\n\nDelivers #4")
            with Board([wp(4)], [wp(1, "0.10.2")]):
                result = gate(self.later(sha, valid=("v0.10.2",)))
            self.expect("neither is carried", ([1], None), (result.carries["releases"][0]["dropped"], result.carries.get("parts")))

    def test_a_withdrawn_one_s_packages_are_this_release_s(self):
        with History() as h, inside(h.path):
            self.history(h)
            sha = h.ship("four\n\nDelivers #4")
            with Board([wp(4), wp(1, "0.10.2"), wp(2), wp(3)]):
                result = gate(self.later(sha))
            self.expect("one left in the withdrawn release's milestone refuses, naming it", (False, True),
                        (result.passed, "#1 is delivered by this build and is not in plan-3 but in 0.10.2" in verdicts(result)["milestone"][1]))
            with Board([wp(n) for n in (1, 2, 3, 4)]):
                result = gate(self.later(sha))
            self.expect("all planned here are carried as its own", carries(1, 2, 3, 4), result.carries)

    def test_a_fix_to_an_earlier_release_s_package(self):
        with History() as h, inside(h.path):
            self.history(h)
            h.ship("four\n\nDelivers #4")
            sha = h.ship("fix one\n\nRefs #1")
            with Board([wp(4), wp(1, "0.10.2")]):
                self.expect("by Refs is a part to confirm", [1], [n for n, _ in gate(self.later(sha, valid=("v0.10.2",))).unconfirmed])
            sha = h.ship("fix one again\n\nDelivers #1")
            with Board([wp(4), wp(1)]):
                self.expect("reopened, planned and delivered again passes", True, gate(self.later(sha, valid=("v0.10.2",))).passed)

    def test_without_a_record_its_milestone_stands_for_it(self):
        """a release made before the tool: its milestone's open items, where a commit names them"""
        with History() as h, inside(h.path):
            self.history(h, record=False)
            sha = h.ship("four\n\nDelivers #4")
            with Board([raw(1, milestone="0.10.2"), wp(3, "0.10.2"), raw(8, milestone="0.10.2"), wp(4)]):
                result = gate(self.later(sha, valid=("v0.10.2",)))
            r = result.carries["releases"][0]
            self.expect("named items are carried, the unnamed one is dropped",
                        ([3], [1], [8]), (r["work_packages"], r["issues"], r["dropped"]))

    def test_a_record_of_an_unknown_version_refuses(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.tag("v0.10.1")
            h.commit("one")
            h.tag("v0.10.2", json.dumps({"record": 2}))
            sha = h.ship("two\n\nDelivers #2")
            with Board([wp(2)]), self.assertRaises(Unavailable):
                gate(self.later(sha, valid=("v0.10.2",)))


class ThePreFlight(Cases):

    def test_it_finds_what_the_gate_would(self):
        """each open plan against main's tip, by the gate's own comparison"""
        with History() as h, inside(h.path):
            h.ship("base\n\nDelivers #99")
            h.tag("rel-0.10.1")
            h.ship("land\n\nDelivers #40\nDelivers #41")
            with Board([wp(40), wp(41, "plan-4"), wp(42, "plan-4")], plans=(PLAN, "plan-4")) as b:
                found = release.against_main([release.classify(r) for r in b.open], "main")
                self.expect("from the newest release, each plan its own",
                            [(PLAN, [("not-planned", 41)]), ("plan-4", [("not-delivered", 42), ("not-planned", 40)])],
                            [(p, [(f.kind, f.number) for f in fs]) for p, _, _, fs in found])
                h.git("tag", "deployed/production", "HEAD")
                found = release.against_main([release.classify(r) for r in b.open], "main")
                self.expect("from production where its tag says", [[40], [41, 42]],
                            [[f.number for f in fs] for _, _, _, fs in found])
            with Board([], plans=()):
                self.expect("none open", [], release.against_main([], "main"))

    def test_a_release_since_production_counts_unless_withdrawn(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.git("tag", "deployed/production")
            h.ship("one\n\nDelivers #1")
            h.tag("rel-0.10.2")
            h.ship("land\n\nDelivers #40")
            with Board([wp(40), wp(1, "0.10.2")]) as b:
                issues = [release.classify(r) for r in b.open]
                self.expect("its package is its own", [], release.against_main(issues, "main")[0][3])
                h.git("tag", "withdrawn/0.10.2")
                self.expect("withdrawn: it is the plan's to hold", [1], [f.number for f in release.against_main(issues, "main")[0][3]])


    def test_a_waiting_release_an_emergency_overtook_does_not_count(self):
        with History() as h, inside(h.path):
            base = h.commit("base")
            h.ship("one\n\nDelivers #1")
            h.tag("rel-0.11.0")
            h.git("checkout", "-q", "-b", "emergency", base)
            h.ship("fix\n\nDelivers #30")
            h.tag("rel-0.11.1")
            h.git("tag", "deployed/production")
            h.merge("emergency", "merge back")
            h.ship("land\n\nDelivers #40")
            with Board([wp(40), wp(1, "0.11.0")]) as b:
                found = release.against_main([release.classify(r) for r in b.open], "main")
            self.expect("its package is the new plan's to hold, as at the gate", [1], [f.number for f in found[0][3]])

    def test_a_tag_of_an_earlier_prefix_counts(self):
        with History() as h, inside(h.path):
            h.commit("base")
            h.git("tag", "deployed/production")
            h.ship("one\n\nDelivers #1")
            h.tag("prod-0.10.2")
            with Board([wp(1, "0.10.2")]) as b, mock.patch.object(repo, "_history_prefixes", return_value=["prod-"]):
                self.expect("its package is its own", [], release.against_main([release.classify(r) for r in b.open], "main")[0][3])


class TheTestsPassedGate(Cases):

    def test_unticked_boxes_refuse(self):
        """a work package with an unticked box refuses the release"""
        with History() as h, inside(h.path):
            sha = h.ship("work\n\nDelivers #40\nDelivers #41")
            with Board([wp(40), wp(41, body=UNTICKED)]):
                result = gate(request(sha))
            ok, message = verdicts(result)["tests-passed"]
            self.expect("refused", False, ok)
            self.expect("naming it and what is unticked", True,
                        "#41" in message and "1 unticked under Functional user tests" in message and "#40" not in message)
            self.expect("the milestone gate is still judged", True, verdicts(result)["milestone"][0])

    def test_a_package_with_no_headings_refuses_too(self):
        """a package that never said what it would test refuses"""
        with History() as h, inside(h.path):
            sha = h.ship("work\n\nDelivers #40")
            with Board([wp(40, body="## Design\n")]):
                result = gate(request(sha))
            self.expect("refused, in other words", (False, True), (result.passed,
                        "no Functional user tests or Technical tests heading" in verdicts(result)["tests-passed"][1]))

    def test_an_emergency_reports_instead_of_refusing(self):
        """with --emergency the gate is a check: reported, not refused"""
        with History() as h, inside(h.path):
            sha = h.ship("work\n\nDelivers #41")
            with Board([wp(41, body=UNTICKED)]):
                result = gate(request(sha, emergency=True))
            ok, message = verdicts(result)["tests-passed"]
            self.expect("passes", True, ok)
            self.expect("but says what was not ticked", True, message.startswith("emergency:") and "#41" in message)
            self.expect("and is listed as reported, not plainly passed", "reported",
                        {g["name"]: g["result"] for g in result.as_json()["gates"]}["tests-passed"])

    def test_everything_ticked_and_nothing_to_test_pass(self):
        """everything ticked passes; a parent and a requirement owe no tests"""
        with History() as h, inside(h.path):
            sha = h.ship("work\n\nDelivers #40")
            owner = raw(60, "Project", milestone=PLAN, body="", subs=(RawSubIssue(1, "Project"),))
            with Board([wp(40), raw(12), owner]):
                result = gate(request(sha))
            self.expect("passes", True, verdicts(result)["tests-passed"][0])


class WhenTheBoardCannotBeRead(Cases):

    def test_it_raises_so_the_caller_refuses(self):
        """a board that cannot be read is never read as empty"""
        with History() as h, inside(h.path):
            sha = h.ship("work\n\nRefs #12")
            board = Board([raw(12)])
            board.unavailable = True
            with board:
                with self.assertRaises(Unavailable):
                    gate(request(sha))
            with Board([]):
                self.expect("a number nothing answers for is left aside", True,
                            gate(request(sha)).passed)

    def test_a_malformed_request_is_a_profile_error(self):
        """a request missing its range is refused as an error, not as a verdict"""
        with self.assertRaises(SystemExit) as caught:
            GateRequest.parse({"version": "0.10.2"})
        self.expect("exit 70", 70, caught.exception.code)


if __name__ == "__main__":
    unittest.main()
