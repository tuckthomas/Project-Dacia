"""Fit AlphaPeel using observer-only inputs. Store compact target panels and per-fit hashes."""

import argparse
import contextlib
import csv
import gzip
import hashlib
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import platform
import random
import tempfile
from types import SimpleNamespace

for name in (
    "NUMBA_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
):
    os.environ[name] = "1"
import numpy as np
from tinypeel.peeling import peeling_info_module as peeling
from tinypeel.tinyhouse.InputOutput import setNumbaSeeds
from tinypeel.tinypeel import main as alpha


def sha(data):
    return hashlib.sha256(data).hexdigest()


def store(path, data):
    with (
        path.open("wb") as dest,
        gzip.GzipFile(fileobj=dest, mode="wb", filename="", mtime=0) as f,
    ):
        f.write(data)


def run(work, geno, ped, output, method, count, target, chrom_map=None, length=None):
    args = [
        "-ped_file",
        str(ped),
        "-geno_file",
        str(geno),
        "-method",
        method,
        "-n_cycle",
        "5",
        "-out_digits",
        "6",
        "-no_dosage",
        "-geno_prob",
        "-out_file",
        str(output),
    ]
    if chrom_map is not None:
        args += ["-map_file", str(chrom_map), "-rec_length", f"{length:.8f}"]
    random.seed(100)
    np.random.seed(100)
    setNumbaSeeds(100)
    with (
        (work / "fit.log").open("w") as log,
        contextlib.redirect_stdout(log),
        contextlib.redirect_stderr(log),
    ):
        alpha(args)
    raw = output.with_suffix(".geno_prob.txt")
    data = raw.read_bytes()
    target_prefix = target.encode() + b" "
    columns = [s.split()[1:] for s in data.splitlines() if s.startswith(target_prefix)]
    if len(columns) != 3 or any(len(r) != count for r in columns):
        raise ValueError("malformed target posterior")
    return columns, sha(data)


def execute(inputs, output, seeds):
    if version("AlphaPeel") != "1.4.0":
        raise ValueError("requires separately supplied AlphaPeel 1.4.0")
    if any(inputs.rglob("comparison.txt")) or (inputs / "scoring").exists():
        raise ValueError("truth inside fit tree")
    plan = json.loads((inputs / "plan.json").read_bytes())
    output.mkdir(parents=True, exist_ok=True)
    rsids = []
    bounds = {}
    map_checks = {}
    for c in range(1, 23):
        info = plan["chromosomes"][str(c)]
        start = len(rsids)
        rsids.extend(info["rsids"])
        bounds[c] = (start, len(rsids))
        mapfile = inputs / f"chr{c:02}.map"
        if sha(mapfile.read_bytes()) != info["map_sha256"]:
            raise ValueError("map digest mismatch")
        n = len(info["rsids"])
        test = SimpleNamespace(
            n_loci=n, transmission_rate=np.empty(n - 1, dtype=np.float32)
        )
        peeling.set_map_positions(
            test, SimpleNamespace(map_file=str(mapfile), stopsnp=None)
        )
        peeling.setup_transmission(info["rec_length"], test)
        err = float(
            np.max(np.abs(test.transmission_rate - np.array(info["switch_rates"])))
        )
        if (
            err >= 1e-7
            or min(test.transmission_rate) < 0
            or max(test.transmission_rate) > 0.5
        ):
            raise ValueError("unmatched recombination model")
        map_checks[c] = err
    for seed in seeds:
        cases = plan["inputs"][str(seed)]
        table = {}
        receipts = []
        with tempfile.TemporaryDirectory(prefix=f"vlad-{seed}-worker-") as scratch:
            work = Path(scratch)
            for case, expected in cases.items():
                geno = (
                    inputs
                    / str(seed)
                    / (("baseline" if case == "historical_18" else case) + ".geno")
                )
                kind = "original" if case == "historical_18" else "augmented"
                ped = inputs / (kind + ".ped")
                data = geno.read_bytes()
                if (
                    sha(data) != expected
                    or sha(ped.read_bytes()) != plan["pedigree_sha256"][kind]
                ):
                    raise ValueError("input mismatch")
                samples = [s.split() for s in data.splitlines()]
                if [s[0].decode() for s in samples] != plan["cohorts"][case] or any(
                    s[0].decode() == plan["target"] or len(s) != len(rsids) + 1
                    for s in samples
                ):
                    raise ValueError("incorrect genotype rows")
                full, raw_hash = run(
                    work, geno, ped, work / "fit", "single", len(rsids), plan["target"]
                )
                for g, col in enumerate(full):
                    table[f"{case}.whole_single.p{g}"] = col
                receipts.append(
                    {
                        "case": case,
                        "chr": 0,
                        "method": "whole_single",
                        "geno": expected,
                        "raw": raw_hash,
                    }
                )
                for method in ("chrom_single", "multi"):
                    for g in range(3):
                        table[f"{case}.{method}.p{g}"] = []
                for c, (start, end) in bounds.items():
                    subset = b"".join(
                        b" ".join([s[0], *s[start + 1 : end + 1]]) + b"\n"
                        for s in samples
                    )
                    local = work / "chrom.geno"
                    local.write_bytes(subset)
                    for name, method in (
                        ("chrom_single", "single"),
                        ("multi", "multi"),
                    ):
                        cols, raw_hash = run(
                            work,
                            local,
                            ped,
                            work / "fit",
                            method,
                            end - start,
                            plan["target"],
                            inputs / f"chr{c:02}.map",
                            plan["chromosomes"][str(c)]["rec_length"],
                        )
                        for g, col in enumerate(cols):
                            table[f"{case}.{name}.p{g}"].extend(col)
                        receipts.append(
                            {
                                "case": case,
                                "chr": c,
                                "method": name,
                                "geno": sha(subset),
                                "raw": raw_hash,
                            }
                        )
        panel = io.BytesIO()
        panel.write(("rsid," + ",".join(table) + "\n").encode())
        for rs, *values in zip(
            [s.encode() for s in rsids], *table.values(), strict=True
        ):
            panel.write(b",".join([rs, *values]) + b"\n")
        store(output / f"{seed}.predictions.csv.gz", panel.getvalue())
        record = {
            "seed": seed,
            "packages": {
                n: version(n) for n in ("AlphaPeel", "numpy", "numba", "llvmlite")
            },
            "python": platform.python_version(),
            "pedigree_sha256": plan["pedigree_sha256"],
            "maps": map_checks,
            "plan_sha256": sha((inputs / "plan.json").read_bytes()),
            "predictions_sha256": sha(
                (output / f"{seed}.predictions.csv.gz").read_bytes()
            ),
            "fits": receipts,
        }
        store(
            output / f"{seed}.receipts.json.gz",
            json.dumps(record, sort_keys=True).encode(),
        )
        print(f"Frozen {seed}: {len(cases)} cohorts, {len(receipts)} fits", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("inputs", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--seeds", type=int, nargs="+", required=True)
    args = p.parse_args()
    execute(args.inputs.resolve(), args.output.resolve(), args.seeds)
