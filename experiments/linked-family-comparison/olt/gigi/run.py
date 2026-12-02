"""Convert frozen, observed-only Olt dosages; run two separately supplied UW executables."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
ARMS = ("rich_extended", "best_case")
PAIR = {0: "1 1", 1: "1 2", 2: "2 2", 9: "0 0"}
GL_PAR = """input pedigree file 'family.ped'
input marker data file 'framework.markers'
input seed file 'sampler.seed'
output extra file 'framework.IVs'
output meiosis indicators
output scores every {thinning} scored MC iterations
set MC iterations 3000
set burn-in iterations 100
select all markers
select trait 1
use multiple meiosis sampler
set limit for exact computation 12
use sequential imputation for setup
sample by scan
set L-sampler probability 0.5
set trait 1 tloc 11
map tloc 11 unlinked
set tloc 11 allele freqs 0.5 0.5
"""
GIGI_PAR = """family.ped
framework.IVs
{n_iv}
framework.map
dense.map
dense.geno
dense.afreq
1
"""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def checked(path, digest):
    if sha(path) != digest:
        raise ValueError(f"Input hash mismatch: {path}")
    return path


def load_dosage(source, arm, chrom, plan):
    metadata = plan["chromosomes"][str(chrom)]
    path = checked(
        source / f"chr{chrom:02}" / f"{arm}.geno", metadata["genotypes"][arm]
    )
    mapped = {}
    for line in path.read_text().splitlines():
        who, *cells = line.split()
        if who in mapped or len(cells) != len(metadata["rsids"]):
            raise ValueError("Unexpected genotype input shape")
        mapped[who] = [int(g) for g in cells]
        if not all(g in PAIR for g in mapped[who]):
            raise ValueError("Invalid dosage")
    if list(mapped) != plan["cohorts"][arm]["ids"] or plan["target"] in mapped:
        raise ValueError("Unexpected observed cohort or target leakage")
    return mapped


def select_framework(bp, ref):
    # Four physically separate synthetic marker clusters. Breaks exceed 0.3 cM.
    groups = [[]]
    for i, pos in enumerate(bp):
        if i and pos - bp[i - 1] > 300_000:
            groups.append([])
        groups[-1].append(i)
    if len(groups) != 4:
        raise ValueError("Expected four synthetic marker clusters")

    def information(index):
        g = [row[index] for row in ref.values() if row[index] != 9]
        p = sum(g) / (2 * len(g)) if g else 0
        return (len(g) * 2 * p * (1 - p), -index)

    return [max(group, key=information) for group in groups]


def prepare(source, destination, fixture, chain):
    thinning = 30 if chain == 1 else 3
    n_iv = 3000 // thinning
    plan = json.loads((source / "plan.json").read_bytes())
    checked(fixture / "manifest.json", plan["manifest_sha256"])
    family = [
        l.split()
        for l in checked(source / "family.ped", plan["family_ped_sha256"])
        .read_text()
        .splitlines()
    ]
    ids = {row[0]: i for i, row in enumerate(family, 1)}
    sex = {}
    for person, father, mother in family:
        for parent, role in [(father, 1), (mother, 2)]:
            if parent != "0":
                if ids[parent] >= ids[person] or sex.setdefault(parent, role) != role:
                    raise ValueError("Invalid parents or pedigree order")
    pedigree = json.loads((fixture / "pedigree.json").read_bytes())
    if (
        set(ids) != {p["id"] for p in pedigree["persons"]}
        or plan["target"] != pedigree["target_id"]
    ):
        raise ValueError("Pedigree/target mismatch")
    edges = {
        (r["parent_id"], r["child_id"], r["parent_role"])
        for r in pedigree["relationships"]
        if r["status"] == "supported" and r["kind"] == "biological"
    }
    if edges != {
        (p, n, role)
        for n, f, m in family
        for p, role in [(f, "father"), (m, "mother")]
        if p != "0"
    }:
        raise ValueError("Published relationships differ from source pedigree")
    ped_txt = [
        f"input pedigree size {len(ids)}",
        "input pedigree record names 3 integers 2",
        "input pedigree record trait 1 integer 2",
        "*****",
    ]
    for n, f, m in family:
        ped_txt.append(f"{ids[n]} {ids.get(f,0)} {ids.get(m,0)} {sex.get(n,0)} 0")
    inputs = destination / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    (inputs / "family.ped").write_text("\n".join(ped_txt) + "\n")
    write_json(inputs / "subject_map.json", ids)
    receipt = {
        "source_plan_sha256": sha(source / "plan.json"),
        "family_ped_sha256": plan["family_ped_sha256"],
        "manifest_sha256": plan["manifest_sha256"],
        "chain": chain,
        "target": plan["target"],
        "target_numeric_id": ids[plan["target"]],
        "population_frequency": [0.5, 0.5],
        "MC_iterations": 3000,
        "burn_in": 100,
        "thinning": thinning,
        "saved_IVs": n_iv,
        "cohorts": {},
        "panels": {},
    }
    for arm in ARMS:
        receipt["cohorts"][arm] = {
            key: plan["cohorts"][arm][key]
            for key in ("ids", "all_marker_observed_sha256")
        }
    for chrom in range(1, 23):
        ref = load_dosage(source, ARMS[0], chrom, plan)
        c = plan["chromosomes"][str(chrom)]
        bp = c["physical_positions"]
        cm = [(v - bp[0]) / 1e6 for v in bp]
        if any(
            not math.isclose(
                r, -0.5 * math.expm1(-2 * (y - x) / 100), rel_tol=1e-10, abs_tol=1e-14
            )
            for x, y, r in zip(cm, cm[1:], c["r"])
        ):
            raise ValueError("Incorrect simulated Haldane distances")
        selected = select_framework(bp, ref)
        for arm in ARMS:
            arm_data = ref if arm == ARMS[0] else load_dosage(source, arm, chrom, plan)
            if any(arm_data.get(n) != g for n, g in ref.items()):
                raise ValueError("83-person cohort differs across arms")
            key = f"{arm}/chr{chrom:02}"
            job = inputs / key
            job.mkdir(parents=True, exist_ok=True)
            (job / "family.ped").write_bytes((inputs / "family.ped").read_bytes())

            def genotypes(indices):
                return [
                    f"{ids[n]} "
                    + " ".join(
                        PAIR[arm_data[n][i]] if n in arm_data else "0 0"
                        for i in indices
                    )
                    for n in ids
                ]

            fr_markers = ["map markers position", *[f"{cm[i]:.6f}" for i in selected]]
            fr_markers += [
                f"set markers {i} allele freq 0.5 0.5"
                for i in range(1, len(selected) + 1)
            ]
            fr_markers += [f"set marker data {len(selected)}", *genotypes(selected)]

            def lines(name, values):
                (job / name).write_text("\n".join(values) + "\n")

            lines("framework.markers", fr_markers)
            lines("framework.map", [f"{cm[i]:.6f}" for i in selected])
            lines("dense.map", [f"{v:.6f}" for v in cm])
            lines("dense.afreq", ["0.5 0.5"] * len(cm))
            lines("dense.geno", genotypes(range(len(cm))))
            lines(
                "sampler.seed",
                [
                    f"set sampler seeds {hex(0xb69cb2f5 + 2*chrom + 0x013576ac*(chain-1))} {hex(0x562302c9 + 6*chrom + 0x021468ac*(chain-1))}"
                ],
            )
            (job / "gl.par").write_text(GL_PAR.format(thinning=thinning))
            (job / "gigi.par").write_text(GIGI_PAR.format(n_iv=n_iv))
            receipt["panels"][key] = {
                "chromosome": chrom,
                "arm": arm,
                "rsids": c["rsids"],
                "framework_rsids": [c["rsids"][i] for i in selected],
                "framework_indices": selected,
                "gigi_seed": 635000 + chrom,
                "source_dosage_sha256": c["genotypes"][arm],
                "input_sha256": {p.name: sha(p) for p in sorted(job.iterdir())},
            }
    write_json(destination / "design.json", receipt)


def command(cwd, argv, log):
    with (cwd / log).open("wb") as stream:
        sub = subprocess.run(
            argv, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, timeout=1800
        )
    if sub.returncode:
        raise RuntimeError(
            f"{argv[0].name} exited {sub.returncode} in {cwd}; inspect {log}"
        )


def execute(destination, work, key, info, gl, gigi):
    job = work / key
    job.mkdir(parents=True, exist_ok=True)
    out = destination / "results" / key
    out.mkdir(parents=True, exist_ok=True)
    for name, h in info["input_sha256"].items():
        shutil.copyfile(checked(destination / "inputs" / key / name, h), job / name)
    if (job / "framework.IVs").exists():
        raise ValueError(f"Refusing to reuse an old sampler output: {job}")
    start = time.monotonic()
    command(job, [gl, "gl.par"], "gl.log")
    if not (job / "framework.IVs").stat().st_size:
        raise ValueError("No inheritance vectors")
    mid = time.monotonic()
    command(job, [gigi, "gigi.par", f"-seed={info['gigi_seed']}"], "gigi.log")
    after = time.monotonic()
    for name in ("gl.log", "gigi.log", "impute.consistentIV"):
        shutil.copyfile(job / name, out / name)
    for name in ("framework.IVs", "impute.prob"):
        with (job / name).open("rb") as src, (out / f"{name}.gz").open(
            "wb"
        ) as dest, gzip.GzipFile(filename="", mode="wb", fileobj=dest, mtime=0) as gz:
            shutil.copyfileobj(src, gz)
    result = {
        "key": key,
        "gl_auto_seconds": round(mid - start, 3),
        "gigi_seconds": round(after - mid, 3),
        "gl_auto_sha256": sha(gl),
        "gigi_sha256": sha(gigi),
        "files": {p.name: sha(p) for p in out.iterdir() if p.name != "run.json"},
    }
    write_json(out / "run.json", result)
    print(
        f"{key} completed gl_auto {result['gl_auto_seconds']} s; GIGI {result['gigi_seconds']} s",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "run"])
    parser.add_argument("--destination", type=Path, default=HERE)
    parser.add_argument(
        "--work", type=Path, help="fresh scratch directory for external program outputs"
    )
    parser.add_argument(
        "--source",
        type=Path,
        help="prepared observed-only Olt chromosome panels and plan.json",
    )
    parser.add_argument(
        "--fixture", type=Path, help="published fixtures/synthetic/olt directory"
    )
    parser.add_argument("--chain", type=int, choices=(1, 2), default=1)
    parser.add_argument(
        "--gl-auto", type=Path, default=os.environ.get("GL_AUTO_BINARY")
    )
    parser.add_argument("--gigi", type=Path, default=os.environ.get("GIGI_BINARY"))
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    if args.mode == "prepare":
        if not args.source or not args.fixture:
            parser.error("prepare requires --source and --fixture")
        prepare(args.source, args.destination, args.fixture, args.chain)
    else:
        if not args.work or not args.gl_auto or not args.gigi:
            parser.error(
                "run requires --work, --gl-auto and --gigi, or the respective binary environment settings"
            )
        args.gl_auto = args.gl_auto.resolve(strict=True)
        args.gigi = args.gigi.resolve(strict=True)
        design = json.loads((args.destination / "design.json").read_bytes())
        keys = args.only or list(design["panels"])
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = [
                pool.submit(
                    execute,
                    args.destination,
                    args.work,
                    k,
                    design["panels"][k],
                    args.gl_auto,
                    args.gigi,
                )
                for k in keys
                if not (args.destination / "results" / k / "run.json").exists()
            ]
            for f in futures:
                f.result()
