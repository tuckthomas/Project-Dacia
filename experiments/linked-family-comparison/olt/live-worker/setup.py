"""Prepare a private, observer-only Olt linked AlphaPeel executable and input bundle."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[3]
FIXTURE = SOURCE / "fixtures" / "synthetic" / "olt"
PINNED_MANIFEST = "048cd1d9766ff2281ee8c0eb962fbd23ca1c2054178a2bb167962dabb71cf0cb"
PINNED_MARKERS = "349c481ead3ce4616982476507c2ff57a79f6f4616c3665658490c0c5fbeaa88"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def prepare_observers(staging, final):
    manifest_bytes = (FIXTURE / "manifest.json").read_bytes()
    catalog = (FIXTURE / "markers.tsv").read_bytes()
    manifest = json.loads(manifest_bytes)
    if not manifest["fictional_people"] or (
        digest(manifest_bytes), digest(catalog)
    ) != (PINNED_MANIFEST, PINNED_MARKERS):
        raise ValueError("this adapter requires the pinned fictional Olt fixture")
    spec = importlib.util.spec_from_file_location(
        "olt_observed_preparation", HERE.parent / "multilocus" / "prepare.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    bundle = staging / "inputs"
    bundle.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix="observed-preparation-", dir=staging) as workspace:
        prepared = Path(workspace) / "prepared"
        module.prepare(FIXTURE, prepared)
        plan = json.loads((prepared / "plan.json").read_bytes())
        cohort = plan["cohorts"]["best_case"]
        if len(cohort["ids"]) != 86 or plan["target"] in cohort["ids"]:
            raise ValueError("invalid best-case observer roster")
        shutil.copyfile(prepared / "family.ped", bundle / "family.ped")
        (bundle / "markers.tsv").write_bytes(catalog)
        metadata = {
            "cohort": "best_case",
            "target_id": plan["target"],
            "assembly": manifest["assembly"],
            "observers": cohort["ids"],
            "source_observed_report_hashes": [row["sha256"] for row in cohort["reports"]],
            "catalog_sha256": PINNED_MARKERS,
            "pedigree_sha256": plan["family_ped_sha256"],
            "manifest_sha256": PINNED_MANIFEST,
            "chromosomes": {},
        }
        for chrom, info in plan["chromosomes"].items():
            stem = f"chr{int(chrom):02}"
            original_map = prepared / stem / "chrom.map"
            original_geno = prepared / stem / "best_case.geno"
            shutil.copyfile(original_map, bundle / f"{stem}.map")
            shutil.copyfile(original_geno, bundle / f"{stem}.geno")
            metadata["chromosomes"][chrom] = {
                "rec_length": info["rec_length"],
                "map_sha256": info["map_sha256"],
                "observed_sha256": info["genotypes"]["best_case"],
            }
    encoded = (json.dumps(metadata, sort_keys=True, separators=(",", ":")) + "\n").encode()
    (bundle / "bundle.json").write_bytes(encoded)
    for file in bundle.iterdir():
        file.chmod(0o400)
    return {"bundle_dir": str(final / "inputs"), "bundle_sha256": digest(encoded)}


def setup(interpreter, output):
    # Preserve a venv's entry path. Resolving its final symlink loses the venv.
    if (not interpreter.is_absolute() or not interpreter.is_file()
            or not os.access(interpreter, os.X_OK)
            or any(c.isspace() for c in str(interpreter))
            or len(os.fsencode(interpreter)) > 200):
        raise ValueError("provide an executable absolute Python path without whitespace")
    interpreter = interpreter.parent.resolve() / interpreter.name
    if interpreter.is_relative_to(SOURCE) or interpreter.resolve().is_relative_to(SOURCE):
        raise ValueError("the interpreter must be installed outside the repository")
    if not output.is_absolute() or output.exists() or output.is_symlink():
        raise ValueError("provide a new absolute installation path")
    output = output.parent.resolve(strict=True) / output.name
    if output.is_relative_to(SOURCE):
        raise ValueError("the private installation must reside outside the repository")
    template = HERE / "adapter.py"
    inspected = subprocess.run(
        [str(interpreter), "-IB", str(template), "--inspect-runtime"],
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        check=True,
        timeout=30,
    )
    runtime = json.loads(inspected.stdout)
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix=".olt-live-setup-", dir=output.parent) as container:
        staging = Path(container) / "install"
        staging.mkdir(mode=0o700)
        lock = prepare_observers(staging, output)
        lock["runtime"] = runtime
        lock["source_dir"] = str(SOURCE)
        marker = "LOCK = None"
        content = template.read_text()
        if content.count(marker) != 1:
            raise ValueError("adapter template lock marker changed")
        content = f"#!{interpreter} -IB\n" + content.replace(marker, f"LOCK = {lock!r}")
        launcher = staging / "run-olt-alpha"
        launcher.write_text(content)
        launcher.chmod(0o500)
        if output.exists() or output.is_symlink():
            raise ValueError("installation destination already exists")
        staging.rename(output)
    launcher_sha = digest(content.encode())
    return {
        "DACIA_LINKED_OLT_EXECUTABLE": str(output / "run-olt-alpha"),
        "DACIA_LINKED_OLT_SHA256": launcher_sha,
        "queue_version": f"olt-linked-v1:{launcher_sha}",
        "bundle_sha256": lock["bundle_sha256"],
        "runtime": runtime,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--engine-python", required=True, type=Path)
    cli.add_argument("--install-dir", required=True, type=Path)
    args = cli.parse_args()
    print(json.dumps(setup(args.engine_python, args.install_dir), indent=2))
