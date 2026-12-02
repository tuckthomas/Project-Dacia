"""Prepare paired cohorts, run an externally installed AlphaPeel, and score withheld synthetic truth."""

import argparse
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys

TARGET = "synthetic-vlad-iii"
SON1 = "synthetic-mihnea-cel-rau"
SON2 = "synthetic-vlad-son"
SON3 = "hypothetical-third-child"
MOM1, MOM2, MOM3 = ("unlisted-mother-of-" + child for child in (SON1, SON2, SON3))
ARMS = {
    "baseline": (),
    "child3": (SON3,),
    "mother1": (MOM1,),
    "mother2": (MOM2,),
    "mothers": (MOM1, MOM2),
    "mother1_child3": (MOM1, SON3),
}
SEEDS = (1476, *range(22001, 22013))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_matrix(path, cast=int):
    with path.open() as f:
        return {k: list(map(cast, values)) for k, *values in (row.split() for row in f)}


def dosages(model, person, vendor, markers, pair):
    data, _ = model.report(person, vendor, markers, pair)
    rows = csv.reader(
        (r for r in data.decode().splitlines() if not r.startswith("#")),
        delimiter="\t" if vendor == "ancestry" else ",",
    )
    next(rows)
    bases = {rs: "".join(cols) for rs, chrom, pos, *cols in rows}
    return [
        9 if bases.get(m.rsid, "--") in ("--", "00") else bases[m.rsid].count(m.alt)
        for m in markers
    ]


def pedigree_text(ped):
    edges = {p["id"]: {} for p in ped["persons"]}
    for edge in ped["relationships"]:
        if edge["status"] == "supported" and edge["kind"] == "biological":
            edges[edge["child_id"]][edge["parent_role"]] = edge["parent_id"]
    rows = []
    for child, parents in edges.items():
        if parents:
            for role in ("father", "mother"):
                if role not in parents:
                    placeholder = f"unlisted-{role}-of-{child}"
                    parents[role] = placeholder
                    rows.append(f"{placeholder} 0 0")
        rows.append(
            f"{child} {parents.get('father', '0')} {parents.get('mother', '0')}"
        )
    rows.extend([f"{MOM3} 0 0", f"{SON3} {TARGET} {MOM3}"])
    return "\n".join(rows) + "\n"


def prepare(args):
    sys.path.insert(0, str(args.repo / "scripts"))
    import generate_wallachian_dna as model

    fixture = args.repo / "fixtures/synthetic/wallachia"
    manifest = json.loads((fixture / "manifest.json").read_text())
    assert manifest["pedigree_sha256"] == sha(fixture / "pedigree.json")
    assert manifest["catalog"]["sha256"] == sha(fixture / "markers.tsv")
    markers = model.read_markers((fixture / "markers.tsv").read_bytes())
    pedigree_bytes = (fixture / "pedigree.json").read_bytes()
    target, parents, order = model.supported_pedigree(pedigree_bytes)
    observed = manifest["observed_cohort"]
    assert (
        target == TARGET
        and TARGET not in observed["person_ids"]
        and len(observed["person_ids"]) == 18
    )
    args.work.mkdir(exist_ok=True, parents=True)
    (args.work / "family.ped").write_text(pedigree_text(json.loads(pedigree_bytes)))
    (args.work / "markers.tsv").write_bytes((fixture / "markers.tsv").read_bytes())
    for seed in SEEDS:
        model.SEED = seed
        folder = args.work / str(seed)
        folder.mkdir(exist_ok=True)
        haps = model.simulate(parents, order, markers)
        rng = model.stream("locus-frequencies")
        freq = [0.2 + 0.6 * rng.random() for _ in markers]
        for child, mom in ((SON1, MOM1), (SON2, MOM2), (SON3, MOM3)):
            haps[mom] = model.founder_haplotypes("unlisted-parent-of/" + child, freq)
        switches = model.switch_probabilities(markers)
        haps[SON3] = (
            model.meiosis(haps[TARGET], TARGET, SON3, switches),
            model.meiosis(haps[MOM3], "unlisted-parent-of/" + SON3, SON3, switches),
        )
        calls = {}
        for p, path in zip(
            observed["person_ids"], observed["input_files"], strict=True
        ):
            vendor = Path(path).parent.name
            calls[p] = dosages(model, p, vendor, markers, haps[p])
            if seed == 1476:
                assert (
                    model.report(p, vendor, markers, haps[p])[0]
                    == (fixture / path).read_bytes()
                )
        for person in (SON3, MOM1, MOM2):
            calls[person] = dosages(model, person, "myheritage", markers, haps[person])
        for arm, extra in ARMS.items():
            ids = [*observed["person_ids"], *extra]
            with (folder / f"{arm}.geno").open("w") as f:
                for p in ids:
                    f.write(p + " " + " ".join(map(str, calls[p])) + "\n")
        assays = [
            dosages(model, TARGET, vendor, markers, haps[TARGET])
            for vendor in model.VENDORS
        ]
        truth = []
        for a, b in zip(*assays, strict=True):
            assert a == 9 or b == 9 or a == b
            truth.append(a if a != 9 else b)
        (folder / "comparison.txt").write_text(
            TARGET + " " + " ".join(map(str, truth)) + "\n"
        )
    print("Prepared", len(SEEDS) * len(ARMS), "masked genotype matrices.")


