"""Build the small tables consumed by the family guides and technical reports."""
import argparse
import csv
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
SINGLE = "AlphaPeel · single site"
LINKED = "AlphaPeel · linked sites"


def read_json(path):
    return json.loads((HERE / path).read_text(encoding="utf-8"))


def read_csv(path):
    with (HERE / path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def record(label, mode, counts):
    n, accepted = int(counts["n"]), int(counts["complete"])
    key = "correct_complete" if "correct_complete" in counts else "complete_correct"
    correct = int(counts[key])
    if not 0 <= correct <= accepted <= n or n == 0:
        raise ValueError(f"Invalid counts for {label}, {mode}")
    return dict(label=label, mode=mode, scorable=n, accepted=accepted, correct=correct)


def pair(label, observations, arm, single, linked):
    rows = {r["method"]: r for r in observations if r["arm"] == arm}
    result = [record(label, mode, rows[method]) for mode, method in ((SINGLE, single), (LINKED, linked))]
    if result[0]["scorable"] != result[1]["scorable"]:
        raise ValueError(f"Unmatched denominators for {label}")
    return result


def wallachia():
    original = [r for r in read_csv("wallachia/by_seed.csv") if r["seed"] == "1476"]
    repeats = read_csv("wallachia/fresh_pooled.csv")
    rows = [
        *pair("18 relatives · original", original, "historical_18", "whole_single", "multi"),
        *pair("Add a child and one mother · original", original, "mother1_child3", "whole_single", "multi"),
        *pair("18 relatives · 12 repeats", repeats, "baseline", "whole_single", "multi"),
        *pair("Add a child and one mother · 12 repeats", repeats, "mother1_child3", "whole_single", "multi"),
    ]
    return {"rows": rows, "note": "Vlad’s two tested sons had different mothers. Reading nearby spots together recovered more correct pairs, but it also made more wrong calls above the 90% cutoff. The first two groups use the original genome. The other two pool 12 fresh simulations."}


def transylvania():
    study = read_json("transylvania/summary.json")
    original = next(r["whole_panel"] for r in study["comparison"] if r["seed"] == 1476)
    rows = []
    for arm, label in (("children_only", "Three children"), ("add_coparent", "Add their father"),
                       ("add_target_parents", "Add Claudine’s parents")):
        rows.extend(pair(label, original, arm, "published_single", "multi"))
    rates = [100 * r["complete_correct"] / r["n"] for seed in study["comparison"] if seed["seed"] != 1476
             for r in seed["whole_panel"] if r["arm"] == "add_target_parents" and r["method"] == "multi"]
    return {"rows": rows, "note": f"All three groups use the same 2,454 spots. With six relatives the linked method also recovered correct complete pairs at {min(rates):.1f}% and {max(rates):.1f}% of the panel in two fresh simulations. In the children-only group the chromosome-by-chromosome single-site control made the same complete predictions as the linked method."}


def external_engines():
    gigi = read_json("olt/gigi/summary.json")
    recap = read_json("olt/recap/results.json")
    if gigi["comparison_mask_sha256"] != recap["eligible_mask_sha256"]:
        raise ValueError("External engines scored different target positions")
    rows = []
    for arm, cohort in (("rich_extended", "83 relatives"), ("best_case", "86 relatives")):
        for depth in ("100", "1000"):
            counts = gigi["counts"][depth][arm]
            if counts["n"] != recap["eligible_sites"]:
                raise ValueError("Inconsistent external engine denominator")
            mode = f"GIGI/MORGAN · {int(depth):,} inheritance samples"
            rows.append(record(cohort, mode, counts))
        called = recap["runs"][f"unmodified/{arm}/no_ld_thinning"]
        if called["runtime_status"] != "completed":
            raise ValueError("Missing completed RECAP sensitivity run")
        accepted = (called["eligible_recap_emitted_label_invariant_two_copy_calls"]
                    + called["eligible_recap_named_orientation_two_copy_calls_with_independent_support"])
        correct = (called["eligible_recap_emitted_label_invariant_two_copy_correct"]
                   + called["eligible_recap_named_orientation_two_copy_correct"])
        rows.append(record(cohort, "HAPI2 + RECAP · keep nearby markers", {
            "n": recap["eligible_sites"], "complete": accepted, "complete_correct": correct,
        }))
    return {
        "rows": rows,
        "guide_note": (
            "GIGI tried different ways DNA could have passed through the family. We show two runs with "
            "different amounts of sampling. Even in the larger run, at about six in ten spots none of "
            "its sampled patterns fit the relatives. HAPI2 and RECAP first used nine siblings to reconstruct their "
            "parents. Under the standard settings the software stopped when it found no matching stretches. "
            "Keeping more nearby markers let it finish. For that run we counted a pair when the answer "
            "was the same for either parent, or when the tested relatives identified Elena at that spot. "
            "All candidate stretches crossed gaps with no measurements."
        ),
        "technical_note": (
            "GIGI 1.06.1 used MORGAN 3.4 gl_auto inheritance vectors and a genotype probability cutoff "
            "of 0.90. At 1,000 draws, 1,514 and 1,519 sites had zero compatible vectors and counted as "
            "abstentions in the 83- and 86-relative cohorts, respectively. The two runs used different seeds "
            "and sample depths. A matched-depth sensitivity is available in the study data. For HAPI2 + "
            "HAPI-RECAP we supplied shared segments from IBDseq on unphased relatives. The published "
            "RECAP experiment used TPBWT on phased data. Default IBDseq detected no qualifying segments "
            "in either cohort. Unmodified RECAP "
            "exited before writing a VCF. An empty-input compatibility run emitted zero sites. Disabling "
            "LD thinning yielded 79 and 94 segments, all spanning gaps of at least 8.23 cM. RECAP emits "
            "hard calls. We required two distinct source copies plus an answer invariant to parent labels, "
            "or unique orientation at the site using the observed spouse and parents. The 86-relative "
            "cohort added 575 uniquely oriented calls to 605 invariant calls. No orientation was propagated "
            "between sites."
        ),
    }


def olt():
    original = read_json("olt/multilocus/summary.json")["whole_panel"]
    rows = []
    for arm, label in (("rich_extended", "83 relatives"), ("best_case", "86 relatives")):
        rows.extend(pair(label, original, arm, "published_single", "multilocus_matched"))
    return {
        "rows": rows,
        "note": "The 83-relative group withholds Elena, her husband, and her parents. The 86-relative group adds the husband and both parents. All methods score Elena’s same 2,458 withheld positions.",
        "external": external_engines(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    results = {"schema": 1, "cases": {"wallachia": wallachia(), "transylvania": transylvania(), "olt": olt()}}
    encoded = (json.dumps(results, ensure_ascii=False, indent=2) + "\n").encode()
    path = HERE / "results.json"
    if args.check:
        if path.read_bytes() != encoded:
            raise SystemExit(f"Stale family comparison: {path}")
    else:
        path.write_bytes(encoded)


if __name__ == "__main__":
    main()
