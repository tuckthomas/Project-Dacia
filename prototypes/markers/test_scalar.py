import dataclasses
import itertools
import json
import pathlib
import unittest

from scalar import Call, Marker, Scalar, catalog_hash, decode, encode, require_catalog, validate_gp


FIXTURE = json.loads(pathlib.Path(__file__).with_name("synthetic.json").read_text())


class ScalarContractTests(unittest.TestCase):
    def test_ordered_catalog_and_interval_boundaries(self):
        markers = [Marker(*row) for row in FIXTURE["markers"]]
        digest = catalog_hash(FIXTURE["assembly"], markers)
        require_catalog(digest, FIXTURE["catalog_sha256"])
        self.assertEqual([m.interval0() for m in markers], [(0, 1), (1, 2), (0, 1)])
        for altered in (markers[::-1], [markers[0], markers[0]], []):
            with self.assertRaises(ValueError):
                catalog_hash(FIXTURE["assembly"], altered)
        for assembly, rows in (("OtherSynthetic-v1", markers), (FIXTURE["assembly"], markers[1:])):
            with self.assertRaises(ValueError):
                require_catalog(catalog_hash(assembly, rows), digest)
        with self.assertRaises(ValueError):
            require_catalog(None, None)

    def test_ineligible_markers(self):
        for row in ((23, 1, "A", "G"), (1, 0, "A", "G"), (1, 1, "A", "A"),
                    (1, 1, "A", "C,T"), (1, 1, "AC", "C"), (1, True, "A", "G")):
            with self.subTest(row=row), self.assertRaises(ValueError):
                Marker(*row)

    def test_hand_calculated_cases(self):
        for item in FIXTURE["cases"]:
            with self.subTest(case=item["case"]):
                call = Call(tuple(item["alleles"]), item["reason"], item["phase_set"])
                expected = Scalar(*item["scalar"], call.reason, call.phase_set)
                self.assertEqual(encode(call), expected)
                self.assertEqual(decode(expected), call)

    def test_all_phased_copy_patterns(self):
        for a, b in itertools.product((None, 0, 1), repeat=2):
            if a is None and b is None:
                continue
            call = Call((a, b), phase_set="synthetic-local-block")
            self.assertEqual(decode(encode(call)), call)
            self.assertEqual(encode(call).known_mask.bit_count(), sum(x is not None for x in (a, b)))

    def test_unphased_reordering_keeps_evidence_with_its_allele(self):
        call = Call.unphased([(1, ("synthetic-transmission",)), (0, ("synthetic-imputation",))])
        self.assertEqual(call.alleles, (0, 1))
        self.assertEqual(call.evidence, (("synthetic-imputation",), ("synthetic-transmission",)))
        self.assertEqual(decode(encode(call)), call)
        with self.assertRaises(ValueError):
            Call.unphased([(1, ()), (None, ("synthetic-transmission",))])

    def test_inconsistent_masks_rejected(self):
        partial = encode(Call((1, None)))
        for changes in ({"diploid_code": 2}, {"known_mask": 0}, {"alt_mask": 3},
                        {"known_mask": 3}, {"alt_mask": -1}, {"diploid_code": True}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                decode(dataclasses.replace(partial, **changes))

    def test_invalid_call_metadata(self):
        for slots, reason, phase in (((0,), None, None), ((None, None), None, None),
                                     ((1, 0), None, None), ((None, 1), None, None),
                                     ((1, None), "conflict", None), ((1, 1), None, ""),
                                     ((None, None), "unresolved", "block")):
            with self.assertRaises(ValueError):
                Call(slots, reason, phase)

    def test_raw_probability_semantics(self):
        validate_gp(None)
        validate_gp([0.25, 0.5, 0.25])
        validate_gp([0.333333, 0.333333, 0.333334])
        for invalid in ([1, 0], [0.5, 0.5, 0.1], [0, float("nan"), 1],
                        [1, -0.1, 0.1], [0, float("inf"), 0], [False, 0, 1]):
            with self.assertRaises(ValueError):
                validate_gp(invalid)
