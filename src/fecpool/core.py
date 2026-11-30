"""Finding parasite eggs in pooled (composite) faecal samples.

A pooled sample is made of equal amounts of faeces from `pool_size` different
animals, mixed, and counted once. The design question is the one of a survey
for freedom from infection: if at least a share `prevalence` of the animals of
a group excretes at least `threshold` eggs per gram (EPG), how likely is it
that eggs are found?

No distribution of EPG among the animals is assumed. A pool that holds j such
animals has a true EPG of at least j * threshold / pool_size, whatever the
other animals excrete, and the probability of counting at least one egg rises
with the true EPG. The least favourable group is therefore the one in which
exactly that share of animals excretes exactly `threshold` and the others
nothing; every probability below is computed for it and is a lower limit for
any other group that meets the condition.

The counting method is a `mcmaster_epg.MethodProfile` (factor, recovery of
eggs, dispersion between samples). When the profile carries the uncertainty of
recovery and dispersion, the least favourable end of their 95% ranges is used.
"""

import math

from scipy.optimize import brentq
from scipy.stats import binom, hypergeom

#: level of the parameter ranges of a profile at which detection is taken
RANGE_LEVEL = 0.95


def detection(model, epg):
    """Probability that at least one egg is counted in a sample of true EPG `epg`
    (lowest value over the 95% ranges of recovery and dispersion, if known)."""
    if epg <= 0:
        return 0.0
    if model.has_ranges:
        return model.tail_range(1, epg, RANGE_LEVEL)[0]
    return model.tail(1, epg)


def _check(pool_size, prevalence, threshold, group_size, pools=1):
    if pool_size < 1 or pools < 1:
        raise ValueError("the number of pools and of animals in a pool must be at least 1")
    if not 0 <= prevalence <= 1:
        raise ValueError("prevalence must be between 0 and 1")
    if not threshold > 0:
        raise ValueError("the EPG threshold must be positive")
    if group_size is not None and pools * pool_size > group_size:
        raise ValueError(f"{pools} pools of {pool_size} need {pools * pool_size} animals, "
                         f"the group has {group_size}")


def carriers(prevalence, group_size):
    """Smallest number of animals that makes up the share `prevalence` of the group."""
    return math.ceil(prevalence * group_size - 1e-9)


def _miss(model, pool_size, threshold):
    """P(no egg counted) for a pool with j = 0..pool_size animals at the threshold."""
    return [1 - detection(model, j * threshold / pool_size) for j in range(pool_size + 1)]


def pool_detection(model, pool_size, prevalence, threshold, group_size=None):
    """Probability that one pool is positive.

    The number of animals at or above the threshold in the pool is binomial,
    or hypergeometric when the size of the group is given.
    """
    _check(pool_size, prevalence, threshold, group_size)
    miss = _miss(model, pool_size, threshold)
    if group_size is None:
        dist = binom(pool_size, prevalence)
    else:
        dist = hypergeom(group_size, carriers(prevalence, group_size), pool_size)
    return float(sum(dist.pmf(j) * (1 - miss[j]) for j in range(1, pool_size + 1)))


def _all_negative(model, pools, pool_size, threshold, group_size, n_carriers):
    """P(every pool negative) when the pools are drawn without replacement from a
    group of `group_size` animals of which `n_carriers` are at the threshold."""
    miss = _miss(model, pool_size, threshold)
    state = {n_carriers: 1.0}
    for done in range(pools):
        left = group_size - done * pool_size
        nxt = {}
        for c, weight in state.items():
            dist = hypergeom(left, c, pool_size)
            for j in range(min(c, pool_size) + 1):
                p = dist.pmf(j)
                if p > 0:
                    nxt[c - j] = nxt.get(c - j, 0.0) + weight * p * miss[j]
        state = nxt
    return float(sum(state.values()))


def plan_detection(model, pools, pool_size, prevalence, threshold, group_size=None):
    """Probability that at least one of `pools` pooled samples is positive.

    Pools hold different animals. Without `group_size` the group is taken as
    large; with it the pools are drawn from the group without replacement.
    """
    _check(pool_size, prevalence, threshold, group_size, pools)
    if group_size is None:
        p = pool_detection(model, pool_size, prevalence, threshold)
        return 1 - (1 - p) ** pools
    return 1 - _all_negative(model, pools, pool_size, threshold, group_size,
                             carriers(prevalence, group_size))


def pools_needed(model, pool_size, prevalence, threshold, conf=0.95, group_size=None):
    """Smallest number of pools that finds eggs with probability `conf`.

    None when no number of pools reaches it: nothing can be detected at this
    threshold, or the whole group is used up first.
    """
    _check(pool_size, prevalence, threshold, group_size)
    if not 0 < conf < 1:
        raise ValueError("conf must be between 0 and 1")
    if group_size is None:
        p = pool_detection(model, pool_size, prevalence, threshold)
        if p <= 0:
            return None
        if p >= 1:
            return 1
        return max(1, math.ceil(math.log(1 - conf) / math.log1p(-p) - 1e-12))
    for pools in range(1, group_size // pool_size + 1):
        if plan_detection(model, pools, pool_size, prevalence, threshold, group_size) >= conf:
            return pools
    return None


def ceiling(model, prevalence, threshold):
    """Detection by one pool of very many animals: its EPG tends to prevalence x threshold,
    so mixing in more animals cannot raise the detection of a single pool above this."""
    return detection(model, prevalence * threshold)


def excluded_prevalence(model, pools, pool_size, threshold, conf=0.95, group_size=None):
    """Upper confidence limit of the share of animals with EPG >= threshold when
    every one of `pools` pooled samples was negative.

    Returns the share; a larger share would have given a positive pool with
    probability above `conf`. None when even a group in which every animal is
    at the threshold would often be missed, so the negative result excludes
    nothing.
    """
    _check(pool_size, 0.0, threshold, group_size, pools)
    if not 0 < conf < 1:
        raise ValueError("conf must be between 0 and 1")
    alpha = 1 - conf
    if group_size is not None:
        for c in range(1, group_size + 1):
            if _all_negative(model, pools, pool_size, threshold, group_size, c) < alpha:
                return (c - 1) / group_size
        return None

    def gap(prevalence):
        return (1 - pool_detection(model, pool_size, prevalence, threshold)) ** pools - alpha

    if gap(1.0) >= 0:
        return None
    return float(brentq(gap, 0.0, 1.0, xtol=1e-10))


def compare_pool_sizes(model, pool_sizes, prevalence, threshold, conf=0.95, group_size=None):
    """One row per pool size: detection of one pool, pools needed, animals sampled and counts."""
    rows = []
    for size in pool_sizes:
        if group_size is not None and size > group_size:
            continue
        needed = pools_needed(model, size, prevalence, threshold, conf, group_size)
        rows.append({
            "pool_size": size,
            "pool_detection": pool_detection(model, size, prevalence, threshold, group_size),
            "pools": needed,
            "animals": None if needed is None else needed * size,
            "detection": None if needed is None else
            plan_detection(model, needed, size, prevalence, threshold, group_size),
        })
    return rows
