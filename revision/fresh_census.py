# S3 revision round, Amendment 13: the fresh census runner.
#
# What this is. Amendment 13 (PLAN-REVISION-v4-AMENDMENT-13.md)
# replaces the filed aggregate-only census of 2026-11-04 with a
# fresh census that files per-entry records, so the Step 2 sampled
# grade's strata can be constructed (the filed census holds counts
# by key prefix and a total, and no per-entry UUIDs, log indexes,
# or integration times: Phase A of sampled_grade.py measures
# M = 0 placeable of 509,569 on it).
#
# The population is the original census's population, identically:
# every entry POST /api/v1/index/retrieve returns for each of the
# 19 endorsement keys extracted from the reference-values files as
# filed in the track (30 raw key blocks, 20 unique DER keys, the
# Rekor log key excluded), each key identified by the SHA-256
# fingerprint of its DER encoding. The two guide-only fingerprints
# are not queried (no key material exists; the filed total already
# excludes them).
#
# Stages (each resumable; a re-run never repeats recorded work):
#   extract    read the txtpb sources, write keys.json; verify the
#              extracted prefix set equals the filed census's key
#              set exactly, or stop.
#   enumerate  stage 1: one index/retrieve query per key; save the
#              full UUID list per key (census-lists/<prefix>.json).
#              The first query (key 021205b2, filed count 3) is the
#              probe: if it does not return a UUID list, stop.
#   retrieve   stage 2: fetch every enumerated entry through POST
#              /api/v1/log/entries/retrieve {"entryUUIDs": [...]},
#              batches of 10, 4 workers fixed, the pilot retry
#              policy; one fsynced JSONL record per UUID in
#              entries/<prefix>.jsonl. Classification mirrors
#              AD2-12 (see classify()).
#   finalize   write the census summary (the filed census's shape,
#              fresh counts), served_at_census.json (the format
#              sampled_grade.py Phase A documents), the
#              reconciliation record against the filed census, and
#              the manifest.
#
# Endpoint configuration (attempt 3, landed 2026-12-03; AD12-1):
# batch cap 10, 4 workers, 4 attempts per request with Retry-After
# honoured else backoff 2/5/10 s, 60 s timeout, 2 h host ceiling
# with soft stop 10 min before. Sustained rate measured for this
# configuration: 47.19 entries/s (on the logIndexes form; the
# entryUUIDs form is the same endpoint under the same cap).
#
# Usage (stdlib only; the endpoints are public, no credential):
#   python3 fresh_census.py extract   --out-dir <dir>
#   python3 fresh_census.py enumerate --out-dir <dir>
#   python3 fresh_census.py retrieve  --out-dir <dir>
#   python3 fresh_census.py finalize  --out-dir <dir>
#   python3 fresh_census.py all       --out-dir <dir>
# Exit codes: 0 done (for retrieve: stage 2 complete); 3 hard
# failure (key-set mismatch, probe failure, unreadable sources);
# 4 retrieve soft-stopped at the ceiling with work left (resume by
# re-running the stage).
#
# Records read, never executed: the txtpb sources and the filed
# census are data files, read as data.

import argparse
import base64
import concurrent.futures as cf
import hashlib
import http.client
import json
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
    _HERE = os.getcwd()
_TRACK = os.path.abspath(os.path.join(_HERE, "..", ".."))

INDEX_URL = "https://rekor.sigstore.dev/api/v1/index/retrieve"
RETRIEVE_URL = "https://rekor.sigstore.dev/api/v1/log/entries/retrieve"
ENTRY_URL = "https://rekor.sigstore.dev/api/v1/log/entries"  # + /<uuid>
BATCH = 10
WORKERS = 4
MAX_ATTEMPTS = 4
TIMEOUT_S = 60
BACKOFF_S = (2, 5, 10)
CEILING_S = 2 * 3600
SOFT_STOP_S = CEILING_S - 600

REKOR_KEY_PREFIX = "c0d23d6a"
FILED_CENSUS_DATE = "2026-11-04"
# End of the original census date, UTC: the filed-population
# reconciliation counts fresh records integrated at or before it.
FILED_CUTOFF_EPOCH = int(datetime(2026, 11, 4, 23, 59, 59,
                                  tzinfo=timezone.utc).timestamp())
RATE_MEASURED = 47.19

