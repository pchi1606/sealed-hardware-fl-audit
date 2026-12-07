# AD13-6 reconciliation, computed from the fresh census's per-entry
# records (census-out/entries/*.jsonl), never from tallies alone.
# Run 2026-12-05 by the parent side after archive extraction.
# Filed-population arm: per key, count fresh records with
# integrated_time <= 2026-11-04T23:59:59Z and compare with the filed
# census's counts_by_key_prefix; entries after the cutoff are new
# population, reported separately. Internal arm: stage-1 list lengths
# vs stage-2 records written per key; served_at_census.json tallies
# vs stage-2 outcome tallies.
import json
import os
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "census-out")
FILED = os.path.join(HERE, "..", "..", "..",
                     "reproduction-package", "data", "census_2026-11-04.json")

CUTOFF = int(datetime(2026, 11, 4, 23, 59, 59, tzinfo=timezone.utc).timestamp())

filed = json.load(open(FILED))
filed_counts = filed["counts_by_key_prefix"]
filed_total = filed["total_entries"]
summary = json.load(open(os.path.join(OUT, "fresh_census_summary.json")))
fresh_counts = summary["counts_by_key_prefix"]

per_key = {}
for prefix in sorted(fresh_counts):
    path = os.path.join(OUT, "entries", prefix + ".jsonl")
    rec = {"records": 0, "served": 0, "not_served": 0, "indeterminate": 0,
           "same_window": 0, "after_cutoff": 0, "null_it": 0,
           "key_prefix_mismatch": 0}
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                e = json.loads(line)
                rec["records"] += 1
                rec[e["outcome"]] = rec.get(e["outcome"], 0) + 1
                if e.get("key_prefix") != prefix:
                    rec["key_prefix_mismatch"] += 1
                it = e.get("integrated_time")
                if it is None:
                    rec["null_it"] += 1
                elif it <= CUTOFF:
                    rec["same_window"] += 1
                else:
                    rec["after_cutoff"] += 1
    lst = json.load(open(os.path.join(OUT, "census-lists", prefix + ".json")))
    rec["stage1_list_len"] = len(lst)
    rec["fresh_stage1_count"] = fresh_counts[prefix]
    rec["filed_count"] = filed_counts[prefix]
    rec["same_window_minus_filed"] = rec["same_window"] - filed_counts[prefix]
    rec["fresh_minus_filed"] = fresh_counts[prefix] - filed_counts[prefix]
    per_key[prefix] = rec

served_doc = json.load(open(os.path.join(OUT, "served_at_census.json")))
served_items = served_doc.get("served", [])
listed_items = served_doc.get("listed_only", [])
served_with_log_index = sum(1 for i in served_items if i.get("log_index") is not None)
served_dates = sorted({i.get("retrieved_date") for i in served_items})
listed_null_it = sum(1 for i in listed_items if i.get("integrated_time") is None)

tot = {k: sum(r[k] for r in per_key.values()) for k in
       ("records", "served", "not_served", "indeterminate", "same_window",
        "after_cutoff", "null_it", "stage1_list_len", "filed_count",
        "same_window_minus_filed", "fresh_minus_filed")}

result = {
    "cutoff_epoch": CUTOFF,
    "cutoff_utc": "2026-11-04T23:59:59Z",
    "filed_total": filed_total,
    "fresh_total": summary["total_entries"],
    "per_key": per_key,
    "totals": tot,
    "served_at_census": {
        "served_items": len(served_items),
        "listed_only_items": len(listed_items),
        "served_with_log_index": served_with_log_index,
        "retrieved_dates": served_dates,
        "listed_only_null_integrated_time": listed_null_it,
    },
    "internal_ok": (
        all(r["stage1_list_len"] == r["records"] == r["fresh_stage1_count"]
            for r in per_key.values())
        and len(served_items) == tot["served"]
        and len(listed_items) == tot["not_served"]),
}
print(json.dumps(result, indent=1, sort_keys=True))
with open(os.path.join(HERE, "reconciliation-computed.json"), "w") as f:
    json.dump(result, f, indent=1, sort_keys=True)
