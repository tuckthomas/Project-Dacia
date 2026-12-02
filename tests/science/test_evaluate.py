"""Public arithmetic fixtures only. No challenge generator or holdout seed."""

from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from evaluate import evaluate, expected_inherited_coverage, panel_digest


def call(state, *copies):
    return {
        "state": state,
        "copies": [{"allele": allele, "basis": basis} for allele, basis in copies],
    }


def documents(examples):
    markers = [f"m{i}" for i in range(len(examples))]
    panel = {
        "schema": "scalar-panel-v1",
        "case": "public-arithmetic",
        "target": "synthetic-target",
        "catalog": "synthetic-biallelic-v1",
        "eligible_markers": markers,
    }
    digest = panel_digest(panel)
    predictions = {
        "schema": "scalar-predictions-v1",
        "panel_sha256": digest,
        "rows": {marker: row for marker, (_, row) in zip(markers, examples)},
    }
    truth = {
        "schema": "scalar-truth-v1",
        "panel_sha256": digest,
        "rows": {marker: gt for marker, (gt, _) in zip(markers, examples)},
    }
    return panel, predictions, truth


def hand_fixture():
    a, b = (0, "supported"), (1, "supported")
    i = (1, "imputed")
    return documents([
        ([0, 0], call("diploid", a, a)),
        ([1, 0], call("diploid", a, b)),
        ([1, 1], call("diploid", a, i)),
        ([0, 0], call("diploid", i, i)),
        ([0, 1], call("partial", b)),
        ([0, 0], call("partial", b)),
        ([1, 1], call("unresolved")),
        ([0, 1], call("conflict")),
        ([0, 1], call("parent_unassigned")),
        (None, call("diploid", i, i)),
    ])