DEFAULT_SOURCES = [
    os.path.join(_TRACK, "code", "cfc-repo", "kms", "reference_values",
                 "reference_values.txtpb"),
    os.path.join(_TRACK, "code", "cfc-repo", "access_policy_reference_values",
                 "gboard.txtpb"),
    os.path.join(_TRACK, "code", "cfc-repo", "access_policy_reference_values",
                 "google_app.txtpb"),
    os.path.join(_TRACK, "code", "cfc-repo", "access_policy_reference_values",
                 "pixel_search.txtpb"),
    os.path.join(_TRACK, "code", "cfc-repo",
                 "access_policy_reference_values",
                 "private_compute_services.txtpb"),
    os.path.join(_TRACK, "code", "cfc-repo", "access_policy_reference_values",
                 "recorder.txtpb"),
]
DEFAULT_FILED_CENSUS = os.path.join(
    _TRACK, "reproduction-package", "data", "census_2026-11-04.json")

T0 = time.time()
OUT_DIR = None


def elapsed():
    return time.time() - T0


def log(msg):
    line = f"{elapsed():9.1f}s {msg}"
    print(line, flush=True)
    if OUT_DIR:
        with open(os.path.join(OUT_DIR, "run.log"), "a") as f:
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


def now_iso():
    return datetime.now(timezone.utc).isoformat()


# ----------------------------------------------------------------
# Key extraction (pure).
# ----------------------------------------------------------------

def parse_txtpb_raw_keys(text):
    """All DER byte strings filed as raw: "..." in a reference-values
    textproto. Adjacent quoted segments concatenate, per textproto.
    The escapes are C-style; the filed files use \\xNN hex escapes."""
    ders = []
    for m in re.finditer(r'raw:\s*((?:"(?:\\.|[^"\\])*"\s*)+)', text):
        blob = "".join(re.findall(r'"((?:\\.|[^"\\])*)"', m.group(1)))
        ders.append(blob.encode("utf-8").decode("unicode_escape")
                    .encode("latin-1"))
    return ders


def pem_of_der(der):
    b64 = base64.b64encode(der).decode()
    lines = [b64[i:i + 64] for i in range(0, len(b64), 64)]
    return "-----BEGIN PUBLIC KEY-----\n" + "\n".join(lines) \
        + "\n-----END PUBLIC KEY-----\n"


def extract_keys(source_files):
    """Dedupe the DER keys across the source files, drop the Rekor
    log key, and return the endorsement keys sorted by prefix:
    [{key_prefix, fingerprint, der_b64, pem, sources}]."""
    seen = {}
    for path in source_files:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        for der in parse_txtpb_raw_keys(text):
            seen.setdefault(der, set()).add(os.path.basename(path))
    keys = []
    for der, srcs in seen.items():
        fp = hashlib.sha256(der).hexdigest()
        if fp.startswith(REKOR_KEY_PREFIX):
            continue
        keys.append({"key_prefix": fp[:8], "fingerprint": fp,
                     "der_b64": base64.b64encode(der).decode(),
                     "pem": pem_of_der(der), "sources": sorted(srcs)})
    keys.sort(key=lambda k: k["key_prefix"])
    return keys


# ----------------------------------------------------------------
# HTTP, pilot policy (4 attempts, Retry-After honoured, backoff
# 2/5/10 s, 60 s timeout). A truncated body is a failed attempt:
# the original census's large index responses failed exactly this
# way, and the cure is to re-run the whole query.
# ----------------------------------------------------------------

def _request(url, body=None, status_counts=None, opener=None):
    """One logical request under the retry policy. Returns the
    parsed JSON body on HTTP 200. Raises _RequestFailed after the
    final attempt (status_counts records every failed attempt)."""
    open_fn = opener or urllib.request.urlopen
    counts = status_counts if status_counts is not None else {}
    attempts = 0
    while True:
        attempts += 1
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json",
                     "Accept": "application/json"})
        try:
            with open_fn(req, timeout=TIMEOUT_S) as r:
                raw = r.read()
            return json.loads(raw), attempts
        except urllib.error.HTTPError as e:
            counts[str(e.code)] = counts.get(str(e.code), 0) + 1
            if attempts >= MAX_ATTEMPTS:
                raise _RequestFailed(attempts, counts)
            wait = e.headers.get("Retry-After") if e.headers else None
            try:
                delay = float(wait)
            except (TypeError, ValueError):
                delay = BACKOFF_S[min(attempts - 1, 2)]
            time.sleep(delay)
        except Exception as e:  # IncompleteRead, URLError, JSON errors
            counts[type(e).__name__] = counts.get(type(e).__name__, 0) + 1
            if attempts >= MAX_ATTEMPTS:
                raise _RequestFailed(attempts, counts)
            time.sleep(BACKOFF_S[min(attempts - 1, 2)])


