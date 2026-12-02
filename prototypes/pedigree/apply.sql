-- PRO-7 / WP-02. Install in a disposable PostgreSQL database.
BEGIN;
CREATE SCHEMA pedigree_draft;
SET LOCAL search_path = pedigree_draft, pg_catalog;

CREATE TABLE workspaces (
    workspace_id uuid PRIMARY KEY
);

-- The schema owner provisions these grants independently of research writes.
CREATE TABLE workspace_members (
    workspace_id uuid NOT NULL REFERENCES workspaces,
    principal name NOT NULL,
    PRIMARY KEY (workspace_id, principal)
);

CREATE TABLE persons (
    workspace_id uuid NOT NULL REFERENCES workspaces,
    person_id uuid NOT NULL,
    PRIMARY KEY (workspace_id, person_id)
);

-- Researchers can version a profile without changing a worker's opaque ID.
CREATE TABLE person_versions (
    workspace_id uuid NOT NULL,
    person_id uuid NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    previous_revision integer GENERATED ALWAYS AS (NULLIF(revision - 1, 0)) STORED,
    display_name text NOT NULL CHECK (length(trim(display_name)) > 0),
    living_status text NOT NULL CHECK (living_status IN ('living', 'deceased', 'unknown')),
    recorded_at timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (workspace_id, person_id, revision),
    FOREIGN KEY (workspace_id, person_id) REFERENCES persons,
    FOREIGN KEY (workspace_id, person_id, previous_revision) REFERENCES person_versions
);

CREATE TABLE sources (
    workspace_id uuid NOT NULL REFERENCES workspaces,
    source_id uuid NOT NULL,
    title text NOT NULL CHECK (length(trim(title)) > 0),
    PRIMARY KEY (workspace_id, source_id)
);

CREATE TABLE citations (
    workspace_id uuid NOT NULL,
    citation_id uuid NOT NULL,
    source_id uuid NOT NULL,
    locator text NOT NULL CHECK (length(trim(locator)) > 0),
    PRIMARY KEY (workspace_id, citation_id),
    FOREIGN KEY (workspace_id, source_id) REFERENCES sources
);

-- External IDs are scoped to a source document. Reuse requires explicit review.
CREATE TABLE external_person_ids (
    workspace_id uuid NOT NULL,
    source_id uuid NOT NULL,
    external_id text NOT NULL CHECK (length(trim(external_id)) > 0),
    person_id uuid NOT NULL,
    PRIMARY KEY (workspace_id, source_id, external_id),
    FOREIGN KEY (workspace_id, source_id) REFERENCES sources,
    FOREIGN KEY (workspace_id, person_id) REFERENCES persons
);

CREATE TABLE pedigree_snapshots (
    workspace_id uuid NOT NULL REFERENCES workspaces,
    snapshot_id uuid NOT NULL,
    hypothesis_id uuid NOT NULL,
    revision integer NOT NULL CHECK (revision > 0),
    previous_revision integer GENERATED ALWAYS AS (NULLIF(revision - 1, 0)) STORED,
    sealed boolean NOT NULL DEFAULT false,
    recorded_at timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (workspace_id, snapshot_id),
    UNIQUE (workspace_id, hypothesis_id, revision),
    FOREIGN KEY (workspace_id, hypothesis_id, previous_revision)
        REFERENCES pedigree_snapshots (workspace_id, hypothesis_id, revision)
);

CREATE TABLE snapshot_persons (
    workspace_id uuid NOT NULL,
    snapshot_id uuid NOT NULL,
    person_id uuid NOT NULL,
    person_revision integer NOT NULL,
    PRIMARY KEY (workspace_id, snapshot_id, person_id),
    FOREIGN KEY (workspace_id, snapshot_id) REFERENCES pedigree_snapshots,
    FOREIGN KEY (workspace_id, person_id, person_revision) REFERENCES person_versions
);

CREATE TABLE person_events (
    workspace_id uuid NOT NULL,
    snapshot_id uuid NOT NULL,
    event_id uuid NOT NULL,
    person_id uuid NOT NULL,
    kind text NOT NULL CHECK (length(trim(kind)) > 0),
    earliest date,
    latest date,
    place text,
    citation_id uuid NOT NULL,
    CHECK (earliest <= latest),
    PRIMARY KEY (workspace_id, snapshot_id, event_id),
    FOREIGN KEY (workspace_id, snapshot_id, person_id) REFERENCES snapshot_persons,
    FOREIGN KEY (workspace_id, citation_id) REFERENCES citations
);

CREATE TABLE relationships (
    workspace_id uuid NOT NULL,
    snapshot_id uuid NOT NULL,
    relationship_id uuid NOT NULL,
    parent_id uuid NOT NULL,
    child_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('biological','legal','adoptive','social','unknown')),
    status text NOT NULL CHECK (status IN ('accepted','proposed','rejected')),
    -- Optional researcher assessment of this claim, distinct from genetic evidence.
    confidence numeric CHECK (confidence BETWEEN 0 AND 1),
    citation_id uuid NOT NULL,
    PRIMARY KEY (workspace_id, snapshot_id, relationship_id),
    UNIQUE (workspace_id, snapshot_id, parent_id, child_id, kind),
    CHECK (parent_id <> child_id),
    FOREIGN KEY (workspace_id, snapshot_id, parent_id) REFERENCES snapshot_persons,
    FOREIGN KEY (workspace_id, snapshot_id, child_id) REFERENCES snapshot_persons,
    FOREIGN KEY (workspace_id, citation_id) REFERENCES citations
);
CREATE INDEX relationships_by_child ON relationships (workspace_id, snapshot_id, child_id);

