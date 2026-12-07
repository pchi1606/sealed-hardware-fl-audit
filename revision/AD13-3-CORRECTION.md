AD13-3 execution correction, 2026-12-04 evening.

Session 1's probe query was rejected: HTTP 400, "public key provided
could not be parsed", on all 4 attempts; the enumerate stage exited 3
and the run stopped, exactly as Amendment 13 prescribed for a rejected
request form. No entries were counted.

Diagnosis (parent, live from this machine against the probe key
021205b2): the SearchIndex content must be base64 of the PEM text, not
base64 of the DER encoding. Variant test: DER form -> 400 with the same
message; PEM form -> HTTP 200 returning the expected 3 UUIDs; omitting
the format field -> 422 (format is required).

Fix: fresh_census.py line 249 now sends
base64.b64encode(key["pem"].encode()). New runner sha256
4b9c04a4e993b7b6fc40090ca4b997c9115c0a5a6216e5763bebdf81fc86fb69
(was 3482be8c...). Local suite re-run after the fix: ALL TESTS PASS.
Session 1 relaunched on Colab with the corrected runner the same
evening.
