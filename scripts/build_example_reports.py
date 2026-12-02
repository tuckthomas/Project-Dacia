"""Build the data shared by the public-facing synthetic report view and its PDF."""
import argparse
import csv
import json
from pathlib import Path

from example_report_science import historical_technical

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures/synthetic"
STUDY = ROOT / "experiments/wallachia-evidence"
OUTPUT = ROOT / "apps/web/public/reports"
ENGINE = "AlphaPeel 1.4.0"
ENGINE_URL = "https://pypi.org/project/AlphaPeel/1.4.0/"
METHOD_SOURCE = {"label": "Whalen et al. (2018), Hybrid peeling for calling, phasing and imputation in pedigrees",
                 "url": "https://doi.org/10.1186/s12711-018-0438-2"}
SCOPE = "Historical family records with simulated DNA. The target’s own DNA was withheld and used only to check the predictions."
STUDY_URL = "https://github.com/tuckthomas/Project-Dacia/tree/89f277929dafa243bc20bb35a7291ab8f8b2e194/experiments/wallachia-evidence"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def per_100(correct, scorable):
    return f"{100 * correct / scorable:.1f}"


def table(columns, rows):
    return {"columns": columns, "rows": rows}


def section(id_, title, *paragraphs, data=None):
    value = {"id": id_, "title": title, "paragraphs": list(paragraphs)}
    if data:
        value["table"] = data
    return value


def edition(intro, *sections):
    return {"intro": intro, "sections": list(sections)}


def comparison(label, scorable, accepted, correct):
    if not (0 <= correct <= accepted <= scorable and scorable > 0):
        raise ValueError(f"Invalid comparison counts for {label}")
    return dict(label=label, scorable=scorable, accepted=accepted, correct=correct)


def family(id_):
    doc = read(FIXTURES / id_ / "pedigree.json")
    edges = [
        {key: edge[key] for key in ("parent_id", "child_id", "kind")}
        for edge in doc["relationships"]
        if edge["kind"] == "biological" and edge["status"] == "supported"
    ]
    return doc, {
        "schema": doc["schema"], "synthetic": True,
        "persons": [{"id": p["id"], "label": (f"{p['label']} ({p['birth_year']})" if "birth_year" in p else p["label"])}
                    for p in doc["persons"]],
        "relationships": edges,
    }


