# Fresh census (Amendment 13): reconciliation and Phase A result

Filed 2026-12-05. Computed from the downloaded census archive's own
files, never from tallies alone, except where a figure is expressly
quoted as the archive's own summary. The full Step 2 decision list
was NOT run; this record carries the AD13-6 reconciliation and the
Phase A output only.

## 1. The archive

- File: browser-download-20261205T052013.778410729Z-6-census-out.zip
- sha256: 129751d08305121ed2bdf5d68152931a2cc627a9f6668146cb0cb97759c6552f
- 73.8 MB, 38 files, extracted to census-out/ (keys.json,
  served_at_census.json, fresh_census_summary.json, manifest.json,
  stage2-stats.json, run.log, census-lists/*.json for 19 keys,
  entries/*.jsonl for the 13 keys with entries).

Figures quoted from the archive's own summary files:

- fresh_census_summary.json: total_entries 513599;
  counts_by_key_prefix as in the table below; experiment "E8
  all-keys endorsement census, fresh run 2026-12-05 (Amendment 13)".
- manifest.json: census_date "2026-12-05"; census_window
  ["2026-12-05", "2026-12-05"]; enumerated_total 513599;
  records_written 513599; outcomes served 513599 / not_served 0 /
  indeterminate 0; stage2_stats records 513599, seconds 11137.6,
  sessions 2; measured_rate_reference_per_s 47.19;
  reconciliation: null.
- run.log: stage 2 completed "513599 records in 11137.6s
  cumulative (46.11/s vs the measured 47.19/s)"; finalize printed
  "census date 2026-12-05, window ['2026-12-05', '2026-12-05'],
  513599 records, outcomes {'served': 513599, 'not_served': 0,
  'indeterminate': 0}".

## 2. AD13-6 filed-population reconciliation

Computed by reconcile.py (filed alongside this record) from
census-out/entries/*.jsonl: per key, records with integrated_time
at or before the filed census's cutoff 2026-11-04T23:59:59Z (epoch
1793836799) are the same-window count; records after it are new
population. The filed counts are read from the filed census file
reproduction-package/data/census_2026-11-04.json.

| key prefix | filed 2026-11-04 | fresh stage-1 | same-window (<= 2026-11-04T23:59:59Z) | after cutoff (new) | same-window minus filed |
|---|---|---|---|---|---|
| 021205b2 | 3 | 3 | 3 | 0 | 0 |
| 0b4fcf07 | 45 | 47 | 45 | 2 | 0 |
| 2bb537ad | 409718 | 410225 | 409718 | 507 | 0 |
| 2c17376f | 0 | 0 | 0 | 0 | 0 |
| 30cab9ee | 0 | 0 | 0 | 0 | 0 |
| 3ebd2cd4 | 30752 | 34159 | 30752 | 3407 | 0 |
| 48877c9b | 0 | 0 | 0 | 0 | 0 |
| 49140964 | 8 | 8 | 8 | 0 | 0 |
| 4d41c79b | 12051 | 12077 | 12051 | 26 | 0 |
| 5aac231c | 52049 | 52098 | 52049 | 49 | 0 |
| 8546b897 | 44 | 46 | 44 | 2 | 0 |
| 927bca59 | 0 | 0 | 0 | 0 | 0 |
| 98fc8ad4 | 51 | 53 | 51 | 2 | 0 |
| a19ea774 | 83 | 85 | 83 | 2 | 0 |
| aafd4d5a | 43 | 45 | 43 | 2 | 0 |
| e40567d2 | 0 | 0 | 0 | 0 | 0 |
| e5b8b89b | 0 | 0 | 0 | 0 | 0 |
| ea0d1f8f | 115 | 132 | 115 | 17 | 0 |
| ee9911ad | 4607 | 4621 | 4607 | 14 | 0 |
| **total** | **509569** | **513599** | **509569** | **4030** | **0** |

Verdict: the fresh base accounts for the filed census exactly.
The total delta of +4,030 decomposes as 4,030 entries integrated
after the original census's cutoff and a same-window difference of
0 — in total and on every one of the 19 keys. There is no per-key
shortfall and no per-key same-window excess to state: the AD13-6
pre-registered cause (an incomplete index/retrieve on the large
keys) is tested by this pattern and does not appear; the per-key
pattern is exact equality in-window on all keys, large and small.
The after-cutoff 4,030 by key: 3ebd2cd4 3,407; 2bb537ad 507;
5aac231c 49; 4d41c79b 26; ea0d1f8f 17; ee9911ad 14; and 2 each on
0b4fcf07, 8546b897, 98fc8ad4, a19ea774, aafd4d5a.

## 3. AD13-6 internal reconciliation

Computed the same way, from the archive's files:

- Per key, the stage-1 list length (census-lists/<prefix>.json)
  equals the fresh summary count and equals the stage-2 records
  written (entries/<prefix>.jsonl lines): equal on all 19 keys;
  totals 513,599 = 513,599 = 513,599.
- Outcome tallies from the per-entry records: served 513,599,
  not_served 0, indeterminate 0.
- served_at_census.json tallies equal the stage-2 outcome tallies:
  served list 513,599 = served 513,599; listed-only list 0 =
  not_served 0.
- Every served item carries log_index (513,599 of 513,599); every
  served item's retrieved_date is "2026-12-05", inside the census
  window the manifest records.
- Every per-entry record's key_prefix matches the file it sits in
  (0 mismatches).

Internal reconciliation: PASS.

Runner defect, stated as AD13-6 requires: the census runner's
finalize printed no reconciliation record — manifest.json carries
"reconciliation": null and fresh_census_summary.json carries none.
The reconciliation above was therefore computed after the fact
from the per-entry records, as AD13-6 prescribes ("computed from
the per-entry records, never from tallies alone"). The gap is a
runner defect, recorded here; it does not change any number,
because the per-entry records the reconciliation needs were all
filed.

Named count under AD13-5: listed-only entries whose
integrated_time is null, which Phase A cannot age-place: 0. The
fresh census returned no not-served entries at all (not_served 0),
so the listed-only list is empty and no entry is carried unplaced
under this head.

## 4. Phase A on the new base

Runner: the file of record execution/sampled_grade.py was NOT
edited. Phase A ran under a separate execution variant,
execution/sampled_grade_ad13.py (sha256
4eafff08acd86c6644ad0bcbce7a591194aeef3d5968e012219048013c00c420),
a copy of the file of record (sha256
4f864bd0da5fba5952910d3b934d469e00bbe36e413d621bb257deb970598740)
carrying only AD13-5's three bounded execution changes, each
marked inline: (i) date constants re-based to the fresh census
date 2026-12-05 (CENSUS_DATE 2026-12-05, FLOOR_1Y 2025-12-05,
CONTROL_CUTOFF 2026-09-06, BAND_2Y 2024-12-05); (ii) the served
test reads the fresh served_at_census.json with retrieved dates
inside the census window ["2026-12-05", "2026-12-05"] in place of
the single-date equality to 2026-11-04; (iii) log_index read from
the served items. The diff between the two files is confined to
those changes, their comments, and the record/manifest wording
that reports them; no decision-statistic code differs.

Records staging (census-run/phase-a-records/): the fresh census
summary staged under the filed census's name
census_2026-11-04.json (the AD13-5 substitution, same shape); the
fresh census's served_at_census.json; and the old bundle's
hashsearch_kms.json, uuid_kind_scan.txt, rekor_kms_example.json,
prov_uuid_entry.json, and E8-census-signatures.md, which join
identifiers only.

Phase A output, exactly as the instrument prints it
(phase-a-out/phase_a_record.json, sha256
dbf5dadefadc0bf7139ec125563c2a01a47d06b7f7d1bc663fa41c3d417b48a9;
base.json sha256
aa98b81ab2e35080dbde14d526cbc0a83e218fa0539ef992c581cc14148a4b07;
exit code 2, by the instrument's design):

- evidence_base_total 513599; census_counts_sum 513599;
  census_counts_match_total true; census_keys 19.
- identified_uuids 513619 (the 513,599 fresh-census entries plus
  20 old-bundle identifiers); identified_with_log_index 513619;
  identified_with_integrated_time 513600.
- test_base_n 315 (age bands at census: 1-2y 231, >2y 84; all 315
  carry log_index).
- control_n 220093 (all carry log_index).
- listed_only_n 0.
- M (placeable) = 220408 of 513599; coverage 0.429144 against the
  0.5 minimum; discharged = False; contingency printed by the
  instrument: "STEP DOES NOT DISCHARGE: M below 50 percent of the
  evidence-base total; B-R9 carries whole (AM-11(d))."

Independent cross-check (parent side, from
census-out/served_at_census.json alone, applying the instrument's
own cutoffs): aged >= 1y at 2026-12-05: 315; aged < 90 days:
220,093; aged between 90 days and 1 year, in neither stratum:
293,191; total 513,599. The recount agrees with the instrument on
every number.

## 5. What this means for the grade

The fresh census cured the records block completely: every entry
is now identified, time-stamped, and log-indexed, and the base
reconciles to the filed census to the entry. Phase A nevertheless
does not discharge, on a different ground than the old M = 0: the
constructed strata hold 220,408 of 513,599 entries (42.9 percent),
below the instrument's 50 percent coverage gate, because 293,191
served entries (57.1 percent) were integrated between 90 days and
1 year before the fresh census date and fall in neither the test
base nor the control by the strata definitions of Amendments
1-Complete and 2 to 9, which Amendment 13 does not re-open. The
test base (315, minimum 100) and the control (220,093, minimum
100) each clear their own minima; the failing gate is the
coverage gate alone. Under the instrument as written, Phase B is
refused while the contingency stands, and no grade is claimed.
Any route past this gate is an adjudication item on this record,
not an execution choice.

End of census result record.
