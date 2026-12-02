"""Generate public fictional genotype files from the Wallachian teaching pedigree."""

import argparse
import csv
from dataclasses import dataclass
from graphlib import TopologicalSorter
import hashlib
import io
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import tempfile


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/synthetic/wallachia"
SEED = 1476
ASSEMBLY = "GRCh37/hg19"
MODEL = "dacia-wallachia-gene-drop-v1"
MARKERS_PER_CHROMOSOME = 112
VENDORS = ("ancestry", "myheritage")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stream(*labels):
    """Independent seeded MT19937 stream per founder copy, meiosis, or assay."""
    key = json.dumps([MODEL, SEED, *labels], separators=(",", ":")).encode("ascii")
    return random.Random(int.from_bytes(hashlib.sha256(key).digest(), "big"))


@dataclass(frozen=True)
class Marker:
    rsid: str
    chromosome: int
    position: int
    ref: str
    alt: str


def read_markers(data):
    reader = csv.DictReader(io.StringIO(data.decode("ascii")), delimiter="\t")
    if reader.fieldnames != ["rsid", "chromosome", "position", "ref", "alt"]:
        raise ValueError("invalid marker catalog header")
    markers = []
    ids = set()
    counts = [0] * 22
    previous_site = (0, 0)
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError("malformed marker catalog row")
        m = Marker(row["rsid"], int(row["chromosome"]), int(row["position"]), row["ref"], row["alt"])
        site = (m.chromosome, m.position)
        if not 1 <= m.chromosome <= 22 or m.position < 1 or site <= previous_site:
            raise ValueError("expected unique ordered autosomal positions")
        if not re.fullmatch(r"rs[1-9][0-9]*", m.rsid) or m.rsid in ids:
            raise ValueError("expected a unique dbSNP identifier")
        if m.ref not in ("A", "C", "G", "T") or m.alt not in ("A", "C", "G", "T") or m.ref == m.alt:
            raise ValueError("expected a biallelic SNP")
        previous_site = site
        counts[m.chromosome - 1] += 1
        ids.add(m.rsid)
        markers.append(m)
    if counts != [MARKERS_PER_CHROMOSOME] * 22:
        raise ValueError("expected 112 SNPs per autosome")
    return markers


def supported_pedigree(data):
    doc = json.loads(data)
    if doc.get("synthetic") is not True:
        raise ValueError("expected a synthetic demonstration pedigree")
    ids = [person["id"] for person in doc["persons"]]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"synthetic-[a-z0-9-]+", p) for p in ids):
        raise ValueError("expected unique synthetic person IDs")
    target = doc["target_id"]
    if target not in ids:
        raise ValueError("unknown target")
    parents = {person: [] for person in sorted(ids)}
    for edge in doc["relationships"]:
        if edge["kind"] != "biological" or edge["status"] != "supported":
            continue
        parent, child = edge["parent_id"], edge["child_id"]
        if parent not in parents or child not in parents:
            raise ValueError("unknown person in supported relationship")
        parents[child].append(parent)
    for incoming in parents.values():
        if len(set(incoming)) != len(incoming) or len(incoming) > 2:
            raise ValueError("expected at most two distinct supported parents")
        incoming.sort()
    return target, parents, tuple(TopologicalSorter(parents).static_order())


def ancestor_distances(person, parents, ancestors):
    result = {}
    for parent in parents[person]:
        result[parent] = 1
        for ancestor, distance in ancestors[parent].items():
            result[ancestor] = min(result.get(ancestor, distance + 1), distance + 1)
    return result


def demo_relation(person, target, ancestors, parents):
    if person == target:
        return "target"
    if person in ancestors[target]:
        return "ancestor"
    if target in ancestors[person]:
        return "descendant"
    if set(parents[person]).intersection(parents[target]):
        return "sibling"
    shared = ancestors[person].keys() & ancestors[target].keys()
    if not shared:
        return "no_supported_path"
    if any(min(ancestors[person][a], ancestors[target][a]) == 1 for a in shared):
        return "other_collateral"
    return "cousin"