def wallachia():
    doc, pedigree = family("wallachia")
    audit = read(STUDY / "original/summary.json")
    counts = audit["scores"]["all"]
    hard = audit["all18_hard_support"]
    with (STUDY / "relatives/summary.csv").open(newline="") as stream:
        contrasts = list(csv.DictReader(stream))
    labels = {
        "baseline": "Original 18 relatives", "child3": "A third child",
        "mother1": "Mihnea’s mother", "mother2": "The other son’s mother",
        "mothers": "Both sons’ mothers", "mother1_child3": "A third child and Mihnea’s mother",
    }
    rows = [[labels[r["arm"]], per_100(int(r["correct_calls"]), int(r["scorable"])),
             f'{int(r["correct_calls"]):,} / {int(r["calls"]):,}'] for r in contrasts]
    density = read(STUDY / "density/summary.json")["arms"]
    sparse, dense = density["sparse"], density["dense"]
    supported = {"scorable": counts["scorable"], "both": hard["1"]["scorable"],
                 "one": hard["0|1"]["scorable"] + hard["1|2"]["scorable"],
                 "neither": hard["0|1|2"]["scorable"]}
    return {
        "schema_version": 1, "id": "wallachia", "title": "Vlad III Țepeș",
        "subtitle": "What two sons reveal about their father’s DNA",
        "region": "Wallachia", "period": "14th–16th centuries",
        "target_id": doc["target_id"], "report_id": "DAC-WAL-001", "revision": "2.0",
        "scope": SCOPE, "cohort": "18 simulated relatives, including two sons with separate, untyped mothers in this example.",
        "summary": "At 70 sites, one son carried two copies of one letter and the other son carried two copies of the other. Their father had to carry both. At another 1,559 sites, the family established one letter.",
        "evidence": supported,
        "model": {"engine": ENGINE, "threshold": 0.90, "accepted": counts["high"], "correct": counts["high_correct"]},
        "comparison_note": "Each group below was tested on 12 fresh sets of simulated family DNA. The opening result describes Vlad’s original simulated test.",
        "comparisons": [comparison(labels[r["arm"]], int(r["scorable"]), int(r["calls"]),
                                   int(r["correct_calls"])) for r in contrasts],
        "editions": {
            "guide": edition(
                "What could Vlad’s sons tell us about their father if his own DNA test were missing? We gave each person in his family tree invented DNA, set Vlad’s test aside, and checked the family’s answers against it afterward.",
                section("two-sons", "Two sons can settle a question together",
                        "At one spot, one son had G/G and the other had A/A. Both boys had to get one letter from their father. Vlad therefore had to have a G for the first son and an A for the second. The family settled both letters this way at 70 spots."),
                section("one-letter", "One letter still tells us something",
                        "At a different spot, the sons had T/T and T/A. The first son showed that Vlad carried T. Either parent could have supplied the second son’s A. The software guessed that Vlad’s pair was T/A, but the hidden answer was T/T.",
                        "Across 1,559 spots the family settled one letter. Keeping that letter and leaving the other open preserves what the sons actually tell us."),
                section("more-family", "What would another test change?",
                        "We ran the same family experiment 12 more times with freshly invented DNA. With the original relatives the software got about 4 complete answers right for every 100 spots examined. With another child and one son’s mother, it got about 13. A mother’s DNA can tell us which letter had to come from the father."),
            ),
            "technical": edition(
                "A masked-target, single-locus audit separates Mendelian identifiability from AlphaPeel posterior calls. Paired relative interventions and a chromosome 22 density experiment test their sensitivity to the observation design.",
                *historical_technical("wallachia"),
            ),
        },
        "sections": [
            {"id": "reading-the-result", "title": "What a high-confidence call means",
             "paragraphs": ["AlphaPeel gave 71 complete predictions at or above 90% probability. Seventy agreed with the withheld simulated answer. The other 16 relatives, analyzed without the sons, produced no calls at that threshold.",
                            "At rs73303335 the sons were T/T and T/A. Their father had to carry T. An engine setting for assigning chromosome copies gave T/A a probability of 99.96%. Turning that setting off reduced it to 40%. The simulated answer was T/T."]},
            {"id": "relative-comparison", "title": "Which relatives helped?",
             "paragraphs": ["Across 12 fresh simulations, each scenario had 29,456 scorable site observations. The middle column counts correct, confident two-letter answers per 100 sites. The 90% threshold stayed fixed throughout.",
                            "A hypothetical third child more than doubled that yield, from 4.4 to 9.1 per 100. Adding a child and a co-parent raised it to 13.2. These added people and DNA samples are simulation scenarios."],
             "table": table(["Additional DNA", "Correct full calls per 100 sites", "Correct / confident calls"], rows)},
            {"id": "marker-density", "title": "What happened with more markers?",
             "paragraphs": [f'On chromosome 22, increasing the panel from 112 to 1,120 markers yielded {dense["complete_correct"]} correct confident calls, compared with {sparse["complete_correct"]} on the sparse panel. Both runs scored the same 1,344 site observations across 12 simulations.',
                            "With the alternative phasing setting, correct calls changed from 58 to 63. Marker density showed no consistent benefit here. Marker spacing, shared DNA segments and the inference model can change results in other families."]},
            {"id": "method", "title": "Method and limits",
             "paragraphs": ["The original case used 2,464 autosomal markers on GRCh37. Vlad had a simulated reference answer at 2,452. Single-locus inference used five cycles and the default founder-phasing setting; the density comparison used multilocus inference.",
                            "Direct inheritance assumes the recorded parentage and error-free simulated genotypes. The family tree displays supported relationships. Two competing accounts of Vladislav II’s father are documented in the sources. These results describe this simulated family and marker panel."]},
        ],
        "pedigree": pedigree,
        "sources": [
            {"label": "Reproducible Wallachian evidence study", "url": STUDY_URL},
            {"label": "Wallachian historical sources and parentage claims", "url": "https://github.com/tuckthomas/Project-Dacia/blob/770d159ffe13d9789bf9f5a5ee576b9afc0c88bf/fixtures/synthetic/wallachia/SOURCES.md"},
            {"label": "Documenta Romaniae Historica, Series B, volume VI", "url": next(x["url"] for x in doc["sources"] if x["id"]=="drh-b-vi")},
            {"label": ENGINE, "url": ENGINE_URL}, METHOD_SOURCE,
        ],
    }


