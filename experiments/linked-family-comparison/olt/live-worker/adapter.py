"""Build template for the local AlphaPeel Olt executable."""

from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
import csv
import hashlib
from importlib.metadata import distribution
import json
import math
import os
from pathlib import Path
import platform
import random
import stat
import sys
from types import SimpleNamespace

LOCK = None  # Populated by setup.py in the private executable only.
PACKAGES = {
    "AlphaPeel": "1.4.0",
    "numpy": "2.2.6",
    "numba": "0.61.2",
    "llvmlite": "0.44.0",
}
PYTHON_VERSION = "3.12.14"
ALPHAPEEL_ENTRY_SHA256 = "8cadafcd1a3651a22bd1df068f7c9248aebf2bbc282eab64475efaf803e33adc"
ALPHAPEEL_MAP_SHA256 = "9d868ce4c0d1411c2db7c18a80d441c1975dcdcaf0b146e9afe6f9bd1f81b88c"
SEED = 100
CHROMOSOMES = tuple(range(1, 23))
MARKERS_PER_CHROMOSOME = 112
METHOD = "alphapeel-linked"
COHORT = "best_case"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def hash_file(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def runtime_fingerprint():
    if platform.python_version() != PYTHON_VERSION:
        raise ValueError("Python must match the tested 3.12.14 runtime")
    packages = {}
    for name, expected in PACKAGES.items():
        dist = distribution(name)
        if dist.version != expected or not dist.files:
            raise ValueError(f"{name} must match the tested {expected} installation")
        fingerprint = hashlib.sha256()
        for path in sorted(dist.files, key=str):
            parts = path.parts
            if ".." in parts or "__pycache__" in parts or parts[0].endswith(".dist-info"):
                continue
            full_path = Path(dist.locate_file(path))
            fingerprint.update(str(path).encode("utf-8") + b"\0")
            fingerprint.update(bytes.fromhex(hash_file(full_path)))
        packages[name] = {"version": expected, "sha256": fingerprint.hexdigest()}
    dist = distribution("AlphaPeel")
    pins = {
        "tinypeel/tinypeel.py": ALPHAPEEL_ENTRY_SHA256,
        "tinypeel/peeling/peeling_info_module.py": ALPHAPEEL_MAP_SHA256,
    }
    for filename, expected in pins.items():
        if hash_file(Path(dist.locate_file(filename))) != expected:
            raise ValueError("AlphaPeel source differs from the verified study")
    return {
        "python_version": PYTHON_VERSION,
        "python_sha256": hash_file(Path(sys.executable)),
        "packages": packages,
    }


def checked_open(path, expected, size_limit):
    # The prepared bundle is local and operator-owned. Copy verified bytes into
    # private scratch before any engine open instead of sharing mutable inputs.
    if path.is_symlink() or not path.is_file():
        raise ValueError("a prepared input is absent or is not a regular file")
    with path.open("rb") as file:
        data = file.read(size_limit + 1)
    if len(data) > size_limit or digest(data) != expected:
        raise ValueError("a prepared input differs from its SHA-256")
    return data


def temporary_inputs(bundle, scratch):
    plan_bytes = checked_open(bundle / "bundle.json", LOCK["bundle_sha256"], 300_000)
    plan = json.loads(plan_bytes)
    if (plan["cohort"], plan["target_id"], plan["assembly"]) != (
        COHORT, "synthetic-olt-elena", "GRCh37/hg19"
    ):
        raise ValueError("unexpected Olt cohort, target, or assembly")
    observers = plan["observers"]
    if len(observers) != 86 or len(set(observers)) != 86 or plan["target_id"] in observers:
        raise ValueError("invalid observer roster")
    ped = checked_open(bundle / "family.ped", plan["pedigree_sha256"], 30_000)
    (scratch / "family.ped").write_bytes(ped)
    catalog_bytes = checked_open(bundle / "markers.tsv", plan["catalog_sha256"], 150_000)
    markers = list(csv.DictReader(catalog_bytes.decode("ascii").splitlines(), delimiter="\t"))
    if len(markers) != 22 * MARKERS_PER_CHROMOSOME or len({m["rsid"] for m in markers}) != len(markers):
        raise ValueError("invalid Olt marker catalog")
    if set(plan["chromosomes"]) != {str(chrom) for chrom in CHROMOSOMES}:
        raise ValueError("expected all 22 autosomes")
    for chrom in CHROMOSOMES:
        info = plan["chromosomes"][str(chrom)]
        stem = f"chr{chrom:02}"
        chromosome = markers[(chrom - 1) * MARKERS_PER_CHROMOSOME:chrom * MARKERS_PER_CHROMOSOME]
        if any(row["chromosome"] != str(chrom) for row in chromosome):
            raise ValueError("catalog chromosome order changed")
        geno = checked_open(bundle / f"{stem}.geno", info["observed_sha256"], 100_000)
        rows = [line.split() for line in geno.decode("ascii").splitlines()]
        if [row[0] for row in rows] != observers or any(
            len(row) != MARKERS_PER_CHROMOSOME + 1 or set(row[1:]) - {"0", "1", "2", "9"}
            for row in rows
        ):
            raise ValueError("observer genotypes do not match the Olt input contract")
        (scratch / f"{stem}.geno").write_bytes(geno)
        chrom_map = checked_open(bundle / f"{stem}.map", info["map_sha256"], 20_000)
        map_rows = [line.split() for line in chrom_map.decode("ascii").splitlines()]
        if [row[:2] for row in map_rows] != [[m["rsid"], m["chromosome"]] for m in chromosome]:
            raise ValueError("recombination map markers do not match the catalog")
        (scratch / f"{stem}.map").write_bytes(chrom_map)
    return plan, markers


def call_marker(marker, probabilities):
    if len(probabilities) != 3 or not all(math.isfinite(p) and 0 <= p <= 1 for p in probabilities):
        raise ValueError("invalid engine posterior")
    if abs(sum(probabilities) - 1) > 0.000003:
        raise ValueError("engine probabilities are not normalized")
    ref, alt = marker["ref"], marker["alt"]
    dosage = probabilities.index(max(probabilities))
    state, alleles = "unresolved", []
    if probabilities[dosage] >= 0.90:
        state, alleles = "two_copy", sorted([ref] * (2 - dosage) + [alt] * dosage)
    else:
        ref_present, alt_present = 1 - probabilities[2], 1 - probabilities[0]
        if max(ref_present, alt_present) >= 0.90:
            state, alleles = "one_copy", [alt if alt_present > ref_present else ref]
    return {
        "marker_id": marker["rsid"],
        "chromosome": int(marker["chromosome"]),
        "position": int(marker["position"]),
        "ref_allele": ref,
        "alt_allele": alt,
        "state": state,
        "alleles": alleles,
        "probabilities": probabilities,
    }


def engine_modules(scratch):
    # All numerical libraries remain in this one interpreter process.
    for key in ("NUMBA_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                "MKL_NUM_THREADS", "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ[key] = "1"
    os.environ["NUMBA_CACHE_DIR"] = str(scratch / "numba-cache")
    sys.pycache_prefix = str(scratch / "pycache")
    import numpy as np
    from tinypeel.peeling import peeling_info_module as peeling
    from tinypeel.tinypeel import main as alpha
    from tinypeel.tinyhouse.InputOutput import setNumbaSeeds
    return np, peeling, alpha, setNumbaSeeds


def fits(plan, markers, scratch, engine):
    np, peeling, alpha, set_numba_seeds = engine
    calls = []
    max_map_error = 0.0
    with open(os.devnull, "w") as quiet:
        for chrom in CHROMOSOMES:
            stem = f"chr{chrom:02}"
            chromosome = markers[(chrom - 1) * MARKERS_PER_CHROMOSOME:chrom * MARKERS_PER_CHROMOSOME]
            info = plan["chromosomes"][str(chrom)]
            chrom_map = scratch / f"{stem}.map"
            map_input = SimpleNamespace(map_file=str(chrom_map), stopsnp=None)
            transitions = SimpleNamespace(
                n_loci=MARKERS_PER_CHROMOSOME,
                transmission_rate=np.empty(MARKERS_PER_CHROMOSOME - 1, dtype=np.float32),
            )
            positions = [int(marker["position"]) for marker in chromosome]
            expected = [-0.5 * math.expm1(-2 * (right - left) / 100_000_000)
                        for left, right in zip(positions, positions[1:])]
            peeling.set_map_positions(transitions, map_input)
            peeling.setup_transmission(info["rec_length"], transitions)
            error = float(np.max(np.abs(transitions.transmission_rate - expected)))
            if not error < 1e-7:
                raise ValueError("engine map transitions differ from the Olt protocol")
            max_map_error = max(max_map_error, error)
            random.seed(SEED)
            np.random.seed(SEED)
            set_numba_seeds(SEED)
            out = scratch / stem
            with redirect_stdout(quiet), redirect_stderr(quiet):
                alpha([
                    "-ped_file", str(scratch / "family.ped"),
                    "-geno_file", str(scratch / f"{stem}.geno"),
                    "-map_file", str(chrom_map),
                    "-rec_length", f"{info['rec_length']:.8f}",
                    "-method", "multi",
                    "-n_cycle", "5",
                    "-out_digits", "6",
                    "-geno_prob",
                    "-no_dosage",
                    "-out_file", str(out),
                ])
            with out.with_suffix(".geno_prob.txt").open() as file:
                rows = [line.split()[1:] for line in file if line.startswith(plan["target_id"] + " ")]
            if len(rows) != 3 or any(len(row) != MARKERS_PER_CHROMOSOME for row in rows):
                raise ValueError("target posterior is missing or incomplete")
            calls.extend(call_marker(marker, list(map(float, values))) for marker, values in
                         zip(chromosome, zip(*rows, strict=True), strict=True))
    return calls, max_map_error


def execute(check_only):
    if LOCK is None:
        raise ValueError("launch the prepared adapter")
    working_dir = Path.cwd()
    directory_info = working_dir.stat()
    staged_executable = Path(sys.argv[0]).resolve()
    protected_directories = (
        Path(LOCK["source_dir"]),
        Path(LOCK["bundle_dir"]).parent,
        Path(sys.prefix).resolve(),
    )
    if (directory_info.st_uid != os.geteuid()
            or stat.S_IMODE(directory_info.st_mode) != 0o700
            or any(working_dir.is_relative_to(path) for path in protected_directories)
            or any(path != staged_executable for path in working_dir.iterdir())):
        raise ValueError("the worker must supply a private temporary working directory")
    runtime = runtime_fingerprint()
    if runtime != LOCK["runtime"]:
        raise ValueError("the private AlphaPeel installation differs from its operator pin")
    scratch = working_dir / "alpha-scratch"
    scratch.mkdir(mode=0o700)
    plan, markers = temporary_inputs(Path(LOCK["bundle_dir"]), scratch)
    engine = engine_modules(scratch)
    if check_only:
        return {"ready": True, "method": METHOD, "input_sha256": LOCK["bundle_sha256"]}
    calls, max_map_error = fits(plan, markers, scratch, engine)
    counts = Counter(call["state"] for call in calls)
    return {
        "family": "olt",
        "target_id": plan["target_id"],
        "cohort": COHORT,
        "method": METHOD,
        "assembly": plan["assembly"],
        "input_sha256": LOCK["bundle_sha256"],
        "provenance": {
            "engine": "AlphaPeel",
            "engine_version": PACKAGES["AlphaPeel"],
            "model": "multilocus",
            "synthetic": True,
            "study_seed": 74001,
            "engine_seed": SEED,
            "observer_count": len(plan["observers"]),
            "chromosome_fits": len(CHROMOSOMES),
            "peeling_cycles": 5,
            "probability_threshold": 0.90,
            "probability_order": ["REF/REF", "REF/ALT", "ALT/ALT"],
            "map_policy": "simulator_haldane_intervals",
            "max_abs_map_transition_error": max_map_error,
            "runtime": runtime,
        },
        "summary": {"total": len(calls), **{
            state: counts[state] for state in ("two_copy", "one_copy", "unresolved", "conflict")
        }},
        "calls": calls,
    }


def main():
    if LOCK is None and sys.argv[1:] == ["--inspect-runtime"]:
        result = runtime_fingerprint()
    elif sys.argv[1:] in ([], ["--check-install"]):
        result = execute(check_only=len(sys.argv) == 2)
    else:
        raise ValueError("the only supported argument is --check-install")
    print(json.dumps(result, separators=(",", ":"), allow_nan=False), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as error:
        print(f"Olt AlphaPeel adapter: {error}", file=sys.stderr)
        sys.exit(1)
    except (OSError, KeyError, ImportError, IndexError):
        print("Olt AlphaPeel adapter: incomplete local installation or invalid input", file=sys.stderr)
        sys.exit(1)
