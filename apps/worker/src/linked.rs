//! Runs an operator-installed, checksum-pinned Olt research adapter.
use serde::Deserialize;
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::{env, fs, io::Read, path::Path, sync::OnceLock};
#[cfg(unix)]
use std::{
    os::unix::fs::{MetadataExt, PermissionsExt},
    process::Stdio,
};
#[cfg(unix)]
use tokio::{io::AsyncReadExt, process::Command};

const MAX_LAUNCHER_BYTES: u64 = 1024 * 1024;
const MAX_RESULT_BYTES: u64 = 4 * 1024 * 1024;

pub struct Runner {
    launcher: Vec<u8>,
    input_sha256: OnceLock<String>,
    version: String,
}

impl Runner {
    pub fn from_env() -> Result<Option<Self>, String> {
        let path = env::var_os("DACIA_LINKED_OLT_EXECUTABLE").filter(|v| !v.is_empty());
        let digest = env::var("DACIA_LINKED_OLT_SHA256").unwrap_or_default();
        match (path, digest.is_empty()) {
            (None, true) => Ok(None),
            (Some(path), false) => Self::load(Path::new(&path), &digest).map(Some),
            _ => Err("configure both the linked adapter path and SHA-256 for this worker".into()),
        }
    }

    fn load(path: &Path, expected: &str) -> Result<Self, String> {
        if !path.is_absolute()
            || expected.len() != 64
            || !expected.bytes().all(|b| b.is_ascii_hexdigit())
        {
            return Err("invalid linked adapter configuration".into());
        }
        let metadata = fs::symlink_metadata(path).map_err(|_| "linked adapter unavailable")?;
        #[cfg(unix)]
        let is_executable = metadata.mode() & 0o111 != 0;
        #[cfg(not(unix))]
        let is_executable = false;
        if !metadata.is_file() || !is_executable || metadata.len() > MAX_LAUNCHER_BYTES {
            return Err("expected a bounded, executable linked adapter file".into());
        }
        let file = fs::File::open(path).map_err(|_| "linked adapter unavailable")?;
        let mut launcher = Vec::new();
        file.take(MAX_LAUNCHER_BYTES + 1)
            .read_to_end(&mut launcher)
            .map_err(|_| "cannot read linked adapter")?;
        let actual = format!("{:x}", Sha256::digest(&launcher));
        if launcher.len() as u64 > MAX_LAUNCHER_BYTES || !expected.eq_ignore_ascii_case(&actual) {
            return Err("linked adapter checksum mismatch".into());
        }
        Ok(Self {
            launcher,
            input_sha256: OnceLock::new(),
            version: format!("olt-linked-v1:{actual}"),
        })
    }

    pub fn version(&self) -> &str {
        &self.version
    }

    pub async fn preflight(&self) -> Result<(), String> {
        let info = self.invoke(&["--check-install"], 4096).await?;
        let digest = info["input_sha256"]
            .as_str()
            .ok_or("missing input checksum")?;
        if info["ready"] != true
            || info["method"] != "alphapeel-linked"
            || digest.len() != 64
            || !digest.bytes().all(|b| b.is_ascii_hexdigit())
        {
            return Err("linked installation preflight failed".into());
        }
        if self.input_sha256.get_or_init(|| digest.to_owned()) != digest {
            return Err("linked inputs changed since initial preflight".into());
        }
        Ok(())
    }

    pub async fn run(&self) -> Result<Value, String> {
        let expected = self
            .input_sha256
            .get()
            .ok_or("linked installation was not verified")?;
        let result = self.invoke(&[], MAX_RESULT_BYTES).await?;
        if result["input_sha256"].as_str() != Some(expected.as_str()) {
            return Err("linked input checksum differs from preflight".into());
        }
        validate(&result)?;
        Ok(result)
    }

    async fn invoke(&self, args: &[&str], limit: u64) -> Result<Value, String> {
        // Retain the verified bytes even if another deployment replaces the install.
        let mut builder = tempfile::Builder::new();
        builder.prefix("dacia-linked-");
        #[cfg(unix)]
        builder.permissions(fs::Permissions::from_mode(0o700));
        let work = builder
            .tempdir()
            .map_err(|_| "cannot create private job directory")?;
        let executable = work.path().join("adapter");
        fs::write(&executable, &self.launcher).map_err(|_| "cannot stage adapter")?;
        #[cfg(unix)]
        fs::set_permissions(&executable, fs::Permissions::from_mode(0o500))
            .map_err(|_| "cannot prepare adapter")?;
        #[cfg(not(unix))]
        {
            let _ = (args, limit);
            Err("linked adapter execution requires a Unix worker".into())
        }
        #[cfg(unix)]
        let mut child = Command::new(executable)
            .args(args)
            .current_dir(work.path())
            .env_clear()
            .env("PATH", "/usr/bin:/bin")
            .env("NUMBA_CACHE_DIR", work.path().join("numba"))
            .env("NUMBA_NUM_THREADS", "1")
            .env("OMP_NUM_THREADS", "1")
            .env("OPENBLAS_NUM_THREADS", "1")
            .env("MKL_NUM_THREADS", "1")
            .stdin(Stdio::null())
            .stderr(Stdio::null())
            .stdout(Stdio::piped())
            .kill_on_drop(true)
            .spawn()
            .map_err(|_| "could not start linked adapter")?;
        #[cfg(unix)]
        {
            let stdout = child
                .stdout
                .take()
                .ok_or("linked adapter has no output stream")?;
            let mut output = Vec::new();
            stdout
                .take(limit + 1)
                .read_to_end(&mut output)
                .await
                .map_err(|_| "could not read linked result")?;
            if output.len() as u64 > limit {
                return Err("linked result exceeds size limit".into());
            }
            if !child
                .wait()
                .await
                .map_err(|_| "linked adapter wait failed")?
                .success()
            {
                return Err("linked adapter failed".into());
            }
            serde_json::from_slice(&output).map_err(|_| "invalid linked adapter JSON".into())
        }
    }
}

