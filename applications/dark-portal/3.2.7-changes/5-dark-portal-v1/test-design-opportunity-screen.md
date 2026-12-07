# Test design specification: opportunity screen

Project: delphside/dark-portal#8 *#5 WP C Del 3 of 5: cheap high-volume consumables* · type of change: `functional` · route: `Production Release` · release: not yet set

## 1. Rules

Taken from the design documents at a2aa0d6 on `claude/project-thread-t1f8sz`
(draft pull request delphside/dark-portal#59 *Opportunity screen: design*):
the whole of 5.2.4, and the rows `git diff 9d37081..d545f03 -- docs/` adds to
5.1.0, 5.4.1, 5.4.2 and 5.4.5. The first version took them at ed864d7; 7469707
settled G1 to G19, 342ef8d G22 to G26, and d545f03 G27 and changed the
migration and the kind's denominator, and a2aa0d6 G28 and G30 (part 10);
from d545f03 on, only `git diff 58f0ef5..a2aa0d6 -- docs/` was read. G29 is
settled by delphside/dark-portal#55 *Design Turpin adoption for Dark Portal*
at rebase. A rule, condition or outcome
marked *changed*, after its ID, took a new meaning at 7469707, 342ef8d or
d545f03; a new ID is one those versions added. Migration 6's shape (columns
added null, nothing backfilled) is written as Claude recommended and waits on
the owner's decision card; the tests follow it. #8 decisions 1 to 7 (owner, 2026-12-07) are taken as the
documents state them; delphside/dark-portal#8's
body lists them in its Decisions table.
Rules of #7 that 5.2.4 reuses are cited by their ID in #7's specification
(`3.2.7-changes/5-dark-portal-v1/test-design.md`: P1, P3, P4, P12, P14, E1, H7,
H10, L4) and are not restated. IDs here do not reuse #7's prefixes, except R3
and R6, which are 5.1.0's.

Money is copper (5.4.5 *Types*: 1 gold is 100 silver, 1 silver 100 copper),
so 100 gold is 1,000,000 copper. *U* is the usual price, *f* the fill price at
the latest hour, at its default *N*. A *counting hour* is an hour held in the
usual price window whose fill price covers its full *N* (5.2.4 *The usual
price*).