class _RequestFailed(Exception):
    def __init__(self, attempts, counts):
        super().__init__(f"request failed after {attempts} attempts")
        self.attempts = attempts
        self.counts = counts


def enumerate_key(key, status_counts=None, opener=None):
    """Stage 1 for one key: POST index/retrieve with the SearchIndex
    publicKey form. Returns the UUID list (validated shape)."""
    body = {"publicKey": {"format": "x509",
                           "content": base64.b64encode(
                               key["pem"].encode()).decode()}}
    data, _ = _request(INDEX_URL, body, status_counts, opener)
    if not isinstance(data, list) or not all(
            isinstance(u, str)
            and re.fullmatch(r"[0-9a-fA-F]{64}([0-9a-fA-F]{16})?", u)
            for u in data):
        raise ValueError("index/retrieve returned a non-UUID-list response")
    return data


def fetch_uuid_batch(uuids, status_counts=None, opener=None):
    """Stage 2 batch: POST entries/retrieve {"entryUUIDs": [...]}.
    Returns ({uuid: entry}, attempts). Raises _RequestFailed."""
    body = {"entryUUIDs": list(uuids)}
    data, attempts = _request(RETRIEVE_URL, body, status_counts, opener)
    out = {}
    for obj in data:
        for uuid, entry in obj.items():
            out[uuid] = entry
    return out, attempts


def fetch_single_uuid(uuid, status_counts=None, opener=None):
    """The AD2-12 single-UUID retry: GET entries/<uuid>. Returns the
    entry dict, "absent" on a definitive 404, or None on
    non-response after retries."""
    counts = status_counts if status_counts is not None else {}
    try:
        data, _ = _request(ENTRY_URL + "/" + uuid, None, counts, opener)
    except _RequestFailed as f:
        if f.counts.get("404"):
            return "absent"
        return None
    if isinstance(data, dict) and uuid in data:
        return data[uuid]
    return "absent"


# ----------------------------------------------------------------
# Per-entry records (pure schema + construction).
# ----------------------------------------------------------------

RECORD_FIELDS = {
    "uuid": str, "log_index": (int, type(None)),
    "integrated_time": (int, type(None)), "key_prefix": str,
    "key_fingerprint": str, "kind": (str, type(None)),
    "api_version": (str, type(None)), "log_id": (str, type(None)),
    "embedded_key_prefix": (str, type(None)),
    "embedded_key_match": (bool, type(None)),
    "outcome": str, "attempts": int, "retrieved_at": str,
}
OUTCOMES = ("served", "not_served", "indeterminate")


def validate_record(rec):
    """Raise ValueError unless rec is exactly one per-entry record
    of the Amendment 13 schema."""
    if set(rec) != set(RECORD_FIELDS):
        raise ValueError(f"record fields {sorted(rec)} != schema")
    for field, types in RECORD_FIELDS.items():
        if not isinstance(rec[field], types):
            raise ValueError(f"field {field}: bad type "
                             f"{type(rec[field]).__name__}")
    if rec["outcome"] not in OUTCOMES:
        raise ValueError(f"bad outcome {rec['outcome']}")
    if rec["outcome"] == "served" and (rec["log_index"] is None
                                       or rec["integrated_time"] is None):
        raise ValueError("a served record must carry log_index and "
                         "integrated_time")
    return True


def _der_from_key_content(content_b64):
    """Decode an entry body's embedded public-key content (base64 of
    a PEM block, as the filed exemplars carry) to DER bytes."""
    try:
        raw = base64.b64decode(content_b64)
    except Exception:
        return None
    if raw.startswith(b"-----BEGIN"):
        try:
            body = b"".join(line.strip() for line in raw.splitlines()
                            if line and not line.startswith(b"-----"))
            return base64.b64decode(body)
        except Exception:
            return None
    return raw


