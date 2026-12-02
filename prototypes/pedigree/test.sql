-- Run after apply.sql with psql -X -v ON_ERROR_STOP=1 on a disposable DB.
BEGIN;
SET LOCAL search_path = pedigree_draft, pg_catalog;
CREATE FUNCTION pg_temp.sid(label text) RETURNS uuid IMMUTABLE LANGUAGE sql AS
$$ SELECT md5('fictional-pedigree-fixture/' || label)::uuid $$;
CREATE FUNCTION pg_temp.verify(ok boolean, label text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF ok IS DISTINCT FROM true THEN RAISE EXCEPTION 'Failed: %', label; END IF;
END
$$;
CREATE FUNCTION pg_temp.rejects(statement text, expected_state text, expected_message text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    caught_state text;
    caught_message text;
BEGIN
    BEGIN
        EXECUTE statement;
    EXCEPTION WHEN OTHERS THEN
        GET STACKED DIAGNOSTICS caught_state = RETURNED_SQLSTATE, caught_message = MESSAGE_TEXT;
    END;
    IF caught_state IS DISTINCT FROM expected_state OR
       (expected_message IS NOT NULL AND caught_message IS DISTINCT FROM expected_message) THEN
        RAISE EXCEPTION 'Expected % / %, got % / %', expected_state, expected_message, caught_state, caught_message;
    END IF;
END
$$;

CREATE ROLE dacia_draft_researcher NOLOGIN NOSUPERUSER NOBYPASSRLS;
GRANT USAGE ON SCHEMA pedigree_draft TO dacia_draft_researcher;
GRANT SELECT ON ALL TABLES IN SCHEMA pedigree_draft TO dacia_draft_researcher;
GRANT INSERT ON persons, pedigree_snapshots, snapshot_persons, relationships TO dacia_draft_researcher;
GRANT UPDATE (sealed) ON pedigree_snapshots TO dacia_draft_researcher;

INSERT INTO workspaces VALUES (pg_temp.sid('A')), (pg_temp.sid('B'));
INSERT INTO workspace_members VALUES (pg_temp.sid('A'), 'dacia_draft_researcher');
INSERT INTO sources SELECT workspace_id, pg_temp.sid('source'), 'Fictional register' FROM workspaces;
INSERT INTO citations
    SELECT workspace_id, pg_temp.sid('citation'), pg_temp.sid('source'), 'Synthetic entry 01' FROM workspaces;
INSERT INTO sources VALUES (pg_temp.sid('B'), pg_temp.sid('B-only-source'), 'Second fictional register');
SELECT pg_temp.rejects($q$INSERT INTO citations VALUES
    (pg_temp.sid('A'), pg_temp.sid('x'), pg_temp.sid('B-only-source'), 'Invalid workspace')$q$, '23503');

-- This predicate fixture includes a childless branch, a shared ancestor,
-- alternate parent claims and an adoptive relationship. All IDs are generated.
CREATE TEMP TABLE fixture_names (label text PRIMARY KEY) ON COMMIT DROP;
INSERT INTO fixture_names VALUES ('target'), ('co-parent'), ('grandchild-1'), ('grandchild-2'),
    ('grandchild-3'), ('shared-descendant'), ('alternative-parent'), ('adoptive-parent');
INSERT INTO fixture_names SELECT 'child-' || lpad(i::text, 2, '0') FROM generate_series(1, 11) AS i;
INSERT INTO persons SELECT pg_temp.sid('A'), pg_temp.sid(label) FROM fixture_names;
INSERT INTO persons VALUES (pg_temp.sid('B'), pg_temp.sid('unrelated'));
INSERT INTO person_versions (workspace_id, person_id, revision, display_name, living_status)
    SELECT pg_temp.sid('A'), pg_temp.sid(label), 1, 'Fictional ' || label, 'unknown' FROM fixture_names;
INSERT INTO person_versions (workspace_id, person_id, revision, display_name, living_status)
    VALUES (pg_temp.sid('B'), pg_temp.sid('unrelated'), 1, 'Fictional unrelated', 'unknown');
INSERT INTO external_person_ids
    SELECT pg_temp.sid('A'), pg_temp.sid('source'), '@I-' || label || '@', pg_temp.sid(label) FROM fixture_names;
SELECT pg_temp.rejects($q$INSERT INTO external_person_ids VALUES
    (pg_temp.sid('A'), pg_temp.sid('source'), '@I-target@', pg_temp.sid('co-parent'))$q$, '23505');

CREATE FUNCTION pg_temp.open_snapshot(tag text, hypothesis text, rev integer)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO pedigree_snapshots (workspace_id, snapshot_id, hypothesis_id, revision)
        VALUES (pg_temp.sid('A'), pg_temp.sid(tag), pg_temp.sid(hypothesis), rev);
    INSERT INTO snapshot_persons
        SELECT pg_temp.sid('A'), pg_temp.sid(tag), person_id, max(revision)
          FROM person_versions WHERE workspace_id = pg_temp.sid('A') GROUP BY person_id;
END
$$;
CREATE FUNCTION pg_temp.link(tag text, p text, c text, k text DEFAULT 'biological', s text DEFAULT 'accepted')
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO relationships (workspace_id, snapshot_id, relationship_id, parent_id, child_id, kind, status, citation_id)
        VALUES (pg_temp.sid('A'), pg_temp.sid(tag), pg_temp.sid(k || '/' || p || '/' || c),
                pg_temp.sid(p), pg_temp.sid(c), k, s, pg_temp.sid('citation'));
END
$$;
CREATE FUNCTION pg_temp.seal(tag text) RETURNS void LANGUAGE sql AS $$
    UPDATE pedigree_snapshots SET sealed = true WHERE workspace_id = pg_temp.sid('A') AND snapshot_id = pg_temp.sid(tag)
$$;

SELECT pg_temp.open_snapshot('s1', 'reported', 1);
SELECT pg_temp.link('s1', p, 'child-' || lpad(i::text, 2, '0'))
  FROM generate_series(1, 11) AS i CROSS JOIN unnest(ARRAY['target','co-parent']) AS p;
SELECT pg_temp.link('s1', 'child-04', 'grandchild-1');
SELECT pg_temp.link('s1', 'child-04', 'grandchild-2');
SELECT pg_temp.link('s1', 'child-06', 'grandchild-3');
SELECT pg_temp.link('s1', 'grandchild-1', 'shared-descendant');
SELECT pg_temp.link('s1', 'grandchild-3', 'shared-descendant');
SELECT pg_temp.link('s1', 'alternative-parent', 'child-01', 'biological', 'proposed');
SELECT pg_temp.link('s1', 'adoptive-parent', 'child-01', 'adoptive');
SELECT pg_temp.link('s1', 'shared-descendant', 'target', 'social');
SELECT pg_temp.rejects($q$SELECT pg_temp.link('s1','target','target')$q$, '23514');
SELECT pg_temp.rejects($q$SELECT pg_temp.link('s1','unrelated','target')$q$, '23503');
SELECT pg_temp.rejects($q$SELECT pg_temp.open_snapshot('premature','reported',2)$q$,
                       '23514', 'prior revision must be sealed');
INSERT INTO person_events VALUES (pg_temp.sid('A'), pg_temp.sid('s1'), pg_temp.sid('e'),
    pg_temp.sid('target'), 'birth', DATE '1800-01-01', DATE '1800-12-31', NULL, pg_temp.sid('citation'));
SELECT pg_temp.verify((SELECT count(*) = 0 FROM selected_parents WHERE workspace_id = pg_temp.sid('A')), 'drafts excluded');
SELECT pg_temp.seal('s1');
SELECT pg_temp.verify((SELECT count(*) = 27 FROM selected_parents WHERE snapshot_id = pg_temp.sid('s1') AND workspace_id = pg_temp.sid('A')), 'accepted biological claims only');
SELECT pg_temp.verify((SELECT count(*) = 11 FROM selected_parents WHERE parent_id = pg_temp.sid('target')),
                      'eleven children');
SELECT pg_temp.verify(EXISTS (SELECT FROM snapshot_persons WHERE person_id = pg_temp.sid('child-11')) AND
    NOT EXISTS (SELECT FROM selected_parents WHERE parent_id = pg_temp.sid('child-11')), 'childless branch retained');
WITH RECURSIVE paths(person_id, depth) AS (
    SELECT pg_temp.sid('target'), 0
    UNION ALL
    SELECT e.child_id, p.depth + 1 FROM paths p JOIN selected_parents e ON e.parent_id = p.person_id
     WHERE e.snapshot_id = pg_temp.sid('s1') AND p.depth < 3
)
SELECT pg_temp.verify(count(*) = 2, 'pedigree collapse preserves both paths')
  FROM paths WHERE person_id = pg_temp.sid('shared-descendant') AND depth = 3;
SELECT pg_temp.rejects($q$SELECT pg_temp.link('s1','alternative-parent','child-11')$q$,
                       '23514', 'an accessible open snapshot is required');
SELECT pg_temp.rejects($q$UPDATE pedigree_snapshots SET sealed = false WHERE snapshot_id = pg_temp.sid('s1')$q$,
                       '23514', 'snapshot history is immutable');
SELECT pg_temp.rejects($q$DELETE FROM relationships WHERE snapshot_id = pg_temp.sid('s1')$q$,
                       '23514', 'an accessible open snapshot is required');
SELECT pg_temp.rejects($q$UPDATE person_versions SET display_name = 'Mutated'$q$,
                       '23514', 'append a new version');

-- A correction keeps historical labels visible at the original revision.
INSERT INTO person_versions (workspace_id, person_id, revision, display_name, living_status) VALUES
    (pg_temp.sid('A'), pg_temp.sid('target'), 2, 'Fictional updated label', 'deceased');
SELECT pg_temp.open_snapshot('s2', 'reported', 2);
INSERT INTO relationships
    SELECT workspace_id, pg_temp.sid('s2'), relationship_id, parent_id, child_id, kind, status, confidence, citation_id
      FROM relationships WHERE snapshot_id = pg_temp.sid('s1');
SELECT pg_temp.seal('s2');
SELECT pg_temp.verify((SELECT array_agg(sp.person_revision ORDER BY ps.revision) = ARRAY[1,2]
    FROM snapshot_persons sp JOIN pedigree_snapshots ps USING (workspace_id, snapshot_id)
    WHERE sp.person_id = pg_temp.sid('target') AND ps.hypothesis_id = pg_temp.sid('reported')), 'historic revision');
SELECT pg_temp.open_snapshot('other', 'alternative', 1);
SELECT pg_temp.link('other', 'alternative-parent', 'child-01');
SELECT pg_temp.seal('other');
SELECT pg_temp.verify((SELECT count(*) = 1 FROM selected_parents WHERE snapshot_id = pg_temp.sid('other')),
                      'alternative selected independently');

SELECT pg_temp.open_snapshot('cycle', 'cyclic', 1);
SELECT pg_temp.link('cycle', 'target', 'child-01');
SELECT pg_temp.link('cycle', 'child-01', 'grandchild-1');
SELECT pg_temp.link('cycle', 'grandchild-1', 'target');
SELECT pg_temp.rejects($q$SELECT pg_temp.seal('cycle')$q$, '23514', 'selected biological ancestry contains a cycle');
SELECT pg_temp.open_snapshot('three', 'overfull', 1);
SELECT pg_temp.link('three', p, 'child-01') FROM unnest(ARRAY['target','co-parent','alternative-parent']) AS p;
SELECT pg_temp.rejects($q$SELECT pg_temp.seal('three')$q$, '23514', 'more than two selected biological parents');
SELECT pg_temp.verify(NOT EXISTS (SELECT FROM selected_parents WHERE snapshot_id IN
    (pg_temp.sid('cycle'), pg_temp.sid('three'))), 'invalid drafts excluded');

-- Correct the invalid draft in place; the selected projection remains sealed history.
DELETE FROM relationships WHERE snapshot_id = pg_temp.sid('three') AND parent_id = pg_temp.sid('alternative-parent');
SELECT pg_temp.seal('three');
SELECT pg_temp.verify((SELECT count(*) = 2 FROM selected_parents WHERE snapshot_id = pg_temp.sid('three')),
                      'corrected draft publishes');
DELETE FROM relationships WHERE snapshot_id = pg_temp.sid('cycle');
DELETE FROM snapshot_persons WHERE snapshot_id = pg_temp.sid('cycle');
DELETE FROM pedigree_snapshots WHERE snapshot_id = pg_temp.sid('cycle');
SELECT pg_temp.open_snapshot('clean-replacement', 'cyclic', 1);
SELECT pg_temp.seal('clean-replacement');
SELECT pg_temp.rejects($q$DELETE FROM pedigree_snapshots WHERE snapshot_id = pg_temp.sid('s2')$q$,
                       '23514', 'snapshot history is immutable');

-- A published graph in B deliberately aliases opaque IDs used in A. Even a
-- guessed snapshot and relationship ID must resolve within the caller's workspace.
INSERT INTO persons VALUES (pg_temp.sid('B'), pg_temp.sid('target'));
INSERT INTO person_versions (workspace_id, person_id, revision, display_name, living_status) VALUES
    (pg_temp.sid('B'), pg_temp.sid('target'), 1, 'Fictional B target', 'unknown');
INSERT INTO pedigree_snapshots (workspace_id, snapshot_id, hypothesis_id, revision)
    VALUES (pg_temp.sid('B'), pg_temp.sid('s1'), pg_temp.sid('reported'), 1);
INSERT INTO snapshot_persons
    SELECT workspace_id, pg_temp.sid('s1'), person_id, revision FROM person_versions WHERE workspace_id = pg_temp.sid('B');
INSERT INTO relationships (workspace_id, snapshot_id, relationship_id, parent_id, child_id, kind, status, citation_id)
    VALUES (pg_temp.sid('B'), pg_temp.sid('s1'), pg_temp.sid('biological/target/child-01'), pg_temp.sid('target'),
            pg_temp.sid('unrelated'), 'biological', 'accepted', pg_temp.sid('citation'));
UPDATE pedigree_snapshots SET sealed = true WHERE workspace_id = pg_temp.sid('B') AND snapshot_id = pg_temp.sid('s1');
SELECT pg_temp.verify(EXISTS (SELECT FROM selected_parents WHERE workspace_id = pg_temp.sid('B')), 'foreign control exists');

-- Probe as a restricted principal. An owner bypasses RLS, as PostgreSQL specifies.
SET LOCAL ROLE dacia_draft_researcher;
SELECT pg_temp.verify((SELECT count(*) = 1 FROM workspaces), 'workspace listing filtered');
SELECT pg_temp.verify(NOT EXISTS (SELECT FROM person_versions WHERE person_id = pg_temp.sid('unrelated')),
                      'guessed foreign person hidden');
SELECT pg_temp.verify(NOT EXISTS (SELECT FROM selected_parents WHERE workspace_id = pg_temp.sid('B')),
                      'view respects invoker visibility');
SELECT pg_temp.verify(NOT EXISTS (SELECT FROM relationships WHERE child_id = pg_temp.sid('unrelated')),
                      'guessed foreign relationship hidden');
SELECT pg_temp.verify(EXISTS (SELECT FROM selected_parents WHERE snapshot_id = pg_temp.sid('s1')),
                      'permitted projection available');
INSERT INTO persons VALUES (pg_temp.sid('A'), pg_temp.sid('local-write'));
SELECT pg_temp.open_snapshot('auth-write', 'researcher', 1);
SELECT pg_temp.link('auth-write', 'target', 'child-02');
SELECT pg_temp.seal('auth-write');
SELECT pg_temp.verify((SELECT count(*) = 1 FROM selected_parents WHERE snapshot_id = pg_temp.sid('auth-write')),
                      'trusted workspace writer can publish a sourced hypothesis');
SELECT pg_temp.rejects($q$INSERT INTO persons VALUES (pg_temp.sid('B'), pg_temp.sid('foreign-write'))$q$, '42501');
SELECT pg_temp.rejects($q$INSERT INTO workspace_members VALUES (pg_temp.sid('B'), current_user)$q$, '42501');
RESET ROLE;
ROLLBACK;
