# Test design specification: consumable profiles

Project: delphside/dark-portal#7 *#5 WP B Del 2 of 5: consumable profiles* · type of change: `functional` · route: `Production Release` · release: not yet set

## 1. Rules

Taken from the design documents at 4bf4255 (app 0.1.0),
delphside/dark-portal#7's body and its Decisions table. The documents are drafts
for delphside/dark-portal#7's design. The first version took them at 47c862a. A
rule, condition, outcome or approach item marked *changed*, after its ID or
label, took a new meaning from what the build or a ruling settled; a new ID is
one the build added; the earlier wording is in git history. Decision 13 of
delphside/dark-portal#7 added R11, BC1 to BC8 and PR1 to PR3, and changed C5,
C9, EV-5, H3, H11, REF, U1 and X4. The owner's answer of 2026-11-28 to G43 and
G44 added BC9 to BC13 and changed H11, K6, X3 and X4; BC11 and BC12 are proposed
(G63). Decision 17 (owner, 2026-12-02) added R12 and AH1 to AH7, and changed H0,
H1, H7, TM and DL. The owner's answer of 2026-12-10 (delphside/dark-portal#7's
decision 18) changed AH5, D59.2, D62.2, O43, O113 and TT15's external-access
item. Its extension of the same day (DuckDB's bounds a first line only, the
container's bounds the ones that hold) changed AH5, D62.2, O113 and TT15's
external-access item, added D62.10, a TT15 item and the gap G68, and, by naming
Docker's `/dev/shm`, changed R12, AH4, AH6, D60.1 and O43. Decision 19 (owner,
2026-12-13), with decision 9 extended, replaced the fixed expected refresh
window with a usual refresh time learned from the hours held: it changed BC5,
D10.2, D44, D47, O86, O57, S17, S84, E1, K2 (the pushed objects, and a refused
object being its own error), BK, TD-U, G41, part 9 and TT14, and added BC14 to
BC19, D63 to D68, O114 to O118, S105 to S110 and the gaps G69 to G73, of which
G69, G71 and G73 are closed. The owner's decisions of 2026-12-13 gave each ad
hoc session its own copy of the catalog and a lock the sweep respects, and the
usual refresh time exactly the last 24 held hours: they changed R12, AH1, AH3,
AH5, AH6, AH7, BC14, D10, D44, D57, D58.4, D59.2, D59.3, D60.6, D61.9, D62.6,
D63, O43, O111, O112, O113, O114, S102, TT15 and part 9, and added AH8, AH9,
D69, D70, O119, O120, S111, S112 and the gaps G74 and G75. The design documents
at 4bf4255 say that a session takes no VM-wide lock, and that only a file among
the 24 hours the usual time is learned from counts as unread. That changed H1,
D62.10, D66, BC17, O116 and TT15, and added D66.4. TT15's run at d0344eb (app
0.1.0) found that they still said an idle session loses its folder: that
changed AH3, O110, O113, D58.4, D62.5 and TT15. The design documents
at 1128431 (app 0.1.0) set the caps of delphside/dark-portal#65 *Manage low
memory on the Dark Portal hosts* and its decision 7, the session's
`memory_limit` at 60% of its cap. That changed H7, which leaves the memory
values to 5.4.1; O113 and TT15; and D62.4 and its TT15 item, which run inside
the slice. The test manager's rulings of 2026-12-24 on delphside/dark-portal#7
changed TT10 from its reboot on, TT2, C6's rate, and TT3's memory criterion and
its session's memory limit. The ruling of 2026-12-26 replaced TT3's limit on
how far the session slows the hourly run with the checks of R12, H1 and H10.
The design documents at a676584 (app 0.1.1), for delphside/dark-portal#105
*#5 WP G Del 7 of 7: snapshot expiry by real time* (the release after 0.1.0),
changed K1, D24 and TT12.

