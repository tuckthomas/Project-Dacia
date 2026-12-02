"""Verify the frozen fictional Olt RECAP receipts without external engine software."""

import csv
import gzip
import hashlib
import io
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parents[3] / "fixtures" / "synthetic" / "olt"
FAMILY = "101-102"
INVALID_CODES = {"?", "E", "R"}
GAMETES = ({0}, {0, 1}, {1})


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def artifact(spec):
    path = HERE / spec["file"]
    data = gzip.decompress(path.read_bytes())
    assert sha(data) == spec["sha256_uncompressed"], path.name
    return data


def table(data, delimiter=","):
    return list(csv.DictReader(io.StringIO(data.decode("ascii")), delimiter=delimiter))


def assay(entry, markers):
    blob = (FIXTURE / entry["path"]).read_bytes()
    assert sha(blob) == entry["sha256"], entry["path"]
    lines = (line for line in gzip.decompress(blob).decode("ascii").splitlines() if not line.startswith("#"))
    rows = csv.reader(lines, delimiter="," if entry["path"].endswith(".csv.gz") else "\t")
    next(rows)
    call = {}
    for rsid, chromosome, position, *alleles in rows:
        marker = markers[rsid]
        assert rsid not in call and (chromosome, position) == (marker["chromosome"], marker["position"])
        genotype = "".join(alleles)
        if genotype in ("--", "00"):
            continue
        assert len(genotype) == 2 and set(genotype) <= {marker["ref"], marker["alt"]}
        call[rsid] = genotype.count(marker["alt"])
    return call


def measured_orientation(dosages, index, measured, children):
    ion, first_parent, second_parent = [observations.get(index) for observations in measured]
    grandparent_gametes = [GAMETES[g] if g is not None else {0, 1} for g in (first_parent, second_parent)]
    target_possible = {a + b for a in grandparent_gametes[0] for b in grandparent_gametes[1]}
    child_possible = {a + b for a in GAMETES[dosages[0]] for b in GAMETES[dosages[1]]}
    if any(index in row and row[index] not in child_possible for row in children):
        return None
    first_fits = (ion is None or dosages[1] == ion) and dosages[0] in target_possible
    second_fits = (ion is None or dosages[0] == ion) and dosages[1] in target_possible
    if first_fits != second_fits:
        return 0 if first_fits else 1
    return None


def raw_vcf(blob):
    parsed = {}
    header = False
    for line in blob.decode("ascii").splitlines():
        if line.startswith("##"):
            continue
        fields = line.split("\t")
        if line.startswith("#CHROM"):
            assert fields[-2:] == ["101", "102"]
            header = True
            continue
        assert header
        chrom, position, rsid, ref, alt = fields[:5]
        assert len(fields) == 11 and fields[8] == "GT" and rsid not in parsed
        alleles = {"0": ref, "1": alt, ".": None}
        dips = [tuple(alleles[base] for base in gt.split("|")) for gt in fields[-2:]]
        assert all(len(pair) == 2 for pair in dips), rsid
        parsed[rsid] = chrom, position, ref, alt, dips
    assert header
    return parsed


def vcf_representation(pair, codes):
    called = [allele for allele in pair if allele != "0"]
    if not called or codes and codes[0] in INVALID_CODES:
        return (None, None)
    if len(called) == 1:
        return (called[0], called[0])
    return pair


