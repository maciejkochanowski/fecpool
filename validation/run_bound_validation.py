"""Does the detection limit of fecpool hold, and how close is it to the least favourable group?

For every cell (method, pool size, prevalence, threshold) pooled samples are
simulated for several distributions of EPG among animals, each with at least
the stated share of animals at or above the threshold. The count of a pool
follows the count model of the method profile at the mean EPG of its animals.
Pass: the simulated share of positive pools is not below the limit by more
than 4 standard errors in any cell, at any corner of the 95% parameter ranges.

    python validation/run_bound_validation.py        # writes validation/BOUND_REPORT.md
"""

import itertools
import math
import pathlib
import sys

import numpy as np
from mcmaster_epg import builtin_profile
from mcmaster_epg.profile import nominal_profile
from scipy.special import gammaincinv

from fecpool import plan_detection, pool_detection

REPS = 40000
SEED = 20261130
OUT = pathlib.Path(__file__).with_name("BOUND_REPORT.md")

METHODS = {f"A. suum, pig faeces, {v}": builtin_profile(v, "ascaris_suum", "pig")
           for v in ("one_grid", "two_grids", "whole_chamber", "flotation_slide")}
METHODS["nominal, factor 50"] = nominal_profile(50)
METHODS["nominal, factor 15"] = nominal_profile(15)
POOL_SIZES = (3, 10, 20)
PREVALENCES = (0.05, 0.1, 0.3)
THRESHOLDS = (50, 200, 1000)


def distributions(rng, prevalence, threshold):
    """EPG generators; every one has P(EPG >= threshold) >= prevalence."""
    infected = min(1.0, 3 * prevalence)
    scale = threshold / gammaincinv(0.5, 1 - prevalence / infected)   # P(gamma >= threshold) = prevalence / infected
    return {
        "least favourable (share at the threshold, others 0)":
            lambda s: np.where(rng.random(s) < prevalence, threshold, 0.0),
        "share above the threshold, others 0":
            lambda s: np.where(rng.random(s) < prevalence, threshold * (1 + rng.exponential(2, s)), 0.0),
        "share at the threshold, others just below":
            lambda s: np.where(rng.random(s) < prevalence, threshold, 0.9 * threshold),
        "zero-inflated gamma (shape 0.5)":
            lambda s: np.where(rng.random(s) < infected, rng.gamma(0.5, scale, s), 0.0),
    }


def corners(model):
    if not model.has_ranges:
        return [(model.recovery, model.k)]
    (r_lo, r_hi), (k_lo, k_hi) = model.ranges(0.95)
    return [(r, k) for r in (r_lo, r_hi) for k in (k_lo, k_hi)]


def positive_share(rng, model, pool_epg, recovery, k):
    mean = recovery * pool_epg / model.factor
    lam = mean if math.isinf(k) else rng.gamma(k, np.maximum(mean, 1e-300) / k)
    return float((rng.poisson(lam) > 0).mean())


def main():
    rng = np.random.default_rng(SEED)
    se4 = 4 * math.sqrt(0.25 / REPS)
    worst = {}            # distribution -> smallest (simulated - limit)
    tight = 0.0           # largest |simulated - limit| for the least favourable group at its worst corner
    failures, cells = [], 0
    for (name, model), size, prevalence, threshold in itertools.product(
            METHODS.items(), POOL_SIZES, PREVALENCES, THRESHOLDS):
        cells += 1
        limit = pool_detection(model, size, prevalence, threshold)
        for label, draw in distributions(rng, prevalence, threshold).items():
            pool_epg = draw((REPS, size)).mean(axis=1)
            lowest = min(positive_share(rng, model, pool_epg, r, k) for r, k in corners(model))
            worst[label] = min(worst.get(label, 1.0), lowest - limit)
            if lowest < limit - se4:
                failures.append((name, size, prevalence, threshold, label, lowest, limit))
            if label.startswith("least"):
                tight = max(tight, abs(lowest - limit))

    # small groups: pools drawn without replacement from a group with a fixed number of carriers
    group_rows = []
    model = METHODS["A. suum, pig faeces, whole_chamber"]
    for group, n_carriers, size, pools in ((30, 3, 5, 4), (20, 2, 10, 2), (60, 6, 5, 8), (12, 2, 3, 4)):
        threshold = 200
        epg = np.zeros(group)
        epg[:n_carriers] = threshold
        order = rng.permuted(np.tile(np.arange(group), (REPS, 1)), axis=1)[:, :pools * size]
        pool_epg = epg[order].reshape(REPS, pools, size).mean(axis=2)
        lowest = 1.0
        for r, k in corners(model):
            mean = r * pool_epg / model.factor
            lam = mean if math.isinf(k) else rng.gamma(k, np.maximum(mean, 1e-300) / k)
            lowest = min(lowest, float((rng.poisson(lam) > 0).any(axis=1).mean()))
        limit = plan_detection(model, pools, size, n_carriers / group, threshold, group_size=group)
        group_rows.append((group, n_carriers, size, pools, limit, lowest))
        if lowest < limit - se4:
            failures.append(("group", group, n_carriers, size, pools, lowest, limit))

    lines = ["# Validation of the detection limit", "",
             f"{cells} cells: {len(METHODS)} methods x pool sizes {POOL_SIZES} x prevalences {PREVALENCES} x "
             f"thresholds {THRESHOLDS} EPG; {REPS} simulated pools per cell and distribution; seed {SEED}.",
             f"Four standard errors of a simulated share: {se4:.4f}.", "",
             "| Distribution of EPG among animals | Smallest (simulated - limit) over all cells |", "|---|---|"]
    lines += [f"| {label} | {value:+.4f} |" for label, value in worst.items()]
    lines += ["", f"Least favourable group: largest difference between simulation and limit {tight:.4f} "
              "(the limit is reached, so it cannot be raised without an assumption on the distribution).", "",
              "Small groups (A. suum, pig faeces, whole chamber; carriers at 200 EPG, others 0):", "",
              "| Group | Carriers | Pool size | Pools | Limit | Simulated |", "|---|---|---|---|---|---|"]
    lines += [f"| {g} | {c} | {s} | {p} | {lim:.4f} | {sim:.4f} |" for g, c, s, p, lim, sim in group_rows]
    lines += ["", f"Cells below the limit by more than four standard errors: {len(failures)}.",
              "Result: " + ("PASS" if not failures else "FAIL")]
    lines += [f"- {f}" for f in failures]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