| ID | Rule | Source |
| --- | --- | --- |
| R1 | The current auction price of an item can be seen: its lowest price and its fill price. | 5.1.0; 5.2.3 *The price now*; delphside/dark-portal#7 decision 1 |
| R2 | Price history can be seen hourly for 4 weeks, with a daily summary (low, median, volume) kept indefinitely. | 5.1.0; 5.2.3 *History* |
| R7 | Depth: the units listed at or below each price, and turnover per hour as a lower bound. | 5.1.0; 5.2.3 *Depth*, *Flows* |
| R8v | Volume, estimated from listings vanishing between snapshots, can be seen: a certain floor and an inferred estimate side by side. "Beside each margin" waits for stage 3. | 5.1.0; 5.2.3 *Flows*; delphside/dark-portal#7 decision 2 |
| R11 | A change in Blizzard's response format or timing that leaves the data sound is tolerated and recorded as a warning in the run's report and log, for the alerting of delphside/dark-portal#2 *Opportunity alerts*. A change that would leave an hour partial, so that missing listings read as sales, makes the hour a gap. | 5.1.0 R11; 5.2.5 *When Blizzard's response changes*; delphside/dark-portal#7 decision 13 |
| R12 | *changed*: the owner can open a read-only DuckDB session over the lake on the host, able to type any query, beside the hourly and daily jobs. It reads a copy of the catalog of its own, made at its start from the one the writers make (AH8), takes no VM-wide lock and writes nothing but its spill folder and the in-memory `/tmp` and `/dev/shm`, so no job waits for it. The operating system, not the query, sets how much memory and CPU the session can take, and DuckDB holds `DP_ADHOC_MEMORY_LIMIT` within those bounds, so a runaway query is stopped and the jobs carry on. | 5.1.0 R12; 5.3.2 *An ad hoc session*; 5.2.7 *The ad hoc copy*, *Ad hoc session bounds*; delphside/dark-portal#7 decision 17 (owner, 2026-12-02) and decisions 20 and 21 (owner, 2026-12-13) |
| T1 | A snapshot's hour is the UTC hour starting of its `last-modified`: 01:31:40 is 01:00. | 5.2.2 *Times*; 5.4.5 |
| T2 | An event is dated by the hour of the snapshot that first showed it. An hour is *held* where its snapshot was processed. A comparison's `span` is the elapsed hours since the last snapshot held: 1 unless one was missed, null for the first hour collected. A listing's lifetime is the elapsed hours from its posting hour to the hour it was first missing. | 5.2.2 *Times*; 5.4.5 |
| TR | Tiers: **observed** for facts read from a snapshot; **certain** for posted and partly sold; **inferred** for sold, expired and cancelled. | 5.2.2 *How sure a fact is*, the events table |
| Q1 | An item's queue is ordered by unit price ascending, then auction ID descending; position 1 is the head. `units_ahead`, `units_at_or_below` and `lowest` are as 5.4.5 defines them. | 5.1.1; 5.4.5 |
| Q2 | Silver's live listings, as of the last hour processed, are marked against the current snapshot C: intact (same quantity), reduced (lower quantity) or gone (absent). | 5.2.2 *The events* |
| Q3 | The front is every listing ahead of the item's first intact listing; with none intact, the whole queue. Fronts are per item. | 5.2.2 |
| EV-1 | *changed*: an ID in C that is not live is `posted`: its quantity, certain. An ID at or below the highest live ID is still posted, and logged as a warning naming it. An ID that ended and reappears, whatever its value, is logged the same way and left out: no event, no live row and no place in the queue, so no other listing's place counts its units. The check is against every listing record. | 5.2.2 |
| EV-2 | *changed*: a reduced listing is `partly_sold`: the drop, certain, priced at the listing's current price. One behind an intact listing is a sale too, and is logged as a warning naming it. | 5.2.2 |
| EV-3 | *changed*: a gone listing in the front is `sold`: the quantity it had when last seen, inferred. | 5.2.2 |
| EV-4 | *changed*: a gone listing behind an intact one is unsold, certain. Its event carries `tie = true` where **every** intact listing ahead of it has the gone listing's price and the same first-seen hour. Only an `expired` or `cancelled` event can be a tie. | 5.2.2; 5.4.5 `tie` |
| EV-5 | *changed*: an unsold listing `expired` (inferred) where its posting hour is known and posting hour + 12, 24 or 48 lies in [C − span, C], the **shortest** such duration recorded; or where its posting hour is unknown and the lower bound of its last band (`SHORT` 0, `MEDIUM` 30 min, `LONG` 2 h, `VERY_LONG` 12 h) is **under** span hours. A time left that is not a band has no lower bound, so the second condition never holds for it. | 5.2.2, *A time left that is not a band*; 5.4.5 *Types* |
| EV-6 | Every other unsold listing was `cancelled`, inferred. | 5.2.2 |
| EVW | Each gone listing writes exactly one event, `sold`, `expired` or `cancelled`. `rule` is the rule that chose the kind (EV-3, EV-5 or EV-6; EV-1 and EV-2 for their own events); `tie` marks EV-4's exception; every event carries `hour`, `id`, `item`, `kind`, `units`, `unit_price`, `tier`, `rule`, `tie` and `span`, keyed (`hour`, `id`, `kind`). | 5.2.2; 5.4.2; 5.4.5 |
| EV-7 | A live listing's quantity or price that changes other than by a sale keeps the listing as it is now, and a warning names it. A quantity that rises counts as *intact*; a price that changes is kept, and the marks go by quantity alone. Its units sold are the drops and, where it sells, the quantity it then held, so they can exceed its first quantity. | 5.2.2 *A live listing that changes*; 5.4.5 `units_sold` |
| L1 | A live listing is one `live_listing` row and one `listing_hour` row per hour seen. `posted` and `posting_*` are null for a listing in the first snapshot collected or first seen after a gap. An intact listing adds a history row and makes no event. | 5.2.2 *A missed hour*, matrix; 5.4.2; 5.4.5 |
| L2 | *changed*: when a listing ends, its `listing_record` is written and its live and history rows are deleted. The record holds `quantity` when first seen; `first_seen`, `last_seen`, `posted`; `duration` (set only on expiry with a known posting hour); `posting_*` (only where `posted` is known); `ended` (the first hour missing); `outcome`, `outcome_tier`, `tie`; `units_sold` over its life: every drop in its quantity and, where it sold, the quantity it then held, so after a rise it can exceed `quantity`; `end_*` (the queue at the last hour seen); and `end_units_undercut`, the units in listings with higher IDs at a lower price still listed at its last hour. | 5.2.2 *The listing record*; 5.4.2; 5.4.5 |
| L3 | The first snapshot collected has nothing to compare with: its listings become live with no posting hour and it writes no events. Its hour is held, with prices and depth, and with its flows and span null. | 5.2.2 *The events*; 5.4.5 |
| L4 | A rebuild replays bronze in order from its first hour and gives the same silver and gold as an incremental run from that hour. | 5.1.1 *Restarts and recovery*, *Data layers* |
| C0 | `dp collect` collects the *current hour*, fixed when it starts: the hour starting in which it runs, or the hour before where it starts within that hour's retry window (a run delayed to 11:10 takes 10:00). | 5.2.1 *The snapshot* |
| C1 | If bronze holds the current hour's file, `dp collect` exits `0` at once. | 5.2.1 step 1 |
| C2 | A cached token is reused while it has more than the token margin (1 h) left; a token lasts 24 h. A request refused (401) with a cached token takes a new token once. | 5.2.1 step 2, *When it fails*; 5.4.1 |
| C3 | `GET …commodities?namespace=dynamic-eu`. If `last-modified`'s hour is before the current hour, wait the poll interval (2 min) and repeat until the retry window closes (:25 past the next hour); the hour is then a gap, recorded by `dp transform`. If it is the hour after the current one, Blizzard has moved on: the current hour is a gap, exit `75`. If it is later still, the host's clock is wrong: exit `2`. | 5.2.1 steps 3–4; 5.4.1 |
| C4 | The snapshot is parsed as a stream and written under a temporary name; `dp collect` then takes the lock and renames it to `bronze/commodities/eu/YYYY-MM-DDTHH.parquet`, with 5.4.2's columns. | 5.2.1 step 5; 5.4.2 |
| C5 | *changed*: a field in a listing, in its `item` object or at the body's top level beside `auctions` (`_links` is known) that the parser does not know is ignored, whatever it holds, and the hour collected. The warning is `SNAPSHOT_FIELD_NEW`, with `hour` and `fields`: each name once, an `item` field as `item.<name>`, a top-level one as `$.<name>`. | 5.2.5 *When Blizzard's response changes* |
| C6 | *changed*: `dp items` fetches each item ID in bronze's snapshot files with no response in bronze's item files (`static-eu`, `en_GB`), at no more than 50 a second, and writes one `bronze/items/YYYY-MM-DDTHHMMSS.parquet` per run that fetched any, renamed into place under the lock, with `status`. A blip (C8) pauses the whole fetch for the backoff or the `Retry-After` and puts the item at the back of the queue; an item is asked at most 3 times in a run (item attempts), then left to the next run. A 401 takes a new token once and asks again, then is left to the next run; a 400, 403, 408, 500, other status or unreadable body is left to the next run; each of these gives the step exit `3`. A 404 is data, not an error: written with status 404 and no body, logged as a warning, and asked again only by `dp daily`. The profile shows the item's ID until it has a response. Run alone, `dp items` has a pivot of its own, its first request: a failure before it, such as bronze unreadable, stops it with that error's exit, and after it each item is a unit of work the run carries on past. | 5.2.1 *Item data*, *When it fails*; 5.4.1; 5.4.2; 5.4.5 |
| C7 | Requests stay within Blizzard's 36,000 an hour and 100 a second. | 5.2.1 *Limits* |
| C8 | *changed*: a blip is 1.10's: a timeout, an unreachable Blizzard, or a 429, 502, 503 or 504. It is retried with backoff from 30 s, doubling to 5 min, or after the response's `Retry-After`. Any other status, 408 and 500 included, is unexpected. Timeouts are 60 s for the snapshot and 10 s otherwise. | 5.2.1; 5.4.1; 1.10 |
| C9 | *changed*: the hourly timer starts at :35 and the daily at 00:50 UTC, both persistent. The probe timer is PR3's and U1's. | 5.4.1; 5.3.2 *What a host holds*, *Prepare a host for an environment*; 5.1.1 *Restarts and recovery* |
| C10 | The item fetch ends 10 min, the lock wait, before the next hourly timer start, :25 past: no request starts unless its HTTP timeout (10 s) ends before then, and the items not reached wait for the next run. | 5.2.1 *Item data* |
| BC1 | Every warning of a run is logged where it is raised, as a `WARN` line carrying its code. The report's `warnings` lists every warning raised with its own metadata, in the order raised; its `warnings` metadata names their codes, each once, in the order first raised. `dp hourly`'s report lists its steps' warnings. An `hour` in a warning is written `YYYY-MM-DDTHH`. A warning leaves the exit `0` unless something else fails, and then the outcome and the exit are the failure's, with the warnings still listed. Each run reports what it sees, so a change that lasts repeats its warning every hour; raising it is the whole of `dp`'s part, and deduplicating is the alerting's, in delphside/dark-portal#2 *Opportunity alerts*. | 5.2.5 *When Blizzard's response changes*; 5.3.2 *When a job fails*; 1.10 |
| BC2 | A `time_left` that is not one of the four bands, an empty one included, is kept as given in bronze and in silver's `time_left`, and the hour is processed as any other. `dp transform` raises one `TIME_LEFT_UNKNOWN` for the hour, with `hour`, `values` (the distinct values in sorted order) and `listings` (the count of listings holding one). No time left reaches the sold floor or turns a disappearance into a sale. | 5.2.1; 5.2.2 *A time left that is not a band*; 5.4.2; 5.4.5 *Types* |
| BC3 | A needed field missing, of another kind or moved, or a changed structure (*The conditions under BC3, BC4, BC9 and BC11*) makes the hour a gap. The error is fatal `SNAPSHOT_SHAPE_CHANGED`, *unexpected*, exit `70`. Its metadata is `field` (the path: one of the six needed fields, `item`, `item.id`, `auctions`, `auctions[]` or `$`) and `listings` (the count read before the fault). A body that is not JSON, or is cut off, is `SNAPSHOT_BODY_UNUSABLE` (X4). | 5.2.5 *When Blizzard's response changes*; 5.2.1 *When it fails* |
| BC4 | A value `dp` refuses (*The conditions under BC3, BC4, BC9 and BC11*) makes the hour a gap. The error is fatal `SNAPSHOT_VALUE_UNEXPECTED`, *unexpected*, exit `70`, with `field`, `value` (as sent, cut at the *longest quoted value* setting, 64 characters) and `listings`. An `id` or `item.id` of 0 is kept. | 5.2.5 *When Blizzard's response changes*, its table and *Zero IDs and quoted values*; 5.4.1; 5.4.5 *Types* |
| BC5 | *changed*: `dp collect` puts the refresh time, the `last-modified`'s time past the hour, on its report as `refresh_past_hour`, `mm:ss`, where it read a snapshot; a run that read none carries none. The refresh is judged against a usual refresh time learned from the hours held (BC14), by the warnings BC15 to BC17, and the hour is always collected. | 5.2.6 *The refresh time*; 5.2.5 *When Blizzard's response changes*; 5.4.1; delphside/dark-portal#7 decision 19 (owner, 2026-12-13) |
| BC6 | `dp transform` judges the time between the `last-modified` of two held hours that follow one another, with none missed between. Outside the expected refresh interval, 50 to 70 min with both ends included, the hour is still processed, with the warning `REFRESH_INTERVAL_CHANGED`: `hour`, `last_modified`, `previous_last_modified`, `interval_seconds`. | 5.2.6 *A refresh that changes*; 5.4.1 |
| BC7 | Each hour `dp transform` records in `meta.gap` is one warning `HOUR_MISSED`, with `hour`, raised once the hour is recorded. It is the one gap that is a warning. A rebuild of the lake raises the hour warnings (`TIME_LEFT_UNKNOWN`, `REFRESH_INTERVAL_CHANGED`, `REFRESH_HISTORY_UNREADABLE` and `HOUR_MISSED`) again for every hour it processes. | 5.2.1; 5.2.2 *A missed hour* |
| BC8 | An item response that is a JSON object may lack a path the reference table reads (`name`, `item_class.name`, `item_subclass.name`, `sell_price`, `purchase_price`), or have it of another type, a decimal or negative price included. The item is kept, with that field null (`vendor_sell_price` 0). `dp transform` raises one `ITEM_FIELD_MISSING` per path, over the answers new since the table was last built, which a rebuild does not repeat: `path`, `items` (the count) and `first_items` (the lowest item IDs, as many as 5, the *item IDs named* setting). The item never fails. | 5.2.1; 5.4.1 |
| PR1 | `dp probe` reads the `last-modified` of bronze's snapshot of the hour before, takes a token of its own and asks for the snapshot with `If-Modified-Since` that time. A `304` means nothing is newer. A `200` is read for its `last-modified` header and its body is dropped unread. A `last-modified` later than the collected one by less than 50 min (the expected refresh interval's start) is `REFRESH_MORE_OFTEN`: `hour` (the hour before, whose file it compared), `collected_last_modified` and `latest_last_modified`. Later by 50 min or more, or not later, raises nothing. | 5.2.6 *The refresh probe*; 5.4.1 |
| PR2 | `dp probe` writes nothing, takes no lock and so waits for none, caches no token, and never fails or retries. A file that is there but unreadable, a token it cannot take, a request to Blizzard that fails or a `200` without a `last-modified` is `PROBE_FAILED` (`cause`, `cause_message`), with exit `0`. Where the hour before's file is not there, it compares nothing, asks Blizzard nothing and raises no warning. | 5.2.6 *The refresh probe*; 5.1.1 |
| PR3 | The probe runs from `dp-probe@.timer` at 12:05 UTC daily, not persistent, so a host down at 12:05 gets no catch-up run, under a 5 min run time limit (the unit's `RuntimeMaxSec`) and with `Restart=no`. Its two requests take the *HTTP timeout* setting for other requests, 10 s. Its final line carries `total_seconds`, as every job's does. | 5.2.1; 5.4.1; 5.3.2 |
| BC9 | A snapshot that is too small (*The conditions under BC3, BC4, BC9 and BC11*) makes the hour a gap. The error is fatal `SNAPSHOT_TOO_SMALL`, *unexpected*, exit `70`, with nothing in bronze: `listings`, `share`, `previous_listings`, `previous_hour` (the last two absent where there is no earlier hour) and `refused_in_a_row` (absent for an empty snapshot). | 5.2.5 *When Blizzard's response changes*; 5.2.1 *When it fails*; 5.4.1 |
| BC10 | An auction ID that appears more than once in the snapshot makes the hour a gap: fatal `SNAPSHOT_ID_REPEATED`, *unexpected*, exit `70`, with nothing in bronze: `repeated` (the count of IDs repeated) and `first_ids` (the lowest of them, as many as the *repeated IDs named* setting, 5). A bronze file written by an earlier version of `dp collect`, restored or not, that holds a repeated ID is still H11's. | 5.2.1; 5.4.1 |
| BC11 | A real drop, a rerun included (*The conditions under BC3, BC4, BC9 and BC11*), is collected, with the warning `SNAPSHOT_SHRANK` (`hour`, `listings`, `previous_listings`, `previous_hour`, `share` and `run`), and is the yardstick for the hours after it. Each refusal is recorded in `state/snapshot-refused.json`, which holds only the *refusal run* (the consecutive hours collected and refused) ending at the latest refusal and is deleted when an hour is kept. Proposed (G63). | 5.2.5 *A real drop*; 5.4.1 |
| BC12 | A bronze file of an earlier hour that cannot be read is skipped, with the warning `PREVIOUS_HOUR_UNREADABLE` (`file` and `compared_with`, the hour used where there is one): the snapshot is judged against the latest earlier hour that can be read, or none. The warning is on the report whether the hour is kept or refused. DuckDB failing to open to read the earlier hours' files is fatal `PREVIOUS_HOUR_READ_FAILED`, *technical, fundamental*, exit `2`. Proposed (G63). | 5.2.5 *A real drop*; 5.2.1 *When it fails* |
| BC13 | The record of refused snapshots is written to a temporary file of the run's own and renamed into place. A record that cannot be written fails the run as `LOCAL_IO_FAILED`, *technical, fundamental*, exit `2`; its report keeps the refusal's account (whichever of `refused_reason` (the reason code), `listings`, `previous_listings`, `previous_hour`, `share` and `refused_in_a_row` are present) and the run's warnings. A record that exists and cannot be read or parsed starts the refusal run again, with the warning `REFUSED_RECORD_UNREADABLE` (`detail`). `dp daily` removes a `state/snapshot-refused.json.*.tmp` file that nothing has touched for the daily run time limit plus the temporary file margin (167 min), and only such files, never the record or another file in `state/`. | 5.2.5 *A real drop*; 5.2.8 *Expiry* |
| BC14 | *changed*: the usual refresh time is the median of the refresh times past the hour of exactly the last 24 held hours before the hour collected, where one that cannot be read lessens the count and no older hour takes its place (*refresh time history*), and there is none where fewer than 6 are held (*refresh time least history*). Times past the hour are on a circle: :59 and :01 are 2 minutes apart, and the median is taken after cutting the circle at its largest gap between two times, the earliest where several are as large. With an even count it is the time half way between the two middle ones, rounded down to the second. One rule computes it, in `dp collect`'s `refresh` module, and `dp transform` uses the same, so a rebuild of the lake finds what the hours found. | 5.2.6 *The usual refresh time*; 5.4.1; delphside/dark-portal#7 decision 19 (owner, 2026-12-13) |
| BC15 | A refresh further than the *refresh time tolerance* (10 min) from the usual refresh time, exactly the tolerance not being further, with at least 6 hours held, is the warning `REFRESH_TIME_MOVED`: `hour`, `refresh_past_hour`, `usual_refresh_past_hour`, `hours_learned_from` and `tolerance`; the hour is collected, exit `0`. Each hour of a lasting move warns until the usual time follows it, which takes about half the history's hours, and then stops by itself. A rebuild of the lake does not raise it again, since it is collect's. | 5.2.5 *When Blizzard's response changes*; 5.2.6 *The usual refresh time*; 5.4.1 |
| BC16 | A usual refresh time within the *refresh boundary margin* (5 min, included) of the hour's start, either side, is the warning `REFRESH_NEAR_HOUR_BOUNDARY`: `hour`, `usual_refresh_past_hour`, `hours_learned_from` and `margin`, on every run while it is true; it needs at least 6 hours held, and a rebuild does not raise it again. The hour is collected, exit `0`. | 5.2.5 *When Blizzard's response changes*; 5.4.1 |
| BC17 | *changed*: the usual time is learned from the held hours that can be read; a file among the 24 held hours it is learned from that cannot be read gives no time, lessens the count and has no older hour take its place, and a bronze folder that cannot be listed or a DuckDB that cannot be opened leaves none. Each is the warning `REFRESH_HISTORY_UNREADABLE`: `hour`, `files` (the count of those history hours unread) and `detail` where nothing could be read, raised by `dp collect` and by `dp transform` for the hour it handles; the hour is collected or processed, exit `0`. | 5.2.5 *When Blizzard's response changes*; 5.2.6 *The usual refresh time* |
| BC18 | `dp transform` records a move of the schedule in `reference.refresh_move` (`market`, `hour`, `kind`, `refresh_past_hour_seconds`, `usual_refresh_past_hour_seconds`, `hours_learned_from`, `recorded_at`), in the transaction of the hour that shows it, once, as a row of kind `moved` or `ended` (*The conditions under BC18*). A move is recorded only where a usual time was learned before it. A retry or a rebuild of the lake writes the same rows, from the hours it processes; an hour processed before migration 6 is not looked back at. | 5.2.6 *A move of the schedule is recorded*; 5.4.2 *reference*; 5.4.5 |
| BC19 | A refresh that jitters breaks nothing and double-counts nothing. Bronze holds one file for an hour, and a rerun in a collected hour fetches nothing, so a second refresh inside an hour is never read and the next hour is compared with the snapshot the run took, span 1. A refresh that skips an hour, at 10:59:59 and then 12:00:01, leaves hour 11 with no snapshot: the run for hour 11 is served the next hour's snapshot and the hour is a gap, and hour 12 is compared with hour 10, span 2, with `HOUR_MISSED` for hour 11. An event is dated to the hour that shows it, with its span, so none is dated to a missed hour and none counted twice. | 5.2.1 *The snapshot*; 5.2.6 *Jitter and change*; 5.2.2 *A missed hour* |
| AH1 | *changed*: the copy of the catalog for ad hoc sessions is `lake/adhoc/catalog.sqlite` under the data folder. `dp hourly` makes it as its last step, after `export`, so after its commit and while it still holds the VM-wide lock; `dp daily` makes it after its expiry and its clearing of stale temporary files, before it asks again for items. It is a file copy written to a temporary file of the run's own, synced and renamed into place, so a reader sees all of the old copy or all of the new one and one copy file is left; a session does not open this shared copy itself, since DuckDB's SQLite catalog reopens its file by path as it reads (AH8). A lake with no commit yet has no catalog, so there is nothing to copy, and no warning. The step's time is `adhoc_seconds`, in the final line of each job. | 5.2.7 *The ad hoc copy*; 5.1.1; 5.3.2 *Job timings* |
| AH2 | A copy that cannot be made is the warning `ADHOC_COPY_FAILED` (`detail`), with exit `0`: the hour or the day is not failed, no error is carried and the previous copy stays. A rollback journal (`catalog.sqlite-journal`) or a write-ahead log (`catalog.sqlite-wal`) beside the catalog is a write that did not finish, so the catalog alone is not whole: the copy is not made, and that is such a failure, as is a `lake/adhoc` that cannot be made as a folder. | 5.2.1 *When it fails*; 5.2.7 *The ad hoc copy* |
| AH3 | *changed*: `dp daily` removes a `lake/adhoc/catalog.sqlite.*.tmp` file that nothing has touched for the daily run time limit plus the temporary file margin (167 min, *DuckDB spill folder stale after*), never the copy. It removes an `adhoc-XXXXXX` folder under `state/duckdb-tmp/` that nothing has touched for that long as it does any spill folder (K6), by age, sparing a stale one whose lock a running session holds (AH9), however long that session has been idle; a killed session's folder, its lock free, goes. A folder touched within that age is kept. | 5.2.7 *The ad hoc copy*; 5.2.8 *Expiry*; 5.3.2 *An ad hoc session*; 5.4.1 |
| AH4 | *changed*: `dp-adhoc` runs the session in a container bounded by the operating system, from the settings: `--memory` and `--memory-swap` from `DP_ADHOC_CONTAINER_MEMORY` (the session's own cap, apart from the jobs' `DP_CONTAINER_MEMORY`), `--oom-score-adj 1000` so that the kernel kills the session before a job, `--pids-limit 256`, `--cpus` from `DP_ADHOC_THREADS`, `--cpu-shares 64` so that the jobs win, no network, no capabilities and no new privileges (`--security-opt no-new-privileges`), and a read-only root file system (`--read-only`) with `/tmp` an in-memory `tmpfs`, which counts against the session's cap, beside Docker's default in-memory `/dev/shm`. It uses neither `nice` nor `ionice`, which would act on the launcher and not on the container. | 5.3.2 *An ad hoc session*; 5.2.7 *Ad hoc session bounds*; 5.4.1 |
| AH5 | *changed*: inside the container DuckDB's `memory_limit` and `threads` are set from `DP_ADHOC_MEMORY_LIMIT` and `DP_ADHOC_THREADS` and locked at the end of the start-up (*The start-up under AH5*), so `SET` cannot change them. The start-up runs in the order in *The start-up under AH5*, and ends with external access off, so a query meets DuckDB's bounds, a first line only, and the container's, the ones that hold whatever is typed (*DuckDB's bounds under AH5* and *The container's bounds under AH5*). DuckLake is attached `READ_ONLY` against the session's own copy (AH8), over the live `lake/data/`, with `bronze/` beside it. Nothing written to the in-memory `/tmp` or `/dev/shm` outlives the session. DuckDB's `-safe` mode is not used: the lake needs extensions that it refuses. | 5.3.2 *An ad hoc session*; delphside/dark-portal#7 decision 18 (owner, 2026-12-10) |
| AH6 | *changed*: the session's spill folder is `adhoc-XXXXXX` under `state/duckdb-tmp/` in the data folder, its one writable volume beside the in-memory `/tmp` and `/dev/shm` (AH4), set as DuckDB's `temp_directory`. It also holds the session's copy of the catalog (AH8) and its lock file (AH9). The launcher makes it, makes it over to `DP_RUN_USER` (it may be run as root) and removes it on exit, the copy with it, whether the session ended or failed. It refuses with exit `2`, and runs no container, where `state/duckdb-tmp` is not there (a job makes it, and the launcher does not) or the `chown` fails. It leaves nothing behind, and the shared copy is untouched. | 5.3.2 *An ad hoc session* |
| AH7 | *changed*: the launcher takes no VM-wide lock, only a shared lock on its `session.lock` (AH9). It refuses, with no container run and the cause said, with the statuses `2`, `64` and `75`, and `--help` is `0`; *The exits under AH7* holds every status, the session's own and the container's included. | 5.3.2 *An ad hoc session*, *Exits*; 5.1.1 |
| AH8 | Each session takes its own copy of the catalog: the launcher copies the shared copy, `lake/adhoc/catalog.sqlite`, into the session's spill folder at its start, makes the copy over to `DP_RUN_USER` and attaches that copy `READ_ONLY`. The shared copy's folder is neither mounted nor in `allowed_directories`. The session sees the lake as of its own start, even when `dp hourly` renames a new shared copy in, and a new session sees the new one. A copy that cannot be made, or a `chown` of the copy that fails, is exit `2` naming the file, with no container run and nothing left. | 5.3.2 *An ad hoc session*; 5.2.7 *The ad hoc copy*; delphside/dark-portal#7 decision 20 (owner, 2026-12-13) |
| AH9 | The launcher holds a shared lock on `session.lock` in the spill folder while the container runs, made over to `DP_RUN_USER` like the folder, and a `chown` of it that fails is exit `2`, as is a lock it cannot take, with no container run. `dp daily`'s sweep of spill folders spares a stale folder whose lock it cannot take exclusively without waiting, counting it in `spill_folders_in_use` on its final line. It fails closed: a lock file it cannot open, or cannot try, spares the folder and is logged. A folder with no lock file, or a free lock, is removed by age as before (AH3). A launcher killed while its container still runs releases the lock only once the docker client ends too. | 5.3.2 *An ad hoc session*; 5.2.8 *Expiry*; delphside/dark-portal#7 decision 21 (owner, 2026-12-13) |
| H0 | *changed*: `dp hourly` runs `collect`, `items`, `transform` and `export`, in that order, and runs the last three whatever `collect` returned, then the copy of the catalog for ad hoc sessions (AH1) last. Each of the four can be run alone. It exits with `collect`'s exit where that is not `0`; otherwise `3` where a later step failed, which the copy never does (AH2); otherwise `0`. Where the lock is held past the lock wait the later steps, the copy included, do not run, and the exit is `collect`'s where that is not `0`, otherwise `75`. | 5.1.1; 5.2.1 *When it fails*; 5.2.7 *The ad hoc copy* |
| H1 | *changed*: every `dp` subcommand that writes takes the VM-wide lock (`DP_LOCK_FILE`), whether a timer or a person starts it. It waits up to 10 minutes, then exits `75`. `dp collect` takes it only to rename its file, so polling holds no lock; `dp hourly` then holds it, without release, from that rename through `export`. Where `collect` took none (its hour was collected already, or it failed first), `dp hourly` takes it for `items`. An ad hoc session takes no VM-wide lock and reads a copy of its own, made from the copy the lock's holder made (AH1, AH8), so it can neither wait for a job nor make one wait. | 5.1.1; 5.2.1; 5.2.7 *The ad hoc copy* |
| H2 | *changed*: the pivot is the bronze file. A snapshot error ends `dp collect` with its exit; an `items`, `transform` or `export` error is logged with its type and, under `dp hourly`, gives that step exit `3`. Run alone, `dp transform` and `dp export` exit by a fatal error's type, `dp export` `3` for an error it carried on past and `dp items` `3` for a failure after its first request. | 5.1.1; 5.2.1 *When it fails* |
| H3 | *changed*: `dp transform` processes every bronze hour after the high-water mark (`processed`'s latest hour), in order, one commit per hour. It records each hour missing between two snapshots held in `meta.gap` with `found_at`, in the later hour's transaction; a latest hour not yet collected is found by a later run. A failed hour is reprocessed by the next run. Each hour recorded is also the warning `HOUR_MISSED` (BC7). | 5.1.1; 5.2.1; 5.2.2; 5.4.2 |
| H4 | An hour already processed is never processed again. | 5.4.2 `processed` key; 5.1.1 |
| H5 | After a missed hour, the comparison runs from the live listings to C; events are dated to C with the span. | 5.2.2 *A missed hour* |
| H6 | The hour's gold rows (`item_hour`, `price_level_hour`) are written once its events are in: prices and depth from the live listings, flows from the events. | 5.2.2 matrix |
| H7 | *changed*: the hourly and daily jobs run DuckDB with `memory_limit` 1 GB and `threads` 1. Their containers' memory cap is `DP_CONTAINER_MEMORY`. An ad hoc session has limits of its own (AH4, AH5): a container cap, `DP_ADHOC_CONTAINER_MEMORY`; `DP_ADHOC_MEMORY_LIMIT` at 60% of that cap's figure, rounded down; and `DP_ADHOC_THREADS` 1. Each cap fits inside `dp.slice`, the memory slice for Dark Portal's containers that delphside/dark-portal#65 *Manage low memory on the Dark Portal hosts* designs. The caps' and limits' values are 5.4.1's, set by delphside/dark-portal#65, and no test asserts one: each takes its value from the setting. | 5.4.1; 5.2.7 *Ad hoc session bounds* |
| H8 | *changed*: `dp daily` retries itself on exit `75`, with no unit restarting it (`Restart=no`): after the daily retry interval (15 min, from the end of one attempt to the start of the next), for as long as the next attempt would start before the earlier of 03:00 UTC on the day the run started and the daily retries span (130 min) after the run's start. It exits with the last attempt's status, so `75` where the retries ran out; a start at or after 03:00 UTC, such as a persistent timer's catch-up, makes one attempt. The hourly unit does not restart either; its next timer start is its retry. | 5.1.1 *Restarts and recovery*; 5.4.1; delphside/dark-portal#7 decision 12 (owner, 2026-11-26) |
| H9 | A reboot loses no hour that can still be fetched: a run missed while the host was down starts when it is back, and `dp collect` takes the current hour as C0 fixes it. | 5.1.1 *Restarts and recovery*; 5.2.1 |
| H10 | *changed*: one hourly processing bound, 5 min, covers the `transform` and `export` of an hour together, and a run over it is logged as a warning. A run's own work (opening the lake, the reference rebuild, the export's table rewrites and `profiles.sql`) counts against the bound, shared equally across the hours the run processed. `dp transform` or `dp export` run alone counts its own time against the same bound. | 5.4.1 |
| H11 | *changed*: a bronze file that is unreadable (`BRONZE_HOUR_UNREADABLE`), or holds a repeated ID, a null or another hour than its name (`BRONZE_HOUR_INVALID`), is unexpected: `dp transform` stops at that hour, keeping the hours before it, and every run stops there until the file is repaired; run alone it exits `70`. A time left that is not a band is BC2's. `dp collect` refuses a repeated ID before it reaches bronze (BC10), so only a bronze file written by an earlier version of `dp collect`, restored or not, has one. | 5.2.1 *When it fails* |
| TM | *changed*: every job's final line carries `total_seconds` and each step's seconds, for the steps the run reached (it got to the step, whether the step ran, was skipped or was left; a close that fails is reached but has no `close_seconds`): for `dp hourly`, `collect_seconds`, `items_seconds`, `transform_seconds`, `export_seconds` and `adhoc_seconds`; for `dp daily`, `close_seconds`, `export_seconds`, `push_seconds`, `expiry_seconds`, `temporary_seconds`, `adhoc_seconds` and `items_retry_seconds`, with `attempts`, the count; a single-step command carries its total. A step the run never reached has no key, never null or `0`: under `dp hourly` where the lock is held past the wait, only `collect_seconds` and the total; under `dp daily` every step after the close has its key once the close has ended, one skipped or left included, which shows a time near zero, and only the total and `attempts` where the run ends before. The step times are the last attempt's, and `total_seconds` the whole run's. | 5.3.2 *Job timings*; owner, 2026-11-26 |
| U1 | *changed*: the units: the hourly timer starts at :35 UTC and the daily at 00:50 UTC, both persistent; the probe timer starts at 12:05 UTC and is not persistent; the three services have `Restart=no`; `RuntimeMaxSec` is 55 min for the hourly (the item fetch's end, 50 min after the start, and the 5 min bound) and 165 min for the daily (the 130 min retries span, the 10 min lock wait, the 15 min day close bound and the 10 min after-close allowance), each derived from 5.4.1's settings, and 5 min for the probe, its run time limit. `systemctl list-timers 'dp-*'` shows three timers. `dp-run` run by hand while its job's run is live exits `75`; with the lock file missing, a `DP_ENV_FILE` that names no environment or a stopped container holding the name, the run by hand exits `2`, and `dp-run` never makes the lock file. A unit that shows `failed` is a run that did not complete; a run over its limit is stopped, and the next timer start repeats what it left. | 5.3.2 *When a job fails*, *What a host holds*, *Prepare a host for an environment*, *`dp-run`'s exit statuses*; 5.4.1; 5.1.1 |
| P1 | *changed*: the profile view has a row for each item with an `item_hour` row at the latest hour: every commodity listed then (about 10,500) and each whose listings all ended in that hour. The view is filterable by name, class and subclass. | 5.2.3 *Which items*; 5.4.2 *Views and macros*; delphside/dark-portal#7 decision 3 |
| P2 | Lowest is the lowest unit price in the latest snapshot. | 5.2.3 |
| P3 | *changed*: fill price for N is the average unit price of the cheapest N units, with the units it covers; where fewer than N are listed, it covers all and says how many; where none are, both the price and the units are null. N below 1, or not a whole number, is refused. It is held to two decimal places of copper, rounded half away from zero. | 5.2.3; 5.4.2; 5.4.5 |
| P4 | *changed*: default N is the median hourly `sold_estimate_units` over the default N window (7 days) ending at the hour, rounded up, at least 1; where the window holds no hour to count, it is 1. A window ending at an hour holds that hour and the hours before it, to the window's length: 168 hours for 7 days. An item with no row in a held hour counts that hour as 0 (P14). | 5.2.3 *The price now*; 5.4.2 `default_n`; 5.4.1 |
| P5 | *changed*: prices are shown beside the vendor sell price (`vendor_sell_price`, 0 where the body gives none). A profile does not show `purchase_price` or `vendor_sells`. | 5.2.3; 5.4.5 |
| P6 | *changed*: the depth ladder runs from the lowest price up: units at the price, units at or below, and hours = units at or below ÷ the mean hourly sold estimate over the hours held in the 24 h turnover window; null (*no sales seen*) where the window sold nothing. It stops at the first price whose hours reach 48, which it shows, or at the last price. | 5.2.3; 5.4.1 |
| P7 | Flows per hour: posted (EV-1), sold floor (EV-2), sold estimate (floor + EV-3), expired (EV-5), cancelled (EV-6). Posted and the floor are lower bounds; R7's turnover per hour is shown as the sold floor, with the estimate beside it. | 5.2.3 *Flows* |
| P8 | Hourly history for the hourly keep: lowest, fill price for any N, units listed, ladder and flows. | 5.2.3; delphside/dark-portal#7 decision 5 |
| P9 | `dp daily` writes `item_day`: the lowest of any hour; the median hourly fill price at the default N at 00:00 that day (`DECIMAL(18, 2)`), over the hours with any listed, null where none had; posted, floor and estimate, each summing the day's hours that are not null; `hours_held`. A day is closed once each of its hours is processed or recorded as a gap; the hours before the first snapshot collected are not the day's, so the first day closes on the hours it has. `dp daily` closes every day that can be closed and is not (DC). | 5.2.3 *History*; 5.4.2; 5.4.5 |
| P10 | A missed hour shows as a gap, never as a zero. | 5.2.3 |
| P11 | *changed*: the `profile` view gives each item with a row at the latest hour: the reference columns (`name` is the ID until there is a response), `lowest`, `units_listed`, the fill price at default N and the units it covers, and each flow's total over every hour held in the turnover window. | 5.4.2 |
| P12 | *changed*: the views and macros are defined once in `sql/profiles.sql` over the gold and reference table names, with the three windows read from settings macros that `dp` makes; `dp` loads it over the lake; `export/profiles.sql` is views named as those tables over the export's files, the settings macros, then `sql/profiles.sql` unchanged, so a client computes nothing of its own. A client sets `export_dir` to the export's folder first; unset, the views read the working folder. | 5.1.1; 5.4.2; 5.2.3 *Clients* |
| P13 | An item with no listings in an hour, but listings the hour before, has an `item_hour` row with no lowest price (`lowest` null) and its flows. | 5.2.3 *History*; 5.4.5 |
| P14 | *changed*: a median or a mean of hourly flows, the default N (P4) and the depth ladder's divisor (P6), counts only the hours held with a span of 1, since an hour after a gap holds the flows of several; an item with no row in such an hour counts it as 0. A total, a day's (P9) or the profile's (P11), takes every held hour, and so does a day's median fill price. An hour is *held* in gold where any item has a row for it. | 5.2.3 *The price now*, *History*; 5.2.2 *Times* |
| P15 | `hourly_history` gives each `item_hour` row with the item's name, `daily_summary` each `item_day` row with the item's name, and `held_hour` the hours gold holds with their span. | 5.4.2 *Views and macros* |
| X1 | Exit `0`: done, with at most warnings. | 1.10; 5.2.1 |
| X2 | Exit `75`: a timeout, 429, 502, 503 or 504 when the retry window closes; `last-modified` still before the current hour when it closes; `last-modified` in the hour after the current one, the current hour a gap; the lock wait running out. | 5.2.1 *When it fails* |
| X3 | *changed*: exit `2`: a new token refused (401), including after a cached one was refused; 403 or 404 on the snapshot; a `last-modified` whose hour is two or more after the current one; disk full; DuckDB failing to open to read the earlier hours' bronze files in `dp collect` (`PREVIOUS_HOUR_READ_FAILED`, BC12); another file in the data folder that cannot be read or written, the record of refused snapshots included (`LOCAL_IO_FAILED`, BC13); the lake that cannot be opened (`LAKE_UNAVAILABLE`) in `dp transform` or `dp export` run alone; DuckDB out of memory (`OUT_OF_MEMORY`) in `dp transform` run alone, in opening or migrating the lake in `dp export` run alone, and in `dp daily` before its pivot (DX). | 5.2.1 *When it fails*; 5.1.1 *Restarts and recovery* |
| X4 | *changed*: exit `70`: Blizzard answers 400, 500 or another status, a body the parser cannot use (`SNAPSHOT_BODY_UNUSABLE`), or no `last-modified`; a needed field missing, of another kind or moved (`SNAPSHOT_SHAPE_CHANGED`, BC3); a value the column cannot hold (`SNAPSHOT_VALUE_UNEXPECTED`, BC4); a snapshot with no listings or too few (`SNAPSHOT_TOO_SMALL`, BC9); a repeated auction ID (`SNAPSHOT_ID_REPEATED`, BC10); DuckDB failing to write a bronze file in `dp collect` (`BRONZE_WRITE_FAILED`, out of memory included); in `dp items` before its first request, DuckDB failing to open its store for the responses (`BRONZE_WRITE_FAILED`) or to read bronze (`BRONZE_READ_FAILED`); in `dp transform` run alone, a fatal unexpected error, such as a failure of the lake (`LAKE_FAILED`) or a bronze file error (H11); in `dp export` run alone, an unexpected error in opening or migrating the lake (`LAKE_FAILED`). | 5.2.1 |
| X5 | *changed*: exit `3`: under `dp hourly`, an item lookup (401 included, 404 not), the transform or the export failed after the pivot; run alone, `dp items` where an item lookup fails or DuckDB fails to write the item responses after its first request, and `dp export` where it carried on past an error, out of memory in reading the committed hours, rewriting `item_day` or `item`, or writing an hour included. | 5.2.1 |
| X6 | Before the pivot a failure leaves no temporary or partial file. Usage errors exit `64`; a signal is unexpected; errors are 1.10's result object; a business error is logged at `INFO`, a technical one at `WARN`. | 1.10 |
| DX | *changed*: `dp daily`'s pivot is the day's commit. It exits `75` where the lock is held past the wait, the day before cannot yet be closed or too little time is left before the daily deadline to close; `2` where a technical, fundamental error stops it before the pivot, such as `LAKE_UNAVAILABLE`, a full disk, or DuckDB out of memory in opening the lake, migrating it, loading the profiles or the close; `70` on an unexpected error there; `3` where the export, a push, a deletion, the clearing of temporary files or an item retry fails after it, or is left because the daily deadline passed, which the next run repeats; otherwise `0`, an item answering 404 again included. | 5.1.1 *Restarts and recovery*; 5.2.8 *The daily deadline* |
| K1 | *changed*: `dp daily` deletes lake rows older than their keep (hourly gold 4 weeks; daily, silver and `meta` kept), then their files by DuckLake's snapshot expiry and file clean-up, every night whether or not a row was deleted, so a clean-up that failed is repeated. The expiry removes, by ID, every snapshot whose time is before *the bound* (the run's start less the lake snapshot keep, 7 days, compared as timestamps), except the latest snapshot, so a past state is queryable for that time; the clean-up then deletes the files no remaining snapshot holds. The run's report names the bound and the IDs expired. A keep deletes what is older than it, by the hour or day the row or file is for. | 5.4.2 *Expiry*; 5.2.8 *Expiry*; 5.4.1 |
| K2 | *changed*: `dp daily` pushes bronze to the bucket under its host paths, and `daily/item_day.parquet`, `daily/item.parquet` and `daily/refresh_move.parquet`, copies of the export's, every run; one object refused is that object's error, and the rest are pushed. It deletes host bronze *snapshot* files older than 7 days once the bucket holds them (K5), or with no bucket (`DP_BUCKET` empty) once past the keep; item files are kept. The bucket keeps `bronze/` a year by its lifecycle rule, and `daily/` indefinitely. | 5.1.1; 5.4.2 *The bucket*, *Expiry*; 5.2.8 *The bucket's failures*; 5.4.1 |
| K3 | `dp daily` deletes export hour files older than the hourly keep. | 5.4.2 *Expiry* |
| K4 | `dp daily` asks again for each item whose latest response is a 404. | 5.1.1; 5.2.1 *Item data* |
| K5 | The push: what the bucket holds is what `state/bucket-pushed.txt` records, a first line naming the bucket (`DP_BUCKET`), then one host path to a line, each recorded once its push has succeeded; a record of another bucket, or without the line, is read as empty, so nothing is taken to be in this bucket and no host snapshot is deleted on it. Each object is one HTTPS `PUT` to the write-only pre-authenticated URL in `DP_BUCKET_ACCESS_FILE` (read only where `DP_BUCKET` is set), which is a secret. A blip (C8, with the bucket's `Retry-After`) is asked again after the backoff, up to 3 attempts for one object in a run, each upload bounded at 5 min; an object put after being asked again is a warning (`PUSHED_AFTER_RETRIES`, named in `objects_pushed_after_retries`) and the run exits `0`. A 500 or any other unexpected status is that object's own error and the push carries on; a bronze file that cannot be read on the host is skipped the same way; both exit `3`. What every later object would meet, a bucket still down after the attempts or the access refused (`BUCKET_ACCESS_REFUSED`), ends the push, and the error says how many objects were left. | 5.4.2 *The bucket*; 5.2.8 *The bucket's failures*; 5.3.2 *The bucket's access*; 5.4.1; 1.10; delphside/dark-portal#7 decision 10 (owner, 2026-11-26) |
| K6 | *changed*: `dp daily` removes the `*.tmp` files a killed run left in bronze, except one a running run may still be writing: a file is stale only after its work's end plus the lock wait plus the temporary file margin (2 min). A snapshot's work ends at the close of the retry window of the hour in its name plus the snapshot HTTP timeout; an item run's, at the end of its fetch. Every DuckDB connection spills to a folder of its own, `state/duckdb-tmp/<pid>-<16 hex random>`, which the job removes when the connection closes; `dp daily` removes one that nothing has touched for the daily run time limit plus the temporary file margin (167 min); BC13 sets the same sweep for the temporary files of the record of refused snapshots. | 5.2.8 *Expiry*; 5.4.2 *The lake*; 5.4.1 |
| DL | *changed*: `dp daily` holds the lock from its start. The daily deadline is the lock wait before the next hourly run starts (01:25 for an attempt that takes the lock at any time from 00:50 to 01:34). After the close the order is the export, the push, the deletions, the stale temporary files, the copy of the catalog for ad hoc sessions (AH1), then asking again for items. The deadline gates the push; the lake's row deletion, its file clean-up following once it has started; and asking again for the items that answered 404: past it none starts, and a push never starts an attempt or a wait that could end after it; each left is one error saying what and how many, and the run exits `3`. The export runs past the deadline, and so do the deletion of export hour files (K3), the deletion of host bronze snapshots (K2), the clearing of stale temporary files and spill folders (K6) and the copy of the catalog for ad hoc sessions (AH1). The daily after-close allowance (10 min) is the time for these and for the lake's row deletion, with its file clean-up, once started. The export is timed (`export_seconds`), and only the daily run time limit (165 min) bounds it: an export still running when the run reaches that limit is stopped, and the next run repeats it. The close is timed: over the day close bound (15 min) it is a warning (`DAY_CLOSE_OVER_BOUND`) and is not aborted. An attempt holding the lock with less than the day close bound plus the allowance, 25 min, before its deadline closes nothing, releases the lock and exits `75` (`DAILY_TOO_LATE_TO_CLOSE`); one with that or more closes. | 5.2.8 *The daily deadline*; 5.4.1; 5.1.1; 5.3.2 *Job timings* |
| DC | A day is closed where `meta.day_closed` has a row for it or `item_day` has rows for it, as in a lake rebuilt with `item_day` restored: such a day is never recomputed, and the close only records it in `meta.day_closed`, in the transaction of the days it closes. `meta.day_closed` records every day closed, one with no item row included. A day whose 00:00 is past the hourly keep but whose later hours are in the lake is closed. A closable day never closed with no hour left (every hour past the hourly keep) cannot be closed: `dp daily` warns naming it (`DAY_EXPIRED_UNCLOSED`), lists it in `days_expired_unclosed` and records it in `meta.day_expired` in the close's transaction, so the warning is given once. An hour of the day before neither processed nor a gap stops the run before it does anything else, exit `75`. The run's report is a warning whenever any warning was raised in it (`DAY_EXPIRED_UNCLOSED`, `DAY_CLOSE_OVER_BOUND` or `PUSHED_AFTER_RETRIES`), logged as it is raised, and an error where a step failed. | 5.2.8 *Closing a day*; 5.1.1 *Data layers* |
| E1 | *changed*: `dp export` writes, each under a temporary name then renamed: a `price_level_hour` and an `item_hour` file per committed hour within the hourly keep that the export lacks, oldest first (an hour with no rows has a file with the columns and no rows); `item_day.parquet`, `item.parquet` and `refresh_move.parquet` rewritten only where the table differs from the file; `profiles.sql` rewritten only where its text differs. A run with nothing new writes nothing. It removes any `*.tmp` file a killed run left, under the lock. A copy taken mid-run may be uneven; the next copy levels it. | 5.4.2 *The export*; 5.1.1; delphside/dark-portal#7 decision 8 |
| SEC | *changed*: the client secret comes from `DP_BLIZZARD_CLIENT_SECRET_FILE`, and the bucket's pre-authenticated URL from `DP_BUCKET_ACCESS_FILE`; neither ever appears in logs, bronze or the export. | 5.4.1; 5.3.2; delphside/dark-portal#7 decision 10 (owner, 2026-11-26) |
| REF | *changed*: reference is fetched once per item in stage 1; `reference.item` takes the latest response with status 200 per item from bronze, by `fetched_at` then file name. A 404 is no answer: an item with only 404s has no row, and one whose latest response is a 404 after a 200 keeps the 200's. Where the body lacks the path of `name`, `item_class.name`, `item_subclass.name`, `sell_price` or `purchase_price`, or has it of another type (a decimal or negative price included), that column is null (`vendor_sell_price` 0) and the item is kept (BC8); `purchase_price` is otherwise kept as given, 0 staying 0; a body that is not a JSON object is unreadable and fetched again (C6); `vendor_sells` is `BOOLEAN` true, false or null, and null (unknown) for every item now. `dp transform` rebuilds it once a run, after the hours, as its own transaction, writing nothing where the rebuilt table equals the one held; a bad item file fails that step, not an hour. | 5.1.1; 5.4.2 *reference*; 5.4.5; delphside/dark-portal#7 decision 11 (owner, 2026-11-26) |
| BK | *changed*: the backup is what the bucket holds and keeps: bronze, pushed by `dp daily` and kept a year, and the daily history (`daily/item_day.parquet`, `daily/item.parquet` and `daily/refresh_move.parquet`), pushed by `dp daily` and kept indefinitely. The restore from it after a lost host, its steps and its drill, are in delphside/dark-portal#38 *Restore Dark Portal after a lost host*. | 5.1.1 *Restarts and recovery*, *Data layers*; 5.4.2 *The bucket* |

**The conditions under BC3, BC4, BC9 and BC11.**

- BC3, a needed field missing: a listing lacking `id`, `item`, `item.id`,
  `quantity`, `unit_price` or `time_left`.
- BC3, a needed field of another kind: text, a boolean, null, an array or an
  object where a number is needed, or a `time_left` that is not text.
- BC3, a changed structure: `item` not an object, `item.id` moved, `auctions`
  missing, renamed or not a sequence, a listing not an object, or the body valid
  JSON but not an object.
- BC4, a number the column cannot hold: negative (`-0` included), a decimal (a
  number written with a fraction or an exponent, `2.0` and `1e3` included), or
  above the column's range (`UINTEGER` for `quantity` and `item.id`, `UBIGINT`
  for `id` and `unit_price`).
- BC4, a `quantity` or `unit_price` of 0.
- BC4, text that `dp` keeps, `time_left`, over the *longest text* setting, 32
  bytes.
- BC9, a snapshot with no listings: always a gap.
- BC9, a snapshot with fewer than the *smallest snapshot* share (50%) of the
  listings of the latest earlier hour bronze holds that can be read: exactly the
  share is kept, and with no such hour any snapshot with a listing is kept.
- BC11, the *smallest snapshot run* (3) of hours in a row each refused as
  `SNAPSHOT_TOO_SMALL`: the last is a real drop. *In a row* means consecutive
  hours collected and refused: an hour of normal size, or a missed hour, ends
  the refusal run. An empty snapshot is never kept as a real drop, and neither
  counts nor ends the refusal run.
- BC11, a rerun (`dp collect` run again for an hour it refused): the refusal run
  before it is the entries before that hour, which the record keeps, and the
  hour has one entry, which takes its `empty` mark from the latest attempt.
  Entries after the hour are dropped, which happens only if the clock went back.
  A rerun that is still small has the same `refused_in_a_row` as the first
  attempt, and one that reaches the *smallest snapshot run* is kept as a real
  drop; one of normal size, or kept as a real drop, clears the record as any
  other hour does.

**The conditions under BC18.**

- `moved`: a run of at least two hours in a row, each further than the
  tolerance from the usual time before it. It is recorded when the second is
  processed, with the first one's hour, its refresh time, the usual time it
  moved from and the hours it was learned from; one odd hour only warns.
- `ended`: the first hour of a recorded run that is back within the tolerance
  of the usual time, recorded once, with that hour, its refresh time, the usual
  time now and the hours it was learned from.
- A run ends in one of two ways: the schedule returns before the median
  followed it, or the median followed it and the hour is within the tolerance
  of the new usual time.

**The start-up under AH5**, in this order:

0. Extensions are neither installed nor loaded on demand, and `ducklake` and
   `sqlite` are loaded.
1. `memory_limit`, `threads` and `temp_directory` are set from the settings.
2. The lake is attached `READ_ONLY` against the session's own copy and made the
   default database (`USE lake`).
3. `allowed_directories` is set to the data, bronze and the spill folder, which
   holds the session's copy.
4. `enable_external_access` is set false.
5. `lock_configuration` is set, so the limits and the two settings stay.

**DuckDB's bounds under AH5**, a first line only:

- the session reads only the lake's data, bronze and the spill folder, and
  writes only the spill folder, since the other two are mounted read-only;
- it loads no extension that is not already loaded;
- it can still attach an in-memory database or a file in those folders.

**The container's bounds under AH5**, the ones that hold:

- no network, no capabilities and no new privileges;
- a read-only root, with `/tmp` and Docker's `/dev/shm` in memory;
- only three folders mounted, two of them read-only.

The shell's `.open` starts a fresh database without DuckDB's bounds, and
`.shell` runs outside DuckDB, so the container's bounds are the ones that hold.

**The exits under AH7.**

| Status | Cause |
| --- | --- |
| `0` | the session ended, or `--help` |
| `1`, `130` | DuckDB's `1` and an interrupt's `130`, passed on unchanged |
| `2` | a setting missing or malformed (`DP_ADHOC_THREADS` not a whole number above 0, `DP_ADHOC_MEMORY_LIMIT` not a size, `DP_ENV_FILE` not `<environment>.env`), no copy yet, the lake's data folder missing, the spill root `state/duckdb-tmp` missing, a spill folder that cannot be made or made over, or docker unable to run the container (`125` to `127`) |
| `64` | an argument or an unknown option |
| `70` | any other container status, such as a kill's `137` or the container's own `2` |
| `75` | the docker daemon unreachable |

### Checked for contradiction

- **X-c4, the `unsold` state.** The diagram keeps the state; the prose says
  it is a step, not a state. Wording only.
- **X-c5, the unknown band.** None: 5.2.5 and 5.2.2 agree (G62).

## 2. Conditions, grouped into dimensions

- **D1, mark** (complete): D1.1 intact · D1.2 reduced ·
  D1.3 gone · D1.4 *changed*: quantity up on a live ID, intact with a warning
  naming it · D1.5 *changed*: an ended ID reappearing, whatever its value ·
  D1.6 price changed on a live ID, quantity the same: kept, no event, a warning
  · D1.7 price changed and quantity down: reduced, the drop priced at the new
  price · D1.8 a raised listing then sold: `units_sold` above its first
  quantity · D1.9 an ended ID reappearing above the highest live ID · D1.10 an
  ended ID reappearing at a price below the head's.
- **D2, place** (complete): D2.1 front · D2.2 the first intact listing · D2.3
  behind an intact listing · D2.4 no intact listing.
- **D3, the intact listings ahead of a gone one** (complete): D3.1 cheaper ·
  D3.2 same price, first seen in another snapshot · D3.3 same price, same
  snapshot (a tie) · D3.4 several, one cheaper and one a tie · D3.5 several, all
  ties · D3.6 a same-snapshot pair with the gone one in the front.
- **D4, new ID** (complete): D4.1 above the highest live ID · D4.2 at or below
  it · D4.3 above the highest live ID but below the highest ID ever seen.
- **D5, posting hour** (complete): D5.1 known · D5.2 first snapshot · D5.3 first
  seen after a gap.
- **D6, p + D against [C − span, C]** (complete): D6.1 C − span − 1 · D6.2 C −
  span · D6.3 inside · D6.4 C · D6.5 C + 1, for D = 12, 24 and 48 · D6.6 two
  durations inside.
- **D7, last band** (complete): D7.1 `SHORT` · D7.2 `MEDIUM` · D7.3 `LONG` ·
  D7.4 `VERY_LONG`.
- **D8, span** (complete for the boundaries): D8.1 1 · D8.2 2 · D8.3 3 · D8.4 12
  · D8.5 13 · D8.6 14.
- **D9, the sequence** (complete): D9.1 first snapshot · D9.2 follows a held
  hour · D9.3 follows a gap.
- **D10, `last-modified` against the current hour** (complete): D10.1 before it
  · D10.2 *changed*: equal, at :00:00, :31:40 or :59:59, no history held: no
  usual refresh time, no `REFRESH_TIME_MOVED` (11:10:00, 11:00:00 and 11:59:59
  asserted) · D10.3 the hour after it, at :00:00 or :59:59 · D10.4 missing ·
  D10.5 the host's time zone not UTC · D10.6 a run started inside the previous
  hour's retry window (11:10), that hour unfetched · D10.7 the same, that hour
  collected · D10.8 a run started after that window (11:30) · D10.9 a run in the
  previous hour's window while Blizzard already serves the current hour · D10.10
  two hours or more after it.
- **D11, Blizzard's answer** (not complete): D11.1 200 · D11.2 timeout · D11.3
  429 · D11.4 502, 503, 504 · D11.5 *changed*: 500, unexpected · D11.6
  *changed*: an unusable body, `SNAPSHOT_BODY_UNUSABLE` · D11.7 401 for a new
  token · D11.8 401 with a cached token, then a new token accepted · D11.9 401
  with a cached token, then the new token refused · D11.10 403 or 404 · D11.11
  *changed*: an unknown field (D38) · D11.12 429 with `Retry-After` · D11.13
  400, or another status (418) · D11.14 408 (unexpected) · D11.15 Blizzard
  unreachable (a blip).
- **D12, a blip** (complete): D12.1 clears before :25 · D12.2 persists to :25.
- **D13, token** (complete): D13.1 none · D13.2 61 min left · D13.3 60 · D13.4
  59.
- **D14, an item** (complete): D14.1 has a response · D14.2 absent, fetch ok ·
  D14.3 absent, blip still failing at the fetch's end · D14.4 absent, 404 ·
  D14.5 absent, 401 then a new token accepted · D14.6 absent, 401 then the new
  token refused · D14.7 absent, 400, 403, 408, 500 or an unreadable body ·
  D14.8 latest response a 404, at `dp daily`: answers 200 · D14.9 the same,
  answers 404 again · D14.10 a blip pauses the whole fetch, the item goes to
  the back and is asked again, and answers · D14.11 asked a third time and
  still a blip: left to the next run · D14.12 a request whose 10 s timeout would
  end after :25 (started at :24:51) · D14.13 one that would end before it
  (started at :24:49) · D14.14 `dp items` run alone with bronze unreadable,
  before its first request.
- **D15, disk** (complete): D15.1 room · D15.2 full during the write.
- **D16, lock** (complete): D16.1 free · D16.2 held, released inside 10 min ·
  D16.3 held for 10 min or more · D16.4 held by a retrying hourly run when `dp
  daily` starts · D16.5 a person's writing subcommand · D16.6 `collect` polling
  a late snapshot while another environment's job runs · D16.7 another job
  asking for the lock between `collect`'s rename and the end of `export` ·
  D16.8 `dp hourly` where `collect` took none (its hour collected already, or
  it failed first): the lock taken for `items` · D16.9 that lock held past the
  wait.
- **D17, transform** (complete): D17.1 high-water mark at the previous hour ·
  D17.2 k hours behind · D17.3 hour already processed · D17.4 a failure part-way
  through an hour · D17.5 the latest hour not yet collected, no later snapshot
  held · D17.6 an hour missing between two held · D17.7 a bronze file unreadable
  · D17.8 *changed*: one holding a repeated ID, in a bronze file written by an
  earlier version of `dp collect`, restored or not, since collect refuses it
  (BC10) · D17.9 one holding a null · D17.10 one holding another hour than its
  name · D17.11 *changed*: one holding an unknown time left: processed with a
  warning, not invalid (D39.15).
- **D18, `dp hourly`'s path and exit** (complete): D18.1 a fresh collection,
  every step 0 · D18.2 collect exits 0 at step 1 · D18.3 collect exits 75, 2 or
  70, later steps 0 · D18.4 collect exits 75 and a later step fails · D18.5
  collect 0 and a later step fails · D18.6 collect exits 0 at step 1 and the
  lock is held past the wait: later steps not run, exit 75 · D18.7 collect
  exits 2 or 70 and the lock is held past the wait: later steps not run, that
  exit · D18.8 collect exits 75 and the lock is held past the wait: 75.
- **D19, N** (complete): D19.1 1 · D19.2 inside a level · D19.3 exactly the
  units listed · D19.4 more than listed · D19.5 0 or negative · D19.6 default ·
  D19.7 an average with more than two decimals, below and at a half · D19.8
  *changed*: nothing listed, the price and units both null · D19.9 N not a
  whole number (1.5).
- **D20, default N history** (complete): D20.1 168 held hours, odd middle ·
  D20.2 a .5 median · D20.3 all 0 · D20.4 48 hours held · D20.5 gaps in the
  window · D20.6 an hour with span > 1 in the window · D20.7 the first hour
  (span null) in the window · D20.8 the window's edges: the hour itself and the
  hour 167 before, both in, and the hour 168 before, out · D20.9 no span-1 hour
  in the window · D20.10 the item has no row in some held span-1 hours of the
  window (counted as 0) · D20.11 the item has no row in a held hour with span >
  1 (left out).
- **D21, ladder** (complete): D21.1 ends at the last price · D21.2 reaches 48 h
  exactly · D21.3 crosses 48 h · D21.4 no sales in the window · D21.5 a single
  price · D21.6 fewer than 24 hours held in the window · D21.7 an hour with span
  > 1 in the window · D21.8 the item has no row in some held span-1 hours of the
  turnover window (counted as 0).
- **D22, an item's listings in C** (complete): D22.1 some · D22.2 none, some the
  hour before · D22.3 none, none the hour before · D22.4 first appearance ·
  D22.5 none in any hour of a day.
- **D23, the reference's price and vendor columns** *changed* (complete): D23.1
  `purchase_price` present and above 0, kept as given · D23.2 present and 0,
  kept as 0 · D23.3 absent from the body: null · D23.4 `vendor_sells` null for
  every item, with a body that has a `purchase_price` and one that has none ·
  D23.5 the profile shows `vendor_sell_price` and neither `purchase_price` nor
  `vendor_sells` · D23.6 `sell_price` absent: `vendor_sell_price` 0.
- **D24, age against keep, by the row's or file's hour or day, or the snapshot's
  time** *changed* (complete): D24.1 within · D24.2 exactly the keep · D24.3
  older · D24.4 at 00:50, the hour 4 weeks before that day's 00:00, and the hour
  after it · D24.5 a lake snapshot exactly 7 days old, and one older; snapshots
  on the bound's date either side of the bound's time; the latest snapshot,
  itself older than the bound · D24.6 a file clean-up that failed the night
  before, with and without a row deleted tonight.
- **D25, bucket** (complete): D25.1 set, holds the file · D25.2 set, not yet
  holding it · D25.3 empty · D25.4 the daily history pushed · D25.5 host item
  files past 7 days · D25.6 `DP_BUCKET` set, so `DP_BUCKET_ACCESS_FILE` is read
  · D25.7 `DP_BUCKET` empty, so it is not read · D25.8 the pushed record names
  another bucket, or lacks the first line · D25.9 a path recorded only after its
  push succeeded.
- **D26, export** (complete): D26.1 one hour · D26.2
  catch-up of k hours · D26.3 failure, then the next run · D26.4 a lacking hour
  older than the hourly keep · D26.5 copied mid-run · D26.6 `item_day` and
  `item` equal their files, so not rewritten · D26.7 one differs, so rewritten ·
  D26.8 `profiles.sql` text the same · D26.9 its text differs · D26.10 a `*.tmp`
  file left by a killed run, removed under the lock · D26.11 `export_dir` set ·
  D26.12 `export_dir` unset · D26.13 an hour with no rows: a file with the
  columns and no rows · D26.14 a run with nothing new.
- **D27, day** (complete): D27.1 24 hours held · D27.2
  hours missed · D27.3 an hour neither processed nor a gap when `dp daily` runs
  · D27.4 that hour processed before a retry · D27.5 not closable before 03:00,
  closed the next night with the following day · D27.6 the first hour collected
  inside the day (null flows) · D27.7 hours with nothing listed · D27.8 the
  first day, starting mid-day · D27.9 a day with `item_day` rows and no
  `meta.day_closed` row (a restore): recorded, not recomputed · D27.10 a day
  with no item row at all: closed, to no rows, once · D27.11 a closable day
  never closed, every hour of it past the hourly keep · D27.12 the same on the
  next night · D27.13 a day whose 00:00 is past the hourly keep but whose later
  hours are in the lake · D27.14 a closed day on the next run: not recomputed ·
  D27.15 a rebuilt lake: days warned of are not rebuilt · D27.16 migration 5 on
  a lake that holds `item_day` rows: those days recorded closed.
- **D28, the error that stops a run** (complete): D28.1 usage · D28.2
  fundamental · D28.3 blip run out · D28.4 unexpected · D28.5 signal · D28.6 `dp
  transform` run alone out of memory: exit 2 · D28.7 `dp export` run alone out
  of memory: in opening or migrating the lake, exit 2; in reading the committed
  hours, rewriting `item_day` or `item`, or writing an hour, an error (for no
  hour in the first two, for that hour in the last) that stops the export, so no
  later file is written, exit 3 · D28.8 either `dp transform` or `dp export`
  under `dp hourly`: that step's failure, and the run exits as H0 says · D28.9
  DuckDB failing to write a bronze file in `dp collect`, out of memory included:
  `BRONZE_WRITE_FAILED`, unexpected, exit 70 · D28.10 `dp items` where DuckDB
  fails to open its store for the responses before its first request,
  `BRONZE_WRITE_FAILED`, exit 70, or to write them after it, a carried error,
  exit 3 and the items not written fetched next run · D28.11 `dp items` where
  DuckDB fails to read bronze before its first request: `BRONZE_READ_FAILED`,
  exit 70 · D28.12 `dp transform` run alone, a fatal error by its type, such
  as the lock held past the wait 75; `LAKE_UNAVAILABLE`, a full disk or out of
  memory 2; `LAKE_FAILED` or an unexpected failure in an hour 70 · D28.13 `dp
  export` run alone: a fatal error by its type (such as the lock held past the wait 75; a
  fundamental error in opening or migrating the lake 2; `LAKE_FAILED` or another
  unexpected error in opening or migrating the lake 70), and an error it carried
  on past 3 · D28.14 a file in the data folder that cannot be written, its mode
  wrong (`LOCAL_IO_FAILED`): exit 2.
- **D29, `dp daily`'s exit** (complete): D29.1 lock held past the wait · D29.2
  the day before not closable · D29.3 disk full · D29.4 unexpected · D29.5 a
  push fails · D29.6 a deletion fails · D29.7 an item retry fails · D29.8 an
  item answers 404 again · D29.9 all done · D29.10 too little time to close ·
  D29.11 the deadline passed before the push · D29.12 the bucket's access
  refused · D29.13 a technical, fundamental error before the pivot, such as
  `LAKE_UNAVAILABLE` or out of memory in opening the lake, migrating it,
  loading the profiles or the close: exit 2 (a full disk is D29.3; 5.1.1
  *Restarts and recovery*) · D29.14 out of memory in the export: an error, exit
  3 (5.1.1 *Restarts and recovery*).
- **D30, an hour's `transform` and `export` time** *changed* (complete): D30.1
  under 5 min · D30.2 exactly 5 min · D30.3 over 5 min · D30.4 `dp transform`
  run alone, its own time · D30.5 `dp export` run alone, its own time · D30.6 a
  run of several hours, its own work shared equally across them (5.4.1) · D30.7
  a run whose own work alone (lake opening, reference rebuild, table rewrites,
  `profiles.sql`) is over the bound.
- **D31, `dp daily`'s retries** (complete): D31.1 an attempt exits 75, the next
  starts 15 min after its end and exits 0 · D31.2 the next attempt would start
  at 02:59:59 (before 03:00) · D31.3 at 03:00:00 · D31.4 a run started by hand
  at 00:10, so the span ends at 02:20: an attempt ending 02:04:59, and one
  ending 02:05:00 · D31.5 a run started by hand at 01:30, so 03:00 is the end ·
  D31.6 a persistent timer's catch-up at 03:30: one attempt · D31.7 a first
  attempt exiting 2, 3 or 70: no retry · D31.8 the retries run out: the exit is
  75 · D31.9 an attempt of 3 min: the interval counts from its end ·
  D31.10 a run started at 22:00 (03:00 of its day past): one attempt.
- **D32, the daily deadline and the close gate** (complete): D32.1 the lock
  taken at 00:52, 33 min before the 01:25 deadline: closes · D32.2 at 01:00:00,
  exactly 25 min: closes · D32.3 at 01:00:01: closes nothing, exit 75 · D32.4
  at 01:27, past the deadline: closes nothing, exit 75 · D32.5 at 01:40, whose
  deadline is 02:25: closes · D32.6 a close of 16 min (over the day close
  bound) · D32.7 the deadline passes during the push · D32.8 a push attempt or
  backoff wait that could end after the deadline · D32.9 the order after the
  close · D32.10 an export still running when the run reaches the daily run
  time limit, which alone bounds it: stopped there, and the next run writes
  what it lacks.
- **D33, the push** (complete): D33.1 every object accepted · D33.2 a 503 then
  accepted · D33.3 a 429 with `Retry-After` honoured · D33.4 three blips on
  one object ends the push, the later objects left and counted (5.2.8 *The
  bucket's failures*) · D33.5 a 500 on one object, the rest pushed · D33.6 a
  bronze file unreadable on the host, the rest pushed · D33.7 access refused,
  the push ended with the count left · D33.8 an upload over 5 min · D33.9 the
  pushed URL never in the log, bronze or the export.
- **D34, stale files** (complete): D34.1 a snapshot `*.tmp` before its retry
  window closes plus the snapshot timeout, the lock wait and the margin ·
  D34.2 the same, after · D34.3 an item run's `*.tmp` before its fetch end plus
  the lock wait and the margin · D34.4 after · D34.5 a spill folder untouched
  for under 167 min · D34.6 for over · D34.7 a running job's spill folder ·
  D34.8 two connections of one job, each with its own folder · D34.9 a
  connection closed, its folder removed.
- **D35, a job's timings** (complete): D35.1 `dp hourly` run through, a failed
  step included, with every step's time · D35.2 `dp daily` with two attempts ·
  D35.3 a single-step command · D35.4 `dp hourly` where the lock is held past
  the wait: `collect_seconds` and the total only · D35.5 *changed*: `dp daily`
  once its close has ended, with no bucket, with a step left past the deadline
  or with a step failing: all seven step keys, a skipped or left step near zero,
  and `attempts` · D35.6 `dp daily` that ends before its close has ended (the
  lock held past the wait, too late to close, the day before not closable, the
  close failing): the total and `attempts` only (5.3.2 *Job timings*).
- **D36, reference** (complete): D36.1 two 200s: the later `fetched_at` wins ·
  D36.2 the same time: the later file name wins · D36.3 only 404s: no row ·
  D36.4 a 200 then a 404: the 200 kept · D36.5 `name`, `class` or `subclass`
  absent: null · D36.6 the rebuilt table equals the one held: nothing written
  · D36.7 a bad item file: the step fails, the hours are committed · D36.8 no
  response: the profile shows the ID.
- **D37, units and `dp-run`** (complete): D37.1 *changed*: the hourly and daily
  timers' start and persistence (the probe's is D49.1) · D37.2 *changed*:
  `Restart=no`, the probe's too · D37.3 *changed*: `RuntimeMaxSec` against the
  settings, the probe's 5 min included · D37.4 a run over it · D37.5 a run by
  hand while its job is live · D37.6 a stopped container holding the name ·
  D37.7 the lock file missing · D37.8 `dp`'s own statuses reach the unit
  unchanged · D37.9 `dp-run`'s own mapping (5.3.2 *`dp-run`'s exit statuses*):
  `-h` or `--help` 0; usage 64; a missing setting, a `DP_ENV_FILE` whose name
  (less any `.env`) is not a letter or digit followed by letters, digits, `_`,
  `.` and `-`, or the lock file missing 2; the docker daemon unreachable,
  `docker ps` failing or a run of the same job live 75; docker's 125, 126 and
  127 2; anything else, such as 137, 70.
