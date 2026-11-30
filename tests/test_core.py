import itertools
import math

import numpy as np
import pytest
from mcmaster_epg import builtin_profile
from mcmaster_epg.herd import animals_needed
from mcmaster_epg.profile import nominal_profile

from fecpool import (ceiling, detection, excluded_prevalence, plan_detection, pool_detection,
                     pools_needed)
from fecpool.core import _all_negative

PIG = builtin_profile("whole_chamber", "ascaris_suum", "pig")
GRIDS = builtin_profile("two_grids", "ascaris_suum", "pig")
NOMINAL = nominal_profile(50)


def test_detection_uses_least_favourable_end_of_ranges():
    assert detection(PIG, 0) == 0
    assert detection(PIG, 100) == PIG.tail_range(1, 100, 0.95)[0] <= PIG.tail(1, 100)
    assert detection(NOMINAL, 100) == pytest.approx(1 - math.exp(-2))


@pytest.mark.parametrize("model", [PIG, GRIDS, NOMINAL])
def test_single_animals_agree_with_mcmaster_epg(model):
    assert pool_detection(model, 1, 0.1, 200) == pytest.approx(0.1 * detection(model, 200))
    for prevalence, threshold in ((0.1, 200), (0.05, 50), (0.3, 1000)):
        assert pools_needed(model, 1, prevalence, threshold) == animals_needed(prevalence, threshold, model)[0]


def test_detection_rises_with_prevalence_and_threshold():
    values = [pool_detection(PIG, 5, p, 200) for p in (0.02, 0.1, 0.3, 0.9)]
    assert values == sorted(values)
    values = [pool_detection(PIG, 5, 0.1, t) for t in (20, 100, 500, 5000)]
    assert values == sorted(values)


def test_large_pools_tend_to_the_ceiling():
    top = ceiling(NOMINAL, 0.1, 200)
    assert top == pytest.approx(1 - math.exp(-0.4))
    assert pool_detection(NOMINAL, 5000, 0.1, 200) == pytest.approx(top, abs=2e-3)


def test_finite_group_is_exact_by_enumeration():
    group, n_carriers, pool_size, pools, threshold = 6, 2, 2, 3, 150
    miss = [1 - detection(NOMINAL, j * threshold / pool_size) for j in range(pool_size + 1)]
    total = 0.0
    orders = list(itertools.permutations(range(group)))
    for order in orders:
        p = 1.0
        for start in range(0, pools * pool_size, pool_size):
            p *= miss[sum(a < n_carriers for a in order[start:start + pool_size])]
        total += p
    assert _all_negative(NOMINAL, pools, pool_size, threshold, group, n_carriers) == pytest.approx(total / len(orders))


def test_large_group_equals_no_group():
    assert plan_detection(PIG, 4, 5, 0.1, 200, group_size=100000) == pytest.approx(
        plan_detection(PIG, 4, 5, 0.1, 200), abs=2e-4)


def test_small_group_carriers_are_rounded_up():
    # 10% of 15 animals is at least 2 animals
    assert pool_detection(PIG, 15, 0.1, 300, group_size=15) == pytest.approx(detection(PIG, 2 * 300 / 15))


def _simulate(model, draw, pool_size, reps, rng):
    (r_lo, r_hi), (k_lo, k_hi) = model.ranges(0.95)
    worst = 1.0
    for recovery in (r_lo, r_hi):
        for k in (k_lo, k_hi):
            mean = recovery * draw((reps, pool_size)).mean(axis=1) / model.factor
            lam = mean if math.isinf(k) else rng.gamma(k, mean / k)
            worst = min(worst, float((rng.poisson(lam) > 0).mean()))
    return worst


@pytest.mark.parametrize("model", [PIG, GRIDS])
def test_bound_holds_for_other_distributions_and_is_tight(model):
    rng = np.random.default_rng(11)
    prevalence, threshold, pool_size, reps = 0.1, 200, 10, 200000
    bound = pool_detection(model, pool_size, prevalence, threshold)
    error = 4 * math.sqrt(0.25 / reps)
    least = lambda s: np.where(rng.random(s) < prevalence, threshold, 0.0)
    assert _simulate(model, least, pool_size, reps, rng) == pytest.approx(bound, abs=error)
    others = [
        lambda s: np.where(rng.random(s) < prevalence, threshold * (1 + rng.exponential(2, s)), 0.0),
        lambda s: np.where(rng.random(s) < prevalence, threshold, 0.9 * threshold),
        lambda s: np.where(rng.random(s) < 0.4, rng.gamma(0.5, 1200, s), 0.0),
    ]
    for draw in others:
        assert (draw((reps,)) >= threshold).mean() >= prevalence - 0.005
        assert _simulate(model, draw, pool_size, reps, rng) >= bound - error


def test_excluded_prevalence_inverts_the_plan():
    limit = excluded_prevalence(PIG, 6, 5, 200)
    assert plan_detection(PIG, 6, 5, limit, 200) == pytest.approx(0.95, abs=1e-6)
    assert excluded_prevalence(PIG, 12, 5, 200) < limit
    assert excluded_prevalence(NOMINAL, 2, 5, 5) is None


def test_excluded_prevalence_in_a_small_group():
    limit = excluded_prevalence(PIG, 4, 5, 200, group_size=30)
    c = round(limit * 30)
    assert _all_negative(PIG, 4, 5, 200, 30, c) >= 0.05 > _all_negative(PIG, 4, 5, 200, 30, c + 1)


def test_pools_needed_reach_the_probability():
    for size in (1, 3, 5, 10, 20):
        pools = pools_needed(GRIDS, size, 0.1, 200)
        assert plan_detection(GRIDS, pools, size, 0.1, 200) >= 0.95
        if pools > 1:
            assert plan_detection(GRIDS, pools - 1, size, 0.1, 200) < 0.95
    assert pools_needed(PIG, 10, 0.1, 200, group_size=30) is None
    assert pools_needed(PIG, 5, 0.1, 200, group_size=30) == 5


def test_wrong_input():
    with pytest.raises(ValueError):
        pool_detection(PIG, 0, 0.1, 200)
    with pytest.raises(ValueError):
        pool_detection(PIG, 5, 1.2, 200)
    with pytest.raises(ValueError):
        plan_detection(PIG, 7, 5, 0.1, 200, group_size=30)
