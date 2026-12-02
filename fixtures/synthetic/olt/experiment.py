"""Run the fictional Olt study with external AlphaPeel or re-score frozen target panels."""

import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from generate import (
    HERE,
    REPLICATES,
    ROOT,
    SEED,
    compress,
    digest,
    genomes,
    json_bytes,
    read_markers,
)

sys.path.insert(0, str(ROOT / "fixtures/synthetic/transylvania"))
from study import MODES, STATES, direct_call, pedigree_text, probability_call, tally


def calls(fixture, file, catalog):
    blob = (fixture / file["path"]).read_bytes()
    if digest(blob) != file["sha256"]:
        raise ValueError(f"changed report {file['path']}")
    data = gzip.decompress(blob).decode("ascii")
    rows = csv.reader(
        (s for s in data.splitlines() if not s.startswith("#")),
        delimiter="," if file["path"].endswith(".csv.gz") else "\t",
    )
    next(rows)
    values = {}
    for rs, chrom, pos, *alleles in rows:
        m = catalog[rs]
        if rs in values or int(chrom) != m.chromosome or int(pos) != m.position:
            raise ValueError("duplicate marker or position mismatch")
        value = "".join(alleles)
        if value in ("00", "--"):
            values[rs] = 9
        else:
            if len(value) != 2 or not set(value) <= {m.ref, m.alt}:
                raise ValueError("invalid simulated genotype")
            values[rs] = value.count(m.alt)
    return bytes(values.get(rs, 9) for rs in catalog)


def inputs(fixture):
    manifest = json.loads((fixture / "manifest.json").read_bytes())
    ped = (fixture / "pedigree.json").read_bytes()
    markers = (fixture / "markers.tsv").read_bytes()
    if (
        not manifest["fictional_people"]
        or digest(ped) != manifest["pedigree_sha256"]
        or digest(markers) != manifest["catalog"]["sha256"]
    ):
        raise ValueError("changed simulation inputs")
    catalog = {m.rsid: m for m in read_markers(markers)}
    observed = {}
    assay = {}
    prior = set()
    for arm in manifest["scenarios"]:
        ids = [item["id"] for item in arm["observed"]]
        if (
            not prior < set(ids)
            or len(ids) != len(set(ids))
            or manifest["target_id"] in ids
        ):
            raise ValueError("target, duplicates or non-nested cohorts")
        prior = set(ids)
        for item in arm["observed"]:
            who = item["id"]
            if who in assay and assay[who] != item["sha256"]:
                raise ValueError("assay changed within nested arms")
            if who not in observed:
                observed[who] = calls(fixture, item, catalog)
                assay[who] = item["sha256"]
    return manifest, json.loads(ped), catalog, observed


def cases(manifest):
    for arm in manifest["scenarios"]:
        yield SEED, arm
    rich = next(a for a in manifest["scenarios"] if a["id"] == "rich_extended")
    for seed in REPLICATES:
        yield seed, rich


def realize(seed, arm, doc, catalog, basis):
    ids = [p["id"] for p in arm["observed"]]
    if seed == SEED:
        return {p: basis[p] for p in ids}
    # Only observer genotypes are exported to the inference workspace.
    all_copies = genomes(doc, list(catalog.values()), seed)
    observation = {}
    for p in ids:
        a, b = all_copies[p]
        observation[p] = bytes(
            9 if mask == 9 else x + y for mask, x, y in zip(basis[p], a, b, strict=True)
        )
    return observation


def geno_file(observed):
    table = b"0123456789"
    return b"".join(
        p.encode() + b" " + b" ".join(table[g : g + 1] for g in row) + b"\n"
        for p, row in observed.items()
    )


def key(seed, arm):
    return f"{seed}-{arm['id']}"


def prepare(work, fixture):
    manifest, doc, catalog, basis = inputs(fixture)
    (work / "family.ped").write_text(pedigree_text(doc))
    plan = {
        "target": manifest["target_id"],
        "marker_count": len(catalog),
        "variants": MODES,
        "cases": [],
    }
    for seed, arm in cases(manifest):
        observation = realize(seed, arm, doc, catalog, basis)
        case = key(seed, arm)
        out = work / case
        out.mkdir()
        (out / "observed.geno").write_bytes(geno_file(observation))
        plan["cases"].append(
            {"key": case, "seed": seed, "scenario": arm["id"], "ids": list(observation)}
        )
    (work / "plan.json").write_bytes(json_bytes(plan))


def freeze(work, fixture):
    manifest, _, catalog, _ = inputs(fixture)
    bundles = {}
    for kind in ("primary", "replicates"):
        selected = [
            (seed, a)
            for seed, a in cases(manifest)
            if (seed == SEED) == (kind == "primary")
        ]
        columns = {}
        for seed, arm in selected:
            prefix = arm["id"] if kind == "primary" else str(seed)
            for mode in MODES:
                rows = (
                    (work / key(seed, arm) / (mode + ".target.txt"))
                    .read_text()
                    .splitlines()
                )
                for dosage, row in enumerate(rows):
                    columns[f"{prefix}.{mode}.p{dosage}"] = row.split()
        out = io.StringIO(newline="")
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["rsid", *columns])
        writer.writerows(zip(catalog, *columns.values(), strict=True))
        bundles[kind] = compress(out.getvalue().encode())
    return bundles


