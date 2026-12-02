CREATE SCHEMA dacia_demo;

CREATE TABLE dacia_demo.pedigree (
    singleton boolean PRIMARY KEY DEFAULT TRUE CHECK (singleton),
    fixture jsonb NOT NULL CHECK (
        jsonb_typeof(fixture) = 'object'
        AND fixture @> '{"synthetic":true,"schema":"draft-fixture-1"}'::jsonb
    )
);