def founder_haplotypes(identity, frequencies):
    pair = []
    for slot in (0, 1):
        rng = stream("founder", identity, slot)
        pair.append(bytes(rng.random() < f for f in frequencies))
    return pair


def switch_probabilities(markers):
    """Use an illustrative sex-averaged 1 cM/Mb map across physical gaps."""
    probabilities = []
    previous = None
    for m in markers:
        if previous is None or m.chromosome != previous.chromosome:
            probabilities.append(None)
        else:
            distance_morgans = (m.position - previous.position) / 100_000_000
            probabilities.append(-0.5 * math.expm1(-2 * distance_morgans))
        previous = m
    return probabilities


def meiosis(pair, parent, child, probabilities):
    rng = stream("meiosis", parent, child)
    transmitted = bytearray()
    slot = 0
    for i, probability in enumerate(probabilities):
        if probability is None:
            slot = int(rng.random() < 0.5)
        elif rng.random() < probability:
            slot = 1 - slot
        transmitted.append(pair[slot][i])
    return transmitted


def simulate(parents, order, markers):
    # Independent artificial frequencies, uniform on [0.2, 0.8). These do not
    # use dbSNP frequencies, phenotype annotations, historical names or labels.
    frequency_rng = stream("locus-frequencies")
    frequencies = [0.2 + 0.6 * frequency_rng.random() for _ in markers]
    probabilities = switch_probabilities(markers)
    haplotypes = {}
    for child in order:
        incoming = parents[child]
        if not incoming:
            haplotypes[child] = founder_haplotypes(child, frequencies)
            continue
        pair = [meiosis(haplotypes[p], p, child, probabilities) for p in incoming]
        if len(pair) == 1:
            unknown = "unlisted-parent-of/" + child
            pair.append(meiosis(founder_haplotypes(unknown, frequencies), unknown, child, probabilities))
        haplotypes[child] = pair
    return haplotypes


def report(person, vendor, markers, pair):
    ancestry = vendor == "ancestry"
    rng = stream("assay", person, vendor)
    buffer = io.StringIO(newline="")
    vendor_style = "AncestryDNA" if ancestry else "MyHeritage"
    buffer.write(f"# Project Dacia SIMULATED {vendor_style}-style fixture. All genotypes are fictional.\n")
    buffer.write("# No historical individual was tested. Never submit this file to a testing service.\n")
    buffer.write(f"# Sample {person} | Reference {ASSEMBLY} | Forward strand | Positions in 1-based bp\n")
    rows = csv.writer(buffer, delimiter="\t" if ancestry else ",", lineterminator="\n",
                      quoting=csv.QUOTE_MINIMAL if ancestry else csv.QUOTE_ALL)
    rows.writerow(["rsid", "chromosome", "position", "allele1", "allele2"] if ancestry
                  else ["RSID", "CHROMOSOME", "POSITION", "RESULT"])
    called, missing = 0, 0
    for i, m in enumerate(markers):
        # Disjoint vendor exclusions give a common intersection and full union.
        if (ancestry and i % 20 in (3, 4)) or (not ancestry and i % 20 in (0, 1, 2)):
            continue
        if rng.random() < (0.012 if ancestry else 0.018):
            result = ["0", "0"] if ancestry else ["--"]
            missing += 1
        else:
            alphabet = (m.ref, m.alt)
            alleles = sorted(alphabet[copy[i]] for copy in pair)
            result = alleles if ancestry else ["".join(alleles)]
            called += 1
        rows.writerow([m.rsid, m.chromosome, m.position, *result])
    data = buffer.getvalue().encode("ascii")
    path = f"dna/{vendor}/{person}." + ("txt" if ancestry else "csv")
    return data, {"path": path, "sha256": digest(data), "row_count": called + missing,
                  "called": called, "missing": missing}


