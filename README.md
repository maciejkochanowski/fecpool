# fecpool

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24699361.svg)](https://doi.org/10.5281/zenodo.24699361)

Pooled (composite) faecal samples for finding parasite eggs with a McMaster
count: how many pools, of how many animals each, are needed; how likely a
given plan is to find eggs; and what all-negative pools exclude. Made for
pig farms, where faeces are usually pooled by pen or age group, and usable
for any host.

The question is put as in a survey for freedom from infection: *if at least
10% of the animals of a group excrete at least 200 eggs per gram (EPG), with
what probability are eggs found?* No distribution of EPG among the animals is
assumed. Egg loss and the dispersion of counts come from the method profiles
of [mcmaster-epg](https://github.com/maciejkochanowski/mcmaster-epg).

The age group to sample for each parasite of pigs is taken from Kochanowski
et al. 2017 (https://doi.org/10.1515/jvetres-2017-0053), the survey of 70
Polish farms that this software accompanies.

## Run in the browser

No installation needed: https://maciejkochanowski.github.io/fecpool/

The page runs the fecpool package itself inside the browser (Pyodide,
WebAssembly), so its results are those of the command line. It has one tab per
command (`plan`, `check`, `negative`, `farm`, `targets`), shows the result as
tables and charts with the program output, and gives the equivalent command
under each result. Nothing you enter or upload leaves your device: the page
sends no data to any server and uses no cookies or analytics. The first visit
downloads the Python runtime from cdn.jsdelivr.net (about 10 to 20 seconds;
later visits use the browser cache).

The site is built from `main` by `.github/workflows/pages.yml`, which first
runs the browser tests in `web/tests/`: every tab is calculated in the page
and its record compared with that of the command line for the same arguments.
To run them locally, `pip install .[web]`, `python -m playwright install
chromium` and `python -m pytest web/tests` (add `--pyodide-dir PATH` to use a
local copy of Pyodide instead of the CDN).

## Installation

```bash
pip install git+https://github.com/maciejkochanowski/fecpool
```

Python 3.10 or later; mcmaster-epg, NumPy and SciPy are installed with it.

## Commands

```bash
fecpool plan --prevalence 0.1 --threshold 200 --variant whole_chamber --species ascaris_suum
# Method: factor 15, recovery 0.74, Poisson counts (least favourable end of the 95% ranges of recovery and dispersion used)
# Aim: eggs found with probability 0.95 if at least 10% of the animals excrete 200 EPG or more
# Animals per pool  One pool positive  Pools needed  Animals sampled  Probability reached
# 1                 0.100              29            29               0.953
# 3                 0.258              11            33               0.963
# 5                 0.353              7             35               0.953
# 10                0.460              5             50               0.954
# 20                0.527              5             100              0.976
# One pool of very many animals is positive with probability 0.600 at most: its EPG tends to 20

fecpool check --pools 6 --pool-size 5 --prevalence 0.1 --threshold 200 --variant whole_chamber --species ascaris_suum
# 6 pools of 5: eggs found with probability at least 0.927 if at least 10% of the animals excrete 200 EPG or more

fecpool negative --pools 6 --pool-size 5 --threshold 200 --variant whole_chamber --species ascaris_suum
# All 6 pools of 5 negative: at most 11.4% of the animals excrete 200 EPG or more (95% confidence)

fecpool farm --prevalence 0.1 --threshold 200 --variant whole_chamber --pool-size 5
# Age group         Pools  Animals  Parasites looked for
# suckling piglets  7      35       coccidia, Strongyloides spp.
# fatteners         7      35       Ascaris suum
# sows              7      35       Oesophagostomum spp., Trichuris suis

fecpool targets      # positive samples and mean counts by age group in the Polish survey
```

`--group-size N` (plan, check, negative) draws the pools from a group of N
animals without replacement, for a pen or a small herd. `--json` prints every
result as JSON.

The counting method is given as in mcmaster-epg: `--variant` (Raynaud's
modification: `one_grid`, `two_grids`, `whole_chamber`, `flotation_slide`,
factors 100, 50, 15, 7) or `--multiplier`; egg loss and dispersion from
`--species` (built-in validated profile; `--matrix pig` is the default),
`--profile FILE` (a profile calibrated with `mcmaster-epg calibrate`) or
`--recovery` and `--k` with their intervals. Without them the nominal method
is used (no egg loss, Poisson counts), which overstates detection; the output
says so.

## What the numbers mean

A pooled sample holds equal amounts of faeces from `pool size` different
animals, mixed and counted once. If j of them excrete at least the threshold
T, the EPG of the pool is at least j x T / pool size, whatever the others
excrete, and the probability of counting at least one egg rises with the EPG.
The least favourable group is therefore the one in which exactly the stated
share excretes exactly T and the others nothing. Every probability is computed
for that group, so it is a lower limit for any group that meets the condition;
the number of animals at the threshold in a pool is binomial, or
hypergeometric with `--group-size`. When the method profile carries the
uncertainty of recovery and dispersion, the least favourable end of their 95%
ranges is used.

Two consequences for practice:

- Pooling saves counts, not animals: in the example 29 single samples become
  7 pools of 5 (35 animals, 7 counts).
- Larger pools stop helping. The EPG of a very large pool tends to
  share x T (20 EPG in the example), so one pool cannot be positive more often
  than a single sample of that EPG. When share x T is far below the limit of
  detection of the method, take more pools or a more sensitive variant, not
  larger pools.

`negative` gives the upper confidence limit of the share of animals with at
least T: a larger share would have given a positive pool with a probability
above the confidence level. It says nothing about animals that excrete less
than T.

## Pig farms

`farm` lists the pools per age group for five parasites. Each parasite is
looked for in the age group with the highest percentage of positive samples
in Kochanowski et al. 2017 (Results; `fecpool targets` prints the table):
coccidia and *Strongyloides* spp. in suckling piglets, *Ascaris suum* in
fatteners, *Oesophagostomum* spp. and *Trichuris suis* in sows. One pooled
sample is read for all parasites, so an age group needs the largest number of
pools among its parasites. (The abstract of the article names fatteners for
*T. suis*; the Results give 3.0% of positive samples in sows and 1.4% in
fatteners, and the Results are used.)

A validated method profile for pig faeces exists only for *A. suum* eggs
(Kochanowski et al. 2013, https://doi.org/10.14411/fp.2013.030). For the
other parasites `farm` uses the nominal method and marks it; calibrate your
own profile with `mcmaster-epg calibrate` and use `plan --profile` for them.

## Validation

`validation/BOUND_REPORT.md` (`python validation/run_bound_validation.py`):
162 combinations of method, pool size, share and threshold, each with four
distributions of EPG among animals and every corner of the parameter ranges,
40,000 simulated pools each. No simulated share of positive pools was below
the limit by more than four standard errors, and for the least favourable
group the simulation met the limit within 0.007, so the limit cannot be
raised without an assumption on the distribution. Plans in small groups
(pools drawn without replacement) agreed with the simulation within 0.002.

`validation/PIG_DATA_REPORT.md` (`python validation/run_pig_data_validation.py`):
pools of five made on the computer from the published egg counts of
individual pigs of Fischer et al. 2024 (German outdoor farms, FLOTAC; 38
combinations of group, parasite and threshold). No plan fell below the limit.
Real groups were found more easily than the limit says: one pool was positive
1.5 times as often in the median (1.04 to 6.25 times), and where both numbers
exist the limit asked for one pool more in the median (0 to 4 more).

## Limits

- Equal amounts of faeces from different animals and thorough mixing are
  assumed. Droppings collected from a pen floor may come from the same animal,
  and the mixing of faeces was not tested: in the validation the EPG of a pool
  is computed from the animals' counts, not measured in a mixed sample.
- The count of a pool is assumed to follow the method profile obtained from
  spiked single samples.
- The limit is cautious by construction (see the pig data above).
- Only detection is covered. The mean EPG of a group from pooled counts and
  the egg count reduction test are not; for the latter see `eggCounts`,
  `bayescount` or fecrt.com.
- A positive count is taken as a true finding. Low counts of *A. suum* and
  other eggs can come from eggs that pass through the gut after being eaten;
  Kochanowski et al. 2017 attributed the eggs of *A. suum*, *T. suis* and
  *Oesophagostomum* spp. in suckling piglets to this.
- Models of composite egg counts exist for other hosts and questions
  (Morgan et al. 2005 for the mean count of sheep flocks; Levecke et al. 2015
  for human helminths); fecpool addresses detection with a validated count
  model and without a distribution of EPG.

## Python

```python
from fecpool import method_profile, pools_needed, plan_detection, excluded_prevalence

pig = method_profile(variant="whole_chamber", species="ascaris_suum")
pools_needed(pig, pool_size=5, prevalence=0.1, threshold=200)        # 7
plan_detection(pig, pools=6, pool_size=5, prevalence=0.1, threshold=200)   # 0.927
excluded_prevalence(pig, pools=6, pool_size=5, threshold=200)        # 0.114
```

## Citation

Kochanowski M, Dąbrowska J. fecpool, version 1.1.0. Zenodo; 2026.
https://doi.org/10.5281/zenodo.24699361 (this DOI covers all versions; each
version has its own DOI on Zenodo)

Kochanowski M, Karamon J, Dąbrowska J, Dors A, Czyżewska-Dors E, Cencek T.
Occurrence of intestinal parasites in pigs in Poland - the influence of
factors related to the production system. J Vet Res 2017;61(4):459-466.
https://doi.org/10.1515/jvetres-2017-0053

Data used in the validation: Fischer HRM et al. Porcine Health Manag
2024;10:33. https://doi.org/10.1186/s40813-024-00384-8 (CC BY 4.0).

## Licence

MIT.
