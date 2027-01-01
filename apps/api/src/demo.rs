use serde::{Deserialize, Serialize};
use sqlx::{migrate::Migrator, types::Json, PgPool};
use std::{collections::HashSet, time::Duration};

const SCHEMA: &str = "draft-fixture-1";
const READ_TIMEOUT: Duration = Duration::from_secs(2);
const GENERATED_FIXTURE: &[u8] = include_bytes!("../../../fixtures/synthetic/pedigree.json");

static MIGRATOR: Migrator = sqlx::migrate!("./migrations");

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Pedigree {
    synthetic: bool,
    schema: String,
    persons: Vec<Person>,
    relationships: Vec<Relationship>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Person {
    id: String,
    label: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Relationship {
    parent_id: String,
    child_id: String,
    kind: String,
}

impl Pedigree {
    pub(crate) fn generated() -> Result<Self, &'static str> {
        let fixture: Self = serde_json::from_slice(GENERATED_FIXTURE)
            .map_err(|_| "the generated demo fixture has an invalid JSON structure")?;
        if !fixture.is_valid() {
            return Err("the generated demo fixture is not a supported synthetic pedigree");
        }
        Ok(fixture)
    }

    fn is_valid(&self) -> bool {
        if !self.synthetic || self.schema != SCHEMA || self.persons.is_empty() {
            return false;
        }

        let mut person_ids = HashSet::with_capacity(self.persons.len());
        for person in &self.persons {
            let Some(id_suffix) = person.id.strip_prefix("synthetic-") else {
                return false;
            };
            if id_suffix.is_empty()
                || !id_suffix
                    .bytes()
                    .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
                || person.label.trim().is_empty()
                || person.label.chars().any(char::is_control)
                || !person_ids.insert(person.id.as_str())
            {
                return false;
            }
        }

        let mut edges = HashSet::with_capacity(self.relationships.len());
        self.relationships.iter().all(|edge| {
            edge.kind == "biological"
                && edge.parent_id != edge.child_id
                && person_ids.contains(edge.parent_id.as_str())
                && person_ids.contains(edge.child_id.as_str())
                && edges.insert((edge.parent_id.as_str(), edge.child_id.as_str()))
        })
    }
}

pub(crate) async fn prepare_database(
    pool: &PgPool,
    fixture: &Pedigree,
) -> Result<(), &'static str> {
    MIGRATOR
        .run(pool)
        .await
        .map_err(|_| "could not apply the PostgreSQL demo migration")?;

    sqlx::query(
        "INSERT INTO dacia_demo.pedigree AS existing (singleton, fixture) VALUES (TRUE, $1)
         ON CONFLICT (singleton) DO UPDATE SET fixture = EXCLUDED.fixture
         WHERE existing.fixture IS DISTINCT FROM EXCLUDED.fixture",
    )
    .bind(Json(fixture))
    .execute(pool)
    .await
    .map_err(|_| "could not save the synthetic pedigree to PostgreSQL")?;

    Ok(())
}

pub(crate) async fn read_pedigree(pool: &PgPool, expected: &Pedigree) -> Option<Pedigree> {
    // Return only the canonical demo row, even if the database has been edited.
    let query = sqlx::query_scalar::<_, Json<Pedigree>>(
        "SELECT fixture FROM dacia_demo.pedigree WHERE singleton AND fixture = $1",
    )
    .bind(Json(expected));
    let Json(fixture) = tokio::time::timeout(READ_TIMEOUT, query.fetch_one(pool))
        .await
        .ok()?
        .ok()?;
    Some(fixture)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};
    use sqlx::migrate::{MigrateError, Migration, MigrationType};

    #[test]
    fn rejects_non_synthetic_or_broken_fixtures() {
        let fixture: Value = serde_json::to_value(Pedigree::generated().unwrap()).unwrap();

        for (pointer, replacement) in [
            ("/synthetic", json!(false)),
            ("/schema", json!("unknown")),
            ("/persons/0/id", json!("ordinary-id")),
            ("/persons/0/label", json!(" ")),
            ("/relationships/0/child_id", json!("synthetic-missing")),
        ] {
            let mut invalid = fixture.clone();
            *invalid.pointer_mut(pointer).unwrap() = replacement;
            assert!(!serde_json::from_value::<Pedigree>(invalid)
                .unwrap()
                .is_valid());
        }

        let mut unexpected = fixture;
        unexpected["persons"][0]["sample"] = json!(true);
        assert!(serde_json::from_value::<Pedigree>(unexpected).is_err());
    }

    #[sqlx::test(migrations = false)]
    #[ignore = "requires a disposable PostgreSQL server in DATABASE_URL"]
    async fn failed_migration_rolls_back_demo_schema(pool: PgPool) {
        let migration = MIGRATOR.iter().next().unwrap();
        let invalid_migration = Migration::new(
            migration.version,
            "test migration rollback".into(),
            MigrationType::Simple,
            format!("{}\nSELECT 1 / 0;", migration.sql).into(),
            false,
        );
        let migrator = Migrator {
            migrations: vec![invalid_migration].into(),
            ..Migrator::DEFAULT
        };

        let error = migrator.run(&pool).await.unwrap_err();
        let MigrateError::ExecuteMigration(error, _) = error else {
            panic!("expected the migration statement failure, got {error}");
        };
        assert_eq!(
            error.as_database_error().unwrap().code().as_deref(),
            Some("22012")
        );
        let schema_missing: bool =
            sqlx::query_scalar("SELECT to_regnamespace('dacia_demo') IS NULL")
                .fetch_one(&pool)
                .await
                .unwrap();
        assert!(schema_missing);
        let applied: i64 = sqlx::query_scalar("SELECT count(*) FROM _sqlx_migrations")
            .fetch_one(&pool)
            .await
            .unwrap();
        assert_eq!(applied, 0);
    }
}