class ScalarEvaluationTests(unittest.TestCase):
    def test_hand_calculated_genotypes_and_copies(self):
        summary = evaluate(*hand_fixture())
        self.assertEqual(summary["eligible_loci"], 10)
        self.assertEqual(summary["eligible_truth_loci"], 9)
        self.assertEqual(summary["state_counts"], {
            "diploid": 5, "partial": 2, "unresolved": 1, "conflict": 1, "parent_unassigned": 1
        })
        expected = {
            "supported_copy_coverage": (7, 20), "imputed_copy_fraction": (5, 20),
            "reported_copy_fraction": (12, 20), "diploid_completeness": (5, 10),
            "conditional_concordance": (2, 4), "genotype_error_rate": (2, 4),
            "joint_correct_call_fraction": (2, 9), "nonreference_concordance": (1, 3),
            "partial_allele_compatibility": (1, 2),
        }
        for key, (n, d) in expected.items():
            self.assertEqual(summary["metrics"][key], {"numerator": n, "denominator": d, "value": n/d})

    def test_empty_or_all_abstaining_panels(self):
        empty = evaluate(*documents([]))
        for result in empty["metrics"].values():
            self.assertEqual(result, {"numerator": 0, "denominator": 0, "value": None})
        metrics = evaluate(*documents([([1, 1], call("unresolved"))]))["metrics"]
        self.assertIsNone(metrics["conditional_concordance"]["value"])
        self.assertEqual(metrics["joint_correct_call_fraction"]["value"], 0)

    def test_more_calls_can_lower_concordance_without_adding_correct_calls(self):
        panel, predictions, truth = hand_fixture()
        before = evaluate(panel, predictions, truth)["metrics"]
        predictions["rows"]["m6"] = call("diploid", (0, "imputed"), (0, "imputed"))
        after = evaluate(panel, predictions, truth)["metrics"]
        self.assertGreater(after["diploid_completeness"]["value"], before["diploid_completeness"]["value"])
        self.assertLess(after["conditional_concordance"]["value"], before["conditional_concordance"]["value"])
        self.assertEqual(after["joint_correct_call_fraction"], before["joint_correct_call_fraction"])
        self.assertEqual(after["supported_copy_coverage"], before["supported_copy_coverage"])

    def test_seeded_order_independence_and_abstention(self):
        rng = random.Random(14019)
        for _ in range(80):
            examples = []
            complete = correct = truth_count = 0
            for _marker in range(rng.randint(1, 40)):
                gt = [rng.randrange(2), rng.randrange(2)] if rng.random() < 0.85 else None
                if gt is not None:
                    truth_count += 1
                values = rng.choices((0, 1), k=rng.randrange(3))
                state = ("unresolved", "partial", "diploid")[len(values)]
                pred = call(state, *((v, rng.choice(("supported", "imputed"))) for v in values))
                examples.append((gt, pred))
                if gt is not None and len(values) == 2:
                    complete += 1
                    correct += sorted(values) == sorted(gt)
            panel, predictions, truth = documents(examples)
            metrics = evaluate(panel, predictions, truth)["metrics"]
            self.assertEqual(metrics["conditional_concordance"]["denominator"], complete)
            self.assertEqual(metrics["joint_correct_call_fraction"]["numerator"], correct)
            self.assertEqual(metrics["joint_correct_call_fraction"]["denominator"], truth_count)
            for row in predictions["rows"].values():
                row["copies"].reverse()
            predictions["rows"] = dict(reversed(predictions["rows"].items()))
            self.assertEqual(evaluate(panel, predictions, truth)["metrics"], metrics)

    def test_mismatched_panel_or_row_coverage_rejected(self):
        panel, predictions, truth = hand_fixture()
        for key, value in (("target", "different"), ("catalog", "changed"), ("case", "elsewhere"),
                           ("eligible_markers", list(reversed(panel["eligible_markers"])))):
            with self.subTest(key=key), self.assertRaises(ValueError):
                evaluate({**panel, key: value}, predictions, truth)
        with self.assertRaises(ValueError):
            evaluate({**panel, "eligible_markers": ["m0", "m0"]}, predictions, truth)
        for document in (predictions, truth):
            for row_change in ("omit", "extra"):
                with self.subTest(schema=document["schema"], change=row_change):
                    changed = deepcopy(document)
                    if row_change == "omit":
                        del changed["rows"]["m0"]
                    else:
                        changed["rows"]["outside"] = None
                    args = (changed, truth) if document is predictions else (predictions, changed)
                    with self.assertRaises(ValueError):
                        evaluate(panel, *args)

    def test_invalid_states_cannot_silently_become_calls(self):
        panel, predictions, truth = hand_fixture()
        for row in (
            call("diploid", (1, "supported")), call("partial", (1, "supported"), (1, "supported")),
            call("unresolved", (0, "supported")), call("parent_unassigned", (1, "supported")),
            call("diploid", (False, "supported"), (0, "supported")), call("partial", (2, "supported")),
            call("partial", (1, "observed")), call("observed"),
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                evaluate(panel, {**predictions, "rows": {**predictions["rows"], "m0": row}}, truth)
        for gt in ([1], [0, 1, 1], [True, 0], [1, 2]):
            with self.subTest(gt=gt), self.assertRaises(ValueError):
                evaluate(panel, predictions, {**truth, "rows": {**truth["rows"], "m0": gt}})

    def test_cli_returns_aggregate_and_rejects_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for name, value in zip(("panel", "predictions", "truth"), hand_fixture()):
                path = Path(directory) / (name + ".json")
                path.write_text(json.dumps(value), encoding="utf-8")
                paths.append(path)
            command = [sys.executable, Path(__file__).with_name("evaluate.py"), *paths]
            run = subprocess.run(command, check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(run.stdout), evaluate(*hand_fixture()))
            paths[2].write_text('{"private-test-id":0,"private-test-id":1}', encoding="utf-8")
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, "")
            self.assertNotIn("private-test-id", run.stderr)


class InheritanceExpectationTests(unittest.TestCase):
    def test_plan_examples(self):
        for children, branches, expected in (
            (0, [], 0), (3, [], Fraction(7, 8)), (3, [1], Fraction(29, 32)),
            (3, [2, 0], Fraction(59, 64)), (3, [1, 1], Fraction(119, 128)),
            (11, [], Fraction(2047, 2048)),
        ):
            self.assertEqual(expected_inherited_coverage(children, branches), expected)

    def test_branch_dependence_by_exhausting_transmissions(self):
        # One typed child; one untyped child with two typed children.
        paths = list(product((False, True), repeat=4))
        votes = [d or (u and (g1 or g2)) for d, u, g1, g2 in paths]
        self.assertEqual(expected_inherited_coverage(1, [2]), Fraction(sum(votes), len(votes)))

    def test_t003_grandchildren_of_a_typed_child(self):
        # Track one founder copy through three typed siblings, then two grandchildren of sibling 1.
        represented = 0
        for sibling1, sibling2, sibling3, gamete1, gamete2 in product((False, True), repeat=5):
            children_have_copy = sibling1 or sibling2 or sibling3
            grandchildren_have_copy = sibling1 and (gamete1 or gamete2)
            visible = children_have_copy or grandchildren_have_copy
            self.assertEqual(visible, children_have_copy)
            represented += visible
        self.assertEqual(Fraction(represented, 32), expected_inherited_coverage(3, []))

    def test_invalid_branch_counts(self):
        for children, branches in ((-1, []), (True, []), (0, [-1]), (0, [1.5])):
            with self.assertRaises(ValueError):
                expected_inherited_coverage(children, branches)


if __name__ == "__main__":
    unittest.main()