def verify_case(arm, metrics, receipt, catalog, phase, truth, measured, children):
    records = raw_vcf(artifact(receipt["vcf_artifact"]))
    assert len(records) == metrics["raw_vcf_site_count"]
    assert receipt["raw_output_sha256"] == receipt["vcf_artifact"]["sha256_uncompressed"]
    annotations = table(artifact(receipt["site_provenance_artifact"]))
    donors = table(artifact(receipt["donor_diagnostics_artifact"]), delimiter="\t")
    eligible_donors = [row for row in donors if row["kind"] == "eligible_donor"]
    assert len(eligible_donors) == receipt["observed_candidate_segment_count"] == metrics["detected_segments"]
    # The 6 cM condition is recomputed from adjacent physical coordinates under the frozen 1 cM/Mb map.
    for row in eligible_donors:
        offset = phase["chrstr"][row["chromosome"]]
        start, end = int(row["start"]), int(row["end"])
        assert 0 <= start < end < 112 and row["family_side"] in ("target", "spouse")
        positions = phase["physpos"][offset + start:offset + end + 1]
        assert (positions[0], positions[-1]) == (int(row["start_bp"]), int(row["end_bp"]))
        measured_gaps = sum(right - left > 6_000_000 for left, right in zip(positions, positions[1:]))
        assert measured_gaps == int(row["gaps_over_6cm"]) and measured_gaps > 0
    slots = {}
    for block in receipt["upstream_orientation_intervals"]:
        assert 0 <= block["start_index"] <= block["end_index_inclusive"] < 112
        first = phase["chrstr"][str(block["chromosome"])]
        for marker in catalog[first + block["start_index"]:first + block["end_index_inclusive"] + 1]:
            rsid = marker["rsid"]
            assert rsid not in slots and block["nominal_maternal_slot"] in (101, 102)
            slots[rsid] = block["nominal_maternal_slot"] - 101
    assert records.keys() == slots.keys()
    family = phase[FAMILY]
    literal = [0, 0]
    anchored = [0, 0]
    invariant = [0, 0]
    raw_copies = [0, 0, 0]
    eligible_copies = [0, 0, 0]
    switched = 0
    for i, (marker, annotation) in enumerate(zip(catalog, annotations, strict=True)):
        rsid, alt = marker["rsid"], marker["alt"]
        eligible = rsid in truth
        assert (annotation["rsid"], annotation["eligible"]) == (rsid, str(int(eligible)))
        hap = [tuple(copy[i] for copy in pair) for pair in family["parhaps"]]
        codes = family["codes"][i]
        copies = [sum(base != "0" for base in pair) for pair in hap]
        assert list(map(int, (annotation["hapi2_slot_101_known_copies"],
                              annotation["hapi2_slot_102_known_copies"]))) == copies
        assert bool(int(annotation["recap_vcf_row_emitted"])) == (rsid in records)
        if rsid not in records:
            continue
        chrom, position, ref, raw_alt, raw_genotypes = records[rsid]
        assert (chrom, position, ref, raw_alt) == (
            marker["chromosome"], marker["position"], marker["ref"], alt
        )
        nominal = slots[rsid]
        assert annotation["recap_raw_output_slot"] == str(101 + nominal)
        assert raw_genotypes == [vcf_representation(hap[nominal ^ 1], codes),
                                 vcf_representation(hap[nominal], codes)]
        copy_count = 0 if codes and codes[0] in INVALID_CODES else copies[nominal]
        raw_copies[copy_count] += 1
        assert annotation["recap_target_slot_source_known_copies"] == str(copy_count)
        if not eligible:
            continue
        eligible_copies[copy_count] += 1
        truth_dosage = truth[rsid]
        if copy_count == 2:
            literal[0] += 1
            literal_correct = raw_genotypes[1].count(alt) == truth_dosage
            literal[1] += literal_correct
            assert annotation["literal_two_source_call_correct"] == str(int(literal_correct))
        if codes is not None or copies != [2, 2]:
            continue
        dosage = [pair.count(alt) for pair in hap]
        if dosage[0] == dosage[1]:
            invariant[0] += 1
            invariant[1] += dosage[0] == truth_dosage
            assert annotation["accepted_evidence"] == "label_invariant"
        elif arm == "best_case":
            inferred = measured_orientation(dosage, rsid, measured, children)
            if inferred is not None:
                anchored[0] += 1
                anchored[1] += dosage[inferred] == truth_dosage
                switched += inferred != nominal
                assert annotation["accepted_source_slot"] == str(inferred + 101)
                assert annotation["accepted_correct"] == str(int(dosage[inferred] == truth_dosage))
    copy_verifications = (
        ("zero_source_copies", 0),
        ("one_source_copy", 1),
        ("two_distinct_source_copies", 2),
    )
    for code, i in copy_verifications:
        assert raw_copies[i] == metrics[f"all_vcf_{code}"]
        assert eligible_copies[i] == metrics[f"eligible_vcf_{code}"]
    assert sum(eligible_copies) == metrics["raw_vcf_sites_on_eligible_mask"]
    assert literal == [metrics["eligible_vcf_two_distinct_source_copies"],
                       metrics["eligible_literal_vcf_sample_102_two_source_correct"]]
    assert invariant == [metrics["eligible_recap_emitted_label_invariant_two_copy_calls"],
                         metrics["eligible_recap_emitted_label_invariant_two_copy_correct"]]
    assert anchored == [metrics["eligible_recap_named_orientation_two_copy_calls_with_independent_support"],
                        metrics["eligible_recap_named_orientation_two_copy_correct"]]
    assert switched == metrics["eligible_recap_named_complete_reoriented_from_literal"]
    print(f"{arm}: {len(records)} VCF rows, literal {literal[1]}/{literal[0]}, "
          f"label-invariant {invariant[1]}/{invariant[0]}, locally anchored {anchored[1]}/{anchored[0]}")


