"""Write the source-supported historical genealogy as UTF-8 FamilySearch GEDCOM 7."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/synthetic/wallachia"


def export(pedigree):
    people = {p["id"]: p["label"] for p in pedigree["persons"]}
    individuals = {pid: f"@I{i}@" for i, pid in enumerate(people, 1)}
    sources = {s["id"]: s for s in pedigree["sources"]}
    references = {sid: f"@S{i}@" for i, sid in enumerate(sources, 1)}
    parents = defaultdict(list)
    for edge in pedigree["relationships"]:
        if edge["status"] == "supported" and edge["kind"] == "biological":
            parents[edge["child_id"]].append(edge)

    groups = defaultdict(list)
    for child, links in parents.items():
        pair = tuple(sorted((e["parent_role"], e["parent_id"]) for e in links))
        if len(dict(pair)) != len(pair):
            raise ValueError(f"Conflicting supported parent roles for {child}")
        groups[pair].append(child)
    relations = defaultdict(list)
    families = []
    role_tags = {"father": "HUSB", "mother": "WIFE"}
    for i, (pair, children) in enumerate(groups.items(), 1):
        family = f"@F{i}@"
        families.append(f"0 {family} FAM")
        for role, pid in pair:
            families.append(f"1 {role_tags[role]} {individuals[pid]}")
            relations[pid].append(f"1 FAMS {family}")
        for child in children:
            families.append(f"1 CHIL {individuals[child]}")
            relations[child].append(f"1 FAMC {family}")
            for link in parents[child]:
                citation = f"{people[link['parent_id']]} → {people[child]}: {link['evidence']}"
                for sid in link["sources"]:
                    families.extend((f"1 SOUR {references[sid]}", f"2 PAGE {citation}"))

    lines = ["0 HEAD", "1 GEDC", "2 VERS 7.0", "1 SOUR Project-Dacia",
             "1 NOTE Historical teaching pedigree. Includes only the source-supported relationships.",
             "2 CONT All accompanying DNA files are computer-generated examples."]
    for pid, label in people.items():
        lines.extend((f"0 {individuals[pid]} INDI", f"1 NAME {label}", f"1 EXID {pid}",
                      "2 TYPE https://github.com/tuckthomas/Project-Dacia"))
        lines.extend(relations[pid])
    lines.extend(families)
    for sid, source in sources.items():
        lines.extend((f"0 {references[sid]} SOUR", f"1 TITL {source['title']}",
                      f"1 NOTE {source['url']}"))
    lines.append("0 TRLR")
    return ("\n".join(lines) + "\n").encode("utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare with the checked-in export")
    args = parser.parse_args()
    output = FIXTURE / "wallachia.ged"
    expected = export(json.loads((FIXTURE / "pedigree.json").read_bytes()))
    if args.check:
        if not output.is_file() or output.read_bytes() != expected:
            raise SystemExit("wallachia.ged needs regeneration")
    else:
        output.write_bytes(expected)
