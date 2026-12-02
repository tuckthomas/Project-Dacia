"""Verify browser report data and generated PDFs against frozen evidence sources."""

from collections import Counter
import csv
from decimal import Decimal
from graphlib import TopologicalSorter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata
import unittest


ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "apps/web/public/reports"
WALLACHIA = ROOT / "experiments/wallachia-evidence"
TRANSYLVANIA = ROOT / "fixtures/synthetic/transylvania"
FAMILIES = ("wallachia", "transylvania")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def plain_text(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def pdf_command(program, *args):
    result = subprocess.run([program, *map(str, args)], capture_output=True, text=True, check=True, timeout=15)
    return result.stdout


class ReportSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports = {family: read_json(REPORTS / f"{family}.json") for family in FAMILIES}

    def test_report_schema_and_synthetic_pedigrees(self):
        for family, report in self.reports.items():
            with self.subTest(family=family):
                self.assertEqual(report["schema_version"], 1)
                self.assertEqual(report["id"], family)
                self.assertTrue(report["title"].strip())
                self.assertTrue(report["sources"])
                self.assertTrue(all(source["label"] and source["url"] for source in report["sources"]))
                section_ids = [section["id"] for section in report["sections"]]
                self.assertEqual(len(set(section_ids)), len(section_ids))
                self.assertIn("relative-comparison", section_ids)

                evidence = report["evidence"]
                self.assertEqual(set(evidence), {"scorable", "both", "one", "neither"})
                self.assertTrue(all(type(value) is int and value >= 0 for value in evidence.values()))
                self.assertEqual(evidence["both"] + evidence["one"] + evidence["neither"], evidence["scorable"])
                self.assertLessEqual(0, report["model"]["correct"])
                self.assertLessEqual(report["model"]["correct"], report["model"]["accepted"])
                self.assertLessEqual(report["model"]["accepted"], evidence["scorable"])
                self.assertEqual(Decimal(str(report["model"]["threshold"])), Decimal("0.90"))

                family_tree = report["pedigree"]
                self.assertIs(family_tree["synthetic"], True)
                people = {person["id"]: person["label"] for person in family_tree["persons"]}
                self.assertEqual(len(people), len(family_tree["persons"]))
                self.assertIn(report["target_id"], people)
                topological = TopologicalSorter({person_id: [] for person_id in people})
                edges = set()
                for edge in family_tree["relationships"]:
                    parent, child = edge["parent_id"], edge["child_id"]
                    self.assertIn(parent, people)
                    self.assertIn(child, people)
                    self.assertNotEqual(parent, child)
                    self.assertNotIn((parent, child), edges)
                    edges.add((parent, child))
                    topological.add(child, parent)
                self.assertTrue(edges)
                self.assertEqual(set(topological.static_order()), people.keys())

    def test_wallachia_headline_rescores_comparable_original_sites(self):
        report = self.reports["wallachia"]
        evidence = Counter()
        model_calls = correct = 0
        categories = {"REF+ALT": "both", "REF": "one", "ALT": "one", "neither": "neither"}
        rows = csv_rows(WALLACHIA / "original/all_sites.csv")
        self.assertEqual(len(rows), 2464)
        for row in rows:
            if row["target_comparison_dosage"] == "":
                continue
            evidence["scorable"] += 1
            evidence[categories[row["sons_forced_alleles"]]] += 1
            probabilities = [Decimal(row[f"all_P{i}"]) for i in range(3)]
            most_likely = max(range(3), key=probabilities.__getitem__)
            if probabilities[most_likely] >= Decimal("0.90"):
                model_calls += 1
                correct += most_likely == int(row["target_comparison_dosage"])

        self.assertEqual(report["evidence"], dict(evidence))
        self.assertEqual((report["model"]["accepted"], report["model"]["correct"]), (model_calls, correct))
        self.assertRegex(report["title"], r"[TȚ]epeș")

        historical = read_json(ROOT / "fixtures/synthetic/wallachia/pedigree.json")
        supported = {(edge["parent_id"], edge["child_id"]) for edge in historical["relationships"]
                     if edge["status"] == "supported" and edge["kind"] == "biological"}
        actual = {(edge["parent_id"], edge["child_id"]) for edge in report["pedigree"]["relationships"]}
        self.assertEqual(actual, supported)

    def assert_comparison_counts(self, report, expected):
        section = next(item for item in report["sections"] if item["id"] == "relative-comparison")
        table = section["table"]
        self.assertEqual(table["columns"][1:], ["Correct full calls per 100 sites", "Correct / confident calls"])
        self.assertEqual(len(table["rows"]), len(expected))
        actual = {}
        for label, per_100, match in table["rows"]:
            counts = tuple(map(int, re.findall(r"\d+", str(match).replace(",", ""))))
            self.assertEqual(len(counts), 2)
            self.assertTrue(label)
            self.assertNotIn(counts, actual)
            rendered = str(per_100).replace("%", "").strip()
            value = Decimal(rendered)
            half_unit = Decimal("0.5") * Decimal(10) ** value.as_tuple().exponent
            actual[counts] = (value, half_unit)
        self.assertEqual(actual.keys(), expected.keys())
        for counts, expected_rate in expected.items():
            value, half_unit = actual[counts]
            self.assertLessEqual(abs(value - expected_rate), half_unit, f"Incorrect rate for {counts}")

    def test_wallachia_relatives_table_matches_fresh_seed_counts(self):
        rows = csv_rows(WALLACHIA / "relatives/by_seed.csv")
        totals = {}
        for row in rows:
            seed = int(row["seed"])
            if seed == 1476:
                continue
            aggregate = totals.setdefault(row["arm"], Counter())
            aggregate.update({key: int(row[key]) for key in ("scorable", "calls", "correct_calls")})
            aggregate["seeds"] += 1
        self.assertEqual(len(totals), 6)
        self.assertTrue(all(arm["seeds"] == 12 for arm in totals.values()))
        self.assert_comparison_counts(self.reports["wallachia"], {
            (arm["correct_calls"], arm["calls"]): Decimal(100 * arm["correct_calls"]) / arm["scorable"]
            for arm in totals.values()
        })

    def test_transylvania_headline_and_table_match_simulation(self):
        report = self.reports["transylvania"]
        source = read_json(TRANSYLVANIA / "result.json")
        scenarios = {scenario["id"]: scenario for scenario in source["scenarios"]}
        primary = scenarios["add_target_parents"]
        direct = primary["direct"]
        scorable = source["truth_scorable_loci"]
        self.assertEqual(report["evidence"], {
            "scorable": scorable, "both": direct["complete"], "one": direct["one_copy"], "neither": direct["none"],
        })
        model = primary["alpha"]["default"]
        self.assertEqual((report["model"]["accepted"], report["model"]["correct"]),
                         (model["complete"], model["complete_correct"]))
        observations = [scenario["alpha"]["default"] for scenario in scenarios.values()]
        self.assert_comparison_counts(report, {
            (run["complete_correct"], run["complete"]): Decimal(100 * run["complete_correct"]) / scorable
            for run in observations
        })


class ReportAssetTests(unittest.TestCase):
    def test_pdf_signature_and_embedded_source_digest(self):
        for family in FAMILIES:
            with self.subTest(family=family):
                pdf = (REPORTS / f"{family}.pdf").read_bytes()
                digest = hashlib.sha256((REPORTS / f"{family}.json").read_bytes()).hexdigest().encode("ascii")
                self.assertTrue(pdf.startswith(b"%PDF-"))
                self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))
                self.assertRegex(pdf, rb"/Subject[^\r\n]*source JSON SHA-256 " + digest)


