"""Verify complete external engine outputs and freeze target-only panels before scoring."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import re
from pathlib import Path

from run import ARMS, checked, sha, write_json


def freeze(folder):
    design = json.loads((folder / "design.json").read_bytes())
    runs = []
    records = []
    for arm in ARMS:
        for chrom in range(1, 23):
            key = f"{arm}/chr{chrom:02}"
            panel = design["panels"][key]
            inp = folder / "inputs" / key
            output = folder / "results" / key
            receipt = json.loads((output / "run.json").read_bytes())
            if receipt["key"] != key:
                raise ValueError("Run key mismatch")
            for name, h in panel["input_sha256"].items():
                checked(inp / name, h)
            for name, h in receipt["files"].items():
                checked(output / name, h)
            n_iv = design["saved_IVs"]
            if (inp / "gigi.par").read_text().splitlines()[2] != str(n_iv):
                raise ValueError("Wrong number of requested IVs")
            gl = (output / "gl.log").read_text()
            gigi = (output / "gigi.log").read_text()
            if (
                "MCMC sampling completed" not in gl
                or "Done calculating genotype probabilities for 112 markers!"
                not in gigi
            ):
                raise ValueError("External engine did not complete")
            seeds = (inp / "sampler.seed").read_text().split()[-2:]
            if not all(s in gl for s in seeds):
                raise ValueError("MORGAN RNG seeds mismatch")
            match = re.search(r"The number of meioses read = (\d+)", gigi)
            meioses = int(match.group(1))
            with gzip.open(output / "framework.IVs.gz", "rt") as raw:
                n_data = sum(1 for line in raw if line.strip())
            if n_data != meioses * n_iv:
                raise ValueError(
                    f"MORGAN IV realization count mismatch in {key}: {n_data} records for {meioses} meioses and {n_iv} draws"
                )
            consistency = (output / "impute.consistentIV").read_text().splitlines()
            if consistency[0] != "Pedigree 1":
                raise ValueError("Unexpected pedigree in consistency file")
            support = list(map(int, consistency[1:]))
            n_markers = len(panel["rsids"])
            if len(support) != n_markers or not all(0 <= s <= n_iv for s in support):
                raise ValueError("Invalid IV support")
            with gzip.open(output / "impute.prob.gz", "rt") as handle:
                subjects = [r.split() for r in handle]
            if [row[0] for row in subjects] != list(map(str, range(1, 96))):
                raise ValueError("GIGI subject order/coverage mismatch")
            row = subjects[design["target_numeric_id"] - 1][1:]
            if len(row) != 3 * n_markers:
                raise ValueError("Target posterior shape mismatch")
            for i, (rs, s) in enumerate(zip(panel["rsids"], support, strict=True)):
                gp = row[3 * i : 3 * i + 3]
                nums = list(map(float, gp))
                if (s == 0 and any(nums)) or (
                    s > 0
                    and (
                        any(not math.isfinite(p) or not 0 <= p <= 1 for p in nums)
                        or abs(sum(nums) - 1) > 0.000003
                    )
                ):
                    raise ValueError(f"GP/support disagreement in {key} {rs}: {gp} {s}")
                framework = i in panel["framework_indices"]
                if framework and not s:
                    raise ValueError("No consistent IV at framework marker")
                records.append([arm, chrom, rs, int(framework), s, n_iv, *gp])
            runs.append(
                {
                    "key": key,
                    "run_sha256": sha(output / "run.json"),
                    "input_hashes_sha256": hashlib.sha256(
                        json.dumps(panel["input_sha256"], sort_keys=True).encode()
                    ).hexdigest(),
                    "n_meioses": meioses,
                    "n_realizations": n_iv,
                    "gl_auto_sha256": receipt["gl_auto_sha256"],
                    "gigi_sha256": receipt["gigi_sha256"],
                    "engine_output_sha256": receipt["files"],
                }
            )
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "arm",
            "chromosome",
            "rsid",
            "framework",
            "consistent_iv",
            "retained_iv",
            "p0",
            "p1",
            "p2",
        ]
    )
    writer.writerows(records)
    target = folder / "target_predictions.csv.gz"
    target.write_bytes(gzip.compress(stream.getvalue().encode("ascii"), mtime=0))
    receipt = {
        "target": design["target"],
        "rows": len(records),
        "design_sha256": sha(folder / "design.json"),
        "predictions_sha256": sha(target),
        "runs": runs,
    }
    write_json(folder / "freeze.json", receipt)
    print(f"{target}: {len(records)} rows; sha256 {receipt['predictions_sha256']}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", type=Path)
    freeze(p.parse_args().panel)
