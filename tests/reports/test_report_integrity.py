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
OLT = ROOT / "fixtures/synthetic/olt"
LINKED = ROOT / "experiments/linked-family-comparison/results.json"
FAMILIES = ("wallachia", "transylvania", "olt")
EDITIONS = {"guide": "Family guide", "technical": "Technical report"}
FOLLOW_UP = "linked-family-comparison"
EXTERNAL = "external-engine-comparison"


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
                sections_by_edition = report["editions"]
                self.assertEqual(sections_by_edition.keys(), EDITIONS.keys())
                self.assertNotEqual(sections_by_edition["guide"]["intro"], sections_by_edition["technical"]["intro"])
                self.assertTrue(sections_by_edition["guide"]["sections"])
                for edition, content in sections_by_edition.items():
                    self.assertTrue(content["intro"].strip())
                    edition_ids = [section["id"] for section in content["sections"]]
                    self.assertEqual(len(edition_ids), len(set(edition_ids)))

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
        labels = [row["label"] for row in report["comparisons"]]
        self.assertTrue(all(label.strip() for label in labels))
        self.assertEqual(len(labels), len(set(labels)))
        actual = Counter((row["scorable"], row["accepted"], row["correct"]) for row in report["comparisons"])
        self.assertEqual(actual, Counter(expected))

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
        self.assert_comparison_counts(self.reports["wallachia"], [
            (arm["scorable"], arm["calls"], arm["correct_calls"])
            for arm in totals.values()
        ])

    def assert_simulation_counts(self, report, source, scenario_id):
        scenarios = {scenario["id"]: scenario for scenario in source["scenarios"]}
        primary = scenarios[scenario_id]
        direct = primary["direct"]
        scorable = source["truth_scorable_loci"]
        self.assertEqual(report["evidence"], {
            "scorable": scorable, "both": direct["complete"], "one": direct["one_copy"], "neither": direct["none"],
        })
        model = primary["alpha"]["default"]
        self.assertEqual((report["model"]["accepted"], report["model"]["correct"]),
                         (model["complete"], model["complete_correct"]))
        observations = [scenario["alpha"]["default"] for scenario in scenarios.values()]
        self.assert_comparison_counts(report, [
            (scorable, run["complete"], run["complete_correct"])
            for run in observations
        ])

    def test_transylvania_headline_and_table_match_simulation(self):
        self.assert_simulation_counts(
            self.reports["transylvania"], read_json(TRANSYLVANIA / "result.json"), "add_target_parents",
        )

    def test_olt_headline_and_table_match_simulation(self):
        report = self.reports["olt"]
        source = read_json(OLT / "result.json")
        self.assert_simulation_counts(report, source, "rich_extended")
        self.assertEqual(report["target_id"], source["target"]["id"])
        self.assertEqual(report["title"], "Elena Popescu")
        historical = read_json(OLT / "pedigree.json")
        original_people = historical["persons"]
        self.assertLess(len({person["label"] for person in original_people}), len(original_people))
        expected_labels = {person["id"]: f"{person['label']} ({person['birth_year']})" for person in original_people}
        actual_labels = {person["id"]: person["label"] for person in report["pedigree"]["persons"]}
        self.assertEqual(actual_labels, expected_labels)
        self.assertEqual(actual_labels[report["target_id"]], "Elena Popescu (1932)")
        selected_edges = {(edge["parent_id"], edge["child_id"]) for edge in historical["relationships"]
                          if edge["status"] == "supported" and edge["kind"] == "biological"}
        actual_edges = {(edge["parent_id"], edge["child_id"]) for edge in report["pedigree"]["relationships"]}
        self.assertEqual(actual_edges, selected_edges)

    def test_olt_technical_tables_match_frozen_scenarios_and_replicates(self):
        source = read_json(OLT / "result.json")
        sections = self.reports["olt"]["editions"]["technical"]["sections"]
        tables = {section["id"]: section["table"]["rows"] for section in sections if "table" in section}
        self.assertEqual(source["primary_scenario"], "rich_extended")

        def model_ratio(model):
            return f"{model['complete_correct']:,} / {model['complete']:,}"

        direct = []
        sensitivity = []
        for scenario in source["scenarios"]:
            observed = str(scenario["n_observed"])
            direct.append([observed, *(f"{scenario['direct'][key]:,}" for key in ("complete", "one_copy", "none"))])
            sensitivity.append([observed, *(model_ratio(scenario["alpha"][setting])
                                            for setting in ("default", "no_phase_founder"))])
        self.assertEqual(tables["direct-evidence"], direct)
        self.assertEqual(tables["model-sensitivity"], sensitivity)

        repeats = []
        for replicate in source["replicates"]:
            model = replicate["alpha"]["default"]
            scorable = replicate["truth_scorable_loci"]
            rate = Decimal(100 * model["complete_correct"]) / scorable
            repeats.append([str(replicate["seed"]), f"{scorable:,}", model_ratio(model), f"{rate:.1f}"])
        self.assertEqual(tables["replicated-genomes"], repeats)

    def study_rows(self, rows, empty):
        def ratio(correct, total):
            percentage = f"{correct / total:.1%}" if total else empty
            return f"{correct:,} / {total:,} ({percentage})"

        expected = []
        for row in rows:
            accepted, correct, eligible = (row[key] for key in ("accepted", "correct", "scorable"))
            self.assertTrue(0 <= correct <= accepted <= eligible and eligible > 0)
            expected.append([row["label"], row["mode"], ratio(correct, eligible), ratio(correct, accepted)])
        return expected

    def test_both_report_editions_show_linked_study_counts_and_denominators(self):
        linked = read_json(LINKED)
        self.assertEqual(linked["schema"], 1)
        for family, report in self.reports.items():
            study = linked["cases"][family]
            expected = self.study_rows(study["rows"], "no accepted calls")
            self.assertTrue(expected)
            for edition in EDITIONS:
                with self.subTest(family=family, edition=edition):
                    view = report["editions"][edition]
                    sections = [section for section in view["sections"] if section["id"] == FOLLOW_UP]
                    self.assertEqual(len(sections), 1)
                    follow_up, = sections
                    self.assertEqual(follow_up, view["sections"][0])
                    self.assertTrue(view["intro"].startswith("Original single-site study."))
                    self.assertIn(study["note"], follow_up["paragraphs"])
                    self.assertEqual(follow_up["table"]["columns"],
                                     ["Scenario", "Method or setting", "Correct / eligible", "Correct / accepted"])
                    self.assertEqual(follow_up["table"]["rows"], expected)

    def test_olt_editions_show_external_engine_counts_and_denominators(self):
        study = read_json(LINKED)["cases"]["olt"]["external"]
        expected = self.study_rows(study["rows"], "no reported pairs")
        self.assertTrue(expected)
        for family, report in self.reports.items():
            for edition in EDITIONS:
                with self.subTest(family=family, edition=edition):
                    sections = report["editions"][edition]["sections"]
                    matches = [section for section in sections if section["id"] == EXTERNAL]
                    if family != "olt":
                        self.assertEqual(matches, [])
                        continue
                    self.assertEqual(matches, [sections[1]])
                    external, = matches
                    self.assertIn(study[f"{edition}_note"], external["paragraphs"])
                    self.assertEqual(external["table"]["columns"],
                                     ["Scenario", "Method or setting", "Correct / eligible", "Correct / reported pairs"])
                    self.assertEqual(external["table"]["rows"], expected)


