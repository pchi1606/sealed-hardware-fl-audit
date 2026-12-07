# =====================================================================
# EXECUTION VARIANT — Amendment 13 (AD13-5). This file is a copy of
# sampled_grade.py (sha256 4f864bd0da5fba5952910d3b934d469e00bbe36e41
# 3d621bb257deb970598740) with ONLY the three bounded execution
# changes AD13-5 specifies, each marked inline with "AD13-5(i)",
# "AD13-5(ii)", or "AD13-5(iii)":
#   (i)  the date constants (CENSUS_DATE and its derived cutoffs:
#        FLOOR_1Y, CONTROL_CUTOFF, BAND_2Y) re-base to the fresh
#        census date 2026-12-05 by the same offsets;
#   (ii) the served test reads the fresh census's
#        served_at_census.json with retrieved dates inside the
#        census window recorded in the census manifest
#        (["2026-12-05", "2026-12-05"]) in place of the single-date
#        equality to 2026-11-04;
#   (iii) Phase A takes log_index from the served items that carry
#        it (the fresh served items each carry log_index).
# The decision statistic, the strata definitions, the placement
# rule's shape, and every other line are unchanged from the file of
# record. sampled_grade.py itself is NOT edited. Phase A records
# staging substitutes the fresh census summary for the filed census
# file (same shape, AD13-5); the substitution is recorded in the
# Phase A record and the run manifest this variant writes.
# =====================================================================
#
# S3 revision round, Steps 8-12 (measurement half): the sampled-grade runner.
#
# What this is. The sampled route (Amendment 10, as amended by
# Amendments 11 and 12; Acceptance One recorded in ADJUDICATION-v17;
# Step 1A passed) grades row C3c by the Step 2 ordered decision list
# (PLAN-REVISION-v4 Step 2 as amended by Amendments 1-Complete and
# 2 to 9), applied to the sampled evidence. This script produces
# that evidence and that grade. It does NOT revise any paper text.
#
# The decision statistic is computed by CENSUS over constructed
# strata, not from a random sample of the log (Amendment 1-Complete,
# Step 2: "u and c are computed exactly over the constructed strata
# (a census of each stratum, not an estimate from a sample of it)").
# "Sampled grade" therefore means: the grade rests on the constructed
# base, a subset of the log, not on a full traversal. There is no
# random draw in this instrument and no seed: the base construction
# is deterministic given the staged records. See OSQ-1 in
# SAMPLED-GRADE-BUILD-NOTE.md.
#
# Phases. Phase A (preparation, local compute on the bundled
# records, per the plan): construct the three strata from the staged
# records, file the coverage inventory, apply the contingency gate.
# Phase B (execution, licensed by Step 1A): re-query every
# constructed base entry through the v1 endpoint in the proven
# attempt-3 configuration, classify per AD2-12, checkpoint-resume
# by per-entry records. Phase C (grading): grade with the verified
# checker, vendored by hash (see CHECKER_SHA256; the script aborts
# unless the vendored copy hashes to the lock). Phase D: the grade
# record and manifest.
#
# Endpoint and configuration (attempt 3, landed 2026-12-03):
# POST https://rekor.sigstore.dev/api/v1/log/entries/retrieve,
# batch cap 10, 4 workers fixed, retry policy 4 attempts per
# request with Retry-After honoured else backoff 2/5/10 s, 60 s
# timeout, 2 h host ceiling with soft stop 10 min before.
# Sustained rate measured 47.19 entries/s (AD12-1 restatement:
# the operative shortfall is a factor of 26.8 at the fixed
# configuration, about 14 on the most generous sustained reading;
# the computation's "sustainable ceiling" wording is superseded).
#
# Usage (local or Colab; stdlib only):
#   python3 sampled_grade.py --records-dir <dir> --out-dir <dir> --phase a
#   python3 sampled_grade.py --records-dir <dir> --out-dir <dir> --phase b
#   python3 sampled_grade.py --out-dir <dir> --phase c
#   python3 sampled_grade.py --records-dir <dir> --out-dir <dir> --phase all
# --phase a reads only the staged records and writes base.json plus
# phase_a_record.json. --phase b runs only if base.json exists and
# its contingency gate discharged the step. --phase c runs only if
# requeries exist. --phase all runs a, then b if discharged, then c
# if b produced requeries. Exit code 0: a grade record was written.
# Exit code 2: the step did not discharge (contingency record
# written, no grade claimed). Exit code 3: a hard failure (checker
# hash mismatch, unreadable records, ceiling breach with work left).
#
# Records read, never executed: the bundled records are data files
# (JSON, text, markdown) read as data. No script from the records
# is run, imported, or sourced. The vendored checker is the plan's
# own verification script from the cycle directory, hash-locked.