def parse_panels(encoded):
    rows = csv.reader(io.StringIO(gzip.decompress(encoded).decode("ascii")))
    fields = next(rows)
    data = list(zip(*rows, strict=True))
    if len(fields) != len(data) or len(fields) != len(set(fields)):
        raise ValueError("malformed probability columns")
    return dict(zip(fields, data, strict=True))


def comparison(fixture, manifest, catalog):
    target = manifest["target_id"]
    sample = next(s for s in manifest["samples"] if s["person_id"] == target)
    arrays = [calls(fixture, f, catalog) for f in sample["files"].values()]
    union = []
    for values in zip(*arrays, strict=True):
        allowed = set(values) - {9}
        if len(allowed) > 1:
            raise ValueError("target assay discordance")
        union.append(next(iter(allowed), 9))
    return bytes(union)


COUNT_KEYS = ("complete", "complete_correct", "one_copy", "one_copy_correct", "none")
MODEL_KEYS = (
    *COUNT_KEYS,
    "maximum_correct",
    "ties",
    "direct_complete_among_calls",
    "direct_one_copy_among_calls",
    "direct_none_among_calls",
    "incompatible_complete",
)
STATE_LIST = {m: [g for g in STATES if m & (1 << g)] for m in range(1, 8)}
TARGET_STATES = {m: direct_call(allowed) for m, allowed in STATE_LIST.items()}
PREDICTIONS = {
    "primary": "target_predictions.csv.gz",
    "replicates": "replicate_predictions.csv.gz",
}


