"""Check exported genotype calls independently of the simulation implementation."""

import csv
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from test_fixture import FIXTURE, PEDIGREE, ROOT, TARGET, reaches, read_json, supported_parentage


GENERATOR = ROOT / "scripts/generate_wallachian_dna.py"
PROVIDERS = {
    "ancestry": ("rsid\tchromosome\tposition\tallele1\tallele2", "\t", ("0", "0")),
    "myheritage": ('"RSID","CHROMOSOME","POSITION","RESULT"', ",", ("-", "-")),
}
BASES = frozenset("ACGT")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SyntheticExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pedigree = read_json(PEDIGREE)
        cls.manifest = read_json(FIXTURE / "manifest.json")
        cls.samples = {sample["person_id"]: sample for sample in cls.manifest["samples"]}
        with (FIXTURE / "markers.tsv").open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source, delimiter="\t")
            cls.marker_header = reader.fieldnames
            cls.marker_rows = list(reader)
        cls.markers = {row["rsid"]: row for row in cls.marker_rows}

    def test_frozen_autosomal_catalog_and_pedigree_hash(self):
        self.assertIs(self.manifest["synthetic"], True)
        self.assertEqual(self.manifest["schema_version"], 1)
        self.assertEqual(self.manifest["target_id"], TARGET)
        self.assertEqual(self.manifest["seed"], 1476)
        self.assertEqual(self.manifest["assembly"], "GRCh37/hg19")
        self.assertEqual(self.manifest["pedigree_sha256"], digest(PEDIGREE))

        metadata = self.manifest["catalog"]
        self.assertEqual(metadata["path"], "markers.tsv")
        self.assertEqual(metadata["sha256"], digest(FIXTURE / "markers.tsv"))
        self.assertEqual(metadata["coordinate_convention"], "one_based_reference_position")
        self.assertEqual(metadata["marker_count"], 2464)
        self.assertEqual(len(self.markers), metadata["marker_count"])
        self.assertEqual(len(self.marker_rows), len(self.markers))
        self.assertEqual(self.marker_header, ["rsid", "chromosome", "position", "ref", "alt"])

        positions = []
        for marker in self.marker_rows:
            self.assertRegex(marker["rsid"], r"^rs[1-9][0-9]*$")
            chromosome = int(marker["chromosome"])
            position = int(marker["position"])
            self.assertGreater(position, 0)
            self.assertIn(marker["ref"], BASES)
            self.assertIn(marker["alt"], BASES)
            self.assertNotEqual(marker["ref"], marker["alt"])
            positions.append((chromosome, position))
        self.assertEqual(positions, sorted(set(positions)))
        self.assertEqual(Counter(chromosome for chromosome, _ in positions), {i: 112 for i in range(1, 23)})

    def test_sample_mapping_and_selected_observations(self):
        people = {person["id"] for person in self.pedigree["persons"]}
        self.assertEqual(len(self.samples), len(self.manifest["samples"]))
        self.assertEqual(self.samples.keys(), people)
        self.assertIn(TARGET, self.samples)

        parents, children = supported_parentage(self.pedigree)
        ancestors = reaches(parents, TARGET)
        descendants = reaches(children, TARGET)
        siblings = set().union(*(children[parent] for parent in parents[TARGET])) - {TARGET}
        collateral = set().union(*(reaches(children, ancestor) for ancestor in ancestors))
        cohort = self.manifest["observed_cohort"]
        observed = cohort["person_ids"]
        paths = cohort["input_files"]
        self.assertEqual(len(observed), len(set(observed)))
        self.assertEqual(len(observed), len(paths))
        self.assertTrue(set(observed).isdisjoint(ancestors | {TARGET}))
        self.assertLessEqual(set(observed), collateral)
        self.assertTrue(set(observed) & siblings)
        self.assertTrue(set(observed) & descendants)
        self.assertTrue(set(observed) & (collateral - siblings - descendants - {TARGET} - ancestors))
        self.assertLessEqual({"sibling", "descendant", "cousin"}, {
            self.samples[person_id]["demo_relation"] for person_id in observed
        })
        for person_id, input_path in zip(observed, paths, strict=True):
            self.assertIn(input_path, [entry["path"] for entry in self.samples[person_id]["files"].values()])

        listed_files = set()
        for person_id, sample in self.samples.items():
            with self.subTest(person_id=person_id):
                self.assertIs(sample["demo_observed"], person_id in observed)
                relation = sample["demo_relation"]
                self.assertIn(relation, {
                    "target", "ancestor", "descendant", "sibling", "cousin", "other_collateral", "no_supported_path",
                })
                if person_id == TARGET:
                    self.assertEqual(relation, "target")
                if person_id in ancestors:
                    self.assertEqual(relation, "ancestor")
                if person_id in observed:
                    self.assertIn(relation, {"sibling", "cousin", "descendant", "other_collateral"})
                self.assertEqual(sample["files"].keys(), PROVIDERS.keys())
                for provider, entry in sample["files"].items():
                    relative = Path(entry["path"])
                    self.assertEqual(relative.parent, Path("dna") / provider)
                    self.assertNotIn(relative, listed_files)
                    listed_files.add(relative)
                    path = FIXTURE / relative
                    self.assertEqual(path.resolve(), path)
                    self.assertEqual(entry["sha256"], digest(path))
        actual_files = {path.relative_to(FIXTURE) for path in (FIXTURE / "dna").rglob("*") if path.is_file()}
        self.assertEqual(listed_files, actual_files)

    def parse_calls(self, person_id, provider, metadata):
        header, delimiter, missing_code = PROVIDERS[provider]
        path = FIXTURE / metadata["path"]
        lines = path.read_text(encoding="utf-8").splitlines()
        comments = "\n".join(line for line in lines if line.startswith("#"))
        self.assertRegex(comments.lower(), r"\b(simulated|synthetic)\b")
        self.assertIn(person_id, comments)
        self.assertIn(self.manifest["assembly"], comments)
        payload = [line for line in lines if line and not line.startswith("#")]
        self.assertEqual(payload[0], header)
        records = {}
        coordinates = []
        for row in csv.reader(payload[1:], delimiter=delimiter, strict=True):
            self.assertEqual(len(row), 5 if provider == "ancestry" else 4)
            rsid, chromosome, position, *result = row
            marker = self.markers[rsid]
            self.assertEqual((chromosome, position), (marker["chromosome"], marker["position"]))
            self.assertNotIn(rsid, records)
            alleles = tuple(result) if provider == "ancestry" else tuple(result[0])
            if alleles == missing_code:
                records[rsid] = None
            else:
                self.assertEqual(len(alleles), 2)
                self.assertLessEqual(set(alleles), {marker["ref"], marker["alt"]})
                records[rsid] = tuple(sorted(alleles))
            coordinates.append((int(chromosome), int(position)))
        self.assertEqual(coordinates, sorted(coordinates))
        missing = sum(call is None for call in records.values())
        self.assertGreater(missing, 0)
        self.assertGreater(len(records) - missing, 0)
        self.assertEqual(len(records), metadata["row_count"])
        self.assertEqual(missing, metadata["missing"])
        self.assertEqual(len(records) - missing, metadata["called"])
        return records

    @staticmethod
    def called_alleles(records):
        return {marker: call for marker, call in records.items() if call is not None}

    def person_calls(self, sample):
        person_id = sample["person_id"]
        ancestry = self.parse_calls(person_id, "ancestry", sample["files"]["ancestry"])
        myheritage = self.parse_calls(person_id, "myheritage", sample["files"]["myheritage"])
        self.assertTrue(ancestry.keys() ^ myheritage.keys(), "Vendor panels must differ")
        self.assertEqual(ancestry.keys() | myheritage.keys(), self.markers.keys())
        ancestry = self.called_alleles(ancestry)
        myheritage = self.called_alleles(myheritage)
        overlap = ancestry.keys() & myheritage.keys()
        self.assertGreater(len(overlap), 100)
        self.assertEqual({rsid: ancestry[rsid] for rsid in overlap}, {rsid: myheritage[rsid] for rsid in overlap})
        combined = ancestry | myheritage
        alternate_copy_counts = {
            call.count(self.markers[rsid]["alt"]) for rsid, call in combined.items()
        }
        self.assertEqual(alternate_copy_counts, {0, 1, 2})
        return combined

    def test_provider_syntax_overlaps_and_mendelian_consistency(self):
        calls = {}
        for person_id, sample in self.samples.items():
            with self.subTest(person_id=person_id):
                calls[person_id] = self.person_calls(sample)

        parents, _ = supported_parentage(self.pedigree)
        duo_count = 0
        for child, parent_ids in parents.items():
            if child not in calls:
                continue
            available = sorted(parent_ids & calls.keys())
            for parent in available:
                with self.subTest(parent=parent, child=child):
                    overlap = calls[parent].keys() & calls[child].keys()
                    self.assertGreater(len(overlap), 100)
                    self.assertTrue(any(calls[parent][rsid] != calls[child][rsid] for rsid in overlap))
                    incompatible = [rsid for rsid in overlap if set(calls[parent][rsid]).isdisjoint(calls[child][rsid])]
                    self.assertFalse(incompatible, f"Incompatible parent/child calls: {incompatible[:5]}")
                    duo_count += 1

            if len(available) == 2:
                first, second = available
                with self.subTest(parents=(first, second), child=child):
                    overlap = calls[first].keys() & calls[second].keys() & calls[child].keys()
                    self.assertGreater(len(overlap), 100)
                    for rsid in overlap:
                        inherited = {
                            tuple(sorted((a, b))) for a in calls[first][rsid] for b in calls[second][rsid]
                        }
                        self.assertIn(calls[child][rsid], inherited, rsid)
        self.assertGreater(duo_count, 0)

    @staticmethod
    def run_generator(directory, *, check=False, pedigree=None):
        command = [
            sys.executable, str(GENERATOR), "--output-dir", str(directory),
            "--pedigree", str(pedigree or PEDIGREE), "--markers", str(FIXTURE / "markers.tsv"),
        ]
        if check:
            command.append("--check")
        return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=30)

    def test_disputed_relationships_do_not_change_simulated_calls(self):
        reduced = dict(self.pedigree)
        all_edges = self.pedigree["relationships"]
        reduced["relationships"] = [edge for edge in all_edges if edge["status"] == "supported"]
        self.assertLess(len(reduced["relationships"]), len(all_edges))
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            pedigree = output / "supported-only.json"
            pedigree.write_text(json.dumps(reduced), encoding="utf-8")
            generated = self.run_generator(output, pedigree=pedigree)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            self.assertNotEqual(read_json(output / "manifest.json")["pedigree_sha256"], self.manifest["pedigree_sha256"])
            for sample in self.samples.values():
                for entry in sample["files"].values():
                    self.assertEqual(digest(output / entry["path"]), entry["sha256"])

    def test_generator_requires_explicit_synthetic_pedigree(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            pedigree = output / "without-synthetic-flag.json"
            unmarked = dict(self.pedigree)
            del unmarked["synthetic"]
            pedigree.write_text(json.dumps(unmarked), encoding="utf-8")
            rejected = self.run_generator(output, pedigree=pedigree)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("synthetic", rejected.stderr.lower())
            self.assertFalse((output / "manifest.json").exists())
            self.assertFalse((output / "dna").exists())

    def test_regeneration_is_byte_reproducible_and_check_rejects_stale_outputs(self):
        published = self.run_generator(FIXTURE, check=True)
        self.assertEqual(published.returncode, 0, published.stderr)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            shutil.copyfile(FIXTURE / "markers.tsv", output / "markers.tsv")
            generated = self.run_generator(output)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            self.assertEqual((output / "manifest.json").read_bytes(), (FIXTURE / "manifest.json").read_bytes())
            for sample in self.samples.values():
                for entry in sample["files"].values():
                    self.assertEqual(digest(output / entry["path"]), entry["sha256"])
            verified = self.run_generator(output, check=True)
            self.assertEqual(verified.returncode, 0, verified.stderr)

            path = output / self.samples[TARGET]["files"]["ancestry"]["path"]
            original = path.read_bytes()
            stale = original + b"# stale output\n"
            path.write_bytes(stale)
            self.assertNotEqual(self.run_generator(output, check=True).returncode, 0)
            self.assertEqual(path.read_bytes(), stale)
            path.unlink()
            self.assertNotEqual(self.run_generator(output, check=True).returncode, 0)
            self.assertFalse(path.exists())
            path.write_bytes(original)

            extra = path.parent / "unlisted.txt"
            extra.write_text("stale output\n", encoding="utf-8")
            self.assertNotEqual(self.run_generator(output, check=True).returncode, 0)
            self.assertTrue(extra.is_file())


if __name__ == "__main__":
    unittest.main()