import concurrent.futures as cf
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    # Executed as a notebook cell: __file__ is undefined; the checker
    # is staged in the working directory by the notebook preamble.
    _HERE = os.getcwd()

CHECKER_SHA256 = "a2d4572afe1be9842b345c65253df2a66d766358f154e8ce8a28770a208bf181"
CHECKER_FILE = os.path.join(_HERE, "step2_list_check_vendored.py")

URL = "https://rekor.sigstore.dev/api/v1/log/entries/retrieve"
BATCH = 10
WORKERS = 4
MAX_ATTEMPTS = 4
TIMEOUT_S = 60
BACKOFF_S = (2, 5, 10)
CEILING_S = 2 * 3600
SOFT_STOP_S = CEILING_S - 600

# AD13-5(i): date constants re-based to the fresh census date
# 2026-12-05 by the same offsets as the filed runner's 2026-11-04
# constants (one-year floor 2025-12-05; 90-day control cutoff
# 2026-09-06; two-year band edge 2024-12-05).
CENSUS_DATE = datetime(2026, 12, 5, tzinfo=timezone.utc)
FLOOR_1Y = datetime(2025, 12, 5, tzinfo=timezone.utc)
CONTROL_CUTOFF = datetime(2026, 9, 6, tzinfo=timezone.utc)  # 90 days before census
BAND_2Y = datetime(2024, 12, 5, tzinfo=timezone.utc)

# AD13-5(ii): the census window recorded in the fresh census's
# manifest (census-out/manifest.json: census_window
# ["2026-12-05", "2026-12-05"]; stage 2 ran 2026-12-05 only).
CENSUS_WINDOW_START = "2026-12-05"
CENSUS_WINDOW_END = "2026-12-05"

# Pilot spans (attempt 3, landed): recorded here so any future draw
# can be checked disjoint from them. They do not constrain the
# record-constructed base, which has no index intervals (OSQ-3).
PILOT_SPANS = {"confirmation": [550000000, 550005000],
               "resume": [650000000, 650010000],
               "main": [450000000, 450100000]}

# Infeasibility sentence inputs (AD12-1 restatement; the (n)(1)
# computation's "sustainable ceiling" wording is superseded).
RATE_MEASURED = 47.19
RATE_LINE_30D = 1265.0
RATE_LINE_REGRADE = 1392.0

OUT = os.environ.get("SAMPLED_GRADE_OUT", os.path.join(_HERE, "output"))
T0 = time.time()


def elapsed():
    return time.time() - T0


def log(msg, out_dir=None):
    line = f"{elapsed():9.1f}s {msg}"
    print(line, flush=True)
    if out_dir:
        with open(os.path.join(out_dir, "run.log"), "a") as f:
            f.write(line + "\n")


def fsync_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())


