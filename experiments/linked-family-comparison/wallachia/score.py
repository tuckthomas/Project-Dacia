"""Score fixed Wallachian posteriors, verify published comparator and report paired results."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

METHODS = ("whole_single", "chrom_single", "multi")
PAIRS = (
    ("whole_single", "chrom_single"),
    ("whole_single", "multi"),
    ("chrom_single", "multi"),
)
METRICS = (
    "n",
    "complete",
    "correct_complete",
    "partial",
    "correct_partial",
    "none",
    "argmax_correct",
    "ties",
)
PAIR_METRICS = (
    "both_complete",
    "agree",
    "disagree",
    "gained",
    "correct_gained",
    "lost",
    "correct_lost",
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def write(path, data):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def gp_call(values):
    if (
        not all(math.isfinite(v) and 0 <= v <= 1 for v in values)
        or abs(sum(values) - 1) > 3e-6
    ):
        raise ValueError("malformed genotype probability")
    g = values.index(max(values))
    if values[g] >= 0.9:
        return "complete", g, g
    p_ref = 1 - values[2]
    p_alt = 1 - values[0]
    if max(p_ref, p_alt) >= 0.9:
        return "partial", int(p_alt > p_ref), g
    return "none", None, g


def prospective_direct(repo, work, seed, cases, truth):
    sys.path.insert(0, str(repo / "experiments/wallachia-evidence/relatives"))
    import family_study as previous

    missing = [9] * len(truth)
    summaries = {}
    for case in cases:
        obs = previous.read_matrix(work / "inputs" / str(seed) / (case + ".geno"))
        counts = Counter()
        pairs = [
            (obs.get(child, missing), obs.get(mom, missing))
            for child, mom in (
                (previous.SON1, previous.MOM1),
                (previous.SON2, previous.MOM2),
                (previous.SON3, previous.MOM3),
            )
        ]
        for i, t in enumerate(truth):
            if t == 9:
                continue
            state, g = previous.direct_evidence(
                (child[i], mom[i]) for child, mom in pairs
            )
            if (
                (state == "both" and g != t)
                or (state == "one_alt" and t == 0)
                or (state == "one_ref" and t == 2)
            ):
                raise ValueError("inconsistent Mendelian constraint")
            key = (
                "direct_full"
                if state == "both"
                else "direct_neither"
                if state == "unresolved"
                else "direct_partial"
            )
            counts[key] += 1
        summaries[case] = counts
    return summaries


def score(repo, work, panels, dest, seeds, archived):
    study = repo / "experiments/wallachia-evidence/relatives/by_seed.csv"
    old = {(int(r["seed"]), r["arm"]): r for r in rows(study)}
    plan = json.loads((work / "inputs/plan.json").read_bytes())
    all_result = []
    per_chrom = []
    pairs = []
    cohort_contrasts = []
    checks = []
    for seed in seeds:
        receipt = json.loads(
            gzip.decompress((panels / f"{seed}.receipts.json.gz").read_bytes())
        )
        panel = panels / f"{seed}.predictions.csv.gz"
        if receipt["predictions_sha256"] != sha(panel) or receipt["plan_sha256"] != sha(
            work / "inputs/plan.json"
        ):
            raise ValueError("panel or plan checksum mismatch")
        cases = list(plan["inputs"][str(seed)])
        fits = {(r["case"], r["chr"], r["method"]): r for r in receipt["fits"]}
        expected = {
            (a, c, m)
            for a in cases
            for m in METHODS
            for c in ([0] if m == "whole_single" else range(1, 23))
        }
        if len(fits) != len(receipt["fits"]) or set(fits) != expected:
            raise ValueError("missing or duplicate fit")
        if (
            "historical_18" in cases
            and fits["historical_18", 0, "whole_single"]["raw"]
            != "2fce7bac91cb5514c86637036964f1cd245d6c0f96061251d72a3860bb506508"
        ):
            raise ValueError(
                "historical whole-panel engine output differs from the original"
            )
        for a in cases:
            if fits[a, 0, "whole_single"]["geno"] != plan["inputs"][str(seed)][a]:
                raise ValueError("changed full-panel observer cohort")
            if any(
                fits[a, c, "multi"]["geno"] != fits[a, c, "chrom_single"]["geno"]
                for c in range(1, 23)
            ):
                raise ValueError("chromosome input differs by model")
        # This seed's complete panel is now frozen and safe to score.
        target, *raw_truth = (work / "scoring" / f"{seed}.txt").read_text().split()
        truth = list(map(int, raw_truth))
        if (
            target != plan["target"]
            or len(truth) != 2464
            or not set(truth) <= {0, 1, 2, 9}
        ):
            raise ValueError("invalid held-out comparison")
        with gzip.open(panel, "rt") as f:
            records = list(csv.DictReader(f))
        rsids = [r for c in range(1, 23) for r in plan["chromosomes"][str(c)]["rsids"]]
        if [r["rsid"] for r in records] != rsids:
            raise ValueError("incorrect marker order")
        totals = defaultdict(Counter)
        by_chr = defaultdict(Counter)
        cross = defaultdict(Counter)
        matched_arms = defaultdict(Counter)
        archive_count = 0
        if archived:
            if (work / "scoring" / f"{seed}.txt").read_bytes() != (
                archived / str(seed) / "comparison.txt"
            ).read_bytes():
                raise ValueError("archived truth differs")
            for a in cases:
                arm = "baseline" if a == "historical_18" else a
                if (
                    sha(archived / str(seed) / (arm + ".geno"))
                    != plan["inputs"][str(seed)][a]
                ):
                    raise ValueError("archived observation matrix differs")
                if a == "historical_18":
                    continue
                raw = [
                    line.split()[1:]
                    for line in (archived / str(seed) / (a + ".prob.tsv"))
                    .read_text()
                    .splitlines()
                ]
                if (
                    any(
                        row != [r[f"{a}.whole_single.p{g}"] for r in records]
                        for g, row in enumerate(raw)
                    )
                    or len(raw) != 3
                ):
                    raise ValueError("archived target probabilities differ")
                archive_count += 1
        for i, (t, row) in enumerate(zip(truth, records, strict=True)):
            if t == 9:
                continue
            states = {}
            c = i // 112 + 1
            for a in cases:
                for m in METHODS:
                    v = [float(row[f"{a}.{m}.p{g}"]) for g in range(3)]
                    state, allele, argmax = gp_call(v)
                    states[a, m] = (state, allele)
                    for cnt in (totals[a, m], by_chr[a, m, c]):
                        cnt["n"] += 1
                        cnt[state] += 1
                        cnt["correct_complete"] += int(
                            state == "complete" and allele == t
                        )
                        cnt["correct_partial"] += int(
                            state == "partial" and (t < 2 if allele == 0 else t > 0)
                        )
                        cnt["argmax_correct"] += int(argmax == t)
                        cnt["ties"] += int(v.count(max(v)) > 1)
                for ref, test in PAIRS:
                    compare(cross[a, ref, test], states[a, ref], states[a, test], t)
            for a in cases:
                if a != "baseline" and a != "historical_18":
                    compare(
                        matched_arms[a],
                        states["baseline", "multi"],
                        states[a, "multi"],
                        t,
                    )
        is_archived = seed != 33001
        prospective = (
            {} if is_archived else prospective_direct(repo, work, seed, cases, truth)
        )
        for (a, m), counter in totals.items():
            ref = (
                old[seed, ("baseline" if a == "historical_18" else a)]
                if is_archived
                else prospective[a]
            )
            if m == "whole_single" and is_archived:
                for field, back in (
                    ("n", "scorable"),
                    ("complete", "calls"),
                    ("correct_complete", "correct_calls"),
                    ("argmax_correct", "correct_max"),
                ):
                    if counter[field] != int(ref[back]):
                        raise ValueError("failed archived single-locus parity")
            all_result.append(
                {
                    "seed": seed,
                    "arm": a,
                    "observed": len(plan["cohorts"][a]),
                    "method": m,
                    **{k: counter[k] for k in METRICS},
                    "direct_full": int(ref["direct_full"]),
                    "direct_partial": int(ref["direct_partial"]),
                    "direct_none": int(ref["direct_neither"]),
                }
            )
        for (a, m, c), cnt in by_chr.items():
            per_chrom.append(
                {
                    "seed": seed,
                    "arm": a,
                    "method": m,
                    "chr": c,
                    **{k: cnt[k] for k in METRICS},
                }
            )
        for (a, ref, test), cnt in cross.items():
            pairs.append(
                {
                    "seed": seed,
                    "arm": a,
                    "reference": ref,
                    "comparison": test,
                    **{k: cnt[k] for k in PAIR_METRICS},
                }
            )
        for a, cnt in matched_arms.items():
            cohort_contrasts.append(
                {
                    "seed": seed,
                    "base_arm": "baseline",
                    "new_arm": a,
                    "method": "multi",
                    **{k: cnt[k] for k in PAIR_METRICS},
                }
            )
        checks.append(
            {
                "seed": seed,
                "scorable": len(truth) - truth.count(9),
                "archived_panels_byte_matched": archive_count,
                "comparison_sha256": sha(work / "scoring" / f"{seed}.txt"),
                "comparison_mask_sha256": hashlib.sha256(
                    bytes(g != 9 for g in truth)
                ).hexdigest(),
                "n_fits": len(fits),
                "panel_sha256": sha(panel),
                "max_switch_error": max(receipt["maps"].values()),
            }
        )
    dest.mkdir(exist_ok=True, parents=True)
    write(dest / "by_seed.csv", all_result)
    write(dest / "per_chromosome.csv", per_chrom)
    write(dest / "paired_methods.csv", pairs)
    write(dest / "paired_cohorts.csv", cohort_contrasts)
    pooled = []
    for a in sorted(set(r["arm"] for r in all_result)):
        for m in METHODS:
            vals = [
                r
                for r in all_result
                if r["seed"] != 1476 and r["arm"] == a and r["method"] == m
            ]
            if not vals:
                continue
            summary = {k: sum(r[k] for r in vals) for k in METRICS}
            acc = [r["correct_complete"] / r["complete"] for r in vals]
            cov = [r["complete"] / r["n"] for r in vals]
            pooled.append(
                {
                    "arm": a,
                    "method": m,
                    "seeds": len(vals),
                    **summary,
                    "coverage": summary["complete"] / summary["n"],
                    "conditional_correct": summary["correct_complete"]
                    / summary["complete"],
                    "correct_all": summary["correct_complete"] / summary["n"],
                    "min_seed_coverage": min(cov),
                    "max_seed_coverage": max(cov),
                    "min_seed_conditional": min(acc),
                    "max_seed_conditional": max(acc),
                }
            )
    if pooled:
        write(dest / "fresh_pooled.csv", pooled)
    (dest / "checks.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(
        f"Verified {sum(c['n_fits'] for c in checks)} fits across {len(seeds)} genomes."
    )


def compare(cnt, baseline, new, truth):
    s0, g0 = baseline
    s1, g1 = new
    if s0 == s1 == "complete":
        cnt["both_complete"] += 1
        cnt["agree"] += int(g0 == g1)
        cnt["disagree"] += int(g0 != g1)
    elif s0 == "complete":
        cnt["lost"] += 1
        cnt["correct_lost"] += int(g0 == truth)
    elif s1 == "complete":
        cnt["gained"] += 1
        cnt["correct_gained"] += int(g1 == truth)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("repo", "work", "panels", "dest"):
        p.add_argument(key, type=Path)
    p.add_argument("--seeds", type=int, nargs="+", default=[1476, *range(22001, 22013)])
    p.add_argument(
        "--archived-work",
        type=Path,
        help="optional original intermediate directory for byte-for-byte parity",
    )
    args = p.parse_args()
    score(args.repo, args.work, args.panels, args.dest, args.seeds, args.archived_work)
