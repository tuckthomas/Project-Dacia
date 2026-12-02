"""Check the source-attributed Wallachian fixture and simulated DNA exports."""

import json
import unittest
from collections import defaultdict
from graphlib import TopologicalSorter
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures/synthetic/wallachia"
PEDIGREE = FIXTURE / "pedigree.json"
TARGET = "synthetic-vlad-iii"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def supported_parentage(pedigree):
    parents = defaultdict(set)
    children = defaultdict(set)
    for edge in pedigree["relationships"]:
        if edge["kind"] == "biological" and edge["status"] == "supported":
            parent, child = edge["parent_id"], edge["child_id"]
            parents[child].add(parent)
            children[parent].add(child)
    return parents, children


def reaches(graph, person):
    pending = list(graph.get(person, ()))
    seen = set()
    while pending:
        related = pending.pop()
        if related not in seen:
            seen.add(related)
            pending.extend(graph.get(related, ()))
    return seen


def depth(graph, person):
    return max((1 + depth(graph, related) for related in graph.get(person, ())), default=0)


class WallachianPedigreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pedigree = read_json(PEDIGREE)
        cls.people = {person["id"]: person for person in cls.pedigree["persons"]}
        cls.parents, cls.children = supported_parentage(cls.pedigree)

    def test_graph_has_unique_people_and_acyclic_parentage(self):
        self.assertIs(self.pedigree["synthetic"], True)
        self.assertEqual(self.pedigree["target_id"], TARGET)
        self.assertIn(TARGET, self.people)
        self.assertEqual(len(self.people), len(self.pedigree["persons"]))
        for person_id, person in self.people.items():
            self.assertTrue(person_id.startswith("synthetic-"), person_id)
            self.assertTrue(person["label"].strip(), person_id)

        graph = TopologicalSorter()
        pairs = set()
        supported_roles = set()
        for person in self.people:
            graph.add(person)
        for edge in self.pedigree["relationships"]:
            parent, child = edge["parent_id"], edge["child_id"]
            self.assertIn(parent, self.people)
            self.assertIn(child, self.people)
            self.assertNotEqual(parent, child)
            self.assertEqual(edge["kind"], "biological")
            self.assertIn(edge["parent_role"], {"father", "mother"})
            self.assertNotIn((parent, child), pairs)
            pairs.add((parent, child))
            if edge["status"] == "supported":
                role = (child, edge["parent_role"])
                self.assertNotIn(role, supported_roles)
                supported_roles.add(role)
            graph.add(child, parent)
        self.assertEqual(set(graph.static_order()), self.people.keys())
        for person, parents in self.parents.items():
            self.assertLessEqual(len(parents), 2, person)

    def test_historical_relationships_resolve_to_source_entries(self):
        sources = {entry["id"]: entry for entry in self.pedigree["sources"]}
        self.assertEqual(len(sources), len(self.pedigree["sources"]))
        for source_id, entry in sources.items():
            with self.subTest(source_id=source_id):
                self.assertTrue(source_id.strip())
                self.assertTrue(entry["title"].strip())
                self.assertTrue(entry["locator"].strip())
                url = urlsplit(entry["url"])
                self.assertEqual(url.scheme, "https")
                self.assertTrue(url.netloc)

        for edge in self.pedigree["relationships"]:
            with self.subTest(edge=(edge["parent_id"], edge["child_id"])):
                self.assertIn(edge["status"], {"supported", "uncertain", "fictional"})
                self.assertTrue(edge["evidence"].strip())
                if edge["status"] in {"supported", "uncertain"}:
                    self.assertTrue(edge["sources"], "Historical relationship lacks a source")
                self.assertEqual(len(set(edge["sources"])), len(edge["sources"]))
                self.assertLessEqual(set(edge["sources"]), sources.keys())

    def test_human_readable_claim_register_agrees_with_pedigree(self):
        register = (FIXTURE / "SOURCES.md").read_text(encoding="utf-8")
        rows = {}
        for line in register.splitlines():
            if line.startswith("| ") and " → " in line and not line.startswith("| Parent "):
                _, claim, status, evidence, _ = line.split("|")
                self.assertNotIn(claim.strip(), rows)
                rows[claim.strip()] = (status.strip(), evidence.strip())
        self.assertEqual(len(rows), len(self.pedigree["relationships"]))
        for edge in self.pedigree["relationships"]:
            parent = self.people[edge["parent_id"]]["label"]
            child = self.people[edge["child_id"]]["label"]
            with self.subTest(parent=parent, child=child):
                status, evidence = rows[f"{parent} → {child}"]
                self.assertEqual(status, edge["status"])
                self.assertTrue(evidence.startswith(edge["evidence"]))
                for source in edge["sources"]:
                    self.assertIn(f"[{source}](https://", evidence)

    def test_supported_ancestors_descendants_and_collateral_branches(self):
        self.assertGreaterEqual(depth(self.parents, TARGET), 2)
        self.assertGreaterEqual(depth(self.children, TARGET), 2)

        ancestors = reaches(self.parents, TARGET)
        descendants = reaches(self.children, TARGET)
        siblings = set().union(*(self.children[parent] for parent in self.parents[TARGET])) - {TARGET}
        self.assertTrue(siblings)
        self.assertTrue(any(depth(self.children, sibling) >= 2 for sibling in siblings))

        sibling_lines = set().union(*(reaches(self.children, sibling) for sibling in siblings))
        direct_line = ancestors | descendants | siblings | sibling_lines | {TARGET}
        cousin_branch = set().union(*(reaches(self.children, ancestor) for ancestor in ancestors)) - direct_line
        self.assertTrue(cousin_branch)
        self.assertTrue(any(depth(self.children, cousin) >= 2 for cousin in cousin_branch))

        for chain in (
            ("basarab-i", "nicolae-alexandru", "radu-i", "mircea-cel-batran", "vlad-ii-dracul", "vlad-iii"),
            ("vlad-iii", "mihnea-cel-rau", "mircea-iii", "alexandru-ii-mircea", "mihnea-turcitul"),
            ("vlad-ii-dracul", "vlad-calugarul", "radu-cel-mare", "radu-de-la-afumati"),
            ("vlad-ii-dracul", "radu-cel-frumos", "maria-voichita", "bogdan-iii"),
            ("radu-i", "dan-i", "dan-ii", "basarab-ii", "basarab-cel-tanar", "danciu-pretender"),
        ):
            for parent, child in zip(chain, chain[1:]):
                with self.subTest(parent=parent, child=child):
                    self.assertIn(f"synthetic-{child}", self.children[f"synthetic-{parent}"])

    def test_disputed_vladislav_ii_relationships_are_excluded_from_supported_graph(self):
        subject = "synthetic-vladislav-ii"
        alternatives = [edge for edge in self.pedigree["relationships"] if edge["child_id"] == subject]
        self.assertCountEqual(
            [(edge["parent_id"], edge["status"]) for edge in alternatives],
            [("synthetic-dan-ii", "uncertain"), ("synthetic-danciu-elder", "uncertain")],
        )
        first, second = alternatives
        self.assertTrue(first["alternative_group"])
        self.assertEqual(first["alternative_group"], second["alternative_group"])
        self.assertFalse(self.parents.get(subject))


if __name__ == "__main__":
    unittest.main()
