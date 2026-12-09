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

Every figure is read by hand. All but the Resend and GitHub Actions rows are
production reads, which Claude makes where it can reach production (the
programme's [`CLAUDE.md`](../../../CLAUDE.md)). The owner reads Resend's sent
count in its dashboard, as the game's key can only send; Claude reads the
received count by Resend's API with the support poller's key, and the GitHub
Actions row from the service desk's job times by GitHub's API.

| Rows | Source | Command |
| --- | --- | --- |
| memory, swap and CPU | the production host | `uptime`, `free -m`, `docker stats --no-stream` |
| disk and journal | the production host | [*How the disk and journal rows are measured*](#how-the-disk-and-journal-rows-are-measured) |
| games in the database and accounts | the admin CLI over loopback | `sa --json games list --status <status>` for each status, `sa --json users list`; `sa size` and `sa scheduler-health` give the database's size and the scheduler's health |
| Resend email quota | Resend's dashboard | [*How the email quota row is measured*](#how-the-email-quota-row-is-measured) |
| GitHub Actions minutes | the service desk's workflow runs, by GitHub's REST API | each job's time, rounded up to the minute as GitHub bills it, summed over the month |

## The rows of *What is consumed, against what ceiling*

| Resource | Consumed | Ceiling | Headroom |
| --- | --- | --- | --- |
| **memory** | | | |
| — server container | | | |
| — web container | | | |
| — swap | | | |
| **disk** | | | |
| — the database volume | | | |
| — pre-deploy snapshots | | [`turpin-N.tgz`](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.4-production-environment.md#the-state-folder) and [`pre-*`](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.4.1-configuration.md#environment-variables) (`SNAPSHOT_KEEP`), each with its own ceiling | |
| — Docker images | | | |
| — `/var/log/syslog*`, the journal's plain-file copy ([Tile Lite Elite's 4.3.4](https://github.com/delphside/tile-lite-elite/blob/main/docs/4.3.4-production-environment.md#journald-not-the-container)) | | logrotate's, in the 4.3.4 section linked in this row | |
| **journal** | | the journal caps in [Infrastructure's 3.3.2](../../infrastructure/3.3.2-artefacts.md#the-hosts) | |
| **CPU** | | | |
| **games in the database**, waiting games included | | | |
| **accounts** | | | |
| **Resend email quota**: sent and received alike, the game's email and the service desk's | | 100 a day, 3,000 a month (free plan) | |
| **GitHub Actions minutes**: private repositories | | 2,000 min a month (GitHub Free) | |

## How the disk and journal rows are measured

On the production host:

```bash
df -h /
docker system df
sudo du -sh /var/lib/docker/volumes/tile-lite-elite-data ~/tile-lite-elite/snapshots
du -ch /var/log/syslog* | tail -1
journalctl --disk-usage
```

## How the email quota row is measured

The owner reads the month's sent and received counts, and the busiest day's,
in Resend's dashboard, whose count does not show whether received mail is
included ([`TLE_CP_2026_10.md`](TLE_CP_2026_10.md)). Mail past the day's 100,
inbound included, stops the game's verification and invitation emails for the
rest of the day. The owner records the count as shown, noting that received
mail may be in it.
