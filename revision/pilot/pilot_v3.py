# S3 revision plan, Step 0 pilot (test 58 arm (g) packet evidence).
# Parallel batched traversal of the public Rekor v1 log through
# POST /api/v1/log/entries/retrieve. Stdlib only.
# Phases: A batch-size probes; B configuration confirmation at the
# author-ruled fixed 4 workers; D checkpoint-resume demonstration (run
# before the main span so it completes even if the ceiling truncates
# the span); C main span in segments. Attempt 3 spans are fresh
# (confirmation 550M, resume 650M, main 450M), disjoint from attempts
# 1-2 and from Step 1's stratified spans.
# Ceiling: 2 hours host time, enforced by the script.
import concurrent.futures as cf
import json
import os
import time
import urllib.error
import urllib.request

URL = "https://rekor.sigstore.dev/api/v1/log/entries/retrieve"
OUT = os.environ.get("PILOT_OUT", "/kaggle/working/pilot")
os.makedirs(OUT, exist_ok=True)
STATE = os.path.join(OUT, "pilot-state.log")
RECORD = os.path.join(OUT, "pilot-record.json")
CEILING_S = 2 * 3600
SOFT_STOP_S = CEILING_S - 600  # stop starting new work 10 min before ceiling
T0 = time.time()


def log(msg):
    line = f"{time.time() - T0:9.1f}s {msg}"
    print(line, flush=True)
    with open(STATE, "a") as f:
        f.write(line + "\n")


def elapsed():
    return time.time() - T0


STATUS_COUNTS = {}