def infer(args):
    from tinypeel.tinypeel import main as alphapeel
    from importlib.metadata import version

    if version("AlphaPeel") != "1.4.0":
        raise ValueError("Replay requires AlphaPeel 1.4.0")
    for seed in SEEDS:
        folder = args.work / str(seed)
        for arm in ARMS:
            out = folder / arm
            cmd = [
                "-ped_file",
                str(args.work / "family.ped"),
                "-geno_file",
                str(out) + ".geno",
                "-method",
                "single",
                "-n_cycle",
                "5",
                "-geno_prob",
                "-no_dosage",
                "-out_digits",
                "6",
                "-out_file",
                str(out),
            ]
            with (
                (folder / f"{arm}.log").open("w") as log,
                redirect_stdout(log),
                redirect_stderr(log),
            ):
                alphapeel(cmd)
            raw = folder / f"{arm}.geno_prob.txt"
            with raw.open() as f:
                target_rows = [
                    line for line in f if line.split(maxsplit=1)[0] == TARGET
                ]
            assert len(target_rows) == 3
            (folder / f"{arm}.prob.tsv").write_text("".join(target_rows))
            raw.unlink()
        print(f"Finished {seed}", flush=True)


def direct_evidence(kids):
    # A dosage of 0, 1 or 2 permits transmission of REF, either, or ALT.
    permitted = ({0}, {0, 1}, {1})
    candidates = set(range(3))
    for child, mother in kids:
        if child == 9:
            continue
        maternal = {0, 1} if mother == 9 else permitted[mother]
        candidates &= {
            dad
            for dad in range(3)
            if any(x + y == child for x in permitted[dad] for y in maternal)
        }
    if not candidates:
        raise ValueError("Incompatible synthetic observations")
    if len(candidates) == 1:
        return "both", next(iter(candidates))
    if 2 not in candidates:
        return "one_ref", None
    if 0 not in candidates:
        return "one_alt", None
    return "unresolved", None


def score(args):
    args.results.mkdir(exist_ok=True, parents=True)
    with (args.work / "markers.tsv").open() as f:
        markers = list(csv.DictReader(f, delimiter="\t"))
    n = len(markers)
    summaries = []
    output = args.results / "site_evidence.csv.gz"
    with gzip.open(output, "wt", newline="") as f:
        sites = csv.writer(f)
        sites.writerow(
            [
                "seed",
                "arm",
                "rsid",
                "ref",
                "alt",
                "truth_alt_dosage",
                "prob_0",
                "prob_1",
                "prob_2",
                "called_at_0.90_alt_dosage",
                "direct_evidence",
                "direct_known_letters",
                "display_status",
            ]
        )
        for seed in SEEDS:
            folder = args.work / str(seed)
            truth = read_matrix(folder / "comparison.txt")[TARGET]
            baseline = read_matrix(folder / "baseline.geno")
            for arm in ARMS:
                summaries.append(
                    score_arm(folder, arm, seed, n, markers, truth, baseline, sites)
                )
    with (args.results / "by_seed.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=summaries[0].keys())
        writer.writeheader()
        writer.writerows(summaries)


def score_arm(folder, arm, seed, n, markers, truth, baseline, sites):
    observed = read_matrix(folder / f"{arm}.geno")
    assert set(observed) == set(baseline) | set(ARMS[arm]) and TARGET not in observed
    assert all(observed[p] == a for p, a in baseline.items())
    missing = [9] * n
    family = [
        (observed.get(k, missing), observed.get(m, missing))
        for k, m in ((SON1, MOM1), (SON2, MOM2), (SON3, MOM3))
    ]
    with (folder / f"{arm}.prob.tsv").open() as f:
        prob = [list(map(float, r.split()[1:])) for r in f]
    assert len(prob) == 3 and all(len(p) == n for p in prob) and len(truth) == n
    results = Counter()
    for i, (p, y, m) in enumerate(zip(zip(*prob), truth, markers, strict=True)):
        assert all(0 <= v <= 1 for v in p) and abs(sum(p) - 1) < 0.00002
        if y == 9:
            continue
        results["scorable"] += 1
        pred = p.index(max(p))
        accepted = max(p) >= 0.90
        results["correct_max"] += pred == y
        results["calls"] += int(accepted)
        results["correct_calls"] += int(accepted and pred == y)
        evidence, dosage = direct_evidence((k[i], mom[i]) for k, mom in family)
        status = {
            "both": "direct_complete",
            "one_alt": "direct_partial",
            "one_ref": "direct_partial",
            "unresolved": "unresolved",
        }[evidence]
        alphabet = [m["ref"], m["alt"]]
        if evidence == "both":
            letters = "".join([alphabet[0]] * (2 - dosage) + [alphabet[1]] * dosage)
            assert y == dosage
            results["direct_full"] += 1
        elif evidence.startswith("one_"):
            is_alt = evidence == "one_alt"
            letters = alphabet[is_alt]
            assert y in ((1, 2) if is_alt else (0, 1))
            results["direct_partial"] += 1
        else:
            letters = ""
            results["direct_neither"] += 1
        if status != "direct_complete" and accepted:
            status = "model_complete"
        results["display_" + status] += 1
        sites.writerow(
            [
                seed,
                arm,
                m["rsid"],
                *alphabet,
                y,
                *p,
                pred if accepted else "",
                evidence,
                letters,
                status,
            ]
        )
    assert (
        results["direct_full"] + results["direct_partial"] + results["direct_neither"]
        == results["scorable"]
    )
    fields = (
        "scorable",
        "correct_max",
        "calls",
        "correct_calls",
        "direct_full",
        "direct_partial",
        "direct_neither",
        "display_direct_complete",
        "display_model_complete",
        "display_direct_partial",
        "display_unresolved",
    )
    return {"seed": seed, "arm": arm, **{k: results[k] for k in fields}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "infer", "score"])
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    {"prepare": prepare, "infer": infer, "score": score}[args.stage](args)