def generate(pedigree_data, marker_data):
    markers = read_markers(marker_data)
    target, parents, order = supported_pedigree(pedigree_data)
    haplotypes = simulate(parents, order, markers)
    ancestors = {}
    for person in order:
        ancestors[person] = ancestor_distances(person, parents, ancestors)
    outputs, samples = {}, []
    observed, input_files = [], []
    for person in sorted(parents):
        relation = demo_relation(person, target, ancestors, parents)
        eligible = relation in ("descendant", "sibling", "cousin", "other_collateral")
        files = {}
        for vendor in VENDORS:
            data, metadata = report(person, vendor, markers, haplotypes[person])
            outputs[metadata["path"]] = data
            files[vendor] = metadata
        samples.append({"person_id": person, "demo_relation": relation, "demo_observed": eligible,
                        "files": files})
        if eligible:
            chosen = VENDORS[len(observed) % len(VENDORS)]
            observed.append(person)
            input_files.append(files[chosen]["path"])
    manifest = {
        "schema_version": 1, "synthetic": True, "assembly": ASSEMBLY, "seed": SEED,
        "target_id": target, "pedigree_sha256": digest(pedigree_data),
        "catalog": {"path": "markers.tsv", "sha256": digest(marker_data), "marker_count": len(markers),
                    "source": "UCSC dbSNP151 metadata", "coordinate_convention": "one_based_reference_position",
                    "ascertainment": "Frozen demonstration panel of 112 biallelic SNPs per autosome."},
        "simulation": {
            "model": MODEL, "generator": "scripts/generate_wallachian_dna.py",
            "source_edges": "Only supported biological parent edges transmit. Each unlisted second parent is an independent founder specific to that child.",
            "founders": "Independent allele draws on two haplotypes using invented per-marker ALT frequencies uniform on [0.2, 0.8).",
            "transmission": "Start on a random homolog per autosome and meiosis. For each adjacent pair, let d equal the bp gap / 100000000 in Morgans and switch with probability (1-exp(-2*d))/2. This illustrative constant 1 cM/Mb map is independent of sex and ancestry.",
            "assays": "Two vendor-style reports per person use the same simulated alleles. Index modulo 20 excludes 3,4 from Ancestry-like and 0,1,2 from MyHeritage-like reports. Independent no-call rates are 0.012 and 0.018, with zero genotyping errors.",
        },
        "observed_cohort": {
            "person_ids": observed, "input_files": input_files,
            "purpose": "Public masked-target demo. Use only these paths, one per relative. Target and target ancestors are excluded. The public target files are accessible comparison examples, unsuitable for blind validation.",
        },
        "samples": samples,
    }
    outputs["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    return outputs


def check_or_write(outputs, destination, check):
    # Other teams own the pedigree, locus metadata and human-readable guides.
    # Only dna/ and manifest.json are generated in this directory.
    dna_dir = destination / "dna"
    if dna_dir.is_symlink() or destination.is_symlink():
        raise ValueError("expected a regular fixture directory")
    actual = {p.relative_to(destination).as_posix() for p in dna_dir.rglob("*")
              if p.is_symlink() or not p.is_dir()}
    stale = sorted(actual - outputs.keys())
    if stale:
        raise ValueError(f"{len(stale)} stale or unexpected files under dna/")
    mismatches = []
    for name, data in outputs.items():
        path = destination / name
        if path.is_symlink() or path.parent.is_symlink() or path.exists() and not path.is_file():
            raise ValueError("unexpected output file type")
        if path.is_file() and path.read_bytes() == data:
            continue
        if check:
            mismatches.append(name)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(data)
        os.replace(tmp.name, path)
    if mismatches:
        raise ValueError(f"{len(mismatches)} missing or changed generated files (first: {mismatches[0]})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pedigree", type=Path, default=FIXTURE / "pedigree.json")
    parser.add_argument("--markers", type=Path, default=FIXTURE / "markers.tsv")
    parser.add_argument("--output-dir", type=Path, default=FIXTURE)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        outputs = generate(args.pedigree.read_bytes(), args.markers.read_bytes())
        check_or_write(outputs, args.output_dir, args.check)
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Wallachian fixture error: {error}", file=sys.stderr)
        return 1
    action = "Verified" if args.check else "Generated"
    print(f"{action} {len(outputs) - 1} synthetic DNA reports and their manifest.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
