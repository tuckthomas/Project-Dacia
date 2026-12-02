"""Independent deterministic, single-locus checker for a masked diploid parent."""

from collections import Counter
from dataclasses import dataclass
from itertools import product


GENOTYPES = ((0, 0), (0, 1), (1, 1))


@dataclass(frozen=True)
class Observation:
    """ALT dosage of the child and other parent, with None for a missing call."""

    child: int | None
    other_parent: int | None = None


@dataclass(frozen=True)
class Evidence:
    state: str
    candidates: tuple[int, ...]
    copies: tuple[int, ...]


def check_dosage(dosage):
    if dosage is not None and (type(dosage) is not int or not 0 <= dosage <= 2):
        raise ValueError("A call must be ALT dosage 0, 1, or 2, or None.")


def possible_child_dosages(masked_genotype, other_parent):
    other_alleles = (0, 1) if other_parent is None else GENOTYPES[other_parent]
    return {sum(transmitted) for transmitted in product(masked_genotype, other_alleles)}


def infer_locus(observations):
    """Intersect feasible states. Copies are a multiset guaranteed in all of them."""
    candidates = list(GENOTYPES)
    for observation in observations:
        check_dosage(observation.child)
        check_dosage(observation.other_parent)
        if observation.child is not None:
            candidates = [genotype for genotype in candidates if observation.child in
                          possible_child_dosages(genotype, observation.other_parent)]

    if not candidates:
        return Evidence("conflict", (), ())

    guaranteed = Counter(candidates[0])
    for genotype in candidates[1:]:
        guaranteed &= Counter(genotype)
    copies = tuple(sorted(guaranteed.elements()))
    state = ("unresolved", "partial", "diploid")[len(copies)]
    return Evidence(state, tuple(sum(genotype) for genotype in candidates), copies)


def fraction(numerator, denominator):
    return {
        "numerator": numerator,
        "denominator": denominator,
        "value": numerator / denominator if denominator else None,
    }


def summarize(markers, evidence, truth=None):
    """Score the distinct eligible sites, with truth excluded from coverage."""
    marker_set = set(markers)
    if len(marker_set) != len(markers) or set(evidence) != marker_set:
        raise ValueError("Every eligible marker must have exactly one evidence row.")
    if truth is not None and set(truth) != marker_set:
        raise ValueError("Truth must explicitly cover the same marker list.")

    loci = len(markers)
    states = dict.fromkeys(("diploid", "partial", "unresolved", "conflict"), 0)
    copies = 0
    for row in evidence.values():
        states[row.state] += 1
        copies += len(row.copies)
    summary = {
        "eligible_loci": loci,
        "states": states,
        "supported_copy_coverage": fraction(copies, 2 * loci),
        "diploid_completeness": fraction(states["diploid"], loci),
    }
    if truth is None:
        return summary

    scored_sites = full_called = full_correct = partial_called = partial_correct = excluded_truth = 0
    for marker in markers:
        target = truth[marker]
        check_dosage(target)
        if target is None:
            continue
        scored_sites += 1
        row = evidence[marker]
        excluded_truth += target not in row.candidates
        if row.state == "diploid":
            full_called += 1
            full_correct += target == row.candidates[0]
        if row.state == "partial":
            partial_called += 1
            partial_correct += row.copies[0] in GENOTYPES[target]
    summary.update({
        "truth_loci": scored_sites,
        "incompatible_truth": excluded_truth,
        "diploid_concordance": fraction(full_correct, full_called),
        "partial_compatibility": fraction(partial_correct, partial_called),
        "joint_correct_diploid": fraction(full_correct, scored_sites),
    })
    return summary
