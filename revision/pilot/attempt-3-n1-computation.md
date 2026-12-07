# Step 0 pilot, attempt 3 — (n)(1) computation (filed 2026-12-03)

Source: pilot/harvest-attempt3/pilot-record.json (script pilot_v3.py,
sha256 70f79bca…; notebook: a Colab notebook, drive link withheld in
this deposited copy).

## Pilot landed

Attempt 3 ran on Colab at a fixed 4 workers (author's ruling 2026-12-03),
fresh spans (confirmation 550M, resume 650M, main 450M). Results,
parent-verified from the record file:

- Phase A: batch cap 10 again (25/50/100 return HTTP 422, code 611).
- Phase B confirmation: 5,000 of 5,000 fetched at 55.42/s, error share 0.0.
- Phase D resume: no_gap_no_overlap TRUE (reference 10,000; pre 5,000;
  post 5,000; union 10,000; overlap 0; error share 0.0 throughout).
- Phase C main span: 100,000 of 100,000 fetched, 10 of 10 segments, every
  segment missing 0, errors 0. Per-segment rates 35.55-67.02/s.
  Sustained main-span rate: 47.19/s (100,000 entries in 2,118.9 s).
- No HTTP 429 anywhere in the record. Nine segments each show one 502,
  recovered on retry; error share stayed 0.0.
- Elapsed 2,577.7 s of the 7,200 s ceiling.

Per the plan's under-completion branch the pilot has LANDED: the full
span was fetched and the checkpoint-resume demonstration completed.
This satisfies arm (g) check item (v) (Step 0 pilot must land first).

## The (n)(1) computation

The plan's Step 1 benchmark tests the premise that parallel batched
retrieval through the v1 REST API can sustain the growth-corrected
30-day required rate of about 1,265 entries/s (regrade rate about
1,392/s). The pilot's measured sustained rate is 47.19/s:

- Against 1,265/s: short by a factor of 26.8.
- Against 1,392/s: short by a factor of 29.5.

The error-free level is the binding one: the two earlier attempts
showed that higher parallelism (8-32 workers) is throttled by the
endpoint with HTTP 429s, so the rate cannot be raised by adding
workers; the 4-worker rate is the sustainable ceiling of this API.

Conclusion for the premise test: the (n)(1) computation from the
landed pilot shows the premise UNREACHABLE through the v1 REST API.
A Step 1 benchmark at full span would measure the same shortfall at
scale; it would not change the verdict. What Step 1's benchmark
cannot do now is license Steps 8-12 on the original terms: the C3c
fix (parallel batched retrieval as the regrade) has no working route
through this endpoint.

## Standing items

- Acceptance One is still unrecorded on arm (h): the external seats
  (Perplexity rounds 11-12, Gemini rounds 5-12) are still owed, so no
  acceptance is recorded yet even though check item (v) is now met.
- His ruling of 2026-12-03 ("adjust as needed and fix the issue")
  authorized adjustments and reruns; the pilot fix needed none — the
  fixed-4 configuration landed cleanly.
- The author's decision now: close the Step 1 route on this
  computation, or redesign the C3c fix (a different retrieval route,
  or a different answer to the grade) before any Step 1 run.
