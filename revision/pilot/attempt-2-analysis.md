# Step 0 pilot, attempt 2 — analysis (filed 2026-12-01)

Notebook: a Colab notebook (drive link and account identity withheld
in this deposited copy),
runtime started 2026-12-01 16:08 CST.
Wall run about 28 minutes; script elapsed 1,689.1 s of the 7,200 s ceiling.
Harvested to pilot/harvest-attempt2/ (13 files). Script: pilot_v2.py,
sha256 2cdd31cfb53508bc1416ca8d0736329edd68f049b6a59504207b52668f59a761.

## What the numbers say

- Batch cap: 10 confirmed again. 25/50/100 return HTTP 422, code 611.
- Parallelism tuning (5,000 entries per level, from index 500,000,000):
  1 worker 20.14/s, error share 0.0; 4 workers 80.61/s, 0.0; 8 workers
  83.83/s, 0.0132; 16 workers 81.56/s, 0.0484; 32 workers 191.72/s, 0.0.
  Chosen configuration: 32 workers.
- Phase D checkpoint-resume (10,000 entries from 600,000,000):
  no_gap_no_overlap = FALSE. Reference fetched 9,080 of 10,000; pre half
  4,420 of 5,000; post half 4,370 of 5,000. Union 8,790, overlap 0, union
  does not equal the reference.
- Phase C main span (100,000 entries from 400,000,000, 10 segments):
  total fetched 89,820. Per-segment error shares about 0.06-0.13;
  failed requests roughly equal missing entries divided by 10. Fetched
  rates 73-150/s.
- Every recorded failure is HTTP 429. No other status appears anywhere
  (the per-phase failed_by_status values in the record are cumulative
  snapshots of one counter, not per-phase counts).

## Failure mode

The endpoint rate-limits (429) sustained parallel retrieval. The tuning
window at 32 workers showed error share 0.0 because its 429s recovered
on retry inside the window; at span scale the retries exhaust and about
10 percent of batches are lost. The resume demonstration fails
downstream of the same cause: the reference fetch itself loses about 9
percent of its entries, so the union cannot equal it. The checkpoint
logic shows no defect (overlap 0 in both attempts).

## Pilot instrument defect (mine, not the endpoint's)

The tuning selection picked the fastest level whose window error share
was 0.0. That rule is not the plan's rule faithfully applied: the plan
says the highest level whose fetch-error share stays under 1 percent,
measured for a SUSTAINED rate. The 4-worker level is the highest level
with zero 429s at all (no failures even on retries, error share 0.0
over 5,000 entries at 80.61/s); the 8- and 16-worker levels already
exceed 1 percent in their windows. The 32-worker choice rested on a
window artifact. A third attempt at 4 workers would fetch the full span
at about 80/s (100,000 entries in about 21 minutes) with the resume
demonstration completable.

## Landed state, per the plan's under-completion branch

Partial span 89,820 is at or over 25,000 entries and per-segment rates
are recorded, but the checkpoint-resume demonstration did NOT complete.
The branch therefore reads: the pilot has NOT landed. Attempt 2 was
the one pre-authorized re-attempt; it is spent. The plan says: Step 0
cannot close, no acceptance is recorded, and the round stops and
escalates to the author.

## What the two attempts establish for the (n)(1) computation

Best measured rate anywhere: 191.72/s in a short window (attempt 2,
32 workers); sustained fetched rates 73-150/s at span scale; the
error-free sustainable rate is about 80/s (4 workers). Against the
growth-corrected line of about 1,265 entries/s and the regrade rate of
about 1,392/s, every reading is short by a factor of about 6.6 to 17.
No reading of either attempt reaches the line. The (n)(1) computation
from a landed pilot at 4 workers would still read far short of the
line; landing the pilot licenses Acceptance One and the Step 1
benchmark, it does not make the premise true.
