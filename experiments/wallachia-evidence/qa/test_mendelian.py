from fractions import Fraction
from itertools import combinations_with_replacement, product
import unittest

from mendelian import Evidence, Observation, infer_locus, summarize


class MendelianRuleTests(unittest.TestCase):
    def test_all_segregation_outcomes_for_one_child(self):
        # Columns are other-parent dosages missing, 0, 1, 2.
        all_genotypes = (0, 1, 2)
        expected = {
            None: (all_genotypes, all_genotypes, all_genotypes, all_genotypes),
            0: ((0, 1), (0, 1), (0, 1), ()),
            1: (all_genotypes, (1, 2), all_genotypes, (0, 1)),
            2: ((1, 2), (), (1, 2), (1, 2)),
        }
        for child, columns in expected.items():
            for other_parent, candidates in zip((None, 0, 1, 2), columns, strict=True):
                with self.subTest(child=child, other_parent=other_parent):
                    self.assertEqual(infer_locus([Observation(child, other_parent)]).candidates, candidates)

    def test_unobserved_or_heterozygous_children_need_not_constrain(self):
        expected = Evidence("unresolved", (0, 1, 2), ())
        self.assertEqual(infer_locus([]), expected)
        self.assertEqual(infer_locus([Observation(None, 0), Observation(None, 2)]), expected)
        self.assertEqual(infer_locus([Observation(1), Observation(1, 1)]), expected)

    def test_one_transmitted_allele_guarantees_one_copy(self):
        self.assertEqual(infer_locus([Observation(0)]), Evidence("partial", (0, 1), (0,)))
        self.assertEqual(infer_locus([Observation(1, 0)]), Evidence("partial", (1, 2), (1,)))
        self.assertEqual(infer_locus([Observation(1, 2)]), Evidence("partial", (0, 1), (0,)))

    def test_opposite_transmitted_alleles_force_a_heterozygote(self):
        evidence = Evidence("diploid", (1,), (0, 1))
        self.assertEqual(infer_locus([Observation(0), Observation(2)]), evidence)
        self.assertEqual(infer_locus([Observation(1, 0), Observation(1, 2)]), evidence)
        self.assertEqual(infer_locus([Observation(2, 1), Observation(0, 1)]), evidence)

    def test_incompatible_duo_is_conflict_and_does_not_recover_copies(self):
        expected = Evidence("conflict", (), ())
        rows = [Observation(0, 2), Observation(2), Observation(0)]
        self.assertEqual(infer_locus(rows), expected)
        self.assertEqual(infer_locus(reversed(rows)), expected)

    def test_compatible_direct_child_observations_never_force_homozygosity(self):
        observations = [Observation(*row) for row in product((None, 0, 1, 2), repeat=2)]
        for rows in combinations_with_replacement(observations, 3):
            result = infer_locus(rows)
            if result.candidates:
                self.assertIn(1, result.candidates)
                if result.state == "diploid":
                    self.assertEqual(result.copies, (0, 1))

    def test_high_model_probability_is_not_a_guarantee(self):
        # Equal prior weights on 0/0 and 0/1, twelve independent transmissions,
        # and a 0/0 other parent give a 4096:1 likelihood ratio for 0/0.
        result = infer_locus([Observation(0, 0)] * 12)
        self.assertGreater(Fraction(4096, 4097), Fraction(999, 1000))
        self.assertEqual(result, Evidence("partial", (0, 1), (0,)))

    def test_coverage_denominator_does_not_depend_on_truth_or_calls(self):
        markers = ["m1", "m2", "m3", "m4"]
        evidence = {
            "m1": infer_locus([Observation(0), Observation(2)]),
            "m2": infer_locus([Observation(0)]),
            "m3": infer_locus([]),
            "m4": infer_locus([Observation(0, 2)]),
        }
        truth = {"m1": 1, "m2": None, "m3": 2, "m4": 0}
        summary = summarize(markers, evidence, truth)
        self.assertEqual(summary["supported_copy_coverage"], {"numerator": 3, "denominator": 8, "value": 0.375})
        self.assertEqual(summary["diploid_completeness"]["denominator"], 4)
        self.assertEqual(summary["truth_loci"], 3)
        self.assertEqual(summary["joint_correct_diploid"]["denominator"], 3)
        self.assertEqual(summary["incompatible_truth"], 1)
        self.assertEqual(summary["partial_compatibility"]["denominator"], 0)
        self.assertIsNone(summary["partial_compatibility"]["value"])
        self.assertEqual(summarize(markers, evidence)["supported_copy_coverage"], summary["supported_copy_coverage"])

    def test_reject_invalid_calls_and_changed_marker_panel(self):
        for child in (True, -1, 3, "1", (0, 1)):
            with self.subTest(child=child), self.assertRaises(ValueError):
                infer_locus([Observation(child)])
        with self.assertRaises(ValueError):
            infer_locus([Observation(None, False)])
        with self.assertRaises(ValueError):
            summarize(["m1"], {})
        with self.assertRaises(ValueError):
            summarize(["m1", "m1"], {"m1": infer_locus([])})
        with self.assertRaises(ValueError):
            summarize(["m1"], {"m1": infer_locus([])}, {})


if __name__ == "__main__":
    unittest.main()