def transylvania():
    doc, pedigree = family("transylvania")
    result = read(FIXTURES / "transylvania/result.json")
    arms = {r["id"]: r for r in result["scenarios"]}
    primary = arms["add_target_parents"]
    n = result["truth_scorable_loci"]
    direct = primary["direct"]
    model = primary["alpha"]["default"]
    rows = []
    for arm in result["scenarios"]:
        gp = arm["alpha"]["default"]
        rows.append([arm["label"], per_100(gp["complete_correct"], n),
                     f'{gp["complete_correct"]:,} / {gp["complete"]:,}'])
    support = {"scorable": n, "both": direct["complete"], "one": direct["one_copy"], "neither": direct["none"]}
    people = {p["id"]: p["label"] for p in pedigree["persons"]}
    if result["target"]["id"] != doc["target_id"] or result["target"]["label"] != people[doc["target_id"]]:
        raise ValueError("Transylvanian study and pedigree have different target identities")
    return {
        "schema_version": 1, "id": "transylvania", "title": "Countess Claudine Rhédey",
        "subtitle": "Tracing inheritance across three generations",
        "region": "Transylvania", "period": "19th–20th centuries",
        "target_id": doc["target_id"], "report_id": "DAC-TRA-001", "revision": "2.0",
        "scope": SCOPE, "cohort": "Six simulated relatives: Claudine’s three children, their father and both of Claudine’s parents.",
        "summary": f'Across {n:,} scorable sites, the family established both letters at {direct["complete"]:,} and one letter at {direct["one_copy"]:,}. The co-parent and the grandparents provide information from two generations.',
        "evidence": support,
        "model": {"engine": ENGINE, "threshold": result["threshold"], "accepted": model["complete"], "correct": model["complete_correct"]},
        "comparison_note": "Each row adds relatives while keeping Claudine’s hidden DNA and the spots checked the same. The six-relative row gives the opening result.",
        "comparisons": [comparison(arm["label"], n, arm["alpha"]["default"]["complete"],
                                   arm["alpha"]["default"]["complete_correct"]) for arm in result["scenarios"]],
        "editions": {
            "guide": edition(
                "We gave Countess Claudine and her relatives invented DNA, then put her two test files aside. We tried to work out her DNA first from her children, then from the people on either side of them in the family tree.",
                section("through-daughter", "A daughter shows where one letter came from",
                        "At one spot, Claudine’s daughter had A/G and her father had A/A. He could only have passed on A. The daughter’s G had to come from Claudine. Claudine’s other letter was still open."),
                section("through-parents", "Sometimes the grandparents finish the answer",
                        "At another spot, all three children had T/C. Their father had T/T, so Claudine had to supply the C. Then we looked one generation further back. Claudine’s father had C/C and her mother had T/T. Claudine herself had to have T/C."),
                section("reading-42", "What does 42.3% mean here?",
                        f"With all six relatives, the software got both letters right at {model['complete_correct']:,} of {n:,} spots. At another {direct['one_copy']:,}, the family could still establish one letter. The remaining {direct['none']:,} stayed open.",
                        "Those counts describe this family with these six tests. A family with more children or different relatives available can give a different result."),
            ),
            "technical": edition(
                "Three nested observation cohorts hold target, pedigree, assay masks and comparison loci fixed. Exact single-locus transmission constraints and external posterior probabilities are scored separately against withheld synthetic calls.",
                *historical_technical("transylvania"),
            ),
        },
        "sections": [
            {"id": "reading-the-result", "title": "How the family supplies evidence",
             "paragraphs": ["Claudine was born in Erdőszentgyörgy, today Sângeorgiu de Pădure in Transylvania. Her three children shared the same father, Duke Alexander of Württemberg.",
                            "At rs313147, their daughter had A/G and her father had A/A. She had to get her G from Claudine. That establishes one of Claudine’s letters; either A/G or G/G remains possible.",
                            f'In the six-relative scenario, AlphaPeel made {model["complete"]:,} complete predictions at the 90% cutoff. Of those, {model["complete_correct"]:,} agreed with Claudine’s withheld synthetic answers.']},
            {"id": "relative-comparison", "title": "The same family, with more evidence",
             "paragraphs": [f'All three scenarios used the same simulated genomes and the same {n:,} comparison sites. Each row adds relatives to the previous row. A higher number in the middle column means more of the panel received a correct complete answer.'],
             "table": table(["Simulated samples provided", "Correct full calls per 100 sites", "Correct / confident calls"], rows)},
            {"id": "method", "title": "Method and limits",
             "paragraphs": [f'The experiment used {result["catalog_loci"]:,} autosomal markers on GRCh37. The direct evidence rule lists the genotypes consistent with known relationships and the available calls. A letter shared by every possible answer is directly supported.',
                            "AlphaPeel ran five single-locus cycles. The headline uses its default phasing setting. This comparison assumes samples are available from close relatives in these generations. Results describe one simulated genome. The historical records establish family relationships."]},
        ],
        "pedigree": pedigree,
        "sources": [{"label": "Transylvanian protocol, frozen inputs and per-site predictions",
                     "url": "https://github.com/tuckthomas/Project-Dacia/tree/95d6661746fa9f065a82045d001b7b2b37475f95/fixtures/synthetic/transylvania"}]
                   + [{"label": s["title"], "url": s["url"]} for s in doc["sources"]] + [{"label": ENGINE, "url": ENGINE_URL}, METHOD_SOURCE],
    }