@unittest.skipUnless(shutil.which("pdftotext") and shutil.which("pdfinfo"), "PDF text checks require Poppler command-line tools")
class ReportPdfTests(unittest.TestCase):
    def test_pdf_cover_layout_numbering_unicode_and_source_identity(self):
        for family in FAMILIES:
            with self.subTest(family=family):
                document = REPORTS / f"{family}.json"
                report = read_json(document)
                pdf = REPORTS / f"{family}.pdf"
                self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
                metadata = pdf_command("pdfinfo", pdf)
                self.assertIn(hashlib.sha256(document.read_bytes()).hexdigest(), metadata)
                pages = [plain_text(page) for page in pdf_command("pdftotext", "-layout", pdf, "-").split("\f") if page.strip()]
                self.assertGreaterEqual(len(pages), 3)
                self.assertRegex(metadata, rf"(?m)^Pages:\s+{len(pages)}\s*$")
                self.assertIn(plain_text(report["title"]), pages[0])
                self.assertIn("Project Dacia", pages[0])
                if family == "wallachia":
                    self.assertRegex(pages[0], r"[TȚ]epeș")
                for page, text in enumerate(pages, 1):
                    self.assertIn(f"Page {page} of {len(pages)}", text)

                # PDF tables read columnwise in layout mode when a cell wraps.
                whole = plain_text(pdf_command("pdftotext", "-raw", pdf, "-"))
                for count in (*report["evidence"].values(), report["model"]["accepted"], report["model"]["correct"]):
                    rendered = (re.escape(str(count)), re.escape(format(count, ",")))
                    self.assertRegex(whole, rf"(?<!\d)(?:{'|'.join(rendered)})(?!\d)")
                self.assertIn(report["model"]["engine"], whole)
                for section in report["sections"]:
                    self.assertIn(plain_text(section["title"]), whole)
                    if "table" in section:
                        for row in section["table"]["rows"]:
                            for cell in row:
                                self.assertIn(plain_text(str(cell)), whole)


if __name__ == "__main__":
    unittest.main()
