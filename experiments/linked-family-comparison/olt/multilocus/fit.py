"""Fit both single and multilocus AlphaPeel with identical chromosome inputs."""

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
from types import SimpleNamespace

for name in (
    "NUMBA_NUM_THREADS",
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
):
    os.environ[name] = "1"
import numpy as np
from tinypeel.tinyhouse.InputOutput import setNumbaSeeds
from tinypeel.tinypeel import main as alpha
from tinypeel.peeling import peeling_info_module as peeling


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fit(work, out, physical_coordinates=False):
    if version("AlphaPeel") != "1.4.0":
        raise ValueError("requires AlphaPeel 1.4.0")
    plan = json.loads((work / "plan.json").read_bytes())
    if sha(work / "family.ped") != plan["family_ped_sha256"]:
        raise ValueError("changed pedigree")
    archive = io.StringIO(newline="")
    writer = csv.writer(archive, lineterminator="\n")
    writer.writerow(["chromosome", "rsid", "arm", "method", "p0", "p1", "p2"])
    evidence = {
        "packages": {
            k: version(k) for k in ("AlphaPeel", "numpy", "numba", "llvmlite")
        },
        "python": platform.python_version(),
        "map_module_sha256": sha(Path(peeling.__file__)),
        "pedigree_sha256": sha(work / "family.ped"),
        "manifest_sha256": plan["manifest_sha256"],
        "cohorts": plan["cohorts"],
        "runs": [],
    }
    evidence["map_policy"] = (
        "physical_positions_same_total"
        if physical_coordinates
        else "simulator_haldane_intervals"
    )
    for c in range(1, 23):
        info = plan["chromosomes"][str(c)]
        root = work / f"chr{c:02}"
        mapfile = root / "chrom.map"
        if sha(mapfile) != info["map_sha256"]:
            raise ValueError("changed primary map")
        expected_switch = np.array(info["r"])
        if physical_coordinates:
            mapfile = root / "physical.map"
            mapfile.write_text(
                "".join(
                    f"{rs} {c} {pos}\n"
                    for rs, pos in zip(
                        info["rsids"], info["physical_positions"], strict=True
                    )
                )
            )
            positions = np.array(info["physical_positions"], dtype=float)
            expected_switch = (
                np.diff(positions) / (positions[-1] - positions[0]) * info["rec_length"]
            )
        if min(expected_switch) < 0 or max(expected_switch) > 0.5:
            raise ValueError("biologically invalid switch probability")
        n = len(info["rsids"])
        test = SimpleNamespace(
            n_loci=n, transmission_rate=np.empty(n - 1, dtype=np.float32)
        )
        peeling.set_map_positions(
            test, SimpleNamespace(map_file=str(mapfile), stopsnp=None)
        )
        peeling.setup_transmission(info["rec_length"], test)
        gap_error = float(np.max(np.abs(test.transmission_rate - expected_switch)))
        if not gap_error < 1e-7:
            raise ValueError("AlphaPeel map transition mismatch")
        for arm, cohort in plan["cohorts"].items():
            geno = root / (arm + ".geno")
            if sha(geno) != info["genotypes"][arm]:
                raise ValueError("changed observer input")
            if [s.split()[0] for s in geno.read_text().splitlines()] != cohort[
                "ids"
            ] or plan["target"] in cohort["ids"]:
                raise ValueError("unexpected observer set")
            for method in ("multi",) if physical_coordinates else ("single", "multi"):
                prefix = root / (
                    arm + "-" + method + ("-physical" if physical_coordinates else "")
                )
                args = [
                    "-ped_file",
                    str(work / "family.ped"),
                    "-geno_file",
                    str(geno),
                    "-map_file",
                    str(mapfile),
                    "-rec_length",
                    f"{info['rec_length']:.8f}",
                    "-method",
                    method,
                    "-n_cycle",
                    "5",
                    "-out_digits",
                    "6",
                    "-geno_prob",
                    "-no_dosage",
                    "-out_file",
                    str(prefix),
                ]
                random.seed(100)
                np.random.seed(100)
                setNumbaSeeds(100)
                with (
                    prefix.with_suffix(".log").open("w") as log,
                    contextlib.redirect_stdout(log),
                    contextlib.redirect_stderr(log),
                ):
                    alpha(args)
                raw = prefix.with_suffix(".geno_prob.txt")
                with raw.open() as f:
                    gp = [
                        line.split()[1:]
                        for line in f
                        if line.startswith(plan["target"] + " ")
                    ]
                if len(gp) != 3 or any(len(row) != n for row in gp):
                    raise ValueError("missing target posterior data")
                for rs, values in zip(
                    info["rsids"], zip(*gp, strict=True), strict=True
                ):
                    writer.writerow([c, rs, arm, method, *values])
                evidence["runs"].append(
                    {
                        "chromosome": c,
                        "arm": arm,
                        "method": method,
                        "n_markers": n,
                        "physical_first_bp": info["physical_positions"][0],
                        "physical_last_bp": info["physical_positions"][-1],
                        "rec_length": info["rec_length"],
                        "max_abs_switch_error": gap_error,
                        "map_sha256": sha(mapfile),
                        "observed_sha256": sha(geno),
                        "raw_output_sha256": sha(raw),
                    }
                )
        print("Completed chromosome", c, flush=True)
    output = out / "target_predictions.csv.gz"
    with (
        output.open("wb") as dest,
        gzip.GzipFile(fileobj=dest, mode="wb", filename="", mtime=0) as f,
    ):
        f.write(archive.getvalue().encode("ascii"))
    evidence["predictions_sha256"] = sha(output)
    (out / "receipts.json").write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--physical-coordinates", action="store_true")
    args = p.parse_args()
    fit(args.work.resolve(), args.out.resolve(), args.physical_coordinates)
