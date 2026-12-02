"""Audit the public synthetic Wallachia single-locus experiment, including controlled reruns."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from itertools import product
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile


TARGET = "synthetic-vlad-iii"
SONS = ("synthetic-mihnea-cel-rau", "synthetic-vlad-son")
MODES = ("sons_only", "sons_removed", "all_no_anchor", "sons_no_anchor", "rotated", "rotated_no_anchor")
ROTATE = 200
FROZEN = {
    "input/all.geno": "8f7e003281d42a688b0dd97ff51db18e347936083ce9087620d3ff70f2f48008",
    "input/all.map": "99bd246075e8f947979f39bca0477bc6ccdba7de47f3d24885cacf27f6e9ae68",
    "input/family.ped": "1146d674d2bfb2013fce0185c314bb73ebc1b00959fd3d9e69a85445bcbe9dd7",
    "alpha-single.geno_prob.txt": "2fce7bac91cb5514c86637036964f1cd245d6c0f96061251d72a3860bb506508",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, description):
    if not condition:
        raise ValueError(description)


def csv_write(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def gp_rows(path, person, length):
    rows = [list(map(float, x[1:])) for x in (s.split() for s in path.read_text().splitlines()) if x[0] == person]
    require(len(rows) == 3 and all(len(row) == length for row in rows), "Invalid target probability matrix")
    probs = list(zip(*rows))
    require(all(min(row) >= 0 and max(row) <= 1 and abs(sum(row)-1) <= 0.000002 for row in probs),
            "Malformed output probabilities")
    return probs


def read_report(path, markers, digest):
    require(sha(path) == digest, "Synthetic report hash mismatch")
    values = {}
    with path.open() as stream:
        rows = csv.reader((line for line in stream if not line.startswith("#")),
                          delimiter="," if path.suffix == ".csv" else "\t")
        next(rows)
        for rs, chromosome, position, *cols in rows:
            marker = markers[rs]
            require(rs not in values and (chromosome, position) == (marker["chromosome"], marker["position"]),
                    "Duplicate or misaligned report marker")
            alleles = "".join(cols)
            if alleles in ("00", "--"):
                values[rs] = 9
            else:
                require(len(alleles) == 2 and set(alleles) <= {marker["ref"], marker["alt"]}, "Invalid alleles")
                values[rs] = alleles.count(marker["alt"])
    return values


def run_engine(directory, engine, pedigree, genotype, output, disable_phase=False):
    command = [str(engine), "-ped_file", str(pedigree), "-geno_file", str(genotype),
               "-method", "single", "-n_cycle", "5", "-out_digits", "6",
               "-no_dosage", "-geno_prob", "-out_file", output]
    if disable_phase:
        command.append("-no_phase_founder")
    env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NUMBA_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "NUMBA_CACHE_DIR": str(directory/"numba-cache")}
    with (directory/"run.log").open("w") as log:
        subprocess.run(command, cwd=directory, stdout=log, stderr=subprocess.STDOUT, env=env,
                       check=True, timeout=360)


def rebuild_original(original, fixture, engine):
    """Rebuild the three frozen engine inputs from the public fixture, without opening target genotypes."""
    require(not original.exists() or not any(original.iterdir()), "Rebuild needs an empty directory")
    inputs = original/"input"
    inputs.mkdir(parents=True)
    manifest = json.loads((fixture/"manifest.json").read_text())
    require(manifest["synthetic"] is True and manifest["target_id"] == TARGET, "Wrong fixture")
    require(sha(fixture/"markers.tsv") == manifest["catalog"]["sha256"], "Marker hash mismatch")
    require(sha(fixture/"pedigree.json") == manifest["pedigree_sha256"], "Pedigree hash mismatch")
    with (fixture/"markers.tsv").open() as stream:
        markers = {r["rsid"]:r for r in csv.DictReader(stream, delimiter="\t")}
    pedigree = json.loads((fixture/"pedigree.json").read_text())
    parents = {p["id"]:{} for p in pedigree["persons"]}
    for r in pedigree["relationships"]:
        if (r["status"],r["kind"]) == ("supported","biological"):
            parents[r["child_id"]][r["parent_role"]] = r["parent_id"]
    excluded = {TARGET}
    stack = [TARGET]
    while stack:
        for parent in parents[stack.pop()].values():
            if parent not in excluded:
                excluded.add(parent)
                stack.append(parent)
    lines = []
    for person, pair in parents.items():
        couple = dict(pair)
        if pair:
            for role in ("father","mother"):
                if role not in couple:
                    dummy = f"unlisted-{role}-of-{person}"
                    lines.append(f"{dummy} 0 0")
                    couple[role] = dummy
        lines.append(f"{person} {couple.get('father','0')} {couple.get('mother','0')}")
    (inputs/"family.ped").write_text("\n".join(lines)+"\n")
    (inputs/"all.map").write_text("".join(f"{m['chromosome']} {rs} {m['position']}\n" for rs,m in markers.items()))
    files = {r["person_id"]:r["files"] for r in manifest["samples"]}
    cohort = manifest["observed_cohort"]
    require(len(cohort["person_ids"]) == len(set(cohort["person_ids"])) == 18, "Wrong input cohort")
    with (inputs/"all.geno").open("w") as stream:
        for person, report in zip(cohort["person_ids"],cohort["input_files"],strict=True):
            require(person not in excluded and Path(report).stem == person, "Ineligible observation")
            info = files[person][Path(report).parent.name]
            require(info["path"] == report, "Wrong input path")
            values = read_report(fixture/report, markers, info["sha256"])
            stream.write(person+" "+" ".join(str(values.get(rs,9)) for rs in markers)+"\n")
    for name,h in FROZEN.items():
        if name.startswith("input/"):
            require(sha(original/name) == h, "Could not reproduce input " + name)
    run_engine(original, engine, inputs/"family.ped", inputs/"all.geno", "alpha-single")


def run_modes(original, scratch, engine):
    """Keep all 48 pedigree rows and all 18 observation rows. Replace ablated cells by 9."""
    original_rows = [line.split() for line in (original/"input/all.geno").read_text().splitlines()]
    for mode in MODES:
        here = scratch/mode
        here.mkdir()
        outrows = []
        for sample, *data in original_rows:
            if mode in ("sons_only", "sons_no_anchor") and sample not in SONS:
                data = ["9"] * len(data)
            elif mode == "sons_removed" and sample in SONS:
                data = ["9"] * len(data)
            if mode.startswith("rotated"):
                data = data[ROTATE:] + data[:ROTATE]
            outrows.append(" ".join([sample, *data]))
        (here/"masked.geno").write_text("\n".join(outrows) + "\n")
        run_engine(here, engine, original/"input/family.ped", here/"masked.geno", "pred",
                   disable_phase=mode.endswith("no_anchor"))


# At one marker each trio factor allows (father dosage, mother dosage, child dosage).
# The bit at index g denotes allowed unphased dosage g. Unknown is the mask 7.
TRIOS = [(f, m, c) for f, m, c in product(range(3), repeat=3)
         if int(f == 2) + int(m == 2) <= c <= int(f > 0) + int(m > 0)]
def support_table():
    table = {}
    for masks in product(range(8), repeat=3):
        allowed = [row for row in TRIOS if all(mask & (1 << g) for mask, g in zip(masks, row))]
        table[masks] = tuple(sum(1 << g for g in set(axis)) for axis in zip(*allowed)) if allowed else (0, 0, 0)
    return table
SUPPORT = support_table()


def trio_forest(path):
    """On a cycle-free variable/factor graph support propagation yields the exact possible genotypes."""
    rows = [line.split() for line in path.read_text().splitlines()]
    ids = {p: i for i, (p, _, _) in enumerate(rows)}
    require(len(rows) == len(ids), "Duplicate pedigree member")
    factors = []
    edges = defaultdict(set)
    for child, father, mother in rows:
        if father == mother == "0":
            continue
        trio = tuple(ids[n] for n in (father, mother, child))
        node = "trio-" + child
        require(len(set(trio)) == 3, "Self-parent or duplicated parents")
        for variable in trio:
            edges[node].add(variable)
            edges[variable].add(node)
        factors.append(trio)
    seen = set()
    for root in edges:
        if root in seen:
            continue
        todo = [(root, None)]
        while todo:
            node, parent = todo.pop()
            require(node not in seen, "Pedigree factor graph contains a cycle")
            seen.add(node)
            todo.extend((n, node) for n in edges[node] if n != parent)
    return ids, factors


def exact_support(ids, factors, genotypes, index):
    domains = [7] * len(ids)
    for person, values in genotypes.items():
        if values[index] != 9:
            domains[ids[person]] = 1 << values[index]
    changed = True
    while changed:
        changed = False
        for trio in factors:
            before = tuple(domains[i] for i in trio)
            after = SUPPORT[before]
            if after != before:
                changed = True
                for i, mask in zip(trio, after):
                    domains[i] = mask
    require(all(domains), "Trio constraints contradict the observations")
    return domains[ids[TARGET]]


def possible(mask):
    return "|".join(str(g) for g in range(3) if mask & (1 << g))


def sons_support(pair):
    if 0 in pair and 2 in pair:
        return 2, "REF+ALT", "opposite_homozygotes"
    if 0 in pair or 2 in pair:
        allele = 0 if 0 in pair else 2
        category = ("same_homozygotes" if pair[0] == pair[1] else
                    "homozygote_plus_missing" if 9 in pair else "homozygote_plus_heterozygote")
        return (3 if allele == 0 else 6), ("REF" if allele == 0 else "ALT"), category
    return 7, "neither", "neither_homozygous"


def score(predictions, truth):
    scored = [(i, p, truth[i]) for i, p in enumerate(predictions) if truth[i] is not None]
    high = {i for i,p,y in scored if max(p) >= 0.90}
    return {"scorable": len(scored), "argmax_correct": sum(p.index(max(p)) == y for _,p,y in scored),
            "tied_argmax": sum(p.count(max(p)) > 1 for _,p,_ in scored),
            "high": len(high), "high_correct": sum(i in high and p.index(max(p)) == y for i,p,y in scored),
            "high_without_truth": sum(max(p) >= .9 and truth[i] is None for i,p in enumerate(predictions))}, high


def midpoint_heterozygote(values):
    mid = len(values)//2
    for delta in range(math.ceil(len(values)/2)):
        for i in (mid + delta, mid - delta):
            if 0 <= i < len(values) and values[i] == 1:
                return i
    return None


def analyze(original, fixture, scratch, output):
    for name, h in FROZEN.items():
        require(sha(original/name) == h, "Unexpected original experiment input or prediction")
    manifest = json.loads((fixture/"manifest.json").read_text())
    require(manifest["synthetic"] is True and manifest["target_id"] == TARGET, "Wrong fixture")
    require(sha(fixture/"markers.tsv") == manifest["catalog"]["sha256"], "Unexpected marker catalog")
    with (fixture/"markers.tsv").open() as stream:
        markers = {r["rsid"]: r for r in csv.DictReader(stream, delimiter="\t")}
    panel = list(markers)
    map_rows = [x.split() for x in (original/"input/all.map").read_text().splitlines()]
    require(map_rows == [[markers[rs]["chromosome"], rs, markers[rs]["position"]] for rs in panel],
            "Map ordering differs from catalog")
    length = len(panel)
    rows = [x.split() for x in (original/"input/all.geno").read_text().splitlines()]
    genotypes = {p: list(map(int, data)) for p,*data in rows}
    cohort = manifest["observed_cohort"]
    require(list(genotypes) == cohort["person_ids"] and TARGET not in genotypes, "Unexpected observation roster")
    by_person = {r["person_id"]:r["files"] for r in manifest["samples"]}
    reports = {}
    for p, file in zip(cohort["person_ids"],cohort["input_files"],strict=True):
        vendor = Path(file).parent.name
        info = by_person[p][vendor]
        require(info["path"] == file, "Wrong selected report")
        reports[p] = read_report(fixture/file, markers, info["sha256"])
        require(genotypes[p] == [reports[p].get(rs, 9) for rs in panel], "Raw report differs from working input")
    # All probability files already exist at this point. Compare with public synthetic target reports only here.
    target = {}
    for info in by_person[TARGET].values():
        for rs, value in read_report(fixture/info["path"], markers, info["sha256"]).items():
            if value != 9:
                require(target.get(rs, value) == value, "Discordant target reports")
                target[rs] = value
    truth = [target.get(rs) for rs in panel]
    modes = {"all": gp_rows(original/"alpha-single.geno_prob.txt", TARGET, length)}
    receipts = {}
    for mode in MODES:
        path = scratch/mode/"pred.geno_prob.txt"
        probs = gp_rows(path, TARGET, length)
        modes[mode] = probs[-ROTATE:] + probs[:-ROTATE] if mode.startswith("rotated") else probs
        receipts[mode] = {"sha256_probability_file":sha(path), "sha256_log":sha(scratch/mode/"run.log")}
    scores, accepted = {}, {}
    for mode, probs in modes.items():
        scores[mode], accepted[mode] = score(probs, truth)
    high = accepted["all"]
    ids, factors = trio_forest(original/"input/family.ped")
    result, classes, constrained, status = [], defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    bins = [(0,.50),(.50,.60),(.60,.70),(.70,.80),(.80,.90),(.90,.99),(.99,.999),(.999,1.000001)]
    bin_counts = [Counter(catalog=0, scorable=0, correct=0) for _ in bins]
    for i,rs in enumerate(panel):
        pair = tuple(genotypes[p][i] for p in SONS)
        mask,forced,category = sons_support(pair)
        all_mask = exact_support(ids, factors, genotypes, i)
        require((mask & all_mask) == all_mask, "Full pedigree contradicts subset")
        row = {"panel_index_1based":i+1, **markers[rs], "original_accepted":int(i in high),
               "target_comparison_dosage":"" if truth[i] is None else truth[i], "sons_pattern":category,
               "sons_forced_alleles":forced, "sons_feasible_target_dosages":possible(mask),
               "all18_feasible_target_dosages":possible(all_mask)}
        for j,p in enumerate(SONS):
            raw = reports[p].get(rs)
            state = "not_assayed" if raw is None else "no_call" if raw == 9 else "called"
            status[p][state] += 1
            row[p.removeprefix("synthetic-")+"_myheritage_status"] = state
        for p,v in genotypes.items():
            row["observed_"+p.removeprefix("synthetic-")] = "" if v[i]==9 else v[i]
        for mode,probs in modes.items():
            pr = probs[i]
            for g,p in enumerate(pr):
                row[f"{mode}_P{g}"] = f"{p:.6f}"
            row[mode+"_argmax"] = pr.index(max(pr))
        result.append(row)
        for tally,key in ((classes,category),(constrained,possible(all_mask))):
            tally[key]["catalog"] += 1
            tally[key]["scorable"] += truth[i] is not None
            tally[key]["accepted"] += i in high
        pr = modes["all"][i]
        b = next(k for k,(lo,hi) in enumerate(bins) if lo <= max(pr) < hi)
        bin_counts[b]["catalog"] += 1
        bin_counts[b]["scorable"] += truth[i] is not None
        bin_counts[b]["correct"] += pr.index(max(pr)) == truth[i]
    csv_write(output/"all_sites.csv", result)
    csv_write(output/"original_71.csv", [result[i] for i in sorted(high)])
    summary = {"original_sha256":FROZEN, "rerun_hashes":receipts, "scores":scores, "son_status":dict(status),
               "son_classes":dict(classes), "all18_hard_support":dict(constrained),
               "bins":{f"[{lo:.3f},{hi:.3f}"+("]" if hi>1 else ")"):dict(c)
                       for (lo,hi),c in zip(bins,bin_counts)}, "comparison":{}}
    for mode in modes:
        summary["comparison"][mode] = {"overlap_original_high":len(accepted[mode]&high),
                                      "extra": [panel[i] for i in sorted(accepted[mode]-high)],
                                      "lost": [panel[i] for i in sorted(high-accepted[mode])]}
    summary["rotation"] = {}
    for baseline,rotated in (("all","rotated"),("all_no_anchor","rotated_no_anchor")):
        changed = [rs for i,rs in enumerate(panel) if modes[baseline][i] != modes[rotated][i]]
        summary["rotation"][baseline] = {"changed_six_decimal_vectors":changed}
    summary["son_phase_anchors"] = {}
    for son in SONS:
        data = genotypes[son]
        rotated = data[ROTATE:] + data[:ROTATE]
        summary["son_phase_anchors"][son] = {
            "original": panel[midpoint_heterozygote(data)],
            "rotated": panel[(midpoint_heterozygote(rotated)+ROTATE)%length]}
    summary["incorrect_high"] = [panel[i] for i in sorted(high)
                                 if modes["all"][i].index(max(modes["all"][i])) != truth[i]]
    (output/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path, help="Unpacked original engine trial")
    parser.add_argument("fixture", type=Path, help="Original public synthetic Wallachia fixture directory")
    parser.add_argument("output", type=Path)
    parser.add_argument("--rebuild-original", action="store_true",
                        help="Build the four original files from the fixture into an empty directory")
    rerun = parser.add_mutually_exclusive_group(required=True)
    rerun.add_argument("--engine", type=Path, help="Installed AlphaPeel 1.4.0 console executable")
    rerun.add_argument("--completed-runs", type=Path, help="Reuse the six completed subdirectories")
    args = parser.parse_args()
    original = args.original.resolve()
    if args.rebuild_original:
        require(args.engine, "Rebuild requires --engine")
        rebuild_original(original,args.fixture,args.engine.resolve())
    for name,h in FROZEN.items():
        require(sha(original/name) == h, "Unexpected original input or predictions")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.completed_runs:
        analyze(original,args.fixture,args.completed_runs,args.output)
    else:
        with tempfile.TemporaryDirectory(prefix="dacia-original-calls-") as tmp:
            scratch = Path(tmp)
            run_modes(original,scratch,args.engine.resolve())
            analyze(original,args.fixture,scratch,args.output)


if __name__ == "__main__":
    main()