def embedded_key_prefix(entry):
    """The fingerprint prefix of the public key embedded in the
    entry body, where the entry type carries one at a known path
    (rekord / intoto / hashedrekord: spec.signature.publicKey;
    dsse: spec.signatures[].publicKey). Else None."""
    try:
        body = json.loads(base64.b64decode(entry["body"]))
    except Exception:
        return None
    spec = body.get("spec") or {}
    candidates = []
    sig = spec.get("signature")
    if isinstance(sig, dict) and isinstance(sig.get("publicKey"), dict):
        candidates.append(sig["publicKey"].get("content"))
    for s in spec.get("signatures") or []:
        if isinstance(s, dict) and isinstance(s.get("publicKey"), dict):
            candidates.append(s["publicKey"].get("content"))
    for content in candidates:
        if content:
            der = _der_from_key_content(content)
            if der:
                return hashlib.sha256(der).hexdigest()[:8]
    return None


def parse_entry(entry):
    """The filed fields of one served LogEntry."""
    kind = api_version = None
    try:
        body = json.loads(base64.b64decode(entry["body"]))
        kind = body.get("kind")
        api_version = body.get("apiVersion")
    except Exception:
        pass
    return {"log_index": entry.get("logIndex"),
            "integrated_time": entry.get("integratedTime"),
            "log_id": entry.get("logID"), "kind": kind,
            "api_version": api_version,
            "embedded_key_prefix": embedded_key_prefix(entry)}


def make_record(uuid, key, outcome, attempts, retrieved_at,
                entry=None):
    rec = {"uuid": uuid, "log_index": None, "integrated_time": None,
           "key_prefix": key["key_prefix"],
           "key_fingerprint": key["fingerprint"], "kind": None,
           "api_version": None, "log_id": None,
           "embedded_key_prefix": None, "embedded_key_match": None,
           "outcome": outcome, "attempts": attempts,
           "retrieved_at": retrieved_at}
    if entry is not None:
        rec.update(parse_entry(entry))
        if rec["embedded_key_prefix"] is not None:
            rec["embedded_key_match"] = (
                rec["embedded_key_prefix"] == key["key_prefix"])
    validate_record(rec)
    return rec


def classify(uuid, batch, retry):
    """AD2-12 classification for one UUID. batch is the batch's
    {uuid: entry} map or None if the batch request failed; retry is
    the single-UUID retry's result (entry / "absent" / None) or the
    string "not-run". Returns (outcome, entry_or_None)."""
    if batch is not None and uuid in batch:
        return "served", batch[uuid]
    if retry == "not-run":
        return "indeterminate", None
    if isinstance(retry, dict):
        return "served", retry
    if retry == "absent":
        return "not_served", None
    return "indeterminate", None


def plan_batches(done_uuids, uuids, batch=BATCH):
    """The batches of not-yet-recorded UUIDs, in list order. Resume
    is this function: recorded UUIDs are never refetched."""
    todo = [u for u in uuids if u not in done_uuids]
    return [todo[i:i + batch] for i in range(0, len(todo), batch)]


# ----------------------------------------------------------------
# Pure outputs: census summary, served document, reconciliation.
# ----------------------------------------------------------------

def build_census_summary(records_by_key, census_date):
    """The fresh census summary, in the filed census's shape.
    records_by_key: {key_prefix: [records]} (stage-1 counts are the
    enumerated totals; the summary counts the enumerated UUIDs)."""
    counts = {}
    total = 0
    for prefix, uuids in records_by_key.items():
        counts[prefix] = len(uuids)
        total += len(uuids)
    return {"experiment": f"E8 all-keys endorsement census, fresh "
                          f"run {census_date} (Amendment 13)",
            "endpoint": "POST https://rekor.sigstore.dev/api/v1/"
                        "index/retrieve",
            "note": "Per-entry records in entries/<prefix>.jsonl; "
                    "stage 2 via POST /api/v1/log/entries/retrieve "
                    "(entryUUIDs). Population identical to the "
                    "2026-11-04 census: the 19 endorsement keys of "
                    "the filed reference values.",
            "counts_by_key_prefix": counts, "total_entries": total}


