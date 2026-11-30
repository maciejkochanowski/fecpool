"""Pooled samples made on the computer from real egg counts of individual pigs.

Data: Fischer et al. 2024 (see validation/data/README.md), FLOTAC counts of
individual pigs by farm and age group, taken here as the true EPG of the
animals of a group. For every group with at least 15 animals and a threshold
that at least one animal reaches, pools are drawn from the animals without
replacement, the EPG of a pool is the mean of its animals, and a McMaster
count is simulated with the method profile. The share of plans that find eggs
is compared with the limit of fecpool for the same group size and the share
of animals at or above the threshold observed in the group.

The comparison shows (1) whether the limit holds for real distributions of
EPG and (2) how far real groups are above it. It does not test the mixing of
faeces: the EPG of a pool is computed, not measured.

    python validation/run_pig_data_validation.py     # writes validation/PIG_DATA_REPORT.md
"""

import csv
import math
import pathlib
import sys
from collections import defaultdict

import numpy as np
from mcmaster_epg import builtin_profile
from mcmaster_epg.profile import nominal_profile

from fecpool import plan_detection, pools_needed

HERE = pathlib.Path(__file__).parent
OUT = HERE / "PIG_DATA_REPORT.md"
REPS = 20000
SEED = 20261130
THRESHOLDS = (50, 200, 500)
POOL_SIZE = 5
MIN_ANIMALS = 15
CONF = 0.95


def profile(parasite):
    """Whole chamber (factor 15): validated profile for A. suum, nominal method otherwise."""
    if parasite == "Ascaris suum":
        return builtin_profile("whole_chamber", "ascaris_suum", "pig"), "validated"
    return nominal_profile(15), "nominal"


def corners(model):
    if not model.has_ranges:
        return [(model.recovery, model.k)]
    (r_lo, r_hi), (k_lo, k_hi) = model.ranges(0.95)
    return [(r, k) for r in (r_lo, r_hi) for k in (k_lo, k_hi)]


def simulated(rng, model, epg, pools, size):
    """Share of plans with at least one positive pool, at the least favourable parameter corner."""
    order = rng.permuted(np.tile(np.arange(len(epg)), (REPS, 1)), axis=1)[:, :pools * size]
    pool_epg = epg[order].reshape(REPS, pools, size).mean(axis=2)
    lowest = 1.0
    for r, k in corners(model):
        mean = r * pool_epg / model.factor
        lam = mean if math.isinf(k) else rng.gamma(k, np.maximum(mean, 1e-300) / k)
        lowest = min(lowest, float((rng.poisson(lam) > 0).any(axis=1).mean()))
    return lowest


def main():
    groups = defaultdict(list)
    with open(HERE / "data" / "pig_epg_fischer2024.csv", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            groups[(row["group"], row["parasite"])].append(float(row["epg"]))
    rng = np.random.default_rng(SEED)
    se4 = 4 * math.sqrt(0.25 / REPS)
    rows, failures = [], []
    for (group, parasite), values in sorted(groups.items()):
        epg = np.array(values)
        n = len(epg)
        if n < MIN_ANIMALS:
            continue
        model, kind = profile(parasite)
        for threshold in THRESHOLDS:
            n_carriers = int((epg >= threshold).sum())
            if n_carriers == 0:
                continue
            prevalence = n_carriers / n
            for pools in range(1, n // POOL_SIZE + 1):
                limit = plan_detection(model, pools, POOL_SIZE, prevalence, threshold, group_size=n)
                real = simulated(rng, model, epg, pools, POOL_SIZE)
                if real < limit - se4:
                    failures.append((group, parasite, threshold, pools, real, limit))
                if pools == 1:
                    one = (limit, real)
            planned = pools_needed(model, POOL_SIZE, prevalence, threshold, CONF, group_size=n)
            enough = next((m for m in range(1, n // POOL_SIZE + 1)
                           if simulated(rng, model, epg, m, POOL_SIZE) >= CONF), None)
            rows.append((group, parasite, kind, n, threshold, n_carriers, one[0], one[1], planned, enough))

    def cell(x):
        return "not reachable" if x is None else str(x)

    both = [(r[8], r[9]) for r in rows if r[8] is not None and r[9] is not None]
    extra = [p - e for p, e in both]
    lines = ["# Pooled samples made from real egg counts of pigs", "",
             "Data: Fischer et al. 2024, Porcine Health Manag 10:33 (individual FLOTAC counts, CC BY 4.0).",
             f"Pools of {POOL_SIZE} animals drawn without replacement; whole chamber (factor 15); "
             f"{REPS} simulated plans per entry; seed {SEED}.",
             "The limit is computed from the group size and the number of animals at or above the threshold only.", "",
             "| Group | Parasite | Profile | Animals | Threshold (EPG) | Animals at or above | One pool: limit | One pool: real EPG | "
             f"Pools for {CONF:g}: by the limit | Pools for {CONF:g}: real EPG |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {g} | {p} | {kind} | {n} | {t} | {c} | {lim:.3f} | {real:.3f} | {cell(pl)} | {cell(en)} |"
              for g, p, kind, n, t, c, lim, real, pl, en in rows]
    ratios = sorted(r[7] / r[6] for r in rows)
    lines += ["", f"Entries: {len(rows)} (group x parasite x threshold). Plans compared: every number of pools "
              "that the group allows.",
              f"Plans below the limit by more than four standard errors ({se4:.4f}): {len(failures)}.",
              f"One pool, real EPG relative to the limit: median {np.median(ratios):.2f}, "
              f"range {ratios[0]:.2f} to {ratios[-1]:.2f}.",
              f"Entries where both numbers of pools exist: {len(both)}; the limit asks for "
              f"{np.median(extra):.0f} more pools in the median (range {min(extra)} to {max(extra)}).",
              "Result: " + ("PASS" if not failures else "FAIL")]
    lines += [f"- {f}" for f in failures]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