class ReportAssetTests(unittest.TestCase):
    def test_six_distinct_pdf_signatures_and_embedded_source_digests(self):
        pdf_digests = set()
        for family in FAMILIES:
            digest = hashlib.sha256((REPORTS / f"{family}.json").read_bytes()).hexdigest().encode("ascii")
            for edition in EDITIONS:
                with self.subTest(family=family, edition=edition):
                    pdf = (REPORTS / f"{family}-{edition}.pdf").read_bytes()
                    self.assertTrue(pdf.startswith(b"%PDF-"))
                    self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))
                    subject = re.search(rb"/Subject[^\r\n]*source JSON SHA-256 ([0-9a-f]{64})", pdf)
                    self.assertIsNotNone(subject, "Missing report data digest in PDF metadata")
                    self.assertEqual(subject.group(1), digest)
                    pdf_digests.add(hashlib.sha256(pdf).hexdigest())
        self.assertEqual(len(pdf_digests), len(FAMILIES) * len(EDITIONS))

    def test_legacy_pdfs_match_their_technical_editions(self):
        for family in ("wallachia", "transylvania"):
            with self.subTest(family=family):
                self.assertEqual((REPORTS / f"{family}.pdf").read_bytes(),
                                 (REPORTS / f"{family}-technical.pdf").read_bytes())