#[derive(Deserialize)]
struct LinkedCall<'a> {
    marker_id: &'a str,
    chromosome: u8,
    position: u32,
    ref_allele: char,
    alt_allele: char,
    state: &'a str,
    alleles: Vec<char>,
    probabilities: [f64; 3],
}

impl LinkedCall<'_> {
    fn validate(&self, marker: &dacia_reconstruction::Marker<'_>) -> Result<usize, String> {
        let (r, a) = (marker.reference, marker.alternate);
        if (
            self.marker_id,
            self.chromosome,
            self.position,
            self.ref_allele,
            self.alt_allele,
        ) != (marker.id, marker.chromosome, marker.position, r, a)
        {
            return Err("linked marker disagrees with catalog".into());
        }
        let p = self.probabilities;
        if !p.iter().all(|v| (0.0..=1.0).contains(v))
            || (p.iter().sum::<f64>() - 1.0).abs() > 0.00001
        {
            return Err("invalid linked genotype probabilities".into());
        }
        let (index, state, mut alleles) = if p[0] >= 0.9 {
            (0, "two_copy", vec![r, r])
        } else if p[1] >= 0.9 {
            (0, "two_copy", vec![r, a])
        } else if p[2] >= 0.9 {
            (0, "two_copy", vec![a, a])
        } else if (1.0 - p[2]).max(1.0 - p[0]) >= 0.9 {
            (1, "one_copy", vec![if p[2] > p[0] { a } else { r }])
        } else {
            (2, "unresolved", vec![])
        };
        alleles.sort_unstable();
        if self.state != state || self.alleles != alleles {
            return Err("linked alleles disagree with genotype probabilities".into());
        }
        Ok(index)
    }
}

fn validate(result: &Value) -> Result<(), String> {
    let prov = &result["provenance"];
    if result["family"] != "olt"
        || result["method"] != "alphapeel-linked"
        || result["cohort"] != "best_case"
        || result["target_id"] != "synthetic-olt-elena"
        || result["assembly"] != "GRCh37/hg19"
        || !result["input_sha256"]
            .as_str()
            .is_some_and(|s| s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()))
        || prov["engine"] != "AlphaPeel"
        || prov["engine_version"] != "1.4.0"
        || prov["synthetic"] != true
        || prov["observer_count"] != 86
        || prov["probability_threshold"] != 0.90
        || prov["chromosome_fits"] != 22
    {
        return Err("linked result does not match this study".into());
    }
    let calls = result["calls"]
        .as_array()
        .ok_or("missing linked marker calls")?;
    let catalog = dacia_reconstruction::marker_catalog()?;
    if calls.len() != catalog.len()
        || result["summary"]["total"].as_u64() != Some(calls.len() as u64)
    {
        return Err("incomplete linked marker panel".into());
    }
    let mut counts = [0_u64; 4];
    for (value, marker) in calls.iter().zip(&catalog) {
        let call = LinkedCall::deserialize(value).map_err(|_| "invalid linked marker record")?;
        counts[call.validate(marker)?] += 1;
    }
    for (state, count) in ["two_copy", "one_copy", "unresolved", "conflict"]
        .into_iter()
        .zip(counts)
    {
        if result["summary"][state].as_u64() != Some(count) {
            return Err("linked summary disagrees with marker calls".into());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn marker_calls_must_agree_with_the_catalog_and_posterior() {
        let marker = dacia_reconstruction::marker_catalog().unwrap().remove(0);
        let mut call = LinkedCall {
            marker_id: marker.id,
            chromosome: marker.chromosome,
            position: marker.position,
            ref_allele: marker.reference,
            alt_allele: marker.alternate,
            state: "one_copy",
            alleles: vec![marker.reference],
            probabilities: [0.50, 0.45, 0.05],
        };
        assert_eq!(call.validate(&marker).unwrap(), 1);
        call.alleles = vec![marker.alternate];
        assert!(call.validate(&marker).is_err());
        call.alleles = vec![marker.reference];
        call.position += 1;
        assert!(call.validate(&marker).is_err());
    }

    #[cfg(unix)]
    #[test]
    fn adapter_is_pinned_to_the_bytes_loaded_at_startup() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("adapter");
        fs::write(&path, b"first").unwrap();
        fs::set_permissions(&path, fs::Permissions::from_mode(0o700)).unwrap();
        let pin = format!("{:x}", Sha256::digest(b"first"));
        let runner = Runner::load(&path, &pin).unwrap();
        assert_eq!(runner.version(), format!("olt-linked-v1:{pin}"));
        fs::write(&path, b"changed").unwrap();
        assert!(Runner::load(&path, &pin).is_err());
        assert_eq!(runner.launcher, b"first");
    }
}
