"""The counting method as a mcmaster-epg method profile."""

import math

from mcmaster_epg import builtin_profile, load_profile, manual_profile
from mcmaster_epg.factors import VARIANTS, raynaud_factor
from mcmaster_epg.profile import nominal_profile

SPECIES = ("ascaris_suum", "trichuris", "toxocara_canis")


def method_profile(variant=None, multiplier=None, species=None, matrix="pig", profile=None,
                   recovery=None, k=None, recovery_ci=None, k_ci=None):
    """Method profile from the same choices as the mcmaster-epg command line.

    The factor comes from `variant` (Raynaud's modification) or `multiplier`;
    egg loss and dispersion from a profile file, a built-in validated
    combination (`species` with `variant`) or values entered by hand. Without
    any of these the nominal method is returned: no egg loss, Poisson counts.
    """
    manual = any(v is not None for v in (recovery, k, recovery_ci, k_ci))
    if sum((profile is not None, species is not None, manual)) > 1:
        raise ValueError("give only one of a profile file, a built-in species or recovery and k")
    if variant is not None and multiplier is not None:
        raise ValueError("give either the variant or the multiplication factor")
    if profile is not None:
        if variant is not None or multiplier is not None:
            raise ValueError("a profile file holds its own factor; leave out the variant and the factor")
        return load_profile(profile)
    if variant is None and multiplier is None:
        raise ValueError("give the variant, the multiplication factor or a profile file")
    if species is not None:
        if variant is None:
            raise ValueError("a built-in species needs a variant")
        return builtin_profile(variant, species, matrix, strict=True)
    factor = raynaud_factor(variant) if variant is not None else multiplier
    if manual:
        return manual_profile(factor, 1.0 if recovery is None else recovery,
                              math.inf if k is None else k,
                              tuple(recovery_ci) if recovery_ci else None,
                              tuple(k_ci) if k_ci else None)
    return nominal_profile(factor, variant=variant)


def describe(model):
    """One line on the method, saying whether egg loss is accounted for."""
    k = "Poisson counts" if math.isinf(model.k) else f"dispersion k {model.k:.3g}"
    text = f"factor {model.factor:g}, recovery {model.recovery:.3g}, {k}"
    if model.source == "nominal":
        return text + " (nominal method: no egg loss assumed, detection is overstated)"
    if model.has_ranges:
        return text + " (least favourable end of the 95% ranges of recovery and dispersion used)"
    return text + " (entered values taken as known)"