def fetch_batch(idxs):
    """One retrieve request. Returns (entries dict idx->uuid, attempts, errors).
    Failed requests are counted by HTTP status in STATUS_COUNTS; Retry-After
    is honored; backoff 2/5/10 s across four attempts."""
    body = json.dumps({"logIndexes": idxs}).encode()
    attempts = 0
    while True:
        attempts += 1
        req = urllib.request.Request(
            URL, data=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
            out = {}
            for obj in data:
                for uuid, entry in obj.items():
                    out[entry.get("logIndex")] = uuid
            return out, attempts, 0
        except urllib.error.HTTPError as e:
            STATUS_COUNTS[str(e.code)] = STATUS_COUNTS.get(str(e.code), 0) + 1
            if attempts >= 4:
                return {}, attempts, 1
            wait = e.headers.get("Retry-After") if e.headers else None
            try:
                delay = float(wait)
            except (TypeError, ValueError):
                delay = (2, 5, 10)[min(attempts - 1, 2)]
            time.sleep(delay)
        except Exception as e:
            STATUS_COUNTS[type(e).__name__] = STATUS_COUNTS.get(type(e).__name__, 0) + 1
            if attempts >= 4:
                return {}, attempts, 1
            time.sleep((2, 5, 10)[min(attempts - 1, 2)])


def fetch_span(start, count, workers, want=None):
    """Fetch `count` entries from `start` in batches of 10 with `workers`
    parallel requests. Returns (digests, stats). digests: idx -> uuid."""
    batches = [list(range(start + i, min(start + i + 10, start + count)))
               for i in range(0, count, 10)]
    digests = {}
    attempts = 0
    errors = 0
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        for out, att, err in ex.map(fetch_batch, batches):
            digests.update(out)
            attempts += att
            errors += err
    dt = time.time() - t0
    missing = count - len(digests)
    stats = {"start": start, "requested": count, "fetched": len(digests),
             "missing": missing, "failed_requests": errors,
             "attempts": attempts, "seconds": round(dt, 2),
             "rate_per_s": round(len(digests) / dt, 2) if dt else None,
             "error_share": round((errors + missing) / max(count, 1), 5),
             "failed_by_status": dict(STATUS_COUNTS)}
    return digests, stats


record = {"pilot": "S3 revision Step 0 pilot, attempt 3 (Colab), arm (g) packet evidence; workers fixed at 4 by the author's ruling 2026-12-03 (the error-free level in both prior attempts' tuning data)",
          "endpoint": "POST " + URL,
          "python": os.sys.version.split()[0]}

# Phase A: batch-size probes (largest size the endpoint accepts).
log("Phase A: batch-size probes at index 450000000")
probes = {}
for size in (10, 25, 50, 100):
    idxs = list(range(450_000_000, 450_000_000 + size))
    body = json.dumps({"logIndexes": idxs}).encode()
    req = urllib.request.Request(
        URL, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        probes[size] = {"status": 200, "returned": len(data)}
    except urllib.error.HTTPError as e:
        probes[size] = {"status": e.code, "body": e.read()[:200].decode("utf-8", "replace")}
    except Exception as e:
        probes[size] = {"status": None, "error": f"{type(e).__name__}: {e}"}
    log(f"  batch {size}: {probes[size]}")
accepted = [s for s, p in probes.items() if p.get("status") == 200]
BATCH = max(accepted) if accepted else 0
record["phase_a_batch_probes"] = {str(k): v for k, v in probes.items()}
record["largest_accepted_batch"] = BATCH

# Phase B: configuration confirmation. Attempt 3 does not tune: the
# author ruled a fixed 4 workers (2026-12-03), the highest level with
# zero failed requests in both prior attempts' tuning windows. One
# 5000-entry confirmation measurement on a fresh interval records the
# rate at that configuration.
log("Phase B: confirmation measurement, 5000 entries at 4 workers from 550000000")
_, conf_st = fetch_span(550_000_000, 5000, 4)
record["phase_b_confirmation"] = conf_st
record["chosen_workers"] = 4
WORKERS = 4
log(f"  workers 4: rate {conf_st['rate_per_s']}/s error_share {conf_st['error_share']}")
log(f"Configuration: batch {BATCH} (endpoint cap), workers {WORKERS} (fixed by ruling)")

# Phase D: checkpoint-resume demonstration on 10000 entries from 650000000.
log("Phase D: checkpoint-resume demonstration, 10000 entries from 650000000")
ref, ref_st = fetch_span(650_000_000, 10_000, WORKERS)
half = 5_000
pre, pre_st = fetch_span(650_000_000, half, WORKERS)
ckpt = {"next_index": 650_000_000 + half, "fetched_so_far": len(pre)}
with open(os.path.join(OUT, "pilot-checkpoint.json"), "w") as f:
    json.dump(ckpt, f)
log(f"  stopped at checkpoint {ckpt}; resuming")
post, post_st = fetch_span(ckpt["next_index"], 10_000 - half, WORKERS)
overlap = set(pre) & set(post)
union = dict(pre)
union.update(post)
resume = {"reference_fetched": len(ref), "pre_fetched": len(pre),
          "post_fetched": len(post), "overlap_count": len(overlap),
          "union_fetched": len(union),
          "union_equals_reference": union == ref,
          "no_gap_no_overlap": len(overlap) == 0 and union == ref,
          "reference_stats": ref_st, "pre_stats": pre_st, "post_stats": post_st}
record["phase_d_checkpoint_resume"] = resume
log(f"  resume: {resume['no_gap_no_overlap']} (union {len(union)}, overlap {len(overlap)})")

# Phase C: main span, 100000 entries from 450000000 in 10 segments of 10000.
log("Phase C: main span 100000 entries from 450000000, segments of 10000")
segments = []
total = 0
for seg in range(10):
    if elapsed() > SOFT_STOP_S:
        log(f"  soft stop before segment {seg} at {elapsed():.0f}s")
        break
    start = 450_000_000 + seg * 10_000
    digests, st = fetch_span(start, 10_000, WORKERS)
    with open(os.path.join(OUT, f"pilot-digests-seg{seg}.json"), "w") as f:
        json.dump({str(k): v for k, v in sorted(digests.items())}, f)
    st["segment"] = seg
    segments.append(st)
    total += st["fetched"]
    log(f"  segment {seg}: rate {st['rate_per_s']}/s fetched {st['fetched']} "
        f"errors {st['failed_requests']} missing {st['missing']}")
record["phase_c_main_span"] = {
    "span": [450_000_000, 450_000_000 + 100_000],
    "segments": segments, "total_fetched": total,
    "segments_completed": len(segments)}
record["elapsed_seconds"] = round(elapsed(), 1)
record["ceiling_seconds"] = CEILING_S
with open(RECORD, "w") as f:
    json.dump(record, f, indent=1)
log(f"PILOT_DONE total_fetched {total} elapsed {record['elapsed_seconds']}s")
print(json.dumps({"total_fetched": total, "workers": WORKERS, "batch": BATCH,
                  "resume_ok": resume["no_gap_no_overlap"]}))
