import unittest
from dataclasses import replace

from policy import Grant, Input, LOCAL_PURPOSES, permits_local_use


class ConsentDecisions(unittest.TestCase):
    def setUp(self):
        self.actor = "actor-a"
        self.workspace = "workspace-a"
        self.purpose = "reconstruction"
        self.inputs = (Input(self.workspace, "sample-1", 1), Input(self.workspace, "sample-2", 1))
        self.memberships = {(self.workspace, self.actor): LOCAL_PURPOSES}
        self.grant = Grant(
            revision=1, purposes=frozenset({self.purpose}), starts_at=10, expires_at=20
        )
        self.grants = {
            (self.workspace, source.sample, self.actor): self.grant
            for source in self.inputs
        }

    def decide(self, **overrides):
        arguments = {
            "actor": self.actor,
            "workspace": self.workspace,
            "purpose": self.purpose,
            "inputs": self.inputs,
            "memberships": self.memberships,
            "grants": self.grants,
            "now": 15,
            **overrides,
        }
        return permits_local_use(**arguments)

    def test_all_contributors_consent_at_the_inclusive_start(self):
        self.assertTrue(self.decide(now=10))

    def test_expiry_is_exclusive_and_future_consent_denies(self):
        self.assertFalse(self.decide(now=9))
        self.assertFalse(self.decide(now=20))

    def test_membership_must_be_current_in_resource_workspace(self):
        self.assertFalse(self.decide(memberships={}))
        self.assertFalse(self.decide(memberships={("workspace-b", self.actor): LOCAL_PURPOSES}))
        self.assertFalse(self.decide(memberships={(self.workspace, self.actor): frozenset()}))

    def test_other_actor_cannot_inherit_grants(self):
        memberships = {(self.workspace, "actor-b"): LOCAL_PURPOSES}
        self.assertFalse(self.decide(actor="actor-b", memberships=memberships))

    def test_mixed_workspace_lineage_denies_even_with_same_sample_identifier(self):
        foreign = replace(self.inputs[1], workspace="workspace-b")
        self.assertFalse(self.decide(inputs=(self.inputs[0], foreign)))

    def test_local_matching_and_raw_read_need_separate_sample_permission(self):
        for purpose in ("local_matching", "read_raw"):
            with self.subTest(purpose=purpose):
                self.assertFalse(self.decide(purpose=purpose))

    def test_unrecognized_or_nonlocal_operation_denies_even_with_explicit_grant(self):
        for purpose in ("upload", "collaboration", "export", "external_matching", "unknown"):
            with self.subTest(purpose=purpose):
                requested = frozenset({purpose})
                grants = {
                    key: replace(grant, purposes=requested) for key, grant in self.grants.items()
                }
                memberships = {(self.workspace, self.actor): requested}
                self.assertFalse(self.decide(purpose=purpose, grants=grants, memberships=memberships))

    def test_empty_lineage_missing_grant_and_unresolved_restrictions_deny(self):
        self.assertFalse(self.decide(inputs=()))
        key = (self.workspace, self.inputs[1].sample, self.actor)
        self.grants[key] = replace(self.grant, requires_review=True)
        self.assertFalse(self.decide())
        del self.grants[key]
        self.assertFalse(self.decide())

    def test_revocation_between_lease_and_publish_denies_old_run_after_regrant(self):
        self.assertTrue(self.decide())
        key = (self.workspace, self.inputs[1].sample, self.actor)
        self.grants[key] = replace(self.grant, revoked=True, revision=2)
        self.assertFalse(self.decide())
        self.grants[key] = replace(self.grant, revision=3)
        self.assertFalse(self.decide())
        current_inputs = (self.inputs[0], replace(self.inputs[1], consent_revision=3))
        self.assertTrue(self.decide(inputs=current_inputs))


if __name__ == "__main__":
    unittest.main()
