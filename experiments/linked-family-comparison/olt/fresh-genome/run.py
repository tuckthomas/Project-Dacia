"""Run the prospectively specified Olt seed 74010 confirmation."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory


SEED = 74010
ARMS = {"rich_extended": 83, "best_case": 86}
METHODS = ("single", "multi")
CHROMOSOMES = range(1, 23)
HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parent / "multilocus"
FIELDS = (
    "n", "complete", "complete_correct", "one_copy", "one_copy_correct",
    "none", "argmax_correct", "ties",
)
PAIR_FIELDS = (
    "both_complete", "both_complete_agree", "both_complete_disagree", "gained",
    "gained_correct", "lost", "lost_correct",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    data = (json.dumps(value, indent=2) + "\n").encode("utf-8")
    path.write_bytes(data)
    return sha(data)


def load_reference(name):
    spec = importlib.util.spec_from_file_location(f"reference_{name}", REFERENCE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare_fresh(work, out, fixture, olt, manifest, doc, catalog, basis):
    if SEED in {olt.SEED, *olt.REPLICATES}:
        raise ValueError("the confirmation seed must be independent of the frozen study")
    work.mkdir()
    with TemporaryDirectory(prefix="source-design-", dir=work) as temporary:
        reference = Path(temporary) / "inputs"
        load_reference("prepare").prepare(fixture, reference)
        plan = json.loads((reference / "plan.json").read_bytes())
        shutil.copyfile(reference / "family.ped", work / "family.ped")
        for c in CHROMOSOMES:
            name = f"chr{c:02}"
            (work / name).mkdir()
            shutil.copyfile(reference / name / "chrom.map", work / name / "chrom.map")

    metadata = json.loads((fixture / "result.json").read_bytes())["provenance"]
    mask_reference = plan.pop("manifest_sha256")
    plan["cohorts"] = {}
    indices = {rsid: i for i, rsid in enumerate(catalog)}
    for arm in manifest["scenarios"]:
        arm_id = arm["id"]
        if arm_id not in ARMS:
            continue
        observation = olt.realize(SEED, arm, doc, catalog, basis)
        if len(observation) != ARMS[arm_id] or plan["target"] in observation:
            raise ValueError("unexpected observer count or target genotype present")
        observed_file = olt.geno_file(observation)
        if observed_file == olt.geno_file({name: basis[name] for name in observation}):
            raise ValueError("confirmation accidentally retained original genotypes")
        missing = []
        for name, dosage in observation.items():
            original_mask = bytes(v == 9 for v in basis[name])
            if bytes(v == 9 for v in dosage) != original_mask:
                raise ValueError("changed observer missingness")
            missing.append({"id": name, "missingness_sha256": sha(original_mask)})
        plan["cohorts"][arm_id] = {
            "seed": SEED,
            "ids": list(observation),
            "all_marker_observed_sha256": sha(observed_file),
            "observer_missingness": missing,
        }
        for c in CHROMOSOMES:
            info = plan["chromosomes"][str(c)]
            indexed = [indices[rsid] for rsid in info["rsids"]]
            encoded = olt.geno_file({name: bytes(row[i] for i in indexed) for name, row in observation.items()})
            (work / f"chr{c:02}" / f"{arm_id}.geno").write_bytes(encoded)
            info["genotypes"][arm_id] = sha(encoded)

    if set(plan["cohorts"]) != set(ARMS):
        raise ValueError("missing cohort")
    provenance = {
        "seed": SEED,
        "prospective_protocol_sha256": sha((HERE / "PROTOCOL.md").read_bytes()),
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "reference_prepare_sha256": sha((REFERENCE / "prepare.py").read_bytes()),
        "reference_fit_sha256": sha((REFERENCE / "fit.py").read_bytes()),
        "reference_assay_manifest_sha256": mask_reference,
        "reference_catalog_sha256": manifest["catalog"]["sha256"],
        "reference_comparison_mask_sha256": metadata["comparison_mask_sha256"],
        "target": plan["target"],
        "family_ped_sha256": plan["family_ped_sha256"],
        "cohorts": plan["cohorts"],
        "chromosomes": plan["chromosomes"],
    }
    # The fixed fit labels the manifest checksum generically. It points to this
    # fresh observer manifest, whose reference fields distinguish inherited design.
    plan["manifest_sha256"] = write_json(out / "fresh-input-manifest.json", provenance)
    write_json(work / "plan.json", plan)
    return provenance, plan["manifest_sha256"]


def read_frozen(out, provenance, manifest_sha, catalog):
    archive = out / "target_predictions.csv.gz"
    frozen = archive.read_bytes()
    receipt = json.loads((out / "receipts.json").read_bytes())
    if (
        receipt["manifest_sha256"] != manifest_sha
        or receipt["predictions_sha256"] != sha(frozen)
        or receipt["map_policy"] != "simulator_haldane_intervals"
        or receipt["cohorts"] != provenance["cohorts"]
    ):
        raise ValueError("the frozen predictions do not match the fresh input manifest")
    combos = {(arm, c, m) for arm in ARMS for c in CHROMOSOMES for m in METHODS}
    if {(r["arm"], r["chromosome"], r["method"]) for r in receipt["runs"]} != combos or len(receipt["runs"]) != len(combos):
        raise ValueError("unexpected freeze coverage")
    for run in receipt["runs"]:
        chrom = provenance["chromosomes"][str(run["chromosome"])]
        if run["observed_sha256"] != chrom["genotypes"][run["arm"]] or run["map_sha256"] != chrom["map_sha256"]:
            raise ValueError("frozen run does not match its fresh inputs")
    panels = defaultdict(dict)
    with gzip.open(archive, "rt") as source:
        for row in csv.DictReader(source):
            rsid = row["rsid"]
            panel = panels[row["arm"], row["method"]]
            if rsid in panel or int(row["chromosome"]) != catalog[rsid].chromosome:
                raise ValueError("duplicate or mismapped prediction")
            panel[rsid] = [float(row[f"p{i}"]) for i in (0, 1, 2)]
    if set(panels) != {(arm, m) for arm in ARMS for m in METHODS} or any(tuple(p) != tuple(catalog) for p in panels.values()):
        raise ValueError("incomplete prediction panels")
    return panels, receipt


def score_fresh(out, fixture, olt, manifest, doc, catalog, provenance, manifest_sha):
    panels, receipt = read_frozen(out, provenance, manifest_sha, catalog)

    # The original target is loaded only after the predictions are frozen to
    # recover the comparison mask. Truth dosages come from the new gene drop.
    mask = bytes(value != 9 for value in olt.comparison(fixture, manifest, catalog))
    if sha(mask) != provenance["reference_comparison_mask_sha256"] or sum(mask) != 2458:
        raise ValueError("unexpected target comparison mask")
    first, second = olt.genomes(doc, list(catalog.values()), SEED)[manifest["target_id"]]
    truth = bytes(a + b if keep else 9 for a, b, keep in zip(first, second, mask, strict=True))

    totals, by_chrom, pairs = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    for arm in ARMS:
        for (rsid, marker), actual in zip(catalog.items(), truth, strict=True):
            if actual == 9:
                continue
            calls = {}
            for method in METHODS:
                probs = panels[arm, method][rsid]
                state, call = olt.probability_call(probs)
                calls[method] = state, call
                for counts in (totals[arm, method], by_chrom[arm, method, marker.chromosome]):
                    counts["n"] += 1
                    olt.tally(counts, state, call, actual)
                    counts["argmax_correct"] += int(probs.index(max(probs)) == actual)
                    counts["ties"] += int(probs.count(max(probs)) > 1)
            base, base_g = calls["single"]
            multi, multi_g = calls["multi"]
            pair = pairs[arm]
            if base == multi == "complete":
                pair["both_complete"] += 1
                pair["both_complete_agree"] += int(base_g == multi_g)
                pair["both_complete_disagree"] += int(base_g != multi_g)
            elif base == "complete":
                pair["lost"] += 1
                pair["lost_correct"] += int(base_g == actual)
            elif multi == "complete":
                pair["gained"] += 1
                pair["gained_correct"] += int(multi_g == actual)

    summary = {
        "seed": SEED,
        "threshold": 0.90,
        "new_masked_target_dosages_sha256": sha(truth),
        "comparison_mask_sha256": sha(mask),
        "fresh_input_manifest_sha256": manifest_sha,
        "frozen_predictions_sha256": receipt["predictions_sha256"],
        "whole_panel": [
            {"arm": arm, "method": method, **{k: counts[k] for k in FIELDS}}
            for (arm, method), counts in totals.items()
        ],
        "paired_single_vs_multilocus": [
            {"arm": arm, **{k: counts[k] for k in PAIR_FIELDS}}
            for arm, counts in pairs.items()
        ],
    }
    write_json(out / "summary.json", summary)
    with (out / "per_chromosome.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["arm", "method", "chromosome", *FIELDS])
        for (arm, method, chromosome), counts in sorted(by_chrom.items()):
            writer.writerow([arm, method, chromosome, *(counts[k] for k in FIELDS)])
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    fixture, work, out = (p.resolve() for p in (args.fixture, args.work, args.out))
    out.mkdir(parents=True, exist_ok=True)
    if (out / "target_predictions.csv.gz").exists():
        raise ValueError("use a fresh checkpoint output directory")
    sys.path.insert(0, str(fixture))
    import experiment as olt

    manifest, doc, catalog, basis = olt.inputs(fixture)
    provenance, manifest_sha = prepare_fresh(work, out, fixture, olt, manifest, doc, catalog, basis)
    load_reference("fit").fit(work, out)
    score_fresh(out, fixture, olt, manifest, doc, catalog, provenance, manifest_sha)


if __name__ == "__main__":
    main()
