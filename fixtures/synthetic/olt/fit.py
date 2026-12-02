"""Isolated worker for an operator-supplied AlphaPeel 1.4.0 Python environment."""

import argparse
import contextlib
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import random

for name in (
    "NUMBA_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
):
    os.environ[name] = "1"
import numpy as np
from tinypeel.tinyhouse.InputOutput import setNumbaSeeds
from tinypeel.tinypeel import main as alphapeel


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(work):
    if version("AlphaPeel") != "1.4.0":
        raise ValueError("requires external AlphaPeel 1.4.0")
    plan = json.loads((work / "plan.json").read_bytes())
    receipts = []
    for case in plan["cases"]:
        directory = work / case["key"]
        pedigree = work / "family.ped"
        observed = directory / "observed.geno"
        row_ids = [line.split(" ", 1)[0] for line in observed.read_text().splitlines()]
        if row_ids != case["ids"] or plan["target"] in row_ids:
            raise ValueError("unexpected sample in engine input")
        for variant in plan["variants"]:
            prefix = directory / variant
            args = [
                "-ped_file",
                str(pedigree),
                "-geno_file",
                str(observed),
                "-method",
                "single",
                "-n_cycle",
                "5",
                "-out_digits",
                "6",
                "-no_dosage",
                "-geno_prob",
                "-out_file",
                str(prefix),
            ]
            if variant == "no_phase_founder":
                args.append("-no_phase_founder")
            with (
                (directory / (variant + ".log")).open("w") as log,
                contextlib.redirect_stdout(log),
                contextlib.redirect_stderr(log),
            ):
                random.seed(100)
                np.random.seed(100)
                setNumbaSeeds(100)
                alphapeel(args)
            raw = prefix.with_suffix(".geno_prob.txt")
            with raw.open() as output:
                gp = [
                    " ".join(line.split()[1:])
                    for line in output
                    if line.startswith(plan["target"] + " ")
                ]
            if len(gp) != 3 or any(
                len(row.split()) != plan["marker_count"] for row in gp
            ):
                raise ValueError("malformed target genotype probability panel")
            panel = directory / (variant + ".target.txt")
            panel.write_text("\n".join(gp) + "\n")
            receipts.append(
                {
                    "seed": case["seed"],
                    "scenario": case["scenario"],
                    "setting": variant,
                    "pedigree_sha256": sha(pedigree),
                    "observed_genotypes_sha256": sha(observed),
                    "full_probability_output_sha256": sha(raw),
                    "target_panel_sha256": sha(panel),
                }
            )
            print(case["key"], variant, flush=True)
    (work / "receipts.json").write_text(
        json.dumps(
            {
                "packages": {
                    k: version(k) for k in ("AlphaPeel", "numpy", "numba", "llvmlite")
                },
                "python": platform.python_version(),
                "runs": receipts,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    main(p.parse_args().work.resolve())
