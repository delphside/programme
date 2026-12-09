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

Every figure is read once a month. The host rows are production reads, which
Claude makes where it can reach production (the programme's
[`CLAUDE.md`](../../../CLAUDE.md)); the two deploy rows are read on rehearsal,
until a production deploy is read; the rest are read from the providers.

| Rows | Source | Who | Command |
| --- | --- | --- | --- |
| memory, swap and CPU | the production host | Claude | `uptime`, `free -m`, `docker stats --no-stream` |
| disk and journal | the production host | Claude | [*How the disk and journal rows are measured*](#how-the-disk-and-journal-rows-are-measured) |
| games in the database and accounts | the admin CLI over loopback | Claude | `sa --json games list --status <status>` for each status, `sa --json users list`; `sa size` and `sa scheduler-health` give the database's size and the scheduler's health |
| a deploy's registry login and image pull | Turpin's deploy on rehearsal | Claude | the login's peak resident memory and the pull's time, read during a deploy |
| Resend email quota, received | Resend's API, with the support poller's key | Claude | [*How the email quota row is measured*](#how-the-email-quota-row-is-measured) |
| Resend email quota, sent | Resend's dashboard | the owner | the same section |
| GitHub Actions minutes | the service desk's workflow runs, by GitHub's REST API | Claude | [*How the GitHub Actions row is measured*](#how-the-github-actions-row-is-measured) |
| Oracle registry, Object Storage and Always Free use | the Oracle Cloud console | the owner | Container Registry's repository sizes, Cost analysis by service, and the Always Free usage view |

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
| — `/var/log/syslog*`, the journal's plain-file copy ([Tile Lite Elite's 4.3.4](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.4-production-environment.md#journald-not-the-container)) | | logrotate's, in the 4.3.4 section linked in this row | |
| **journal** | | the journal caps in [Infrastructure's 3.3.2](../../infrastructure/3.3.2-artefacts.md#the-hosts) | |
| **CPU** | | | |
| **image pull at deploy** | | `pull_timeout` | |
| **games in the database**, waiting games included | | | |
| **accounts** | | | |
| **Resend email quota**: sent and received alike, the game's email and the service desk's | | 100 a day, 3,000 a month (free plan) | |
| **GitHub Actions minutes**: private repositories | | 2,000 min a month (GitHub Free) | |
| **Oracle registry and Object Storage** | | 20 GB Object Storage (Always Free) | |

## How the disk and journal rows are measured

On the production host:

```bash
df -h /
sudo du -xsh /var /usr /home
docker system df
sudo du -sh /var/lib/docker/volumes/tile-lite-elite-data ~/tile-lite-elite/snapshots
du -ch /var/log/syslog* | tail -1
journalctl --disk-usage
```

## How the email quota row is measured

Mail past the day's 100, inbound included, stops the game's verification and
invitation emails for the rest of the day.

Claude counts received mail by day on the production host, with the support
poller's key, whose list call the game's send-only key is refused:

```bash
ENVF=/var/lib/turpin/tile-lite-elite/production/.env
K=$(grep -oP '^SUPPORT_POLL_RESEND_API_KEY=\K.*' "$ENVF" | tr -d "\"'")
curl -sS -H "Authorization: Bearer $K" "https://api.resend.com/emails/receiving?limit=100" \
  | jq -r '.data[]?.created_at' | cut -c1-10 | sort | uniq -c
```

The owner reads the month's sent count, and the busiest day's, in Resend's
dashboard, whose count does not show whether received mail is included
([`TLE_CP_2026_10.md`](TLE_CP_2026_10.md)), and records it as shown.

## How the GitHub Actions row is measured

Only private repositories spend the included minutes, and the service desk is
the only private one. GitHub bills each job's time rounded up to the minute.
From any session that reaches the repository, for a month:

```bash
M=2026-11-01..2026-11-30
for p in 1 2 3; do
  gh api "repos/delphside/service-desk/actions/runs?created=$M&per_page=100&page=$p" --jq '.workflow_runs[].id'
done | while read -r id; do
  gh api "repos/delphside/service-desk/actions/runs/$id/jobs" \
    --jq '[.jobs[] | select(.completed_at) | ((.completed_at|fromdate)-(.started_at|fromdate)) / 60 | ceil] | add // 0'
done | paste -sd+ | bc
```
