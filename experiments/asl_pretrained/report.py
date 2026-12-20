"""Summarise results/attempts.csv: accuracy only from labelled guided attempts. Model confidence is never used as accuracy."""
import csv, collections, pathlib
rows = [r for r in csv.DictReader((pathlib.Path(__file__).parent / "results" / "attempts.csv").open(encoding="utf-8")) if r["expected"]]
if not rows:
    raise SystemExit("No labelled guided attempts yet. Run: asl_app.py guided")
n = len(rows); acc = [r for r in rows if r["accepted"] == "1"]
print(f"labelled attempts: {n}")
print(f"accepted (score >= threshold): {len(acc)} ({100*len(acc)/n:.0f}% coverage); rejected: {n-len(acc)} ({100*(n-len(acc))/n:.0f}%)")
print(f"correct top-1 among ALL attempts: {sum(r['top1']==r['expected'] for r in rows)}/{n}")
print(f"correct AND accepted: {sum(r['correct']=='1' for r in rows)}/{n}; wrong but accepted: {sum(r['accepted']=='1' and r['top1']!=r['expected'] for r in rows)}")
print(f"expected word in top 3: {sum(r['top3_hit']=='1' for r in rows)}/{n}")
by = collections.defaultdict(lambda: [0, 0])
for r in rows: by[r["expected"]][0] += r["top1"] == r["expected"]; by[r["expected"]][1] += 1
for w, (a, b) in sorted(by.items()): print(f"  {w:10s} {a}/{b}")