- **D38, a field the parser does not know** (complete): D38.1 none: no warning ·
  D38.2 one unknown field in one listing · D38.3 the same field in every
  listing, named once · D38.4 one in `item`: `item.<name>` · D38.5 one in each
  place: both named · D38.6 the hour collected, exit `0`, the field absent from
  bronze · D38.7 the field still there the next hour: warned again · D38.8 an
  unknown field holding text over 32 bytes: ignored, the hour collected · D38.9
  a new field at the body's top level beside `auctions`: `$.<name>`, and
  `_links`, which is known, raises none.
- **D39, time left** (complete): D39.1 each of the four bands: no warning ·
  D39.2 a new value, kept as given in bronze · D39.3 kept as given in
  `live_listing` and `listing_hour` · D39.4 two listings with one new value and
  one with another: one warning for the hour, `values` both, distinct and
  sorted, `listings` 3, a count · D39.5 `short`, in another case: not a band ·
  D39.6 exactly 32 bytes: kept · D39.7 33 bytes: BC4 · D39.8 bytes, not
  characters: 16 × `é` (32 bytes) kept, 11 × `€` (33 bytes) a gap · D39.9 a
  number, boolean, null, array or object: BC3, field `time_left` · D39.10
  unknown, no posting hour, gone behind an intact listing at span 1 and span 13:
  `cancelled`, EV-6, whereas `VERY_LONG` at span 13 expires · D39.11 unknown,
  posted h0, gone behind an intact listing at C = h12: `expired`, `duration` 12
  · D39.12 unknown, gone from the front: `sold`, EV-3 · D39.13 unknown, reduced:
  `partly_sold` · D39.14 the hour's floor equals EV-2's drops alone · D39.15 a
  bronze file with an unknown value, `dp transform` run alone: processed, exit
  `0`, not `BRONZE_HOUR_INVALID` · D39.16 an empty `time_left`: not a band, kept
  and warned.
- **D40, a needed field missing** (complete): D40.1 to D40.6 each of `id`,
  `item`, `item.id`, `quantity`, `unit_price`, `time_left` missing in the third
  listing: `field` that path, `listings` 2 · D40.7 missing in the first listing:
  `listings` 0 · D40.8 no bronze file, no `*.tmp`, exit `70` · D40.9 the next
  hour collected: the lost hour in `meta.gap` with `HOUR_MISSED` · D40.10 under
  `dp hourly`: the later steps run, exit `70`.
- **D41, a needed number of another kind** (complete): D41.1 text `"5"` · D41.2
  `true` · D41.3 `null` · D41.4 `[]` · D41.5 `{}`, each in `id`, `item.id`,
  `quantity` and `unit_price` · D41.6 text of 40 bytes where a number is needed:
  `SNAPSHOT_SHAPE_CHANGED`, not `SNAPSHOT_VALUE_UNEXPECTED`.
- **D42, the structure** (complete): D42.1 `item` an array · D42.2 `item` a text
  · D42.3 `item.id` moved (`item: {"ref": {"id": 1}}`): field `item.id` · D42.4
  `auctions` missing · D42.5 `auctions` renamed (`commodities`) · D42.6
  `auctions` an object, null or a number · D42.7 a listing a number, text, array
  or null: `auctions[]` · D42.8 the body valid JSON that is not an object, for
  example an array or a number: `$`, `listings` 0 · D42.9 the body not JSON, or
  cut off mid-listing: `SNAPSHOT_BODY_UNUSABLE`, exit `70` · D42.10 *changed*:
  `auctions: []`: an empty snapshot, always a gap (BC9, D52.1, D52.2) · D42.11
  two faults in one body: the first in stream order is reported.
- **D43, numbers** (complete): D43.1 `quantity` 1 and `unit_price` 1: kept ·
  D43.2 `quantity` 0, `unit_price` 0: a gap · D43.3 -1 in each numeric field ·
  D43.4 1.5 in each · D43.5 `quantity` and `item.id` at 4,294,967,295: kept;
  4,294,967,296: a gap · D43.6 `id` and `unit_price` at
  18,446,744,073,709,551,615: kept; …616: a gap · D43.7 `2.0` and `1e3`
  (decimals) and `-0` (negative): a gap, the value as sent · D43.8 `id` or
  `item.id` of 0: kept · D43.9 `value` quoting: a 33-byte text whole, 64
  characters whole, 65 cut to 64, a 70-digit number cut to 64 · D43.10 `field`
  and `listings` as BC4.
- **D44, the refresh time against the usual time** (complete), with eight hours
  held at :46:00, so that the usual time is :46:00: D44.1 *changed*: 10:01 past
  it (:56:01), warns · D44.2 *changed*: exactly 10:00 past it (:56:00), none ·
  D44.3 *changed*: :46:00, none · D44.4 *changed*: exactly 10:00 before it
  (:36:00), none · D44.5 *changed*: 10:01 before it (:35:59), warns · D44.6
  *changed*: :00:00, :05:03 and :31:40, each warning · D44.7 *changed*: :59:59,
  warns · D44.8 *changed*: `refresh_past_hour` reads `46:00`, `56:01`, `35:59`,
  `00:00`, `59:59`, `05:03` and `31:40` as served · D44.9 *changed*: the
  warning's metadata: `hour`, `refresh_past_hour`, `usual_refresh_past_hour`,
  `hours_learned_from` and `tolerance` · D44.10 a collected hour rerun (exit `0`
  at step 1): no warning, no `refresh_past_hour` · D44.11 a run that fails
  before it reads a snapshot: no `refresh_past_hour`.
- **D45, the interval between hours that follow one another** (complete): D45.1
  49:59 (2,999 s), warns · D45.2 50:00, none · D45.3 60:00, none · D45.4 70:00,
  none · D45.5 70:01 (4,201 s), warns · D45.6 1 s (10:59:59, then 11:00:00),
  warns · D45.7 the first hour collected, none · D45.8 h10 and h13 held, h11 and
  h12 missed: none · D45.9 the metadata.
- **D46, missed hours** (complete): D46.1 one missed: one `HOUR_MISSED` · D46.2
  two: two, each with its hour · D46.3 the latest hour not yet collected: none ·
  D46.4 a daily refresh: `HOUR_MISSED` for each hour between, no
  `REFRESH_INTERVAL_CHANGED` · D46.5 a rerun after the gap is recorded raises
  none again · D46.6 a rebuild: the hour warnings raised again for every hour it
  processes.
- **D47, the probe's comparison** (not complete: G72): D47.1 the hour before's
  file absent: no token, no snapshot request, no warning, exit `0` · D47.2
  `If-Modified-Since` equals the collected `last-modified` · D47.3 `304`, none ·
  D47.4 `200` equal or earlier, none · D47.5 later by 1 s, by 30:00
  (half-hourly) and by 49:59: warns · D47.6 later by 50:00 and by 60:00 (moved
  to just after the hour): none · D47.7 *changed*: the day an hourly refresh
  moves to 12:02: one `REFRESH_MORE_OFTEN`, the probe's half, with
  `REFRESH_TIME_MOVED` beside it untested (G72); none the next day · D47.8 a
  `200` whose body never ends: the header read, the probe completes · D47.9 the
  metadata, `hour` the hour before · D47.10 a `200` with no `last-modified`:
  `PROBE_FAILED`.
- **D48, the probe's failures and isolation** (complete): D48.1 the hour
  before's file unreadable · D48.2 the token refused (401) or its endpoint
  unreachable · D48.3 the snapshot request times out, answers 500, 429 or 503,
  or Blizzard is unreachable: `PROBE_FAILED`, one request and no retry · D48.4
  the request timeout is 10 s · D48.5 the lock held by an hourly run: neither
  taken nor waited for · D48.6 a cached token present: not used, the cache
  unchanged; absent: none written · D48.7 bronze, lake and export unchanged in
  every case · D48.8 exit `0` in every case · D48.9 the final line carries
  `total_seconds` (TM).
- **D49, the probe's unit** (complete): D49.1 the timer at 12:05 UTC daily, not
  persistent · D49.2 the host down across 12:05: no catch-up run · D49.3
  `RuntimeMaxSec` 5 min, as the setting · D49.4 three timers listed · D49.5
  `Restart=no`.
- **D50, an item response lacking a reference path** (complete): D50.1 each of
  the five paths missing in one new answer: the item kept, that field null
  (`vendor_sell_price` 0), the rest as given, one warning with `items` 1 and
  `first_items` the item's ID · D50.2 of another type: `name` an object (a
  localised map), `item_class` a text, `item_subclass.name` a number,
  `sell_price` and `purchase_price` text, a decimal or a negative number · D50.3
  one path missing in 7 new answers: one warning, `items` 7, the five lowest IDs
  named whatever the order they came in · D50.4 two paths missing in one answer:
  two warnings · D50.5 answers seen at the last build, or a rebuild with no new
  answer: none · D50.6 a 404: none · D50.7 the transform exits `0`, the hours
  committed · D50.8 `dp items`: a JSON object kept whole whatever its fields; a
  body not JSON, or JSON that is not an object, left to the next run.
- **D51, warnings on the report** (complete): D51.1 a run's warnings: each a
  `WARN` line with its code, listed in `warnings` with its metadata, exit `0` ·
  D51.2 `dp hourly` whose collect warns `SNAPSHOT_FIELD_NEW` and
  `REFRESH_TIME_MOVED` and whose transform warns `TIME_LEFT_UNKNOWN`: all three
  listed, exit `0` · D51.3 a warning and a later step failing: exit `3`, the
  warnings still listed · D51.4 no warnings: none listed · D51.5 a code raised
  twice: named once in the `warnings` metadata, both warnings kept in the list.
- **D52, size against the latest earlier readable held hour** (complete): D52.1
  an empty snapshot with an earlier hour held: `SNAPSHOT_TOO_SMALL`, `listings`
  0, `refused_in_a_row` absent · D52.2 the same with no earlier hour: still a
  gap · D52.3 one listing under the share: a gap; exactly the share: kept ·
  D52.4 the first hour collected, with one listing: kept · D52.5 a changed
  *smallest snapshot* setting moves the threshold, and `share` quotes it · D52.6
  the metadata: `listings`, `previous_listings`, `previous_hour`, `share` and
  `refused_in_a_row` · D52.7 compared with the latest earlier hour bronze holds
  that can be read, whatever hours were missed · D52.8 a file of a later hour
  than the one collected is no yardstick, the yardstick being the latest earlier
  hour · D52.9 exit `70`, no bronze file and no temporary file.
- **D53, a repeated auction ID** (complete): D53.1 one ID repeated:
  `SNAPSHOT_ID_REPEATED`, `repeated` 1, `first_ids` that ID · D53.2 several:
  `repeated` their count, the lowest five named · D53.3 none repeated: kept ·
  D53.4 exit `70`, nothing written · D53.5 a bronze file written by an earlier
  version of `dp collect`, restored or not, that holds a repeated ID:
  `BRONZE_HOUR_INVALID` (D17.8).
- **D54, a real drop** (complete; proposed, G63): D54.1 two small hours in a
  row: each `SNAPSHOT_TOO_SMALL`, `refused_in_a_row` 1 then 2, the record
  written · D54.2 the third small hour in a row: collected, exit `0`,
  `SNAPSHOT_SHRANK` with `listings`, `previous_listings`, `previous_hour` and
  `run` 3, the record deleted · D54.3 the hour after it at the same size: kept
  with no warning, since the kept hour is the yardstick · D54.4 an hour of
  normal size in the refusal run: ends it · D54.5 a missed hour in the refusal
  run: ends it · D54.6 an empty snapshot: never kept as a real drop · D54.7
  small, empty, small, small: the fourth is kept, the empty hour having neither
  counted nor ended the refusal run · D54.8 a rerun of a refused hour that is
  still small: the same `refused_in_a_row` as the first attempt, the earlier
  hours of the refusal run kept, one entry in the record for the hour, with its
  `empty` mark from the latest attempt · D54.9 the hour refused twice and a
  third hour small: the rerun counts once, so the third is kept as a real drop ·
  D54.10 a rerun of normal size: the record cleared, exit `0` · D54.11 a rerun
  of an older hour after later entries: those entries dropped · D54.12 a rerun
  that is still small and reaches the *smallest snapshot run*: kept as a real
  drop, and the record cleared.
- **D55, an earlier hour's file unreadable** (complete; proposed, G63): D55.1
  the latest earlier file unreadable and the one before it readable: judged
  against that one, `PREVIOUS_HOUR_UNREADABLE` with `file` and `compared_with` ·
  D55.2 none readable: no yardstick, any snapshot with a listing kept, the
  warning without `compared_with` · D55.3 the warning on the report whether the
  hour is kept or refused · D55.4 DuckDB failing to open to read the earlier
  hours: `PREVIOUS_HOUR_READ_FAILED`, exit `2`.
