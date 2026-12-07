# Step 0 pilot, attempt 1 — analysis (filed 2026-12-01)

Notebook: Kaggle notebook (hosting account name withheld in this
deposited copy), Version 1,
committed 2026-12-01 11:10:47 CST, CPU, Internet ON. Wall run 779.5 s;
script elapsed 770.9 s of the 7,200 s ceiling. Harvested to pilot/harvest/
(13 files). Script: pilot.py, sha256 c850492dc83dc39fe8108b1561408b9ff97e6a859954d01fe1631ad1f5521065.

## What the numbers say

- Batch cap: 10 is the largest accepted batch. 25/50/100 return HTTP 422,
  code 611, "logIndexes in body should have at most 10 items". The plan's
  contingency is engaged: Step 1's bar states 10.
- Parallelism tuning (1,000 entries per level, from index 300,000,000):
  1 worker 13.46/s; 4 workers 54.42/s; 8 workers 102.58/s; 16 workers
  184.12/s; 32 workers 326.71/s; 64 workers 229.64/s with error share
  0.066. Levels 1-32 showed error share 0.0 over their 1,000-entry windows.
  Chosen configuration: 32 workers.
- Phase D checkpoint-resume (10,000 entries from 200,000,000):
  no_gap_no_overlap = FALSE. Reference fetched 5,450 of 10,000
  (error share 0.5005, 455 failed requests); pre half fetched 3,730 of
  5,000; post half 1,600 of 5,000. Union 5,330, overlap 0, union does not
  equal the reference.
- Phase C main span (100,000 entries from 100,000,000, 10 segments):
  total fetched 48,090. Per-segment error shares 0.51-0.69; failed
  requests roughly equal missing entries divided by 10, so whole batches
  failed. Effective fetched rates 64-108/s at 32 workers, against the
  tuning window's 326.71/s at the same level.

## Failure mode

Server-side throttling under sustained parallel load. The short tuning
windows (1,000 entries, about 3 s at 32 workers) never sustained the load
long enough for the throttle to engage, so the chosen 32-worker level was
unsustainable at span scale: at 5,000-10,000 entries the endpoint fails
roughly half of all requests, and the script's three-attempt retry with
0.5-1 s backoff cannot recover them. The resume demonstration's failure
is downstream of the same cause: the reference fetch itself lost 45.5
percent of its entries, so the union could not equal it; the checkpoint
logic itself shows no defect (overlap 0, the split halves are disjoint).

## Pilot instrument defect (mine, not the endpoint's)

The tuning phase measured a 1,000-entry window per level. The plan's
tuning rule reads "the highest level whose fetch-error share stays under
1 percent" for a SUSTAINED rate; a 3-second window cannot establish a
sustained rate. The repair: tune on 5,000 entries per level, record the
HTTP status of every failed request, honor Retry-After, and back off
2/5/10 s across four attempts.

## Landed state, per the plan's under-completion branch

Partial span 48,090 is at or over 25,000 entries and per-segment rates
are recorded, but the checkpoint-resume demonstration did NOT complete
(the union does not equal the reference). The branch therefore reads:
the pilot has NOT landed. One re-attempt on the alternate host (Colab)
is pre-authorized under the same ceiling, on a fresh disjoint span with
the repaired tuning. If the re-attempt also fails to land, Step 0 cannot
close, no acceptance is recorded, and the round stops and escalates to
the author.

## What the attempt already establishes for the (n)(1) computation

The best measured rate anywhere is the short-window 326.71/s at 32
workers, against the growth-corrected line of about 1,265 entries/s
and the regrade rate of about 1,392/s. Even the most favourable reading
is a factor of about 3.9 short of the line; the sustained fetched rate
at span scale is 64-108/s, a factor of 12-20 short. No reading of
attempt 1 reaches the line. The re-attempt's job is to measure the
sustainable rate honestly, not to chase the line.