def append_jsonl(path, obj):
    with open(path, "a") as f:
        f.write(json.dumps(obj, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def load_checker():
    """Import the vendored checker only after its hash matches the lock."""
    h = hashlib.sha256(open(CHECKER_FILE, "rb").read()).hexdigest()
    if h != CHECKER_SHA256:
        raise SystemExit(
            f"CHECKER HASH MISMATCH: vendored {h} != lock {CHECKER_SHA256}; refusing to grade")
    spec = importlib.util.spec_from_file_location("step2_list_check", CHECKER_FILE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ----------------------------------------------------------------
# Phase A: base construction from the staged bundled records.
# ----------------------------------------------------------------

def _read_json(path):
    with open(path) as f:
        return json.load(f)


def _parse_e8_tallies(path):
    """Parse the filed E8 census record's per-key table and summary
    sentences. Returns (attempted_total, matched_total, error_total,
    rows) or (None, None, None, []) if the table cannot be parsed;
    a parse failure is recorded, never silently assumed."""
    text = open(path).read()
    rows = []
    for line in text.splitlines():
        m = re.match(r"\|\s*[0-9a-f]{8}[^|]*\|\s*(\d+)[^|]*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)", line)
        if m:
            rows.append(tuple(int(x) for x in m.groups()))
    attempted = sum(r[0] for r in rows)
    matched = sum(r[1] for r in rows)
    errors = sum(r[3] for r in rows)
    m428 = re.search(r"428 unique first-level payloads retrieved", text)
    m320 = re.search(r"320 matched payload fetches", text)
    return {"rows_parsed": len(rows), "attempted_sum": attempted,
            "matched_sum": matched, "error_sum": errors,
            "says_428": bool(m428), "says_320": bool(m320)}


def _parse_uuid_scan(path):
    """uuid_kind_scan.txt lines: <uuid-prefix> <kind> att=<bool> idx=<int> ..."""
    entries = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            m = re.match(r"([0-9a-f]+)\s+(\S+)\s+att=(\S+)\s+idx=(\d+)", line)
            if m:
                entries.append({"uuid_prefix": m.group(1), "kind": m.group(2),
                                "att": m.group(3), "log_index": int(m.group(4))})
    return entries


def construct_base(records_dir, e8_path=None):
    """Build the three strata from the staged records, strictly per
    Amendment 1-Complete Step 2 section (1). Placement requires BOTH
    a filed entry identifier AND a filed integration time AND filed
    evidence the entry was served at the census date. AD13-5: in
    this variant the census date is the fresh census date
    2026-12-05, the census file staged under the filed census's
    name is the fresh census summary (same shape), and served
    evidence is the fresh census's served_at_census.json with
    retrieved dates inside the census window. Returns
    (base, record)."""
    census = _read_json(os.path.join(records_dir, "census_2026-11-04.json"))
    evidence_total = census["total_entries"]
    counts = census["counts_by_key_prefix"]
    counts_sum = sum(counts.values())

    uuids = _read_json(os.path.join(records_dir, "hashsearch_kms.json"))
    scan = _parse_uuid_scan(os.path.join(records_dir, "uuid_kind_scan.txt"))

    # Full filed entries (the only records carrying integratedTime).
    exemplars = {}
    for fn in ("rekor_kms_example.json", "prov_uuid_entry.json"):
        data = _read_json(os.path.join(records_dir, fn))
        for uuid, entry in data.items():
            exemplars[uuid] = entry

    e8_path = e8_path or os.path.join(records_dir, "E8-census-signatures.md")
    e8 = _parse_e8_tallies(e8_path) if os.path.exists(e8_path) else None

    # Join the identified entries: UUID -> {log_index, kind, integratedTime?}.
    identified = {}
    for uuid in uuids:
        identified[uuid] = {"uuid": uuid, "log_index": None, "kind": None,
                            "integrated_time": None, "evidence": []}
    for s in scan:
        for uuid, rec in identified.items():
            if uuid.startswith(s["uuid_prefix"]):
                rec["log_index"] = s["log_index"]
                rec["kind"] = s["kind"]
                rec["evidence"].append("uuid_kind_scan 2026-10-05")
    for uuid in uuids:
        identified[uuid]["evidence"].append("hashsearch_kms.json 2026-10-05")
    for uuid in uuids:
        if uuid in exemplars:
            pass  # exemplar evidence is appended below, with its file name
    for uuid, entry in exemplars.items():
        rec = identified.setdefault(uuid, {"uuid": uuid, "log_index": None,
                                           "kind": None, "integrated_time": None,
                                           "evidence": []})
        rec["log_index"] = entry.get("logIndex", rec["log_index"])
        rec["integrated_time"] = entry.get("integratedTime")
        rec["evidence"].append("exemplar entry file, fetched 2026-10-05")

    # Filed per-entry served record. AD13-5(ii)/(iii): the staged
    # served_at_census.json is the fresh census's own file
    # ({"served": [{"uuid", "integrated_time", "retrieved_date",
    # "log_index"}], "listed_only": [{"uuid", "integrated_time"}]}).
    # A served item places when its retrieved_date falls inside the
    # census window recorded in the fresh census's manifest
    # (["2026-12-05", "2026-12-05"]), in place of the filed runner's
    # single-date equality to 2026-11-04; and Phase A takes
    # log_index from the served items that carry it. The listed-only
    # entries are listed at the census date and never retrieved.
    served_path = os.path.join(records_dir, "served_at_census.json")
    served_doc = _read_json(served_path) if os.path.exists(served_path) else {}
    for item in served_doc.get("served", []):
        uuid = item["uuid"]
        rec = identified.setdefault(uuid, {"uuid": uuid, "log_index": None,
                                           "kind": None, "integrated_time": None,
                                           "evidence": []})
        if rec["integrated_time"] is None:
            rec["integrated_time"] = item.get("integrated_time")
        # AD13-5(iii): log_index from the served item that carries it.
        if item.get("log_index") is not None:
            rec["log_index"] = item["log_index"]
        # AD13-5(ii): served test = retrieved date inside the
        # census window, not equality to one filed date.
        rd = item.get("retrieved_date")
        if rd is not None and CENSUS_WINDOW_START <= rd <= CENSUS_WINDOW_END:
            rec["served_at_census"] = True
            rec["evidence"].append(
                "served_at_census.json (fresh census, Amendment 13), "
                "retrieved " + rd)
    for item in served_doc.get("listed_only", []):
        uuid = item["uuid"]
        rec = identified.setdefault(uuid, {"uuid": uuid, "log_index": None,
                                           "kind": None, "integrated_time": None,
                                           "evidence": []})
        rec["listed_only"] = True
        if rec["integrated_time"] is None:
            rec["integrated_time"] = item.get("integrated_time")
        rec["evidence"].append("served_at_census.json, listed-only at census")

    # Strict placement. AD13-5: placement evidence is the fresh
    # census's per-entry records — an entry places only if the
    # fresh census served it with a retrieved date inside the
    # census window (2026-12-05). Records carried over from the old
    # bundle (the 2026-10-05 kind scan, hash search, and exemplars)
    # join identifiers and log indexes only; they carry no
    # served-at-census evidence of their own, so an old-bundle
    # entry the fresh census did not serve does not place.
    test_base, control, listed_only = [], [], []
    near_miss = []
    for uuid, rec in sorted(identified.items()):
        its = rec["integrated_time"]
        age_days = None
        band = None
        if its is not None:
            dt = datetime.fromtimestamp(its, tz=timezone.utc)
            age_days = (CENSUS_DATE - dt).days
            if dt <= FLOOR_1Y:
                band = "1-2y" if dt > BAND_2Y else ">2y"
            else:
                band = None
        near_miss.append({"uuid": uuid, "log_index": rec["log_index"],
                          "kind": rec["kind"], "integrated_time": its,
                          "age_days_at_census": age_days, "band": band,
                          "evidence": rec["evidence"],
                          "served_at_census_filed": bool(rec.get("served_at_census")),
                          "exclusion_reason": ("placed" if rec.get("served_at_census")
                                               else "not served in the fresh census "
                                               "window 2026-12-05 (Amendment 13); no "
                                               "fresh-census served record for this entry")})
        # Strict rule, written out so it is auditable, not implied.
        if rec["integrated_time"] is not None and _served_at_census(rec):
            dt = datetime.fromtimestamp(rec["integrated_time"], tz=timezone.utc)
            if dt <= FLOOR_1Y:
                test_base.append(_base_entry(rec, "test", band))
            elif dt > CONTROL_CUTOFF:
                control.append(_base_entry(rec, "control", None))
        if rec.get("listed_only") and rec["integrated_time"] is not None:
            dt = datetime.fromtimestamp(rec["integrated_time"], tz=timezone.utc)
            if dt <= FLOOR_1Y:
                listed_only.append(_base_entry(rec, "listed-only", band))

    m_placeable = len(test_base) + len(control) + len(listed_only)
    coverage = m_placeable / evidence_total if evidence_total else 0.0
    # Discharge is the contingency's gate alone (M at or over 50
    # percent of the evidence-base total). A discharged step with a
    # test base under 100 still runs the re-query; the list itself
    # routes (i) on the aggregate at step 1.
    discharged = coverage >= 0.5
    record = {
        "phase": "A base construction",
        "evidence_base_total": evidence_total,
        "census_counts_sum": counts_sum,
        "census_counts_match_total": counts_sum == evidence_total,
        "census_keys": len(counts),
        "identified_uuids": len(identified),
        "identified_with_log_index": sum(1 for r in identified.values()
                                         if r["log_index"] is not None),
        "identified_with_integrated_time": sum(1 for r in identified.values()
                                               if r["integrated_time"] is not None),
        "e8_tallies": e8,
        "census_retrieved_at_census_date_per_e8": 428,
        "census_retrieved_identifiable": 0,
        "test_base_n": len(test_base),
        "control_n": len(control),
        "listed_only_n": len(listed_only),
        "m_placeable": m_placeable,
        "coverage": coverage,
        "minimum_coverage": 0.5,
        "minimum_base": 100,
        "discharged": discharged,
        "contingency": ("STEP DOES NOT DISCHARGE: M below 50 percent of the "
                        "evidence-base total; B-R9 carries whole (AM-11(d))."
                        if not discharged else "discharged; re-query licensed"),
        "near_miss_inventory": near_miss,
        "census_date": "2026-12-05",
        "census_window": [CENSUS_WINDOW_START, CENSUS_WINDOW_END],
        "census_base": "fresh census of 2026-12-05 under Amendment 13; "
        "the records staging substitutes the fresh census summary for "
        "the filed census_2026-11-04.json (same shape, AD13-5) and "
        "stages the fresh census's served_at_census.json",
        "placement_rule": "served at census 2026-12-05 (retrieved date "
        "inside the census window) with filed content, "
        "aged >=1y at census (test) or <90d at census (control); listed-only "
        "listed at census, never retrieved, aged >=1y",
    }
    base = {"test_base": test_base, "control": control,
            "listed_only": listed_only,
            "evidence_base_total": evidence_total,
            "constructed_from": ["census_2026-11-04.json (fresh census summary "
                                 "substituted, AD13-5)",
                                 "served_at_census.json (fresh census, "
                                 "Amendment 13)",
                                 "hashsearch_kms.json",
                                 "uuid_kind_scan.txt", "rekor_kms_example.json",
                                 "prov_uuid_entry.json", "E8-census-signatures.md"],
            "seed": None,
            "selection_procedure": "deterministic construction from the staged "
            "records (no random draw; no seed exists in the instrument)"}
    return base, record


def _served_at_census(rec):
    """True only if the fresh census's served record shows this
    entry served with a retrieved date inside the census window
    (AD13-5(ii)). Set only from served_at_census.json."""
    return bool(rec.get("served_at_census"))


def _base_entry(rec, stratum, band):
    return {"uuid": rec["uuid"], "log_index": rec["log_index"],
            "stratum": stratum, "band": band,
            "integrated_time": rec["integrated_time"],
            "filed_content": {"uuid": rec["uuid"], "log_index": rec["log_index"]}}


# ----------------------------------------------------------------
# Phase B: re-query (attempt-3 configuration) with checkpoint-resume.
# ----------------------------------------------------------------

def fetch_batch(idxs, status_counts):
    """One retrieve request, pilot_v3's policy verbatim in substance:
    up to 4 attempts; Retry-After honoured; else backoff 2/5/10 s;
    60 s timeout. Returns (idx->uuid, attempts, failed_flag)."""
    body = json.dumps({"logIndexes": idxs}).encode()
    attempts = 0
    while True:
        attempts += 1
        req = urllib.request.Request(
            URL, data=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                data = json.loads(r.read())
            out = {}
            for obj in data:
                for uuid, entry in obj.items():
                    out[entry.get("logIndex")] = (uuid, entry)
            return out, attempts, 0
        except urllib.error.HTTPError as e:
            status_counts[str(e.code)] = status_counts.get(str(e.code), 0) + 1
            if attempts >= MAX_ATTEMPTS:
                return {}, attempts, 1
            wait = e.headers.get("Retry-After") if e.headers else None
            try:
                delay = float(wait)
            except (TypeError, ValueError):
                delay = BACKOFF_S[min(attempts - 1, 2)]
            time.sleep(delay)
        except Exception as e:
            status_counts[type(e).__name__] = status_counts.get(type(e).__name__, 0) + 1
            if attempts >= MAX_ATTEMPTS:
                return {}, attempts, 1
            time.sleep(BACKOFF_S[min(attempts - 1, 2)])


def classify_entry(filed, fetched):
    """AD2-12 classification for one entry. fetched is None (no
    response after retries), "absent" (definitive 200 without the
    entry on both the batch and the single-index retry), or the
    returned entry dict. Content mismatch (returned UUID differs
    from the filed UUID at the same log index) is INDETERMINATE
    and flagged (OSQ-8): it is neither a same-content serve nor a
    definitive not-served response."""
    if fetched is None:
        return "INDETERMINATE", "non-response after retries (AD2-12)"
    if fetched == "absent":
        return "NOT SERVED", "definitive not-served: 200 without the entry, confirmed on retry"
    uuid, entry = fetched
    if uuid != filed["uuid"] or entry.get("logIndex") != filed["log_index"]:
        return ("INDETERMINATE",
                "content mismatch at log index: returned uuid differs from filed uuid (OSQ-8)")
    return "SERVED", "returned with the same content (uuid and log index match filed record)"


def requery_base(base, out_dir, state_path):
    """Re-query every constructed base entry. Resume: entries already
    in state.jsonl are never refetched. Returns the phase B record."""
    entries = []
    for stratum in ("test_base", "control", "listed_only"):
        for e in base[stratum]:
            entries.append(e)
    # A log index names one entry in an append-only log: a duplicate
    # index in the base is a corrupt base, not a fetchable set.
    seen_idx = {}
    for e in entries:
        if e["log_index"] in seen_idx:
            raise SystemExit(
                f"DUPLICATE LOG INDEX in base: {e['log_index']} for "
                f"{e['uuid'][:16]} and {seen_idx[e['log_index']][:16]}; refusing to fetch")
        seen_idx[e["log_index"]] = e["uuid"]
    done = {}
    if os.path.exists(state_path):
        with open(state_path) as f:
            for line in f:
                line = line.strip()
                if line:
                    rec = json.loads(line)
                    done[rec["log_index"]] = rec
    todo = [e for e in entries if e["log_index"] not in done]
    log(f"Phase B: {len(entries)} base entries, {len(done)} already recorded, "
        f"{len(todo)} to fetch", out_dir)
    status_counts = {}
    fetched_n = 0
    t_start = time.time()
    idxs = [e["log_index"] for e in todo]
    by_idx = {e["log_index"]: e for e in todo}
    for i in range(0, len(idxs), BATCH):
        if elapsed() > SOFT_STOP_S:
            log("SOFT STOP: ceiling approaching with work left; state file "
                "holds progress for resume", out_dir)
            break
        batch = idxs[i:i + BATCH]
        out, attempts, failed = fetch_batch(batch, status_counts)
        for idx in batch:
            filed = by_idx[idx]
            if idx in out:
                outcome, reason = classify_entry(filed, out[idx])
                rec = {"log_index": idx, "uuid": filed["uuid"],
                       "stratum": filed["stratum"], "band": filed.get("band"),
                       "outcome": outcome, "reason": reason,
                       "attempts": attempts, "ts": time.time()}
                append_jsonl(state_path, rec)
                fetched_n += 1
            elif failed:
                outcome, reason = _single_retry(filed, status_counts)
                rec = {"log_index": idx, "uuid": filed["uuid"],
                       "stratum": filed["stratum"], "band": filed.get("band"),
                       "outcome": outcome, "reason": reason,
                       "attempts": attempts + 1, "ts": time.time()}
                append_jsonl(state_path, rec)
            else:
                # 200 without this entry: one single-index retry (AD2-12).
                outcome, reason = _single_retry(filed, status_counts)
                rec = {"log_index": idx, "uuid": filed["uuid"],
                       "stratum": filed["stratum"], "band": filed.get("band"),
                       "outcome": outcome, "reason": reason,
                       "attempts": attempts + 1, "ts": time.time()}
                append_jsonl(state_path, rec)
        if (i // BATCH + 1) % 50 == 0:
            log(f"  {fetched_n} entries recorded; elapsed {elapsed():.0f}s", out_dir)
    dt = time.time() - t_start
    all_done = {}
    with open(state_path) as f:
        for line in f:
            line = line.strip()
            if line:
                rec = json.loads(line)
                all_done[rec["log_index"]] = rec
    counts = {}
    for rec in all_done.values():
        key = (rec["stratum"], rec["outcome"])
        counts[key] = counts.get(key, 0) + 1
    record = {"phase": "B re-query",
              "endpoint": "POST " + URL, "batch": BATCH, "workers": WORKERS,
              "base_entries": len(entries),
              "recorded_entries": len(all_done),
              "complete": len(all_done) == len(entries),
              "seconds": round(dt, 1),
              "rate_per_s": round(len(all_done) / dt, 2) if dt else None,
              "failed_by_status": dict(status_counts),
              "counts_by_stratum_outcome": {f"{k[0]}:{k[1]}": v
                                            for k, v in sorted(counts.items())},
              "resume": "entries in state.jsonl are never refetched; "
              "a re-run resumes from the state file",
              "ceiling_seconds": CEILING_S,
              "soft_stop_hit": elapsed() > SOFT_STOP_S and len(all_done) < len(entries)}
    return record


def _single_retry(filed, status_counts):
    """One single-index retry for an entry the batch did not return
    (AD2-12: a non-response is retried once, after a pause)."""
    time.sleep(BACKOFF_S[0])
    out, attempts, failed = fetch_batch([filed["log_index"]], status_counts)
    if failed or filed["log_index"] not in out:
        if failed:
            return "INDETERMINATE", "non-response on batch and on single retry (AD2-12)"
        return "NOT SERVED", ("200 without the entry on batch and on "
                              "single-index retry (AD2-12)")
    return classify_entry(filed, out[filed["log_index"]])


# ----------------------------------------------------------------
# Phase C: grading with the verified checker (imported, not re-implemented).
# ----------------------------------------------------------------

ROUTE_GRADE = {
    "(ii)": "STANDS (C5-form disposition: retention holds within tolerance)",
    "(iii)": "P, scope cut (C5-form disposition)",
    "(iv)": "P, decided against, outcome printed as a no (C5-form disposition)",
    "(i)": "T on the fourth ground (C5-form disposition)",
    "(v)": "T on the fourth ground, unattributed excess (C5-form disposition)",
    "(vii)": "T on the fourth ground, indeterminate stand (C5-form disposition)",
}
RANK = {"(iv)": 4, "(iii)": 3, "(i)": 2, "(v)": 2, "(vii)": 2, "(ii)": 1}


def _unit_counts(records, stratum, band=None):
    """Resolved counts and indeterminate share for one composing unit
    from the re-query records (AD2-12: indeterminates excluded from
    N and U; share over all re-queried entries of the unit)."""
    rows = [r for r in records if r["stratum"] == stratum
            and (band is None or r.get("band") == band)]
    n = sum(1 for r in rows if r["outcome"] == "SERVED")
    u = sum(1 for r in rows if r["outcome"] == "NOT SERVED")
    ind = sum(1 for r in rows if r["outcome"] == "INDETERMINATE")
    total = len(rows)
    share = ind / total if total else 0.0
    return n, u, ind, share, total


def grade(checker, requeries):
    """Grade every composing unit with the checker's own list
    functions; compose per AD2-13(b); compute the printed
    consequence sets per AD8-1. Returns the grade record."""
    test = [r for r in requeries if r["stratum"] == "test_base"]
    ctrl = [r for r in requeries if r["stratum"] == "control"]
    listed = [r for r in requeries if r["stratum"] == "listed_only"]
    nc, uc, indc, sc, _ = _unit_counts(requeries, "control")

    units = {}
    for name, band in (("aggregate", None), ("band 1-2y", "1-2y"), ("band >2y", ">2y")):
        n, u, ind, share, total = _unit_counts(requeries, "test_base", band)
        kind = "aggregate" if band is None else "band"
        step, route = checker.main_list(n, u, share, nc, uc, sc, kind=kind)
        lo_u, hi_u = checker.wilson(u, n)
        lo_c, hi_c = checker.wilson(uc, nc)
        cons = None
        if route != "DESCRIPTIVE":
            viol, exceeds, _, _, _, _ = checker.consequence_main(
                n, u, share, nc, uc, sc, ind, indc)
            cons = {"violations": viol, "exceeds_corner_union": exceeds}
        units[name] = {"N": n, "U": u, "indeterminate": ind, "share": share,
                       "total_requeried": total, "u": u / n if n else None,
                       "wilson_u": [lo_u, hi_u], "step": step, "route": route,
                       "grade_c5_form": ROUTE_GRADE.get(route, "DESCRIPTIVE"),
                       "consequence_arm": cons}
    nl, ul, indl, sharel, _ = _unit_counts(requeries, "listed_only")
    step_l, route_l = checker.vi_list(nl, ul, sharel, nc, uc, sc)
    lo_l, hi_l = checker.wilson(ul, nl)
    viol_l, exceeds_l, _ = checker.consequence_vi(nl, ul, sharel, nc, uc, sc, indl)
    units["listed-only"] = {"Nl": nl, "Ul": ul, "indeterminate": indl,
                            "share": sharel, "ul": ul / nl if nl else None,
                            "wilson_ul": [lo_l, hi_l], "step": step_l,
                            "route": route_l,
                            "consequence_arm": {"violations": viol_l,
                                                "exceeds_corner_union": exceeds_l}}

    # Composition (AD2-13(b)): the most conservative outcome among
    # the composing units governs: (iv) over (iii) over the T tier
    # ((i), (v), (vii)) over (ii). Bands below minimum return
    # DESCRIPTIVE and do not compose; the listed-only stratum can
    # only worsen the disposition, never improve it.
    composing = []
    for name in ("aggregate", "band 1-2y", "band >2y"):
        route = units[name]["route"]
        if route != "DESCRIPTIVE":
            composing.append((name, route))
    listed_route = units["listed-only"]["route"]
    if listed_route == "(iv)-disp":
        composing.append(("listed-only", "(iv)"))
    elif listed_route == "(iii)-disp":
        composing.append(("listed-only", "(iii)"))
    if composing:
        worst_name, worst_route = max(composing, key=lambda nr: RANK[nr[1]])
    else:
        worst_name, worst_route = "aggregate", units["aggregate"]["route"]
    record = {
        "phase": "C grading",
        "checker_sha256": CHECKER_SHA256,
        "control": {"Nc": nc, "Uc": uc, "indeterminate": indc, "share": sc,
                    "c": uc / nc if nc else None,
                    "wilson_c": list(checker.wilson(uc, nc))},
        "units": units,
        "composition": {"composing_units": composing,
                        "governing_unit": worst_name,
                        "governing_route": worst_route,
                        "grade_c5_form": ROUTE_GRADE.get(worst_route, "DESCRIPTIVE")},
        "c3c_letter": None,
        "c3c_letter_note": "OPEN (OSQ-7): the instrument states the list's "
        "routes and their C5-form dispositions; it does not state the "
        "letter the composed route assigns to C3c, whose current letter "
        "is T on the third ground. The letter is for Step 9 / Step 12 "
        "adjudication on this record, not for this runner to assign.",
        "infeasibility_sentence_inputs": {
            "measured_sustained_rate_per_s": RATE_MEASURED,
            "required_rate_30d_per_s": RATE_LINE_30D,
            "regrade_rate_per_s": RATE_LINE_REGRADE,
            "shortfall_factor_30d": round(RATE_LINE_30D / RATE_MEASURED, 1),
            "shortfall_factor_regrade": round(RATE_LINE_REGRADE / RATE_MEASURED, 1),
            "scope": "one client, one vantage point (Colab), 2026-12-03, "
            "fixed configuration of 4 workers, batch 10 (AD11-5)"},
    }
    return record


# ----------------------------------------------------------------
# Driver.
# ----------------------------------------------------------------

def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="S3 sampled-grade runner (Steps 8-12, measurement half)")
    ap.add_argument("--records-dir", default=None)
    ap.add_argument("--e8-path", default=None,
                    help="path to the filed E8 census record (default: "
                    "<records-dir>/E8-census-signatures.md)")
    ap.add_argument("--out-dir", default=OUT)
    ap.add_argument("--phase", choices=["a", "b", "c", "all"], default="all")
    args = ap.parse_args(argv)
    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    log("sampled-grade runner starting; checker lock " + CHECKER_SHA256[:12] + "...", out_dir)

    if args.phase in ("a", "all"):
        if not args.records_dir:
            print("Phase A needs --records-dir", file=sys.stderr)
            return 3
        base, record_a = construct_base(args.records_dir, args.e8_path)
        fsync_json(os.path.join(out_dir, "base.json"), base)
        fsync_json(os.path.join(out_dir, "phase_a_record.json"), record_a)
        log(f"Phase A: M={record_a['m_placeable']} of "
            f"{record_a['evidence_base_total']} placeable "
            f"(coverage {record_a['coverage']:.6f}); discharged={record_a['discharged']}",
            out_dir)
        if not record_a["discharged"]:
            log("Phase A contingency: " + record_a["contingency"], out_dir)
            if args.phase == "a":
                return 2
            return 2

    if args.phase in ("b", "all"):
        base_path = os.path.join(out_dir, "base.json")
        if not os.path.exists(base_path):
            print("Phase B needs base.json (run Phase A first)", file=sys.stderr)
            return 3
        base = _read_json(base_path)
        record_a = _read_json(os.path.join(out_dir, "phase_a_record.json"))
        if not record_a.get("discharged"):
            print("Phase B refused: Phase A contingency did not discharge the step",
                  file=sys.stderr)
            return 2
        state_path = os.path.join(out_dir, "state.jsonl")
        record_b = requery_base(base, out_dir, state_path)
        fsync_json(os.path.join(out_dir, "phase_b_record.json"), record_b)
        log(f"Phase B: {record_b['recorded_entries']}/{record_b['base_entries']} "
            f"recorded; complete={record_b['complete']}", out_dir)
        if not record_b["complete"]:
            log("Phase B incomplete (ceiling or stop); re-run resumes from state.jsonl",
                out_dir)
            return 3

    if args.phase in ("c", "all"):
        state_path = os.path.join(out_dir, "state.jsonl")
        if not os.path.exists(state_path):
            print("Phase C needs state.jsonl (run Phase B first)", file=sys.stderr)
            return 3
        requeries = [json.loads(line) for line in open(state_path)
                     if line.strip()]
        checker = load_checker()
        record_c = grade(checker, requeries)
        fsync_json(os.path.join(out_dir, "grade_record.json"), record_c)
        log(f"Phase C: governing route {record_c['composition']['governing_route']} "
            f"from {record_c['composition']['governing_unit']}", out_dir)

    manifest = {"runner": "sampled_grade_ad13.py (execution variant of "
                "sampled_grade.py under AD13-5; the file of record is "
                "unmodified)",
                "instrument": "PLAN-REVISION-v4 + Amendments 1-Complete, 2-13",
                "census_base_substitution": "fresh census summary of "
                "2026-12-05 staged in place of the filed "
                "census_2026-11-04.json (AD13-5); census date "
                "2026-12-05; census window "
                "[\"2026-12-05\", \"2026-12-05\"]",
                "checker_sha256": CHECKER_SHA256,
                "checker_file": "step2_list_check_vendored.py",
                "endpoint": "POST " + URL,
                "batch": BATCH, "workers": WORKERS,
                "measured_sustained_rate_per_s": RATE_MEASURED,
                "pilot_spans": PILOT_SPANS,
                "ceiling_seconds": CEILING_S,
                "phases_run": args.phase,
                "elapsed_seconds": round(elapsed(), 1),
                "finished_utc": datetime.now(timezone.utc).isoformat(),
                "outputs": sorted(os.listdir(out_dir))}
    fsync_json(os.path.join(out_dir, "manifest.json"), manifest)
    log("manifest written", out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