def build_served_document(records):
    """served_at_census.json, in the format sampled_grade.py
    Phase A documents, with log_index carried as an additional
    field on each item (AD13-5). Served entries carry their own
    retrieval
    date; not-served entries form the listed-only list with
    integrated_time as filed (null where the log does not serve
    the entry, per AD13-4). Indeterminate entries appear in
    neither list; they are counted in the manifest."""
    served, listed = [], []
    for rec in records:
        if rec["outcome"] == "served":
            served.append({"uuid": rec["uuid"],
                           "log_index": rec["log_index"],
                           "integrated_time": rec["integrated_time"],
                           "retrieved_date": rec["retrieved_at"][:10]})
        elif rec["outcome"] == "not_served":
            listed.append({"uuid": rec["uuid"],
                           "log_index": rec["log_index"],
                           "integrated_time": rec["integrated_time"]})
    return {"served": served, "listed_only": listed}


def reconcile(records_by_key, enumerated_by_key, filed_census):
    """The AD13-6 reconciliations, computed from the per-entry
    records. records_by_key / enumerated_by_key: {prefix: [...]}.
    Returns the reconciliation record; mismatches are reported as
    data (filed deltas), never absorbed."""
    filed_counts = filed_census["counts_by_key_prefix"]
    per_key = {}
    totals = {"filed": 0, "fresh_at_or_before_cutoff": 0,
              "fresh_enumerated": 0}
    for prefix in sorted(set(filed_counts) | set(enumerated_by_key)):
        recs = records_by_key.get(prefix, [])
        at_cutoff = sum(1 for r in recs
                        if r["outcome"] == "served"
                        and r["integrated_time"] is not None
                        and r["integrated_time"] <= FILED_CUTOFF_EPOCH)
        outcomes = {o: sum(1 for r in recs if r["outcome"] == o)
                    for o in OUTCOMES}
        enumerated = len(enumerated_by_key.get(prefix, []))
        per_key[prefix] = {
            "filed_count": filed_counts.get(prefix),
            "fresh_at_or_before_cutoff": at_cutoff,
            "delta_vs_filed": (at_cutoff - filed_counts[prefix]
                               if prefix in filed_counts else None),
            "fresh_enumerated": enumerated,
            "records_written": len(recs), "outcomes": outcomes,
            "internal_match": enumerated == len(recs),
            "filed_match": (prefix in filed_counts
                            and at_cutoff == filed_counts[prefix]),
        }
        totals["filed"] += filed_counts.get(prefix, 0)
        totals["fresh_at_or_before_cutoff"] += at_cutoff
        totals["fresh_enumerated"] += enumerated
    return {"cutoff": "2026-11-04T23:59:59Z",
            "basis": "served records with integrated_time at or "
                     "before the cutoff; entries integrated after "
                     "it are new population, reported per key as "
                     "fresh_enumerated minus the at-cutoff count",
            "per_key": per_key, "totals": totals,
            "all_filed_match": all(v["filed_match"]
                                   for v in per_key.values()),
            "all_internal_match": all(v["internal_match"]
                                      for v in per_key.values())}


# ----------------------------------------------------------------
# Stages.
# ----------------------------------------------------------------

def _keys_path(out_dir):
    return os.path.join(out_dir, "keys.json")


def _load_keys(out_dir):
    with open(_keys_path(out_dir)) as f:
        return json.load(f)


def stage_extract(out_dir, source_files, filed_census_path):
    keys = extract_keys(source_files)
    if filed_census_path and os.path.exists(filed_census_path):
        with open(filed_census_path) as f:
            filed = json.load(f)
        filed_prefixes = set(filed["counts_by_key_prefix"])
        got = {k["key_prefix"] for k in keys}
        if got != filed_prefixes:
            log(f"KEY SET MISMATCH: extracted {sorted(got)} != filed "
                f"{sorted(filed_prefixes)}; refusing to proceed")
            return 3
        log(f"key set verified: {len(keys)} keys == the filed "
            f"census's {len(filed_prefixes)} prefixes")
    fsync_json(_keys_path(out_dir),
               {"keys": keys, "extracted_at": now_iso(),
                "sources": [os.path.basename(p) for p in source_files]})
    log(f"extract: {len(keys)} endorsement keys written to keys.json")
    return 0


