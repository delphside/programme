# 3.1.3 Tile Lite Elite capacity plans

Tile Lite Elite's answers to the
[capacity plan template](../../../docs/templates/capacity-plan.md). Who writes
and reviews each plan, and when the next is due, is the `capacity-plan`
activity in [1.4](../../../docs/1.4-programme-activities.md) and its last run in
[the activity log](../../../records/2.3-activity-log.csv).

- the plans: `TLE_CP_<yyyy>_<mm>.md`, the latest
  [`TLE_CP_2026_12.md`](TLE_CP_2026_12.md)
- their data: [`measurements.csv`](measurements.csv)
- their charts: [`charts/`](charts)

## Where the numbers come from

Every figure is read each month, except the two deploy rows and, until the game
is publicised, the rows the owner reads. The host rows are production reads,
which Claude makes where it can reach production (the programme's
[`CLAUDE.md`](../../../CLAUDE.md)); the two deploy rows are read on rehearsal at
a deploy, until a production deploy is read; the rest are read from the
providers.

**The owner's rows wait until the game is publicised** (owner, 2026-12-23):
the Resend email quota, and the Oracle registry, Object Storage and cost.
Almost nobody plays the game yet, so their figures say little and cost the
owner his time. Until then:

- each plan carries these rows with *not read until the game is publicised*
  under *Consumed*;
- Claude still reads CPU, memory, disk and the other rows it can reach, every
  month;
- the budget in
  [Infrastructure's 3.3.2](../../infrastructure/3.3.2-artefacts.md#oracle-cloud-and-the-domain)
  alerts the owner if the Oracle account's cost reaches £1 in a month.

The first plan after the owner says the game is publicised reads every row.

| Rows | Source | Who | Command |
| --- | --- | --- | --- |
| memory, swap and CPU | the production host | Claude | `uptime`, `free -m`, `docker stats --no-stream` |
| disk and journal | the production host | Claude | [*How the disk and journal rows are measured*](#how-the-disk-and-journal-rows-are-measured) |
| games in the database and accounts | the admin CLI over loopback | Claude | `sa --json games list --status <status>` for each status, `sa --json users list`; `sa size` and `sa scheduler-health` give the database's size and the scheduler's health |
| a deploy's registry login and image pull | Turpin's deploy on rehearsal | Claude | no command yet: read by hand during a deploy, as delphside/tile-lite-elite#555 did on 2026-11-18 |
| Resend email quota, sent and received | Resend's dashboard | the owner | [*How the email quota row is measured*](#how-the-email-quota-row-is-measured) |
| GitHub Actions minutes | the service desk's workflow runs, by GitHub's REST API | Claude | [*How the GitHub Actions row is measured*](#how-the-github-actions-row-is-measured) |
| Oracle registry, Object Storage and Always Free use | the Oracle Cloud console | the owner | **Container Registry**'s repository sizes, the backup bucket's size under **Buckets**, **Cost Analysis** by service, and **Limits, quotas and usage** filtered by service (Compute, Block Volume, Object Storage) |

## The rows of *What is consumed, against what ceiling*

| Resource | Consumed | Ceiling | Headroom |
| --- | --- | --- | --- |
| **memory** | | | |
| — server container | | | |
| — web container | | | |
| — swap | | | |
| — a deploy's registry login | | | |
| **disk** | | | |
| — the database volume | | | |
| — pre-deploy snapshots | | [`turpin-N.tgz`](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.4-production-environment.md#the-state-folder) and [`pre-*`](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.1-configuration.md#environment-variables) (`SNAPSHOT_KEEP`), each with its own ceiling | |
| — Docker images | | | |
| — `/usr`, `/var` and `/home` | | | |
| — `/var/log/syslog*`, the journal's plain-file copy ([Tile Lite Elite's 4.3.14](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.14-logging-monitoring-and-alerting.md#journald-not-the-container)) | | logrotate's, in the 4.3.14 section linked in this row | |
| **journal** | | the journal caps in [Infrastructure's 3.3.2](../../infrastructure/3.3.2-artefacts.md#the-hosts) | |
| **CPU** | | | |
| **image pull at deploy** | | `pull_timeout` | |
| **games in the database**, waiting games included | | | |
| **accounts** | | | |
| **Resend email quota**: sent and received alike, the game's email and the service desk's | | 100 a day, 3,000 a month (free plan) | |
| **GitHub Actions minutes**: private repositories | | 2,000 min a month (GitHub Free) | |
| **Oracle registry and Object Storage** | | 20 GB Object Storage (Always Free) | |
| **Oracle cost** | | £1 a month, the account's budget in [Infrastructure's 3.3.2](../../infrastructure/3.3.2-artefacts.md#oracle-cloud-and-the-domain) | |

## How the disk and journal rows are measured

On the production host:

```bash
df -h /
sudo du -xsh /var /usr /home
sudo du -xh --max-depth=2 /var | sort -rh | head -10
cat /var/run/reboot-required 2>/dev/null || echo no
docker system df
docker images
sudo du -sh /var/lib/docker/volumes/tile-lite-elite-data ~/tile-lite-elite/snapshots
du -ch /var/log/syslog* | tail -1
journalctl --disk-usage
journalctl -q --no-pager -o short-iso | head -1          # the oldest entry
journalctl -q --since '7 days ago' -o json --output-fields=_SYSTEMD_UNIT,SYSLOG_IDENTIFIER \
  | jq -r '._SYSTEMD_UNIT // .SYSLOG_IDENTIFIER // "none"' | sort | uniq -c | sort -rn | head -12
du -sh /var/lib/turpin/tile-lite-elite/production         # Turpin's state folder
```

Swap by process, for the memory row:

```bash
for f in /proc/[0-9]*/status; do awk '/^Name/{n=$2} /^VmSwap/{if ($2>0) print $2" kB "n}' "$f" 2>/dev/null; done | sort -rn | head -8
```

## How the email quota row is measured

Mail past the day's 100, inbound included, stops the game's verification and
invitation emails for the rest of the day.

The owner reads the last 30 days' counts, and the busiest day's, on the
**Sending** and **Receiving** tabs of Resend's **Emails** page, which list
sent and received mail apart; the quota counts the two together, so the row's
headroom is on their sum. Resend's API cannot count a month of
received mail.

## How the GitHub Actions row is measured

Only private repositories spend the included minutes, and the service desk is
the only private one. GitHub bills each job's time rounded up to the minute.
From any session that reaches the repository, for a month:

```bash
M=<yyyy-mm-01>..<yyyy-mm-last>          # the month, such as 2026-11-01..2026-11-30
p=1; while ids=$(gh api "repos/delphside/service-desk/actions/runs?created=$M&per_page=100&page=$p" \
    --jq '.workflow_runs[].id') && [ -n "$ids" ]; do echo "$ids"; p=$((p+1)); done \
| while read -r id; do
  gh api "repos/delphside/service-desk/actions/runs/$id/jobs?filter=all&per_page=100" \
    --jq '[.jobs[] | select(.completed_at) | ((.completed_at|fromdate)-(.started_at|fromdate)) / 60 | ceil] | add // 0'
done | paste -sd+ | bc
```
