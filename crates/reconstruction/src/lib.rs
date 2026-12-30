//! Exact Mendelian evidence for the three built-in target-masked synthetic fixtures.
mod pedigree;

use std::borrow::Cow;
use std::collections::HashSet;
use std::sync::OnceLock;

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

pub const METHOD: &str = "mendelian-v1";
const CATALOG: &str = include_str!("../data/markers.tsv");

struct Embedded {
    observations: &'static str,
    digest: OnceLock<String>,
}

impl Embedded {
    const fn new(observations: &'static str) -> Self {
        Self {
            observations,
            digest: OnceLock::new(),
        }
    }

    fn version(&self) -> &str {
        self.digest.get_or_init(|| {
            let mut h = Sha256::new();
            h.update(b"dacia-mendelian-observations-v1\0");
            for file in [CATALOG, self.observations] {
                let bytes = canonical_lf(file);
                h.update((bytes.len() as u64).to_be_bytes());
                h.update(&bytes);
            }
            format!("{:x}", h.finalize())
        })
    }
}

fn canonical_lf(text: &str) -> Cow<'_, [u8]> {
    if text.as_bytes().contains(&b'\r') {
        Cow::Owned(text.replace("\r\n", "\n").into_bytes())
    } else {
        Cow::Borrowed(text.as_bytes())
    }
}

static WALLACHIA: Embedded = Embedded::new(include_str!("../data/wallachia.json"));
static TRANSYLVANIA: Embedded = Embedded::new(include_str!("../data/transylvania.json"));
static OLT: Embedded = Embedded::new(include_str!("../data/olt.json"));

fn embedded(family: &str) -> Option<&'static Embedded> {
    match family {
        "wallachia" => Some(&WALLACHIA),
        "transylvania" => Some(&TRANSYLVANIA),
        "olt" => Some(&OLT),
        _ => None,
    }
}

/// SHA-256 of the length-framed marker catalog and normalized observations plus pedigree.
pub fn input_version(family: &str) -> Option<&'static str> {
    embedded(family).map(Embedded::version)
}

#[derive(Deserialize)]
struct Snapshot {
    family: String,
    target_id: String,
    cohort: String,
    assembly: String,
    pedigree_sha256: String,
    catalog_sha256: String,
    people: Vec<String>,
    parents: Vec<ParentPair>,
    observations: Vec<Observation>,
}

#[derive(Deserialize)]
struct ParentPair {
    child: String,
    father: Option<String>,
    mother: Option<String>,
}

#[derive(Deserialize)]
struct Observation {
    #[serde(flatten)]
    source: ObservationSource,
    dosages: String,
}

#[derive(Debug, Serialize, Deserialize)]
pub struct ObservationSource {
    pub person_id: String,
    pub vendor: String,
    pub path: String,
    pub sha256: String,
}

#[derive(Debug, Serialize)]
pub struct Provenance {
    pub synthetic: bool,
    pub target_masked: bool,
    pub observed_count: usize,
    pub observations: Vec<ObservationSource>,
    pub pedigree_sha256: String,
    pub catalog_sha256: String,
    pub coordinate_system: &'static str,
    pub scope: &'static str,
    pub assumptions: &'static [&'static str],
}

#[derive(Debug, Serialize, Default, PartialEq, Eq)]
pub struct Summary {
    pub total: usize,
    pub two_copy: usize,
    pub one_copy: usize,
    pub unresolved: usize,
    pub conflict: usize,
}

#[derive(Debug, Serialize, PartialEq, Eq, Clone, Copy)]
#[serde(rename_all = "snake_case")]
pub enum State {
    TwoCopy,
    OneCopy,
    Unresolved,
    Conflict,
}

#[derive(Debug, Serialize)]
pub struct Call {
    pub marker_id: String,
    pub chromosome: u8,
    pub position: u32,
    pub ref_allele: char,
    pub alt_allele: char,
    pub state: State,
    pub alleles: Vec<char>,
    pub feasible_alt_dosages: Vec<u8>,
}

#[derive(Debug, Serialize)]
pub struct Reconstruction {
    pub family: String,
    pub target_id: String,
    pub cohort: String,
    pub method: &'static str,
    pub assembly: String,
    pub input_sha256: String,
    pub provenance: Provenance,
    pub summary: Summary,
    pub calls: Vec<Call>,
}

pub struct Marker<'a> {
    pub id: &'a str,
    pub chromosome: u8,
    pub position: u32,
    pub reference: char,
    pub alternate: char,
}

