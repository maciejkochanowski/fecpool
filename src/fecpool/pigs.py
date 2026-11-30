"""Which age group to sample for which parasite on a pig farm.

Source: Kochanowski M, Karamon J, Dabrowska J, Dors A, Czyzewska-Dors E,
Cencek T. Occurrence of intestinal parasites in pigs in Poland - the influence
of factors related to the production system. J Vet Res 2017;61(4):459-466.
https://doi.org/10.1515/jvetres-2017-0053 (70 farms, 1,119 samples; values of
the Results section).
"""

from mcmaster_epg import builtin_profile
from mcmaster_epg.factors import raynaud_factor
from mcmaster_epg.profile import nominal_profile

from .core import pools_needed

AGE_GROUPS = ("suckling piglets", "weaners", "fatteners", "sows")

#: number of samples examined in each age group (litters for suckling piglets:
#: faeces of three to five piglets per litter were pooled)
SAMPLES = (367, 170, 215, 367)

#: per parasite: percentage of positive samples and mean count of the positive
#: samples (eggs or oocysts per gram) in each age group; None = not detected
PARASITES = {
    "coccidia": {"positive_pct": (14.2, 3.5, 3.7, 6.0), "mean_count": (9378.6, 153.3, 723.8, 4398.0)},
    "Oesophagostomum spp.": {"positive_pct": (13.1, 12.9, 18.1, 51.8), "mean_count": (1424.5, 147.0, 266.9, 957.7)},
    "Ascaris suum": {"positive_pct": (0.5, 1.2, 6.5, 3.8), "mean_count": (113.6, 233.3, 1411.0, 550.5)},
    "Trichuris suis": {"positive_pct": (0.5, 1.2, 1.4, 3.0), "mean_count": (52.5, 32.5, 53.3, 219.7)},
    "Strongyloides spp.": {"positive_pct": (3.3, 1.8, 0.0, 2.5), "mean_count": (867.9, 500.0, None, 2418.6)},
}

#: eggs of these parasites in suckling piglets were attributed in the article to
#: passage of ingested eggs, because the piglets were younger than the prepatent period
PASSAGE_IN_PIGLETS = ("Oesophagostomum spp.", "Ascaris suum", "Trichuris suis")


def target_group(parasite):
    """Age group with the highest percentage of positive samples in the article."""
    pct = PARASITES[parasite]["positive_pct"]
    return AGE_GROUPS[pct.index(max(pct))]


def parasite_profile(parasite, variant=None, multiplier=None):
    """Method profile for a parasite in pig faeces and whether it is validated.

    A validated profile exists only for Ascaris suum eggs read with one of
    Raynaud's variants (Kochanowski et al. 2013); otherwise the nominal method.
    """
    if parasite == "Ascaris suum" and variant is not None:
        return builtin_profile(variant, "ascaris_suum", "pig", strict=True), True
    if variant is not None:
        return nominal_profile(raynaud_factor(variant), variant=variant), False
    return nominal_profile(multiplier), False


def farm_sheet(prevalence, threshold, pool_size, variant=None, multiplier=None, conf=0.95):
    """Sampling sheet of a farm: pools needed per parasite and per age group.

    One pooled sample is read for all parasites, so an age group needs the
    largest number of pools among the parasites looked for in it.
    """
    if (variant is None) == (multiplier is None):
        raise ValueError("give either the variant or the multiplication factor")
    rows = []
    for parasite in PARASITES:
        model, validated = parasite_profile(parasite, variant, multiplier)
        rows.append({"parasite": parasite, "age_group": target_group(parasite),
                     "validated_profile": validated,
                     "pools": pools_needed(model, pool_size, prevalence, threshold, conf)})
    groups = []
    for group in AGE_GROUPS:
        mine = [r for r in rows if r["age_group"] == group]
        if not mine:
            continue
        needed = None if any(r["pools"] is None for r in mine) else max(r["pools"] for r in mine)
        groups.append({"age_group": group, "parasites": [r["parasite"] for r in mine], "pools": needed,
                       "animals": None if needed is None else needed * pool_size})
    return {"parasites": rows, "age_groups": groups}
