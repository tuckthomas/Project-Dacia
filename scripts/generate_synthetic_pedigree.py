"""Generate fictional labels and topology only; no genotype or actual family data."""
import json

def fixture():
    persons = [
        {"id": "synthetic-target", "label": "Fictional ancestor"},
        {"id": "synthetic-spouse", "label": "Fictional co-parent"},
    ]
    relationships = []
    for i in range(1, 12):
        child = f"synthetic-child-{i:02}"
        persons.append({"id": child, "label": f"Fictional child {i}"})
        for parent in ("synthetic-target", "synthetic-spouse"):
            relationships.append({"parent_id": parent, "child_id": child, "kind": "biological"})
    return {"synthetic": True, "schema": "draft-fixture-1", "persons": persons, "relationships": relationships}

if __name__ == "__main__":
    print(json.dumps(fixture(), indent=2))
