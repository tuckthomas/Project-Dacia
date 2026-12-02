"""Run equal-depth Monte Carlo sensitivity on deterministic 100-vector subsets of chain 2."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import io
import json
import math
import os
from pathlib import Path
import re
import shutil

from run import ARMS, checked, command, sha, write_json


def sample(panel, key, design, work, output, gigi):
    info = design["panels"][key]
    raw = panel / "results" / key
    receipt = json.loads((raw / "run.json").read_bytes())
    n = int(
        re.search(
            r"The number of meioses read = (\d+)", (raw / "gigi.log").read_text()
        )[1]
    )
    job = work / key
    job.mkdir(parents=True, exist_ok=True)
    out = output / "target" / key
    out.mkdir(parents=True, exist_ok=True)
    for name, h in info["input_sha256"].items():
        shutil.copyfile(checked(panel / "inputs" / key / name, h), job / name)
    ivpath = checked(raw / "framework.IVs.gz", receipt["files"]["framework.IVs.gz"])
    with gzip.open(ivpath, "rb") as source, (job / "framework.IVs").open("wb") as dest:
        lines = 0
        kept = 0
        for i, line in enumerate(source):
            if (i // n + 1) % 10 == 0:
                dest.write(line)
                kept += 1
            lines += 1
    if lines != 1000 * n or kept != 100 * n:
        raise ValueError("Wrong realization count")
    params = (job / "gigi.par").read_text().splitlines()
    if params[2] != "1000":
        raise ValueError("Expected original sample of 1000")
    params[2] = "100"
    (job / "gigi.par").write_text("\n".join(params) + "\n")
    command(job, [gigi, "gigi.par", f"-seed={info['gigi_seed']}"], "gigi.log")
    prob = (job / "impute.prob").read_text().splitlines()
    who, *gp = prob[design["target_numeric_id"] - 1].split()
    support = list(map(int, (job / "impute.consistentIV").read_text().splitlines()[1:]))
    if (
        who != str(design["target_numeric_id"])
        or len(prob) != 95
        or len(gp) != 3 * len(support)
        or len(support) != len(info["rsids"])
    ):
        raise ValueError("Subsampled target output shape mismatch")
    target = io.StringIO()
    rows = csv.writer(target, lineterminator="\n")
    for j, rs in enumerate(info["rsids"]):
        triplet = gp[j * 3 : j * 3 + 3]
        numeric = list(map(float, triplet))
        if (
            not all(math.isfinite(v) and 0 <= v <= 1 for v in numeric)
            or abs(sum(numeric) - (support[j] > 0)) > 3e-6
        ):
            raise ValueError("Subsampled GP/support disagreement")
        rows.writerow(
            [
                info["arm"],
                info["chromosome"],
                rs,
                int(j in info["framework_indices"]),
                support[j],
                100,
                *triplet,
            ]
        )
    (out / "target.csv").write_text(target.getvalue())
    write_json(
        out / "run.json",
        {
            "sampled_from": receipt["files"]["framework.IVs.gz"],
            "meioses_per_realization": n,
            "selected_IV_sha256": sha(job / "framework.IVs"),
            "gigi_sha256": sha(gigi),
            "gigi_par_sha256": sha(job / "gigi.par"),
            "gigi_gp_sha256": sha(job / "impute.prob"),
            "consistent_iv_sha256": sha(job / "impute.consistentIV"),
            "gigi_log_sha256": sha(job / "gigi.log"),
            "target_sha256": sha(out / "target.csv"),
        },
    )


def combine(parent, output):
    blocks = ["arm,chromosome,rsid,framework,consistent_iv,retained_iv,p0,p1,p2\n"]
    receipts = []
    for arm in ARMS:
        for chrom in range(1, 23):
            key = f"{arm}/chr{chrom:02}"
            d = output / "target" / key
            rec = json.loads((d / "run.json").read_bytes())
            blocks.append(checked(d / "target.csv", rec["target_sha256"]).read_text())
            receipts.append({"key": key, "receipt_sha256": sha(d / "run.json"), **rec})
    predictions = output / "target_predictions.csv.gz"
    predictions.write_bytes(gzip.compress("".join(blocks).encode("ascii"), mtime=0))
    write_json(
        output / "freeze.json",
        {
            "source_design_sha256": sha(parent / "chain2/design.json"),
            "predictions_sha256": sha(predictions),
            "runs": receipts,
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("study", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--gigi", type=Path, default=os.environ.get("GIGI_BINARY"))
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument(
        "--available",
        action="store_true",
        help="compute completed 1,000-IV inputs only; combine once all 44 exist",
    )
    args = p.parse_args()
    if not args.gigi:
        p.error("Supply --gigi or GIGI_BINARY")
    parent = args.study / "chain2"
    output = args.study / "alternate100"
    design = json.loads((parent / "design.json").read_bytes())
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        jobs = [
            pool.submit(
                sample, parent, k, design, args.work, output, args.gigi.resolve()
            )
            for k in design["panels"]
            if not (output / "target" / k / "run.json").exists()
            and (not args.available or (parent / "results" / k / "run.json").exists())
        ]
        for job in jobs:
            job.result()
    if all((output / "target" / k / "run.json").exists() for k in design["panels"]):
        combine(args.study, output)
