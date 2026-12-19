"""Run from repository root. The first four rows are calibration only."""
from pathlib import Path
from statistics import median
from time import perf_counter
from policyguard.hybrid import predictor, verify
from policyguard import verify_claim

start = perf_counter()
model = predictor()
print("Load seconds", perf_counter() - start)
model("Water freezes.", "Water freezes.")
times = []


def timed(a, b):
    start = perf_counter()
    result = model(a, b)
    times.append(1000 * (perf_counter() - start))
    return result


rows = []
for line in Path("evaluation.txt").read_text().splitlines():
    if not line:
        continue
    name, expected, reference, claim = line.split("|")
    results = [verify_claim(claim, reference), verify(reference, claim, timed, False),
               verify(reference, claim, timed)]
    values = [r.verdict[0] for r in results]
    print(name, expected, *values, results[-1].explanation)
    if not name.startswith("dev"):
        rows.append((name, expected, values))

for i, engine in enumerate(["baseline", "NLI", "hybrid"]):
    misses = [(n, e, v[i]) for n, e, v in rows if e != v[i]]
    print(engine, "correct", len(rows)-len(misses), "false S/U",
          sum(p == "S" for _, _, p in misses), sum(p == "U" for _, _, p in misses),
          "partial correct", sum(e == v[i] == "P" for _, e, v in rows), misses)
print("Warm calls, median and p95 ms", len(times), median(times), sorted(times)[int(.95*len(times))])
