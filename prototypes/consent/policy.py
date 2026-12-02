"""Executable WP-03 design for local use of synthetic sample metadata."""

from dataclasses import dataclass
from typing import Mapping


LOCAL_PURPOSES = frozenset({"read_raw", "normalize", "local_matching", "reconstruction"})


@dataclass(frozen=True)
class Input:
    workspace: str
    sample: str
    consent_revision: int


@dataclass(frozen=True)
class Grant:
    revision: int
    purposes: frozenset[str]
    starts_at: int
    expires_at: int | None = None
    revoked: bool = False
    requires_review: bool = False


def permits_local_use(
    *,
    actor: str,
    workspace: str,
    purpose: str,
    inputs: tuple[Input, ...],
    memberships: Mapping[tuple[str, str], frozenset[str]],
    grants: Mapping[tuple[str, str, str], Grant],
    now: int,
) -> bool:
    """Evaluate complete, server-resolved lineage against current policy at a checkpoint.

    Memberships map (workspace, actor) to active role capabilities. Grants map
    (workspace, sample, actor) to a single current consent decision. Times are
    UTC epoch seconds. The caller supplies trusted policy state and clock.
    """
    if not inputs or purpose not in LOCAL_PURPOSES:
        return False
    if purpose not in memberships.get((workspace, actor), frozenset()):
        return False

    for source in inputs:
        if source.workspace != workspace:
            return False
        grant = grants.get((workspace, source.sample, actor))
        if grant is None or grant.revoked or grant.requires_review:
            return False
        if grant.revision != source.consent_revision or purpose not in grant.purposes:
            return False
        if now < grant.starts_at or (grant.expires_at is not None and now >= grant.expires_at):
            return False
    return True
