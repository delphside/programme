<!-- markdownlint-disable-file MD041 -->
<!--
Copy to the application's capacity plans,
`3.n.3-capacity-plan/<OWNER>_CP_<yyyy>_<mm>.md` (`<OWNER>` is the application's
code in records/2.1), and fill it in. Where the plan goes, its name and when it
may change are docs/1.2, *Which document goes where*. The application's own
answers (who measures it, where the numbers come from, its resources and the
commands that read them) are in a README beside its plans.

Guidance is in comments like this one, and is deleted as you go. Italic text is
a placeholder. Everything else is kept.
-->

# Capacity plan, *Month Year*

**Measured on production, *date*.** *Say here if anything was measured
elsewhere or estimated, and which.*

## What is consumed, against what ceiling

<!--
Every resource. An absent ceiling is a finding. The rows are the application's
own.
-->

| Resource | Consumed | Ceiling | Headroom |
| --- | --- | --- | --- |
| **a resource** | | | |
| — a part of it | | | |

*One sentence on whether anything is close to a ceiling. If nothing is, say
so.*

## Which number moves first

<!--
The resource whose growth is least bounded, and what bounds it. Name the
mechanism behind the growth: a row that grows because nothing deletes it is a
different problem from one that grows with use.

Where a planned bound, such as a job that deletes old rows, is still to be
built, name the issue that owns it.
-->

*The resource, the mechanism and the issue that owns any bound still to be
built.*

## What would have to change before a ceiling is reached

| Ceiling | Reached by | What would have to change |
| --- | --- | --- |
| | | |

## What is not known, and is the next thing worth measuring

<!--
The gaps. A measurement of an idle service says nothing about load: say so
every time it is true.

Anything with no ceiling set belongs here until one is set.
-->

*The gaps, and what to measure next.*

## History, and where it is heading

<!--
One column per period, most recent last: keep the metric column and the last
12 period columns.

Add the period's rows to the `measurements.csv` beside the plans, then run,
from the application's checkout:

    programme/scripts/reports/capacity-chart.py --table      # the history table
    programme/scripts/reports/capacity-chart.py --summary    # the forecast table
    programme/scripts/reports/capacity-chart.py --write      # the charts
-->

*Paste the history table here.*

### What the forecast says, and how much to believe it

<!--
Paste the summary table. Read the `forecast` column first. Its word comes from
the fit's relative root mean square error (RRMSE):

| Forecast | RRMSE | What the plan does with it |
| --- | --- | --- |
| *reliable* | at most 5% | plan against it |
| *possibly inaccurate* | at most 15% | say so beside any reading of it |
| *inaccurate* | above 15% | plan against no such row: measure it more, or ask why the metric is volatile |
| *not enough data* | none: fewer than three measurements, or a mean of zero | say so beside any reading of it |
-->

*Paste the summary table here.*

### Each metric, against its ceiling

<!--
`--write` generates a chart per metric: bars for what was measured, a
regression line projected forward and the ceiling marked.

One cell per chart in its `charts/` folder. The names in this example are
placeholders:

| | |
| --- | --- |
| ![metric one](charts/metric-one.svg) | ![metric two](charts/metric-two.svg) |
-->

| | |
| --- | --- |
| *chart of one metric* | *chart of another metric* |

<!--
Then say what it means, which the table cannot:

- which rows are moving, and whether the movement is use or accumulation;
- for anything moving, when it reaches its ceiling at this rate: a month, or
  *not within the horizon*. `capacity-chart.py` prints, per metric, a number of
  periods for a rising metric that crosses its ceiling; *already at or past its
  ceiling* for a rising metric already there; *not within the horizon* for a
  metric that is not rising or does not cross within its search; and *no
  ceiling to meet* where none is set. Say plainly when a resource already sits
  at its ceiling, whatever the script prints;
- whether any extrapolation here is worth acting on yet, and if not, what
  would change that.
-->

*Which rows are moving, when each reaches its ceiling and whether to act.*

## Transaction thresholds and throttle limits

<!--
An application that serves no transactions answers *none, because…*. Until its
thresholds are derived, say which issue will derive them (Tile Lite Elite's is
delphside/tile-lite-elite#405 *WP C Del 4 of 6: Thresholds and limits*).

Recompute these every month, in this order, and say where a recomputed
threshold disagrees with the limits configured:

- the utilisation threshold is the share of the ceiling the owner allows load
  to use, set for normal running and for degraded running;
- the workload threshold is that ceiling inverted into transactions per second;
- the service level is how often the owner accepts refusing organic traffic,
  and picks the peak that is sized for;
- the spike allowance is the owner's burst above that peak, and for how long.
-->

| Step | This month |
| --- | --- |
| 1. hardware ceiling | |
| 2. utilisation threshold (normal / degraded) | |
| 3. workload threshold (transactions/s) | |
| 4. peak, at the service level | |
| 5. spike allowance | |
| 6. throttle limits, which follow | in the next table |

| Limit | Derived | Configured | Agree? |
| --- | --- | --- | --- |
| | | | |

## How this was measured

*The commands, and who ran what where a figure needed production access.*
