# queueops

Small Python + SQLite tool I built to analyze support/ops ticket queues, SLA breaches, stage bottlenecks, and basic Lean Six Sigma metrics without pulling in heavy dependencies.

Everything runs on the Python standard library and SQLite.

## What it calculates

- **SLA compliance and first-pass yield** per queue and overall (tracking breaches, reopens, and escalations).
- **Cycle time stats**: mean, median, p90, p95, and max across triage, investigation, and resolution stages.
- **Six Sigma quality**: DPMO, yield percentage, and sigma level (with the standard 1.5 sigma shift, 3 defect opportunities per ticket).
- **Little's Law WIP**: estimates work in progress from arrival rate and average cycle time.
- **I-MR control limits**: flags tickets that spike past the 3-sigma upper control limit.
- **Pareto breakdown**: ranks issue categories by defect share so it is obvious what to fix first.

## Quick start

Requires Python 3.10+.

```bash
# run the bundled 40-ticket sample and generate report.html
python -m queueops demo
```

Or step by step with your own CSV:

```bash
python -m queueops import data/sample_tickets.csv --db ops.db
python -m queueops analyze --db ops.db
python -m queueops report --db ops.db --out report.html
python -m queueops export --db ops.db --out queue_summary.csv
```

To view it in a browser with a live `/api/metrics` endpoint:

```bash
python -m queueops serve --db ops.db --port 8080
```

## Example output

```text
queueops summary
----------------------------------------------------
Tickets analyzed   : 40 (16.4h window)
SLA compliance     : 77.5% (9 breaches)
First-pass yield   : 80.0% (6 reopens, 7 escalations)
Cycle time (mins)  : mean 33.73 | median 32.25 | p90 44.65 | p95 50.07
Little's Law WIP   : 1.37 tickets (2.44/hr arrival rate)
Six Sigma quality  : 2.4 sigma | 183333.3 DPMO | 81.67% yield
I-MR control band  : LCL 0.0 | CL 33.73 | UCL 81.16 (2 outliers)
Main bottleneck    : investigation (19.05m avg, 56.5% of cycle)
```

## CSV columns

`ticket_id, queue, sla_target_mins, agent, team, category, priority, created_at, first_response_mins, triage_mins, investigation_mins, resolution_mins, reopened, escalated`

## Tests

```bash
python -m unittest discover -s tests -v
```
