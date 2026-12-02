"""Check the compact Olt detector evidence. With --replay, also verify Java and Feather output."""

import argparse
import csv
import gzip
import hashlib
import io
import itertools
import json
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ARMS = ("rich_extended", "best_case")
VARIANTS = ("default", "gap_supported", "no_ld_thinning")
FEATHER_COLUMNS = ("id1", "id2", "chromosome", "start", "end", "start_cm", "end_cm")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def read_table(path):
    data = path.read_bytes()
    if data.startswith(b"\x1f\x8b"):
        data = gzip.decompress(data)
    return list(csv.DictReader(io.StringIO(data.decode()), delimiter="\t"))


def equivalent_feather_row(r):
    return (
        int(r["id1"]),
        int(r["id2"]),
        str(r["chromosome"]),
        int(r["start"]),
        int(r["end"]),
        float(r["start_cm"]),
        float(r["end_cm"]),
    )


def check_replay(path, arm, variant, receipts, expected, stat):
    import pyarrow.feather as feather

    folder = path / arm / variant
    total = 0
    calls = []
    catalog = read_table(path / "maps/catalog.tsv")
    pos = {(m["chromosome"], int(m["bp"])): int(m["index"]) for m in catalog}
    for r in receipts:
        part = folder / "detector" / r["contig"]
        matrix = gzip.decompress((part / "observed.vcf.gz").read_bytes())
        calls_bytes = (part / "ibdseq.ibd").read_bytes()
        assert (
            digest(calls_bytes) == r["ibd_sha256"]
            and digest(matrix) == r["input_uncompressed_sha256"]
        )
        total += len(calls_bytes.splitlines())
        for line in calls_bytes.decode().splitlines():
            left, _, right, _, chrom, lo, hi, _ = line.split()
            a, b = int(left), int(right)
            if (a in (101, 102)) == (b in (101, 102)):
                continue
            if b in (101, 102):
                a, b = b, a
            chrom = chrom.split("_")[0]
            lo, hi = int(lo), int(hi)
            calls.append(
                (a, b, chrom, pos[chrom, lo], pos[chrom, hi], lo / 1e6, hi / 1e6)
            )
    assert (
        total == stat["all_detector_segments"]
        and digest((folder / "ibdseq.ibd").read_bytes())
        == stat["raw_ibdseq_output_sha256"]
    )
    assert sorted(calls) == sorted(expected)
    exported = []
    for chromosome in range(1, 23):
        data = feather.read_table(folder / f"ibd_chr{chromosome}.feather")
        assert tuple(data.column_names) == FEATHER_COLUMNS
        exported.extend(equivalent_feather_row(r) for r in data.to_pylist())
    assert sorted(exported) == sorted(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture", type=Path, default=HERE.parents[4] / "fixtures/synthetic/olt"
    )
    parser.add_argument(
        "--replay",
        type=Path,
        help="also check a freshly generated output directory (requires PyArrow)",
    )
    args = parser.parse_args()
    summary = json.loads((HERE / "summary.json").read_bytes())
    raw_phase = gzip.decompress(
        (HERE.parent / "hapi2-parent-phase.json.gz").read_bytes()
    )
    assert digest(raw_phase) == summary["hapi2_phase_sha256"]
    phase = json.loads(raw_phase)
    if args.replay:
        for filename, expected_hash in summary["map_hashes"].items():
            assert (
                digest((args.replay / "maps" / filename).read_bytes()) == expected_hash
            )
    assert all(
        digest((args.fixture / file).read_bytes()) == h
        for file, h in summary["fixture_files"].items()
    )
    markers = read_table(args.fixture / "markers.tsv")
    assert [m["rsid"] for m in markers] == phase["marker"]
    chrom_markers = {
        c: list(g) for c, g in itertools.groupby(markers, key=lambda m: m["chromosome"])
    }
    assert len(chrom_markers) == 22 and len(markers) == summary["marker_count"] == 2464
    members = read_table(HERE / "members.tsv.gz")
    receipts = read_table(HERE / "batches.tsv.gz")
    manifest = json.loads((args.fixture / "manifest.json").read_bytes())
    pedigree = json.loads((args.fixture / "pedigree.json").read_bytes())
    guests = {
        p["id"]: i + 1000
        for i, p in enumerate(sorted(pedigree["persons"], key=lambda p: p["id"]))
    }
    assert manifest["fictional_people"]
    for arm in ARMS:
        group = [r for r in members if r["arm"] == arm]
        who = {r["person_id"]: r for r in group}
        valid = {
            r["id"]: r
            for r in next(s for s in manifest["scenarios"] if s["id"] == arm)[
                "observed"
            ]
        }
        assert manifest["target_id"] not in valid and len(who) == len(group)
        armsum = summary["arm_results"][arm]
        assert len(valid) == armsum["cohort_observed"]
        for person, r in who.items():
            o = valid[person]
            assert o["path"] == r["assay_path"] and o["sha256"] == r[
                "assay_sha256"
            ] == digest((args.fixture / r["assay_path"]).read_bytes())
            assert guests[person] == int(r["numeric_id"])
        kinds = Counter(r["kind"] for r in group)
        assert (
            kinds["eligible_donor"] == armsum["eligible_donors"]
            and kinds["unrelated_control"] == armsum["unrelated_controls"]
        )
        candidates = read_table(HERE.parent / f"{arm}-donor-candidates.tsv.gz")
        parity = []
        tally = Counter()
        for r in candidates:
            c = r["chromosome"]
            ms = chrom_markers[c]
            start = int(r["start"])
            end = int(r["end"])
            assert 0 <= start <= end < len(ms)
            lo = int(ms[start]["position"])
            hi = int(ms[end]["position"])
            assert (
                lo == int(r["start_bp"])
                and hi == int(r["end_bp"])
                and lo / 1e6 == float(r["start_cm"])
                and hi / 1e6 == float(r["end_cm"])
            )
            assert (
                (hi - lo) / 1e6 == float(r["span_cm"])
                and float(r["lod"]) >= 3
                and r["id1"] in ("101", "102")
            )
            gaps = sum(
                int(ms[i]["position"]) - int(ms[i - 1]["position"]) > 6_000_000
                for i in range(start + 1, end + 1)
            )
            assert gaps == int(r["gaps_over_6cm"])
            member = who[r["donor_id"]]
            assert (
                member["numeric_id"] == r["id2"]
                and member["kind"] == r["kind"]
                and member["family_side"] == r["family_side"]
            )
            tally[r["donor_id"]] += 1
            parity.append(equivalent_feather_row(r))
        for variant in VARIANTS:
            stat = armsum["variants"][variant]
            batch = [r for r in receipts if r["arm"] == arm and r["variant"] == variant]
            expected_contigs = (
                {f"{c}_{i}" for c in chrom_markers for i in range(1, 5)}
                if variant == "gap_supported"
                else set(chrom_markers)
            )
            assert (
                len(batch) == len(expected_contigs)
                and {r["contig"] for r in batch} == expected_contigs
            )
            assert (
                sum(int(r["markers"]) for r in batch) == len(markers)
                and sum(
                    int(r["pass_minalleles"]) - int(r["pass_ld_thinning"])
                    for r in batch
                )
                == stat["filtered_R2"]
            )
            assert (
                sum(int(r["all_output_segments"]) for r in batch)
                == stat["all_detector_segments"]
            )
            is_unthinned = variant == "no_ld_thinning"
            expected = parity if is_unthinned else []
            assert len(expected) == stat["feather_rows"]
            assert all(
                int(r[f"{variant}_slot_segments"])
                == (tally[r["person_id"]] if is_unthinned else 0)
                for r in group
            )
            assert (
                sum(
                    int(r[f"{variant}_slot_segments"])
                    for r in group
                    if r["kind"] == "unrelated_control"
                )
                == stat["slot_to_negative_control"]
            )
            assert len(expected) == stat["slot_to_eligible"]
            if args.replay:
                generated_rows = read_table(
                    args.replay / arm / variant / "slot_segments.tsv"
                )
                assert generated_rows == (candidates if is_unthinned else [])
                check_replay(args.replay, arm, variant, batch, expected, stat)
            print(
                f"{arm} / {variant}: {len(batch)} batches, {len(expected)} exported candidates"
            )


if __name__ == "__main__":
    main()