def stage_enumerate(out_dir):
    keys = _load_keys(out_dir)["keys"]
    lists_dir = os.path.join(out_dir, "census-lists")
    os.makedirs(lists_dir, exist_ok=True)
    # The probe is the smallest filed key: 021205b2 (filed count 3).
    ordered = sorted(keys, key=lambda k: 0 if k["key_prefix"] == "021205b2"
                     else 1)
    total = 0
    for key in ordered:
        path = os.path.join(lists_dir, key["key_prefix"] + ".json")
        if os.path.exists(path):
            with open(path) as f:
                uuids = json.load(f)
            log(f"enumerate {key['key_prefix']}: already filed "
                f"({len(uuids)} UUIDs); skipped")
            total += len(uuids)
            continue
        counts = {}
        try:
            uuids = enumerate_key(key, counts)
        except (_RequestFailed, ValueError) as e:
            log(f"enumerate {key['key_prefix']}: FAILED ({e}); "
                f"status counts {counts}; stopping")
            return 3
        fsync_json(path, uuids)
        total += len(uuids)
        log(f"enumerate {key['key_prefix']}: {len(uuids)} UUIDs filed")
    log(f"enumerate complete: {total} UUIDs across {len(keys)} keys")
    return 0


def _fetch_batch_records(batch, key, status_counts):
    """Fetch one batch and classify every UUID in it, with the
    single-UUID retry for omitted entries (AD2-12). Returns
    (records, attempts_total)."""
    retrieved_at = now_iso()
    try:
        out, attempts = fetch_uuid_batch(batch, status_counts)
    except _RequestFailed as f:
        return [make_record(u, key, "indeterminate", f.attempts,
                            retrieved_at) for u in batch], f.attempts
    records = []
    for uuid in batch:
        if uuid in out:
            records.append(make_record(uuid, key, "served", attempts,
                                       retrieved_at, out[uuid]))
        else:
            retry = fetch_single_uuid(uuid, status_counts)
            outcome, entry = classify(uuid, {}, retry)
            records.append(make_record(uuid, key, outcome,
                                       attempts + 1, retrieved_at,
                                       entry))
    return records, attempts


