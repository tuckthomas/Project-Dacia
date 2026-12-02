"""Build the wholly fictional Popescu pedigree, masked-test cohorts and synthetic arrays."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from export_wallachian_gedcom import export
from generate_wallachian_dna import (
    check_or_write,
    digest,
    read_markers,
    report,
    supported_pedigree,
    switch_probabilities,
)

SEED = 74001
REPLICATES = range(74002, 74010)
ASSEMBLY = "GRCh37/hg19"
VENDORS = ("ancestry", "myheritage")


def family():
    people = []
    links = []

    def person(code, label, year, father=None, mother=None):
        p = "synthetic-olt-" + code
        people.append({"id": p, "label": label, "birth_year": year})
        for role, parent in (("father", father), ("mother", mother)):
            if parent:
                links.append(
                    {
                        "parent_id": parent,
                        "child_id": p,
                        "kind": "biological",
                        "parent_role": role,
                        "status": "supported",
                        "sources": ["fictional-design"],
                        "evidence": "Explicit edge of the fictional simulation design.",
                    }
                )
        return p

    # Four generations around the target, plus her grandparents.
    a1 = person("stoica-grandfather", "Dumitru Stoica", 1883)
    a2 = person("stoica-grandmother", "Elena Stoica", 1886)
    b1 = person("dinu-grandfather", "Grigore Dinu", 1884)
    b2 = person("dinu-grandmother", "Ana Dinu", 1888)
    father = person("target-father", "Petre Stoica", 1907, a1, a2)
    mother = person("target-mother", "Maria Stoica", 1910, b1, b2)
    target = person("elena", "Elena Popescu", 1932, father, mother)
    sib1 = person("ilie", "Ilie Stoica", 1935, father, mother)
    sib2 = person("ana", "Ana Ionescu", 1938, father, mother)
    pf = person("ion-father", "Nicolae Popescu", 1905)
    pm = person("ion-mother", "Elena Popescu", 1908)
    spouse = person("ion", "Ion Popescu", 1930, pf, pm)
    opposite = person("marin", "Marin Popescu", 1934, pf, pm)

    # (child given name, sex, birth year, co-parent, grandchild given names).
    specs = [
        ("Maria", "F", 1952, "Andrei Ionescu", ["Ana", "Mihai", "Elena"]),
        ("Gheorghe", "M", 1953, "Ioana Popescu", ["Ion"]),
        ("Ion", "M", 1955, "Elena Popescu", ["Maria", "Andrei", "Ion", "Vasile"]),
        ("Ana", "F", 1957, "Mihai Dobre", ["Nicolae", "Elena"]),
        ("Nicolae", "M", 1959, "Ileana Popescu", ["Mihai", "Maria", "Ana"]),
        ("Elena", "F", 1960, "Radu Ionescu", ["Ioana"]),
        (
            "Vasile",
            "M",
            1962,
            "Ana Popescu",
            ["Elena", "Ion", "Oana", "Petre", "Maria"],
        ),
        ("Ileana", "F", 1964, "Petre Stan", ["Elena", "Irina"]),
        ("Petre", "M", 1967, "Cristina Popescu", ["Andrei"]),
        ("Ioana", "F", 1970, "Daniel Dobre", ["Ana", "Cristian", "Irina", "Radu"]),
        ("Costel", "M", 1973, None, []),
    ]
    children, coparents, grandchildren, greats, descendant_partners = [], [], [], [], []
    female_names = {"Ana", "Elena", "Maria", "Ioana", "Oana", "Irina"}
    for number, (name, sex, year, partner_name, descendants) in enumerate(specs, 1):
        code = f"b{number:02}"
        child = person(code, name + " Popescu", year, spouse, target)
        children.append(child)
        branch = []
        grandchildren.append(branch)
        if not partner_name:
            continue
        partner = person(
            code + "-partner", partner_name, year - 1 if sex == "F" else year + 1
        )
        coparents.append(partner)
        parents = (child, partner) if sex == "M" else (partner, child)
        surname = "Popescu" if sex == "M" else partner_name.split()[-1]
        for j, first in enumerate(descendants, 1):
            grand_year = year + 22 + 2 * (j - 1)
            grand = person(f"{code}-g{j}", first + " " + surname, grand_year, *parents)
            branch.append(grand)
            if j == 1 and number in (1, 3, 4, 5, 7, 8, 10):
                is_mother = first in female_names
                mate = person(
                    code + "-g1-partner",
                    "Mihai Stan" if is_mother else "Ana Dobre",
                    grand_year,
                )
                descendant_partners.append(mate)
                couple = (mate, grand) if is_mother else (grand, mate)
                for n, young in enumerate(
                    ("Maria", "Ion") if number % 2 else ("Elena",), 1
                ):
                    greats.append(
                        person(
                            f"{code}-gg{n}",
                            young + " " + ("Stan" if is_mother else surname),
                            grand_year + 22 + (n - 1) * 2,
                            *couple,
                        )
                    )

    collateral = []
    collateral_partners = []
    for prefix, individual, partner_name, is_father, year, names in (
        ("left", sib1, "Maria Stoica", True, 1937, ("Mihai", "Ana", "Petre")),
        ("right", sib2, "Nicolae Ionescu", False, 1936, ("Dumitru", "Elena")),
        ("other", opposite, "Ioana Popescu", True, 1936, ("Vasile", "Oana", "Ilie")),
    ):
        mate = person(prefix + "-partner", partner_name, year)
        collateral_partners.append(mate)
        surname = partner_name.split()[-1]
        pair = (individual, mate) if is_father else (mate, individual)
        for j, first in enumerate(names, 1):
            born = year + 22 + j * 2
            p = person(f"{prefix}-{j}", first + " " + surname, born, *pair)
            collateral.append(p)
            if (
                j == 1
            ):  # Each of the two target-side branches also reaches a grandniece/nephew.
                mate2 = person(prefix + "-next-partner", "Elena " + surname, born + 1)
                collateral_partners.append(mate2)
                collateral.append(
                    person(prefix + "-next", "Maria " + surname, born + 25, p, mate2)
                )

    sparse = [children[i] for i in (0, 3, 7)]
    novel = [
        p
        for i, n in ((1, 1), (2, 3), (4, 2), (5, 1), (6, 3), (8, 1), (9, 2))
        for p in grandchildren[i][:n]
    ]
    groups = [
        ("sparse_children", "Three children", sparse),
        ("grandchildren", "Add 13 grandchildren through seven untyped children", novel),
        (
            "extended_relatives",
            "Add remaining grandchildren, other parents and collateral descendants",
            [p for branch in grandchildren for p in branch] + coparents + collateral,
        ),
        (
            "rich_extended",
            "High participation across generations",
            children[:9]
            + greats
            + descendant_partners
            + [sib1, sib2, opposite]
            + collateral_partners,
        ),
        (
            "best_case",
            "Optimistic addition of Elena’s spouse and both parents",
            [spouse, father, mother],
        ),
    ]
    observed = []
    scenarios = []
    for sid, label, additions in groups:
        observed = list(dict.fromkeys([*observed, *additions]))
        scenarios.append({"id": sid, "label": label, "person_ids": list(observed)})
    assert (
        len(children) == 11 and sum(map(len, grandchildren)) == 26 and len(novel) == 13
    )
    assert all(target not in s["person_ids"] for s in scenarios)
    assert all(
        not set(s["person_ids"]) & {spouse, father, mother} for s in scenarios[:-1]
    )
    assert len({x["id"] for x in people}) == len(people)
    doc = {
        "schema": "dacia-fictional-olt-v1",
        "synthetic": True,
        "fictional_people": True,
        "target_id": target,
        "persons": people,
        "relationships": links,
        "sources": [
            {
                "id": "fictional-design",
                "title": "Project Dacia fictional family design",
                "url": "README.md",
            }
        ],
        "roles": {
            "target": target,
            "coparent": spouse,
            "target_father": father,
            "target_mother": mother,
            "children": children,
            "childless": children[-1],
            "target_siblings": [sib1, sib2],
            "grandchildren_by_child": dict(zip(children, grandchildren, strict=True)),
        },
        "scenarios": scenarios,
    }
    return doc


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def rng(seed, *labels):
    key = json.dumps(["dacia-olt-v1", seed, *labels], separators=(",", ":")).encode()
    return random.Random(int(hashlib.sha256(key).hexdigest(), 16))


def genomes(doc, markers, seed):
    _, parents, order = supported_pedigree(json_bytes(doc))
    frequencies = rng(seed, "frequencies")
    freq = [0.2 + 0.6 * frequencies.random() for _ in markers]
    switches = switch_probabilities(markers)
    copies = {}
    for child in order:
        if not parents[child]:
            haps = []
            for slot in (0, 1):
                g = rng(seed, "founder", child, slot)
                haps.append(bytes(g.random() < f for f in freq))
            copies[child] = haps
            continue
        if len(parents[child]) != 2:
            raise ValueError("expected two explicit parents per nonfounder")
        pair = []
        for p in parents[child]:
            g = rng(seed, "meiosis", p, child)
            h = 0
            inherited = bytearray()
            for i, prob in enumerate(switches):
                if prob is None:
                    h = int(g.random() < 0.5)
                elif g.random() < prob:
                    h = 1 - h
                inherited.append(copies[p][h][i])
            pair.append(inherited)
        copies[child] = pair
    return copies


def compress(data):
    target = io.BytesIO()
    with gzip.GzipFile(fileobj=target, mode="wb", mtime=0, filename="") as f:
        f.write(data)
    return target.getvalue()


def design():
    doc = family()
    catalog_data = (ROOT / "fixtures/synthetic/wallachia/markers.tsv").read_bytes()
    markers = read_markers(catalog_data)
    return doc, catalog_data, markers


def dated_gedcom(doc):
    """Add the fictional birth years to the shared GEDCOM family export."""
    years = {p["id"]: p["birth_year"] for p in doc["persons"]}
    output = []
    for line in export(doc).decode("utf-8").splitlines():
        if line.startswith("1 EXID "):
            output.extend(["1 BIRT", f"2 DATE {years[line[7:]]}"])
        if line.startswith("1 NOTE Historical teaching pedigree."):
            line = "1 NOTE Wholly fictional teaching pedigree. Every person and relationship is simulated."
        output.append(line)
    return ("\n".join(output) + "\n").encode("utf-8")


def build():
    doc, catalog_data, markers = design()
    alleles = genomes(doc, markers, SEED)
    outputs = {"pedigree.json": json_bytes(doc), "markers.tsv": catalog_data}
    names = {p["id"]: p for p in doc["persons"]}
    sample_files = {}
    for p in names:
        files = {}
        for vendor in VENDORS:
            data, meta = report(p, vendor, markers, alleles[p])
            filename = meta["path"] + ".gz"
            blob = compress(data)
            files[vendor] = {
                **meta,
                "path": filename,
                "sha256": digest(blob),
                "uncompressed_sha256": digest(data),
            }
            outputs[filename] = blob
        sample_files[p] = files
    scenarios = []
    assigned = {}
    for s in doc["scenarios"]:
        observations = []
        for p in s["person_ids"]:
            if p not in assigned:
                assigned[p] = VENDORS[len(assigned) % 2]
            vendor = assigned[p]
            f = sample_files[p][vendor]
            observations.append(
                {
                    "id": p,
                    "label": names[p]["label"],
                    "vendor": vendor,
                    "path": f["path"],
                    "sha256": f["sha256"],
                }
            )
        scenarios.append({"id": s["id"], "label": s["label"], "observed": observations})
    outputs["olt.ged"] = dated_gedcom(doc)
    outputs["manifest.json"] = json_bytes(
        {
            "schema_version": 1,
            "synthetic": True,
            "fictional_people": True,
            "seed": SEED,
            "assembly": ASSEMBLY,
            "target_id": doc["target_id"],
            "target": names[doc["target_id"]],
            "catalog": {
                "path": "markers.tsv",
                "sha256": digest(catalog_data),
                "marker_count": len(markers),
            },
            "pedigree_sha256": digest(outputs["pedigree.json"]),
            "primary_scenario": "rich_extended",
            "scenarios": scenarios,
            "roles": doc["roles"],
            "samples": [
                {"person_id": p, "label": names[p]["label"], "files": files}
                for p, files in sample_files.items()
            ],
            "simulation": {
                "founders": "Artificial per-locus ALT frequencies uniform on [0.2,0.8), no population LD.",
                "meioses": "Autosomal forward gene drop, Haldane switch probabilities, constant 1 cM/Mb.",
                "assays": "Fixed array-specific masks and no-call streams from the shared Dacia assay generator (mask seed 1476); no genotype error.",
                "replication_seeds": list(REPLICATES),
            },
        }
    )
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=HERE)
    args = parser.parse_args()
    files = build()
    check_or_write(files, args.output_dir, args.check)
    print(
        f"{'Verified' if args.check else 'Generated'} {sum(k.startswith('dna/') for k in files)} synthetic assay files and genealogy."
    )
