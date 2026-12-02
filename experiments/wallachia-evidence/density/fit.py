"""Run the upstream entry point on inputs only, preserving target predictions."""
import argparse
import contextlib
import csv
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import random
import resource
import time

for key in ["NUMBA_NUM_THREADS","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"]:
    os.environ[key] = "1"
import numpy as np
from tinypeel.tinyhouse.InputOutput import setNumbaSeeds
from tinypeel.tinypeel import main as alphapeel


def main(inputs, destination, no_phase_founder=False):
    assert version("AlphaPeel") == "1.4.0"
    destination.mkdir(exist_ok=True, parents=True)
    receipts = []
    start = time.monotonic()
    for case in sorted(inputs.iterdir()):
        if not case.is_dir():
            continue
        anchors = [line.split()[1] for line in (case/"sparse"/"chr22.map").read_text().splitlines()]
        # Alternate arm order across seed pairs to balance cold-start overhead.
        arms = ("sparse","dense") if int(case.name[1:]) % 2 else ("dense","sparse")
        for arm in arms:
            directory = (case/arm).resolve()
            result = destination / case.name / arm
            result.mkdir(parents=True, exist_ok=True)
            index = {line.split()[1]: i for i,line in enumerate((directory/"chr22.map").read_text().splitlines())}
            argv = ["-ped_file",str(directory/"family.ped"),"-geno_file",str(directory/"observed.geno"),
                    "-map_file",str(directory/"chr22.map"),"-method","multi","-rec_length","0.25172836",
                    "-n_cycle","5","-out_digits","6","-no_dosage","-geno_prob",
                    "-out_file",str((result/"alpha").resolve())]
            if no_phase_founder:
                argv.append("-no_phase_founder")
            t = time.monotonic()
            with (result/"log.txt").open("w") as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                random.seed(100)
                np.random.seed(100)
                setNumbaSeeds(100)
                alphapeel(argv)
            full = result/"alpha.geno_prob.txt"
            rows = [r.split()[1:] for r in full.read_text().splitlines() if r.startswith("synthetic-vlad-iii ")]
            assert len(rows)==3 and all(len(r)==len(index) for r in rows)
            gp = result/"anchor_predictions.tsv"
            with gp.open("w", newline="") as f:
                writer = csv.writer(f, delimiter="\t", lineterminator="\n")
                writer.writerow(["marker","p0","p1","p2"])
                for a in anchors:
                    writer.writerow([a,*[r[index[a]] for r in rows]])
            digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
            receipts.append(dict(case=case.name,arm=arm,seconds=round(time.monotonic()-t,3),
                                 peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                 raw_output_sha256=digest(full),target_prediction_sha256=digest(gp)))
            print(case.name,arm,receipts[-1]["seconds"],flush=True)
    assert len(receipts)==24
    receipt = {"package_versions":{n:version(n) for n in ("AlphaPeel","numba","numpy","llvmlite")},
               "python":platform.python_version(),"system":platform.platform(),"machine":platform.machine(),
               "seconds":round(time.monotonic()-start,3),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "runs":receipts}
    (destination/"inference.json").write_text(json.dumps(receipt,indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs",type=Path)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--no-phase-founder",action="store_true",help="exploratory sensitivity setting")
    a=parser.parse_args()
    main(a.inputs, a.destination, a.no_phase_founder)
