"""Freeze the three public synthetic cohorts for the native Mendelian worker."""

import argparse
from collections import defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parents[1] / "fixtures/synthetic"
COHORTS = {
    "wallachia": "baseline",
    "transylvania": "add_target_parents",
    "olt": "rich_extended",
}


def verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"source digest mismatch: {path.name}")
    return data


def observers(manifest, cohort):
    entries = {sample["person_id"]: sample["files"] for sample in manifest["samples"]}
    if cohort == "baseline":
        series = manifest["observed_cohort"]
        ids_paths = zip(series["person_ids"], series["input_files"], strict=True)
    else:
        selected = next(s for s in manifest["scenarios"] if s["id"] == cohort)
        for item in selected["observed"]:
            meta = entries[item["id"]][item["vendor"]]
            if (meta["path"], meta["sha256"]) != (item["path"], item["sha256"]):
                raise ValueError("cohort evidence does not match its source report")
        ids_paths = [(s["id"], s["path"]) for s in selected["observed"]]
    seen = set()
    for person, path in ids_paths:
        if person == manifest["target_id"] or person in seen:
            raise ValueError("target or duplicate observer")
        seen.add(person)
        for vendor, meta in entries[person].items():
            if path == meta["path"]:
                break
        else:
            raise ValueError("unlisted observation source")
        if Path(path).parts[:2] != ("dna", vendor) or ".." in Path(path).parts:
            raise ValueError("unexpected observation path")
        yield person, vendor, meta


def normalize(fixture, person, vendor, meta, catalog):
    path = fixture / meta["path"]
    blob = verified(path, meta["sha256"])
    raw = gzip.decompress(blob) if path.suffix == ".gz" else blob
    text = raw.decode("ascii")
    if "SIMULATED" not in text.splitlines()[0] or f"# Sample {person} |" not in text:
        raise ValueError("unexpected simulation or sample header")
    ancestry = vendor == "ancestry"
    rows = csv.reader(
        (r for r in text.splitlines() if not r.startswith("#")),
        delimiter="\t" if ancestry else ",",
    )
    expected = (
        ["rsid", "chromosome", "position", "allele1", "allele2"]
        if ancestry
        else ["RSID", "CHROMOSOME", "POSITION", "RESULT"]
    )
    if next(rows) != expected:
        raise ValueError("unexpected observation header")
    call = {}
    for rs, chrom, pos, *bases in rows:
        marker = catalog[rs]
        if rs in call or (chrom, pos) != (marker["chromosome"], marker["position"]):
            raise ValueError("duplicate or mismapped marker")
        if len(bases) != (2 if ancestry else 1):
            raise ValueError("unexpected genotype columns")
        letters = "".join(bases)
        if letters == ("00" if ancestry else "--"):
            call[rs] = "."
        elif len(letters) == 2 and set(letters) <= {marker["ref"], marker["alt"]}:
            call[rs] = str(letters.count(marker["alt"]))
        else:
            raise ValueError("invalid observed genotype")
    return "".join(call.get(rs, ".") for rs in catalog)


def prepare(fixtures):
    output = {}
    for family, cohort in COHORTS.items():
        directory = fixtures / family
        manifest = json.loads((directory / "manifest.json").read_bytes())
        if manifest["synthetic"] is not True:
            raise ValueError("synthetic fixtures only")
        source = verified(directory / "pedigree.json", manifest["pedigree_sha256"])
        pedigree = json.loads(source)
        if (
            pedigree["synthetic"] is not True
            or pedigree["target_id"] != manifest["target_id"]
        ):
            raise ValueError("pedigree/manifest mismatch")
        catalog_bytes = verified(
            directory / "markers.tsv", manifest["catalog"]["sha256"]
        )
        if output.setdefault("markers.tsv", catalog_bytes) != catalog_bytes:
            raise ValueError("families require the same marker catalog")
        markers = list(
            csv.DictReader(io.StringIO(catalog_bytes.decode("ascii")), delimiter="\t")
        )
        catalog = {m["rsid"]: m for m in markers}
        if len(catalog) != len(markers) or len(catalog) != 2464:
            raise ValueError("unexpected panel size")
        parents = defaultdict(dict)
        for e in pedigree["relationships"]:
            if e["kind"] == "biological" and e["status"] == "supported":
                pair = parents[e["child_id"]]
                role = e["parent_role"]
                if role not in ("father", "mother") or role in pair:
                    raise ValueError("ambiguous parent roles")
                pair[role] = e["parent_id"]
        data = {
            "family": family,
            "cohort": cohort,
            "target_id": manifest["target_id"],
            "assembly": manifest["assembly"],
            "pedigree_sha256": manifest["pedigree_sha256"],
            "catalog_sha256": manifest["catalog"]["sha256"],
            "people": sorted(p["id"] for p in pedigree["persons"]),
            "parents": [
                {"child": child, **pair} for child, pair in sorted(parents.items())
            ],
            "observations": [],
        }
        for person, vendor, meta in observers(manifest, cohort):
            data["observations"].append(
                {
                    "person_id": person,
                    "vendor": vendor,
                    "path": meta["path"],
                    "sha256": meta["sha256"],
                    "dosages": normalize(directory, person, vendor, meta, catalog),
                }
            )
        output[family + ".json"] = (
            json.dumps(data, ensure_ascii=True, indent=2) + "\n"
        ).encode()
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, data in prepare(FIXTURES).items():
        path = HERE / "data" / name
        if args.check and path.read_bytes() != data:
            raise SystemExit(f"outdated native input: {name}")
        if not args.check:
            path.write_bytes(data)
