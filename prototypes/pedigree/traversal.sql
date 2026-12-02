-- Supply -v profile_count=1000 (or 10000). The transaction rolls back.
BEGIN;
SET LOCAL search_path = pedigree_draft, pg_catalog;
SET LOCAL statement_timeout = '90s';
SET LOCAL jit = off;
CREATE FUNCTION pg_temp.sid(label text) RETURNS uuid IMMUTABLE LANGUAGE sql AS
$$ SELECT md5('fictional-traversal/' || label)::uuid $$;

-- A balanced one-known-parent tree exercises both directions and bound checks.
-- No random generator, arrays, sample reads, user traffic or physical disk IO.
INSERT INTO workspaces VALUES (pg_temp.sid('workspace'));
INSERT INTO sources VALUES (pg_temp.sid('workspace'), pg_temp.sid('source'), 'Generated tree');
INSERT INTO citations VALUES (pg_temp.sid('workspace'), pg_temp.sid('citation'), pg_temp.sid('source'), 'Generator');
INSERT INTO persons
    SELECT pg_temp.sid('workspace'), pg_temp.sid(i::text) FROM generate_series(1, :profile_count) AS i;
INSERT INTO person_versions (workspace_id, person_id, revision, display_name, living_status)
    SELECT workspace_id, person_id, 1, 'Fictional', 'unknown' FROM persons WHERE workspace_id = pg_temp.sid('workspace');
INSERT INTO pedigree_snapshots (workspace_id, snapshot_id, hypothesis_id, revision)
    VALUES (pg_temp.sid('workspace'), pg_temp.sid('snapshot'), pg_temp.sid('hypothesis'), 1);
\timing on
INSERT INTO snapshot_persons
    SELECT workspace_id, pg_temp.sid('snapshot'), person_id, 1 FROM persons WHERE workspace_id = pg_temp.sid('workspace');
INSERT INTO relationships (workspace_id, snapshot_id, relationship_id, parent_id, child_id, kind, status, citation_id)
    SELECT pg_temp.sid('workspace'), pg_temp.sid('snapshot'), pg_temp.sid('r' || i::text),
           pg_temp.sid((i / 2)::text), pg_temp.sid(i::text), 'biological', 'accepted', pg_temp.sid('citation')
      FROM generate_series(2, :profile_count) AS i;
UPDATE pedigree_snapshots SET sealed = true WHERE workspace_id = pg_temp.sid('workspace');
\timing off
ANALYZE relationships;
ANALYZE pedigree_snapshots;
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, TIMING OFF)
WITH RECURSIVE descendants(id, depth) AS (
    VALUES (pg_temp.sid('1'), 0)
    UNION ALL
    SELECT e.child_id, d.depth + 1 FROM descendants d JOIN selected_parents e ON e.parent_id = d.id
     WHERE e.workspace_id = pg_temp.sid('workspace') AND e.snapshot_id = pg_temp.sid('snapshot') AND d.depth < 4
)
SELECT id, depth FROM descendants;

EXPLAIN (ANALYZE, BUFFERS, COSTS OFF, TIMING OFF)
WITH RECURSIVE ancestors(id, depth) AS (
    VALUES (pg_temp.sid(:'profile_count'), 0)
    UNION ALL
    SELECT e.parent_id, a.depth + 1 FROM ancestors a JOIN selected_parents e ON e.child_id = a.id
     WHERE e.workspace_id = pg_temp.sid('workspace') AND e.snapshot_id = pg_temp.sid('snapshot') AND a.depth < 4
)
SELECT id, depth FROM ancestors;
ROLLBACK;