@unittest.skipUnless(shutil.which("pdftotext") and shutil.which("pdfinfo"), "PDF text checks require Poppler command-line tools")
class ReportPdfTests(unittest.TestCase):
    def test_pdf_covers_editions_numbering_unicode_and_source_identity(self):
        for family in FAMILIES:
            document = REPORTS / f"{family}.json"
            report = read_json(document)
            for edition, label in EDITIONS.items():
                with self.subTest(family=family, edition=edition):
                    pdf = REPORTS / f"{family}-{edition}.pdf"
                    metadata = pdf_command("pdfinfo", pdf)
                    self.assertIn(hashlib.sha256(document.read_bytes()).hexdigest(), metadata)
                    pages = [plain_text(page) for page in pdf_command("pdftotext", "-layout", pdf, "-").split("\f") if page.strip()]
                    self.assertGreaterEqual(len(pages), 3)
                    self.assertRegex(metadata, rf"(?m)^Pages:\s+{len(pages)}\s*$")
                    self.assertIn(plain_text(report["title"]), pages[0])
                    self.assertIn("Project Dacia", pages[0])
                    self.assertIn(label.casefold(), pages[0].casefold())
                    if family == "wallachia":
                        self.assertRegex(pages[0], r"[TȚ]epeș")
                    for page, text in enumerate(pages, 1):
                        self.assertIn(f"Page {page} of {len(pages)}", text)
                    self.assert_edition_parity(pdf, report, edition)

    def assert_edition_parity(self, pdf, report, edition):
        # PDF tables read columnwise in layout mode when a cell wraps.
        whole = plain_text(pdf_command("pdftotext", "-raw", pdf, "-"))
        for count in (*report["evidence"].values(), report["model"]["accepted"], report["model"]["correct"]):
            rendered = (re.escape(str(count)), re.escape(format(count, ",")))
            self.assertRegex(whole, rf"(?<!\d)(?:{'|'.join(rendered)})(?!\d)")
        view = report["editions"][edition]
        self.assertIn(plain_text(view["intro"]), whole)
        sections = view["sections"]
        if edition == "technical":
            self.assertIn(report["model"]["engine"], whole)
            for scenario in report["comparisons"]:
                self.assertIn(plain_text(scenario["label"]), whole)
                for key in ("scorable", "accepted", "correct"):
                    count = scenario[key]
                    self.assertRegex(whole, rf"(?<!\d)(?:{count}|{count:,})(?!\d)")
        for section in sections:
            self.assertIn(plain_text(section["title"]), whole)
            if "table" in section:
                for row in section["table"]["rows"]:
                    for cell in row:
                        self.assertIn(plain_text(str(cell)), whole)
                    if section["id"] in (FOLLOW_UP, EXTERNAL):
                        self.assertIn(plain_text(" ".join(row)), whole)


if __name__ == "__main__":
    unittest.main()
