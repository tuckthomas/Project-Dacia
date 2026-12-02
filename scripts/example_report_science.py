"""Technical report sections built from the two published historical simulations."""

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "synthetic"
WALLACHIA = ROOT / "experiments" / "wallachia-evidence"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def simulation_section(case_id, scorable):
    manifest = read_json(FIXTURES / case_id / "manifest.json")
    loci = manifest["catalog"]["marker_count"]
    return {
        "id": "simulation-and-masking",
        "title": "Simulation, assay masks and comparison panel",
        "paragraphs": [
            f"The simulator used seed {manifest['seed']} and {loci:,} biallelic SNPs on {manifest['assembly']}, "
            "112 per autosome. Founder allele frequencies were drawn independently from 0.2 to 0.8. "
            "Each chromosome transmission began on a random homolog. At distance d Morgans, the probability "
            "of switching homologs was (1 − exp(−2d))/2, using an illustrative sex-averaged map of 1 cM/Mb.",
            "One vendor-style report per observed person supplied genotype input. The two assay designs omitted "
            "different markers and added simulated no-calls at rates of 1.2% and 1.8%. Called alleles contained "
            f"no simulated genotyping errors. The scorer took the union of the target’s two reports after fitting. "
            f"It could score {scorable:,} loci and excluded {loci-scorable:,} with no comparison genotype.",
        ],
    }


def wallachian_sections():
    summary = read_json(WALLACHIA / "original" / "summary.json")
    scores = summary["scores"]
    scorable = scores["all"]["scorable"]
    hard = summary["all18_hard_support"]
    copies = 2 * hard["1"]["scorable"] + hard["0|1"]["scorable"] + hard["1|2"]["scorable"]
    with (WALLACHIA / "relatives" / "summary.csv").open(encoding="utf-8", newline="") as stream:
        arms = {row["arm"]: row for row in csv.DictReader(stream)}
    density = read_json(WALLACHIA / "density" / "summary.json")
    alternative = read_json(WALLACHIA / "density" / "sensitivity" / "summary.json")
    paired = density["paired_seed_delta"]["complete_correct"]
    third = arms["child3"]

    controls = []
    for key, label in (("all", "All 18 relatives"), ("sons_only", "Two sons only"),
                       ("sons_removed", "Other 16 relatives"), ("all_no_anchor", "All 18, founder phase off")):
        row = scores[key]
        controls.append([label, f"{row['argmax_correct']:,}", f"{row['high_correct']:,} / {row['high']:,}"
                         if row["high"] else "0 calls"])
    density_rows = []
    for setting, data in (("Default", density), ("Founder phase off", alternative)):
        row = [setting]
        for panel in ("sparse", "dense"):
            counts = data["arms"][panel]
            row.append(f"{counts['complete_correct']:,} / {counts['complete']:,}")
        density_rows.append(row)
    return [
        simulation_section("wallachia", scorable),
        {
            "id": "wallachia-copy-constraints",
            "title": "What the inheritance constraints establish",
            "paragraphs": [
                "The engine received a pedigree with 28 named people and 20 distinct, untyped co-parents. "
                "Neither Vlad nor his ancestors supplied observations. Under error-free transmission, a homozygous "
                "son establishes one paternal allele. Two sons with opposite homozygotes establish both. "
                "Two sons with the same homozygote can have inherited the same paternal copy.",
                f"An independent enumeration across the full pedigree yielded {copies:,} forced allele values "
                f"out of {2*scorable:,} possible copies ({100*copies/(2*scorable):.2f}%). "
                "The other 16 relatives left the set of feasible target genotypes unchanged at every locus. "
                "The two sons’ MyHeritage-style reports shared 372 catalog omissions, limiting what either son "
                "could establish on this panel.",
            ],
        },
        {
            "id": "wallachia-model-controls",
            "title": "Model controls and marker order",
            "paragraphs": [
                "AlphaPeel 1.4.0 ran five single-locus cycles with founder ALT frequency 0.5 and a genotype-error "
                f"probability of 0.0001. For each of the {scorable:,} comparison loci, the scorer selected the "
                "most probable unphased genotype and gave the lower ALT dosage precedence on a tie. The last column "
                "retains only calls with model probability ≥0.90.",
                "The one error was rs73303335. One son carried T/T and the other T/A, leaving T/T and T/A feasible "
                "for Vlad. With default founder phasing, the engine assigned T/A probability 0.999596. Disabling "
                "the midpoint phase choice reduced it to 0.400006. The target comparison showed T/T.",
                "Shifting the input columns left by 200 moved the default phase anchor, removed the false call and "
                f"changed {len(summary['rotation']['all']['changed_six_decimal_vectors'])} probability vectors after "
                "restoring the marker IDs. With founder phasing disabled, all 2,464 vectors reproduced to six decimals. "
                "This order dependence limits the interpretation of high model probabilities.",
            ],
            "table": {"columns": ["Input and setting", "Correct at maximum", "Correct / accepted"], "rows": controls},
        },
        {
            "id": "wallachia-paired-benchmarks",
            "title": "Paired benchmarks and uncertainty",
            "paragraphs": [
                "The relatives benchmark held the pedigree and target fixed within each of 12 fresh seeds. "
                f"Across {int(third['scorable']):,} scorable site observations per arm, revealing the third child "
                f"increased correct high-confidence calls by {float(third['paired_gain_min_pp']):.2f} to "
                f"{float(third['paired_gain_max_pp']):.2f} percentage points per seed. This range describes the "
                "observed simulated families. Inherited segments make nearby sites statistically dependent.",
                f"The separate chromosome 22 benchmark scored the same {density['n_evaluated']:,} original target "
                "site observations in both panels. The table gives correct / accepted complete calls. Under default "
                f"multilocus phasing, the change in correct calls per seed ranged from {paired['min']} to "
                f"+{paired['max']}. The simulation used independent founder alleles and a constant map. Added "
                "markers changed the spacing of the inference grid as well as the number of observations.",
            ],
            "table": {"columns": ["Phasing setting", "112 input markers", "1,120 input markers"], "rows": density_rows},
        },
        {
            "id": "wallachia-replay",
            "title": "Reproducing the Wallachian comparisons",
            "paragraphs": [
                "The repository directory experiments/wallachia-evidence contains the study files. In original/, "
                "FINDINGS.md documents the controls, trace_original.py rebuilds the inputs and fits, and "
                "original_71.csv gives observed relatives, feasible genotypes, comparison truth and probabilities "
                "for every accepted site. The full panel is in all_sites.csv.",
                "The relatives/ and density/ directories each include PROTOCOL.md, RUN.md and per-seed counts. "
                "A fresh replay reproduced the original inputs, six control probability files and site-level output "
                "byte for byte. The independently installed engine used Python 3.12.14, NumPy 2.2.6, Numba 0.61.2 "
                "and llvmlite 0.44.0. The public target, simulation seed and named historical graph make this a "
                "reproducible demonstration. Human calibration requires independent families.",
            ],
        },
    ]