def olt():
    doc, pedigree = family("olt")
    result = read(FIXTURES / "olt/result.json")
    manifest = read(FIXTURES / "olt/manifest.json")
    scenarios = result["scenarios"]
    by_id = {s["id"]: s for s in scenarios}
    primary = by_id[manifest["primary_scenario"]]
    children = by_id["sparse_children"]
    best = by_id["best_case"]
    n = result["truth_scorable_loci"]
    direct = primary["direct"]
    model = primary["alpha"]["default"]
    threshold = result["threshold"]
    people = len(pedigree["persons"])
    samples = sum(len(p["files"]) for p in manifest["samples"])
    years = [p["birth_year"] for p in doc["persons"]]
    assert doc["target_id"] == result["target"]["id"] == manifest["target_id"]
    # Cohort descriptions are deliberately short enough to label bars in both editions.
    labels = {"sparse_children": "Three children only", "grandchildren": "Add 13 grandchildren",
              "extended_relatives": "Add other branches and partners",
              "rich_extended": "High participation across branches",
              "best_case": "Add Elena’s husband and parents"}
    comparisons = []
    evidence_rows = []
    sensitivity_rows = []
    for arm in scenarios:
        label = f"{arm['n_observed']} tested · {labels[arm['id']]}"
        default = arm["alpha"]["default"]
        alternative = arm["alpha"]["no_phase_founder"]
        comparisons.append(comparison(label, n, default["complete"], default["complete_correct"]))
        d = arm["direct"]
        evidence_rows.append([str(arm["n_observed"]), f"{d['complete']:,}", f"{d['one_copy']:,}", f"{d['none']:,}"])
        sensitivity_rows.append([str(arm["n_observed"]),
                                 f"{default['complete_correct']:,} / {default['complete']:,}",
                                 f"{alternative['complete_correct']:,} / {alternative['complete']:,}"])
    rows = [[r["label"], per_100(r["correct"], n), f"{r['correct']:,} / {r['accepted']:,}"] for r in comparisons]
    contrast = section("relative-comparison", "What changed as relatives supplied DNA?",
                       f"All five groups used the same {n:,} comparison sites. Each group kept the DNA files already available in the preceding group.",
                       data=table(["DNA supplied", "Correct full calls per 100 sites", "Correct / confident calls"], rows))
    first_correct = children["alpha"]["default"]["complete_correct"]
    best_correct = best["alpha"]["default"]["complete_correct"]
    best_count = best["n_observed"]
    repeats = result["replicates"]
    rates = [100 * rep["alpha"]["default"]["complete_correct"] / rep["truth_scorable_loci"] for rep in repeats]
    sums = {key: sum(rep["alpha"]["default"][key] for rep in repeats) for key in ("complete", "complete_correct")}
    repeat_n = sum(rep["truth_scorable_loci"] for rep in repeats)
    repeat_rows = [[str(rep["seed"]), f"{rep['truth_scorable_loci']:,}",
                    f"{rep['alpha']['default']['complete_correct']:,} / {rep['alpha']['default']['complete']:,}",
                    per_100(rep['alpha']['default']['complete_correct'], rep['truth_scorable_loci'])] for rep in repeats]
    cohort = (f"The primary comparison used {primary['n_observed']} relatives. Elena, her husband Ion, and both of Elena’s parents "
              "were missing from the DNA supplied to the model.")
    summary = (f"With {primary['n_observed']} relatives, the software correctly filled in both letters at {model['complete_correct']:,} "
               f"of {n:,} spots. Under the rules of inheritance the family settled both letters at {direct['complete']:,} spots "
               f"and one letter at another {direct['one_copy']:,}.")
    guide = edition(
        "We invented a Romanian family large enough to ask a practical question. If a grandmother never took a DNA test, how much could her children, grandchildren and other relatives tell us? We hid Elena’s test before every prediction, then opened it to see which answers were right.",
        section("elena-family", "Eleven children, eleven different branches",
                f"Elena and Ion had eleven children. One had no children of their own. The other ten had between one and five, giving Elena 26 grandchildren. The example contains {people} people and {samples} invented test files. Each person has two file formats for the same DNA.",
                "Some descendants share a first and last name with an older relative. The tree shows their birth years so you can follow each person’s branch."),
        section("which-branches", "A grandchild can speak for a missing parent",
                "We started with three children’s tests, then added 13 grandchildren through seven more of Elena’s children who had no test in that group. At each spot, a grandchild can carry one of Elena’s letters only if their parent inherited it from her. The grandchild’s other parent also contributes a letter.",
                f"The three children alone led to {first_correct:,} correct two-letter answers. With {primary['n_observed']} relatives across the family, that rose to {model['complete_correct']:,} of the same {n:,} spots. Elena’s husband and her parents were still missing."),
        section("parents-available", "What if an older generation had tested?",
                f"In a separate, more optimistic example we added Ion and both of Elena’s parents. That brought the total to {best_count} relatives and yielded {best_correct:,} correct two-letter answers.",
                "One spot shows why her parents mattered. The 83 relatives could tell Elena carried a T, but her pair could still be C/T or T/T. At that same spot, her father Petre had C/C and her mother Maria had T/T. Elena had to inherit a C from him and a T from her. Her hidden test confirmed C/T."),
        section("new-dna", "Would a different draw of DNA change the result?",
                f"We gave this same family fresh DNA {len(repeats)} more times and used the same {primary['n_observed']} relatives each time. The software correctly recovered both letters at {min(rates):.1f} to {max(rates):.1f} out of every 100 spots. This range shows the variation we actually saw."),
        section("letters", "When a second letter stays open",
                "If a child carries A/A, Elena had to have an A to pass on. Her other letter might also have been A, or it might have been different. Several children can inherit the same letter, so their tests do not automatically settle the second one.",
                f"In the main group the family’s inheritance rules alone settled exactly one letter at {direct['one_copy']:,} spots and neither at {direct['none']:,}. The software sometimes assigns a likely pair even where the family leaves more than one possible answer."),
    )
    technical = edition(
        f"A masked-target experiment on a {people}-person, loop-free fictional pedigree compares nested sampling of nuclear, descendant and collateral relatives. The prespecified primary cohort withholds the target, her co-parent and her two parents.",
        section("design", "Pedigree, gene drop and assay design",
                f"The design contains {len(pedigree['relationships'])} parent–child edges and eleven full-sibling child branches. The primary gene drop used seed {manifest['seed']} on {result['catalog_loci']:,} biallelic GRCh37 autosomal SNPs. Founder haplotypes used independent per-locus allele frequencies drawn uniformly between 0.2 and 0.8. A Haldane model used a constant sex-averaged 1 cM/Mb map.",
                "Each person has two array-like reports of one simulated genome. Each observed relative contributed one prespecified report. The assay design omitted markers and included no-calls. Called genotypes were error-free. The target's two reports contributed comparison truth only after prediction."),
        section("cohorts", "Observation cohorts and target masking",
                "Three children form the first arm. The second adds grandchildren through seven untyped children. The third adds other grandchildren, their other parents and collateral descendants. The primary arm adds further children, great-grandchildren, partners and siblings. The fifth is a separate optimistic benchmark that reveals Ion and Elena’s parents.",
                f"All arms use the same {n:,} loci with a nonmissing target comparison call. The published cohort manifest records stable person IDs, selected assays and checksums. Each step changes several observations together, so a gain can be attributed to the added group only."),
        section("direct-evidence", "Mendelian identifiability by cohort",
                "At each locus, the constraint analysis determines which unordered target genotypes can coexist with the observed relatives across the pedigree. A singleton feasible set resolves the pair. A common allele in multiple feasible genotypes establishes at least one copy. These conclusions assume the recorded parentage and zero calling error.",
                "At rs148591887 (GRCh37 chr1:28528549, C/T), the first three cohorts permit all three target genotypes. The 83-relative cohort excludes C/C. Revealing Petre (C/C) and Maria (T/T) restricts Elena to C/T, the withheld comparison genotype.",
                data=table(["Relatives tested", "Both alleles", "One allele", "Neither"], evidence_rows)),
        section("model-sensitivity", "Posterior scoring and founder-phase sensitivity",
                f"An independently installed {ENGINE} ran five single-locus peeling cycles. A complete call required a maximum unphased genotype probability of at least {threshold:.2f}. The table compares the default with the same fit using the founder-phase heuristic disabled. Values are correct complete predictions divided by accepted complete predictions.",
                f"In the primary fit, {model['complete_correct']:,} of {model['complete']:,} accepted pairs agreed with truth. Dividing the correct count by all {n:,} comparable loci gives {per_100(model['complete_correct'], n)} correct pairs per 100. These two denominators answer different questions.",
                f"Of those {model['complete']:,} accepted pairs, {model['direct_complete_among_calls']:,} were forced under the Mendelian constraints. The remaining {model['complete'] - model['direct_complete_among_calls']:,} still had multiple feasible genotypes. Conversely, {direct['complete'] - model['direct_complete_among_calls']} directly determined pair fell below the model cutoff.",
                data=table(["Relatives tested", "Default · correct / accepted", "Phase off · correct / accepted"], sensitivity_rows)),
        section("replicated-genomes", "Variation across independent gene drops",
                f"The primary cohort was repeated with {len(repeats)} additional seeds. Pedigree, donors, assay masks, threshold and comparison loci stayed fixed. The seed varied the founder draws and inheritance. Excluding the example genome, the default fit produced {sums['complete_correct']:,} correct pairs among {sums['complete']:,} accepted calls in {repeat_n:,} scorable site observations.",
                f"The observed per-seed range was {min(rates):.1f}–{max(rates):.1f} correct full calls per 100 scorable loci. This describes within-design simulation variability. The study has one pedigree and does not estimate variation across human families.",
                data=table(["Seed", "Scorable loci", "Correct / accepted", "Correct per 100"], repeat_rows)),
        section("reproduction", "Reproducing the result",
                "In fixtures/synthetic/olt, generate.py --check recreates the invented pedigree, GEDCOM, two sample formats and checksum manifest. The frozen comparison protocol specifies masking, cohorts, scoring and seeds.",
                "Run python3 fixtures/synthetic/olt/experiment.py --check from the repository root to verify the deposited results. The protocol also describes replay with the independently installed engine. Input and output hashes identify the files used in the study."),
        section("limits", "Limits of interpretation",
                "The panel samples a small number of sites spread across 22 autosomes. Linked markers within one family are correlated. A count of recovered genotypes does not estimate the physical fraction of an ancestor’s genome, haplotype phase or parental origin.",
                "These simulations fix parentage and use uncomplicated founder haplotypes. Performance in families with typing errors, pedigree errors, untyped branches, or relatives missing an entire array region requires separate validation."),
    )
    return {
        "schema_version": 1, "id": "olt", "title": result["target"]["label"], "subtitle": "What eleven child branches reveal about one grandmother",
        "region": "Olt, Romania", "period": f"{min(years)}–{max(years)} (birth years)", "target_id": doc["target_id"],
        "report_id": "DAC-OLT-001", "revision": "1.0", "scope": "Every person, relationship and DNA test in this Romanian family example is fictional.",
        "cohort": cohort, "summary": summary,
        "evidence": {"scorable": n, "both": direct["complete"], "one": direct["one_copy"], "neither": direct["none"]},
        "model": {"engine": ENGINE, "threshold": threshold, "accepted": model["complete"], "correct": model["complete_correct"]},
        "comparisons": comparisons, "editions": {"guide": guide, "technical": technical}, "sections": [contrast],
        "comparison_note": f"Each row keeps Elena’s hidden DNA and the spots checked the same. The {primary['n_observed']}-relative group gives the main result. Only the last row includes Elena’s husband and parents.",
        "pedigree": pedigree, "sources": [
            {"label": "Popescu family design, protocol, simulated files and masked-target results",
             "url": "https://github.com/tuckthomas/Project-Dacia/tree/361472c503b57a613731478e1a0fe08dcf7cbdfe/fixtures/synthetic/olt"},
            {"label": "Shared GRCh37 SNP panel and provenance",
             "url": "https://github.com/tuckthomas/Project-Dacia/blob/770d159ffe13d9789bf9f5a5ee576b9afc0c88bf/fixtures/synthetic/wallachia/README.md"},
            {"label": ENGINE, "url": ENGINE_URL}, METHOD_SOURCE,
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cases = {"wallachia": wallachia, "transylvania": transylvania, "olt": olt}
    parser.add_argument("--case", choices=cases)
    parser.add_argument("--check", action="store_true", help="Verify that the website data is current without writing")
    args = parser.parse_args()
    for id_, build in cases.items():
        if args.case and args.case != id_:
            continue
        report = build()
        counts = report["evidence"]
        if sum(counts[k] for k in ("both", "one", "neither")) != counts["scorable"]:
            raise ValueError(f"Inconsistent evidence counts in {id_}")
        encoded = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        path = OUTPUT / f"{id_}.json"
        if args.check:
            if not path.is_file() or path.read_bytes() != encoded:
                raise SystemExit(f"Outdated report data: {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(encoded)


if __name__ == "__main__":
    main()
