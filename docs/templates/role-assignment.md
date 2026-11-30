<!-- markdownlint-disable-file MD041 -->
<!--
Who holds each role: [1.7](../1.7-roles-and-responsibilities.md) defines the
roles. An *owner thread* is defined in 1.7 *Permanent and on-call
authorities*. Copy it to `records/2.2-roles.md` or
`applications/<application>/3.n.5-roles.md`, and delete this comment.

`<application>` is the application's folder name, and `n` is its index in
records/2.1.

- Keep the title for the record being written, and omit a table that has no
  rows.
- A 3.n.5 keeps the design authority row, the release manager and
  environments manager row, and the security row (the controls only), and
  leaves the others to 2.2; 1.7 *Who holds each role* says who holds them.
- Release manager and environments manager are one row while one holder holds
  both.
- Security's policy is 2.2's.
- Link any 2.2 holder you name.
-->

# 2.2 Programme role holders, or 3.n.5 *Application* role holders

*Who holds the roles for the programme, or for one application, where 2.2
does not hold them. [1.7](../1.7-roles-and-responsibilities.md) defines the
roles; the form is the [role-assignment template](role-assignment.md).*

## Who holds each role here

| Role | Held by |
| --- | --- |
| owner | *a person* |
| design authority | *the owner threads, each for its workstreams* |
| technical lead | *who, per project or work package* |
| demand manager | *who* |
| release manager, environments manager | *who* |
| test manager | *who* |
| librarian | *who* |
| security | *policy: who; an application's controls: who* |

The owner threads and what each holds design authority for:

| Owner thread | Design authority for | Kind | Runs |
| --- | --- | --- | --- |
| *name* | *workstreams from the workstream register, or none* | *permanent, for a project's life or on call* | *cloud or local* |

**The coordinator starts each on-call authority** when:

- *a condition*

For each on-call authority:

| Authority | Its documents | Its skill |
| --- | --- | --- |
| *name* | *the document sections that define it* | *the skill of that authority, or none yet* |
