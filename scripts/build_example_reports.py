"""Build the data shared by the public-facing synthetic report view and its PDF."""
import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures/synthetic"
STUDY = ROOT / "experiments/wallachia-evidence"
OUTPUT = ROOT / "apps/web/public/reports"
ENGINE = "AlphaPeel 1.4.0"
ENGINE_URL = "https://pypi.org/project/AlphaPeel/1.4.0/"
SCOPE = "Historical family records with simulated DNA. The target’s own DNA was withheld and used only to check the predictions."
STUDY_URL = "https://github.com/tuckthomas/Project-Dacia/tree/89f277929dafa243bc20bb35a7291ab8f8b2e194/experiments/wallachia-evidence"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def per_100(correct, scorable):
    return f"{100 * correct / scorable:.1f}"


def table(columns, rows):
    return {"columns": columns, "rows": rows}


def family(id_):
    doc = read(FIXTURES / id_ / "pedigree.json")
    edges = [
        {key: edge[key] for key in ("parent_id", "child_id", "kind")}
        for edge in doc["relationships"]
        if edge["kind"] == "biological" and edge["status"] == "supported"
    ]
    return doc, {
        "schema": doc["schema"], "synthetic": True,
        "persons": [{"id": p["id"], "label": p["label"]} for p in doc["persons"]],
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
        "target_id": doc["target_id"], "report_id": "DAC-WAL-001", "revision": "1.0",
        "scope": SCOPE, "cohort": "18 simulated relatives, including two sons with separate, untyped mothers in this example.",
        "summary": "At 70 sites, one son carried two copies of one letter and the other son carried two copies of the other. Their father had to carry both. At another 1,559 sites, the family established one letter.",
        "evidence": supported,
        "model": {"engine": ENGINE, "threshold": 0.90, "accepted": counts["high"], "correct": counts["high_correct"]},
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
            {"label": ENGINE, "url": ENGINE_URL},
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
        "target_id": doc["target_id"], "report_id": "DAC-TRA-001", "revision": "1.0",
        "scope": SCOPE, "cohort": "Six simulated relatives: Claudine’s three children, their father and both of Claudine’s parents.",
        "summary": f'Across {n:,} scorable sites, the family established both letters at {direct["complete"]:,} and one letter at {direct["one_copy"]:,}. The co-parent and the grandparents provide information from two generations.',
        "evidence": support,
        "model": {"engine": ENGINE, "threshold": result["threshold"], "accepted": model["complete"], "correct": model["complete_correct"]},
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
        "sources": [{"label": s["title"], "url": s["url"]} for s in doc["sources"]] + [{"label": ENGINE, "url": ENGINE_URL}],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("wallachia", "transylvania"))
    parser.add_argument("--check", action="store_true", help="Verify that the website data is current without writing")
    args = parser.parse_args()
    for id_, build in (("wallachia", wallachia), ("transylvania", transylvania)):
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