def score(fixture, bundles, receipts):
    from direct import PedigreeConstraints

    manifest, doc, catalog, basis = inputs(fixture)
    target = manifest["target_id"]
    solver = PedigreeConstraints(doc, target)
    target_union = comparison(fixture, manifest, catalog)
    indices = [i for i, val in enumerate(target_union) if val != 9]
    mask_sha = digest(bytes(v != 9 for v in target_union))
    result = {
        "schema_version": 1,
        "synthetic": True,
        "fictional_people": True,
        "seed": SEED,
        "target": manifest["target"],
        "assembly": manifest["assembly"],
        "primary_scenario": "rich_extended",
        "catalog_loci": len(catalog),
        "truth_scorable_loci": len(indices),
        "threshold": 0.90,
        "truth_policy": "Underlying simulated target genotypes on the fixed union of called target assay positions, scored only after freezing predictions.",
        "settings": {
            "engine": "AlphaPeel",
            "version": "1.4.0",
            "method": "single",
            "cycles": 5,
            "gp_decimals": 6,
            "default": "upstream founder-phase heuristic",
            "no_phase_founder": "only -no_phase_founder added",
            "argmax_tie": "lowest ALT dosage",
            "threads": 1,
            "wrapper_rng_seed": 100,
        },
        "provenance": {
            "pedigree_sha256": manifest["pedigree_sha256"],
            "catalog_sha256": manifest["catalog"]["sha256"],
            "manifest_sha256": digest((fixture / "manifest.json").read_bytes()),
            "protocol_sha256": digest((fixture / "PROTOCOL.md").read_bytes()),
            "comparison_mask_sha256": mask_sha,
            "predictions_file": PREDICTIONS["primary"],
            "predictions_sha256": digest(bundles["primary"]),
            "replicate_predictions_file": PREDICTIONS["replicates"],
            "replicate_predictions_sha256": digest(bundles["replicates"]),
            "packages": receipts["packages"],
            "python": receipts["python"],
            "runs": receipts["runs"],
        },
        "scenarios": [],
        "replicates": [],
    }
    data = {k: parse_panels(v) for k, v in bundles.items()}
    if any(tuple(catalog) != d["rsid"] for d in data.values()):
        raise ValueError("marker order differs")
    by_case = {(r["seed"], r["scenario"], r["setting"]): r for r in receipts["runs"]}
    if set(by_case) != {
        (s, a["id"], m) for s, a in cases(manifest) for m in MODES
    } or len(by_case) != len(receipts["runs"]):
        raise ValueError("missing, extra or duplicate engine receipt")
    hash_ped = digest(pedigree_text(doc).encode())
    latest_seed = None
    exposure_rows = []
    for seed, arm in cases(manifest):
        primary = seed == SEED
        if seed != latest_seed:
            a, b = genomes(doc, list(catalog.values()), seed)[target]
            truth = bytes(x + y for x, y in zip(a, b, strict=True))
            latest_seed = seed
            if primary and any(truth[i] != target_union[i] for i in indices):
                raise ValueError("simulated target differs from its public assay calls")
        observation = realize(seed, arm, doc, catalog, basis)
        hash_geno = digest(geno_file(observation))
        possible = solver.feasible(observation, len(catalog))
        direct = dict.fromkeys(COUNT_KEYS, 0)
        alpha = {mode: dict.fromkeys(MODEL_KEYS, 0) for mode in MODES}
        for i in indices:
            if truth[i] not in STATE_LIST[possible[i]]:
                raise ValueError("direct evidence excludes simulated target genotype")
            state, call = TARGET_STATES[possible[i]]
            tally(direct, state, call, truth[i])
        columns = data["primary" if primary else "replicates"]
        for mode in MODES:
            prefix = (arm["id"] if primary else str(seed)) + "." + mode
            strings = [columns[f"{prefix}.p{g}"] for g in STATES]
            hash_panel = digest(
                ("\n".join(" ".join(col) for col in strings) + "\n").encode()
            )
            receipt = by_case[seed, arm["id"], mode]
            if (
                hash_panel != receipt["target_panel_sha256"]
                or hash_geno != receipt["observed_genotypes_sha256"]
                or hash_ped != receipt["pedigree_sha256"]
            ):
                raise ValueError(
                    "mismatch between model inputs, target panel and receipts"
                )
            counts = alpha[mode]
            for i in indices:
                values = [float(col[i]) for col in strings]
                state, call = probability_call(values)
                tally(counts, state, call, truth[i])
                top = max(values)
                counts["maximum_correct"] += int(values.index(top) == truth[i])
                counts["ties"] += int(values.count(top) > 1)
                if state == "complete":
                    direct_state, _ = TARGET_STATES[possible[i]]
                    counts["direct_" + direct_state + "_among_calls"] += 1
                    counts["incompatible_complete"] += int(
                        call not in STATE_LIST[possible[i]]
                    )
        summary = {
            "id": arm["id"],
            "label": arm["label"],
            "n_observed": len(observation),
            "seed": seed,
            "truth_scorable_loci": len(indices),
            "direct": direct,
            "alpha": alpha,
        }
        if primary:
            summary["observed"] = arm["observed"]
            exposure_rows.append(possible)
            result["scenarios"].append(summary)
        else:
            summary["scenario"] = arm["id"]
            result["replicates"].append(summary)
    # Primary locus-level test keys and direct evidence for independent re-scoring.
    out = io.StringIO(newline="")
    table = csv.writer(out, lineterminator="\n")
    table.writerow(
        [
            "rsid",
            "comparison",
            "truth_alt_dosage",
            *[a["id"] + ".feasible_mask" for a in manifest["scenarios"]],
        ]
    )
    for i, rs in enumerate(catalog):
        table.writerow(
            [
                rs,
                int(target_union[i] != 9),
                "" if target_union[i] == 9 else target_union[i],
                *[p[i] for p in exposure_rows],
            ]
        )
    audit = compress(out.getvalue().encode())
    result["provenance"].update(
        {"direct_file": "direct_evidence.csv.gz", "direct_sha256": digest(audit)}
    )
    return json_bytes(result), audit


def publish_or_check(fixture, bundles, receipts, check):
    result, audit = score(fixture, bundles, receipts)
    files = {PREDICTIONS[k]: v for k, v in bundles.items()}
    files.update({"direct_evidence.csv.gz": audit, "result.json": result})
    for path, data in files.items():
        target = fixture / path
        if check:
            if target.read_bytes() != data:
                raise ValueError(f"published output differs at {path}")
        else:
            target.write_bytes(data)
    print(
        f"Verified {len(receipts['runs'])} model panels across nine genomes.",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=HERE)
    parser.add_argument(
        "--engine-python",
        type=Path,
        help="Python interpreter of operator-supplied AlphaPeel 1.4.0 environment",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="check computed outputs against the published study",
    )
    args = parser.parse_args()
    fixture = args.fixture.resolve()
    if args.engine_python:
        with tempfile.TemporaryDirectory(prefix="dacia-olt-fit-") as scratch:
            work = Path(scratch)
            prepare(work, fixture)
            # Preserve the venv interpreter entry point even if it is a symlink.
            python = args.engine_python.absolute()
            subprocess.run(
                [str(python), str(HERE / "fit.py"), str(work)],
                cwd=work,
                check=True,
                timeout=900,
            )
            bundles = freeze(work, fixture)
            receipts = json.loads((work / "receipts.json").read_bytes())
    elif args.check:
        bundles = {k: (fixture / v).read_bytes() for k, v in PREDICTIONS.items()}
        prov = json.loads((fixture / "result.json").read_bytes())["provenance"]
        receipts = {k: prov[k] for k in ("packages", "python", "runs")}
    else:
        parser.error("choose --engine-python or --check")
    publish_or_check(fixture, bundles, receipts, args.check)


if __name__ == "__main__":
    main()
