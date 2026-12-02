"""Olt observed-only IBDseq experiment, with separate RECAP segment sensitivities."""

import argparse
import csv
import gzip
import hashlib
import itertools
import json
from collections import Counter
from functools import cache
from pathlib import Path
import subprocess
import re
from concurrent.futures import ThreadPoolExecutor

import pyarrow as pa
import pyarrow.feather as feather


JAR_HASH = "6b750f46f5557e8c5e2f612449d34510c14392d427632ee850de5e96e5d0c2e1"
SCHEMA = pa.schema(
    [
        (k, typ)
        for k, typ in [
            ("id1", pa.int64()),
            ("id2", pa.int64()),
            ("chromosome", pa.string()),
            ("start", pa.int64()),
            ("end", pa.int64()),
            ("start_cm", pa.float64()),
            ("end_cm", pa.float64()),
        ]
    ]
)
AUDIT_COLS = [
    "kind",
    "id1",
    "id2",
    "donor_id",
    "family_side",
    "chromosome",
    "start",
    "end",
    "start_bp",
    "end_bp",
    "start_cm",
    "end_cm",
    "span_cm",
    "lod",
    "pair_called_sites",
    "pair_called_after_r2",
    "gaps_over_6cm",
    "parent_ambiguity_sites",
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def tsv(path, fields, rows):
    with path.open("w", newline="") as out:
        w = csv.DictWriter(out, fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def sample_calls(root, observation, markers):
    path = root / observation["path"]
    assert sha(path) == observation["sha256"]
    with gzip.open(path, "rt") as f:
        rows = csv.reader(
            (line for line in f if not line.startswith("#")),
            delimiter="," if ".csv." in path.name else "\t",
        )
        next(rows)
        gt = {}
        for rs, chrom, bp, *letters in rows:
            assert rs not in gt
            m = markers[rs]
            assert (chrom, int(bp)) == (m["chromosome"], int(m["position"]))
            g = "".join(letters)
            gt[rs] = None if g in ("00", "--") else to_gt(g, m)
    return [gt.get(rs) for rs in markers]


def to_gt(g, m):
    assert len(g) == 2 and set(g) <= {m["ref"], m["alt"]}
    return ("0/0", "0/1", "1/1")[g.count(m["alt"])]


def block_map(rows):
    out = []
    intervals = []
    prev = None
    island = 0
    start = None
    for i, m in enumerate(rows):
        pos = int(m["position"])
        c = m["chromosome"]
        if prev is None or prev[0] != c or pos - prev[1] > 6_000_000:
            if start is not None:
                intervals.append((start, i - 1))
            island = 1 if prev is None or prev[0] != c else island + 1
            start = i
        out.append(f"{c}_{island}")
        prev = (c, pos)
    intervals.append((start, len(rows) - 1))
    return out, intervals


def detector(folder, jar, headers, records, chrom, no_ld_thinning):
    # r1206 only analyzes the first chromosome in a multiple-contig VCF. Isolate each one explicitly.
    by_contig = {}
    for c, line in zip(chrom, records):
        by_contig.setdefault(c, []).append(line)
    batches = folder / "detector"
    batches.mkdir(exist_ok=True)

    def run(item):
        c, lines = item
        part = batches / c
        part.mkdir(exist_ok=True)
        rawvcf = ("\n".join(headers + lines) + "\n").encode()
        source = part / "observed.vcf.gz"
        source.write_bytes(gzip.compress(rawvcf, mtime=0))
        cmd = ["java", "-Xmx160m", "-jar", str(jar), "gt=observed.vcf.gz", "out=ibdseq"]
        if no_ld_thinning:
            cmd.append("r2max=1.0")
        proc = subprocess.run(
            cmd, cwd=part, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
        (part / "console.log").write_bytes(proc.stdout)
        proc.check_returncode()
        log = (part / "ibdseq.log").read_text()
        count = int(re.search(r"(?m)^\s*markers\s*:\s*(\d+)", log).group(1))
        assert count == len(lines), (c, count, len(lines))
        retained = int(re.search(r"LD-thinned\s*:\s*(\d+)", log).group(1))
        filtered = int(re.search(r">= minalleles\s*:\s*(\d+)", log).group(1))
        assert re.search(r"(?m)^  ibdlod\s*:\s*3\.0", log)
        return (c, count, filtered, retained, sha(source), sha(part / "ibdseq.ibd"))

    with ThreadPoolExecutor(max_workers=6) as pool:
        info = list(pool.map(run, by_contig.items()))
    tsv(
        folder / "per_contig.tsv",
        [
            "contig",
            "markers",
            "pass_minalleles",
            "pass_ld_thinning",
            "input_sha256",
            "ibd_sha256",
        ],
        [
            dict(
                zip(
                    [
                        "contig",
                        "markers",
                        "pass_minalleles",
                        "pass_ld_thinning",
                        "input_sha256",
                        "ibd_sha256",
                    ],
                    row,
                )
            )
            for row in info
        ],
    )
    assert sum(row[1] for row in info) == len(records)
    for suffix in ["ibd", "hbd", "r2.filtered"]:
        (folder / ("ibdseq." + suffix)).write_bytes(
            b"".join(
                (batches / c / ("ibdseq." + suffix)).read_bytes() for c in by_contig
            )
        )
    (folder / "ibdseq.log").write_text(
        "Per-contig IBDseq r1206 run logs follow. See per_contig.tsv for verified input counts.\n"
        + "".join(
            f"\nContig {c}\n" + (batches / c / "ibdseq.log").read_text()
            for c in by_contig
        )
    )
    (folder / "console.log").write_text(
        "Combined detector logs and raw results are in ibdseq.log and detector/.\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--variant",
        action="append",
        choices=("default", "gap_supported", "no_ld_thinning"),
        help="Run only these variants and retain independently completed same-input receipts",
    )
    here = Path(__file__).resolve().parent
    parser.add_argument(
        "--fixture", type=Path, default=here.parents[4] / "fixtures/synthetic/olt"
    )
    parser.add_argument(
        "--phase",
        type=Path,
        default=here.parent / "hapi2-parent-phase.json.gz",
        help="Original parent_phase.json or its gzip-compressed counterpart",
    )
    parser.add_argument("--jar", required=True, type=Path)
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        help="Directory for generated input VCFs, output matches, maps, logs and Feather files",
    )
    args = parser.parse_args()
    root = args.fixture.resolve()
    out = args.output.resolve()
    out.mkdir(exist_ok=True, parents=True)
    jar = args.jar.resolve()
    if sha(jar) != JAR_HASH:
        parser.error("--jar must identify the pinned upstream IBDseq r1206 binary")
    phase_bytes = args.phase.read_bytes()
    if phase_bytes.startswith(b"\x1f\x8b"):
        phase_bytes = gzip.decompress(phase_bytes)
    phase = json.loads(phase_bytes)
    f = phase["101-102"]
    manifest = json.loads((root / "manifest.json").read_bytes())
    fam = json.loads((root / "pedigree.json").read_bytes())
    assert fam["synthetic"] and fam["fictional_people"] and manifest["synthetic"]
    markers = {
        m["rsid"]: m
        for m in csv.DictReader((root / "markers.tsv").open(), delimiter="\t")
    }
    rows = list(markers.values())
    assert (
        list(markers) == phase["marker"]
        and [m["chromosome"] for m in rows] == phase["chr"]
        and [int(m["position"]) for m in rows] == phase["physpos"]
    )
    assert (
        sha(root / "markers.tsv") == manifest["catalog"]["sha256"]
        and sha(root / "pedigree.json") == manifest["pedigree_sha256"]
    )
    n = len(rows)
    assert n == len(set((m["chromosome"], m["position"]) for m in rows)) == 2464
    islands, boundaries = block_map(rows)
    cstart = {c: ii for ii, c in reversed(list(enumerate(phase["chr"])))}
    globalidx = {(m["chromosome"], int(m["position"])): i for i, m in enumerate(rows)}
    maps = out / "maps"
    maps.mkdir(exist_ok=True)
    mrows = []
    for i, m in enumerate(rows):
        pos = int(m["position"])
        c = m["chromosome"]
        mrows.append(
            {
                "chromosome": c,
                "marker": m["rsid"],
                "index": i - cstart[c],
                "bp": pos,
                "cM": f"{pos / 1e6:.6f}",
                "M": f"{pos / 1e8:.8f}",
                "island": islands[i],
            }
        )
    tsv(
        maps / "catalog.tsv",
        ["chromosome", "marker", "index", "bp", "cM", "M", "island"],
        mrows,
    )
    for name, unit in [("sex_average", "cM"), ("male", "M"), ("female", "M")]:
        (maps / (name + ".map")).write_text(
            "".join(f"{r['chromosome']}\t{r['marker']}\t{r[unit]}\n" for r in mrows)
        )
    assert sha(maps / "male.map") == sha(maps / "female.map")
    people = sorted(p["id"] for p in fam["persons"])
    parents = {p: set() for p in people}
    for e in fam["relationships"]:
        if (e["kind"], e["status"]) == ("biological", "supported"):
            parents[e["child_id"]].add(e["parent_id"])

    @cache
    def lineage(p):
        return {p}.union(*(lineage(q) for q in parents[p]))

    target = fam["target_id"]
    spouse = fam["roles"]["coparent"]
    dem = {p: 1000 + i for i, p in enumerate(people)}
    summary = {
        "marker_count": n,
        "fixture_files": {
            nm: sha(root / nm)
            for nm in ("markers.tsv", "manifest.json", "pedigree.json")
        },
        "hapi2_phase_sha256": hashlib.sha256(phase_bytes).hexdigest(),
        "ibdseq_sha256": sha(jar),
        "island_count": len(boundaries),
        "max_within_island_span_cm": max(
            (int(rows[b]["position"]) - int(rows[a]["position"])) / 1e6
            for a, b in boundaries
        ),
        "island_sizes": sorted(set(b - a + 1 for a, b in boundaries)),
        "map_hashes": {str(p.name): sha(p) for p in maps.iterdir()},
        "arm_results": {},
    }
    gaps = [
        (int(rows[j]["position"]) - int(rows[j - 1]["position"])) / 1e6
        for j in range(1, n)
        if rows[j]["chromosome"] == rows[j - 1]["chromosome"]
        and islands[j] != islands[j - 1]
    ]
    summary["interisland_gaps"] = {
        "n": len(gaps),
        "minimum_cM": min(gaps),
        "maximum_cM": max(gaps),
    }
    slots = {}
    for i, pair in enumerate(f["parhaps"]):
        slots[i + 101] = [
            None
            if f["codes"][j] is not None or ("0" in (a, b))
            else to_gt(a + b, rows[j])
            for j, (a, b) in enumerate(zip(*pair))
        ]
        assert len(slots[i + 101]) == n
    prior = {}
    if args.variant and (out / "summary.json").exists():
        old = json.loads((out / "summary.json").read_text())
        assert all(
            old[k] == summary[k]
            for k in (
                "fixture_files",
                "hapi2_phase_sha256",
                "ibdseq_sha256",
                "map_hashes",
            )
        )
        prior = old["arm_results"]
    for arm in manifest["scenarios"]:
        sid = arm["id"]
        if sid not in ("rich_extended", "best_case"):
            continue
        dest = out / sid
        dest.mkdir(exist_ok=True)
        ids = {o["id"] for o in arm["observed"]}
        assert target not in ids and len(ids) == len(arm["observed"])
        rel = {}
        data = dict(slots)
        donor_inputs = []
        metadata = {}
        for o in arm["observed"]:
            p = o["id"]
            side_t = bool(lineage(p) & lineage(target))
            side_s = bool(lineage(p) & lineage(spouse))
            side = (
                "target"
                if side_t and not side_s
                else "spouse"
                if side_s and not side_t
                else "neither"
            )
            if p in (target, spouse):
                continue
            if side_t != side_s:
                kind = "eligible_donor"
            elif not (side_t or side_s) and len(parents[p]) == 0:
                kind = "unrelated_control"
            else:
                continue
            code = dem[p]
            data[code] = sample_calls(root, o, markers)
            rel[code] = {"id": p, "kind": kind, "side": side}
            metadata[code] = p
            donor_inputs.append(
                {
                    "person_id": p,
                    "numeric_id": code,
                    "kind": kind,
                    "family_side": side,
                    "vendor": o["vendor"],
                    "assay_sha256": o["sha256"],
                    "assay_path": o["path"],
                }
            )
        controls = [k for k, v in rel.items() if v["kind"] == "unrelated_control"]
        assert all(
            not (lineage(metadata[a]) & lineage(metadata[b]))
            for a, b in itertools.combinations(controls, 2)
        )
        tsv(dest / "samples.tsv", list(donor_inputs[0]), donor_inputs)
        counts = Counter(v["kind"] for v in rel.values())
        armsum = {
            "cohort_observed": len(ids),
            "detector_observed_assays": len(rel),
            "eligible_donors": counts["eligible_donor"],
            "unrelated_controls": len(controls),
            "slot_full_calls": {
                str(k): sum(g is not None for g in v) for k, v in slots.items()
            },
            "variants": {},
        }
        summary["arm_results"][sid] = armsum
        if sid in prior:
            assert all(prior[sid][k] == armsum[k] for k in armsum if k != "variants")
            armsum["variants"].update(prior[sid]["variants"])
        for sensitivity in args.variant or [
            "default",
            "gap_supported",
            "no_ld_thinning",
        ]:
            folder = dest / sensitivity
            folder.mkdir(exist_ok=True)
            chrom = phase["chr"] if sensitivity != "gap_supported" else islands
            vcf = folder / "observed.vcf.gz"
            keys = sorted(data)
            vcflines = [
                "##fileformat=VCFv4.1",
                '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
                "\t".join(
                    [
                        "#CHROM",
                        "POS",
                        "ID",
                        "REF",
                        "ALT",
                        "QUAL",
                        "FILTER",
                        "INFO",
                        "FORMAT",
                    ]
                    + list(map(str, keys))
                ),
            ]
            for j, m in enumerate(rows):
                vcflines.append(
                    "\t".join(
                        [
                            chrom[j],
                            m["position"],
                            m["rsid"],
                            m["ref"],
                            m["alt"],
                            ".",
                            "PASS",
                            ".",
                            "GT",
                            *(data[k][j] or "./." for k in keys),
                        ]
                    )
                )
            vcf.write_bytes(
                gzip.compress(("\n".join(vcflines) + "\n").encode(), mtime=0)
            )
            detector(
                folder,
                jar,
                vcflines[:3],
                vcflines[3:],
                chrom,
                sensitivity == "no_ld_thinning",
            )
            excluded = {
                s.split()[2]
                for s in (folder / "ibdseq.r2.filtered").read_text().splitlines()
                if s and not s.startswith("#")
            }
            evidence = []
            feathers = {str(c): [] for c in range(1, 23)}
            raw_n = 0
            for rawline in (folder / "ibdseq.ibd").read_text().splitlines():
                p1, h1, p2, h2, c, lo, hi, lod = rawline.split()
                raw_n += 1
                a, b = map(int, (p1, p2))
                assert h1 == "0" and h2 == "0"
                if (a in slots) == (b in slots):
                    continue
                slot, donor = (a, b) if a in slots else (b, a)
                ct = c.split("_")[0]
                start = globalidx[ct, int(lo)]
                end = globalidx[ct, int(hi)]
                assert start <= end and chrom[start] == chrom[end] == c
                nd = rel[donor]
                joint = [
                    j
                    for j in range(start, end + 1)
                    if data[slot][j] is not None and data[donor][j] is not None
                ]
                crossing = sum(
                    islands[j] != islands[j - 1] for j in range(start + 1, end + 1)
                )
                span = (int(hi) - int(lo)) / 1e6
                e = dict(
                    kind=nd["kind"],
                    id1=slot,
                    id2=donor,
                    donor_id=nd["id"],
                    family_side=nd["side"],
                    chromosome=ct,
                    start=start - cstart[ct],
                    end=end - cstart[ct],
                    start_bp=int(lo),
                    end_bp=int(hi),
                    start_cm=int(lo) / 1e6,
                    end_cm=int(hi) / 1e6,
                    span_cm=span,
                    lod=float(lod),
                    pair_called_sites=len(joint),
                    pair_called_after_r2=sum(
                        rows[j]["rsid"] not in excluded for j in joint
                    ),
                    gaps_over_6cm=crossing,
                    parent_ambiguity_sites=sum(
                        any(code.startswith("P") for code in (f["codes"][j] or []))
                        for j in range(start, end + 1)
                    ),
                )
                evidence.append(e)
                if e["kind"] == "eligible_donor" and (
                    sensitivity != "gap_supported" or (crossing == 0 and span > 6)
                ):
                    feathers[ct].append({k: e[k] for k in SCHEMA.names})
            tsv(folder / "slot_segments.tsv", AUDIT_COLS, evidence)
            for c, entries in feathers.items():
                fpath = folder / f"ibd_chr{c}.feather"
                obj = pa.Table.from_pylist(entries, schema=SCHEMA)
                feather.write_feather(obj, fpath, compression="uncompressed")
                assert feather.read_table(fpath).equals(obj)
            eligible = [e for e in evidence if e["kind"] == "eligible_donor"]
            background = [e for e in evidence if e["kind"] == "unrelated_control"]
            armstats = {
                "all_detector_segments": raw_n,
                "slot_to_eligible": len(eligible),
                "slot_to_negative_control": len(background),
                "eligible_over_6cm": sum(e["span_cm"] > 6 for e in eligible),
                "eligible_over_9cm": sum(e["span_cm"] > 9 for e in eligible),
                "eligible_spanning_gaps": sum(e["gaps_over_6cm"] > 0 for e in eligible),
                "eligible_with_parent_ambiguity_sites": sum(
                    e["parent_ambiguity_sites"] > 0 for e in eligible
                ),
                "control_over_9cm": sum(e["span_cm"] > 9 for e in background),
                "feather_rows": sum(map(len, feathers.values())),
                "filtered_R2": len(excluded),
                "input_vcf_sha256": sha(vcf),
                "raw_ibdseq_output_sha256": sha(folder / "ibdseq.ibd"),
            }
            armsum["variants"][sensitivity] = armstats
            print(sid, sensitivity, armstats, flush=True)
    save(out / "summary.json", summary)


if __name__ == "__main__":
    main()
