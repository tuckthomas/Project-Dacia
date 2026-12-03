"""Compare a frozen live AlphaPeel result to the separate held-out Olt study."""

import argparse
from collections import Counter
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parents[3] / "fixtures" / "synthetic" / "olt"
STUDY = HERE.parent / "multilocus"
MAX_BYTES = 4 * 1024 * 1024
ENGINE_PACKAGES = {"AlphaPeel": "1.4.0", "numpy": "2.2.6", "numba": "0.61.2", "llvmlite": "0.44.0"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def emitted_state(gp, marker):
    if len(gp) != 3 or not all(math.isfinite(value) and 0 <= value <= 1 for value in gp):
        raise ValueError("invalid probability vector")
    if abs(sum(gp) - 1) > 0.000003:
        raise ValueError("invalid probability sum")
    ref, alt = marker.ref, marker.alt
    most_likely = sorted(range(3), key=lambda idx: (-gp[idx], idx))[0]
    if gp[most_likely] >= 0.90:
        pair = [(ref, ref), (ref, alt), (alt, alt)][most_likely]
        return "two_copy", sorted(pair), most_likely
    present = [1 - gp[2], 1 - gp[0]]
    one = int(present[1] > present[0])
    if present[one] >= 0.90:
        return "one_copy", [(ref, alt)[one]], one
    return "unresolved", [], None


def reference_probabilities():
    receipt = json.loads((STUDY / "receipts.json").read_bytes())
    ref_blob = (STUDY / "target_predictions.csv.gz").read_bytes()
    if digest(ref_blob) != receipt["predictions_sha256"]:
        raise ValueError("frozen historical posterior study differs from its receipt")
    rows = csv.DictReader(io.StringIO(gzip.decompress(ref_blob).decode("ascii")))
    selected = {}
    for row in rows:
        if row["arm"] == "best_case" and row["method"] == "multi":
            rsid = row["rsid"]
            if rsid in selected:
                raise ValueError("duplicate stored marker")
            selected[rsid] = int(row["chromosome"]), [float(row[f"p{i}"]) for i in range(3)]
    return receipt, selected


def verify(result_path):
    with result_path.open("rb") as file:
        blob = file.read(MAX_BYTES + 1)
    if len(blob) > MAX_BYTES:
        raise ValueError("worker result exceeds the size budget")
    live = json.loads(blob)
    if [live[k] for k in ("family", "target_id", "method", "cohort", "assembly")] != [
        "olt", "synthetic-olt-elena", "alphapeel-linked", "best_case", "GRCh37/hg19"
    ]:
        raise ValueError("unexpected linked result identity")
    historical, reference_gp = reference_probabilities()
    runtime = live["provenance"]["runtime"]
    package_versions = {name: pin["version"] for name, pin in runtime["packages"].items()}
    if package_versions != ENGINE_PACKAGES or runtime["python_version"] != historical["python"]:
        raise ValueError("runtime versions differ from the known fit")
    if live["provenance"]["chromosome_fits"] != 22 or not live["provenance"]["max_abs_map_transition_error"] < 1e-7:
        raise ValueError("run did not report 22 validated Haldane-linked fits")

    sys.path.insert(0, str(FIXTURE))
    import experiment as olt

    manifest, pedigree, catalog, _ = olt.inputs(FIXTURE)
    chosen = next(row for row in manifest["scenarios"] if row["id"] == "best_case")
    if len(chosen["observed"]) != 86 or live["target_id"] in {row["id"] for row in chosen["observed"]}:
        raise ValueError("unexpected source cohort")
    if live["provenance"]["observer_count"] != len(chosen["observed"]):
        raise ValueError("worker provenance has the wrong observer count")
    counts = Counter()
    frozen = []
    for (rsid, marker), call in zip(catalog.items(), live["calls"], strict=True):
        meta = ("marker_id", "chromosome", "position", "ref_allele", "alt_allele")
        if [call[key] for key in meta] != [rsid, marker.chromosome, marker.position, marker.ref, marker.alt]:
            raise ValueError(f"mismatched result marker {rsid}")
        gp = call["probabilities"]
        if reference_gp.pop(rsid) != (marker.chromosome, gp):
            raise ValueError(f"fresh posterior differs from the stored study at {rsid}")
        state, alleles, value = emitted_state(gp, marker)
        if (call["state"], call["alleles"]) != (state, alleles):
            raise ValueError(f"state or alleles disagree with posterior at {rsid}")
        counts[state] += 1
        frozen.append((state, value, gp))
    if reference_gp or len(frozen) != 2464:
        raise ValueError("posterior coverage differs from the study")
    if live["summary"] != {"total": 2464, **{key: counts[key] for key in (
        "two_copy", "one_copy", "unresolved", "conflict"
    )}}:
        raise ValueError("live result summary disagrees with emitted calls")

    # References above contain predictions alone. Open the held-out target now.
    comparison = olt.comparison(FIXTURE, manifest, catalog)
    mask = digest(bytes(value != 9 for value in comparison))
    summary = json.loads((STUDY / "summary.json").read_bytes())
    if mask != summary["comparison_mask_sha256"]:
        raise ValueError("held-out eligibility mask differs from the frozen study")
    a, b = olt.genomes(pedigree, list(catalog.values()), manifest["seed"])[manifest["target_id"]]
    dosages = [x + y for x, y in zip(a, b, strict=True)]
    metrics = Counter()
    for (state, value, gp), masked, truth in zip(frozen, comparison, dosages, strict=True):
        if masked == 9:
            continue
        if masked != truth:
            raise ValueError("target comparison differs from the simulator")
        metrics["n"] += 1
        metrics["argmax_correct"] += gp.index(max(gp)) == truth
        metrics["ties"] += gp.count(max(gp)) > 1
        if state == "two_copy":
            metrics["complete"] += 1
            metrics["complete_correct"] += value == truth
        elif state == "one_copy":
            metrics["one_copy"] += 1
            metrics["one_copy_correct"] += (truth < 2 if value == 0 else truth > 0)
        else:
            metrics["none"] += 1
    expected = next(row for row in summary["whole_panel"]
                    if row["arm"] == "best_case" and row["method"] == "multilocus_matched")
    if any(metrics[field] != value for field, value in expected.items() if field not in ("arm", "method")):
        raise ValueError("live predictions differ from the held-out study counts")
    return {
        "result_sha256": digest(blob),
        "result_bytes": len(blob),
        "input_sha256": live["input_sha256"],
        "verified_probability_rows": len(frozen),
        "mask_sha256": mask,
        "held_out_scores": dict(metrics),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("result", type=Path)
    print(json.dumps(verify(cli.parse_args().result), indent=2))
