-- Development queue for the three built-in, synthetic studies.
CREATE TABLE dacia_demo.reconstruction_job (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset text NOT NULL CHECK (dataset IN ('wallachia', 'transylvania', 'olt')),
    method text NOT NULL CHECK (method = 'mendelian' OR (dataset = 'olt' AND method = 'alphapeel-linked')),
    version text NOT NULL CHECK (version COLLATE "C" ~ '^[A-Za-z0-9._:-]{1,160}$'),
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
    lease_until timestamptz,
    result jsonb,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK ((status = 'running') = (lease_until IS NOT NULL)),
    CHECK (status NOT IN ('running', 'succeeded', 'failed') OR attempts > 0),
    CHECK (status <> 'queued' OR attempts < 3),
    CHECK (status <> 'failed' OR attempts = 3),
    CHECK ((status = 'succeeded') = (result IS NOT NULL)),
    CHECK (result IS NULL OR jsonb_typeof(result) = 'object')
);

CREATE UNIQUE INDEX reconstruction_active_key
ON dacia_demo.reconstruction_job (dataset, method, version)
WHERE status IN ('queued', 'running');

CREATE INDEX reconstruction_claimable
ON dacia_demo.reconstruction_job (id)
WHERE status IN ('queued', 'running');

-- The attempt number is also the fencing token, scoped to its immutable job.
CREATE TABLE dacia_demo.reconstruction_attempt (
    job_id bigint NOT NULL REFERENCES dacia_demo.reconstruction_job (id),
    number integer NOT NULL CHECK (number BETWEEN 1 AND 3),
    started_at timestamptz NOT NULL,
    ended_at timestamptz,
    outcome text CHECK (outcome IN ('succeeded', 'failed', 'expired', 'cancelled')),
    PRIMARY KEY (job_id, number),
    CHECK ((ended_at IS NULL) = (outcome IS NULL))
);

CREATE FUNCTION dacia_demo.record_reconstruction_attempt() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF ROW(NEW.id, NEW.dataset, NEW.method, NEW.version, NEW.created_at)
        IS DISTINCT FROM ROW(OLD.id, OLD.dataset, OLD.method, OLD.version, OLD.created_at) THEN
        RAISE EXCEPTION 'reconstruction job identity is immutable' USING ERRCODE = '23514';
    END IF;
    IF OLD.status IN ('succeeded', 'failed', 'cancelled') AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'terminal reconstruction jobs are immutable' USING ERRCODE = '23514';
    END IF;
    IF OLD.status = 'running' AND (NEW.status <> 'running' OR OLD.attempts <> NEW.attempts) THEN
        UPDATE dacia_demo.reconstruction_attempt
        SET ended_at = LEAST(NEW.updated_at, OLD.lease_until),
            outcome = CASE
                WHEN NEW.updated_at >= OLD.lease_until THEN 'expired'
                WHEN NEW.status = 'queued' THEN 'failed'
                ELSE NEW.status
            END
        WHERE job_id = OLD.id AND number = OLD.attempts;
    END IF;
    IF NEW.status = 'running' AND NEW.attempts <> OLD.attempts THEN
        INSERT INTO dacia_demo.reconstruction_attempt (job_id, number, started_at)
        VALUES (NEW.id, NEW.attempts, NEW.updated_at);
    END IF;
    RETURN NULL;
END
$$;

CREATE TRIGGER reconstruction_attempt_history
AFTER UPDATE ON dacia_demo.reconstruction_job
FOR EACH ROW EXECUTE FUNCTION dacia_demo.record_reconstruction_attempt();

-- A loader which has verified the optional Olt adapter refreshes its exact pin.
-- Multiple compatible workers share this entry. Native jobs need no registration.
CREATE TABLE dacia_demo.linked_olt_capability (
    version text PRIMARY KEY CHECK (version COLLATE "C" ~ '^olt-linked-v1:[a-f0-9]{64}$'),
    expires_at timestamptz NOT NULL
);
