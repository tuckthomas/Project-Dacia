"""Generate the deterministic, fictional pedigree used by the development API."""
import json


def fixture():
    persons = []
    relationships = []

    def person(key, name, parents=()):
        identifier = f"synthetic-{key}"
        persons.append({"id": identifier, "label": name})
        for parent in parents:
            relationships.append({
                "parent_id": f"synthetic-{parent}",
                "child_id": identifier,
                "kind": "biological",
            })

    founders = ("founder-01", "founder-02")
    person(founders[0], "Aster Vale")
    person(founders[1], "Cedar Vale")
    person("target", "Laurel Vale", founders)
    person("spouse", "Alder Reed")
    for index, name in enumerate(("Briar", "Sorrel"), 1):
        sibling = f"collateral-{index:02}"
        person(sibling, f"{name} Vale", founders)
        person(f"cousin-{index:02}", ("Fern Vale", "Elm Vale")[index - 1], [sibling])

    children = ("Hazel", "Ash", "Iris", "Rowan", "Olive", "Linden",
                "Juniper", "Lark", "Willow", "Maple", "Hollis")
    for index, name in enumerate(children, 1):
        person(f"child-{index:02}", f"{name} Reed", ["target", "spouse"])
    for index, (branch, name) in enumerate(
        [(1, "Wren"), (4, "Flint"), (4, "Rue"), (5, "Sage"), (7, "Ivy")], 1
    ):
        person(f"grandchild-{index:02}", f"{name} Reed", [f"child-{branch:02}"])

    return {"synthetic": True, "schema": "draft-fixture-1",
            "persons": persons, "relationships": relationships}


if __name__ == "__main__":
    print(json.dumps(fixture(), indent=2))
