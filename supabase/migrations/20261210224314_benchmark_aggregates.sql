CREATE ROLE liftquota_reader NOLOGIN;
CREATE SCHEMA liftquota;
REVOKE ALL ON SCHEMA liftquota FROM PUBLIC;
GRANT USAGE ON SCHEMA liftquota TO liftquota_reader;

CREATE TABLE liftquota.benchmark_aggregates (
    release_version text NOT NULL CHECK (release_version ~ '^[0-9]+\.[0-9]+\.[0-9]+$'),
    parquet_sha256 text NOT NULL CHECK (parquet_sha256 ~ '^[0-9a-f]{64}$'),
    kind text NOT NULL,
    quota smallint CHECK (quota IN (5, 10, 20)),
    policy text CHECK (policy IN ('random', 'propensity', 'uplift')),
    other_policy text CHECK (other_policy IN ('propensity', 'uplift')),
    arm text CHECK (arm IN ('control', 'treated')),
    rows bigint NOT NULL CHECK (rows > 0),
    visits bigint CHECK (visits BETWEEN 0 AND rows),
    UNIQUE NULLS NOT DISTINCT (release_version, kind, quota, policy, other_policy, arm),
    CHECK (
        (kind = 'eligible' AND quota IS NULL AND policy IS NULL AND other_policy IS NULL
         AND arm IS NOT NULL AND visits IS NOT NULL)
        OR
        (kind = 'selected' AND quota IS NOT NULL AND policy IS NOT NULL AND other_policy IS NULL
         AND arm IS NOT NULL AND visits IS NOT NULL)
        OR
        (kind = 'overlap' AND quota IS NOT NULL AND policy IS NOT NULL AND other_policy IS NOT NULL
         AND (policy = 'random' OR (policy = 'propensity' AND other_policy = 'uplift'))
         AND arm IS NULL AND visits IS NULL)
    )
);

ALTER TABLE liftquota.benchmark_aggregates ENABLE ROW LEVEL SECURITY;
GRANT SELECT ON liftquota.benchmark_aggregates TO liftquota_reader;
CREATE POLICY benchmark_reader ON liftquota.benchmark_aggregates
    FOR SELECT TO liftquota_reader USING (true);