- **D56, the record of refused snapshots** (complete): D56.1 a record that
  cannot be written (a folder where it belongs): `LOCAL_IO_FAILED`, exit `2`, no
  bronze file, the refusal's `refused_reason`, `listings`, `previous_listings`
  and `refused_in_a_row` and the run's warnings kept (BC13) · D56.2 a record
  that exists and cannot be read or parsed: `REFUSED_RECORD_UNREADABLE`, the
  refusal run starts again · D56.3 `dp daily` with a stale
  `state/snapshot-refused.json.*.tmp`, a young one, the record and another file
  of `state/`: only the stale temporary file removed.
- **D57, the copy `dp hourly` makes** (complete): D57.1 the catalog changed by
  the hour's commit: the copy is made after it, as the last step after `export`,
  and equals the catalog then (AH1) · D57.2 *changed*: a second hour: the copy
  replaced whole, one file left and no temporary, a handle opened on the first
  copy still reading the first, which shows Linux's rename semantics only;
  whether a session keeps its own hour is D69.2 and D62.6 · D57.3 no commit yet,
  so no catalog: nothing to copy, no copy and no warning (AH1) · D57.4 a
  rollback journal beside the catalog: `ADHOC_COPY_FAILED`, exit `0`, no error,
  the previous copy kept (AH2) · D57.5 a write-ahead log beside it: the same ·
  D57.6 `lake/adhoc` a file, so that the folder cannot be made: the same.
- **D58, the copy `dp daily` makes, and what it sweeps** (complete): D58.1 after
  the expiry: the copy equals the catalog, `adhoc_seconds` on the final line,
  exit `0` · D58.2 `lake/adhoc` a file: `ADHOC_COPY_FAILED`, exit `0` · D58.3
  `lake/adhoc/catalog.sqlite.*.tmp` untouched for 167 min and 1 s, for 1 s, and
  the copy itself as old as the first: only the first removed (AH3) · D58.4
  *changed*: an `adhoc-XXXXXX` spill folder with no lock file or a free lock
  (D70.4), untouched for 167 min and 1 s, as a killed session leaves it (AH3),
  and one untouched for 167 min less 1 s, a young one: the first removed
  and counted in `spill_folders_removed` on the final line (5.2.8 *Expiry*), the
  second kept.
- **D59, the container and DuckDB's limits** (complete): D59.1 the container's
  flags, from settings that differ (`DP_ADHOC_CONTAINER_MEMORY` 3 GB beside
  `DP_CONTAINER_MEMORY` 2 GB, `DP_ADHOC_THREADS` 2): `--memory`,
  `--memory-swap`, `--oom-score-adj 1000`, `--pids-limit 256`, `--cpus`,
  `--cpu-shares`, `--network none`, the run user, and the jobs' memory not used
  · D59.2 *changed*: DuckDB's `memory_limit` and `threads` set from
  `DP_ADHOC_MEMORY_LIMIT` and `DP_ADHOC_THREADS`, the attach `READ_ONLY` against
  the session's own copy and made the default database (`USE lake`), then
  `allowed_directories` set to the three folders (data, bronze, the spill
  folder) and `enable_external_access` false, then `lock_configuration` last
  (*The start-up under AH5*), no `-safe`, no extension installed on demand ·
  D59.3 *changed*: the data and bronze mounted read-only: two read-only mounts
  and the spill folder, the shared copy's folder not mounted, and no other
  volume, no VM-wide lock file and no environment file passed · D59.4 no `nice`
  or `ionice` in the launcher (the test searches for `nice`, which finds both) ·
  D59.5 the container hardened: all capabilities dropped, no new privileges, a
  read-only root with an in-memory `/tmp` (`--tmpfs /tmp`), no network, asserted
  by one test (part 9).
