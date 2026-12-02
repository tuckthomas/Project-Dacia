"""Compare the published GEDCOM relationships and citations with the sourced graph."""

import subprocess
import sys
import unittest
from collections import defaultdict

from test_fixture import FIXTURE, PEDIGREE, ROOT, read_json


def records(text):
    record = None
    for line in text.splitlines():
        level, tag, *payload = line.split(" ", 2)
        value = payload[0] if payload else ""
        if level == "0":
            if record is not None:
                yield record
            record = (value, tag, []) if tag.startswith("@") else (tag, "", [])
        else:
            record[2].append((int(level), tag, value))
    if record is not None:
        yield record


def values(fields, tag, level=1):
    return [value for item_level, item, value in fields if item_level == level and item == tag]


class GedcomExportTests(unittest.TestCase):
    def test_supported_graph_and_source_references_round_trip(self):
        pedigree = read_json(PEDIGREE)
        text = (FIXTURE / "wallachia.ged").read_text(encoding="utf-8")
        parsed = list(records(text))
        self.assertEqual(parsed[0][:2], ("HEAD", ""))
        self.assertEqual(values(parsed[0][2], "VERS", level=2), ["7.0"])
        self.assertEqual(parsed[-1], ("TRLR", "", []))
        self.assertIn("computer-generated", text)

        by_type = defaultdict(dict)
        cross_references = set()
        for tag, xref, fields in parsed[1:-1]:
            self.assertIn(tag, {"INDI", "FAM", "SOUR"})
            self.assertTrue(xref.startswith("@") and xref.endswith("@"))
            self.assertNotIn(xref, cross_references)
            cross_references.add(xref)
            by_type[tag][xref] = fields

        ids = {}
        labels = {}
        for xref, fields in by_type["INDI"].items():
            person_id, = values(fields, "EXID")
            label, = values(fields, "NAME")
            self.assertNotIn(person_id, labels)
            ids[xref] = person_id
            labels[person_id] = label
        self.assertEqual(labels, {person["id"]: person["label"] for person in pedigree["persons"]})

        sources = {}
        for xref, fields in by_type["SOUR"].items():
            title, = values(fields, "TITL")
            source_url, = values(fields, "NOTE")
            sources[xref] = (title, source_url)
        sources_by_id = {source["id"]: (source["title"], source["url"]) for source in pedigree["sources"]}
        self.assertCountEqual(sources.values(), sources_by_id.values())

        parent_families = defaultdict(list)
        child_families = defaultdict(list)
        edges = {}
        for family, fields in by_type["FAM"].items():
            citations = values(fields, "SOUR")
            pages = values(fields, "PAGE", level=2)
            self.assertEqual(len(citations), len(pages))
            self.assertTrue(citations)
            evidence = list(zip([sources[pointer] for pointer in citations], pages, strict=True))
            child_refs = values(fields, "CHIL")
            self.assertTrue(child_refs)
            for child in child_refs:
                child_families[child].append(family)
            for tag, role in (("HUSB", "father"), ("WIFE", "mother")):
                parent_refs = values(fields, tag)
                self.assertLessEqual(len(parent_refs), 1)
                for parent in parent_refs:
                    parent_families[parent].append(family)
                    for child in child_refs:
                        key = (ids[parent], ids[child], role)
                        self.assertNotIn(key, edges)
                        edges[key] = evidence

        for person, fields in by_type["INDI"].items():
            self.assertCountEqual(values(fields, "FAMS"), parent_families[person])
            self.assertCountEqual(values(fields, "FAMC"), child_families[person])

        supported = {
            (edge["parent_id"], edge["child_id"], edge["parent_role"]): edge
            for edge in pedigree["relationships"]
            if edge["kind"] == "biological" and edge["status"] == "supported"
        }
        self.assertEqual(edges.keys(), supported.keys())
        for (parent, child, role), edge in supported.items():
            with self.subTest(parent=parent, child=child):
                citations = edges[parent, child, role]
                citations_for_edge = {
                    source for source, page in citations if labels[parent] in page and labels[child] in page
                }
                self.assertLessEqual({sources_by_id[source] for source in edge["sources"]}, citations_for_edge)

    def test_exporter_verifies_checked_in_gedcom(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/export_wallachian_gedcom.py"), "--check"],
            cwd=ROOT, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
