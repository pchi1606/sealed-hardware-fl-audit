# Root cause analysis — the Step 0 pilot shortfall (filed 2026-12-03)

Question: why can parallel batched retrieval through the Rekor v1
REST API not sustain the revision's required rate of about
1,265 entries/s, when the landed pilot measured 47.19/s?

## The finding

The shortfall is structural, not a tuning problem. The v1 retrieve
endpoint is a lookup interface with three stacked limits, and the
required rate sits about 27 times above what those limits allow:

1. Batch cap. The endpoint accepts at most 10 entries per request
   (HTTP 422, code 611, above 10; confirmed in all three attempts).
2. Per-request latency. At 4 workers the pilot made 10,001 requests
   in 2,118.9 s: 0.85 s per request, 4.72 requests/s, hence
   47.19 entries/s. One worker yields about 12 entries/s.
3. Rate limiter. Raising parallelism is the only way up, and the
   endpoint refuses it early: tuning windows already show failed
   requests at 8 workers (error share 0.0132) and 16 workers
   (0.0484); at 32 workers attempt 2 lost about 10 percent of the
   span to HTTP 429s (89,820 of 100,000 fetched, retries exhausted),
   and attempt 1's resume reference fetched only 5,450 of 10,000.

Arithmetic of the gap: 1,265 entries/s at batch 10 needs
126.5 requests/s; at the observed 0.85 s latency that needs about
107 concurrent workers — roughly 13 times the level where the
limiter already engages, and more than 3 times the level where a
tenth of the traffic is refused.

## Why no other route exists for this log

The v1 log has no bulk export. The tile interface belongs to Rekor
v2 (log2025-1.rekor.sigstore.dev), a different log; the audit's
census and costing concern the v1 log only (step0-rekor-facts.md).
So the rate cannot be recovered by switching interfaces.

## Contributing cause (instrument, mine)

Attempts 1 and 2 chose 32 workers from short tuning windows whose
429s recovered on retry inside the window, which hid the clean
sustainable rate for two attempts. Attempt 3 removed that defect by
fixing 4 workers on the author's ruling. The defect cost two
attempts; it did not change the conclusion — the gap is a factor of
about 27, far beyond any tuning margin.

## What this means for the decision

The premise fails on the endpoint's design, not on our code: no
configuration of this API reaches the line. Closing the Step 1
route rests on measured evidence. A redesign would need a different
answer to the C3c grade — the grade stands as the first cycle
measured it, or the claim is restated — not a faster client.
