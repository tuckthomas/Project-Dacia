"""Generate matched synthetic inputs and scoring truth, without running inference."""
import argparse
import csv
import hashlib
import json
import math
from graphlib import TopologicalSorter
from pathlib import Path
import random

SEEDS = range(22001, 22013)
EXPECTED_INPUTS = {
    "markers.tsv": "349c481ead3ce4616982476507c2ff57a79f6f4616c3665658490c0c5fbeaa88",
    "manifest.json": "a6d66d3807b0a821c6b51a1606cc605eebabbd8ef76ad75af58fe6f3972d1446",
    "pedigree.json": "ebf74f3deb61491ce43c81305cebdf41c4546e4390ff8f8c632489ba010815ec",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rng_for(seed, *labels):
    return random.Random(int(sha(json.dumps([seed, *labels], separators=(",", ":")).encode()), 16))


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(data.encode("ascii"))
    return sha(path.read_bytes())


def original_mask(path, anchor_ids):
    active = set()
    with path.open() as handle:
        csv_style = path.suffix == ".csv"
        rows = csv.reader((s for s in handle if not s.startswith("#")), delimiter="," if csv_style else "\t")
        next(rows)
        for rs, chrom, pos, *alleles in rows:
            if chrom == "22" and rs in anchor_ids and "".join(alleles) not in {"--", "00"}:
                active.add(rs)
    return active


def main(fixture, work):
    if work.exists() and any(work.iterdir()):
        raise ValueError("use an empty scratch directory")
    for filename, expected in EXPECTED_INPUTS.items():
        assert sha((fixture / filename).read_bytes()) == expected, filename
    manifest = json.loads((fixture / "manifest.json").read_bytes())
    graph = json.loads((fixture / "pedigree.json").read_bytes())
    target = manifest["target_id"]
    roles = {p["id"]: {} for p in graph["persons"]}
    for edge in graph["relationships"]:
        if edge["kind"] == "biological" and edge["status"] == "supported":
            role = edge["parent_role"]
            assert role in ("father", "mother") and role not in roles[edge["child_id"]]
            roles[edge["child_id"]][role] = edge["parent_id"]
    for child, known in list(roles.items()):
        if len(known) == 1:
            missing_role = "father" if "mother" in known else "mother"
            placeholder = f"unlisted-{missing_role}-of-{child}"
            known[missing_role] = placeholder
            roles[placeholder] = {}
    order = list(TopologicalSorter({p: tuple(known.values()) for p, known in roles.items()}).static_order())
    pedigree = "".join(f"{p} {roles[p].get('father', '0')} {roles[p].get('mother', '0')}\n" for p in order)
    with (fixture / "markers.tsv").open() as f:
        sparse = [(int(r["position"]), r["rsid"], None) for r in csv.DictReader(f, delimiter="\t")
                  if r["chromosome"] == "22"]
    assert len(sparse) == 112
    start, end = sparse[0][0], sparse[-1][0]
    assert (start, end) == (22015771, 47188607)
    occupied = {r[0] for r in sparse}
    extra = []
    for i in range(1008):
        pos = start + (i+1)*(end-start)//1009
        while pos in occupied:
            pos += 1
        assert start < pos < end
        occupied.add(pos)
        extra.append((pos, f"density_only_{i+1:04}", i))
    dense = sorted(sparse + extra)
    selectors = {arm: [i for i, r in enumerate(dense) if arm == "dense" or r[2] is None]
                 for arm in ("sparse", "dense")}
    assert [dense[i] for i in selectors["sparse"]] == sparse
    gaps = [None] + [-0.5*math.expm1(-2*(b[0]-a[0])/1e8) for a,b in zip(dense,dense[1:])]
    original_ids = {r[1] for r in sparse}
    cohort = manifest["observed_cohort"]
    observers = dict(zip(cohort["person_ids"], cohort["input_files"], strict=True))
    assert len(observers) == 18 and target not in observers
    listed_hashes = {f["path"]: f["sha256"] for s in manifest["samples"] for f in s["files"].values()}
    masks = {}
    for p, relpath in observers.items():
        path = fixture / relpath
        assert path.stem == p and sha(path.read_bytes()) == listed_hashes[relpath]
        masks[p] = original_mask(path, original_ids)
    receipts = []
    for replicate, seed in enumerate(SEEDS, 1):
        case = f"r{replicate:02}"
        freq_rng = rng_for(seed, "frequency")
        frequencies = [0.2+0.6*freq_rng.random() for _ in dense]
        chromosomes = {}
        for p in order:
            copies = []
            for role in ("father", "mother"):
                if not roles[p]:
                    rng = rng_for(seed, "founder", p, role)
                    copies.append(bytes(rng.random() < f for f in frequencies))
                    continue
                parent = roles[p][role]
                rng = rng_for(seed, "meiosis", parent, p)
                source = int(rng.random() < 0.5)
                gamete = bytearray()
                for i, switch in enumerate(gaps):
                    if switch is not None and rng.random() < switch:
                        source = 1-source
                    gamete.append(chromosomes[parent][source][i])
                copies.append(gamete)
            chromosomes[p] = copies
        genos = {}
        for p, relpath in observers.items():
            ancestry = relpath.endswith(".txt")
            rng = rng_for(seed, "extra-no-call", p)
            calls = []
            for i, (_, name, extra_idx) in enumerate(dense):
                if extra_idx is None:
                    has_call = name in masks[p]
                else:
                    excluded = extra_idx % 20 in ((3,4) if ancestry else (0,1,2))
                    has_call = not excluded and rng.random() >= (0.012 if ancestry else 0.018)
                calls.append(sum(h[i] for h in chromosomes[p]) if has_call else 9)
            genos[p] = calls
        truth = "".join(f"{name}\t{sum(h[i] for h in chromosomes[target])}\n"
                        for i in selectors["sparse"] for name in [dense[i][1]])
        truth_hash = write(work / "scoring" / case / "truth.tsv", truth)
        for arm, select in selectors.items():
            directory = work / "inputs" / case / arm
            pedigree_hash = write(directory / "family.ped", pedigree)
            map_hash = write(directory / "chr22.map", "".join(f"22 {dense[i][1]} {dense[i][0]}\n" for i in select))
            geno_hash = write(directory / "observed.geno", "".join(
                p+" "+" ".join(str(genos[p][i]) for i in select)+"\n" for p in observers))
            receipts.append(dict(case=case, seed=seed, arm=arm, n_observers=len(observers),
                                 n_markers=len(select), map_sha256=map_hash, genotypes_sha256=geno_hash,
                                 pedigree_sha256=pedigree_hash, target_truth_sha256=truth_hash))
        sparse_rows = [s.split() for s in (work/"inputs"/case/"sparse"/"observed.geno").read_text().splitlines()]
        dense_rows = [s.split() for s in (work/"inputs"/case/"dense"/"observed.geno").read_text().splitlines()]
        for s, d in zip(sparse_rows, dense_rows, strict=True):
            assert s[0] == d[0] and s[1:] == [d[i+1] for i in selectors["sparse"]]
    (work / "inputs.json").write_text(json.dumps(receipts, indent=2)+"\n")
    print(f"{len(receipts)} input bundles frozen and all 18 × 112 × 12 shared calls/masks identical.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    main(args.fixture, args.work)