def main():
    metrics = json.loads((HERE / "results.json").read_bytes())
    receipt = json.loads((HERE / "receipts.json").read_bytes())
    catalog_blob = (FIXTURE / "markers.tsv").read_bytes()
    manifest_blob = (FIXTURE / "manifest.json").read_bytes()
    source_hashes = receipt["detector"]["fixture_files"]
    assert sha(catalog_blob) == source_hashes["markers.tsv"] == receipt["hapi2"]["marker_catalog_sha256"]
    assert sha(manifest_blob) == source_hashes["manifest.json"]
    assert sha((FIXTURE / "pedigree.json").read_bytes()) == source_hashes["pedigree.json"]
    catalog = table(catalog_blob, delimiter="\t")
    assert len(catalog) == 2464
    markers = {row["rsid"]: row for row in catalog}
    manifest = json.loads(manifest_blob)
    assert manifest["synthetic"] and manifest["fictional_people"] and manifest["seed"] == 74001
    phase_artifact = receipt["hapi2"]["parent_phase_artifact"]
    assert phase_artifact["sha256_uncompressed"] == receipt["detector"]["hapi2_phase_sha256"]
    phase = json.loads(artifact(phase_artifact))
    assert phase["marker"] == list(markers)
    assert phase["physpos"] == [int(row["position"]) for row in catalog]
    assert phase["chr"] == [row["chromosome"] for row in catalog]
    truth_sample = next(s for s in manifest["samples"] if s["person_id"] == manifest["target_id"])
    truth = {}
    for file in truth_sample["files"].values():
        for rsid, dosage in assay(file, markers).items():
            assert truth.get(rsid, dosage) == dosage
            truth[rsid] = dosage
    mask = bytes(rsid in truth for rsid in markers)
    assert sum(mask) == metrics["eligible_sites"] == 2458
    previous = json.loads((FIXTURE / "result.json").read_bytes())
    assert sha(mask) == metrics["eligible_mask_sha256"] == previous["provenance"]["comparison_mask_sha256"]
    best = next(arm for arm in manifest["scenarios"] if arm["id"] == "best_case")
    observed = {sample["id"]: sample for sample in best["observed"]}
    roles = manifest["roles"]
    measured = [assay(observed[roles[role]], markers) for role in ("coparent", "target_father", "target_mother")]
    children = [assay(observed[child], markers) for child in roles["children"] if child in observed]
    assert len(children) == 9
    assert set(metrics["runs"]) == set(receipt["runs"])
    for key, run in receipt["runs"].items():
        outcome = metrics["runs"][key]
        assert outcome["runtime_status"] == run["status"] and outcome["exit_code"] == run["exit_code"]
        assembly = receipt["recap"]
        mode, arm, variant = key.split("/")
        assert run["software_sha256"] == assembly["unmodified_sha256" if mode == "unmodified"
                                                   else "private_empty_compatibility_sha256"]
        assert run["revision"] == assembly["revision"]
        assert run["license_sha256"] == assembly["license_sha256"]
        if variant == "no_ld_thinning":
            verify_case(arm, outcome, run, catalog, phase, truth, measured, children)
        elif mode == "empty_compatibility":
            assert run["status"] == "completed" and run["observed_candidate_segment_count"] == 0
            empty = artifact(run["vcf_artifact"])
            assert sha(empty) == run["raw_output_sha256"] and raw_vcf(empty) == {}
        else:
            assert run["status"] == "engine_error" and run["raw_output_sha256"] is None
            assert run["error"] == "ValueError: No objects to concatenate"
        if variant != "no_ld_thinning":
            assert outcome["raw_vcf_site_count"] == outcome["detected_segments"] == 0
    print("Verified the common eligibility mask, ten receipts, and frozen synthetic evidence.")


if __name__ == "__main__":
    main()