| ID | Rule | Source |
| --- | --- | --- |
| R3 | Opportunities to make money on the auction house are identified, distinguishing a one-off mispriced listing from a lasting scheme, with risk shown beside margin. | 5.1.0 R3; 5.2.4 *Opportunities* |
| R6 | Listings below the price a vendor pays for the item are flagged. | 5.1.0 R6; 5.2.4 *Below the vendor price* |
| SC1 | Every measure of the screen is a view or macro defined once in `sql/profiles.sql`, beside the profile's, so every client shows the same number: `dp` loads it over the lake, a client over the export. | 5.2.4 intro; 5.4.2 *Views and macros* |
| SC2 | *changed*: the screen's settings are: usual price window 14 days; least hours for a usual price 72 counting hours; auction cut 5% of the sale price; least margin 5% of *U*; least gold sold per hour 100 gold, held as 1,000,000 copper; lasting dip share 10% of the hours compared. All but the window and the cut are *proposed*. | 5.4.1 *Product settings*, the six *screen* rows |
| SC3 | *new*: no setting is written in `sql/profiles.sql`: it reads each from a macro `dp` makes from its settings and writes into the export's `profiles.sql`: `usual_price_window_hours()`, `least_usual_price_hours()`, `auction_cut()`, `least_margin()`, `least_gold_per_hour()`, `lasting_dip_share()`, beside the profile's three. | 5.4.2 *Views and macros* |
| IH1 | `gold.item_hour` carries `default_n` (`UINTEGER`), the default *N* at the hour; `fill_price` (`DECIMAL(18, 2)` copper, or null), the fill price at that *N*; and `fill_units` (`UBIGINT`, or null), `default_n` or fewer where fewer are listed. Both are null where nothing is listed. The hour's transform writes them from the hour's price levels. | 5.4.2 `gold` paragraph (#8 decision 7); 5.4.5; 5.2.3 *The price now* (#7 P3, P4) |
| IH2 | *changed*: migration 6 adds the three columns, null for every hour already held, and fills none; they fill from the first hour transformed after the deploy, so the screen has a usual price once an item has the least hours of counting hours; an hour held before the deploy keeps none and leaves with the hourly keep. The migration adds columns only, so it takes seconds of the deploy's changing wait, run by `dp migrate` (#55); the first `dp export` after it rewrites every `item_hour` file within the hourly keep, and E5 times that run. A lake rebuilt from bronze fills the three columns for every hour it replays, and a comparison with the live lake leaves them out for hours before the deploy. Migrations are recorded in `meta.migration`, one row per version. Proposed, pending the owner's card. | 5.4.2 `gold` paragraph and `meta`; 5.4.5 `default_n`, `fill_price`, `fill_units` (null for an hour held before migration 6) |
| IH3 | *new*: `dp export` rewrites an hour's `item_hour` or `price_level_hour` file whose columns differ from the table's, as after a migration (here with the three new columns null), oldest first; a committed hour's gold changes only by a migration. | 5.4.2 *The export* |
| UP1 | *changed*: *U* at an hour is the median of the item's counting hours' fill prices over the usual price window ending at that hour (that hour and the hours before it, to 336); a counting hour is an hour held, of any span, whose fill price at its own default *N* covers the full *N*. | 5.2.4 *The usual price*; 5.2.3 *The price now* ("A window *ending at* an hour…") |
| UP2 | An hour counts only where its fill price covers its full *N*. | 5.2.4 *The usual price* |
| UP3 | *changed*: each hour's fill price is at that hour's own default *N*, stored with the hour; the median reads it and never recomputes it. | 5.2.4 *The usual price* (#8 decision 7) |
| UP4 | The usual range is the 25th to 75th percentile of the same fill prices. | 5.2.4 *The usual price* |
| UP5 | *changed*: where there are fewer than 72 counting hours, the item has no usual price and is not screened; `usual_price(item, hour)` is then null, otherwise a struct of `price`, `p25`, `p75` and the counting hours, `hours`. | 5.2.4 *The usual price*; 5.4.1; 5.4.2 `usual_price` |
| UP6 | *changed*: the median and percentiles interpolate linearly between the two nearest fill prices in sorted order, at position (*n* − 1) × *p* counted from 0, as DuckDB's `quantile_cont`; each derived figure (*U*, the range, the buy line, the margins) is computed from the stored fill prices with nothing rounded between steps, and then held to two decimal places of copper, rounded half away from zero, once. Every comparison (high-volume, the buy line, the dip hours) is made with the held figures. | 5.2.4 *The usual price*; 5.4.5 `DECIMAL(18, 2)` rows |
| UP7 | *new*: a day's median fill price uses one *N* for the day and *U* each hour's own, so the two may differ over the same hours; that is intended. | 5.2.4 *The usual price* |
| OP1 | *changed*: an item is an opportunity at the latest hour where it is high-volume, has a usual price, and *f* is at or below its buy line; an *f* covering fewer than the default *N* still counts. | 5.2.4 *Opportunities* |
| OP2 | *changed*: the buy line is *U* less the auction cut, less the least margin: 0.90 × the unrounded *U*, rounded once to two decimals (UP6). | 5.2.4 *Opportunities*; 5.4.1 |
| OP3 | *changed*: high-volume: the mean hourly sold estimate over the turnover window (24 hours, span-1 hours only, a missing row as 0: #7 P14) times *U* is at least the least gold sold per hour, 1,000,000 copper. An item that sold nothing is never high-volume, the product then being 0. | 5.2.4 *Opportunities*; 5.2.3 |
| OP4 | Margin per unit is *U* less the auction cut, less *f*. | 5.2.4 *Opportunities* |
| OP5 | *changed*: margin is the margin per unit times `fill_units`, the units *f* covers. | 5.2.4 *Opportunities* |
| OP6 | *changed*: ranked by margin, highest first, then by item ID. | 5.2.4 *Opportunities* |
| OP7 | *changed*: beside each opportunity: the item's name, fill price, the units it covers, default *N*, *U*, the range, buy line, margin per unit, margin, below the range, volatility, hourly sales, time to resell, dip hours, hours compared and kind, with 5.4.5's names and types. | 5.2.4 the table; 5.4.5 the `opportunity` rows |
| CO1 | `below_range` (`DOUBLE`) is (*p25* − *f*) ÷ (*p75* − *p25*): negative inside the range, null where it has no width. | 5.2.4 the table; 5.4.5 |
| CO2 | `volatility` (`DOUBLE`) is (*p75* − *p25*) ÷ *U*. | 5.2.4 the table; 5.4.5 |
| CO3 | *changed*: hourly sales is the mean hourly sold estimate over the turnover window, `hourly_sales_units`, and that times *U*, in copper, `hourly_sales_copper`. | 5.2.4 the table; 5.4.5 |
| CO4 | *changed*: `resell_hours` is the units listed at the latest hour at a price below *U*, read from the price levels and not the depth ladder, over `hourly_sales_units`. Later undercuts are not counted. | 5.2.4 the table; 5.4.5 |
| DK1 | *changed*: dip hours are the counting hours in the usual price window ending at the latest hour whose fill price was at or below the buy line at the latest hour, with the latest hour added where it is not a counting hour. The *hours compared* are the counting hours, with the latest hour added in the same case. The usual price keeps to the counting hours. `dip_hours(item, hour)` gives `hours` and `compared`; `opportunity` gives `dip_hours` and `hours_compared`. | 5.2.4 *One-off or lasting*; 5.4.2 `dip_hours`; 5.4.5 |
| DK2 | *changed*: `opportunity_kind` is `lasting` where dip hours ÷ hours compared is at least the lasting dip share, `one-off` otherwise. | 5.2.4 *One-off or lasting*; 5.4.1; 5.4.5 |
| BV0 | *new*: both below-vendor lists cover only items with a reference row whose vendor sell price is above 0, and neither is limited to high-volume items. | 5.2.4 *Below the vendor price* |
| BV1 | *changed*: *now*: each price level at the latest hour below the item's vendor sell price, with the item's name, the level's units and listings, and `profit` (`UBIGINT`), (vendor sell price − unit price) × units, no cut or deposit taken; no individual listing is named. | 5.2.4; 5.4.2 `below_vendor`; 5.4.5 |
| BV2 | *new*: *now* is ranked by profit, highest first, then item ID, then unit price. | 5.2.4 |
| BV4 | *changed*: *how often*: for each item whose lowest price was below its vendor sell price in at least one hour held in the usual price window ending at the latest hour, `hours_below_vendor` and `units_below_vendor`, the units below the vendor sell price summed over those hours. | 5.2.4; 5.4.2 `below_vendor_often`; 5.4.5 |
| BV5 | *new*: *how often* is ranked by hours, most first, then item ID. | 5.2.4 |
| CL1 | *changed*: the notebook reads the views from the export and shows the opportunities and both below-vendor lists as tables, with a chart of an item's hourly fill price over the hourly keep against its usual range at the latest hour, a flat band. | 5.2.4 *Clients* |
| CL2 | *changed*: `export/profiles.sql` over the export gives the same numbers as `dp` over the lake, the export's files carrying the new columns (IH3). | 5.4.2 *The export*; 5.2.4 intro (#7 P12, E1) |
| CL3 | *new*: how long the screen takes to read is not bounded: E5 measures it on a production-sized export and the owner judges it. | 5.2.4 *Clients* |

BV3 (no listing named) is folded into BV1; BV2's earlier meaning (a vendor
sell price of 0 never listed) is in BV0.

### Checked for contradiction

- **X1, the latest hour in its own window.** UP1's window ends at the hour,
  so a full-*N* latest hour is one of *U*'s counting hours; a deep dip lowers
  *U* slightly. No contradiction; the datasets allow for it.
- **X2, the migration against the export** (G12 of the first version): settled
  by IH3.
- **X3, a partial fill at the latest hour against DK1.** Settled at d545f03:
  it joins the dip hours and the hours compared, and not *U*'s counting hours.
- **X4, the migration's bound.** Settled at d545f03: migration 6 adds columns
  only.
- **X5, who applies migrations.** Settled by #55 at rebase (G29). Until then 5.4.2 *`meta`* line 131 still names `dp transform`; #55 rewrites it.
- **X6, a rebuilt lake against the live one.** Settled at a2aa0d6: 5.4.2
  *Gold* says a rebuild fills the three columns for every hour it replays and a
  comparison with the live lake leaves them out for hours before the deploy,
  which bounds #7's L4 for those columns.

## 2. Conditions, grouped into dimensions

Each value cites the rule it comes from.

- **D1, the hours that count towards *U*** (complete for the boundaries; UP1,
  UP2, UP5; *L* and *W* as part 8 defines them): D1.1 *L* − 1 counting hours ·
  D1.2 *L* · D1.3 *L* + 1 · D1.4 0 · D1.5 the hour *W* − 1 before, counted ·
  D1.6 the hour *W* before, not counted · D1.7 an
  hour whose fill covers fewer than its *N*, not counted · D1.8 a sell-out row,
  not counted · D1.9 a held hour with no row for the item, not counted · D1.10
  a missed hour, not held · D1.11 *changed*: the hour after a gap (span 2),
  counted · D1.12 *changed*: hours with different stored `default_n`, each at
  its own · D1.13 many hours not counting beside exactly *L* that do.
- **D2, the counting fill prices** (UP1, UP4, UP6): D2.1 odd count · D2.2
  *changed*: even count whose middles differ, interpolated · D2.3 every value
  equal · D2.4 one outlier far below · D2.5 *new*: an interpolation landing on
  half a hundredth, rounded half away from zero · D2.6 *changed*: a 25th
  percentile at a fractional position (*n* − 1) × 0.25, between two different
  values · D2.7 *new*: a figure derived from an unrounded *U* that differs from
  one derived from the held *U* (UP6).
- **D3, *f* against the buy line** (OP1, OP2): D3.1 below · D3.2 exactly at ·
  D3.3 0.01 over · D3.4 over *U* · D3.5 null · D3.6 *changed*: covering fewer
  than *N* and under the line, screened · D3.7 *changed*: an unrounded buy line
  between two hundredths, *f* equal to the held line: listed (UP6).
- **D4, high-volume** (OP3; *T* as part 8 defines it): D4.1 mean × *U* one
  copper under *T*, with *f* under the buy line, so that only high-volume
  excludes it · D4.2 exactly *T* · D4.3 over · D4.4 no sales · D4.5 a span-2 hour left out of the mean
  · D4.6 a held span-1 hour with no row, counted as 0 · D4.7 the first hour
  collected.
- **D5, *U* at the latest hour** (UP5, OP1): D5.1 present · D5.2 null.
- **D6, *f* against the range** (CO1, CO2): D6.1 below *p25* · D6.2 at it ·
  D6.3 inside · D6.4 *p25* = *p75*.
- **D7, the units below *U*** (CO4): D7.1 over several levels · D7.2 a level
  at *U*, not counted · D7.3 *changed*: units below *U* beyond the depth
  ladder's 48-hour cut-off, counted.
- **D8, dip share** (DK1, DK2; *s* as part 8 defines it): D8.1 exactly *s* · D8.2 under · D8.3 over ·
  D8.4 an hour at exactly today's line · D8.5 under its own line, over today's,
  not a dip · D8.6 over its own line, under today's, a dip · D8.7 *changed*: a
  held hour with no row, a sell-out or a partial fill under the line: in
  neither count · D8.8 *changed*: the latest hour a partial fill under the
  line: a dip hour and an hour compared, not one of *U*'s counting hours.
- **D9, ranking** (OP6): D9.1 different margins · D9.2 *changed*: equal margins,
  by item ID · D9.3 none.
- **D10, a level against the vendor sell price** (BV0, BV1, BV2): D10.1 below ·
  D10.2 equal · D10.3 above · D10.4 vendor sell price 0 · D10.5 several levels
  below · D10.6 an item that is not high-volume, with no *U* · D10.7
  *changed*: no reference row, left out · D10.8 *new*: equal profits, ordered by
  item ID then unit price.
- **D11, an hour in *how often*** (BV0, BV4, BV5): D11.1 lowest below · D11.2
  equal · D11.3 sell-out row · D11.4 no row · D11.5 the hour *W* before · D11.6
  vendor sell price 0 · D11.7 *changed*: never below, no row · D11.8 *new*:
  equal hours, ordered by item ID · D11.9 *new*: no reference row, left out.
- **D12, the transform's columns** (IH1): D12.1 at least *N* listed · D12.2
  fewer · D12.3 none · D12.4 the first hour (`default_n` 1) · D12.5 the hour
  after a gap · D12.6 rounding half away from zero · D12.7 *N* reached inside a
  level.
- **D13, the migration** (IH2, IH3; not complete): D13.1 a lake at migration
  5 holding four weeks of hours · D13.2 *changed*: the three columns added,
  null on every held hour · D13.3 *changed*: no other column or table changed
  · D13.4 *changed*: the first hour transformed after it filled, from the
  hours held, its `default_n` from `item_hour`'s sold estimates as any hour's
  · D13.5 already applied · D13.6 *changed*: hours after the deploy fewer than
  the least hours, no usual price; reaching it, a usual price · D13.7 *new*:
  null old hours inside the window are not counting hours, and the dip share
  ignores them · D13.8 an export written before it: every hour's file
  rewritten with the columns null · D13.9 *changed*: a lake rebuilt from bronze:
  the columns filled for every hour it replays · D13.10 *changed*: applied by
  `dp migrate`, inside the deploy's changing wait (#55) · D13.11 *new*: an old hour
  leaving with the hourly keep.
- **D14, where the views run** (SC1, CL2): D14.1 `dp` over the lake · D14.2 a
  fresh DuckDB over the export.
- **D15, the settings** (SC2, SC3): D15.1 each read from its macro; no test
  hard-codes a proposed value · D15.2 *new*: each of the six macros present in
  `export/profiles.sql`.

## 3. Outcomes

| ID | Outcome |
| --- | --- |
| O1 | `usual_price(item, hour)` is null. |
| O2 | *changed*: `usual_price(item, hour)` is a struct whose `price`, `p25` and `p75` equal the hand-computed interpolated values to two decimals, and `hours` the counting hours. |
| O3 | The item has a row in `opportunity` with OP7's columns equal to the hand-computed values, under 5.4.5's names and types. |
| O4 | The item has no row in `opportunity`. |
| O5 | *changed*: `opportunity`'s rows are in descending margin, then ascending item ID. |
| O6 | `below_range` and `volatility` are the hand-computed values: positive under *p25*, 0 at it, negative inside, null with no width (volatility 0). |
| O7 | `resell_hours` is the units strictly below *U* in the price levels over `hourly_sales_units`. |
| O8 | *changed*: `dip_hours(item, latest)` gives the hand-counted `hours` and `compared`; `opportunity_kind` is as DK2 says. |
| O9 | *changed*: `below_vendor` has one row per level below, with name, units, listings and profit, in BV2's order, and no auction ID. |
| O10 | `below_vendor` has no row for the level or item. |
| O11 | *changed*: `below_vendor_often` gives the hand-counted hours and units, has no row for an item never below, and is in BV5's order. |
| O12 | `item_hour`'s three columns equal `default_n(item, hour)` and `fill_price(item, hour, default_n)` as the hour was transformed; fill null where nothing is listed. |
| O13 | *changed*: after migration 6, `item_hour` has `default_n`, `fill_price` and `fill_units`, null on every hour held before it; every other column and table is unchanged; `meta.migration` has version 6 once. |
| O14 | A second run applies no migration and changes nothing. |
| O15 | `export/profiles.sql` over the export gives row for row what `dp` gives over the lake. |
| O16 | *changed*: on E5 the hourly run's `transform` and `export`, filling the three columns, stay inside the hourly processing bound (#7 H10) and 1 GB (#7 H7); the first export after the migration, rewriting every hour's file, is timed against the same bound; the screen's read time is reported. |
| O17 | *changed*: on E6 a deploy from production's level applies migration 6 once, the next hourly run fills its hour and its export rewrites every exported hour's `item_hour` file, and the screen answers with no opportunity until the least hours accrue. |
| O18 | The owner reads the tables and the chart in the notebook on E4 and judges them against the in-game auction house. |
| O19 | *changed*: the first hour transformed after migration 6 has the three columns as O12 says; the hours before keep them null. |
| O20 | *new*: every export hour file whose columns differ from the table's is rewritten, oldest first, and a run with nothing different writes nothing. |
| O21 | *new*: an item has no usual price until *L* counting hours after the deploy, and has one at the *L*th. |
| O22 | *new*: a lake rebuilt from bronze has `default_n`, `fill_price` and `fill_units` filled for every hour it replays, as O12 says; compared with the live lake it equals it in every column and hour except those three columns for hours before the deploy. |

## 4. Matrix

**An item at the latest hour: high-volume against *f* and the buy line**, with
a usual price (D5.2 makes every cell O4).

| | *f* below the line | *f* at the line | *f* 0.01 over | *f* null | *f* short of *N*, under the line |
| --- | --- | --- | --- | --- | --- |
| over *T* | O3 | O3 | O4 | O4 | O3, margin on `fill_units`; the latest hour in both dip counts |
| exactly *T* | O3 | O3 | O4 | O4 | O3 |
| one copper under | O4 | O4 | O4 | O4 | O4 |
| no sales | O4 | O4 | O4 | O4 | O4 |

**Dip share against the kind** (over the hours compared), at the proposed *s* of 10%; part 8 gives the general form.

| | 9 of 100 | 10 of 100 | 11 of 100 |
| --- | --- | --- | --- |
| kind | `one-off` | `lasting` | `lasting` |

**A price level against the vendor sell price.** ✗ cannot occur.

| | below | equal | above |
| --- | --- | --- | --- |
| reference row, vendor sell price > 0 | O9 | O10 | O10 |
| vendor sell price 0 | ✗ | O10 | O10 |
| no reference row | O10 | O10 | O10 |

## 5. Scenarios

| ID | Scenario | Conditions | Outcomes |
| --- | --- | --- | --- |
| S1 | The transform writes the three columns (TD-T) | D12.1–7 | O12 |
| S2 | Migration 6 on a lake of four weeks (TD-M) | D13.1–3 | O13 |
| S3 | Migration 6 run twice | D13.5 | O14 |
| S4 | *changed*: the first transforms after migration 6, to *L* counting hours (TD-M) | D13.4, D13.6, D13.7, D13.11 | O19, O21, O8 |
| S5 | Least hours *L* − 1, *L*, *L* + 1 among hours that do not count (TD-N) | D1.1–3, D1.7–9, D1.13, D5 | O1, O2 |
| S6 | The window's edge and a span-2 hour (TD-W) | D1.5, D1.6, D1.10, D1.11 | O2 |
| S7 | Each hour at its own *N* (TD-N2) | D1.12 | O2 |
| S8 | Median and quartiles, odd count and outlier (TD-U) | D2.1, D2.4 | O2 |
| S9 | Interpolation and its rounding (TD-U2) | D2.2, D2.5–7 | O2, O3 |
| S10 | *f* against the buy line (TD-U) | D3.1–3, D3.7, D5.1 | O3, O4 |
| S11 | *f* null and over *U* | D3.4, D3.5 | O4 |
| S12 | High-volume boundary (TD-H) | D4.1–3 | O3, O4 |
| S13 | The turnover window's hours (TD-H2) | D4.4–7 | O4, the mean as OP3 |
| S14 | One opportunity's columns (TD-U) | D6.1, D7.1, D7.2 | O3, O6, O7 |
| S15 | The range at, inside and with no width (TD-R) | D6.2–4, D2.3 | O6 |
| S16 | Dip share just under, at and over *s* (TD-K) | D8.1–4 | O8 |
| S17 | Today's buy line (TD-K2) | D8.5, D8.6 | O8 |
| S18 | Missing rows, sell-outs and partial fills in neither count (TD-K) | D8.7 | O8 |
| S19 | Ranking, ties and none (TD-RK) | D9.1–3 | O5 |
| S20 | Below vendor now (TD-V) | D10.1–8 | O9, O10 |
| S21 | Below vendor how often (TD-V2) | D11.1–9 | O11 |
| S22 | The same numbers over the export | D14.1, D14.2, D15.2 | O15 |
| S23 | The settings read from their macros | D15.1 | O1, O2, O8 per the changed values |
| S24 | [TT] E5 timing and memory | D12, D13.8 | O16 |
| S25 | [TT] E6 deploy rehearsal | D13.1, D13.8 | O17, O20 |
| S26 | [UT] the owner's reading on E4 | CL1 | O18 |
| S27 | *changed*: a partial fill at the latest hour (TD-P) | D3.6, D8.8 | O3, margin on `fill_units`, dip hours 1 of 75 compared, *U* over 74 counting hours |
| S28 | Units below *U* past the ladder's cut-off (TD-U3) | D7.3 | O7 |
| S29 | *new*: the export after a migration (TD-M exported before and after) | D13.8 | O20, O15 |
| S30 | *changed*: a lake rebuilt from bronze against the live one (TD-M) | D13.9 | O22 |
| S31 | *changed*: `dp migrate` applies migration 6 | D13.10, D13.2, D13.5 | O13, O14 |

## 6. Refusals and successes

None, because the rules state no refusal for the screen: its views take no
argument from a person, and `fill_price`'s refusal of *n* below 1 is #7's
(`fill_price_refuses_n_below_one`). The boundaries are written as pairs in one
test each:

| Excluded | Then included |
| --- | --- |
| S5: *L* − 1 counting hours, no usual price | *L*, a usual price |
| S10: *f* 0.01 over the held line | *f* at the held line |
| S12: one copper under *T*, *f* under the line | exactly *T*, the same *f* |
| S16: one dip short of *s*, one-off | at *s*, lasting |
| S20: a level at the vendor sell price, not listed | one copper lower, listed |
| S4: *L* − 1 counting hours after the deploy, no usual price | the *L*th, a usual price |

## 7. Coverage, both ways

| Rule | Scenarios |
| --- | --- |
| R3 | S10, S12, S14, S16, S19, S22, S26; PD1 |
| R6 | S20, S21, S22, S26; PD2 |
| SC1 | S22 |
| SC2 | S5, S10, S12, S16, S23 |
| SC3 | S22, S23 |
| IH1 | S1, S4, S24 |
| IH2 | S2, S3, S4, S25, S30, S31 |
| IH3 | S24, S25, S29 |
| UP1 | S6, S8 |
| UP2 | S4, S5, S18, S27 |
| UP3 | S7 |
| UP4 | S8, S9, S15 |
| UP5 | S4, S5 |
| UP6 | S9, S10 |
| UP7 | none, because it states an intended difference; S7 shows *U* at each hour's own *N* and #7's `item_day` tests the day's |
| OP1 | S10, S11, S12, S27 |
| OP2 | S10 |
| OP3 | S12, S13 |
| OP4 | S14 |
| OP5 | S14, S27 |
| OP6 | S19 |
| OP7 | S14 |
| CO1 | S14, S15 |
| CO2 | S14, S15 |
| CO3 | S14 |
| CO4 | S14, S28 |
| DK1 | S16, S17, S18, S27 |
| DK2 | S16, S27 |
| BV0 | S20, S21 |
| BV1 | S20 |
| BV2 | S20 |
| BV4 | S21 |
| BV5 | S21 |
| CL1 | S26 |
| CL2 | S22, S25, S29 |
| CL3 | S24 (TT3, reported) |

| Scenario | Rules |
| --- | --- |
| S1 | IH1 |
| S2 | IH2 |
| S3 | IH2 |
| S4 | IH1, IH2, UP2, UP5, DK1 |
| S5 | UP2, UP5, SC2 |
| S6 | UP1 |
| S7 | UP3, UP1 |
| S8 | UP1, UP4 |
| S9 | UP4, UP6 |
| S10 | OP1, OP2, UP6, SC2 |
| S11 | OP1 |
| S12 | OP3, SC2 |
| S13 | OP3 |
| S14 | OP4, OP5, OP7, CO1 to CO4 |
| S15 | CO1, CO2, UP4 |
| S16 | DK1, DK2, SC2 |
| S17 | DK1 |
| S18 | DK1, UP2 |
| S19 | OP6 |
| S20 | BV0, BV1, BV2 |
| S21 | BV0, BV4, BV5 |
| S22 | SC1, SC3, CL2 |
| S23 | SC2, SC3 |
| S24 | IH1, IH3, CL3 (and #7 H7, H10) |
| S25 | IH2, IH3, CL2 |
| S26 | CL1, R3, R6 |
| S27 | OP1, OP5, UP2, DK1, DK2 |
| S28 | CO4 |
| S29 | IH3, CL2 |
| S30 | IH2 (#7 L4) |
| S31 | IH2 |

## 8. Approach

**The kinds of test**, as #7's part 8: **[AUTO]** component, integration and
system tests, in E3 once delphside/dark-portal#11 builds it; **[UT]** the
owner's, on E4 Functional testing; **[TT]** Claude's, on E5 Technical and load
testing or E6 Deployment rehearsal; **[PD]** on production.

**What runs, and where.**

- **[AUTO] component, the screen** (S5 to S23, S27, S28): `sql/profiles.sql`
  with the nine settings macros, on an in-process DuckDB in a temporary
  directory, over `gold.item_hour`, `gold.price_level_hour` and
  `reference.item` **seeded directly** with generated rows, since 336 hours
  replayed from bronze per case is heavy and says nothing more. This couples
  them to 5.4.2's and 5.4.5's columns, as #7's TD-E and TD-K are coupled. Each
  seeded row is consistent with the rules it does not test (`default_n` is
  what #7 P4 gives from the seeded flows, `fill_price` what the levels give),
  except S7, which seeds a stored value that differs from a recomputed one to
  show UP3.
- **[AUTO] integration, the transform** (S1): bronze replayed through
  `dp transform` as #7 does.
- **[AUTO] integration, the migration** (S2 to S4, S29 to S31): a lake built
  at migration 5 from replayed bronze, then migration 6 applied by
  `dp migrate`, the deploy's command (#55; until this branch rebases onto #55,
  the test waits for that command). S2 and
  S3 compare every table and column before and after, by row, to show nothing
  but the three null columns changed. S4 then replays hours with the new
  transform until *L* counting hours have accrued, asserting the usual price
  absent at *L* − 1 and present at *L*, each new hour's columns against
  `default_n(item, hour)` and `fill_price(item, hour, n)`, and the old hours
  still null. S29 exports before and after. S30 rebuilds the same lake from
  bronze and compares it with the live one: every column and hour equal,
  leaving out the three columns for hours before migration 6, and those
  columns filled in the rebuild for every hour.
- **[AUTO] system** (S22): about 400 constructed hours through `dp hourly`,
  then a fresh DuckDB loading `export/profiles.sql` over a copy of `export/`,
  compared row for row with `dp` over the lake for `usual_price`,
  `dip_hours`, `opportunity`, `below_vendor` and `below_vendor_often`.

**What is real, and what is stubbed.** Real: DuckDB, Parquet, the filesystem.
No clock is needed for the screen: the latest hour is the latest held hour in
the data. The settings are the module's values; S23 alone makes the macros
with other values (least hours 3, dip share 50%) to show the views read them.

**How time is manipulated.** By the hours seeded: window edges are hours in the
data. The transform and migration tests use #7's injected clock only where
`dp hourly` needs it.

**What state each test starts from.** An empty data folder with the
migrations applied, except the migration tests, which start at migration 5.
Expected values are computed by hand and written in the test.

**The datasets.** Prices in copper; *h0* is the latest hour; every hour is
held with span 1 unless stated; one item, `A`, unless stated. Interpolation is
at position (*n* − 1) × *p* counted from 0 between the sorted values, as
5.2.4 states. Every price level is a whole number of copper; a fill price with
hundredths is made by mixing two adjacent whole prices (for *N* 1000, 990
units at 945 and 10 at 946 give 945.01).

**The settings the datasets are generated from** (G21). Each boundary dataset
is generated by the test from the values the settings macros return, never
from a literal, so it still sits on its boundary when the owner settles a
proposed value:

| Symbol | Macro | Proposed value |
| --- | --- | --- |
| *W* | `usual_price_window_hours()` | 336 |
| *L* | `least_usual_price_hours()` | 72 |
| *c* | `auction_cut()` | 0.05 |
| *m* | `least_margin()` | 0.05 |
| *T* | `least_gold_per_hour()` | 1,000,000 copper |
| *s* | `lasting_dip_share()` | 0.10 |
| *t* | `turnover_window_hours()` | 24 |

- **Buy line**: *B*(*U*) = *U* × (1 − *c* − *m*), held to two decimals. The
  at-the-line case puts *f* = *B*(*U*), built from whole-copper levels as
  above; the over case *f* = *B*(*U*) + 0.01.
- **Least hours**: *L* − 1, *L* and *L* + 1 counting hours, with as many
  non-counting hours beside them.
- **Window edge**: hours *W* − 1 and *W* before h0.
- **High-volume**: sold *q* = 100 in each of the last *t* hours; *U*at =
  *T* ÷ 100 and *U*under = (*T* − 1) ÷ 100, both whole hundredths; h0's *f* =
  ⌊*B*(*U*under)⌋ − 1 whole copper, under both lines, so only high-volume
  separates the two.
- **Dip share**: *H* hours compared, the smallest multiple of 100 for which
  *s* × *H* is whole and *H* ≥ *L* (TD-K2 needs both); dip hours *s* × *H* (lasting), *s* × *H* − 1 (one-off)
  and *s* × *H* + 1 (lasting).

The worked datasets below are at the proposed values, for illustration; the
generated ones reduce to them when the macros return those values.

- **TD-U, the usual price and one opportunity.** 75 counting hours ending at
  h0, `default_n` and `fill_units` 1000 in each: 36 at 1000.00, one at
  1050.00, 37 at 1100.00, and h0 at *f* under 1000. Index 37 is 1050.00;
  positions 18.5 and 55.5 fall between equal values; so *U* = 1050.00, *p25* =
  1000.00, *p75* = 1100.00. Buy line 945.00. Sold estimate 1000 in each of the
  last 24 hours: high-volume (1,050,000).
  - h0's levels: 945×1000, 1000×1500, 1049×500, 1050×700, 1100×2000; *f* =
    945.00 covering 1000.
  - Opportunity: buy line 945.00; margin per unit 52.50; margin 52,500.00;
    `below_range` 0.55; `volatility` 100 ÷ 1050; `hourly_sales_units` 1000,
    `hourly_sales_copper` 1,050,000; `resell_hours` 3000 ÷ 1000 = 3.0, the 700
    at 1050 not counted; dip hours 1, hours compared 75, `one-off`.
  - Variants of h0 for S10: 944×1000 (*f* 944.00, listed); 990 at 945 and 10
    at 946 (*f* 945.01, not listed). *U* and the range are unchanged by
    either.
  - D3.7: a variant with 75 counting hours whose median is 1049.95: unrounded
    buy line 944.955, held 944.96 (half away from zero). *f* 944.96 is listed,
    the comparison being with the held line (UP6); *f* 944.97 is not.
- **TD-U2, interpolation and rounding once.** 72 counting hours, 36 at
  1000.00 and 36 at 1100.00: median 1050.00. 36 at 1000.00 and 36 at 1000.01:
  position 35.5, median 1000.005, held 1000.01. For D2.7, 74 counting hours:
  h0 at 900.00, 36 at 1000.00 and 37 at 1000.01, high-volume: the median at
  position 36.5 is 1000.005 (held 1000.01); the buy line from it is 900.0045
  → 900.00, not 0.90 × 1000.01 = 900.009 → 900.01; h0 is listed either way;
  margin per unit 950.00475 − 900.00 → 50.00, not 50.01 from the held *U*. 72 hours, 18 at 1000.00 and 54 at 1004.00: the 25th
  percentile at position 17.75 is 1003.00, the median 1004.00.
- **TD-U3, the ladder's cut-off.** As TD-U, with 200,000 units at 1049 (200
  hours of depth, past the 48-hour cut-off): `resell_hours` counts them all.
- **TD-N, least hours.** 300 held hours: partial-fill hours, sell-out rows and
  held hours with no row for `A`, beside *L* − 1, *L* or *L* + 1 counting
  hours (71, 72, 73 at the proposed value).
- **TD-N2, each hour's own *N*.** Hours whose stored `default_n` is 10 and
  `fill_price` that of 10 units, beside a latest `default_n` of 1000; one
  stored value deliberately differs from `fill_price(item, hour, 10)`.
- **TD-W, the window's edge.** *W* + 1 consecutive held hours (337), each a
  counting hour, the hours *W* − 1 and *W* before h0 at 100,000.00 and the
  rest at 1000.00: `usual_price`'s `hours` is *W* (336), not *W* + 1 (the
  hour *W* before wrongly in) nor *W* − 1 (the hour *W* − 1 before wrongly
  out); *U* 1000.00. A second world with one missed hour 200 hours back: the
  window holds *W* − 1 hours, the span-2 hour after the gap among them, so
  `hours` is *W* − 1 (335).
- **TD-H, high-volume.** *L* + 10 counting hours, `default_n` 100, sold 100 in
  each of the last *t* hours. At the proposed values: every counting hour
  but h0 at *U*at = 10,000.00, h0 at *f* = 8,998 (whole copper), *B* =
  9,000.00: 100 × 10,000.00 = 1,000,000, high-volume, listed. The same with
  every hour but h0 at *U*under = 9,999.99: *B* = 8,999.99, *f* 8,998 still
  under it, 100 × 9,999.99 = 999,999, not high-volume, not listed: only the
  high-volume rule excludes it. Variant: one hour of the *t* sold 76, mean
  99: 990,000, not listed.
- **TD-H2, the turnover window.** No sales; a span-2 hour of sold 4800 (left
  out); a span-1 hour with no row (0); the first hour collected.
- **TD-R, the range.** *f* exactly *p25* (0); *f* inside (negative); 72 hours
  at one price and h0 under the line (null, volatility 0).
- **TD-K, dip share**, at the proposed *s* (*H* = 100; generated as part 8
  says). 100 counting hours (so 100 hours compared, h0 being a counting hour),
  `default_n` 100: 10 at 900.00 (h0
  among them), 39 at 1000.00, 2 at 1050.00, 49 at 1100.00: *U* = 1050.00
  (positions 49 and 50 both 1050), line 945.00. 10 of 100: `lasting`. Variant:
  one 900.00 other than h0 becomes 945.01: 9, `one-off`; one becomes 945.00:
  still 10. Variant: 11. For S18, 20 more held hours, at 900.00 or under but
  each a sell-out, a missing row or a partial fill: counts unchanged.
- **TD-K2, today's line.** TD-K's *H* hours (100), held one after another and
  ending at h0, so the first of them, *K1*, is *H* − 1 hours before h0. Before
  them, *W* − *H* missed hours (236), generated from *W*, then a block of
  *H* − 1 held counting hours (99) ending *W* hours before h0. The block is
  outside today's window, which runs from *W* − 1 hours before h0, so today's
  *U*, range and line are TD-K's: 1050.00, 1000.00 to 1100.00, line 945.00.
  *K1*'s own window runs back *W* − 1 hours from *K1* and holds the whole
  block, so *K1*'s own *U* is over *H* counting hours (the block and *K1*),
  at least *L* (72) since the generator takes *H* ≥ *L*. *K1*'s span is
  *W* − *H* + 1 (237), which counting ignores.
  - (a) The block at 1300.00, *K1* one of TD-K's 39 hours at 1000.00. *K1*'s
    own *U*: 100 values, 1000.00 then 99 at 1300.00, position 49.5, 1300.00;
    its own line 1170.00. *K1* is under its own line and over today's: not a
    dip. Dip hours 10 of 100, `lasting`.
  - (b) The block at 800.00, *K1* at 940.00 in place of one of TD-K's 1000.00
    hours. *K1*'s own *U*: 99 at 800.00 then 940.00, position 49.5, 800.00;
    its own line 720.00. *K1* is over its own line and under today's: a dip.
    Today's 100 values: 10 at 900.00, 940.00, 38 at 1000.00, 2 at 1050.00, 49
    at 1100.00; positions 49 and 50 are 1050.00, so *U* 1050.00, *p25* 1000.00
    (24.75), *p75* 1100.00 (74.25), line 945.00. Dip hours 11 of 100,
    `lasting`.
- **TD-RK, ranking.** Three opportunities with margins 52,500.00, 10,000.00
  and 1,000.00, in that order; two more with equal margins, items 20 and 7,
  ordered 7 then 20; and a lake with none.
- **TD-P, a partial fill.** TD-U with h0 at 600 units at 900.00 against
  `default_n` 1000. h0 is not a counting hour: *U* is over the other 74,
  sorted 36 at 1000.00 (indices 0 to 35), 1050.00 (36), 37 at 1100.00 (37
  to 73); position 36.5 between 1050.00 and 1100.00, *U* = 1075.00, *p25*
  1000.00 (position 18.25), *p75* 1100.00 (54.75), buy line 967.50. Listed,
  `fill_units` 600, margin per unit 1021.25 − 900.00 = 121.25, margin
  72,750.00. h0 is added to the dip hours and the hours compared: 1 of 75,
  `one-off`. A variant with h0 a full fill at 900.00: a counting hour, 75 in
  *U*, position 37, *U* = 1050.00, 1 of 75.
- **TD-V, below vendor now.** Item `V` (ID 1001), vendor sell price 500:
  levels 400×3 (2 listings), 450×6 (3), 499×2 (1), 500×5, 600×1: rows 400
  (units 3, listings 2, profit 300), 450 (6, 3, 300) and 499 (2, 1, 2). Item
  `W` (ID 1002), vendor sell price 500, level 200×1: profit 300. Order: `V`
  400, `V` 450, `W` 200, `V` 499. Profit ties three ways at 300: item ID puts
  `V` before `W`, and between `V`'s two rows, tied on profit and item, the
  unit price decides, 400 before 450 (ascending, 5.2.4 at 4bae789). `V` is not high-volume and has no *U*.
  Item `Z`, vendor sell price 0, level 1×5: no row. Item `Q`, no reference
  row, level 1×5: no row.
- **TD-V2, how often.** Item `V` over 337 held hours: 3 hours with lowest 400
  (units under 500: 5, 5, 3), one at 500, one sell-out, one with no row, and
  the hour *W* before at 400×9 (out): hours 3, units 13. Item `X`, never below:
  no row. Item `Y` with 3 hours, ordered with `V` by item ID; item `M` with 5
  hours, first. Item `Q`, no reference row, below in every hour: no row.
- **TD-T, the transform's columns.** An hour with 1500 units against *N* 1000;
  one with 600; a sell-out; the first hour (`default_n` 1); the hour after a
  gap; levels 1×1, 2×1, 2×1 at *N* 3 → 1.67.
- **TD-M, the migration.** Four weeks of replayed bronze at migration 5, with
  sell-outs and a gap, item `A` listed in every hour with a full fill; an
  export taken; then migration 6. Then *L* + 8 hours replayed: after *L* − 1
  `A` has no usual price, after *L* it has one over those *L* alone; the old hours, null,
  are neither counting hours nor hours compared. The export after the
  migration has every old hour's `item_hour` file rewritten with the three
  columns null. The hour exactly the hourly keep old leaves at the next
  `dp daily`. For S30, the same bronze rebuilt: the old hours' three columns
  filled there and null in the live lake, and left out of the comparison.

**[UT] on E4**, the owner's moves, for #8's *Functional user tests* list:

- UT1: after at least 72 hours of collection, pull the export, open the
  notebook and read the opportunity table: ranked by margin, every column of
  OP7, the kind shown.
- UT2: for two opportunities, check the fill price and the units below the
  usual price against the in-game auction house within the hour; read one
  item's chart: the hourly fill price over the hourly keep against a flat band
  of the latest usual range.
- UT3: read the two below-vendor lists; for one row of *now*, check in game
  that the listing is there or was bought.

**[TT]**, Claude's moves, for #8's *Technical tests* list:

- TT1 (E5): over 72 hourly runs with the new transform, every hour's
  `transform` and `export` inside the hourly processing bound (5 min, #7 H10)
  and 1 GB (#7 H7); the time the three columns add reported against the same
  steps before the change.
- TT2 (E5): migration 6 on a lake of the hourly keep at production's size
  (about 10,500 items, 672 hours), applied by `dp migrate`: passes where it
  completes inside the deploy's changing wait that #55's 5.4.1 sets, its time
  reported. Then the next hourly run: its `transform`
  and the `export` rewriting all 672 `item_hour` files timed against the
  hourly processing bound (5 min, #7 H10) and 1 GB.
- TT3 (E5): the notebook's load of `export/profiles.sql` and its read of the
  three views over a production-sized export: time and memory reported for the
  owner to judge (CL3); not judged by the test.
- TT4 (E6): deploy from production's level by delphside/dark-portal#11's
  rehearsal path: migration 6 applied once, the next hourly run fills its hour
  and its export rewrites every exported hour's `item_hour` file, and a client
  reading the export after the deploy loads the screen, which lists no
  opportunity until 72 counting hours have accrued (O17).

**[PD]**, one per row of #8's post-deployment checks, from the export the owner
pulls:

- PD1 (R3): once 72 counting hours have accrued after the deploy (about
  three days), the owner reads the
  screen and checks one opportunity in game within the hour; he says whether
  the *one-off* and *lasting* calls match what he sees over the next days.
- PD2 (R6): the owner reads the below-vendor lists for a week and checks one
  row of *now* in game.

## 9. Test names

All of these are **[AUTO]**.

### Item hour's stored fill price

- `item_hour_stores_the_default_n_at_the_hour`
- `item_hour_stores_the_fill_price_and_units_at_its_default_n`
- `item_hour_fill_units_are_fewer_than_n_where_fewer_are_listed`
- `item_hour_fill_price_and_units_are_null_on_a_sell_out_row`
- `item_hour_default_n_is_1_at_the_first_hour_collected`
- `item_hour_fill_price_rounds_half_away_from_zero_to_two_decimals`

### The migration and the export

- `migration_6_adds_the_three_columns_null_for_every_hour_held`
- `migration_6_changes_no_other_column_or_table`
- `migration_6_is_recorded_once_and_not_reapplied`
- `first_transform_after_migration_6_fills_its_hour`
- `hours_held_before_migration_6_keep_their_columns_null`
- `usual_price_is_absent_until_the_least_counting_hours_after_the_migration`
- `hours_null_from_before_the_migration_are_neither_counting_nor_compared`
- `export_rewrites_old_hour_files_with_the_new_columns_null`
- `export_rewrites_an_hour_file_whose_columns_differ_oldest_first`
- `export_with_no_column_difference_writes_nothing`
- `dp_migrate_applies_migration_6`
- `rebuilt_lake_fills_the_three_columns_for_every_hour_it_replays`
- `rebuilt_lake_equals_the_live_lake_but_the_three_columns_before_the_deploy`

### The usual price

- `usual_price_is_null_one_counting_hour_short_of_the_least`
- `usual_price_is_present_at_the_least_counting_hours`
- `usual_price_counts_only_hours_whose_fill_covers_their_full_n`
- `usual_price_ignores_sell_outs_and_hours_without_a_row`
- `usual_price_counts_the_hour_after_a_gap`
- `usual_price_window_holds_the_hour_and_the_window_less_one_before`
- `usual_price_window_excludes_the_hour_a_window_before`
- `usual_price_reads_each_hours_stored_fill_price_at_its_own_n`
- `usual_price_gives_the_counting_hours`
- `usual_price_leaves_out_a_partial_fill_latest_hour`
- `usual_price_is_the_median_and_its_range_the_quartiles`
- `usual_price_interpolates_between_the_two_middle_hours`
- `usual_price_rounds_an_interpolation_half_away_from_zero`
- `usual_range_interpolates_the_25th_percentile`

### Opportunities

- `opportunity_at_the_buy_line_is_listed`
- `opportunity_a_hundredth_over_the_buy_line_is_not_listed`
- `buy_line_is_the_usual_price_less_the_cut_less_the_least_margin_to_two_decimals`
- `item_without_a_usual_price_is_not_screened`
- `item_with_nothing_listed_at_the_latest_hour_is_not_screened`
- `high_volume_at_exactly_the_least_gold_per_hour`
- `not_high_volume_one_copper_under_the_least_gold_per_hour_with_fill_under_the_line`
- `item_with_no_sales_is_never_high_volume`
- `hourly_sales_mean_leaves_out_hours_after_a_gap_and_counts_missing_rows_as_zero`
- `margin_per_unit_is_usual_price_less_cut_less_fill`
- `margin_is_margin_per_unit_times_the_units_the_fill_covers`
- `buy_line_and_margin_are_rounded_once_from_the_unrounded_usual_price`
- `fill_equal_to_the_held_buy_line_qualifies`
- `high_volume_compares_with_the_held_usual_price`
- `partial_fill_at_the_latest_hour_is_screened_with_margin_on_its_units`
- `opportunities_are_ranked_by_margin_then_item_id`
- `opportunity_shows_the_items_name`

### The risk columns

- `below_range_is_positive_under_the_25th_percentile`
- `below_range_is_zero_at_the_25th_percentile`
- `below_range_is_negative_inside_the_range`
- `below_range_is_null_where_the_range_has_no_width`
- `volatility_is_the_range_width_over_the_usual_price`
- `hourly_sales_are_in_units_and_in_copper_at_the_usual_price`
- `resell_hours_count_units_strictly_below_the_usual_price`
- `resell_hours_count_units_past_the_depth_ladder_cut_off`

### Dip hours and kind

- `dip_hours_count_counting_hours_at_or_below_todays_buy_line`
- `partial_fill_latest_hour_joins_dip_hours_and_hours_compared`
- `kind_is_dip_hours_over_hours_compared`
- `dip_hours_use_todays_buy_line_not_each_hours_own`
- `sell_outs_missing_rows_and_partial_fills_are_in_neither_count`
- `kind_is_lasting_at_exactly_the_lasting_dip_share`
- `kind_is_one_off_just_under_the_lasting_dip_share`

### Below the vendor price

- `below_vendor_lists_each_price_level_under_the_vendor_sell_price`
- `below_vendor_profit_is_the_difference_times_the_units_with_no_cut`
- `below_vendor_omits_a_level_at_the_vendor_sell_price`
- `below_vendor_never_lists_an_item_whose_vendor_sell_price_is_0`
- `below_vendor_leaves_out_an_item_without_a_reference_row`
- `below_vendor_names_no_auction_id`
- `below_vendor_includes_items_that_are_not_high_volume`
- `below_vendor_is_ranked_by_profit_then_item_then_unit_price`
- `below_vendor_tied_on_profit_and_item_is_ordered_by_unit_price`
- `below_vendor_often_counts_hours_whose_lowest_is_under_the_vendor_sell_price`
- `below_vendor_often_sums_the_units_under_it_over_those_hours`
- `below_vendor_often_ignores_sell_outs_and_the_hour_a_window_before`
- `below_vendor_often_has_no_row_for_an_item_never_below`
- `below_vendor_often_leaves_out_an_item_without_a_reference_row`
- `below_vendor_often_is_ranked_by_hours_then_item`

### Clients and settings

- `export_profiles_sql_gives_the_screen_the_same_numbers_as_dp`
- `export_profiles_sql_carries_the_six_screen_settings_macros`
- `screen_reads_each_setting_from_its_macro`
- `boundary_datasets_follow_the_settings_macros`

## 10. Gaps

The gaps of the first version, closed at 7469707, each with the rule or
condition that covers it:

- G1, a partial fill at the latest hour: screened, margin on `fill_units`
  (OP1, OP5, D3.6, TD-P). Closed.
- G2, partial fills and the dip share's denominator: an earlier partial fill
  is neither a dip hour nor an hour compared (DK1, DK2, D8.7). Closed; the
  latest hour's case is G22.
- G3, the quantile method and arithmetic: interpolated; every derived price to
  two decimals, half away from zero; the ratios `DOUBLE` (UP6, CO1 to CO4,
  D2.5, D2.6, D3.7). Closed; G25, G26 and G28 refined it.
- G4, span in the usual price: every held hour, span over 1 included (UP1,
  D1.11). Closed.
- G5, which *N*: each hour's own (UP3, D1.12). Closed.
- G6, hourly sales in gold: at the usual price, in copper (CO3). Closed.
- G7, *no sales seen* unreachable: removed; an item that sold nothing is never
  high-volume (OP3, D4.4). Closed.
- G8, time to resell from the ladder: from the price levels below *U* (CO4,
  D7.3, TD-U3). Closed.
- G9, ties in margin: by item ID (OP6, D9.2). Closed.
- G10, the settings in `profiles.sql`: every setting a named macro, the
  auction cut a 5.4.1 setting (SC2, SC3, D15). Closed.
- G11, the migration near the keep's edge. Closed, superseded at d545f03:
  migration 6 backfills nothing (IH2).
- G12, the migration against the export: an hour file whose columns differ is
  rewritten, here with the new columns null (IH3, D13.8, S29). Closed.
- G13, the migration's bounds and failure. Closed, superseded at d545f03: it
  adds columns only (IH2); `dp migrate` runs it (G29).
- G14, the screen's read time: measured, not bounded (CL3, TT3). Closed.
- G15, no reference row: left out of both below-vendor lists; the opportunity
  shows the name (BV0, OP7, D10.7, D11.9). Closed.
- G16, *how often*'s rows and orders: vendor sell price above 0, items with at
  least one hour, orders stated (BV0, BV2, BV4, BV5). Closed.
- G17, the views' columns: in 5.4.5 (OP7, CO1 to CO4, DK2, BV1, BV4). Closed.
- G18, the chart: a flat band of the latest range over the hourly keep (CL1,
  UT2). Closed.
- G19, two medians of the same hours: intended (UP7). Closed.

The gaps of the later versions, closed at 342ef8d, d545f03 and a2aa0d6, or settled by #55 at rebase:

- G22, a partial fill at the latest hour against the dip count: it is added to
  the dip hours and the hours compared, and *U* keeps to the counting hours
  (d545f03; DK1, D8.8, TD-P, S27). Closed.
- G23, the migration against the hourly processing bound: migration 6 adds
  columns only and runs at the deploy, not in an hourly run (d545f03; IH2).
  Closed; `dp migrate` runs it (G29).
- G24, the migration over the hourly run time limit: moot, since it backfills
  nothing (d545f03; IH2). Closed.
- G25, the interpolation's convention: linear at (*n* − 1) × *p*, as
  `quantile_cont` (342ef8d; UP6, D2.6, TD-U2). Closed.
- G26, where the derived figures round: computed from the stored fill prices
  with nothing rounded between steps, held to two decimals once (342ef8d and
  d545f03; UP6, D2.7, TD-U2). Closed.
- G27, whether a partial-fill latest hour joins *U*'s counting hours: no; it
  joins only the dip hours and hours compared (d545f03; DK1, S27). Closed.
- G28, what the held figures are compared against: every comparison
  (high-volume, the buy line, the dip hours) uses the held two-decimal figures
  (a2aa0d6; 5.2.4 *The usual price*; UP6, D3.7, TD-U, S10). Closed.
- G29, which command applies migration 6: the deploy's `dp migrate`, inside
  its changing wait; delphside/dark-portal#55 *Design Turpin adoption for Dark
  Portal* brings it and rewrites 5.4.2 *`meta`* line 131. Settled by #55 at
  rebase (IH2, D13.10, S31, TT2).
- G30, a rebuilt lake against the live one: a rebuild fills the three columns
  for every hour it replays, and a comparison of the two leaves them out for
  hours before the deploy (a2aa0d6; 5.4.2 *Gold*; D13.9, O22, S30). Closed.

The gaps open now:

| Gap | What would make the missing test fail | What it would take to close it | Why it is acceptable for now |
| --- | --- | --- | --- |
| G20 E3 to E6 are not built (delphside/dark-portal#11). | [AUTO], [UT] and [TT] have nowhere to run. | delphside/dark-portal#11's packages land first. | delphside/dark-portal#8 already waits on delphside/dark-portal#11. Not a question for the owner. |
| G21 The proposed values (72 hours, 5% least margin, 100 gold, 10%) are reviewed from the first weeks' data. | A dataset fixed to a literal leaves its boundary when the owner settles a value. | None: the boundary datasets are generated from the settings macros (part 8, *The settings the datasets are generated from*); `boundary_datasets_follow_the_settings_macros` runs S5, S10, S12 and S16 with other macro values. | Not a question for the owner. |
| G31 *new*, the direction of the tie-breaks. Closed at 4bae789: 5.2.4 now ranks the lowest item ID and unit price first. | TD-V and TD-RK assume ascending, as stated. | None. | Closed. |
