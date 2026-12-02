-- Remove only this isolated prototype; PostgreSQL rejects external dependencies.
BEGIN;
SET LOCAL search_path = pedigree_draft, pg_catalog;
DROP VIEW pedigree_draft.selected_parents;
DROP TABLE pedigree_draft.relationships, pedigree_draft.person_events, pedigree_draft.snapshot_persons,
           pedigree_draft.pedigree_snapshots, pedigree_draft.external_person_ids, pedigree_draft.citations,
           pedigree_draft.sources, pedigree_draft.person_versions, pedigree_draft.persons,
           pedigree_draft.workspace_members, pedigree_draft.workspaces;
DROP FUNCTION pedigree_draft.deny_rewrite(), pedigree_draft.validate_snapshot(), pedigree_draft.require_open_snapshot();
DROP SCHEMA pedigree_draft;
COMMIT;
