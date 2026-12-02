"""Fit and score preregistered linked-marker comparisons for the Rhédey fixture."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import importlib.util
import io
from itertools import accumulate
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
FITTER_SHA256 = "5f886e3709b98b74e211734bfae11ebb52322c3b01981194dcbe1197cc59723b"
OLT_MAPS_SHA256 = "21d1a30b4dccdfcf37b55e89a04b8d97e8029ed634e05a8737573c86edb76f4e"
SEEDS = (1476, 1477, 1478)
ARMS = {"children_only": 3, "add_coparent": 4, "add_target_parents": 6}
METHODS = ("single", "multi")
CHROMS = range(1, 23)
SCALE = 100_000_000
FIELDS = ("n", "complete", "complete_correct", "one_copy", "one_copy_correct", "none", "argmax_correct", "ties")
PAIRS = ("both_complete", "both_complete_agree", "both_complete_disagree", "gained", "gained_correct", "lost", "lost_correct")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    data = (json.dumps(value, indent=2) + "\n").encode()
    path.write_bytes(data)
    return sha(data)


def fitter_path(supplied):
    if supplied is not None:
        return supplied.resolve(strict=True)
    for path in (
        HERE.parent / "olt/multilocus/fit.py",
        HERE.parents[1] / "olt-engine-comparison/multilocus/fit.py",
    ):
        if path.is_file():
            return path
    raise ValueError("provide the pinned Olt fit.py using --shared-fitter")


def load_fitter(path):
    if sha(path.read_bytes()) != FITTER_SHA256:
        raise ValueError("shared fitter differs from the version used in the matched-map trial")
    spec = importlib.util.spec_from_file_location("matched_fitter", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def simulate(generator, pedigree, marker_objects, seed):
    _, parents, order = generator.supported_pedigree(pedigree)
    original = generator.SEED
    generator.SEED = seed
    try:
        return generator.simulate(parents, order, marker_objects)
    finally:
        generator.SEED = original


def chromosome_maps(generator, marker_objects):
    maps = {}
    for c in CHROMS:
        local = [m for m in marker_objects if m.chromosome == c]
        reset, *switch = generator.switch_probabilities(local)
        if reset is not None or len(switch) != 111:
            raise ValueError("expected 112 linked markers on each autosome")
        coords = [1 + round(value * SCALE) for value in accumulate(switch, initial=0.0)]
        encoded = "".join(f"{m.rsid} {c} {pos}\n" for m, pos in zip(local, coords, strict=True)).encode()
        maps[c] = (encoded, {
            "physical_positions": [m.position for m in local],
            "rsids": [m.rsid for m in local],
            "r": switch,
            "rec_length": (coords[-1] - coords[0]) / SCALE,
            "map_sha256": sha(encoded),
        })
    ordered_hashes = "".join(f"chr{c:02} {info['map_sha256']}\n" for c, (_, info) in maps.items()).encode("ascii")
    if sha(ordered_hashes) != OLT_MAPS_SHA256:
        raise ValueError("matched maps differ from the original Olt maps")
    return maps


def masked_observations(generator, pedigree, marker_objects, basis, seed):
    if seed == SEEDS[0]:
        return basis
    haplotypes = simulate(generator, pedigree, marker_objects, seed)
    observed = {}
    for name, row in basis.items():
        first, second = haplotypes[name]
        observed[name] = {
            m.rsid: first[i] + second[i] for i, m in enumerate(marker_objects)
            if row.get(m.rsid, 9) != 9
        }
    return observed


def prepare_seed(work, destination, study, manifest, pedigree_text, markers, basis, observations, maps, seed, provenance):
    work.mkdir()
    destination.mkdir()
    (work / "family.ped").write_bytes(pedigree_text)
    observed_hashes = {}
    cohorts = {}
    for arm in manifest["scenarios"]:
        arm_id = arm["id"]
        ids = [item["id"] for item in arm["observed"]]
        if len(ids) != ARMS[arm_id] or manifest["target_id"] in ids:
            raise ValueError("target or unexpected observer set")
        complete = study.genotype_text(arm, markers, observations).encode()
        observation_sha = sha(complete)
        if seed != SEEDS[0] and observation_sha == sha(study.genotype_text(arm, markers, basis).encode()):
            raise ValueError("fresh observer genotypes unexpectedly identical to the published genome")
        mask_hashes = {}
        for who in ids:
            source = bytes(basis[who].get(rs, 9) == 9 for rs in markers)
            new = bytes(observations[who].get(rs, 9) == 9 for rs in markers)
            if source != new:
                raise ValueError("observer missingness changed")
            mask_hashes[who] = sha(new)
        cohorts[arm_id] = {"seed": seed, "ids": ids, "observed_sha256": observation_sha, "observer_mask_sha256": mask_hashes}
        observed_hashes[arm_id] = {}

    plan = {"target": manifest["target_id"], "family_ped_sha256": sha(pedigree_text), "cohorts": cohorts, "chromosomes": {}}
    for c, (encoded, info) in maps.items():
        folder = work / f"chr{c:02}"
        folder.mkdir()
        (folder / "chrom.map").write_bytes(encoded)
        chromosome_hashes = {}
        for arm in manifest["scenarios"]:
            arm_id = arm["id"]
            data = study.genotype_text(arm, info["rsids"], observations).encode()
            chromosome_hashes[arm_id] = sha(data)
            observed_hashes[arm_id][str(c)] = sha(data)
            (folder / f"{arm_id}.geno").write_bytes(data)
        plan["chromosomes"][str(c)] = {**info, "genotypes": chromosome_hashes}
    manifest_sha = write_json(destination / "input-manifest.json", {
        "seed": seed, "reference_manifest_sha256": provenance["manifest_sha256"],
        "reference_catalog_sha256": provenance["catalog_sha256"], "target": plan["target"],
        "pedigree_sha256": plan["family_ped_sha256"], "cohorts": cohorts,
        "per_chromosome_observed_sha256": observed_hashes,
        "per_chromosome_matched_map_sha256": {str(c): info["map_sha256"] for c, (_, info) in maps.items()},
    })
    write_json(work / "plan.json", {**plan, "manifest_sha256": manifest_sha})


def read_frozen(destination, catalog, seed):
    frozen = destination / "target_predictions.csv.gz"
    receipt = json.loads((destination / "receipts.json").read_bytes())
    input_file = destination / "input-manifest.json"
    design = json.loads(input_file.read_bytes())
    if (
        design["seed"] != seed or receipt["manifest_sha256"] != sha(input_file.read_bytes())
        or receipt["predictions_sha256"] != sha(frozen.read_bytes())
        or receipt["cohorts"] != design["cohorts"] or receipt["map_policy"] != "simulator_haldane_intervals"
    ):
        raise ValueError("freeze does not identify the actual fit inputs")
    needed = {(a, c, m) for a in ARMS for c in CHROMS for m in METHODS}
    if len(receipt["runs"]) != len(needed) or {(r["arm"], r["chromosome"], r["method"]) for r in receipt["runs"]} != needed:
        raise ValueError("unexpected fit coverage")
    for run in receipt["runs"]:
        c = str(run["chromosome"])
        if (run["observed_sha256"] != design["per_chromosome_observed_sha256"][run["arm"]][c]
                or run["map_sha256"] != design["per_chromosome_matched_map_sha256"][c]
                or not run["max_abs_switch_error"] < 1e-7):
            raise ValueError("fit hashes or transition check differ")

    panels = defaultdict(dict)
    with gzip.open(frozen, "rt") as source:
        for row in csv.DictReader(source):
            rsid = row["rsid"]
            panel = panels[row["arm"], row["method"]]
            if rsid in panel or int(row["chromosome"]) != catalog[rsid].chromosome:
                raise ValueError("duplicate or mismapped prediction")
            panel[rsid] = [float(row[f"p{i}"]) for i in range(3)]
    if set(panels) != {(a, m) for a in ARMS for m in METHODS} or any(tuple(p) != tuple(catalog) for p in panels.values()):
        raise ValueError("incomplete prediction panel")
    return panels, receipt


def published_mask(study, fixture, manifest, markers):
    target = next(sample for sample in manifest["samples"] if sample["person_id"] == manifest["target_id"])
    reports = [study.read_calls(fixture, file, markers) for file in target["files"].values()]
    truth = []
    for rs in markers:
        called = {report.get(rs, 9) for report in reports} - {9}
        if len(called) > 1:
            raise ValueError("published target assays disagree")
        truth.append(next(iter(called), 9))
    return bytes(truth)


def insert_published(panels, fixture, catalog, provenance):
    archive = (fixture / "target_predictions.csv.gz").read_bytes()
    if sha(archive) != provenance["predictions_sha256"]:
        raise ValueError("published prediction hash differs")
    rows = list(csv.DictReader(io.StringIO(gzip.decompress(archive).decode("ascii"))))
    if [row["rsid"] for row in rows] != list(catalog):
        raise ValueError("published marker order differs")
    for arm in ARMS:
        panels[arm, "published_single"] = {
            row["rsid"]: [float(row[f"{arm}.default.p{i}"]) for i in range(3)] for row in rows
        }


def score(study, seed, catalog, panels, truth):
    totals, by_chrom, pairs = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    methods = ("published_single", *METHODS) if seed == SEEDS[0] else METHODS
    comparisons = [("single", "multi")]
    if seed == SEEDS[0]:
        comparisons.extend([("published_single", "single"), ("published_single", "multi")])
    for arm in ARMS:
        for (rsid, marker), actual in zip(catalog.items(), truth, strict=True):
            if actual == 9:
                continue
            calls = {}
            for method in methods:
                probs = panels[arm, method][rsid]
                state, call = study.probability_call(probs)
                calls[method] = state, call
                for counts in (totals[arm, method], by_chrom[arm, method, marker.chromosome]):
                    counts["n"] += 1
                    study.tally(counts, state, call, actual)
                    counts["argmax_correct"] += int(probs.index(max(probs)) == actual)
                    counts["ties"] += int(probs.count(max(probs)) > 1)
            for base, test in comparisons:
                before, g0 = calls[base]
                after, g1 = calls[test]
                pair = pairs[arm, base, test]
                if before == after == "complete":
                    pair["both_complete"] += 1
                    pair["both_complete_agree"] += int(g0 == g1)
                    pair["both_complete_disagree"] += int(g0 != g1)
                elif before == "complete":
                    pair["lost"] += 1
                    pair["lost_correct"] += int(g0 == actual)
                elif after == "complete":
                    pair["gained"] += 1
                    pair["gained_correct"] += int(g1 == actual)
    return totals, by_chrom, pairs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fixture", required=True, type=Path)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--shared-fitter", type=Path, help="override the path of the exact pinned Olt fit.py")
    args = p.parse_args()
    fixture, work, out = (x.resolve() for x in (args.fixture, args.work, args.out))
    sys.path[:0] = [str(fixture), str(fixture.parents[2] / "scripts")]
    import study
    import generate_wallachian_dna as generator

    manifest_bytes = (fixture / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    pedigree = (fixture / "pedigree.json").read_bytes()
    marker_data = (fixture / "markers.tsv").read_bytes()
    if (
        manifest["synthetic"] is not True or manifest["seed"] != SEEDS[0]
        or manifest["target_id"] != "synthetic-claudine-rhedey"
        or sha(pedigree) != manifest["pedigree_sha256"] or sha(marker_data) != manifest["catalog"]["sha256"]
        or {arm["id"] for arm in manifest["scenarios"]} != set(ARMS)
    ):
        raise ValueError("fixture provenance differs from the specified comparison")
    markers = {m["rsid"]: m for m in csv.DictReader(io.StringIO(marker_data.decode("ascii")), delimiter="\t")}
    marker_objects = generator.read_markers(marker_data)
    catalog = {m.rsid: m for m in marker_objects}
    basis = study.load_observers(fixture, manifest, markers)
    pedigree_encoded = study.pedigree_text(json.loads(pedigree)).encode()
    provenance = {"manifest_sha256": sha(manifest_bytes), "catalog_sha256": sha(marker_data)}
    maps = chromosome_maps(generator, marker_objects)
    work.mkdir()
    out.mkdir(parents=True, exist_ok=True)
    shared_fitter = fitter_path(args.shared_fitter)
    fitter = load_fitter(shared_fitter)
    for seed in SEEDS:
        print(f"Fitting gene-drop seed {seed}", flush=True)
        relative = f"seed-{seed}"
        observations = masked_observations(generator, pedigree, marker_objects, basis, seed)
        prepare_seed(work / relative, out / relative, study, manifest, pedigree_encoded, markers, basis, observations, maps, seed, provenance)
        fitter.fit(work / relative, out / relative)

    frozen = {seed: read_frozen(out / f"seed-{seed}", catalog, seed) for seed in SEEDS}
    result_bytes = (fixture / "result.json").read_bytes()
    result = json.loads(result_bytes)
    published = result["provenance"]
    if sha(manifest_bytes) != published["manifest_sha256"] or result["threshold"] != 0.90:
        raise ValueError("published study provenance differs")
    base_receipt = frozen[SEEDS[0]][1]
    for arm in ARMS:
        recorded = next(row for row in published["runs"] if row["scenario"] == arm and row["setting"] == "default")
        if recorded["observed_genotypes_sha256"] != base_receipt["cohorts"][arm]["observed_sha256"] or recorded["pedigree_sha256"] != base_receipt["pedigree_sha256"]:
            raise ValueError("published input receipt differs from the regeneration")
    published_truth = published_mask(study, fixture, manifest, markers)
    mask = bytes(g != 9 for g in published_truth)
    if sum(mask) != 2454 or sum(mask) != result["truth_scorable_loci"]:
        raise ValueError("validation mask differs from the published 2,454 positions")
    summary = {
        "seeds": SEEDS, "threshold": 0.90, "truth_mask_sha256": sha(mask),
        "published_result_sha256": sha(result_bytes),
        "published_prediction_sha256": published["predictions_sha256"],
        "protocol_sha256": sha((HERE / "PROTOCOL.md").read_bytes()),
        "runner_sha256": sha(Path(__file__).read_bytes()),
        "fixed_fitter_sha256": sha(shared_fitter.read_bytes()),
        "olt_matched_map_hash_list_sha256": OLT_MAPS_SHA256,
        "simulator_sha256": sha(Path(generator.__file__).read_bytes()),
        "comparison": [],
    }
    with (out / "per_chromosome.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["seed", "arm", "method", "chromosome", *FIELDS])
        for seed in SEEDS:
            panels, receipt = frozen[seed]
            first, second = simulate(generator, pedigree, marker_objects, seed)[manifest["target_id"]]
            truth = bytes(a + b if keep else 9 for a, b, keep in zip(first, second, mask, strict=True))
            if seed == SEEDS[0]:
                if truth != published_truth:
                    raise ValueError("published target does not match the pinned simulator")
                insert_published(panels, fixture, catalog, published)
            elif truth == published_truth:
                raise ValueError("fresh target truth unexpectedly identical")
            totals, by_chrom, pairs = score(study, seed, catalog, panels, truth)
            for arm, method, chromosome in sorted(by_chrom):
                writer.writerow([seed, arm, method, chromosome, *(by_chrom[arm, method, chromosome][k] for k in FIELDS)])
            if seed == SEEDS[0]:
                for scenario in result["scenarios"]:
                    expected = scenario["alpha"]["default"]
                    count = totals[scenario["id"], "published_single"]
                    if any(count[f] != expected[f] for f in FIELDS if f not in ("argmax_correct", "n")) or count["argmax_correct"] != expected["maximum_correct"]:
                        raise ValueError("published headline does not reproduce")
            row = {
                "seed": seed, "predictions_sha256": receipt["predictions_sha256"],
                "input_manifest_sha256": receipt["manifest_sha256"], "masked_truth_sha256": sha(truth),
                "whole_panel": [{"arm": arm, "method": method, **{k: c[k] for k in FIELDS}} for (arm, method), c in totals.items()],
                "paired": [{"arm": arm, "reference": base, "comparison": test, **{k: c[k] for k in PAIRS}} for (arm, base, test), c in pairs.items()],
            }
            summary["comparison"].append(row)
    write_json(out / "summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
