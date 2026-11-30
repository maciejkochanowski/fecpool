"""Command line: fecpool plan | check | negative | farm."""

import argparse
import json
import sys

from . import __version__
from .core import (ceiling, compare_pool_sizes, excluded_prevalence, plan_detection)
from .method import SPECIES, VARIANTS, describe, method_profile
from .pigs import AGE_GROUPS, PARASITES, PASSAGE_IN_PIGLETS, SAMPLES, farm_sheet, target_group


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def _table(rows):
    widths = [max(len(row[c]) for row in rows) for c in range(len(rows[0]))]
    return ["  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip() for row in rows]


def _pct(x):
    return f"{100 * x:.3g}%"


def _condition(args):
    return f"at least {_pct(args.prevalence)} of the animals excrete {args.threshold:g} EPG or more"


def _add_method(p, per_parasite=False):
    g = p.add_argument_group("counting method")
    g.add_argument("--variant", choices=VARIANTS,
                   help="Raynaud's modification: one_grid, two_grids, whole_chamber, flotation_slide (factors 100, 50, 15, 7)")
    g.add_argument("--multiplier", type=float, help="multiplication factor of one count, for any other method")
    if per_parasite:
        return
    g.add_argument("--species", choices=SPECIES, help="built-in validated egg type (with --variant)")
    g.add_argument("--matrix", choices=("pig", "dog"), default="pig", help="faeces of the built-in profile (default pig)")
    g.add_argument("--profile", help="method profile (JSON) written by mcmaster-epg calibrate or profile")
    g.add_argument("--recovery", type=float, help="share of eggs recovered, entered by hand")
    g.add_argument("--recovery-ci", type=float, nargs=2, metavar=("LOW", "HIGH"), help="its 95%% interval")
    g.add_argument("--k", type=float, help="dispersion of counts between samples, entered by hand")
    g.add_argument("--k-ci", type=float, nargs=2, metavar=("LOW", "HIGH"), help="its 95%% interval")


def _add_design(p, prevalence=True):
    if prevalence:
        p.add_argument("--prevalence", type=float, required=True,
                       help="share of animals to be found, between 0 and 1 (for example 0.1)")
    p.add_argument("--threshold", type=float, required=True, help="EPG that these animals excrete at least")
    p.add_argument("--conf", type=float, default=0.95, help="probability or confidence level (default 0.95)")
    p.add_argument("--json", action="store_true", help="print the result as JSON")


def _model(args):
    return method_profile(args.variant, args.multiplier, args.species, args.matrix, args.profile,
                          args.recovery, args.k, args.recovery_ci, args.k_ci)


def _plan(args):
    model = _model(args)
    rows = compare_pool_sizes(model, args.pool_size, args.prevalence, args.threshold, args.conf, args.group_size)
    top = ceiling(model, args.prevalence, args.threshold)
    result = {"command": "plan", "method": describe(model), "prevalence": args.prevalence,
              "threshold": args.threshold, "conf": args.conf, "group_size": args.group_size,
              "rows": rows, "ceiling": top, "ceiling_epg": args.prevalence * args.threshold}
    lines = ["Method: " + describe(model),
             f"Aim: eggs found with probability {args.conf:g} if {_condition(args)}"]
    if args.group_size:
        lines.append(f"Group of {args.group_size} animals, pools drawn without replacement")
    table = [["Animals per pool", "One pool positive", "Pools needed", "Animals sampled", "Probability reached"]]
    for r in rows:
        none = r["pools"] is None
        table.append([str(r["pool_size"]), f"{r['pool_detection']:.3f}", "not reachable" if none else str(r["pools"]),
                      "-" if none else str(r["animals"]), "-" if none else f"{r['detection']:.3f}"])
    lines += _table(table)
    lines.append(f"One pool of very many animals is positive with probability {top:.3f} at most: "
                 f"its EPG tends to {args.prevalence * args.threshold:g}")
    return result, lines


def _check(args):
    model = _model(args)
    p = plan_detection(model, args.pools, args.pool_size, args.prevalence, args.threshold, args.group_size)
    result = {"command": "check", "method": describe(model), "pools": args.pools, "pool_size": args.pool_size,
              "prevalence": args.prevalence, "threshold": args.threshold, "group_size": args.group_size,
              "detection": p}
    lines = ["Method: " + describe(model),
             f"{args.pools} pools of {args.pool_size}: eggs found with probability at least {p:.3f} if {_condition(args)}"]
    return result, lines


def _negative(args):
    model = _model(args)
    limit = excluded_prevalence(model, args.pools, args.pool_size, args.threshold, args.conf, args.group_size)
    result = {"command": "negative", "method": describe(model), "pools": args.pools, "pool_size": args.pool_size,
              "threshold": args.threshold, "conf": args.conf, "group_size": args.group_size, "upper_limit": limit}
    head = f"All {args.pools} pools of {args.pool_size} negative: "
    if limit is None:
        tail = (f"nothing is excluded at {args.threshold:g} EPG; even if every animal excreted that much, "
                f"all pools would be negative with probability above {1 - args.conf:.3g}")
    else:
        tail = (f"at most {_pct(limit)} of the animals excrete {args.threshold:g} EPG or more "
                f"({_pct(args.conf)} confidence)")
    return result, ["Method: " + describe(model), head + tail]


def _farm(args):
    sheet = farm_sheet(args.prevalence, args.threshold, args.pool_size, args.variant, args.multiplier, args.conf)
    result = {"command": "farm", "prevalence": args.prevalence, "threshold": args.threshold, "conf": args.conf,
              "pool_size": args.pool_size, **sheet}
    lines = [f"Aim: each parasite found with probability {args.conf:g} if {_condition(args)} in the age group sampled",
             f"Pools of {args.pool_size} animals", ""]
    table = [["Age group", "Pools", "Animals", "Parasites looked for"]]
    for g in sheet["age_groups"]:
        table.append([g["age_group"], "not reachable" if g["pools"] is None else str(g["pools"]),
                      "-" if g["pools"] is None else str(g["animals"]), ", ".join(g["parasites"])])
    lines += _table(table) + [""]
    table = [["Parasite", "Age group", "Pools", "Method profile"]]
    for r in sheet["parasites"]:
        table.append([r["parasite"], r["age_group"], "not reachable" if r["pools"] is None else str(r["pools"]),
                      "validated for pig faeces" if r["validated_profile"] else "nominal (detection overstated)"])
    lines += _table(table)
    lines += ["", "Age groups: the group with most positive samples in Kochanowski et al. 2017 (J Vet Res 61:459)."]
    return result, lines


def _targets(args):
    result = {"command": "targets", "age_groups": list(AGE_GROUPS), "samples": list(SAMPLES),
              "parasites": [{"parasite": name, "target": target_group(name), **values,
                             "passage_in_piglets": name in PASSAGE_IN_PIGLETS}
                            for name, values in PARASITES.items()]}
    table = [["Parasite"] + [f"{g} (n={n})" for g, n in zip(AGE_GROUPS, SAMPLES)] + ["Sample"]]
    for name, values in PARASITES.items():
        cells = [f"{pct:g}%" + ("" if mean is None else f", {mean:g}")
                 for pct, mean in zip(values["positive_pct"], values["mean_count"])]
        table.append([name] + cells + [target_group(name)])
    lines = ["Positive samples and mean count of the positive samples (eggs or oocysts per gram), by age group",
             "Kochanowski et al. 2017, J Vet Res 61:459, 70 farms in Poland", ""] + _table(table)
    lines += ["", "Eggs of " + ", ".join(PASSAGE_IN_PIGLETS) + " in suckling piglets were attributed in the article",
              "to passage of ingested eggs, not to infection of the piglets."]
    return result, lines


def _parser():
    parser = _Parser(prog="fecpool",
                     description="Pooled faecal samples: how many pools, of how many animals, to find parasite eggs.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True, parser_class=_Parser)

    p = sub.add_parser("plan", help="pools needed, for several pool sizes")
    p.add_argument("--pool-size", type=int, nargs="+", default=[1, 3, 5, 10, 20], help="animals per pool (default 1 3 5 10 20)")
    p.add_argument("--group-size", type=int, help="animals in the group (default: a large group)")
    _add_design(p)
    _add_method(p)
    p.set_defaults(run=_plan)

    p = sub.add_parser("check", help="probability that a given plan finds eggs")
    p.add_argument("--pools", type=int, required=True, help="number of pooled samples")
    p.add_argument("--pool-size", type=int, required=True, help="animals per pool")
    p.add_argument("--group-size", type=int, help="animals in the group (default: a large group)")
    _add_design(p)
    _add_method(p)
    p.set_defaults(run=_check)

    p = sub.add_parser("negative", help="what all-negative pools exclude")
    p.add_argument("--pools", type=int, required=True, help="number of pooled samples, all negative")
    p.add_argument("--pool-size", type=int, required=True, help="animals per pool")
    p.add_argument("--group-size", type=int, help="animals in the group (default: a large group)")
    _add_design(p, prevalence=False)
    _add_method(p)
    p.set_defaults(run=_negative)

    p = sub.add_parser("farm", help="sampling sheet of a pig farm: pools per age group for five parasites")
    p.add_argument("--pool-size", type=int, default=5, help="animals per pool (default 5)")
    _add_design(p)
    _add_method(p, per_parasite=True)
    p.set_defaults(run=_farm)

    p = sub.add_parser("targets", help="age groups and counts by parasite in the Polish survey")
    p.add_argument("--json", action="store_true", help="print the result as JSON")
    p.set_defaults(run=_targets)
    return parser


def run(argv):
    """Run a command; returns (result dict, text). Raises ValueError on wrong input."""
    args = _parser().parse_args(argv)
    try:
        result, lines = args.run(args)
    except (OSError, TypeError, KeyError) as error:
        raise ValueError(str(error)) from None
    return result, "\n".join(lines)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        result, text = run(argv)
    except ValueError as error:
        print(f"fecpool: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if "--json" in argv else text)
    return 0
