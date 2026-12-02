"""Exact single-locus Mendelian feasibility on a tree of nuclear families."""

from collections import defaultdict
from functools import lru_cache

DOSAGES = (0, 1, 2)
BITS = (1, 2, 4)
ANY = 7
TRANSMISSIBLE = ((0,), (0, 1), (1,))
CHILD_MASK = tuple(
    tuple(
        sum(1 << c for c in {x + y for x in TRANSMISSIBLE[a] for y in TRANSMISSIBLE[b]})
        for b in DOSAGES
    )
    for a in DOSAGES
)
LOCAL_MASK = bytes([1, 2, 4, *([0] * 6), 7, *([0] * 246)])


@lru_cache(maxsize=None)
def family_message(receiver, father_mask, mother_mask, child_masks):
    """Feasible receiver dosages after satisfying all independently attached subtrees."""
    result = 0
    for a in DOSAGES:
        if not father_mask & BITS[a]:
            continue
        for b in DOSAGES:
            if not mother_mask & BITS[b]:
                continue
            transmission = CHILD_MASK[a][b]
            if all(transmission & allowed for allowed in child_masks):
                if receiver == "child":
                    result |= transmission
                else:
                    result |= BITS[a if receiver == "father" else b]
    return result


class PedigreeConstraints:
    def __init__(self, doc, target):
        ids = {p["id"] for p in doc["persons"]}
        pairs = defaultdict(dict)
        for edge in doc["relationships"]:
            if edge["kind"] != "biological" or edge["status"] != "supported":
                raise ValueError("this study requires an explicit supported graph")
            child, parent = edge["child_id"], edge["parent_id"]
            role = edge["parent_role"]
            if role in pairs[child] or child not in ids or parent not in ids:
                raise ValueError("duplicate role or unknown participant")
            pairs[child][role] = parent
        families = defaultdict(list)
        for child, pair in pairs.items():
            families[pair["father"], pair["mother"]].append(child)
        graph = defaultdict(list)
        self.members = {}
        for n, ((father, mother), children) in enumerate(families.items()):
            family = f"family:{n}"
            self.members[family] = (father, mother, children)
            for person in [father, mother, *children]:
                graph[person].append(family)
                graph[family].append(person)
        order = [target]
        parent = {target: None}
        for node in order:
            for nxt in graph[node]:
                if nxt == parent[node]:
                    continue
                if nxt in parent:
                    raise ValueError("pedigree factor graph has a loop")
                parent[nxt] = node
                order.append(nxt)
        if set(order) != ids | self.members.keys():
            raise ValueError("disconnected family network")
        self.order = order[::-1]
        self.parent = parent
        self.graph = graph
        self.target = target

    def feasible(self, observations, length):
        if self.target in observations:
            raise ValueError("target was observed")
        messages = {}
        unconstrained = bytes([ANY]) * length
        for node in self.order:
            receiving = self.parent[node]
            if node not in self.members:
                values = observations.get(node)
                local = (
                    values.translate(LOCAL_MASK)
                    if values is not None
                    else unconstrained
                )
                if len(local) != length or 0 in local:
                    raise ValueError("unknown genotype encoding or wrong marker count")
                for branch in self.graph[node]:
                    if branch != receiving:
                        local = bytes(
                            x & y for x, y in zip(local, messages[branch], strict=True)
                        )
                messages[node] = local
                continue
            father, mother, children = self.members[node]
            role = (
                "father"
                if receiving == father
                else "mother"
                if receiving == mother
                else "child"
            )
            incoming = [
                unconstrained if receiving == p else messages[p]
                for p in (father, mother)
            ]
            incoming.extend(messages[p] for p in children if receiving != p)
            messages[node] = bytes(
                family_message(
                    role, values[0], values[1], tuple(sorted(set(values[2:])))
                )
                for values in zip(*incoming, strict=True)
            )
        if 0 in messages[self.target]:
            raise ValueError("empty feasible genotype set under the zero-error model")
        return messages[self.target]
