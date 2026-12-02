"""Provisional scalar semantics for the synthetic WP-04 design fixture."""

from dataclasses import dataclass
from hashlib import sha256
import json
import math


@dataclass(frozen=True, order=True)
class Marker:
    chromosome: int
    position1: int
    ref: str
    alt: str

    def __post_init__(self):
        if type(self.chromosome) is not int or not 1 <= self.chromosome <= 22:
            raise ValueError("expected a numbered autosome")
        if type(self.position1) is not int or not 1 <= self.position1 <= 2**31 - 1:
            raise ValueError("invalid one-based SNP position")
        if self.ref not in ("A", "C", "G", "T") or self.alt not in ("A", "C", "G", "T"):
            raise ValueError("expected a biallelic SNP")
        if self.ref == self.alt:
            raise ValueError("REF and ALT must differ")

    def interval0(self):
        return self.position1 - 1, self.position1


def catalog_hash(assembly, markers):
    """Hash an ordered catalog of eligible markers. The assembly qualifies every key."""
    if not isinstance(assembly, str) or not assembly.isascii() or not assembly.strip():
        raise ValueError("an ASCII assembly version is required")
    rows = []
    previous = None
    for marker in markers:
        site = marker.chromosome, marker.position1
        if previous is not None and site <= previous:
            raise ValueError("loci must be unique and strictly ordered")
        previous = site
        rows.append([*site, marker.ref, marker.alt])
    if not rows:
        raise ValueError("empty catalog")
    # Array order and compact ASCII JSON (no trailing newline) are normative here.
    payload = json.dumps(["dacia.marker-catalog.v0", assembly, rows], separators=(",", ":"))
    return sha256(payload.encode("ascii")).hexdigest()


def require_catalog(actual, expected):
    if (not isinstance(actual, str) or len(actual) != 64
            or any(c not in "0123456789abcdef" for c in actual) or actual != expected):
        raise ValueError("catalog mismatch")


MISSING_REASONS = {"unresolved", "not_assayed", "no_call", "conflict", "excluded"}


@dataclass(frozen=True)
class Call:
    """Two local slots. Unphased slots are ordered only to canonicalize storage."""

    alleles: tuple
    reason: str | None = None
    phase_set: str | None = None
    evidence: tuple = ((), ())

    @classmethod
    def unphased(cls, copies, reason=None):
        """Sort (allele, evidence IDs) together without assigning parental origin."""
        ordered = sorted(copies, key=lambda copy: (copy[0] is None, copy[0]))
        return cls(tuple(allele for allele, _ in ordered), reason,
                   evidence=tuple(ids for _, ids in ordered))

    def __post_init__(self):
        if type(self.alleles) is not tuple or len(self.alleles) != 2:
            raise ValueError("expected diploid autosomal slots")
        for allele in self.alleles:
            if allele is not None and (type(allele) is not int or allele not in (0, 1)):
                raise ValueError("invalid allele index")
        if type(self.evidence) is not tuple or len(self.evidence) != 2:
            raise ValueError("expected evidence lists for both local slots")
        for allele, ids in zip(self.alleles, self.evidence):
            if type(ids) is not tuple or any(not isinstance(i, str) or not i for i in ids):
                raise ValueError("invalid evidence IDs")
            if allele is None and ids:
                raise ValueError("an unknown slot cannot claim accepted copy evidence")
        known = [allele for allele in self.alleles if allele is not None]
        if not known:
            if self.reason not in MISSING_REASONS or self.phase_set is not None:
                raise ValueError("empty call needs a missing reason and no phase")
        elif self.reason is not None:
            raise ValueError("suppressed calls carry no accepted alleles")
        if self.phase_set is None:
            canonical = tuple(sorted(known) + [None] * (2 - len(known)))
            if self.alleles != canonical:
                raise ValueError("expected canonical unordered slots")
        elif not isinstance(self.phase_set, str) or not self.phase_set.strip():
            raise ValueError("invalid local phase set")


@dataclass(frozen=True)
class Scalar:
    diploid_code: int
    known_mask: int
    alt_mask: int
    reason: str | None
    phase_set: str | None
    evidence: tuple = ((), ())


def encode(call):
    known_mask = 0
    alt_mask = 0
    for slot, allele in enumerate(call.alleles):
        if allele is not None:
            known_mask |= 1 << slot
            alt_mask |= allele << slot
    code = alt_mask.bit_count() if known_mask == 3 else 3
    return Scalar(code, known_mask, alt_mask, call.reason, call.phase_set, call.evidence)


def decode(record):
    for field in (record.diploid_code, record.known_mask, record.alt_mask):
        if type(field) is not int or not 0 <= field <= 3:
            raise ValueError("invalid two-bit field")
    if record.alt_mask & ~record.known_mask:
        raise ValueError("unknown slot cannot carry ALT")
    alleles = tuple(
        (record.alt_mask >> slot) & 1 if record.known_mask & (1 << slot) else None
        for slot in range(2)
    )
    call = Call(alleles, record.reason, record.phase_set, record.evidence)
    if encode(call).diploid_code != record.diploid_code:
        raise ValueError("diploid code disagrees with copy masks")
    return call


def validate_gp(gp):
    """Check an optional raw diploid posterior in 0/0, 0/1, 1/1 order."""
    if gp is None:
        return
    if not isinstance(gp, (tuple, list)) or len(gp) != 3:
        raise ValueError("expected three genotype probabilities")
    for p in gp:
        if type(p) not in (float, int) or not 0 <= p <= 1 or not math.isfinite(p):
            raise ValueError("invalid genotype probability")
    if abs(math.fsum(gp) - 1) > 1e-6:
        raise ValueError("genotype probability sum outside tolerance")