def stage_retrieve(out_dir):
    keys = _load_keys(out_dir)["keys"]
    entries_dir = os.path.join(out_dir, "entries")
    os.makedirs(entries_dir, exist_ok=True)
    stats_path = os.path.join(out_dir, "stage2-stats.json")
    stats = {"seconds": 0.0, "records": 0, "sessions": 0}
    if os.path.exists(stats_path):
        with open(stats_path) as f:
            stats = json.load(f)
    stats["sessions"] += 1
    t_start = time.time()
    n_new = 0
    complete = True
    for key in keys:
        prefix = key["key_prefix"]
        list_path = os.path.join(out_dir, "census-lists",
                                 prefix + ".json")
        if not os.path.exists(list_path):
            log(f"retrieve {prefix}: no enumerated list; run the "
                f"enumerate stage first")
            return 3
        with open(list_path) as f:
            uuids = json.load(f)
        rec_path = os.path.join(entries_dir, prefix + ".jsonl")
        done = set()
        if os.path.exists(rec_path):
            with open(rec_path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        done.add(json.loads(line)["uuid"])
        batches = plan_batches(done, uuids)
        if not batches:
            log(f"retrieve {prefix}: complete ({len(done)} records)")
            continue
        log(f"retrieve {prefix}: {len(done)} recorded, "
            f"{len(uuids) - len(done)} to fetch in {len(batches)} "
            f"batches")
        status_counts = {}
        with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
            for records, _att in ex.map(
                    lambda b: _fetch_batch_records(b, key,
                                                   status_counts),
                    batches):
                for rec in records:
                    append_jsonl(rec_path, rec)
                    n_new += 1
                if elapsed() > SOFT_STOP_S:
                    complete = False
                    break
        log(f"retrieve {prefix}: status counts {status_counts}")
        if not complete:
            break
    stats["seconds"] += round(time.time() - t_start, 1)
    stats["records"] += n_new
    fsync_json(stats_path, stats)
    if not complete:
        log(f"SOFT STOP: ceiling approaching; {n_new} records this "
            f"session; re-run the retrieve stage to resume")
        return 4
    rate = (stats["records"] / stats["seconds"]
            if stats["seconds"] else None)
    log(f"retrieve complete: {stats['records']} records in "
        f"{stats['seconds']}s cumulative "
        f"({rate:.2f}/s vs the measured {RATE_MEASURED}/s)"
        if rate else "retrieve complete")
    return 0


def stage_finalize(out_dir, filed_census_path):
    keys = _load_keys(out_dir)["keys"]
    records_by_key, enumerated_by_key = {}, {}
    all_records = []
    for key in keys:
        prefix = key["key_prefix"]
        with open(os.path.join(out_dir, "census-lists",
                               prefix + ".json")) as f:
            enumerated_by_key[prefix] = json.load(f)
        recs = []
        rec_path = os.path.join(out_dir, "entries", prefix + ".jsonl")
        if os.path.exists(rec_path):
            with open(rec_path) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        recs.append(json.loads(line))
        records_by_key[prefix] = recs
        all_records.extend(recs)
    served_dates = [r["retrieved_at"][:10] for r in all_records
                    if r["outcome"] == "served"]
    census_date = max(served_dates) if served_dates else None
    window = [min(served_dates), census_date] if served_dates else None
    summary = build_census_summary(enumerated_by_key, census_date)
    fsync_json(os.path.join(out_dir, "fresh_census_summary.json"),
               summary)
    fsync_json(os.path.join(out_dir, "served_at_census.json"),
               build_served_document(all_records))
    recon = None
    if filed_census_path and os.path.exists(filed_census_path):
        with open(filed_census_path) as f:
            filed = json.load(f)
        recon = reconcile(records_by_key, enumerated_by_key, filed)
        fsync_json(os.path.join(out_dir, "reconciliation.json"), recon)
    stats = {}
    stats_path = os.path.join(out_dir, "stage2-stats.json")
    if os.path.exists(stats_path):
        with open(stats_path) as f:
            stats = json.load(f)
    outcomes = {o: sum(1 for r in all_records if r["outcome"] == o)
                for o in OUTCOMES}
    manifest = {"runner": "fresh_census.py",
                "instrument": "PLAN-REVISION-v4 + Amendment 13",
                "census_date": census_date, "census_window": window,
                "enumerated_total": summary["total_entries"],
                "records_written": len(all_records),
                "outcomes": outcomes,
                "stage2_stats": stats,
                "measured_rate_reference_per_s": RATE_MEASURED,
                "reconciliation": (None if recon is None else {
                    "all_filed_match": recon["all_filed_match"],
                    "all_internal_match": recon["all_internal_match"],
                    "totals": recon["totals"]}),
                "finished_utc": now_iso(),
                "outputs": sorted(os.listdir(out_dir))}
    fsync_json(os.path.join(out_dir, "manifest.json"), manifest)
    log(f"finalize: census date {census_date}, window {window}, "
        f"{len(all_records)} records, outcomes {outcomes}")
    if recon is not None:
        log(f"reconciliation: filed match "
            f"{recon['all_filed_match']}, internal match "
            f"{recon['all_internal_match']}, totals {recon['totals']}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="S3 Amendment 13 fresh census runner")
    ap.add_argument("stage", choices=["extract", "enumerate",
                                      "retrieve", "finalize", "all"])
    ap.add_argument("--out-dir", default=os.environ.get(
        "FRESH_CENSUS_OUT", os.path.join(_HERE, "fresh-census")))
    ap.add_argument("--source-file", action="append", default=None,
                    help="txtpb source (repeatable; default: the "
                         "track's filed reference-values files)")
    ap.add_argument("--filed-census", default=DEFAULT_FILED_CENSUS)
    args = ap.parse_args(argv)
    global OUT_DIR
    OUT_DIR = args.out_dir
    os.makedirs(OUT_DIR, exist_ok=True)
    sources = args.source_file or DEFAULT_SOURCES
    log(f"fresh census runner; stage {args.stage}; out {OUT_DIR}")
    if args.stage in ("extract", "all"):
        rc = stage_extract(OUT_DIR, sources, args.filed_census)
        if rc:
            return rc
    if args.stage in ("enumerate", "all"):
        rc = stage_enumerate(OUT_DIR)
        if rc:
            return rc
    if args.stage in ("retrieve", "all"):
        rc = stage_retrieve(OUT_DIR)
        if rc:
            return rc
    if args.stage in ("finalize", "all"):
        return stage_finalize(OUT_DIR, args.filed_census)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
