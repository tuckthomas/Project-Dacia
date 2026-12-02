"""Regenerate or verify the public fictional Rhédey–Teck genealogy fixture."""

import argparse
import json
from pathlib import Path

from export_wallachian_gedcom import export
from generate_wallachian_dna import ASSEMBLY, FIXTURE as WALLACHIA, check_or_write, digest, generate


FIXTURE = WALLACHIA.parent / "transylvania"
SCENARIO_LABELS = {
    "children_only": "Three shared children",
    "add_coparent": "Three children and their father",
    "add_target_parents": "Three children, their father and both of Claudine’s parents",
}


def make_scenarios(pedigree, samples):
    labels = {p["id"]: p["label"] for p in pedigree["persons"]}
    parents = {p: {} for p in labels}
    for edge in pedigree["relationships"]:
        if edge["status"] != "supported" or edge["kind"] != "biological":
            continue
        role = edge["parent_role"]
        if role not in ("father", "mother") or role in parents[edge["child_id"]]:
            raise ValueError("ambiguous supported parent role")
        parents[edge["child_id"]][role] = edge["parent_id"]
    target = pedigree["target_id"]
    children = sorted(p for p, known in parents.items() if known.get("mother") == target)
    coparents = {parents[p].get("father") for p in children}
    if len(children) != 3 or len(coparents) != 1 or None in coparents:
        raise ValueError("study requires three children with one supported co-parent")
    if set(parents[target]) != {"father", "mother"}:
        raise ValueError("study requires both target parents")
    coparent = coparents.pop()

    def observation(person, vendor):
        file = samples[person]["files"][vendor]
        return {"id": person, "label": labels[person], "vendor": vendor,
                "path": file["path"], "sha256": file["sha256"]}

    baseline = [observation(child, "ancestry" if i % 2 == 0 else "myheritage")
                for i, child in enumerate(children)]
    with_coparent = [*baseline, observation(coparent, "myheritage")]
    full = [*with_coparent, observation(parents[target]["father"], "ancestry"),
            observation(parents[target]["mother"], "myheritage")]
    scenarios = [{"id": sid, "label": SCENARIO_LABELS[sid], "observed": obs}
                 for sid, obs in zip(SCENARIO_LABELS, (baseline, with_coparent, full), strict=True)]
    roles = {"children": children, "coparent": coparent,
             "target_father": parents[target]["father"], "target_mother": parents[target]["mother"]}
    return scenarios, roles


def outputs_for(pedigree_data, marker_data):
    pedigree = json.loads(pedigree_data)
    if pedigree["target_id"] != "synthetic-claudine-rhedey":
        raise ValueError("unexpected target")
    outputs = generate(pedigree_data, marker_data)
    manifest = json.loads(outputs.pop("manifest.json"))
    names = {p["id"]: p["label"] for p in pedigree["persons"]}
    samples = {s["person_id"]: {"person_id": s["person_id"], "label": names[s["person_id"]], "files": s["files"]}
               for s in manifest["samples"]}
    scenarios, roles = make_scenarios(pedigree, samples)
    manifest.pop("observed_cohort")
    manifest.update({
        "example_id": "transylvanian-rhedey", "assembly": ASSEMBLY,
        "target": {"id": pedigree["target_id"], "label": names[pedigree["target_id"]]},
        "samples": list(samples.values()), "scenarios": scenarios, "roles": roles,
    })
    manifest["simulation"]["generator"] = "scripts/generate_transylvanian_dna.py"
    manifest["simulation"]["shared_model"] = "scripts/generate_wallachian_dna.py"
    manifest["simulation"]["provenance"] = "All genotypes simulated. Historical records supply the pedigree only."
    outputs["markers.tsv"] = marker_data
    outputs["transylvania.ged"] = export(pedigree)
    outputs["manifest.json"] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pedigree", type=Path, default=FIXTURE / "pedigree.json")
    parser.add_argument("--catalog", type=Path, default=WALLACHIA / "markers.tsv")
    parser.add_argument("--output-dir", type=Path, default=FIXTURE)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    outputs = outputs_for(args.pedigree.read_bytes(), args.catalog.read_bytes())
    check_or_write(outputs, args.output_dir, args.check)
    count = sum(name.startswith("dna/") for name in outputs)
    print(f"{'Verified' if args.check else 'Generated'} {count} simulated reports, catalog, GEDCOM and manifest.")


if __name__ == "__main__":
    main()