def transylvanian_sections():
    result = read_json(FIXTURES / "transylvania" / "result.json")
    scorable = result["truth_scorable_loci"]
    scenarios = result["scenarios"]
    primary = next(s for s in scenarios if s["id"] == "add_target_parents")
    direct = primary["direct"]
    copies = 2 * direct["complete"] + direct["one_copy"]
    dose_rows = []
    phase_rows = []
    for scenario in scenarios:
        counts = scenario["direct"]
        stage = str(scenario["n_observed"])
        dose_rows.append([stage, f"{counts['complete']:,}", f"{counts['one_copy']:,}", f"{counts['none']:,}"])
        model = scenario["alpha"]
        phase_rows.append([stage, f"{model['default']['complete']:,}", f"{model['no_phase_founder']['complete']:,}",
                           f"{model['default']['maximum_correct']:,} / {scorable:,}"])
    return [
        simulation_section("transylvania", scorable),
        {
            "id": "transylvania-genotype-sets",
            "title": "Feasible genotypes across the three cohorts",
            "paragraphs": [
                "The three children share one father. At each locus, a candidate maternal genotype must explain "
                "all observed children with the same paternal genotype. Each typed parent of Claudine also "
                "constrains which allele she could inherit. An absent or missing observation permits all three "
                "genotypes for that person. If all feasible target genotypes contain the same allele, the family "
                "establishes at least one copy of that allele.",
                "At rs17162987, three heterozygous T/C children admit every target genotype until their father’s "
                "T/T forces a maternal C. Claudine’s own parents supplied C/C and T/T calls, which establish "
                "her T/C genotype and agree with her withheld comparison.",
                "The three-, four- and six-relative cohorts use the same target truth and retain the same observations "
                f"for previously included people. At six relatives, {copies:,}/{2*scorable:,} allele values "
                f"({100*copies/(2*scorable):.2f}%) were forced. A supported allele has no assigned chromosome copy "
                "until there is evidence for phase.",
            ],
            "table": {"columns": ["Typed relatives", "Complete loci", "One allele", "Unresolved"], "rows": dose_rows},
        },
        {
            "id": "transylvania-model-sensitivity",
            "title": "Phasing sensitivity and decision rules",
            "paragraphs": [
                "AlphaPeel 1.4.0 ran five single-locus cycles, using a founder ALT probability of 0.5 and genotype-error "
                "probability of 0.0001. The scorer accepted a complete call at maximum genotype probability ≥0.90. "
                "Otherwise it tested the probability of at least one REF or ALT copy, choosing the stronger allele "
                "at ≥0.90 and REF on an exact tie. The scorer evaluated complete genotypes and allele presence separately.",
                "Each cohort ran a second time with founder phasing disabled. In the three-child cohort the default "
                "setting added one complete call where direct inheritance established one allele. That call happened "
                "to match this target. The last column shows agreement when every scorable locus receives its "
                "maximum-probability genotype, including weak predictions.",
            ],
            "table": {"columns": ["Typed relatives", "Default calls ≥0.90", "Phase off ≥0.90", "Correct at maximum"],
                      "rows": phase_rows},
        },
        {
            "id": "transylvania-replay",
            "title": "Scope, uncertainty and reproduction",
            "paragraphs": [
                "The primary result concerns one simulated maternal genome and six available relatives. It has no "
                "between-family sampling interval. Linkage makes a site-by-site independence assumption unsuitable. "
                "The 100% concordance among accepted primary calls is conditional on this pedigree, assay design, "
                "error-free observations and threshold. Human accuracy requires a separate held-out cohort.",
                "In fixtures/synthetic/transylvania, PROTOCOL.md defines the comparisons, manifest.json lists the "
                "selected reports and their hashes, and target_predictions.csv.gz contains all six frozen panels. "
                "From the repository root, run python3 fixtures/synthetic/transylvania/study.py --check to rescore "
                "them against the public target. result.json records input and output hashes for each fit. Adding "
                "--fit /path/to/AlphaPeel to that command reruns the six fits and checks their results.",
            ],
        },
    ]


def historical_technical(case_id):
    """Return technical ReportSection records for a published historical case."""
    if case_id == "wallachia":
        return wallachian_sections()
    if case_id == "transylvania":
        return transylvanian_sections()
    raise ValueError(f"Unknown historical case: {case_id}")