- **D60, the spill folder** (complete): D60.1 *changed*: the folder is the one
  writable volume beside the in-memory `/tmp` and `/dev/shm`, under
  `state/duckdb-tmp/`, set as `temp_directory` before the configuration is
  locked, and removed when the session ends · D60.2 made over to the run user ·
  D60.3 the `chown` failing: exit `2`, no container run, no folder left · D60.4
  `state/duckdb-tmp` missing: exit `2`, not made, no container run · D60.5 the
  session failing (a kill's `137`): the folder removed too · D60.6 *changed*:
  after an end or a failure: the spill folder gone, the session's copy and lock
  with it, nothing else left, and the shared copy untouched.
- **D61, a launch refused or ended** (not complete: G66, G67): D61.1 no copy
  yet: exit `2`, says so, no container run · D61.2 the data folder missing: exit
  `2`, says so · D61.3 any setting missing, or `DP_ADHOC_THREADS` or
  `DP_ADHOC_MEMORY_LIMIT` malformed: exit `2` · D61.4 `DP_ENV_FILE` not named
  `<environment>.env`: exit `2` · D61.5 a spill folder that cannot be made
  (`mktemp` failing): exit `2`, untested (G67) · D61.6 the docker daemon
  unreachable: exit `75` · D61.7 docker's own `125`: exit `2`; its `126` and
  `127` are untested (G66) · D61.8 an argument or an unknown option: exit `64`;
  `--help`: exit `0` · D61.9 *changed*: the launcher holds no VM-wide lock, only
  a shared lock on its `session.lock` (AH9; D69.6) · D61.10 the session's own
  `0`, `1` and an interrupt's `130`: passed on unchanged · D61.11 any other
  container status, a kill's `137` or the container's own `2`: exit `70`.
- **D62, what only E5 shows** (complete): D62.1 DuckLake attached `READ_ONLY`
  against the copy over the live files: a read answers and a write is refused ·
  D62.2 *changed*: with external access off, the session reading the lake's
  Parquet files in more than one transaction and spilling, and refusing a file
  outside its folders, a `LOAD` of an extension not loaded, such as `httpfs`,
  and an `ATTACH` of a file outside the folders, while an `ATTACH ':memory:'`
  works, and a `SET memory_limit` after the lock is refused (a `LOAD` of one
  already loaded, `ducklake` or `sqlite`, is a no-op and shows nothing) · D62.3
  a runaway query stopped by the container while an hourly run started meanwhile
  carries on · D62.4
  *changed*: the session the process the kernel kills under host memory
  pressure, run inside delphside/dark-portal#65's `dp.slice` once it is
  installed (that issue's T10) · D62.5
  *changed*: a session left open and idle past 167 min across a daily run
  keeps its folder and still answers, while a killed session's folder past
  that age is removed (AH3, AH9) · D62.6
  *changed*: a session opened at one hour still sees that hour as the latest in
  `processed` after the next hour's run renames a new shared copy in, and a new
  session sees the new hour (5.2.7 *The ad hoc copy*; AH8) · D62.7 `dp daily`'s
  peak memory with its two DuckDB instances during the item retry · D62.8 the
  session's spill on a year's profile · D62.9 the copy's time and size on the
  real catalog · D62.10 after `.open :memory:`, external access back on and the
  limits back at DuckDB's defaults, with the container's bounds still holding:
  no network, a read-only root, the two read-only folders (data and bronze)
  readable only, and the spill folder, `/tmp` and `/dev/shm` the only places
  written (AH5).
- **D63, the usual refresh time** (complete): D63.1 fewer than 6 held hours:
  none, and 6: learned · D63.2 an odd count: the middle time · D63.3 an even
  count: half way between the two middle times, rounded down to the second ·
  D63.4 the order the times arrive in does not matter · D63.5 :59 and :01 are 2
  minutes apart, so times either side of :00 give a usual time at :00, not :30 ·
  D63.6 `dp transform` finds the usual time `dp collect` did, one rule for both
  · D63.7 *changed*: exactly the last 24 held hours are used, and an unreadable
  file among them lessens the count, no older hour taking its place.
- **D64, a move that lasts** (complete): D64.1 each hour of a lasting move warns
  `REFRESH_TIME_MOVED` until the median follows it, and then stops · D64.2 the
  metadata: `hour`, `refresh_past_hour`, `usual_refresh_past_hour`,
  `hours_learned_from`, `tolerance` (D44.9).
- **D65, a usual time near the hour** (complete): D65.1 a usual time exactly
  5:00 either side of :00 warns `REFRESH_NEAR_HOUR_BOUNDARY`, and 5:01 either
  side does not · D65.2 the metadata: `hour`, `usual_refresh_past_hour`,
  `hours_learned_from`, `margin` · D65.3 fewer than 6 held hours: none.
- **D66, a history that cannot be read** (complete): D66.1 a held file that
  cannot be read: skipped, the usual time learned from the rest,
  `REFRESH_HISTORY_UNREADABLE` with `files` the count unread · D66.2 a bronze
  folder that cannot be listed or a DuckDB that cannot be opened: no usual time,
  the warning with `detail`, the hour collected · D66.3 `dp transform` warns
  `REFRESH_HISTORY_UNREADABLE` for the hour it handles where an earlier held
  file cannot be read · D66.4 only a file among the 24 hours the usual time is
  learned from counts as unread: an unreadable file 25th or 26th from the latest
  gives no warning; one 24th from the latest does.
- **D67, a move recorded** (not complete: G70): D67.1 a lasting move: `moved`
  with the first hour of the run, recorded when the second is processed, and
  `ended` when the median follows · D67.2 a move that returns before the median
  follows, and a two-hour excursion that returns: `moved` and `ended` · D67.3
  one odd hour: no row · D67.4 a move is recorded only where a usual time was
  learned before it · D67.5 hours processed over several runs record each row
  once · D67.6 `dp export` writes `refresh_move.parquet`, rewritten only where
  the table differs · D67.7 `dp daily` pushes `daily/refresh_move.parquet` with
  the other two, and a refused object is its own error, the rest pushed, the day
  closed and the next run pushing it again · D67.8 a rebuild records the same
  rows, and an hour processed before migration 6 is not looked back at, untested
  (G70).
- **D68, a refresh that skips an hour, or comes twice** (complete): D68.1 a
  refresh that skips an hour: the run polls until it comes, and the hour is a
  gap · D68.2 `dp transform`: the next hour is compared with the hour before the
  gap, span 2, with `HOUR_MISSED` for the missed hour, no event dated to it and
  none counted twice · D68.3 two refreshes in one hour: the second is never
  fetched, one snapshot is held, and the next hour has span 1.
- **D69, the session's own copy and lock** (not complete: G74, G75): D69.1 the
  session attaches a copy in its own spill folder, the shared copy untouched,
  and the copy is gone after exit (AH8) · D69.2 the session's copy holds the
  shared copy as it was at start, though a new shared copy is renamed in after ·
  D69.3 a copy of the catalog that fails: exit `2` naming the file, no container
  run, nothing left · D69.4 a `chown` of the copy that fails: exit `2`, no
  container run, nothing left · D69.5 the lock file made over to the container's
  user, and a `chown` of it that fails: exit `2` (AH9) · D69.6 the lock held
  while the container runs and gone with the folder after, the launcher taking
  no VM-wide lock · D69.7 a launcher killed while its container runs: the lock
  released only once the docker client ends, untested (G74) · D69.8 a lock that
  cannot be taken at the start: exit `2`, untested (G75).
- **D70, the sweep and a session's lock** (complete): D70.1 a stale `adhoc-`
  folder whose lock is held: kept, not counted as removed, counted in
  `spill_folders_in_use` (AH9) · D70.2 the same folder once the lock is free:
  removed, counted in `spill_folders_removed` · D70.3 a stale folder whose lock
  file cannot be tried (a lock file that cannot be opened): kept and counted in
  `spill_folders_in_use`, the run exit `0` · D70.4 a stale folder with no lock
  file: removed by age (D58.4).

## 3. Outcomes

| ID | Outcome |
| --- | --- |
| O1 | `posted`: units = quantity, `certain`, `EV-1`, hour C, span. |
| O2 | A warning naming the ID is logged; the event is still written; the run exits `0`. |
| O3 | *changed*: `partly_sold`: units = the drop, priced at the listing's current price, `certain`, `EV-2`. |
| O4 | *changed*: `sold`: units = the quantity when last seen, `inferred`, `EV-3`, `tie` false. |
| O5 | `expired`: `inferred`, `EV-5`, `tie` per EV-4. `duration` is the shortest matching D where the posting hour is known, and null where the band decided. |
| O6 | `cancelled`: `inferred`, `EV-6`, `tie` per EV-4; `duration` null. |
| O7 | Exactly one event per gone listing, and none of kind `unsold`. |
| O8 | Intact: no event, one `listing_hour` row, `last_seen` = C. |
| O9 | The `listing_record` has the values L2 says; the live and history rows are deleted. |
| O10 | `posted` and every `posting_*` are null. |
| O11 | The event's hour is C's; `span` = C − the last hour held. |
| O12 | *changed*: `meta.gap` has one row per hour missing between two snapshots held, with `found_at`, written by `dp transform` in the later hour's transaction. |
| O13 | A whole bronze file at the final name; no temporary file. |
| O14 | Exit `0` at step 1: no request made and nothing written. |
| O15 | Exit `75`, nothing written; the hour later recorded as a gap. |
| O16 | *changed*: exit `0` with a warning: a cleared retry, a renewed token or a code of 5.2.5's table (BC1). |
| O17 | Exit `2`; no file; the lake unchanged. |
| O18 | Exit `70`; no file; the lake unchanged. |
| O19 | Exit `3`; the error logged with its type; the rest of the work done. |
| O20 | The items file holds the raw responses; reference is updated; known items are not fetched. |
| O21 | `processed` rows in order; the high-water mark is the latest. |
| O22 | Every table's counts are unchanged by a rerun. |
| O23 | A failed hour is rolled back whole; the high-water mark is unchanged. |
| O24 | `item_hour` has the expected values. |
| O25 | `price_level_hour` has the expected values. |
| O26 | `lowest` has the expected value. |
| O27 | The fill price, to two decimals, and the units covered, with "how many" where short. |
| O28 | `default_n` has the expected value. |
| O29 | *changed*: the ladder rows, the row it stops at and the hours, null where there are no sales seen. |
| O30 | The flows have the expected values, with floor ≤ estimate. |
| O31 | No `item_hour` row for a missed hour; the next row carries the span. |
| O32 | `item_day` has the expected values, including `hours_held` and `default_n`. |
| O33 | The profile has a row per item, showing the ID where there is no reference. |
| O34 | Rows and files older than their keep are deleted; those at or within it are kept; the lake's files are cleaned up. |
| O35 | Host bronze is deleted as K2 says. |
| O36 | *changed*: the export files are as E1 says and always whole; nothing is written where nothing differs. `profiles.sql` over the export gives the same numbers as `dp` over the lake. |
| O37 | The lock is waited for up to 10 min, then the run exits `75` with nothing changed. |
| O38 | Exit `70` or `64`; the result object's fields are present. |
| O39 | The token is reused or renewed, as expected. |
| O40 | Backoff of 30, 60, 120, 240, 300 s, or the `Retry-After`; a 2-minute poll; timeouts of 60 and 10 s. |
| O41 | A rebuild from bronze equals an incremental build from the same first hour. |
| O42 | The secret is absent from logs, bronze and the export. |
| O43 | *changed*: an ad hoc session is bounded by the operating system from its settings (AH4), with DuckDB's own limits set and locked, external access off after the attach and the lake mounted read-only (AH5). It takes no VM-wide lock, reads a copy of its own and writes nothing but its spill folder and the in-memory `/tmp` and `/dev/shm`. |
| O44 | *changed*: the reappearing ID, whatever its value: a warning naming it; no event, no live row, no place in any queue; its record unchanged. |
| O45 | Exit `2` before any file is written (wrong clock, or 403, 404). |
| O46 | *changed*: `dp daily` itself runs another attempt 15 min after one ends `75`, and none starts at or after the earlier of 03:00 and 130 min after its start; it exits with the last attempt's status; no unit restarts it. |
| O47 | Item 404: a row with status 404 and a null body; a warning naming the item; no error, so no exit `3` from it; not asked again by later hourly runs; asked by `dp daily`. |
| O48 | A sell-out hour: an `item_hour` row with `lowest` null and the hour's flows. No row in a following hour with no listings. |
| O49 | The first hour: live rows with `posted` null; no event rows; `item_hour` and `price_level_hour` with prices and depth, flows and `span` null; `processed` holds it. |
| O50 | *changed*: `items`, `transform` and `export` run after any `collect` result, unless the lock is held past the wait (O66). |
| O51 | *changed*: `fill_price` with N below 1 or not whole raises an error and returns no value. |
| O52 | A day is not closed while any of its hours is neither processed nor a gap; it is closed once all are, by the first `dp daily` after, with any other closable day. |
| O53 | *changed*: `dp hourly`'s exit: `collect`'s where not `0`, else `3` where a later step failed, else `0`; where the lock is held past the wait, `collect`'s where not `0`, else `75`. |
| O54 | *changed*: `dp daily`'s exit as DX; on `3`, the day stays closed and the next run repeats the failed or left step; on `75`, nothing changed. |
| O55 | Hours with span > 1 or null are left out of default N and the ladder's mean. |
| O56 | *changed*: null: the fill price and the units it covers with nothing listed; `median_fill_price` where no hour had any listed. |
| O57 | *changed*: the bucket holds the bronze files under their host paths and `daily/item_day.parquet`, `daily/item.parquet` and `daily/refresh_move.parquet`, equal to the export's; host item files are never deleted. |
| O58 | The first day is closed on the hours it has, by the first `dp daily` after its last hour, with `hours_held` counting them; the run exits `0` and pushes and deletes as on any night. |
| O59 | No lock is held while polling; it is taken for the rename, and under `dp hourly` held until `export` ends. |
| O60 | A run started inside the previous hour's window collects that hour, or exits `0` at step 1 if it is held; after the window, the current hour. |
| O61 | `default_n` is 1 where the window holds no hour to count. |
| O62 | *changed*: no warning where an hour's `transform` and `export`, with the run's own work shared across its hours, took 5 min or less; over it, a warning naming the hour and its time, and the run completes with exit `0`. A step run alone is judged on its own time. |
| O63 | A changed live listing is kept as it is now: a raised quantity or a changed price alone gives no event and a warning naming the ID; a drop at a changed price gives `partly_sold` at the new price; `units_sold` can exceed `quantity`. |
| O64 | The transform stops at the invalid or unreadable hour, the earlier hours kept, and run alone exits `70`; every later run stops there until the file is repaired. |
| O65 | No gap for a latest hour not yet collected; a gap row for an hour between two held, written with the later hour. |
| O66 | Where the lock is held past the wait, `items`, `transform` and `export` do not run, and nothing is written by them. |
| O67 | One attempt where the run starts at or after 03:00 UTC. |
| O68 | An attempt with 25 min or more before its deadline closes; with less it closes nothing, releases the lock, logs `DAILY_TOO_LATE_TO_CLOSE` and exits `75`. |
| O69 | Past the deadline nothing the deadline gates starts: each left step is one error saying what and how many, and the run exits `3`; a close over 15 min is a warning (`DAY_CLOSE_OVER_BOUND`) and completes. |
| O70 | `meta.day_closed` has a row for each closed day (empty days and `item_day`-only days included), written in the close's transaction; a day held in `item_day` is never recomputed; `meta.day_expired` has a row for a day warned of, so the warning (`DAY_EXPIRED_UNCLOSED`) is given once. |
| O71 | The run's report is a warning where any of `DAY_EXPIRED_UNCLOSED`, `DAY_CLOSE_OVER_BOUND` or `PUSHED_AFTER_RETRIES` was raised, logged as raised, and an error where a step failed. |
| O72 | The push is as K5 says: the record holds a path once its push succeeded; an object put after retries is a warning and exit `0`; an object's own failure is exit `3` with the others pushed; refused access ends the push and says how many were left; the URL is in no log. |
| O73 | *changed*: a stale `*.tmp`, spill folder or temporary file of the refused record is removed; one younger than its threshold is kept, as are a running job's. |
| O74 | The job's final line holds `total_seconds` and the seconds of each step the run reached, and `attempts` for `dp daily`, the keys by case as D35 says; the step times are the last attempt's, `total_seconds` the whole run's (D35.2). |
| O75 | *changed*: `reference.item` holds the values REF says: `purchase_price` as given, 0 included, null only where absent or of another type; `vendor_sells` null; nothing written where the rebuild equals the table. |
| O76 | The units are as U1 says; a status passes through `dp-run` as the job's own, and docker's own statuses map as 5.3.2 lists; a run by hand while its job is live exits `75`. |
| O77 | A held span-1 hour in which the item has no row counts as 0 in the median, the mean and so in default N and the ladder's hours. |
| O78 | The item fetch makes no request that could end after :25, and the items not reached are fetched next run. |
| O79 | `OUT_OF_MEMORY` is technical, fundamental. `dp transform` run alone exits `2`. `dp export` run alone exits `2` where it stops in opening or migrating the lake, and `3` where it is an error (reading the committed hours, rewriting `item_day` or `item`, or writing an hour), which stops the export: no later file is written. Under `dp hourly` it is that step's failure, and the run exits as H0 says. In `dp daily`, opening or migrating the lake, loading the profiles and the close exit `2` and the export is an error, exit `3`. In `dp collect`, a DuckDB error writing a bronze file is `BRONZE_WRITE_FAILED`, unexpected, exit `70`, out of memory included. In `dp items`, DuckDB failing to open its store for the responses is `BRONZE_WRITE_FAILED`, exit `70` before its first request, and failing to write them a carried error, exit `3`, after it; DuckDB failing to read bronze is `BRONZE_READ_FAILED`, exit `70`. Any other fatal error in `dp transform` or `dp export` run alone exits by its type, such as `75` where the lock is held past the wait or `70` for `LAKE_FAILED`. |
| O80 | `SNAPSHOT_FIELD_NEW` with `hour` and `fields`, each once, `item.<name>` for an `item` field and `$.<name>` for one at the top level. The field is not in bronze; the hour is collected; exit `0`. |
| O81 | Bronze and silver hold the value as given; the hour is processed. One `TIME_LEFT_UNKNOWN` from `dp transform` for the hour, with `hour`, `values` (distinct, sorted) and `listings` (a count); exit `0`. |
| O82 | An unknown time left never expires by band. Gone behind an intact listing with no posting hour, it is `cancelled` (EV-6); with a posting hour, EV-5's duration test applies. In the front it is `sold` (EV-3); reduced, it is `partly_sold`. The floor is EV-2's drops alone. |
| O83 | Fatal `SNAPSHOT_SHAPE_CHANGED`, *unexpected*, exit `70`, `field` the path and `listings` those read before it. No bronze or temporary file. |
| O84 | Fatal `SNAPSHOT_VALUE_UNEXPECTED`, *unexpected*, exit `70`, `field`, `value` as sent and cut at 64 characters, and `listings`. No file. |
| O85 | A value at its column's edge, or an `id` or `item.id` of 0, is kept: the hour collected, no warning, exit `0`. |
| O86 | *changed*: `REFRESH_TIME_MOVED` with `hour`, `refresh_past_hour`, `usual_refresh_past_hour`, `hours_learned_from` and `tolerance`, for a refresh further than 10 min from the usual time and with at least 6 hours held; the hour collected, exit `0`. Exactly 10 min, or fewer hours held, raises none. |
| O87 | No `REFRESH_TIME_MOVED`. `refresh_past_hour` is on collect's report as `mm:ss` where it read a snapshot, and absent where it read none. |
| O88 | `REFRESH_INTERVAL_CHANGED` from `dp transform` with `hour`, `last_modified`, `previous_last_modified` and `interval_seconds`; processed, exit `0`. |
| O89 | No `REFRESH_INTERVAL_CHANGED`. |
| O90 | One `HOUR_MISSED`, with `hour`, per `meta.gap` row, raised by the transform that records it and not again by a rerun; a rebuild raises it again for each hour it processes; exit `0` where nothing else failed. |
| O91 | `REFRESH_MORE_OFTEN` with `hour` (the hour before), `collected_last_modified` and `latest_last_modified`; exit `0`. |
| O92 | The probe compares and raises no warning; exit `0`. |
| O93 | The probe makes no request, to the token endpoint or the snapshot, and raises no warning; exit `0`. |
| O94 | `PROBE_FAILED` with `cause` and `cause_message`, after one request and no retry; exit `0`. |
| O95 | The probe leaves bronze, the lake, the export and the token cache unchanged; takes and waits for no lock; reads no `200` body. |
| O96 | One `ITEM_FIELD_MISSING` per path, with `path`, `items` and `first_items` (the lowest IDs, at most 5). The item's row is kept with that field null (`vendor_sell_price` 0) and its other fields as given; exit `0`. |
| O97 | No `ITEM_FIELD_MISSING` for an answer the last build already read, or for a 404. |
| O98 | Each warning is a `WARN` line with its code and is listed in the report's `warnings` with its metadata, in the order raised; the `warnings` metadata names each code once; `dp hourly` lists its steps'. The exit is `0` unless something else failed, and then it is the failure's, with the warnings still listed. |
| O99 | The probe's unit: 12:05 UTC daily, not persistent, `Restart=no`, `RuntimeMaxSec` 5 min; three timers listed. |
| O100 | Fatal `SNAPSHOT_TOO_SMALL`, *unexpected*, exit `70`, with `listings`, `previous_listings`, `previous_hour`, `share` and `refused_in_a_row` as BC9 says. No bronze or temporary file; the hour is a gap. |
| O101 | A snapshot at or over the share, or the first hour collected with a listing, is collected: exit `0`, no warning. |
| O102 | Fatal `SNAPSHOT_ID_REPEATED`, *unexpected*, exit `70`, with `repeated` and `first_ids` (the lowest, at most 5). No file. |
| O103 | The refused hours of a refusal run carry `refused_in_a_row`, and a rerun of a refused hour carries the same count as its first attempt. The third is collected, exit `0`, with `SNAPSHOT_SHRANK`, the record deleted, and is the yardstick from then on. |
| O104 | `PREVIOUS_HOUR_UNREADABLE` with `file` and `compared_with` where there is one, the snapshot judged against the hour used, on the report kept or refused; DuckDB failing to open to read the earlier hours is `PREVIOUS_HOUR_READ_FAILED`, exit `2`. |
| O105 | A record that cannot be written: `LOCAL_IO_FAILED`, exit `2`, no bronze file, the refusal's account and the warnings kept. A record that cannot be read: `REFUSED_RECORD_UNREADABLE`, the refusal run starts again. |
| O106 | `dp daily` removes a stale temporary file of the record, and keeps a young one, the record and the folder's other files. |
| O107 | The copy is written after the commit, by `dp hourly` after `export`, equals the catalog as of that commit, is replaced whole with one copy file and no temporary left, and a session with the old copy open reads the old one. |
| O108 | A copy that cannot be made, in `dp hourly` or `dp daily`, is `ADHOC_COPY_FAILED` with exit `0`, no error and the previous copy kept; with no catalog there is no copy and no warning. |
| O109 | `dp daily` makes the copy after its expiry, equal to the catalog, with `adhoc_seconds` on its final line and exit `0`. |
| O110 | *changed*: `dp daily` removes a stale temporary file of the copy and a stale `adhoc-` spill folder, counting the folder in `spill_folders_removed` on its final line (5.2.8 *Expiry*), and keeps a young one of each and the copy itself; a killed session's folder goes by age, and a running session's is spared (AH3, O120). |
| O111 | *changed*: the session's spill folder holds the session's copy and lock file, is made over to the run user before the session and is its one writable mount, and is removed when the session ends or fails, the copy and lock with it; no container runs and nothing is left where the folder cannot be made or made over. |
| O112 | *changed*: a launch refused or ended exits as AH7 says: `2`, `64`, `75`, `70` or `0` by its cause, with no container run for a refusal, the cause said, no VM-wide lock taken, and for a refusal nothing left. |
| O113 | *changed*: on E5, TT15's passes: DuckLake attaches `READ_ONLY` and refuses a write; with external access off the session reads the lake's Parquet files in more than one transaction and spills, and refuses a file outside its folders, a `LOAD` of `httpfs` and an `ATTACH` of a file outside them, while an `ATTACH ':memory:'` works; after `.open :memory:` external access is back on and the limits are DuckDB's defaults, and the container's bounds still hold; a runaway query is stopped while the hourly run carries on; the session, not a job, is what the kernel kills; an idle session keeps its folder across a daily run, and a killed one's stale folder is removed; a session open across an hourly run still sees its own hour as the latest, and a new one sees the new hour. Its measures, `dp daily`'s peak memory, the session's spill and the copy's time and size, are reported to the owner. |
| O114 | *changed*: the usual refresh time is the median of the times past the hour of exactly the last 24 held hours (an unreadable one lessens the count; no older hour takes its place), on the circle of the hour, with the half way time rounded down to the second for an even count, and none under 6 held hours; `dp transform` finds the same time as `dp collect`. |
| O115 | `REFRESH_NEAR_HOUR_BOUNDARY` with `hour`, `usual_refresh_past_hour`, `hours_learned_from` and `margin` while the usual time is within 5 min of the hour's start, the margin included; the hour collected, exit `0`. |
| O116 | *changed*: `REFRESH_HISTORY_UNREADABLE` with `hour`, `files` and `detail` where nothing could be read, from `dp collect` and `dp transform`, for a file only among the 24 hours the usual time is learned from; the usual time learned from what could be read, the hour collected or processed, exit `0`. |
| O117 | `reference.refresh_move` has a `moved` row for a run of two or more hours beyond the tolerance and an `ended` row for the first hour back, each once and from the hours processed; `refresh_move.parquet` is in the export and in the bucket under `daily/`, equal to the table, and a refusal of that object is its own error. |
| O118 | A skipped hour is a gap and the next hour has span 2, with `HOUR_MISSED`; a second refresh in one hour is never fetched and the next hour has span 1; no event is dated to a missed hour or counted twice. |
| O119 | A session's own copy of the catalog is made in its spill folder at its start, equals the shared copy then and is gone with the folder; a new shared copy renamed in later is not seen by a session already open, and a failed copy or `chown` is exit `2` with nothing left. |
| O120 | `dp daily` spares a stale `adhoc-` folder whose lock is held, or whose lock file it cannot try, and counts it in `spill_folders_in_use`; it removes one whose lock is free or absent, counting it in `spill_folders_removed`. |

## 4. Matrix

**The mark against the place.** ✗ marks a combination that cannot occur.

| | intact | reduced | gone |
| --- | --- | --- | --- |
| front | ✗ | O3 | O4 |
| the first intact listing | O8 | ✗ | ✗ |
| behind an intact listing | O8 | O3 + O2 | O5 or O6, `tie` per D3 |
| none intact | ✗ | O3 | O4 |

**A gone listing behind an intact one, posting hour known: p + D against the
window.**

| | C − span − 1 | C − span | inside | C | C + 1 | two inside |
| --- | --- | --- | --- | --- | --- | --- |
| known | O6 | O5 | O5 | O5 | O6 | O5, shortest D |

**Posting hour unknown: the last band against the span.** Each cell is the
shortest time left against "under span hours".

| | span 1 | span 2 | span 3 | span 12 | span 13 |
| --- | --- | --- | --- | --- | --- |
| `SHORT` (0) | O5 | O5 | O5 | O5 | O5 |
| `MEDIUM` (0.5 h) | O5 | O5 | O5 | O5 | O5 |
| `LONG` (2 h) | O6 | O6 | O5 | O5 | O5 |
| `VERY_LONG` (12 h) | O6 | O6 | O6 | O6 | O5 |

## 5. Scenarios

The datasets are in part 8.

| ID | Scenario | Conditions | Outcomes |
| --- | --- | --- | --- |
| S1 | Mixed queue (TD-A) | D1.1–3, D2.1–3, D3.1, D4.1, D5.1, D8.1 | O1, O3, O4, O6, O7, O8, O9, O24, O25, O30 |
| S2 | No intact listing (TD-B) | D2.4 | O3, O4, O30 |
| S3 | Sell-out (TD-B2) | D22.2, D22.3, D19.8 | O4, O48, O56 |
| S4 | Tie and its counterparts (TD-C1 to C4) | D3.1–3 | O6 with `tie` true or false; O4 |
| S5 | Several intact ahead (TD-C5, C7) | D3.4–5 | O6, `tie` false then true |
| S6 | A same-snapshot pair, gone one in front (TD-C6) | D3.6 | O4, `tie` false |
| S7 | IDs (TD-D, TD-D3) | D4.1–3 | O1, O2 |
| S8 | Reduced behind intact (TD-D2) | D1.2, D2.3 | O3, O2 |
| S9 | Expiry window at span 1 (TD-E) | D6.1–5, D5.1 | O5, O6 |
| S10 | First snapshot (TD-F) | D9.1, D5.2, D7 | O49, O10; then O5, O6 by band, with `span` 1 |
| S11 | Two missed hours (TD-G) | D8.3, D9.3, D6.1–4, D5.3 | O11, O12, O31, O5, O6, O10 |
| S12 | One missed hour | D8.2 | O11, O12 |
| S13 | Band against span (TD-K, and TD-G's 607) | D5.3, D7, D8.1–5 | O5, O6, per the matrix |
| S14 | Long outage (TD-G2) | D8.6, D6.6 | O5, `duration` 12 |
| S15 | Listing records (TD-A, TD-E, TD-H2) | L2 | O9 |
| S16 | Queue places, two items (TD-H) | Q1, Q3 | O25, positions |
| S17 | *changed*: the hour from `last-modified` (TD-I) | D10.1–2, D10.5 | C3's poll, the file's name; no `REFRESH_TIME_MOVED` for D10.2, where no usual time is learned, :00:00 and :59:59 included |
| S18 | First collection | D13.1, D11.1, D14.2 | O13, O20, O39 |
| S19 | Token margin | D13.2–4 | O39 |
| S20 | Rerun in a collected hour, and at 11:10 with hour 10 held | C1, D10.7 | O14, O60 |
| S21 | Never refreshed by :25; the next hour runs | C3, D12.2 | O15, then O12 |
| S22 | 503 twice, then 200 | D11.4, D12.1 | O16, O40 |
| S23 | Timeout, 429, 502, 503 or 504 until :25 | D11.2–4, D12.2 | O15 |
| S24 | Hung requests | D11.2 | O40 |
| S25 | 401 for a new token, then the right secret | D11.7 | O17, then O13; O42 |
| S26 | 400, 418, 500, an unusable body (`SNAPSHOT_BODY_UNUSABLE`) or no `last-modified`, then a good one | D11.5–6, D11.13, D10.4 | O18, then O13 |
| S27 | Disk full, then room | D15 | O17, then O13 |
| S28 | Unknown field | D11.11 | O80 |
| S29 | Item lookup blips, gets 401 (new token accepted, or refused), or 400, 403, 408, 500 or an unreadable body; the next run fetches it | D14.3, D14.5–7 | O20 where the new token is accepted; otherwise O19, O33 with the ID, then O20 |
| S30 | Item pacing | C6, C7 | ≤ 50 a second |
| S31 | Lock held, then released at 9 min; held for 11 | D16.2–3 | completes; O37 |
| S32 | *changed*: an ad hoc session beside the hourly run | D59, D60.1, D60.6 | O43 |
| S33 | Catch-up of 3 hours | D17.2, D26.2 | O21, O36 |
| S34 | Transform fails mid-hour under `dp hourly`; the next run repairs it | D17.4 | O23, O19, then O21 |
| S35 | Reprocessing a committed hour | D17.3 | O22 |
| S36 | `dp hourly`'s order and exit, after each collect result, and with the lock held past the wait | D18, D16.8–9 | O50, O53, O66 |
| S37 | Price now (TD-J) | D19.1–4, D19.7, D23 | O26, O27 (half away from zero); the vendor sell price shown, no `purchase_price` or `vendor_sells` |
| S38 | N = 0, N = -1 and N = 1.5, then N = 1 | D19.5, D19.9 | O51, then O27 |
| S39 | Default N (TD-J, TD-J3, TD-J4, TD-J5) | D20.1–11 | O28, O55, O61, O77 |
| S40 | Ladder (TD-J, TD-J2, TD-J3, TD-J5) | D21 | O29, O55, O77 |
| S41 | Hidden sale; floor ≤ estimate | P7 | O30 |
| S42 | Keep boundaries at `dp daily`, lake and export, by the row's or file's hour; the lake snapshot keep | D24 | O34 |
| S43 | Day close (TD-L) | D27.1–7, D22.5 | O32, O52, O56 |
| S44 | `dp daily` blocked by a retrying hourly run, or by a day not yet closable | D16.4, D29.1–2, D31.1 | O37, O46, O54 |
| S45 | Export: one hour, catch-up, failure then repair, an hour past the keep, a mid-run copy, nothing new, a stale `*.tmp`, `export_dir` and the `profiles.sql` cross-check | D26 | O36, O19 |
| S46 | Host bronze and the daily history, by bucket state | D25 | O35, O57 |
| S47 | Rebuild from bronze | L4 | O41 |
| S48 | Profile view, filter, latest 200 response, missing reference, flows as totals over the window (an hour after a gap included), turnover shown as floor, the history and summary views | P1, P11, P14, P15 | O33, O30 |
| S49 | Secret scan | SEC | O42 |
| S50 | Unexpected error, signal, bad flag | D28.1–5 | O38 |
| S51 | Cached token refused: a new token accepted; or refused too | D11.8–9 | O16; O17 |
| S52 | A `last-modified` two hours or more after the current hour (the host's clock behind), or 403 or 404 on the snapshot; then put right | D10.10, D11.10 | O45, then O13 |
| S53 | 429 with `Retry-After: 120` | D11.12 | O40 |
| S54 | Item 404; hourly runs skip it; `dp daily` asks again: 404 again, then 200 | D14.4, D14.8–9 | O47; `dp daily` exits 0; then O20, the 200 winning in reference |
| S55 | An ended ID reappears, in any value (TD-D4) | D1.5, D1.9–10 | O44 |
| S56 | A person's `dp transform` while the hourly run holds the lock | D16.5 | O37, then completes |
| S57 | Host back at 11:10 after missing the 10:35 run; and at 11:30 | D10.6, D10.8 | O60: hour 10 collected; at 11:30, hour 11 polled and hour 10 a gap |
| S58 | `collect` polls a late snapshot while another environment's transform runs; another job asks for the lock mid-`dp hourly` | D16.6–7 | O59 |
| S59 | `dp daily`'s failures after the pivot, then the next run | D29.3–7, D29.9 | O54, then O32, O35 |
| S60 | A day not closable until after 03:00 | D27.5, D31.2–3 | O46, then O52 the next night |
| S61 | Blizzard already serving hour 11 for a run taking hour 10: at 11:10, and at 10:35 served 11:00:00 or 11:59:59; the 11:35 run follows | D10.3, D10.9 | O15, O12; then O13 for hour 11 |
| S62 | The first day, collection starting at 14:00 on D − 1 | D27.8, D20.9 | O58, O32, O61 |
| S63 | An hour's `transform` and `export` together under, at and over 5 min; a step alone; the run's own work shared | D30 | O62 |
| S64 | A live listing that changes (TD-M) | D1.4, D1.6–8 | O63, O3, O4 |
| S65 | Bronze hour invalid or unreadable, `dp transform` run alone | D17.7–10 | O64 |
| S66 | A latest hour not yet collected; an hour missing between two held | D17.5–6 | O65, O12 |
| S67 | `dp hourly` where `collect` took no lock, and the lock held past the wait | D16.8–9, D18.6–8 | O66, O53 |
| S68 | `dp daily` retries itself (TD-N) | D31 | O67, O46 |
| S69 | The close gate and the deadline (TD-N) | D32 | O68, O69 |
| S70 | Closed-day records, a day expired unclosed, run warnings | D27.9–16 | O70, O71 |
| S71 | The bucket push (TD-P) | D33, D25.6–9 | O72, O71 |
| S72 | Stale temporary files and spill folders | D34 | O73 |
| S73 | A job's timings | D35 | O74 |
| S74 | Reference rebuild and its columns (TD-O) | D23, D36 | O75; O96 (BC8) for the `503` item's missing `sell_price` and `purchase_price` |
| S75 | The units, the probe's included, and `dp-run` | D37 | O76 |
| S76 | Item fetch: a blip pauses it, three attempts, the fetch end (TD-Q) | D14.10–14 | O78, O19 |
| S77 | Each step's exit run alone, DuckDB out of memory and bronze failures | D28.6–14, D29.13–14 | O79 |
| S78 | A field the parser does not know (TD-R) | D38 | O80, O98 |
| S79 | A time left that is not a band (TD-S) | D39, D17.11 | O81, O82, O83, O84 |
| S80 | A needed field missing, then a good hour | D40 | O83, then O13, O12, O90 |
| S81 | A needed number of another kind | D41 | O83 |
| S82 | The structure changed | D42.1–9, D42.11 | O83; O18 for D42.9 |
| S83 | Numbers the column cannot hold, and the edges kept (TD-T) | D43 | O84, O85 |
| S84 | *changed*: the refresh time against the usual time (TD-U) | D44 | O86, O87 |
| S85 | The interval between held hours (TD-U) | D45 | O88, O89 |
| S86 | Missed hours warn, a daily refresh, a rebuild (TD-U) | D46 | O90, O12, O89 |
| S87 | The probe's comparison (TD-V) | D47 | O91, O92, O93, O94, O95 |
| S88 | The probe's failures and isolation (TD-V) | D48 | O94, O95 |
| S89 | Item responses lacking a path (TD-W, TD-W2) | D50 | O96, O97 |
| S90 | Warnings on the run's report | D51 | O98 |
| S91 | The probe's unit | D49 | O99 |
| S92 | A tiny or empty snapshot (TD-X) | D52, D42.10 | O100, O101 |
| S93 | A repeated auction ID | D53 | O102 |
| S94 | A real drop, and a rerun of a refused hour (TD-X) | D54 | O100, O101, O103 |
| S95 | An earlier hour's file unreadable (TD-X) | D55 | O104 |
| S96 | The record of refused snapshots | D56.1–2 | O105 |
| S97 | The record's temporary files swept by `dp daily` | D56.3 | O106 |
| S98 | The copy `dp hourly` makes | D57.1–2 | O107, O74 |
| S99 | A copy that cannot be made, or nothing to copy | D57.3–6, D58.2 | O108 |
| S100 | The copy `dp daily` makes | D58.1 | O109, O74 |
| S101 | The copy's temporary files and a session's spill folder swept by `dp daily` | D58.3–4 | O110 |
| S102 | *changed*: the session's spill folder | D60.1–6 | O111 |
| S103 | A launch refused or ended | D61 | O112 |
| S104 | What only E5 shows of the session (TT15) | D62 | O113 |
| S105 | The usual refresh time (TD-U) | D63 | O114 |
| S106 | A usual time near the hour, and a history that cannot be read (TD-U) | D65, D66 | O115, O116 |
| S107 | A move of the schedule recorded (TD-U) | D67.1–5 | O117 |
| S108 | `refresh_move` exported and pushed (TD-U) | D67.6–7 | O117 |
| S109 | A refresh that skips an hour, or comes twice (TD-U) | D68 | O118 |
| S110 | A move that lasts (TD-U) | D64 | O86 |
| S111 | The session's own copy and lock (launcher) | D69 | O119, O111 |
| S112 | The sweep and a session's lock | D70 | O120 |

## 6. Refusals and successes

| Refused | Then succeeds |
| --- | --- |
| S25: a new token refused, exit 2 | the right secret, exit 0 |
| S51: a cached token refused and the new one too, exit 2 | the right secret, exit 0 |
| S26: 500, an unusable body or no `last-modified`, exit 70 | a good response, exit 0 |
| S27: disk full, exit 2 | room, exit 0 |
| S52: the host's clock behind (a `last-modified` two hours or more after the current hour) or 403/404, exit 2 | the clock put right, a 200, exit 0 |
| S21 and S23: exit 75 | the next hour, exit 0; the gap recorded |
| S29: an item fails, exit 3 | the next run fetches it |
| S54: an item answers 404, recorded | `dp daily` asks again and it answers 200 |
| S34: the transform fails under `dp hourly`, exit 3 | the next run catches up |
| S45: the export fails, exit 3 | the next run writes every hour it lacks |
| S31 and S56: lock held for 11 min, exit 75 | lock free, completes |
| S44: `dp daily` exits 75 at 00:50 | its retry at 01:05, or the first after the day can close, closes it |
| S59: `dp daily` exits 2 or 3 | the next run closes the day, or repeats the failed step |
| S60: no retry closes the day before 03:00 | the next night's run closes both days |
| S29: an item's new token is refused, exit 3 | the next run, with the right secret, fetches it |
| S38: N = 0, N = -1 and N = 1.5 refused | N = 1 answered |
| S20: already collected, exit 0 | the next hour collects |
| S61: Blizzard has moved on, exit 75, hour 10 a gap | the 11:35 run collects hour 11, exit 0 |
| S67: the lock held past the wait, exit 75 | the lock free, every step runs |
| S68: an attempt exits 75 | a later attempt closes the day, exit 0 |
| S69: too little time to close, exit 75 | a retry with 25 min or more closes it |
| S65: a bronze hour invalid, exit 70 | the file repaired, the transform goes on |
| S71: access refused, exit 3 | a renewed URL, and the next run pushes |
| S76: an item left after three blips | the next run fetches it |
| S80 to S83: the hour is a gap, exit 70 | the next hour's sound snapshot is collected, exit 0; the lost hour is in `meta.gap` with `HOUR_MISSED` |
| S92 to S94: the hour is a gap, exit 70 | the next hour's sound snapshot is collected, exit 0; the lost hour is in `meta.gap` with `HOUR_MISSED` |
| S79: a 33-byte time left, exit 70 | a 32-byte one is kept, exit 0, with `TIME_LEFT_UNKNOWN` |
| S88: `PROBE_FAILED`, exit 0 | the probe with Blizzard answering gets a `304`, no warning |
| S99: a copy that cannot be made, a warning with exit 0 | the next hour's or night's copy is made, the old one replaced |
| S103: a launch refused, exit 2, 64 or 75 | the launch with the copy there and the settings right, exit 0 |

## 7. Coverage, both ways

| Rule | Scenarios |
| --- | --- |
| R1 | S37, S48; UT1; PD1 |
| R2 | S11, S42, S43, S60, S62; UT3, UT4; PD2, PD6 |
| R7 | S40, S41, S48; UT2; PD3 |
| R8v | S1, S2, S41; UT3; PD4 |
| R11 | S78–S90, S92–S96, S105–S110; TT13; PD7; TT14 as a report |
| R12 | S32, S98, S104, S111; TT3, TT15 |
| T1 | S17 |
| T2 | S1, S11, S12, S14 |
| TR | S1, S2 |
| Q1 | S1, S16 |
| Q2 | S1, S2 |
| Q3 | S1, S2, S16 |
| EV-1 | S1, S7, S10, S11, S55, S64 |
| EV-2 | S1, S2, S8, S64 |
| EV-3 | S1, S2, S3, S4, S6, S64 |
| EV-4 | S1, S4, S5, S6 |
| EV-5 | S9, S10, S11, S13, S14, S79 |
| EV-6 | S1, S9, S10, S11, S13, S79 |
| EVW | S1, S4, S6 |
| EV-7 | S64 |
| L1 | S1, S10, S11 |
| L2 | S15, S64 |
| L3 | S10, S62 |
| L4 | S47; TT6 |
| C0 | S17, S20, S57, S61 |
| C1 | S20 |
| C2 | S18, S19, S29, S51 |
| C3 | S17, S21, S52, S61 |
| C4 | S18, S27, S58 |
| C5 | S28, S78 |
| C6 | S18, S29, S30, S54, S76; TT2 |
| C7 | S30; TT2 |
| C8 | S22, S23, S24, S29, S53, S76 |
| C9 | TT1, TT8, TT10, S75, S91 |
| C10 | S76; TT2 |
| BC1 | S78, S84, S90 |
| BC2 | S79 |
| BC3 | S79–S82 |
| BC4 | S79, S83 |
| BC5 | S84; TT14 as a report |
| BC6 | S85, S86; TT14 as a report |
| BC7 | S80, S86 |
| BC8 | S74, S89 |
| PR1 | S87; TT13 |
| PR2 | S87, S88 |
| PR3 | S88, S91; TT11 |
| BC9 | S92, S94 |
| BC10 | S93 |
| BC11 | S94 |
| BC12 | S95 |
| BC13 | S96, S97 |
| BC14 | S105; TT14 as a report |
| BC15 | S84, S110; TT14 as a report |
| BC16 | S106; TT14 as a report |
| BC17 | S106 |
| BC18 | S107, S108; TT14 as a report |
| BC19 | S109 |
| AH1 | S98, S100, S104; TT15 |
| AH2 | S99 |
| AH3 | S101, S112 |
| AH4 | S32, S104; TT15 |
| AH5 | S32, S104; TT15 |
| AH6 | S32, S102, S104, S111; TT15 |
| AH7 | S103, S111 |
| AH8 | S104, S111; TT15 |
| AH9 | S111, S112 |
| H0 | S36, S67, S77, S80, S90, S98 |
| H1 | S31, S32, S36, S44, S56, S58, S67, S103, S111; TT3 |
| H2 | S27, S29, S34, S36, S45 |
| H3 | S11, S21, S33, S34, S61, S66, S86, S109; PD5 |
| H4 | S35 |
| H5 | S11, S12 |
| H6 | S1, S16 |
| H7 | S32, S104; TT3, TT15 |
| H8 | S44, S60, S68; TT8 |
| H9 | S57; TT10 |
| H10 | S63; TT1, TT3 |
| H11 | S65, S79, S93 |
| TM | S73, S98, S100; TT3 |
| U1 | S75, S91; TT11 |
| P1 | S29, S48; UT1 |
| P2 | S37 |
| P3 | S3, S37, S38 |
| P4 | S39, S62 |
| P5 | S37 |
| P6 | S40 |
| P7 | S1, S2, S41, S48 |
| P8 | S42 |
| P9 | S43, S60, S62, S70 |
| P10 | S11, S43; PD5 |
| P11 | S48 |
| P12 | S45, S48; UT1 |
| P13 | S3 |
| P14 | S39, S40, S43, S48 |
| P15 | S48 |
| X1 | S7, S22, S28, S78, S84, S87, S88, S92, S94, S95 |
| X2 | S21, S23, S31, S61 |
| X3 | S25, S27, S51, S52, S77, S95, S96 |
| X4 | S26, S77, S80–S83, S92–S96 |
| X5 | S29, S34, S45, S77 |
| X6 | S27, S50 |
| DX | S44, S54, S59, S60, S68, S69, S77 |
| K1 | S42; TT12 |
| K2 | S46, S59, S71, S108; TT8; PD6 |
| K3 | S42, S45 |
| K4 | S54 |
| K5 | S71; TT8 |
| K6 | S72, S97, S101, S112 |
| DL | S69, S100; TT8, TT11 |
| DC | S70 |
| E1 | S33, S45, S108; TT7 |
| SEC | S25, S49, S71 |
| REF | S18, S37, S48, S54, S74, S89 |
| BK | S46, S108; TT8; PD6 |

| Scenario | Rules |
| --- | --- |
| S1 | Q1, Q2, Q3, TR, EV-1–4, EV-6, EVW, L1, H6, P7, R8v, T2 |
| S2 | Q2, Q3, TR, EV-2, EV-3, P7, R8v |
| S3 | EV-3, P13, P3 |
| S4 | EV-3, EV-4, EVW |
| S5 | EV-4 |
| S6 | EV-3, EV-4, EVW |
| S7 | EV-1, X1 |
| S8 | EV-2 |
| S9 | EV-5, EV-6 |
| S10 | L1, L3, EV-1, EV-5, EV-6 |
| S11 | T2, H3, H5, EV-1, EV-5, EV-6, L1, P10, R2 |
| S12 | T2, H5 |
| S13 | EV-5, EV-6 |
| S14 | EV-5, T2 |
| S15 | L2 |
| S16 | Q1, Q3, H6 |
| S17 | T1, C0, C3 |
| S18 | C2, C4, C6, REF |
| S19 | C2 |
| S20 | C0, C1 |
| S21 | C3, H3, X2 |
| S22 | C8, X1 |
| S23 | C8, X2 |
| S24 | C8 |
| S25 | X3, SEC |
| S26 | X4 |
| S27 | C4, X3, X6, H2 |
| S28 | C5, X1 |
| S29 | C6, C2, C8, H2, X5, P1 |
| S30 | C6, C7 |
| S31 | H1, X2 |
| S32 | R12, H1, H7, AH4, AH5, AH6 |
| S33 | H3, E1 |
| S34 | H2, H3, X5 |
| S35 | H4 |
| S36 | H0, H1, H2 |
| S37 | P2, P3, P5, REF, R1 |
| S38 | P3 |
| S39 | P4, P14 |
| S40 | P6, P14, R7 |
| S41 | P7, R7, R8v |
| S42 | K1, K3, P8, R2 |
| S43 | P9, P10, P14, R2 |
| S44 | H1, H8, DX |
| S45 | E1, P12, H2, X5, K3 |
| S46 | K2, BK |
| S47 | L4 |
| S48 | P1, P7, P11, P12, P14, P15, REF, R1, R7 |
| S49 | SEC |
| S50 | X6 |
| S51 | C2, X3 |
| S52 | C3, X3 |
| S53 | C8 |
| S54 | C6, K4, DX, REF |
| S55 | EV-1 |
| S56 | H1 |
| S57 | C0, H9 |
| S58 | H1, C4 |
| S59 | DX, K2 |
| S60 | P9, H8, DX, R2 |
| S61 | C0, C3, H3, X2 |
| S62 | P9, P4, L3, R2 |
| S63 | H10 |
| S64 | EV-7, EV-1, EV-2, EV-3, L2 |
| S65 | H11 |
| S66 | H3 |
| S67 | H0, H1 |
| S68 | H8, DX |
| S69 | DL, DX |
| S70 | DC, P9 |
| S71 | K5, K2, SEC |
| S72 | K6 |
| S73 | TM |
| S74 | REF, BC8 |
| S75 | U1, C9 |
| S76 | C6, C8, C10 |
| S77 | X3, X4, X5, H0, DX |
| S78 | C5, BC1, X1, R11 |
| S79 | BC2, BC3, BC4, EV-5, EV-6, H11, R11 |
| S80 | BC3, BC7, X4, H0, R11 |
| S81 | BC3, X4, R11 |
| S82 | BC3, X4, R11 |
| S83 | BC4, X4, R11 |
| S84 | BC5, BC15, BC1, X1, R11 |
| S85 | BC6, R11 |
| S86 | BC6, BC7, H3, R11 |
| S87 | PR1, PR2, X1, R11 |
| S88 | PR2, PR3, X1, R11 |
| S89 | BC8, REF, R11 |
| S90 | BC1, H0, R11 |
| S91 | PR3, U1, C9 |
| S92 | BC9, X1, X4, R11 |
| S93 | BC10, H11, X4, R11 |
| S94 | BC9, BC11, X1, X4, R11 |
| S95 | BC12, X1, X3, X4, R11 |
| S96 | BC13, X3, X4, R11 |
| S97 | BC13, K6 |
| S98 | R12, AH1, H0, TM |
| S99 | AH2 |
| S100 | AH1, DL, TM |
| S101 | AH3, K6 |
| S102 | AH6 |
| S103 | AH7, H1 |
| S104 | R12, AH1, AH4, AH5, AH6, AH8, H7 |
| S105 | BC14, R11 |
| S106 | BC16, BC17, R11 |
| S107 | BC18, R11 |
| S108 | BC18, E1, K2, BK, R11 |
| S109 | BC19, H3, R11 |
| S110 | BC15, R11 |
| S111 | R12, AH6, AH7, AH8, AH9, H1 |
| S112 | AH3, AH9, K6 |

## 8. Approach

**The kinds of test**, from docs/1.9:

- **[AUTO]** is an automated component, integration or system test. It runs in
  Dark Portal's own regression environment, E3, once delphside/dark-portal#11
  builds it, on `aarch64`. The crate's CI also builds `x86_64`
  (delphside/dark-portal#7's artefacts).
- **[UT]** is a functional user test, run by the owner on E4 Functional testing.
- **[TT]** is a technical test, run by Claude on E5 Technical and load testing,
  or E6 Deployment rehearsal.
- **[PD]** is a post-deployment check on production.

**What runs, and where.**

- **[AUTO] component**: `profiles.sql` and the transform's SQL, on an in-process
  DuckDB in a temporary directory, fed bronze Parquet written from the
  constructed snapshots. The lake there is a plain DuckDB file, not DuckLake:
  the tests CI runs install no extension, so what only DuckLake shows is TT12.
- **[AUTO] integration**: the `dp` subcommands against a local stub of Blizzard
  (token, commodities, item), with a temporary `DP_DATA_DIR`, lock file, secret
  file and bucket.
- **[AUTO] system**: about 30 constructed hours through `dp hourly`, then `dp
  daily`, then a fresh DuckDB loading `export/profiles.sql` over a copy of
  `export/`.
- **[AUTO] `dp-run`**: `deploy/tests/dp-run.bats`, with `docker` a script, run
  by the repository's CI beside the crate's tests.
- **[AUTO] the ad hoc session**: the copy by `dp hourly` and `dp daily` (D57,
  D58) is integration, in `src/hourly/tests.rs` and `src/daily/tests.rs`, over a
  temporary data folder with a text file for a catalog, which a copy does not
  read; the sweep and a session's lock (D70) are in `src/daily/tests.rs`; the
  launcher (D59 to D61 and D69) is `deploy/tests/dp-adhoc.bats`, with `docker`
  and `chown` scripts that record their arguments, run by the repository's CI
  beside the crate's tests, and the launcher's failures by the exit they give.
  What a script cannot show, DuckLake attached `READ_ONLY` against the session's
  copy and a query stopped by the container, is TT15.
- **[AUTO] Blizzard's changes and the probe**: D38 to D48, D50 and D51 are
  integration against the Blizzard stub on the injected clock, the parser also
  by component tests on constructed bodies. D39.10 to D39.14 and D45 seed bronze
  or silver directly, as TD-E and TD-K do. D52 to D56 are integration against
  the stub on the injected clock, with bronze held by seeding, the size and
  repeated-ID checks also as component tests on the parser; D56.3 runs the daily
  job. D49.1, D49.3 and D49.5 read the unit and the timer against 5.4.1, beside
  `units_have_restart_no_and_the_settings_run_time_limits`. The injected clock
  also covers the probe's hour before. Its timeout is tested with
  `Blizzard::with_timeouts` at 100 ms against a delayed stub, and the 10 s as
  `Timeouts::SETTINGS.other`.

**What is real, and what is stubbed.**

- Real: DuckDB, Parquet, the filesystem and the lock file. DuckLake is real
  in TT12.
- Stubbed: Blizzard, the clock, the bucket, a failed write for a full disk, and
  DuckLake's snapshot and clean-up functions in the run's expiry tests.
- The timers' schedule and persistence are systemd's, so they are tested as
  [TT] on E5. `dp daily`'s own retries, deadline and close gate run on the
  injected clock, so they are [AUTO]; so is a test that reads the units'
  `Restart` and `RuntimeMaxSec` and the timers' start against the settings.

**How time is manipulated.** By an injected clock covering the run's start (the
current hour), the poll, the :25 window, backoff and `Retry-After`, the token
margin, the lock wait, an hour's processing time against its 5-minute bound,
00:50, the 15-minute daily retry, the 130-minute retries span, 03:00, the daily
deadline, the day close bound and the item fetch's end. The seam is
`collect::clock`'s clock, which the tests replace with a fake one.

**What state each test starts from.**

- An empty data folder with the migrations applied.
- Silver is reached by replaying hours. The expiry and band boundaries (TD-E,
  TD-K) are the exception: they seed `live_listing` and `listing_hour` directly,
  which couples those tests to 5.4.2's schema.
- Expected values are computed by hand; S45 and S47 are cross-checks by a second
  route.

**The datasets.** Prices are in copper. A listing is written `id price×qty band
[first seen]`. Each dataset is its own world, with h9 held unless stated.

- **TD-A, the mixed queue.**
  - Live after h10: `102 100×3`, `101 100×5`, `103 110×4`, `104 120×2`, all
    first seen and posted h9. The highest live ID is 104.
  - C (h11): `101 100×2`, `103 110×4`, and a new `105 105×6`.
  - Events: 102 sold, 3, `EV-3`; 101 partly sold, 3; 103 intact; 104 cancelled,
    2, `EV-6`, `tie` false, since 9 + 12 = 21 lies outside [10, 11]; 105 posted,
    6, no warning. No `unsold` row.
  - Flows: posted 6, floor 3, estimate 6, expired 0, cancelled 2.
  - `item_hour`: lowest 100, units listed 12, listings 3. Price levels: 100 → 2,
    105 → 6, 110 → 4.
  - 105's queue at posting: lowest 100, position 2, units ahead 2, units at or
    below 8.
  - Records: 102 quantity 3, sold, `units_sold` 3, `duration` null; 104
    cancelled, `units_sold` 0. After 101 goes from the front at h12, its record
    has `quantity` 5 and `units_sold` 5.
- **TD-B, no intact listing.** Live: `201 50×2`, `202 60×3`, `203 70×4`. C: `202
  60×1`. 201 sold 2; 202 partly sold 2; 203 sold 4. Floor 2, estimate 8.
- **TD-B2, a sell-out.** An item's listings hold 9 units at h10. C (h11) has
  none: sold 9, and an `item_hour` row with `lowest` null, units listed 0 and
  estimate 9; `fill_price(item, h11, 1)` is null. h12 also has none: no row.
- **TD-C, the ties**, each its own world, with C at h11.
  - **C1.** `302 200` and `301 200`, both first seen h10. 302 intact, 301 gone:
    cancelled, `tie` **true**.
  - **C2.** `310 200` (first seen h10) and `305 200` (h9). 310 intact, 305 gone:
    `tie` false.
  - **C3.** 305 intact and 310 gone: 310 is in the front, so sold.
  - **C4.** `303 190` intact, `304 200` gone: `tie` false.
  - **C5.** `320 180` (h9) and `322 200` (h10) intact; `321 200` (h10) gone: not
    every intact listing ahead is a tie, so `tie` false.
  - **C6.** `302 200` gone and `301 200` intact, both h10: 302 is in the front,
    so sold, `tie` false.
  - **C7.** `333 200` and `332 200` intact, `331 200` gone, all h10: every
    intact listing ahead is a tie, so `tie` true.
- **TD-D, the IDs.**
  - On TD-A, C also holds a new `100`: at or below 104, so posted and a warning
    naming 100; exit 0. A new `106` is posted with no warning.
  - **TD-D2**: 104 drops from 2 to 1 behind the intact 103: partly sold, 1, and
    a warning naming 104.
  - **TD-D3**: 110 ended last hour, so the highest live ID is 104. A new `107`
    is posted with no warning, as written.
  - **TD-D4** *changed*: 104 ends at h11 (record written). At h12 C holds `104`
    again: a warning naming it, no event, no live row, the record unchanged.
    Variants: an ended ID reappearing above the highest live ID (`120`); and
    `104` at a price below the head's, where the head's `units_ahead` and every
    later listing's `units_ahead` and `units_at_or_below` are as if it were
    absent.
- **TD-E, the expiry window at span 1.** Seed an intact `400 250` and `401
  300×1` posted h0, gone at C.
  - D = 12: C at h11 → cancelled (p + D = C + 1); h12 → expired, `duration` 12;
    h13 → expired; h14 → cancelled.
  - D = 24: h23, h24, h25 and h26 give the same four results; D = 48: h47 to h50
    likewise.
- **TD-F, the first snapshot.**
  - h10 is the first snapshot collected: `500 90 VERY_LONG`, `501 100 MEDIUM`,
    `502 110 SHORT`, `503 120 LONG`, `504 130 VERY_LONG`. Live rows with
    `posted` and `posting_*` null; no event rows; `item_hour` with `lowest` 90,
    units listed 5 and listings 5, flows and `span` null; `processed` holds h10.
  - At h11 (span 1): 500 intact; 501 and 502 expired, `duration` null; 503 and
    504 cancelled. A new `505` has posted h11.
- **TD-G, two missed hours.**
  - h10 held; h11 and h12 missed; C is h13, span 3, window [10, 13]. `600 50`
    intact.
  - Gone listings: posted h1 (1 + 12 = 13) expired; h0 (12) expired; h23 the day
    before (11) expired; h22 (10 = C − span) expired; h21 (9) cancelled; h10
    (22) cancelled.
  - A new `605 SHORT` is dated h13, span 3, `posted` and `posting_*` null.
  - `meta.gap` holds h11 and h12, with no `item_hour` rows for them.
  - At h14: 605 gone behind 600, so expired by its band; a new `606` has posted
    h14.
  - **607**: `LONG`, first seen h13; h14 and h15 missed; gone at h16 with span
    3: expired (2 h < 3).
- **TD-G2, a long outage.** The last hour held is h10, C is h24, span 14. A gone
  listing posted h0 has 12 and 24 inside [10, 24]: expired, `duration` 12.
- **TD-H, two items interleaved by price.**
  - Item X: `700 100`, `702 150`; item Y: `701 120`, `703 130`. Fronts,
    positions and units ahead are per item.
  - **TD-H2**: X also has `708 145×1`, first seen h10 with 702. `710 140×5` and
    `711 130×2` are posted at h11. At h12 all are listed; 702 is gone at h13:
    `end_units_undercut` 8 (708 counts, having a higher ID; 700 does not).
- **TD-I, collection times.**
  - A run at 10:35: `last-modified` 09:31:40 is polled every 2 min; 10:31:40 is
    written as `T10`. With 09:31:40 served to 11:25, the run still polls for
    hour 10 at 11:10 (the hour is fixed at its start) and exits 75 at 11:25.
  - A run at 11:10, bronze lacking `T10`, Blizzard serving 10:31:40: written as
    `T10`. With `T10` held: exit 0, no request. A run at 11:30: polls for hour
    11.
  - A run at 11:10 taking hour 10, Blizzard serving 11:05:00: Blizzard has
    moved on, so exit 75 and no file; `dp transform` records hour 10 as a gap,
    and the 11:35 run writes `T11` (S61).
  - For a run at 10:35, 10:00:00 and 10:59:59 both give `T10`; 11:00:00 and
    11:59:59 exit 75 with hour 10 a gap (S61); 12:00:00 exits 2 (S52).
  - A second run at 10:50 exits 0 with no request.
  - 2026-07-01 under `TZ=Europe/London` gives the UTC hour.
- **TD-J, price now.**
  - Listings `501 100×2`, `502 100×1`, `503 110×4`, `504 120×3`. Levels: 100 → 3
    (cumulative 3), 110 → 4 (7), 120 → 3 (10).
  - Fill price: N = 1 → 100.00; N = 4 → 102.50; N = 5 → 104.00; N = 10 → 110.00;
    N = 12 → 110.00 for 10 units, saying 10. N = 9 → 980 ÷ 9 = 108.888… →
    108.89. For a half, a world of `601 100×7` and `602 101×1` at N = 8: 801 ÷ 8
    = 100.125 → 100.13 (half away from zero, where half even gives 100.12).
    The vendor sell price is shown, and neither `purchase_price` nor
    `vendor_sells` (D23.5).
  - Default N over the 168 hours of the window ending at the hour: 83 values of
    2 and 85 of 3 give 3; 84 of each give 2.5, so 3; all 0 gives 1; 48 hours
    held give the median of those 48; with 20 gaps, the median of the 148 held;
    with no hour held in the window, 1.
  - Ladder, total sold estimate 48 over 24 hours held (2 an hour): 1.5, 3.5 and
    5 hours, ending at the last price. Total 0: *no sales seen* at every level,
    ending at the last price.
- **TD-J2, the ladder cut-off.** Levels with cumulative units 3, 7, 12, 15.
  - Total estimate 6 over 24 held hours (0.25 an hour): 12, 28 and 48 hours; the
    48 row is shown and the ladder stops; 15 is not shown.
  - Total 5 over 20 held hours: the same rows, since the divisor is hours held.
  - Cumulative 3, 7, 13, 15 at 0.25 an hour: 12, 28, 52; the 52 row is shown and
    the ladder stops.
- **TD-J3, hours that are not span 1.** The default N window holds 165 span-1
  hours with estimate 2, one hour after a 3-hour gap (span 3) with estimate 30,
  and the first hour collected (span null): default N is 2, the span-3 and first
  hours left out. The ladder over a turnover window of 22 span-1 hours at 2 and
  one span-3 hour at 9: the mean is 2 (44 ÷ 22), not 53 ÷ 23.
- **TD-J4, the window's edges.** Span-1 hours from h − 168 to h, with estimate 0
  at h − 168, 9 at h, and 84 of 2 and 83 of 3 between. The window is h − 167 to
  h, 168 hours: the median is 2.5, so default N is 3. A window holding h − 168,
  or leaving out h, gives 2.
- **TD-J5, items with no row.** The item has a row, sold estimate 4, in 80 of
  the 168 span-1 hours of the default N window and none in the other 88, all
  held (other items have rows there). The median counts 88 zeros and 80 fours:
  0, so default N is 1 (4 if only its own rows were counted). For the ladder,
  a turnover window of 24 span-1 hours holds rows with estimate 4 in 12 and
  none in 12: the mean is 48 ÷ 24 = 2 an hour. An hour with span 3 in which it
  has no row is left out of both.
- **TD-K, band against span.** Gone listings behind an intact one, posting hour
  unknown, `duration` null in each:
  - `SHORT` and `MEDIUM` at span 1: expired.
  - `LONG` at span 2: cancelled; at span 3: expired.
  - `VERY_LONG` at span 12: cancelled; at span 13: expired.
- **TD-L, a day.** One item over day D.
  - 24 hours held, lowest 100 except 95 at 05:00; fill price at `default_n(item,
    D 00:00)` 104.00 in 12 hours and 106.00 in 12: `lowest` 95,
    `median_fill_price` 105.00, `hours_held` 24.
  - The same day with 03:00 and 04:00 missed: `hours_held` 22, the median over
    22. 05:00 has span 3, and its flows count in the day's posted, floor and
    estimate.
  - 23:00 failed in the transform at 00:35: `dp daily` at 00:50 exits 75 and
    does not close D, nor push or delete; its retries at 01:05 and 01:20 exit
    75; the 01:35 run processes 23:00 and the 01:50 retry closes D, exit 0.
  - The transform fails every hour from 22:00 to 03:00: every retry to 03:00
    exits 75; the next night's run closes D and D + 1.
  - 06:00 to 08:00 have nothing listed: `median_fill_price` over the other 21; a
    day with nothing listed in any hour has it null.
  - The first hour collected is 14:00 on D − 1, and its flows are null. The
    hours before it are not D − 1's, so `dp daily` at 00:50 on D closes D − 1 on
    its 10 hours: `hours_held` 10, posted, floor and estimate over 15:00 to
    23:00, and exit 0 with its push and deletions (S62). Its `default_n` at
    D − 1 00:00, with no hour in the window, is 1; so is `default_n` at 14:00,
    whose only hour has span null.
  - `dp daily` after closing D: a failed bucket push exits 3 with D closed; the
    next run pushes, exit 0. A full disk before the commit exits 2 with D not
    closed.
  - **Closed-day records** (D27.9–16): a lake rebuilt from bronze with
    `item_day` restored for D − 3: D − 3 is recorded in `meta.day_closed`, its
    rows unchanged. A day with no item row in any hour is closed to no rows,
    once, with a `meta.day_closed` row. D − 40, with every hour past the hourly
    keep and never closed: one warning naming it, `days_expired_unclosed` 1, a
    `meta.day_expired` row, the run a warning with exit 0; the next night, no
    warning. A day whose 00:00 is four weeks and an hour ago but whose 23:00 is
    in the lake is closed.

- **TD-M, a live listing that changes.** Live after h10: `800 100×5`, `801
  110×4`, `802 120×3`, all first seen h9. C (h11): `800 100×7`, `801 115×4`,
  `802 125×2`.
  - 800: quantity up, intact, no event, a warning naming 800. 801: price
    changed, same quantity, intact, no event, a warning naming 801. 802: price
    and quantity changed, behind intact listings: `partly_sold`, units 1,
    `unit_price` 125, a warning naming it.
  - At h12, 800 is gone from the front: `sold`, units 7 (the quantity last
    seen); its record has `quantity` 5 and `units_sold` 7.
- **TD-N, `dp daily`'s time.** A clock of 00:50 on day D, with the lock held.
  - Retries: attempts 00:50, 01:15, 01:40, then every 25 min (a 10 min lock
    wait and the 15 min interval) while the next start is before 03:00: an
    attempt ending at 02:44:59 gives one at 02:59:59; one ending at 02:45:00
    gives none, and the last status, `75`, is the exit. Started by hand at
    00:10 the end is 02:20, not 03:00; at 01:30, 03:00 not 03:40; at 03:30 or
    22:00, one attempt.
  - The gate: the lock taken at 00:52 (33 min before 01:25) closes; at
    01:00:00 (25 min) closes; at 01:00:01 closes nothing and exits 75 with
    `DAILY_TOO_LATE_TO_CLOSE`; at 01:27 the deadline is 01:25, so it closes
    nothing; at 01:40 the deadline is 02:25, so it closes.
  - The deadline: a push that would start or wait past it does not, and each
    step left (the push, the lake's deletions and the item retry) is an error
    saying what and how many, exit 3. A close of 16 min logs
    `DAY_CLOSE_OVER_BOUND` and completes, and the run is a warning with exit 0.
    The export runs past the deadline, as do the deletion of export hour files,
    the deletion of host snapshots and the clearing of stale temporary files and
    spill folders; the export is timed, and only the daily run time limit
    bounds it: an export still running when the run reaches that limit is
    stopped, and the next run repeats it.
- **TD-O, reference.** Bodies: `501` with `sell_price` 50 and `purchase_price`
  55 (kept as 55); `502` with `purchase_price` 0 (kept as 0); `503` with
  neither (`vendor_sell_price` 0, `purchase_price` null); `504` with no name,
  class or subclass (nulls). Two 200s for 501, the later `fetched_at` winning,
  and at one `fetched_at` the later file name; a 404 after a 200 for 502 keeps
  the 200's; an item with only 404s has no row. `vendor_sells` is null in every
  row. A second rebuild with no new file writes nothing.
- **TD-P, the push.** Two new bronze files A and B and the two `daily/` files.
  A's first attempt answers 503 and its second accepts: A is in the record and
  `objects_pushed_after_retries`, a warning, exit 0. A 429 with `Retry-After:
  120` waits 120 s, not the backoff. B answers 500: B is not recorded, the
  `daily/` files are pushed, exit 3. A bronze file unreadable on the host is
  skipped likewise. Access refused (403) on A ends the push, saying how many
  were left, exit 3. The record names another bucket: nothing is taken as
  pushed, and no host snapshot is deleted.
- **TD-Q, the item fetch's end.** A fetch at :24:49 with an item left starts
  it (its 10 s timeout ends at :24:59); at :24:51 it does not, and the item is
  fetched next run. An item answering 503 three times in a run is left to the
  next run, after pausing the fetch each time.
- **TD-R, new fields.** Hour h10. Listings `1001`, `1002` and `1003`, item 2589,
  5 × 100, `LONG`. 1002 and 1003 each add `"bonus"`, and 1003's `item` adds
  `"context": 7`. Expected: `fields` is `bonus` and `item.context`, each once;
  bronze has three rows and 5.4.2's columns only; exit `0`. Without the extra
  fields there is no warning. Variants: `bonus` holding 40 bytes of text is
  ignored and the hour collected; a field `next` beside `auctions` is named
  `$.next`, and `_links` there raises none; the same field in the next hour is
  warned again.
- **TD-S, time left.**
  - Bronze h10: listings `1101` (100 × 2, `LONG`), `1102` (110 × 1,
    `EXTRA_LONG`), `1103` (120 × 1, `EXTRA_LONG`) and `1104` (130 × 1, `ULTRA`).
    One `TIME_LEFT_UNKNOWN` for h10, `values` `EXTRA_LONG` and `ULTRA`,
    `listings` 3, the values kept in bronze and silver.
  - Seeded, as TD-K: `EXTRA_LONG`, no posting hour, gone behind an intact
    listing at span 1 and at span 13 is `cancelled`, against `VERY_LONG` at span
    13, `expired`. Posted h0 and gone behind an intact listing at C = h12 is
    `expired`, `duration` 12. Gone from the front is `sold`. Reduced by 1 behind
    an intact listing is `partly_sold` 1.
  - Lengths: `A` × 32 kept; `A` × 33 a gap, `value` whole; `é` × 16 kept; `€` ×
    11 a gap; `short` kept and warned; an empty text kept and warned. `3`,
    `true`, `null`, `[]` and `{}` are `SNAPSHOT_SHAPE_CHANGED`, field
    `time_left`.
- **TD-T, numbers.** Two sound listings, then the third carrying D43's value in
  one field. `listings` is 2 in each case. `2.0`, `1e3` and `-0` are gaps,
  quoted as sent (`1e3` stays `1e3`); an `id` and an `item.id` of 0 are kept.
- **TD-U, refresh times.**
  - Collect for hour 11 of 2026-11-26, each as a fresh run, with eight hours
    held at :46:00 (a usual time of :46:00), served `last-modified` 11:46:00,
    11:56:00, 11:36:00, 11:56:01, 11:35:59, 11:00:00 and 11:31:40, each served
    as given. Served 11:10:00, five held hours raise none, six warn and none
    held raise none. A rerun in a collected hour, and a run that fails before
    the snapshot, carry no `refresh_past_hour`.
  - The usual time, in `src/collect/refresh.rs`: seven times near :46 (:46:02,
    :45:57, :46:00, :31:40, :46:01, :46:00 and :50:00), giving :46:00; an even
    count of :45:00 three times, :46:00 twice and :46:01, giving :45:30, and
    :45:00 three times, :45:01 and :46:00 twice, giving :45:00 (rounded down);
    seven times near :00 (:59:00, :59:30, :00:30, :01:00, :59:40, :00:10 and
    :00:20), giving :00:10; and an even wrap of :58:00 twice, :59:00, :01:00 and
    :02:00 twice, giving :00:00. In `dp collect`, with a usual time of :59:00 a
    refresh at :01:00 does not warn and one at :11:01 does, and a usual time at
    :00:00, :05:00 and :55:00 warns near the boundary and at :05:01, :54:59 and
    :46:00 does not.
  - BC17's cases: one held file that is not Parquet, and a bronze folder that
    cannot be listed.
  - Moves, in `dp transform`, a snapshot for each of hours 0 to the last on
    2026-11-20 at the time past it given: hours 0 to 9 at :46:00 and 10 to 23 at
    :31:40 (a lasting move: `moved` at hour 10, `ended` at hour 20 with a usual
    time of :38:50); hours 10 and 11 at :31:40 among :46:00 up to hour 14 (a
    two-hour excursion, `ended` at hour 12); hours 10 to 14 at :31:40 among
    :46:00 up to hour 19 (`ended` at hour 15); hour 10 alone at :20:00 up to
    hour 14 (an odd hour, no row); four hours at :46:00 then two at :20:00 (no
    usual time yet, no row); and hours 0 to 11, hours 10 and 11 at :31:40,
    processed first up to hour 10 and then hour 11 (one `moved` row, the same as
    in one run). A lasting move in `src/collect/refresh.rs`: 24 hours at :46:00,
    then :31:40 until the median follows, warning for 12 hours, the usual time
    then :38:50.
  - A skip and two refreshes: refreshes at 10:59:59 and 12:00:01 (hour 11 a gap,
    polled for twice, hour 12 compared with hour 10 at span 2, each of two
    listings' events dated to hour 12); refreshes at 11:05:00 and 11:50:00 in
    one hour (the second never fetched, the rerun `already collected`); and
    hours 11 at 11:05:00 and 12 at 12:05:00 held (span 1, no warning, one
    event).
  - Consecutive bronze hours: h10 10:31:40, h11 11:21:40 (50:00), h12 12:31:40
    (70:00), h13 13:31:40 (60:00), h14 14:21:39 (49:59, warns), h15 15:31:40
    (70:01, warns).
  - h20 20:59:59 then h21 21:00:00 (1 s, warns).
  - In a lake of its own, h10 held, h11 and h12 missed, h13 13:31:40 (D45.8):
    two `HOUR_MISSED` and no interval warning.
  - Daily refresh: hours held 24 apart, with the 23 between missed.
  - A rebuild of a lake that holds missed hours and an interval outside the
    expected one: the hour warnings are raised again for every hour processed.
- **TD-V, the probe**, at 12:05 with h11 the hour before.
  - No h11 file: nothing is asked.
  - h11 at 11:31:40: a `304`, a `200` at 11:31:40 and a `200` at 11:30:00 give
    none. A `200` at 11:31:41 or at 12:01:40 warns.
  - h11 at 11:00:00: a `200` at 11:49:59 warns; at 11:50:00, none.
  - h11 at 11:02:00 and a `200` at 12:02:00: none.
  - The day of the move: h11 at 11:31:40 and a `200` at 12:02:00 warn. The next
    day, h11 at 11:02:00 and a `200` at 12:02:00 give none.
  - Then: a `200` with an endless body, a `200` with no `last-modified`, a
    `503`, a `429` and a `500` (one request each), the token refused, the lock
    held, and a cached token present.
- **TD-W, items.** New answers since the last build:
  - 1301 lacks `name`; 1302's `name` is `{"en_GB": "Linen Cloth"}`;
  - 1303's `item_class` is a text; 1304 lacks `item_subclass`;
  - 1305's `sell_price` is `"50"`; 1306 lacks `purchase_price`; 1307 lacks both
    prices; 1308's `sell_price` is 12.5; 1309's `purchase_price` is -3;
  - Warnings: `name`, items 2; `item_class.name`, 1; `item_subclass.name`, 1;
    `sell_price`, 3; `purchase_price`, 3.
  - A second build with no new answer warns nothing.
  - `dp items` keeps a JSON object whole; a body that is not JSON, or is an
    array, is left to the next run.
- **TD-W2.** Seven new answers, 1311 to 1317, lacking `item_subclass`: one
  warning, `items` 7, five named, the lowest IDs whatever the order the answers
  came in.
- **TD-X, size, drops and unreadable files.** Hour h10 held with 10 listings,
  then:
  - an empty snapshot at h11, with h10 held and with no hour held: a gap; 4
    listings (under half) a gap, 5 (exactly half) kept; a first hour of 1
    listing kept; with h10 held at 100 listings, h11 of 60 is kept at a share of
    60% and a gap at 61%.
  - h11 and h12 of 3 listings: refused, `refused_in_a_row` 1 and 2, the record
    written; h13 of 3: collected with `SNAPSHOT_SHRANK`, `listings` 3,
    `previous_listings` 10, `previous_hour` h10, `run` 3, the record deleted;
    h14 of 3: kept, no warning. Variants: an hour of 10 between the small ones,
    and a missed hour between them, end the refusal run; small, empty, small,
    small keeps the fourth; an empty snapshot alone is never kept; h09 held with
    10, h10 of 3 refused, h11 of 3 refused twice, `refused_in_a_row` 2 both
    times and two entries in the record, and h12 of 3 collected as a real drop;
    a record already holding h10, h11 and h12, and h12 run again at 3: collected
    as a real drop.
  - h08 held with 10 listings, h09 missed and h10's file not Parquet: h11 of 3
    listings is refused against h08 with `PREVIOUS_HOUR_UNREADABLE`,
    `compared_with` h08; with no readable file the snapshot is kept; a folder
    where the record belongs gives `LOCAL_IO_FAILED`, and an unparseable record
    `REFUSED_RECORD_UNREADABLE`.
  - repeated IDs: one ID twice; six IDs each twice, `repeated` 6 and the lowest
    five named.
  - `dp daily` with `state/snapshot-refused.json.*.tmp` files untouched for 167
    min 1 s and for 1 s, with the record and `blizzard-token.json.tmp` as old as
    the first: only the first is removed.

**[UT] on E4**, the owner's moves, from delphside/dark-portal#7's checkboxes:

- UT1: after 24 hours of collection, pull the export, open the notebook (which
  loads `profiles.sql`) and find linen cloth and two other commodities by name
  and class.
- UT2: for those three, compare the lowest and the fill price for 20 and 200
  units with the in-game auction house within the same hour; read one depth
  ladder against the in-game listing.
- UT3: read the hourly history and flows: the sold floor never above the
  estimate, and a stopped hour shown as a gap, not a zero.
- UT4: read one completed day's summary: lowest, median fill price, posted and
  sold units.

**[TT]**, Claude's moves, from delphside/dark-portal#7's checkboxes and the
rules:

- TT1 (E5): 72 hours hourly with E5's own Blizzard client, at :35: every hour
  processed or recorded as a gap.
- TT2 (E5) *changed*: the first `dp items` asks for every item in the snapshot,
  at no more than 50 a second, with no 429, and ends by :25, the item fetch's
  end (C6, C7, C10). The next run fetches any item C6 leaves to it. The fetch
  asks for one item at a time, each waiting for the last answer, so a first
  fetch takes about 11 to 14 min. On production, the first fetch is a
  post-deployment check: no 429, finished by :25, and any item left fetched by
  the next run; a first run that exits `3` only for such items is not a failed
  deploy.
- TT3 (E5, load) *changed*: runs over TT1's 72 hours. For two of those hours
  an ad hoc session is open beside the load, with its `DP_ADHOC_MEMORY_LIMIT`
  (H7) at `200MB` so that a query of it spills without pressing the host. The
  test passes where:
  - every hourly run's `transform` and `export` together, with the run's own
    work shared across its hours, finish inside 5.4.1's hourly processing bound
    (5 min, H10);
  - the container peak of each of at least six hourly runs outside the
    session's two hours, and of one daily run, is under 1 GiB; it is the
    measure on which 5.2.7 *Ad hoc session bounds* allows 2 GiB for the two
    jobs together;
  - no run in the 72 hours reports `OUT_OF_MEMORY`;
  - every run makes the copy of the catalog (`adhoc_seconds`, AH1);
  - in each of the session's two hours, the hourly run waits for no lock the
    session holds, exits 0 and commits its hour (R12, H1), and its `transform`
    and `export` together finish inside the hourly processing bound (H10).
    Reported, not judged: those seconds against the median of the
    session-free hours.

  Beside it, reported, not judged: the spread of those steps over the
  session-free hours (their maximum divided by their median), so that the
  session's slowdown can be told from noise; per hour, `price_level_hour` and
  `listing_record` rows and bytes, projected to 4 weeks and a year against
  delphside/dark-portal#5's figures and the capacity plan; and every job's
  `total_seconds` and step seconds (TM), read against the hourly bound, the
  daily deadline and the two run time limits.
- TT4 (E5): kill a run after the bronze file and before the commit: the next run
  processes both hours, matching an uninterrupted run.
- TT5 (E5): stop the timer for two hours: the gaps are recorded, the next
  comparison has span 3, no events are dated to the missed hours. Start the run
  twice in one hour: the second does nothing.
- TT6 (E5): rebuild silver and gold from a week of bronze copied from the
  bucket, and compare with an incremental run **from that week's first hour**
  (L4); a comparison with the long-running lake would differ at the first hour.
- TT7 (E5): copy the export over SSH with `tar`, the notebook README's
  command, to another machine mid-run and read it with DuckDB: every file
  whole; the notebook's numbers equal `dp`'s.
- TT8 (E5) *changed*: `dp daily` at 00:50: `item_day` written, aged rows and
  export files deleted, bronze and `daily/` pushed to a test bucket and host
  snapshot files deleted, item files kept; again with `DP_BUCKET` empty. Hold
  the lock across 00:50: `dp daily` itself retries every 15 min after each
  attempt ends, none starting at or after 03:00, and its unit, with
  `Restart=no`, shows the last attempt's status; a close attempt made late in
  the window closes nothing and exits 75 (H8, DL).
- TT9 (E5): a wrong client secret exits 2; a Blizzard outage past the retry
  window exits 75 with the hour recorded as a gap.
- TT10 (E6) *changed*: deploy by the rehearsal path of delphside/dark-portal#11
  *MAIN PROJECT: Development, release and environments* from production's
  level, and the next hourly run lands. Then, with *H* the hour whose :35 run
  is missed, around the kernel reboot of delphside/infrastructure#53 *Reboot
  Dark Portal hosts onto kernel 7.0.0-1021*:
  1. Claude stops the hourly timer before *H*:35 and leaves it enabled.
  2. The owner reboots the host between *H*+1:01 and *H*+1:12, and the boot
     starts the timer again.

  It passes where:
  - the missed run starts by itself during the boot, with no Docker or network
    error, exits 0 and collects *H*;
  - the *H*+1:35 run exits 0 and commits *H*+1;
  - neither hour has a gap recorded (S57).

  Where the reboot falls at another minute, Claude starts the timer by hand
  between *H*+1:01 and *H*+1:12, in place of the boot starting it, and TT10
  passes where:
  - the run started by hand meets the three conditions above;
  - the first hourly run after the reboot exits 0;
  - the result records that a start during the boot was not shown.
- TT11 (E5) *changed*, the units (U1): `systemctl list-timers 'dp-*'` shows
  three timers, the hourly and daily with the :35 and 00:50 UTC starts and
  persistence, and the probe's at 12:05 UTC, not persistent (its timer's
  `Persistent` is `no`); all three services show `Restart=no`; `RuntimeMaxSec`
  is 55 min, 165 min and, for the probe, 5 min, as 5.4.1's settings derive them;
  with the host down across 12:05, no probe runs until the next day's 12:05
  (D49.2, D49.4); a run started by hand while its job is live exits 75, with the
  live run going on; with the lock file missing it exits 2; a run by hand with a
  stopped container holding the job's name exits 2; a run stopped at its limit
  shows `failed` and the next timer start repeats what it left, a daily export
  stopped part-way included (D32.10); `DP_ENV_FILE` naming no environment exits
  2.
- TT12 (E5) *changed*, DuckLake over its SQLite catalog, which [AUTO] does not
  run: the lake attaches and its migrations run, from empty and from the
  previous version; an hour commits across every table it writes, and a failure
  part-way rolls back whole (O23); a `DELETE` with no `WHERE` empties a table;
  snapshot expiry removes exactly the snapshots whose time is before the bound,
  except the latest, so those on the bound's date after its time stay, and the
  file clean-up then deletes the files no remaining snapshot holds (K1, D24.5,
  D24.6); a file clean-up that failed is repeated by the next night's run,
  whether or not that run deletes a row (K1, D24.6). With TT12, Claude runs
  the Rust test
  `daily::expiry::tests::a_ducklake_on_sqlite_expires_only_the_snapshots_older_than_the_keep`
  (K1, D24.5) by hand, where `examples/install_extensions.rs` has installed
  DuckDB's extensions, as CI skips it.
- TT13 (E5): `dp probe` against Blizzard, from delphside/dark-portal#7's
  checkbox. It records whether the conditional request is answered `304` or a
  full `200`. Either, with nothing newer, is a run with no warning and exit `0`.
  The `If-Modified-Since` sent equals the collected `last-modified`. A `200`
  costs a connection, not the snapshot's download: the probe reads the
  response's headers only, and no body bytes, checked by counting the bytes
  received, against the snapshot's roughly 28 MB. This passes where all of that
  holds, and fails otherwise.
- TT14 (E5) *changed*: over TT1's 72 hours, reported, not judged. It lists each
  hour's `refresh_past_hour` and the usual refresh time then, the interval
  between hours that follow one another against the expected refresh interval,
  and every `REFRESH_TIME_MOVED`, `REFRESH_NEAR_HOUR_BOUNDARY`,
  `REFRESH_HISTORY_UNREADABLE` and `reference.refresh_move` row, since 5.4.1
  reviews the interval, the tolerance and the margin once bronze holds refresh
  times. It also lists every warning or fatal code of 5.2.5's table that was
  raised, each explained by Claude.
- TT15 (E5), the ad hoc session (R12), which only a real lake and host show
  (5.3.2's list of what only E5 shows). It passes where all of these hold, and
  fails otherwise:
  - DuckLake attached `READ_ONLY` against the session's copy over the live files
    answers a read and refuses a write (D62.1);
  - *changed*: with external access off, the session reads the lake's Parquet
    files, in more than one transaction, and spills, and refuses a file outside
    its folders, a `LOAD` of `httpfs`, which is not loaded, an `ATTACH` of a
    file outside its folders and a `SET memory_limit` after the lock, while an
    `ATTACH ':memory:'` works (D62.2); where
    any of these fails, the item fails, and Claude takes it to the owner, since
    AH5 and D59.2 change with his answer;
  - a runaway query is stopped by the container, exit `70`, while an hourly run
    started meanwhile carries on to exit `0` (D62.3);
  - *changed*: with the host's memory pressed inside delphside/dark-portal#65's
    `dp.slice`, once it is installed, the kernel kills the session, not a job (D62.4);
  - *changed*: a session left open and idle past 167 min across a daily run
    keeps its folder and still answers, while a killed session's stale folder
    is removed (D62.5, AH3, AH9);
  - a session opened at one hour, having noted the latest hour in `processed`,
    still answers the same when queried again after the next hour's run has
    renamed a new shared copy in, and a new session sees the new hour (D62.6;
    5.2.7 *The ad hoc copy*, AH8);
  - after `.open :memory:` the session has external access back on and the
    limits back at DuckDB's defaults, while the container's bounds still hold:
    no network, a read-only root, the two read-only folders (data and bronze)
    readable only, and the spill folder, `/tmp` and `/dev/shm` the only places
    written (D62.10, AH5); this shows what the container, not DuckDB, bounds,
    and where a bound fails the item fails and Claude takes it to the owner.

  Reported, not judged (D62.7 to D62.9): `dp daily`'s peak memory with its two
  DuckDB instances during the item retry, the session's spill on a year's
  profile against the 5 GB of the host's disk kept for spill, and the copy's
  time and size on the real catalog against the 0.4 s of a 300 MB file. They are
  reported to the owner.

The restore's steps and its drill are in delphside/dark-portal#38 *Restore Dark
Portal after a lost host*. BK is tested here for what reaches the bucket and
stays there (S46, TT8, PD6), and the rebuild from bronze by L4 (S47, TT6).

**[PD]**, from the export the owner pulls and what he reads, since production
reads are his; one per row of delphside/dark-portal#7's post-deployment checks:

- PD1 (R1): the owner compares three commodities' lowest and fill price with the
  in-game auction house within the same hour.
- PD2 (R2): after a week, every hour collected has an `item_hour`, a missed hour
  is a gap, and each completed day has an `item_day`; the 4-week keep is checked
  after 4 weeks.
- PD3 (R7): one commodity's ladder matches the in-game units at each price
  within the hour, and shows hours of depth.
- PD4 (R8v): every hour shows the sold floor and estimate for each item, the
  floor never above the estimate.
- PD5 (gaps; H3, P10): every `meta.gap` row in the first week is explained:
  the owner lists them with the runs' logs, and Claude matches each.
- PD6 (keeps; R2, K2, BK): the owner reads the bucket's lifecycle rules and
  lists host bronze, and gives Claude the result: the rule on `bronze/` is
  1 year, `daily/` has none, and host bronze holds no snapshot file older than
  7 days.
- PD7 (R11): every `WARN` line, and every fatal code of 5.2.5's *When
  Blizzard's response changes*, in the first week is explained: the owner lists
  them from the journal, and Claude matches each to its cause.

## 9. Test names

All of these are **[AUTO]**, except where an entry says otherwise.

### Events and lifecycle

- `new_id_not_live_is_posted_certain`
- `new_id_at_or_below_highest_live_id_is_posted_and_logged_as_a_warning`
- `new_id_above_highest_live_id_is_no_warning_even_below_one_ended`
- `ended_id_reappearing_is_logged_and_left_out`
- `quantity_drop_is_a_certain_partial_sale_of_the_drop`
- `quantity_drop_behind_an_intact_listing_is_a_sale_logged_as_a_warning`
- `listing_gone_from_the_front_is_sold_inferred`
- `every_gone_listing_is_sold_when_none_is_intact`
- `gone_listing_writes_exactly_one_event_and_no_unsold_row`
- `listing_gone_behind_a_cheaper_intact_listing_carries_no_tie`
- `listing_gone_behind_a_same_price_listing_from_another_snapshot_carries_no_tie`
- `listing_gone_behind_a_same_price_listing_from_its_snapshot_carries_a_tie`
- `tie_needs_every_intact_listing_ahead_to_share_its_price_and_snapshot`
- `sold_listing_never_carries_a_tie`
- `expiry_matches_when_posting_plus_duration_is_the_current_hour` (12, 24, 48)
- `expiry_matches_at_the_window_start_current_hour_minus_span`
- `posting_plus_duration_before_the_window_is_cancelled`
- `posting_plus_duration_after_the_current_hour_is_cancelled`
- `expiry_records_the_shortest_matching_duration`
- `unknown_posting_hour_expires_on_a_short_or_medium_band`
- `long_band_is_cancelled_at_span_2_and_expired_at_span_3`
- `very_long_band_is_cancelled_at_span_12_and_expired_at_span_13`
- `intact_listing_adds_a_history_row_and_no_event`
- `events_after_missed_hours_are_dated_to_the_current_hour_with_their_span`
- `missing_bronze_hours_are_recorded_as_gaps_by_the_transform`
- `gap_is_written_in_the_later_hours_transaction`
- `latest_hour_not_yet_collected_is_no_gap` (*changed*: asserts the hour's
  severity is ok, so no `HOUR_MISSED`; D46.3)
- `listing_first_seen_after_a_gap_has_no_posting_hour_or_queue_at_posting`
- `first_snapshot_writes_live_listings_and_no_events`
- `first_hour_is_held_with_prices_and_depth_and_null_flows_and_span`
- `queue_orders_by_price_then_newest_id_first`
- `fronts_are_judged_per_item`
- `queue_place_counts_units_ahead_and_at_or_below`
- `ended_listing_writes_its_record_and_removes_its_live_rows`
- `listing_record_counts_units_sold_over_its_life`
- `undercut_counts_higher_ids_at_a_lower_price_still_listed`
- `quantity_rise_on_a_live_id_is_intact_with_no_event_and_a_warning`
- `price_change_on_a_live_id_is_kept_with_no_event_and_a_warning`
- `quantity_drop_at_a_changed_price_is_a_sale_at_the_new_price`
- `units_sold_of_a_raised_listing_can_exceed_its_first_quantity`
- `partly_sold_event_is_priced_at_the_listings_current_price`
- `sold_event_carries_the_quantity_last_seen`
- `reappearing_id_above_the_highest_live_id_is_logged_and_left_out`
- `reappearing_id_takes_no_place_in_any_queue`
- `only_an_expired_or_cancelled_event_can_carry_a_tie`

### Collection

- `snapshot_hour_is_the_utc_hour_starting_of_last_modified`
- `collect_in_a_collected_hour_exits_0_without_a_request`
- `current_hour_is_fixed_when_collect_starts`
- `run_inside_the_previous_hours_retry_window_collects_that_hour`
- `run_after_the_previous_hours_retry_window_collects_its_own_hour`
- `collect_polls_without_the_lock_and_takes_it_only_to_rename`
- `stale_snapshot_is_polled_every_2_minutes_until_it_refreshes`
- `snapshot_unrefreshed_by_25_past_exits_75_and_writes_nothing`
- `last_modified_in_the_hour_after_the_current_one_exits_75_as_a_gap`
- `last_modified_two_or_more_hours_ahead_exits_2`
- `missing_last_modified_exits_70`
- `snapshot_403_or_404_exits_2`
- `snapshot_400_or_an_unlisted_status_exits_70`
- `cached_token_is_reused_with_more_than_the_margin_left`
- `token_is_renewed_at_or_inside_the_margin`
- `cached_token_refused_once_takes_a_new_token`
- `new_token_refused_after_a_cached_one_exits_2`
- `refused_client_secret_exits_2`
- `snapshot_lands_in_its_hours_bronze_file_by_rename`
- `blip_cleared_by_retry_exits_0_with_a_warning`
- `timeout_429_502_503_504_until_25_past_exits_75`
- `retry_backoff_doubles_from_30_seconds_to_5_minutes`
- `retry_after_is_honoured`
- `snapshot_request_times_out_at_60_seconds_others_at_10`
- `blizzard_500_exits_70_and_writes_nothing`
- `unusable_body_exits_70_and_leaves_no_bronze_file` (*changed*: also asserts
  `SNAPSHOT_BODY_UNUSABLE`; D11.6, D42.9)
- `full_disk_exits_2_and_leaves_no_partial_file`
- `unwritable_data_folder_file_exits_2`
- `items_new_to_bronze_are_fetched_raw_once`
- `failed_item_lookup_exits_3_and_is_retried_next_run`
- `item_lookup_401_takes_a_new_token_once_and_asks_again`
- `item_lookup_refused_new_token_exits_3_and_is_fetched_next_run`
- `item_lookup_400_403_408_500_or_unreadable_is_fetched_next_run`
- `item_blip_pauses_the_whole_fetch_and_sends_the_item_to_the_back`
- `item_is_asked_at_most_three_times_in_a_run`
- `item_fetch_starts_no_request_that_could_end_after_25_past`
- `items_run_alone_with_unreadable_bronze_stops_before_its_first_request`
- `status_408_is_unexpected_and_not_a_blip`
- `unreachable_blizzard_is_a_blip`
- `item_404_is_recorded_with_its_status_and_logged_as_a_warning`
- `item_whose_latest_response_is_404_is_not_asked_again_hourly`
- `profile_shows_the_item_id_until_its_response_arrives`
- `item_fetch_is_paced_at_50_a_second`
- `secret_never_appears_in_logs_bronze_or_export`

### Changes to Blizzard's responses

These are the built names. A name in two modules is given with both paths; a
condition marked partial is covered in part, and says what is left.

**D38:**

- `known_fields_only_give_a_report_with_no_warning` (D38.1, D44.8, D51.4)
- `known_fields_only_gather_none` (D38.1)
- `unknown_listing_field_is_logged_by_name` (D38.2 to D38.6, D51.1: asserts
  `SNAPSHOT_FIELD_NEW`, `buyout` and `item.bonus` each once, exit 0, the file
  there with two rows)
- `unknown_listing_fields_are_gathered_by_name_once_each` (D38.3 to D38.5)
- `a_change_that_lasts_repeats_its_warning_every_hour` (D38.7, D44.9)
- `an_unknown_fields_long_text_is_ignored_and_the_hour_collected` (D38.8)
- `an_empty_time_left_is_kept_and_an_unknown_fields_value_is_not_bounded`
  (D38.8, D39.16)
- `a_new_field_beside_auctions_is_named_with_its_path_and_links_are_known`
  (D38.9)
- `a_new_field_at_the_top_level_is_named_with_its_path_and_links_are_known`
  (D38.9)

**D39:**

- `a_snapshot_of_known_bands_warns_of_no_time_left` (D39.1)
- `time_left_not_a_band_is_collected_as_given` (D39.2)
- `a_time_left_that_is_not_a_band_is_kept_as_given_and_text_beyond_the_longest_is_not`
  (D39.2, D39.6, D39.7, D43.1)
- `time_left_not_a_band_is_processed_kept_as_given_and_warned_with_the_value`
  (D39.3, D39.15, D51.1)
- `unknown_time_left_is_warned_once_an_hour_with_its_values_and_listings`
  (D39.4)
- `time_left_values_are_distinct_and_sorted_and_listings_is_a_count` (D39.4)
- `time_left_in_another_case_is_not_a_band` (D39.5)
- `text_beyond_the_longest_is_a_gap_and_the_longest_is_kept` (D39.6, D39.7)
- `the_longest_text_is_counted_in_bytes_and_a_value_is_quoted_up_to_64_characters`
  (D39.8, D43.9)
- `a_time_left_that_is_not_text_is_a_shape_change` (D39.9)
- `unknown_time_left_with_no_posting_hour_is_cancelled_where_very_long_expires`
  (D39.10)
- `gone_behind_an_intact_listing_expires_only_where_its_band_shows_it_could`
  (D39.10, D39.14)
- `unknown_time_left_with_a_posting_hour_expires_by_its_duration` (D39.11)
- `unknown_time_left_gone_from_the_front_is_the_estimate_and_never_the_floor`
  (D39.12, D39.14)
- `unknown_time_left_reduced_is_a_partial_sale` (D39.13)
- `an_empty_time_left_is_not_a_band_and_is_kept_and_warned` (D39.16)

**D40, D41 and D42:**

- `a_needed_field_missing_or_of_another_kind_is_a_shape_change_naming_its_path`
  (D40.1 to D40.6, D41.1 to D41.5, D42.3, D42.5, D42.6: all six paths)
- `snapshot_missing_a_needed_field_is_a_gap_with_its_own_code_exit_70` (D40.1 to
  D40.6 through the run for `quantity` and `time_left`, D40.8)
- `a_shape_change_counts_the_listings_read_before_it` (D40.7)
- `a_body_that_is_json_but_not_an_object_is_a_shape_change_at_the_root` (D40.7,
  D42.8, D42.9: in `src/collect/snapshot.rs` and in `src/collect/tests.rs`,
  where not JSON and cut off are asserted)
- `each_hour_missed_is_warned_and_the_run_exits_0` (D40.9, partial: the
  transform's half; D46.1, D46.2)
- `hourly_runs_items_transform_and_export_after_any_collect_result` (D40.10,
  partial: collect is stubbed, so no real shape change runs under `dp hourly`)
- `hourly_exits_with_collects_status_where_it_is_not_0` (D40.10, partial for the
  same reason: collect is stubbed)
- `every_needed_number_of_another_kind_is_a_shape_change` (D41.1 to D41.5)
- `text_where_a_number_is_needed_is_a_shape_change_whatever_its_length` (D41.6)
- `text_beyond_the_longest_where_a_number_is_needed_is_a_shape_change` (D41.6)
- `a_changed_structure_is_a_shape_change_at_its_path` (D42.1, D42.2, D42.4 to
  D42.7)
- `snapshot_structure_changed_is_a_gap_naming_the_path` (D42.3, D42.5)
- `a_body_the_parser_cannot_use_is_a_format_error` (D42.9)
- `an_empty_auctions_list_parses_to_no_listings_and_the_hour_check_refuses_it`
  (D42.10: the parse half, the refusal being D52.1 and D52.2)
- `two_faults_in_one_body_report_the_first_in_stream_order` (D42.11)

**D43:**

- `a_value_the_column_cannot_hold_is_an_unexpected_value_with_the_field_and_count`
  (D43.2 to D43.6, D43.10)
- `snapshot_value_the_column_cannot_hold_is_a_gap_with_the_value_exit_70` (D43.2
  to D43.4, D43.10)
- `ids_are_kept_at_their_columns_edges_and_not_beyond` (D43.5, D43.6)
- `a_number_written_with_a_fraction_or_an_exponent_is_a_decimal_and_minus_zero_is_negative`
  (D43.7)
- `a_decimal_or_minus_zero_in_a_listing_makes_the_hour_a_gap` (D43.7)
- `an_id_or_an_item_id_of_zero_is_kept` (D43.8)
- `an_id_or_item_id_of_zero_is_collected` (D43.8)
- `a_long_value_is_quoted_cut_short` (D43.9)

**D44 to D46:**

- `refresh_further_than_the_tolerance_from_the_usual_time_warns_and_exactly_it_does_not`
  (`src/collect/tests.rs`; D44.1 to D44.9)
- `every_warning_of_a_run_is_listed_on_its_report` (D44.9, D51.1)
- `collect_in_a_collected_hour_has_no_refresh_time_and_raises_no_warning`
  (D44.10)
- `a_run_that_fails_reports_no_refresh_time` (D44.10, D44.11)
- `the_time_between_last_modified_not_about_an_hour_warns_the_refresh_interval_changed`
  (D45.1 to D45.5, D45.9)
- `interval_of_one_second_between_consecutive_hours_warns` (D45.6)
- `the_first_hour_collected_has_no_refresh_interval_to_judge` (D45.7)
- `interval_is_not_judged_across_a_missed_hour` (D45.8)
- `a_daily_refresh_shows_as_each_hour_missed_and_no_interval_warning` (D45.8,
  D46.4)
- `a_rerun_after_the_gap_is_recorded_raises_no_hour_missed_again` (D46.5)
- `a_rebuild_raises_the_hour_warnings_again_for_every_hour_it_processes` (D46.6)

**D63 to D68:**

- `the_usual_time_is_learned_from_the_last_24_held_hours_and_no_more`
  (`src/collect/tests.rs`; D63.7)
- `an_unreadable_file_among_the_last_24_lessens_the_count_and_no_older_hour_takes_its_place`
  (`src/collect/tests.rs`; D63.7, D66.1)
- `a_usual_time_is_learned_only_from_the_least_history`
  (`src/collect/tests.rs`; D63.1, D10.2: 11:10:00, 11:00:00 and 11:59:59)
- `fewer_than_the_least_history_learn_nothing_and_the_least_does`
  (`src/collect/refresh.rs`; D63.1)
- `the_usual_time_is_the_median_of_an_odd_count` (`src/collect/refresh.rs`;
  D63.2)
- `an_even_count_has_the_time_half_way_between_its_two_middle_times`
  (`src/collect/refresh.rs`; D63.3)
- `the_order_the_times_come_in_does_not_matter` (`src/collect/refresh.rs`;
  D63.4)
- `minutes_wrap_round_the_hour` (`src/collect/refresh.rs`; D63.5)
- `the_time_is_judged_on_the_circle_of_the_hour` (`src/collect/tests.rs`; D63.5)
- `exactly_the_tolerance_is_as_expected_and_a_second_over_moved`
  (`src/collect/refresh.rs`; D44.1 to D44.5)
- `a_lasting_move_warns_until_the_median_follows_it` (`src/collect/refresh.rs`;
  D64.1)
- `a_usual_time_within_the_margin_of_the_hour_is_near_its_boundary`
  (`src/collect/refresh.rs`; D65.1)
- `a_usual_time_near_the_hour_boundary_warns_the_margin_itself_included`
  (`src/collect/tests.rs`; D65.1 to D65.3)
- `a_held_hour_whose_refresh_cannot_be_read_is_skipped_and_warned_of`
  (`src/collect/tests.rs`; D66.1)
- `a_bronze_folder_or_duckdb_that_cannot_be_read_is_warned_of_not_hidden`
  (`src/collect/tests.rs`; D66.2)
- `an_earlier_hour_whose_refresh_cannot_be_read_is_warned_of_by_the_hour_that_missed_it`
  (`src/transform/tests.rs`; D66.3)
- `only_the_hours_the_usual_time_is_learned_from_count_as_unread`
  (`src/transform/tests.rs`; D66.4)

- `a_lasting_move_is_recorded_as_moved_and_ended_when_the_usual_time_follows_it`
  (`src/transform/tests.rs`; D67.1)
- `a_move_that_returns_before_the_median_follows_is_recorded_as_moved_and_ended`
  (`src/transform/tests.rs`; D67.2)
- `one_odd_hour_is_not_a_move` (`src/transform/tests.rs`; D67.3)
- `a_two_hour_excursion_that_returns_is_recorded_as_moved_and_ended`
  (`src/transform/tests.rs`; D67.2)
- `a_move_is_recorded_only_where_a_usual_time_was_learned_before_it`
  (`src/transform/tests.rs`; D67.4)
- `a_move_is_recorded_once_when_the_hours_are_processed_over_several_runs`
  (`src/transform/tests.rs`; D67.5)
- `export_writes_nothing_where_nothing_is_new` (`src/export/tests.rs`; D67.6)
- `no_committed_hour_writes_no_hour_file_and_the_other_files`
  (`src/export/tests.rs`; D67.6)
- `daily_pushes_item_day_item_and_refresh_move_to_the_bucket`
  (`src/daily/tests.rs`; D67.7)
- `a_refused_refresh_move_is_that_objects_error_and_the_rest_are_pushed`
  (`src/daily/tests.rs`; D67.7)
- `a_refresh_that_skips_the_hour_polls_until_it_comes_and_the_hour_is_a_gap`
  (`src/collect/tests.rs`; D68.1)
- `a_skipped_hour_is_a_gap_and_the_next_compares_with_the_hour_before_it`
  (`src/transform/tests.rs`; D68.2)
- `a_second_refresh_inside_a_collected_hour_is_never_fetched`
  (`src/collect/tests.rs`; D68.3)
- `two_refreshes_in_one_hour_leave_one_snapshot_and_the_next_hour_has_span_1`
  (`src/transform/tests.rs`; D68.3)

**D50 and D51:**

- `a_field_the_body_lacks_is_warned_by_path_and_left_null_without_failing_the_item`
  (D50.1)
- `each_path_of_another_type_is_null_and_warned_while_the_item_is_kept` (D50.2,
  REF)
- `a_field_of_another_type_is_warned_as_missing` (D50.2)
- `an_item_with_many_answers_lacking_a_field_names_the_first_few_and_all_in_the_count`
  (D50.3)
- `the_five_lowest_item_ids_are_named_whatever_the_order_they_came_in` (D50.3)
- `an_item_lacking_two_paths_is_warned_once_for_each_path` (D50.4)
- `an_answer_is_warned_of_once_and_again_only_where_a_newer_one_lacks_the_field`
  (D50.5)
- `a_body_with_every_field_warns_of_none` (D50.5)
- `a_404_is_no_answer_and_raises_no_missing_field` (D50.6)
- `an_item_field_missing_leaves_the_transform_exit_0_and_the_hours_committed`
  (D50.7)
- `a_json_object_is_kept_whole_whatever_its_fields` (D50.8)
- `a_body_that_cannot_be_read_waits_for_the_next_run` (D50.8)
- `warnings_make_an_ok_report_a_warning_that_lists_them_and_exits_0` (D51.1)
- `hourly_lists_the_warnings_of_every_step_and_exits_0` (D51.2)
- `hourly_with_a_failed_step_keeps_its_failure_and_still_lists_the_warnings`
  (D51.3)
- `warnings_leave_a_failed_report_as_it_failed` (D51.3, D51.4)
- `a_code_raised_twice_is_named_once_and_each_warning_is_kept` (D51.5)

### Tiny and repeated-ID snapshots

D53.5 is `an_hour_that_is_not_what_its_file_says_is_refused`, in
`src/transform/tests.rs`, under *Scheduling and the hourly run*. D54 and D55 are
proposed, G63.

- `an_empty_snapshot_is_a_gap_whether_or_not_an_earlier_hour_is_held`
  (`src/collect/tests.rs`; D42.10, D52.1, D52.2, D52.6, D52.9)
- `an_empty_snapshot_with_an_earlier_hour_is_a_gap_exit_70`
  (`src/collect/snapshot.rs`; D52.1)
- `an_empty_snapshot_with_no_earlier_hour_is_still_a_gap`
  (`src/collect/snapshot.rs`; D52.2)
- `a_snapshot_just_under_the_share_is_a_gap_and_exactly_the_share_is_kept`
  (`src/collect/snapshot.rs`; D52.3)
- `a_snapshot_under_half_the_last_held_hour_is_a_gap_and_half_is_kept`
  (`src/collect/tests.rs`; D52.3, D52.6)
- `a_tiny_first_hour_is_kept` (`src/collect/snapshot.rs`; D52.4)
- `a_tiny_first_hour_is_collected` (`src/collect/tests.rs`; D52.4)
- `a_changed_setting_moves_the_threshold_and_the_message_quotes_it`
  (`src/collect/snapshot.rs`; D52.5)
- `the_snapshot_is_compared_with_the_latest_hour_held_whatever_hours_were_missed`
  (`src/collect/tests.rs`; D52.7)
- `a_newer_file_than_the_hour_collected_is_not_a_yardstick`
  (`src/collect/tests.rs`; D52.8)
- `one_repeated_auction_id_is_a_gap_naming_it` (`src/collect/snapshot.rs`;
  D53.1)
- `several_repeated_ids_are_counted_and_the_lowest_five_named`
  (`src/collect/snapshot.rs`; D53.2)
- `no_repeated_id_keeps_the_hour` (`src/collect/snapshot.rs`; D53.3)
- `a_repeated_auction_id_is_a_gap_with_its_own_code_and_nothing_is_written`
  (`src/collect/tests.rs`; D53.4)
- `the_third_small_hour_in_a_row_is_kept_as_a_real_drop_and_is_the_new_yardstick`
  (`src/collect/tests.rs`; D54.1 to D54.3)
- `an_hour_of_normal_size_or_a_missed_hour_ends_the_run`
  (`src/collect/tests.rs`; D54.4, D54.5)
- `an_empty_snapshot_is_never_kept_as_a_real_drop` (`src/collect/tests.rs`;
  D54.6)
- `an_empty_hour_is_stepped_over_and_neither_counts_nor_ends_the_run`
  (`src/collect/tests.rs`; D54.7)
- `a_rerun_of_a_refused_hour_keeps_the_run_before_it` (`src/collect/tests.rs`;
  D54.8, D54.10)
- `an_hour_refused_twice_still_counts_once_towards_a_real_drop`
  (`src/collect/tests.rs`; D54.9)
- `a_rerun_that_reaches_the_run_is_kept_as_a_real_drop` (`src/collect/tests.rs`;
  D54.12)
- `the_run_before_an_hour_ends_at_the_hour_before` (`src/collect/refused.rs`;
  D54.1, D54.5)
- `a_rerun_takes_the_entries_before_its_hour_as_its_run`
  (`src/collect/refused.rs`; D54.8)
- `a_rerun_steps_over_an_empty_hour_before_it_and_not_its_own`
  (`src/collect/refused.rs`; D54.7, D54.8)
- `an_older_hour_rerun_after_later_entries_drops_them`
  (`src/collect/refused.rs`; D54.11)
- `an_unreadable_latest_file_falls_back_to_the_one_before_with_a_warning`
  (`src/collect/tests.rs`; D55.1, D55.3 for a kept hour)
- `with_no_readable_earlier_file_there_is_no_yardstick` (`src/collect/tests.rs`;
  D55.2)
- `opening_duckdb_failing_while_reading_the_previous_hour_is_its_own_failure`
  (`src/collect/tests.rs`; D55.4)
- `a_record_that_cannot_be_written_fails_the_run_as_local_io_failed`
  (`src/collect/tests.rs`; D56.1, D55.3 for a refused hour)
- `a_record_that_cannot_be_read_is_a_warning_and_the_run_starts_again`
  (`src/collect/tests.rs`; D56.2)
- `daily_removes_a_stale_temporary_file_of_the_refused_record_and_keeps_a_young_one`
  (`src/daily/tests.rs`; D56.3)

### The refresh probe

**D47:**

- `no_snapshot_of_the_hour_before_is_nothing_to_compare_and_asks_blizzard_nothing`
  (D47.1)
- `nothing_newer_is_a_run_with_no_warning` (D47.2, D47.3: every probe test
  answers only a request whose `If-Modified-Since` equals the collected time)
- `a_server_that_ignores_the_condition_and_gives_the_same_time_is_not_newer`
  (D47.4)
- `a_snapshot_newer_by_less_than_about_an_hour_warns_and_one_newer_by_about_an_hour_does_not`
  (D47.4 to D47.7: 1 s, 30:00 and 49:59 warn; 50:00, 60:00 and the move to :02
  do not; the day of the move and the next day)
- `a_200_whose_body_never_ends_is_dropped_unread_and_the_probe_completes`
  (D47.8)
- `a_snapshot_refreshed_since_warns_refresh_more_often_with_both_times` (D47.9)
- `the_probe_carries_nothing_but_its_own_warnings_and_names_each_code_once`
  (D47.9)
- `a_200_with_no_last_modified_is_a_failed_probe` (D47.10)

**D48:**

- `a_bronze_file_that_cannot_be_read_is_a_warning_and_asks_blizzard_nothing`
  (D48.1)
- `a_refused_token_is_a_warning_too` (D48.2: a 401)
- `a_token_endpoint_that_cannot_be_reached_is_a_failed_probe_with_exit_0`
  (D48.2: the endpoint unreachable)
- `whatever_it_meets_is_a_warning_and_never_a_failure` (D48.3 for a 500 and a
  503, D48.8 for those and a 403, D47.10 for no header)
- `blizzard_not_answering_is_a_warning` (D48.3: a timeout)
- `blizzard_that_cannot_be_reached_is_a_failed_probe_with_exit_0` (D48.3:
  Blizzard unreachable)
- `a_failed_request_is_not_retried_and_a_blip_is_the_same_warning` (D48.3 for a
  503, a 429 and a 500: one request, no backoff)
- `the_probes_requests_take_the_other_timeout_and_never_the_snapshots` (D48.4)
- `the_probe_writes_no_bronze_takes_no_lock_waits_for_none_and_caches_no_token`
  (D48.5, D48.6, D48.7)
- `a_cached_token_is_neither_used_nor_changed_and_the_data_folder_is_untouched`
  (D48.6, D48.7)
- `a_probe_that_ran_ends_with_its_total_seconds_on_the_final_line` (D48.9)
- `each_command_stops_on_a_missing_setting_as_fundamental` (D48.9: every
  command's final line)

### Scheduling and the hourly run

- `writing_subcommand_waits_for_the_lock_up_to_10_minutes`
- `writing_subcommand_exits_75_when_the_lock_wait_runs_out`
- `persons_transform_waits_for_the_hourly_runs_lock`
- `hourly_holds_the_lock_from_the_rename_through_export`
- `hourly_takes_the_lock_for_items_where_collect_took_none`
- `hourly_skips_later_steps_and_exits_75_where_the_lock_is_held_past_the_wait`
- `hourly_exits_collects_status_where_the_lock_is_held_and_collect_failed`
- `hourly_runs_collect_items_transform_export_in_order`
- `hourly_runs_items_transform_and_export_after_any_collect_result`
- `hourly_exits_with_collects_status_where_it_is_not_0`
- `hourly_exits_3_where_collect_succeeded_and_a_later_step_failed`
- `transform_catches_up_every_bronze_hour_in_order`
- `failed_transform_hour_rolls_back_whole_and_hourly_exits_3`
- `next_run_reprocesses_a_failed_hour`
- `reprocessing_a_committed_hour_changes_nothing`
- `gold_hour_takes_prices_from_live_listings_and_flows_from_events`
- `hour_processed_over_5_minutes_is_logged_as_a_warning`
- `hour_processed_in_5_minutes_or_less_logs_no_warning`
- `transform_and_export_of_an_hour_are_judged_together_against_5_minutes`
- `runs_own_work_counts_against_the_bound_shared_across_its_hours`
- `transform_run_alone_counts_its_own_time_against_the_bound`
- `export_run_alone_counts_its_own_time_against_the_bound`
- `invalid_bronze_hour_stops_the_transform_with_exit_70_keeping_earlier_hours`
  (*changed*: no unknown time left case; H11)
- `an_hour_that_is_not_what_its_file_says_is_refused` (`src/transform/tests.rs`;
  D53.5, D17.8, H11)
- `unreadable_bronze_hour_stops_the_transform_with_exit_70`
- `every_job_reports_total_seconds_and_its_step_seconds`
- `daily_reports_attempts_and_its_step_seconds`
- `hourly_with_the_lock_held_past_the_wait_reports_only_collect_seconds_and_the_total`
- `daily_after_its_close_reports_all_seven_step_seconds_and_attempts_for_a_step_skipped_or_left`
- `daily_ending_before_its_close_reports_only_the_total_and_attempts`

### The ad hoc session

The copy's Rust tests and the launcher's bats tests carry H1's and H7's ad hoc
half and O43, which closes G60. The bats names are the tests' own
titles, in `deploy/tests/dp-adhoc.bats`. D62 is TT15's alone.

**The copy**, Rust:

- `the_ad_hoc_copy_is_written_after_the_commit_and_matches_the_catalog`
  (`src/hourly/tests.rs`; D57.1; AH1, H0, TM)
- `the_ad_hoc_copy_is_replaced_whole_and_one_copy_is_left_with_no_temporary`
  (`src/hourly/tests.rs`; D57.2; AH1)
- `a_failed_ad_hoc_copy_is_a_warning_the_hour_succeeds_and_the_old_copy_stays`
  (`src/hourly/tests.rs`; D57.4 to D57.6; AH2)
- `with_no_catalog_there_is_nothing_to_copy_and_no_warning`
  (`src/hourly/tests.rs`; D57.3; AH1)
- `daily_refreshes_the_ad_hoc_copy_after_its_expiry_and_a_failed_copy_only_warns`
  (`src/daily/tests.rs`; D58.1, D58.2; AH1, AH2, DL, TM)
- `daily_removes_a_stale_temporary_file_of_the_ad_hoc_copy_and_keeps_the_copy`
  (`src/daily/tests.rs`; D58.3; AH3)
- `daily_removes_an_ad_hoc_sessions_spill_folder_a_kill_left_and_keeps_a_live_ones`
  (`src/daily/tests.rs`; D58.4, D70.4; AH3, K6)

**The sweep and a session's lock**, Rust:

- `a_stale_ad_hoc_folder_is_kept_while_its_lock_is_held_and_removed_once_it_is_free`
  (`src/daily/tests.rs`; D70.1, D70.2; AH9)
- `a_stale_folder_whose_lock_cannot_be_tried_is_kept_and_counted`
  (`src/daily/tests.rs`; D70.3; AH9)

**The launcher**, bats, with `docker` and `chown` as scripts:

- `the container is bounded by the operating system from the settings`
  (D59.1; AH4, H7, O43)
- `DuckDB's own limits are set from the settings, locked, and external access is off after the attach`
  (D59.2; AH5, H7)
- `the lake's data and bronze are mounted read-only, the shared copy's folder is not mounted, and nothing else is`
  (D59.3; AH5, AH8)
- `the session's spill folder is its one writable mount, set as temp_directory, and is removed on exit`
  (D60.1; AH6)
- `the spill folder is made over to the container's user, and a failed chown is exit 2`
  (D60.2, D60.3; AH6)
- `a missing spill root is refused with exit 2 and not made`
  (D60.4; AH6)
- `the spill folder is removed when the session fails too`
  (D60.5, D61.11; AH6, AH7)
- `the session attaches a copy in its own spill folder, the shared copy untouched, and the copy is gone after exit`
  (D69.1, D60.6; AH6, AH8)
- `a session's failure leaves nothing behind either`
  (D60.6; AH6)
- `no copy yet exits 2 and says so, with no container run`
  (D61.1; AH7)
- `a missing data folder exits 2 and says so`
  (D61.2; AH7)
- `a setting missing or malformed exits 2`
  (D61.3, D61.4; AH7)
- `an unreachable daemon exits 75 and docker's 125 is 2`
  (D61.6, D61.7; AH7)
- `an argument or an unknown option exits 64, and --help exits 0`
  (D61.8; AH7)
- `the launcher does not nice the docker client, which bounds nothing`
  (D59.4; AH4)
- `the launcher takes no VM-wide lock, only a shared one on its own session file`
  (D61.9, D69.6; AH7, AH9, H1)
- `the session's lock file is made over to the container's user, and a failed chown of it is exit 2`
  (D69.5; AH9)
- `a failed chown of the catalog copy exits 2 with no container run and nothing left`
  (D69.4; AH8)
- `the session's lock is held while the container runs and gone with the folder after`
  (D69.6; AH9)
- `a failed copy of the catalog exits 2 naming the file, with no container run and nothing left`
  (D69.3; AH8)
- `the session's copy holds the shared copy as it was at start, though a new one is renamed over it after`
  (D69.2; AH8)
- `the container is hardened: no capabilities, no new privileges, a read-only root, no network`
  (D59.5; AH4)
- `the session's own exit status passes through: 0, 1 and an interrupt's 130; others are mapped`
  (D61.10, D61.11; AH7)

### Profiles

- `lowest_is_the_cheapest_unit_price_in_the_latest_snapshot`
- `fill_price_averages_the_cheapest_n_units_across_listings`
- `fill_price_for_more_units_than_listed_says_how_many`
- `fill_price_is_held_to_two_decimal_places`
- `fill_price_rounds_half_away_from_zero`
- `fill_price_is_null_where_nothing_is_listed`
- `fill_price_refuses_n_below_one`
- `default_n_is_the_rounded_up_median_over_the_hours_held_in_7_days`
- `default_n_is_at_least_one`
- `default_n_is_1_where_the_window_holds_no_hour_to_count`
- `default_n_window_holds_the_hour_and_the_167_before`
- `medians_and_means_over_hours_count_only_held_hours_with_span_1`
- `totals_over_hours_take_every_held_hour_including_one_after_a_gap`
- `purchase_price_is_kept_as_blizzard_gives_it`
- `purchase_price_zero_is_kept_as_zero`
- `purchase_price_is_null_only_where_the_body_lacks_it` (*changed*: its
  other-type half is
  `each_path_of_another_type_is_null_and_warned_while_the_item_is_kept`, under
  Changes to Blizzard's responses; REF)
- `vendor_sells_is_null_for_every_item`
- `profile_shows_the_vendor_sell_price_and_neither_purchase_price_nor_vendor_sells`
- `vendor_sell_price_is_zero_where_the_body_gives_none`
- `name_class_and_subclass_are_null_where_the_body_lacks_them` (*changed*: its
  other-type half is
  `each_path_of_another_type_is_null_and_warned_while_the_item_is_kept`; REF)
- `reference_item_with_only_404s_has_no_row`
- `reference_keeps_the_200_after_a_later_404`
- `reference_rebuild_writes_nothing_where_the_table_is_equal`
- `bad_item_file_fails_the_reference_step_and_not_an_hour`
- `fill_price_refuses_n_that_is_not_whole`
- `fill_price_with_nothing_listed_has_null_units_too`
- `item_with_no_row_in_a_held_hour_counts_as_0_in_the_default_n_median`
- `item_with_no_row_in_a_held_hour_counts_as_0_in_the_ladders_mean`
- `depth_ladder_hours_are_null_for_no_sales_seen`
- `profile_shows_units_listed_and_the_units_the_fill_price_covers`
- `hourly_history_and_daily_summary_carry_the_item_name`
- `held_hour_is_an_hour_where_any_item_has_a_row`
- `depth_ladder_accumulates_units_at_or_below_each_price`
- `depth_ladder_divides_by_the_mean_hourly_sold_estimate_over_hours_held`
- `depth_ladder_shows_no_sales_seen_without_sales`
- `depth_ladder_shows_the_first_price_reaching_48_hours_and_stops`
- `depth_ladder_stops_at_the_last_price`
- `sold_estimate_is_the_floor_plus_units_gone_from_the_front`
- `sold_floor_never_exceeds_sold_estimate`
- `turnover_per_hour_is_shown_as_the_sold_floor_beside_the_estimate`
- `listing_posted_and_bought_between_snapshots_shows_in_no_flow`
- `missed_hour_has_no_item_hour_rather_than_zeros`
- `sold_out_item_has_an_hour_row_with_no_lowest_and_its_flows`
- `daily_close_takes_the_lowest_hour_and_median_fill_price_at_midnights_default_n`
- `daily_close_counts_the_hours_held`
- `daily_median_fill_price_skips_hours_with_nothing_listed`
- `daily_flows_sum_the_hours_that_are_not_null`
- `day_closes_only_once_every_hour_is_processed_or_a_gap`
- `first_day_closes_on_the_hours_from_the_first_snapshot`
- `daily_closes_every_closable_day_not_yet_closed`
- `profile_shows_every_item_at_the_latest_hour`
- `profile_flows_are_totals_over_the_turnover_window`
- `items_filter_by_name_class_and_subclass`
- `latest_200_item_response_wins_in_reference`

### Retention and export

- `keep_deletes_only_what_is_older_than_it`
- `keep_is_measured_by_the_hour_or_day_a_row_or_file_is_for`
- `daily_deletes_hourly_gold_older_than_4_weeks`
- `daily_keeps_daily_gold_silver_and_meta`
- `daily_deletes_export_hour_files_older_than_the_hourly_keep`
- `daily_deletes_host_snapshot_files_older_than_7_days_once_the_bucket_holds_them`
- `daily_keeps_host_item_files`
- `daily_pushes_item_day_item_and_refresh_move_to_the_bucket`
- `daily_keeps_host_bronze_the_bucket_lacks`
- `daily_deletes_host_bronze_older_than_7_days_without_a_bucket`
- `daily_asks_again_for_items_whose_latest_response_is_404`
- `daily_exits_0_when_an_item_answers_404_again`
- `daily_exits_75_when_the_day_before_cannot_close`
- `daily_retries_itself_after_75_every_15_minutes_from_the_end_of_an_attempt`
- `daily_starts_no_attempt_at_or_after_03_00`
- `daily_starts_no_attempt_after_the_retries_span_from_its_start`
- `daily_ends_with_the_last_attempts_status`
- `daily_started_after_the_retries_end_makes_one_attempt`
- `daily_does_not_retry_after_2_3_or_70`
- `daily_attempt_with_25_minutes_before_its_deadline_closes`
- `daily_attempt_with_less_than_25_minutes_closes_nothing_and_exits_75`
- `daily_attempt_after_its_deadline_closes_nothing`
- `daily_close_over_15_minutes_is_a_warning_and_completes`
- `daily_starts_no_gated_step_after_its_deadline`
- `daily_push_starts_no_attempt_or_wait_that_could_end_after_the_deadline`
- `daily_export_deletions_of_files_and_clearing_run_past_the_deadline`
- `daily_does_the_export_push_deletions_stale_files_then_items_in_that_order`
- `daily_records_every_closed_day_in_meta_day_closed`
- `daily_records_a_day_held_in_item_day_and_never_recomputes_it`
- `daily_closes_a_day_with_no_item_row_once`
- `daily_warns_once_of_a_day_that_expired_unclosed`
- `daily_closes_a_day_whose_midnight_is_past_the_keep_but_whose_hours_remain`
- `daily_report_is_a_warning_when_any_warning_was_raised`
- `daily_warnings_are_logged_when_raised`
- `daily_pushes_each_bronze_file_once_and_the_daily_files_every_run`
- `daily_push_records_a_path_only_after_its_push_succeeded`
- `daily_push_of_another_buckets_record_is_read_as_empty`
- `daily_push_retries_a_blip_with_backoff_up_to_three_attempts`
- `daily_push_honours_the_buckets_retry_after`
- `daily_push_after_retries_is_a_warning_with_exit_0`
- `daily_push_500_is_that_objects_error_and_the_rest_are_pushed`
- `daily_push_skips_a_bronze_file_it_cannot_read`
- `daily_push_ends_where_access_is_refused_and_says_how_many_were_left`
- `daily_push_upload_is_bounded_at_5_minutes`
- `daily_bucket_access_file_is_read_only_where_a_bucket_is_set`
- `bucket_access_url_never_appears_in_logs_bronze_or_the_export`
- `daily_removes_a_stale_tmp_only_after_its_works_end_the_lock_wait_and_the_margin`
- `daily_keeps_a_tmp_a_running_job_may_still_write`
- `daily_removes_a_spill_folder_untouched_for_the_run_time_limit_and_margin`
- `daily_keeps_a_running_jobs_spill_folder`
- `each_duckdb_connection_spills_to_its_own_folder_removed_at_close`
- `daily_expires_lake_snapshots_older_than_7_days`
- `the_latest_snapshot_is_never_expired`
- `nothing_old_enough_makes_no_expire_call`
- `the_snapshots_are_expired_by_their_ids`
- `a_ducklake_on_sqlite_expires_only_the_snapshots_older_than_the_keep`
  (K1, D24.5; not [AUTO]: TT12's hand-run test)
- `the_report_names_the_expiry_bound_and_the_snapshots_expired`
- `the_clean_up_runs_on_a_night_with_nothing_to_expire`
- `the_report_carries_a_failed_snapshot_expiry`
- `the_report_carries_a_failed_clean_up_and_still_names_what_expired`
- `daily_repeats_a_failed_file_clean_up_whether_or_not_a_row_was_deleted`
  (D24.6, K1; not built: TT12 only)
- `daily_exits_75_when_the_lock_wait_runs_out`
- `daily_exits_2_on_a_full_disk_without_closing_the_day`
- `daily_exits_3_when_a_step_after_the_close_fails_and_the_next_run_repeats_it`
- `daily_out_of_memory_before_the_pivot_exits_2`
- `daily_with_the_lake_unavailable_exits_2_without_closing_the_day`
- `daily_export_out_of_memory_is_an_error_and_exits_3`
- `daily_export_stopped_part_way_is_written_again_by_the_next_run`
- `export_writes_every_committed_hour_it_lacks`
- `export_skips_a_lacking_hour_older_than_the_hourly_keep`
- `failed_export_exits_3_and_the_next_run_repairs_it`
- `export_rewrites_item_day_and_item_only_where_they_differ`
- `export_rewrites_profiles_sql_only_where_its_text_differs`
- `export_writes_nothing_where_nothing_is_new`
- `export_removes_a_stale_tmp_under_the_lock`
- `export_hour_with_no_rows_is_a_file_with_columns_and_no_rows`
- `exported_views_read_the_export_dir_variable_or_the_working_folder`
- `export_files_appear_only_whole`
- `exported_profiles_sql_carries_sql_profiles_unchanged`
- `exported_profiles_sql_gives_the_same_profile_as_the_lake`

### Units and `dp-run`

The first three are Rust tests, in `tests/units.rs`; the others are bats tests,
named by their titles, in `deploy/tests/dp-run.bats`.

- `units_have_restart_no_and_the_settings_run_time_limits`
- `timers_start_at_35_and_00_50_utc_and_are_persistent`
- `probe_runs_daily_at_12_05_utc_not_persistent_with_the_settings_run_time_limit`
  (D49.1, D49.3, D49.5; C9, U1)
- `the probe is a job of its own: it runs, and a live one is no conflict for the hourly run`
  (PR3)
- `dp_run_by_hand_while_its_job_is_live_exits_75`
- `dp_run_with_the_lock_file_missing_exits_2_and_does_not_make_it`
- `dp_run_with_a_stopped_container_holding_the_name_exits_2`
- `dp_run_with_an_environment_name_outside_the_pattern_exits_2`
- `dp_run_help_exits_0`
- `dp_run_with_docker_ps_failing_exits_75`
- `dp_run_with_no_subcommand_or_an_unknown_option_exits_64`

D49.2 and D49.4 are TT11.

### Rebuild and errors

- `rebuild_from_the_first_bronze_hour_equals_the_incremental_run`
- `unexpected_error_exits_70`
- `bad_flag_exits_64`
- `rebuild_with_item_day_restored_records_those_days_and_does_not_recompute`
- `migration_5_records_the_days_item_day_holds_as_closed`
- `transform_out_of_memory_exits_2_when_run_alone`
- `export_out_of_memory_opening_the_lake_exits_2_when_run_alone`
- `export_out_of_memory_reading_the_committed_hours_is_an_error_for_no_hour`
- `export_out_of_memory_rewriting_item_day_stops_the_export_before_item_and_profiles_sql`
- `export_out_of_memory_writing_an_hour_is_an_error_for_that_hour_and_stops_the_export`
- `transform_run_alone_exits_by_its_errors_type_and_never_3`
- `export_run_alone_exits_75_where_the_lock_is_held_past_the_wait`
- `hourly_carries_an_out_of_memory_step_as_exit_3`
- `bronze_write_failure_in_collect_is_unexpected_exit_70_out_of_memory_included`
- `items_failing_to_open_its_store_for_the_responses_exits_70`
- `items_bronze_write_failure_after_the_first_request_is_a_carried_error_exit_3`
- `items_bronze_read_failure_before_the_first_request_exits_70`

## 10. Gaps

The gaps closed in the documents, each with the rule or condition that
covers it:

- G7, a changed live listing: 5.2.2 *A live listing that changes* (EV-7, D1.4,
  D1.6 to D1.8).
- G19, the clock seam: `collect::clock`'s clock, which the tests replace
  (part 8).
- G30, each step's exit run alone and the out-of-memory exit: 5.2.1 *When it
  fails*, and for `dp daily` 5.1.1 *Restarts and recovery* (X3 to X5, D28.6 to
  D28.13, D29.13, D29.14).
- G31, the equal share of a run's own work: 5.4.1 (H10, D30.6).
- G32, the end of a push: 5.2.8 *The bucket's failures* (K5, D33.4).
- G33, the timings of a step that did not run: 5.3.2 *Job timings* (TM, D35.4
  to D35.6).
- G34, `dp-run`'s status mapping: 5.3.2 *`dp-run`'s exit statuses* (U1, D37.9).
- G36, the profile view's rows: 5.2.3 *Which items* (P1, P11).
- G37, an export that overruns the allowance: 5.2.8 *The daily deadline*, where
  only the daily run time limit bounds it: an export still running when the run
  reaches that limit is stopped (DL, D32.10).
- G38, a file in the data folder that cannot be read or written, other than a
  full disk: 5.2.1 *When it fails* (X3, D28.14).
- G39, the probe timer's persistence: 5.1.1 *Restarts and recovery* and 5.3.2's
  file table (C9, U1, D49.1).
- G40, the probe's timeout: 5.4.1's *HTTP timeout* row names the probe's two
  requests at 10 s (PR3, D48.4).
- G41, the window's end: the fixed window is gone; 5.4.1 says exactly the
  *refresh time tolerance* from the usual time is inside and a second more
  outside (BC15, D44.2, D44.1).
- G42, "the held hour just before it": 5.2.5's table row says the two hours held
  one after the other with none missed between (BC6, D45.8).
- G43, an empty or tiny snapshot: 5.2.5 and 5.4.1's *smallest snapshot* make it
  a gap (BC9, D52, D42.10).
- G44, a repeated auction ID: 5.2.5 makes it a gap at collect (BC10, D53).
- G45, a decimal and zero IDs: 5.2.5 *When Blizzard's response changes*, its
  table and *Zero IDs and quoted values*: `2.0` and `1e3` are decimals, `-0` is
  negative, an `id` or `item.id` of 0 is kept (BC4, D43.7, D43.8).
- G46, an unusable body and `$`: 5.2.5 *What a body is*: not JSON or cut off is
  `SNAPSHOT_BODY_UNUSABLE`, valid JSON that is not an object is
  `SNAPSHOT_SHAPE_CHANGED` at `$` (BC3, D42.8, D42.9).
- G47, text bounds and new fields: 5.2.5 says the bound applies to text `dp`
  keeps, not to an unknown field's value; a new top-level field is
  `SNAPSHOT_FIELD_NEW` as `$.<name>`; an empty `time_left` is kept and warned
  (C5, BC2, D38.8, D38.9, D39.16).
- G48, the report's `warnings`: 5.2.5 *When Blizzard's response changes* says
  the report lists every warning with its metadata in the order raised, the
  metadata names each code once, and where the run fails the outcome and exit
  are the failure's (BC1, D51.3, D51.5).
- G49, metadata detail: 5.2.5's table says `values` are the distinct values in
  sorted order, `listings` a count, `first_items` the lowest item IDs, and
  `REFRESH_MORE_OFTEN`'s `hour` the hour before (BC2, BC8, PR1, D39.4, D47.9,
  D50.3).
- G50, a change that persists: 5.2.5 says each run reports what it sees, so a
  change that lasts repeats its warning every hour (BC1, D38.7).
- G51, the probe's edge answers: 5.2.6 *The refresh probe* says a `200` without
  a `last-modified` is `PROBE_FAILED` and the probe never retries (PR1, PR2,
  D47.10, D48.3).
- G52, the probe's unit and final line: 5.2.6 says the unit has `Restart=no`,
  and 5.3.2 *Job timings* that the final line carries `total_seconds` (PR3,
  D48.9, D49.5).
- G53, R11's post-deployment row: delphside/dark-portal#7's post-deployment
  checks, in its R11 row (R11, PD7).
- G54, an item body of another shape: 5.2.1 *Item data* says a JSON object
  is kept whole whatever its fields, and a body that is not JSON or not an
  object is unreadable and fetched next run (REF, D50.8).
- G55, a rebuild and warnings: 5.2.1 says a rebuild raises the hour warnings
  again for every hour it processes, and `ITEM_FIELD_MISSING` follows its own
  rule of new answers (BC7, D46.6).
- G56, `refresh_past_hour` on a collect that read nothing: 5.2.6 *The refresh
  time* says a run that read no snapshot carries none (BC5, D44.10, D44.11).
- G57, a decimal or negative price in an item body: 5.2.1 says it is of another
  type, so null and warned (BC8, D50.2).
- G58, the probe with the token endpoint unreachable: `src/probe.rs` tests it
  (D48.2).
- G59, the probe with Blizzard unreachable: `src/probe.rs` tests it (D48.3).
- G60, the ad hoc session takes no VM-wide lock and has limits of its own: built
  in delphside/dark-portal#7 (R12, decision 17), tested by the copy's tests and
  `deploy/tests/dp-adhoc.bats` (H1, H7, O43, S32; D57 to D61) and TT15.
- G61, a failed file clean-up repeated: TT12 runs DuckLake and checks it (K1,
  D24.6).
- G62, the unknown band: 5.2.5 *Which listings can be kept* qualifies it to a
  listing with no posting hour, as 5.2.2 does (D39.10, D39.11).
- G64, the launcher's hardening and the session's exit statuses: bats tests
  assert `--cap-drop ALL`, no new privileges, `--read-only` and no network, and
  `0`, `1` and `130` passing with any other status `70` (5.3.2
  *An ad hoc session*; AH4, AH7, D59.5, D61.10, D61.11).
- G65, the in-memory `/tmp`: the bats test
  `the container is hardened: no capabilities, no new privileges, a read-only root, no network`
  asserts `--tmpfs /tmp` as well (AH4, D59.5).
- G69, only the last 24 held hours give the usual refresh time:
  `the_usual_time_is_learned_from_the_last_24_held_hours_and_no_more` and
  `an_unreadable_file_among_the_last_24_lessens_the_count_and_no_older_hour_takes_its_place`
  (BC14, D63.7).
- G71, :59:59 and `05:03` against the usual time: the test of D44 serves both
  (D44.7, D44.8).
- G73, :00:00 and :59:59 with no history:
  `a_usual_time_is_learned_only_from_the_least_history` serves 11:00:00 and
  11:59:59 (D10.2).

The gaps open now; none blocks the test design, and each says why:

| Gap | What would make the missing test fail | What it would take to close it | Why it is acceptable for now |
| --- | --- | --- | --- |
| G28 E3 to E6 are not yet built (delphside/dark-portal#11) | [AUTO], [UT] and [TT] have nowhere to run. | delphside/dark-portal#11's packages land first. | Designed; delphside/dark-portal#7's Development waits on delphside/dark-portal#11. |
| G29 "Lower bound" | Not directly observable. | Accept the structural tests (`listing_posted_and_bought_between_snapshots_shows_in_no_flow`, floor ≤ estimate). | Inherent. |
| G35 `vendor_sells` true and false (until R5) | No code can set the flag until R5's setter exists, so `true` and `false` have no source to test through. | Build R5's setter (stage 3). | Only the column's type and the null for every item are tested now (D23.4). |
| G63 the refusal run of 3 and the unreadable-hour fallback are proposed, and the owner's two decision cards are pending | The tests of BC11 (the refusal run of 3, `SNAPSHOT_SHRANK`) and BC12 (`PREVIOUS_HOUR_UNREADABLE`) assert the proposals, and would fail if the owner chooses otherwise. | The owner answers both cards, his decision cards in the design thread in the project chat, each carrying Claude's recommendation, which is the proposal: the refusal run (5.4.1's *smallest snapshot run*) and the unreadable-hour fallback (5.2.5); the tests follow. | Both proposals are the cautious choice, and either is a small change to the `refused` module and `previous_held` if he picks otherwise. |
| G66 docker's `126` and `127` as exit `2` have no bats test in `dp-adhoc` (AH7, D61.7) | A launcher that gave them another status would pass. | Two more runs of the test of `125`, with `FAKE_RUN_STATUS` 126 and 127. | `125` is tested and the three share one arm of the launcher's `case`; `dp-run` tests its own. |
| G67 a spill folder that cannot be made, `mktemp` failing, has no test (AH7, *The exits under AH7*, D61.5) | A launcher that ran the container with no spill folder, or exited with another status, would pass. | A `mktemp` script that fails, and an assertion of exit `2` with no container run. | The missing spill root and the failed `chown` are tested, and TT15 runs the real session. |
| G68 no condition shows a `.shell` command meeting the container's bounds: no network, a read-only root, and writes only to `/tmp`, `/dev/shm` and the spill folder (AH4, AH5) | A launcher whose container let a `.shell` command reach the network or write elsewhere would pass every test but the flags' own. | A TT15 item that runs `.shell` commands to reach the network and to write outside `/tmp`, `/dev/shm` and the spill folder, and expects each refused. | The hardening bats test asserts the flags that bound it (D59.5), and TT15's `.open :memory:` item (D62.10) shows the container's bounds holding with DuckDB's own gone; the `.shell` commands themselves are not run. |
| G70 no test shows that a rebuild of the lake records the same `refresh_move` rows, or that an hour processed before migration 6 is not looked back at (BC18, D67.8) | A rebuild that wrote different rows, or a migration that back-filled moves, would pass. | A rebuild of a lake that holds a move, compared row for row, and a lake migrated from version 5 with hours already processed, whose table stays empty. | `dp transform` records each row from the hour it processes, tested over several runs, and TT14 lists the rows on E5. |
| G72 `REFRESH_TIME_MOVED` beside the probe's `REFRESH_MORE_OFTEN` on the day an hourly refresh moves to :02 (D47.7) has no test | A collect that stayed silent on that day would pass. | A test that collects an hour at 11:31:40 with a usual :31:40 held, then at :02 the next day, and asserts both warnings, one from each command. | The two warnings are tested apart, each on its own rule, and TT14 lists both on E5. |
| G74 a launcher killed while its container runs releases the session's lock only once the docker client ends too, and the sweep may then take the folder from under a running container (AH9, D69.7) | A launcher that held the lock on a descriptor the client does not inherit would pass, and so would one that never released it. | A bats test that kills the launcher with the fake container still running and tries the lock from another process before and after the client ends. | The lock is held and released in the tests above, and the window is a launcher killed while a stale folder is swept in the same minutes, which TT15 does not make. |
| G75 a session lock that cannot be taken at the start has no test (AH9, D69.8) | A launcher that ran the container without the lock, so that the sweep could take its folder, would pass. | A bats test that makes `flock` fail and asserts exit `2` with no container run and nothing left. | The lock's make-over and its holding are tested, and a `flock` failing is rare. |