/// Ordered marker identities shared by the three simulation datasets.
pub fn marker_catalog() -> Result<Vec<Marker<'static>>, String> {
    markers(CATALOG)
}

fn markers(tsv: &str) -> Result<Vec<Marker<'_>>, String> {
    let mut rows = tsv.lines();
    if rows.next() != Some("rsid\tchromosome\tposition\tref\talt") {
        return Err("unexpected marker catalog header".into());
    }
    let mut previous = (0, 0);
    let mut seen = HashSet::new();
    let base = |value: &str| match value.as_bytes() {
        [b @ (b'A' | b'C' | b'G' | b'T')] => Ok(*b as char),
        _ => Err("invalid catalog allele".to_owned()),
    };
    rows.map(|line| {
        let mut fields = line.split('\t');
        let mut next = || fields.next().ok_or_else(|| "incomplete marker".to_owned());
        let id = next()?;
        let chromosome = next()?.parse::<u8>().map_err(|_| "invalid chromosome")?;
        let position = next()?.parse::<u32>().map_err(|_| "invalid position")?;
        let reference = base(next()?)?;
        let alternate = base(next()?)?;
        if fields.next().is_some()
            || !seen.insert(id)
            || id.is_empty()
            || reference == alternate
            || !(1..=22).contains(&chromosome)
            || position == 0
            || (chromosome, position) <= previous
        {
            return Err("invalid or out-of-order autosomal marker".into());
        }
        previous = (chromosome, position);
        Ok(Marker {
            id,
            chromosome,
            position,
            reference,
            alternate,
        })
    })
    .collect()
}

impl Marker<'_> {
    fn call(&self, feasible: u8) -> Call {
        let (r, a) = (self.reference, self.alternate);
        let (state, mut alleles) = match feasible {
            0 => (State::Conflict, vec![]),
            1 => (State::TwoCopy, vec![r, r]),
            2 => (State::TwoCopy, vec![r, a]),
            4 => (State::TwoCopy, vec![a, a]),
            3 => (State::OneCopy, vec![r]),
            6 => (State::OneCopy, vec![a]),
            _ => (State::Unresolved, vec![]),
        };
        alleles.sort_unstable();
        Call {
            marker_id: self.id.to_owned(),
            chromosome: self.chromosome,
            position: self.position,
            ref_allele: r,
            alt_allele: a,
            state,
            alleles,
            feasible_alt_dosages: (0..3).filter(|&g| feasible & (1 << g) != 0).collect(),
        }
    }
}

/// Recompute all unordered autosomal marker calls from immutable observed synthetic genotypes.
pub fn reconstruct(family: &str) -> Result<Reconstruction, String> {
    let data =
        embedded(family).ok_or_else(|| "unknown synthetic reconstruction family".to_owned())?;
    let input: Snapshot =
        serde_json::from_str(data.observations).map_err(|_| "invalid embedded observations")?;
    if input.family != family
        || format!("{:x}", Sha256::digest(canonical_lf(CATALOG))) != input.catalog_sha256
    {
        return Err("embedded source identity mismatch".into());
    }
    let markers = markers(CATALOG)?;
    let mut tree = pedigree::Pedigree::new(&input, markers.len())?;
    let mut summary = Summary {
        total: markers.len(),
        ..Summary::default()
    };
    let calls = markers
        .iter()
        .enumerate()
        .map(|(i, m)| {
            let call = m.call(tree.feasible(i));
            match call.state {
                State::TwoCopy => summary.two_copy += 1,
                State::OneCopy => summary.one_copy += 1,
                State::Unresolved => summary.unresolved += 1,
                State::Conflict => summary.conflict += 1,
            }
            call
        })
        .collect();
    Ok(Reconstruction {family:input.family,target_id:input.target_id,cohort:input.cohort,
        method:METHOD,assembly:input.assembly,input_sha256:data.version().to_owned(),summary,calls,
        provenance:Provenance {synthetic:true,target_masked:true,observed_count:input.observations.len(),
            observations:input.observations.into_iter().map(|o|o.source).collect(),
            pedigree_sha256:input.pedigree_sha256,catalog_sha256:input.catalog_sha256,
            coordinate_system:"one-based forward-strand GRCh37/hg19",
            scope:"Unordered genotypes on the complete 22-autosome synthetic marker catalog.",
            assumptions:&["Error-free observed alleles and Mendelian transmission without mutation.",
                          "Only supported biological edges constrain the target; each unrecorded parent is a distinct untyped founder.",
                          "Feasibility at each marker is independent. Phase and parental origin are unassigned."]}})
}

#[cfg(test)]
mod tests;
