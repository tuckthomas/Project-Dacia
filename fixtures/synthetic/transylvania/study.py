"""Re-score the public Rhédey example, or replay its six external AlphaPeel fits."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import hashlib
import io
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile


FIXTURE = Path(__file__).resolve().parent
MODES = ("default", "no_phase_founder")
STATES = (0, 1, 2)
TRANSMISSIBLE = ((0,), (0, 1), (1,))
OFFSPRING = {(a, b): {i+j for i in TRANSMISSIBLE[a] for j in TRANSMISSIBLE[b]}
             for a, b in itertools.product(STATES, repeat=2)}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_calls(fixture, file, markers):
    blob = (fixture / file["path"]).read_bytes()
    if sha(blob) != file["sha256"]:
        raise ValueError(f"changed sample report: {file['path']}")
    csv_style = file["path"].endswith(".csv")
    lines = (s for s in blob.decode("ascii").splitlines() if not s.startswith("#"))
    rows = csv.reader(lines, delimiter="," if csv_style else "\t")
    next(rows)
    calls = {}
    for rs, chrom, pos, *columns in rows:
        marker = markers[rs]
        if rs in calls or (chrom, pos) != (marker["chromosome"], marker["position"]):
            raise ValueError("duplicate or mismatched marker")
        value = "".join(columns)
        if value in ("--", "00"):
            calls[rs] = 9
        else:
            if len(value) != 2 or not set(value) <= {marker["ref"], marker["alt"]}:
                raise ValueError("invalid allele")
            calls[rs] = value.count(marker["alt"])
    return calls


def load_observers(fixture, manifest, markers):
    all_calls = {}
    last_ids = set()
    for scenario in manifest["scenarios"]:
        current = set()
        for obs in scenario["observed"]:
            person = obs["id"]
            if person == manifest["target_id"] or person in current:
                raise ValueError("target or duplicate sample in observations")
            current.add(person)
            values = read_calls(fixture, obs, markers)
            if person in all_calls and values != all_calls[person]:
                raise ValueError("observation changed across nested cohorts")
            all_calls[person] = values
        if not last_ids < current:
            raise ValueError("cohorts must be nested")
        last_ids = current
    return all_calls


def pedigree_text(pedigree):
    parents = {p["id"]: {} for p in pedigree["persons"]}
    for e in pedigree["relationships"]:
        if e["kind"] == "biological" and e["status"] == "supported":
            parents[e["child_id"]][e["parent_role"]] = e["parent_id"]
    for child, pair in list(parents.items()):
        if len(pair) == 1:
            missing = "mother" if "father" in pair else "father"
            pair[missing] = f"unlisted-{missing}-of-{child}"
            parents[pair[missing]] = {}
    return "".join(f"{p} {pair.get('father','0')} {pair.get('mother','0')}\n" for p, pair in parents.items())


def genotype_text(scenario, markers, observations):
    rows = []
    for sample in scenario["observed"]:
        person = sample["id"]
        values = (str(observations[person].get(rs, 9)) for rs in markers)
        rows.append(person + " " + " ".join(values))
    return "\n".join(rows) + "\n"


def fit_all(engine, manifest, pedigree, markers, observations, scratch):
    """Uses observer inputs only. Target comparison reports are opened after this returns."""
    engine = engine.resolve(strict=True)
    names = list(markers)
    target = manifest["target_id"]
    jobs = []
    for scenario in manifest["scenarios"]:
        root = scratch / scenario["id"]
        root.mkdir()
        (root/"family.ped").write_text(pedigree_text(pedigree))
        people = [o["id"] for o in scenario["observed"]]
        if target in people:
            raise ValueError("target input is forbidden")
        (root/"observed.geno").write_text(genotype_text(scenario, names, observations))
        for mode in MODES:
            jobs.append((root, mode))

    def run(job):
        root, mode = job
        command = [str(engine), "-ped_file", "family.ped", "-geno_file", "observed.geno", "-method", "single",
                   "-n_cycle", "5", "-out_digits", "6", "-no_dosage", "-geno_prob", "-out_file", mode]
        if mode == "no_phase_founder":
            command.append("-no_phase_founder")
        env = {**os.environ, "NUMBA_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
        with (root / (mode+".log")).open("w") as log:
            subprocess.run(command, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=360, check=True)
        log = (root/(mode+".log")).read_text()
        if "Version: 1.4.0\n" not in log:
            raise ValueError("expected AlphaPeel 1.4.0")
        path = root/(mode+".geno_prob.txt")
        prob = [line.split()[1:] for line in path.read_text().splitlines() if line.startswith(target+" ")]
        if len(prob) != 3 or any(len(row) != len(names) for row in prob):
            raise ValueError("unexpected target probability shape")
        receipt = {"scenario": root.name, "setting": mode,
                   "pedigree_sha256": sha((root/"family.ped").read_bytes()),
                   "observed_genotypes_sha256": sha((root/"observed.geno").read_bytes()),
                   "full_probability_output_sha256": sha(path.read_bytes())}
        return (root.name, mode), prob, receipt
    with ThreadPoolExecutor(max_workers=2) as pool:
        fits = list(pool.map(run, jobs))
    output = io.StringIO(newline="")
    rows = csv.writer(output, lineterminator="\n")
    rows.writerow(["rsid", *[f"{scenario}.{mode}.p{g}" for (scenario, mode), _, _ in fits for g in STATES]])
    for i, name in enumerate(names):
        rows.writerow([name, *[p[g][i] for _, p, _ in fits for g in STATES]])
    encoded = io.BytesIO()
    with gzip.GzipFile(fileobj=encoded, mode="wb", filename="", mtime=0) as f:
        f.write(output.getvalue().encode("ascii"))
    return encoded.getvalue(), [receipt for _, _, receipt in fits]


def feasible_genotypes(roles, observed):
    def alternatives(person):
        value = observed.get(person, 9)
        return STATES if value == 9 else (value,)
    from_parents = set()
    for a, b in itertools.product(alternatives(roles["target_father"]), alternatives(roles["target_mother"])):
        from_parents.update(OFFSPRING[a, b])
    observed_children = [observed.get(child, 9) for child in roles["children"]]
    feasible = sorted(g for g in from_parents if any(
        all(child == 9 or child in OFFSPRING[g, coparent] for child in observed_children)
        for coparent in alternatives(roles["coparent"])))
    if not feasible:
        raise ValueError("observed calls contradict zero-error Mendelian assumptions")
    return feasible


def direct_call(feasible):
    if len(feasible) == 1:
        return "complete", feasible[0]
    if 2 not in feasible:
        return "one_copy", 0
    if 0 not in feasible:
        return "one_copy", 1
    return "none", None


def probability_call(values):
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in values) or abs(sum(values)-1) > 0.000003:
        raise ValueError("invalid genotype probabilities")
    best = max(STATES, key=values.__getitem__)
    if values[best] >= 0.90:
        return "complete", best
    presence = (1-values[2], 1-values[0])
    allele = int(presence[1] > presence[0])
    if presence[allele] >= 0.90:
        return "one_copy", allele
    return "none", None


def tally(counts, state, call, truth):
    counts[state] += 1
    if state == "complete":
        counts["complete_correct"] += int(call == truth)
    if state == "one_copy":
        counts["one_copy_correct"] += int(truth < 2 if call == 0 else truth > 0)


def score(fixture, manifest, markers, observations, encoded, receipts):
    target = manifest["target_id"]
    target_files = next(s["files"] for s in manifest["samples"] if s["person_id"] == target)
    truth = {}
    for file in target_files.values():
        for rs, g in read_calls(fixture, file, markers).items():
            if g != 9:
                if truth.get(rs, g) != g:
                    raise ValueError("discordant target truth")
                truth[rs] = g
    table = csv.DictReader(io.StringIO(gzip.decompress(encoded).decode("ascii")))
    probabilities = {r["rsid"]:r for r in table}
    if list(probabilities) != list(markers):
        raise ValueError("prediction marker order mismatch")
    states = ("complete", "complete_correct", "one_copy", "one_copy_correct", "none")
    summaries = []
    examples = {}
    for s in manifest["scenarios"]:
        direct = dict.fromkeys(states, 0)
        alpha = {m:dict.fromkeys((*states, "maximum_correct", "ties", "direct_complete_among_calls",
                                  "direct_one_copy_among_calls", "direct_none_among_calls",
                                  "incompatible_complete"), 0) for m in MODES}
        evidence = {}
        for rs in markers:
            if rs not in truth:
                continue
            observed = {o["id"]: observations[o["id"]].get(rs, 9) for o in s["observed"]}
            feasible = feasible_genotypes(manifest["roles"], observed)
            state, call = direct_call(feasible)
            tally(direct, state, call, truth[rs])
            evidence[rs] = {"scenario_id": s["id"], "observed_dosages": {
                p: None if g == 9 else g for p,g in observed.items()}, "feasible_target_dosages": feasible,
                "direct_state": state}
            for mode in MODES:
                gp = [float(probabilities[rs][f"{s['id']}.{mode}.p{i}"]) for i in STATES]
                estimate, g = probability_call(gp)
                counts = alpha[mode]
                tally(counts, estimate, g, truth[rs])
                counts["maximum_correct"] += int(max(STATES,key=gp.__getitem__) == truth[rs])
                counts["ties"] += int(gp.count(max(gp)) > 1)
                if estimate == "complete":
                    counts["direct_"+state+"_among_calls"] += 1
                    counts["incompatible_complete"] += int(g not in feasible)
        assert direct["complete_correct"] == direct["complete"] and direct["one_copy_correct"] == direct["one_copy"]
        assert all(sum(counter[k] for k in ("complete","one_copy","none"))==len(truth)
                   for counter in (direct, *alpha.values()))
        summaries.append({**s, "n_observed":len(s["observed"]), "direct":direct, "alpha":alpha})
        examples[s["id"]] = evidence
    sample = None
    for rs in markers:
        if rs not in truth:
            continue
        stages = [examples[s["id"]][rs] for s in summaries]
        if len({s["direct_state"] for s in stages}) > 1:
            sample = {**markers[rs], "truth_alt_dosage":truth[rs], "evidence":stages}
            break
    return {
        "schema_version":1, "synthetic":True, "target":manifest["target"], "assembly":manifest["assembly"],
        "catalog_loci":len(markers), "truth_scorable_loci":len(truth), "threshold":0.90,
        "truth_policy":"Union of nonmissing simulated target assay calls, used only after prediction freeze.",
        "settings":{"engine":"AlphaPeel","version":"1.4.0","method":"single","cycles":5,"gp_decimals":6,
                    "default":"upstream founder-phase heuristic","no_phase_founder":"only -no_phase_founder added"},
        "provenance":{"pedigree_sha256":manifest["pedigree_sha256"],"catalog_sha256":manifest["catalog"]["sha256"],
                      "manifest_sha256":sha((fixture/"manifest.json").read_bytes()),
                      "predictions_file":"target_predictions.csv.gz", "predictions_sha256":sha(encoded),
                      "runs":receipts},
        "scenarios":summaries,"example_marker":sample,
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture",type=Path,default=FIXTURE)
    parser.add_argument("--fit",type=Path,metavar="ALPHAPEEL",help="run this separately supplied executable")
    parser.add_argument("--check",action="store_true",help="verify committed predictions and score counts offline")
    a=parser.parse_args()
    fixture=a.fixture
    manifest=json.loads((fixture/"manifest.json").read_bytes())
    pedigree=json.loads((fixture/"pedigree.json").read_bytes())
    if not manifest.get("synthetic") or sha((fixture/"pedigree.json").read_bytes())!=manifest["pedigree_sha256"]:
        raise ValueError("fixture provenance mismatch")
    marker_data=(fixture/"markers.tsv").read_bytes()
    if sha(marker_data)!=manifest["catalog"]["sha256"]:
        raise ValueError("marker catalog hash mismatch")
    markers={r["rsid"]:r for r in csv.DictReader(io.StringIO(marker_data.decode("ascii")),delimiter="\t")}
    observations=load_observers(fixture,manifest,markers)
    prediction_path=fixture/"target_predictions.csv.gz"
    result_path=fixture/"result.json"
    if a.fit:
        with tempfile.TemporaryDirectory(prefix="dacia-transylvania-study-") as scratch:
            encoded, receipts=fit_all(a.fit,manifest,pedigree,markers,observations,Path(scratch))
    else:
        encoded=prediction_path.read_bytes()
        receipts=json.loads(result_path.read_bytes())["provenance"]["runs"]
    expected_pedigree = sha(pedigree_text(pedigree).encode())
    expected_observers = {s["id"]: sha(genotype_text(s, markers, observations).encode())
                          for s in manifest["scenarios"]}
    run_ids = [(r["scenario"], r["setting"]) for r in receipts]
    if sorted(run_ids) != sorted(itertools.product(expected_observers, MODES)):
        raise ValueError("unexpected engine run receipts")
    for run in receipts:
        if (run["pedigree_sha256"] != expected_pedigree
                or run["observed_genotypes_sha256"] != expected_observers[run["scenario"]]):
            raise ValueError("engine receipt differs from the frozen family inputs")
    result=score(fixture,manifest,markers,observations,encoded,receipts)
    result_bytes=(json.dumps(result,indent=2,ensure_ascii=False)+"\n").encode()
    if a.check:
        if encoded!=prediction_path.read_bytes() or result_bytes!=result_path.read_bytes():
            raise SystemExit("published predictions or results differ")
        print("Verified all six target probability panels and study counts.")
    elif a.fit:
        prediction_path.write_bytes(encoded)
        result_path.write_bytes(result_bytes)
        print(f"Stored 6 probability panels and results for {result['truth_scorable_loci']} target loci.")
    else:
        parser.error("specify --check, or --fit with an operator-supplied executable")


if __name__=="__main__":
    main()