CREATE FUNCTION deny_rewrite() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'append a new version';
END
$$;

CREATE FUNCTION validate_snapshot() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, pedigree_draft, pg_temp AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.sealed THEN
            RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'snapshot history is immutable';
        END IF;
        RETURN OLD;
    END IF;
    IF TG_OP = 'INSERT' THEN
        IF NEW.sealed THEN
            RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'new snapshots must start open';
        END IF;
        IF NEW.revision > 1 AND NOT EXISTS (
            SELECT FROM pedigree_snapshots
             WHERE workspace_id = NEW.workspace_id AND hypothesis_id = NEW.hypothesis_id
               AND revision = NEW.revision - 1 AND sealed
        ) THEN
            RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'prior revision must be sealed';
        END IF;
        RETURN NEW;
    END IF;

    IF OLD.sealed OR
       (NEW.workspace_id, NEW.snapshot_id, NEW.hypothesis_id, NEW.revision, NEW.recorded_at)
       IS DISTINCT FROM
       (OLD.workspace_id, OLD.snapshot_id, OLD.hypothesis_id, OLD.revision, OLD.recorded_at) THEN
        RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'snapshot history is immutable';
    END IF;
    IF NOT NEW.sealed THEN
        RETURN NEW;
    END IF;

    IF EXISTS (
        SELECT FROM relationships
         WHERE workspace_id = NEW.workspace_id AND snapshot_id = NEW.snapshot_id
           AND kind = 'biological' AND status = 'accepted'
         GROUP BY child_id HAVING count(*) > 2
    ) THEN
        RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'more than two selected biological parents';
    END IF;
    -- UNION deduplicates (ancestor, descendant) even when paths converge or cycle.
    IF EXISTS (
        WITH RECURSIVE selected(parent_id, child_id) AS (
            SELECT parent_id, child_id FROM relationships
             WHERE workspace_id = NEW.workspace_id AND snapshot_id = NEW.snapshot_id
               AND kind = 'biological' AND status = 'accepted'
        ), reaches(ancestor, descendant) AS (
            SELECT parent_id, child_id FROM selected
            UNION
            SELECT r.ancestor, s.child_id FROM reaches r JOIN selected s ON r.descendant = s.parent_id
        )
        SELECT FROM reaches WHERE ancestor = descendant
    ) THEN
        RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'selected biological ancestry contains a cycle';
    END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER validate_snapshot BEFORE INSERT OR UPDATE OR DELETE ON pedigree_snapshots
FOR EACH ROW EXECUTE FUNCTION validate_snapshot();

CREATE FUNCTION require_open_snapshot() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, pedigree_draft, pg_temp AS $$
DECLARE
    graph record;
BEGIN
    -- Write once per affected snapshot per statement. A concurrent seal either
    -- sees the committed edit or prevents it; the order is stable for batches.
    FOR graph IN SELECT DISTINCT workspace_id, snapshot_id FROM changed_rows ORDER BY 1, 2 LOOP
        UPDATE pedigree_snapshots SET sealed = false
         WHERE workspace_id = graph.workspace_id AND snapshot_id = graph.snapshot_id AND NOT sealed;
        IF NOT FOUND THEN
            RAISE EXCEPTION USING ERRCODE = '23514', MESSAGE = 'an accessible open snapshot is required';
        END IF;
    END LOOP;
    RETURN NULL;
END
$$;

DO $$
DECLARE
    tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['snapshot_persons','relationships','person_events'] LOOP
        EXECUTE format('CREATE TRIGGER require_open_insert AFTER INSERT ON %I
                        REFERENCING NEW TABLE AS changed_rows FOR EACH STATEMENT
                        EXECUTE FUNCTION require_open_snapshot()', tbl);
        EXECUTE format('CREATE TRIGGER require_open_delete AFTER DELETE ON %I
                        REFERENCING OLD TABLE AS changed_rows FOR EACH STATEMENT
                        EXECUTE FUNCTION require_open_snapshot()', tbl);
        EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE ON %I
                        FOR EACH ROW EXECUTE FUNCTION deny_rewrite()', tbl);
    END LOOP;
    FOREACH tbl IN ARRAY ARRAY['persons','person_versions','sources','citations','external_person_ids'] LOOP
        EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON %I
                        FOR EACH ROW EXECUTE FUNCTION deny_rewrite()', tbl);
    END LOOP;
END
$$;
-- This projection is safe to consume only after domain/consent authorization.
CREATE VIEW selected_parents WITH (security_invoker = true) AS
    SELECT r.workspace_id, r.snapshot_id, r.parent_id, r.child_id
      FROM relationships r JOIN pedigree_snapshots s USING (workspace_id, snapshot_id)
     WHERE s.sealed AND r.kind = 'biological' AND r.status = 'accepted';

ALTER TABLE workspace_members ENABLE ROW LEVEL SECURITY;
CREATE POLICY own_membership ON workspace_members FOR SELECT USING (principal = current_user);
DO $$
DECLARE
    tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['workspaces','persons','person_versions','sources','citations',
                               'external_person_ids','pedigree_snapshots','snapshot_persons',
                               'relationships','person_events'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', tbl);
        EXECUTE format('CREATE POLICY workspace_scope ON %1$I USING (EXISTS (
                         SELECT FROM workspace_members m WHERE m.workspace_id = %1$I.workspace_id
                          AND m.principal = current_user))', tbl);
    END LOOP;
END
$$;
COMMIT;
