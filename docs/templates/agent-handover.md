<!-- markdownlint-disable-file MD041 -->
<!--
The handover Claude gives a subagent at launch, as its prompt. The rule for
every agent's handover is in .claude/agents-common.md, and for review rounds in
docs/1.1, "Claude's tooling", step 2. The agent's definition in
.claude/agents/, with .claude/agents-common.md, holds what holds for every run;
this holds what is particular to one job.

Fill every heading, writing "None" where one does not apply, so the agent
reads every heading as answered. Keep the headings exactly as written: the
agent files cite them. Replace each italic placeholder. Delete these comments.
-->

## Task

*One sentence: the single thing to do. For a change, its kind: design, code,
documentation or tests.*

## Done when

*What finishes it, as checks the agent can run or read: the requirements it
meets, the tests that pass, the documents that say so. Each names the check
and how it is proved: a Done when of "keeps the same exit statuses" adds "and
a test proves it". For a review, the questions answered.*

## Subject

*The issue, document or branch, the commit or stamp it runs from, whether the
review covers the whole of it or a diff range, the repository and the checkout
or worktree the agent works in, and how other repositories are read.*

## Read as well

*Anything beyond the reading list in the agent's definition.*

## Already checked

*The points earlier rounds settled, copied from their reports (1.1, "Claude's
tooling", step 7).*

## Agreed but not yet written down

*Decisions from Claude's conversation with the owner that the documents still
lack.*

## Questions

*What specifically to answer, numbered.*

## Out of scope

*What to leave alone.*
