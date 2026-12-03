use super::*;

fn snapshot(
    people: &[&str],
    pairs: &[(&str, Option<&str>, Option<&str>)],
    observed: &[(&str, &str)],
) -> Snapshot {
    Snapshot {
        target_id: "target".into(),
        family: "toy".into(),
        cohort: "toy".into(),
        assembly: "synthetic".into(),
        pedigree_sha256: String::new(),
        catalog_sha256: String::new(),
        people: people.iter().map(|s| s.to_string()).collect(),
        parents: pairs
            .iter()
            .map(|&(c, f, m)| ParentPair {
                child: c.into(),
                father: f.map(str::to_owned),
                mother: m.map(str::to_owned),
            })
            .collect(),
        observations: observed
            .iter()
            .map(|&(p, d)| Observation {
                source: ObservationSource {
                    person_id: p.into(),
                    vendor: String::new(),
                    path: String::new(),
                    sha256: String::new(),
                },
                dosages: d.into(),
            })
            .collect(),
    }
}

#[test]
fn nuclear_family_matches_independent_allele_assignment_oracle_for_every_mask() {
    // Founder copies and transmitted homolog choices are explicitly enumerated. Each resulting
    // configuration contributes its target dosage to all masks of its four typed relatives.
    let mut expected = [0u8; 256];
    for genotype_bits in 0usize..64 {
        let copies = |i: usize| {
            [
                (genotype_bits >> (2 * i)) & 1,
                (genotype_bits >> (2 * i + 1)) & 1,
            ]
        };
        let gf: [usize; 2] = copies(0);
        let gm = copies(1);
        let partner = copies(2);
        for transmission in 0..64 {
            let select = |i: usize| (transmission >> i) & 1usize;
            let target = [gf[select(0)], gm[select(1)]];
            let child_a = target[select(2)] + partner[select(3)];
            let child_b = target[select(4)] + partner[select(5)];
            let dosages = [gf[0] + gf[1], partner[0] + partner[1], child_a, child_b];
            for available in 0..16 {
                let key = dosages.iter().enumerate().fold(0usize, |key, (idx, &g)| {
                    let digit = if available & (1 << idx) != 0 { g } else { 3 };
                    key * 4 + digit
                });
                expected[key] |= 1 << (target[0] + target[1]);
            }
        }
    }
    let observation_names = ["father", "partner", "a", "b"];
    let assay_columns: Vec<String> = (0..4)
        .map(|i| {
            (0..256)
                .map(|key| char::from(b"012."[(key >> (2 * (3 - i))) & 3]))
                .collect()
        })
        .collect();
    let obs: Vec<_> = observation_names
        .iter()
        .zip(&assay_columns)
        .map(|(&p, d)| (p, d.as_str()))
        .collect();
    let d = snapshot(
        &["target", "father", "mother", "partner", "a", "b"],
        &[
            ("target", Some("father"), Some("mother")),
            ("a", Some("target"), Some("partner")),
            ("b", Some("target"), Some("partner")),
        ],
        &obs,
    );
    let mut tree = pedigree::Pedigree::new(&d, 256).unwrap();
    for (i, correct) in expected.into_iter().enumerate() {
        assert_eq!(tree.feasible(i), correct, "observation pattern {i}");
    }
}

#[test]
fn support_through_untyped_child_and_distinct_missing_coparents() {
    let d = snapshot(
        &["target", "child", "grand1", "grand2", "half"],
        &[
            ("child", Some("target"), None),
            ("half", Some("target"), None),
            ("grand1", Some("child"), None),
            ("grand2", Some("child"), None),
        ],
        &[("grand1", "0."), ("grand2", "2."), ("half", "22")],
    );
    let mut tree = pedigree::Pedigree::new(&d, 2).unwrap();
    // An obligate heterozygous untyped child could have received either allele from the target.
    assert_eq!(tree.feasible(0), 6);
    assert_eq!(tree.feasible(1), 6);
    let distinct = snapshot(
        &["target", "a", "b", "m"],
        &[
            ("a", Some("target"), Some("m")),
            ("b", Some("target"), None),
        ],
        &[("a", "0"), ("b", "2"), ("m", "0")],
    );
    assert_eq!(
        pedigree::Pedigree::new(&distinct, 1).unwrap().feasible(0),
        2
    );
}

#[test]
fn a_grandchild_can_establish_a_copy_through_an_untyped_parent() {
    // Both unrelated co-parents carry only REF. The grandchild's ALT must have
    // travelled through the untyped child and ultimately from the target.
    let d = snapshot(
        &["target", "child", "other_parent", "grand", "grandmate"],
        &[
            ("child", Some("target"), Some("other_parent")),
            ("grand", Some("child"), Some("grandmate")),
        ],
        &[("other_parent", "00"), ("grandmate", "00"), ("grand", "1.")],
    );
    let mut tree = pedigree::Pedigree::new(&d, 2).unwrap();
    assert_eq!(tree.feasible(0), 6);
    assert_eq!(tree.feasible(1), 7);
}

#[test]
fn masked_target_invalid_observations_and_loops_are_rejected() {
    let p = ["target", "a", "b", "c"];
    for bad in [
        vec![("target", "0")],
        vec![("a", "1"), ("a", "2")],
        vec![("a", "X")],
        vec![("a", "01")],
    ] {
        let d = snapshot(&p, &[("a", Some("target"), Some("b"))], &bad);
        assert!(pedigree::Pedigree::new(&d, 1).is_err());
    }
    let looped = snapshot(
        &p,
        &[
            ("a", Some("target"), Some("b")),
            ("c", Some("a"), Some("target")),
        ],
        &[],
    );
    assert!(pedigree::Pedigree::new(&looped, 1).is_err());
}

#[test]
fn one_impossible_marker_does_not_erase_an_adjacent_valid_marker() {
    let d = snapshot(
        &["target", "a", "father", "mother"],
        &[
            ("target", Some("father"), Some("mother")),
            ("a", Some("target"), None),
        ],
        &[("father", "00"), ("mother", "00"), ("a", "20")],
    );
    let mut tree = pedigree::Pedigree::new(&d, 2).unwrap();
    let marker = Marker {
        id: "toy",
        chromosome: 1,
        position: 1,
        reference: 'T',
        alternate: 'A',
    };
    let bad = marker.call(tree.feasible(0));
    assert_eq!(bad.state, State::Conflict);
    assert!(bad.alleles.is_empty() && bad.feasible_alt_dosages.is_empty());
    assert_eq!(marker.call(tree.feasible(1)).alleles, ['T', 'T']);
    assert_eq!(marker.call(2).alleles, ['A', 'T']);
    assert_eq!(marker.call(3).alleles, ['T']);
    assert_eq!(marker.call(6).alleles, ['A']);
    assert_eq!(marker.call(5).state, State::Unresolved);
}

#[test]
fn built_in_jobs_cover_the_catalog_without_observing_any_target() {
    let mut hashes = HashSet::new();
    for family in ["wallachia", "transylvania", "olt"] {
        let r = reconstruct(family).unwrap();
        assert_eq!(Some(r.input_sha256.as_str()), input_version(family));
        assert!(hashes.insert(r.input_sha256));
        assert_eq!(r.provenance.observed_count, r.provenance.observations.len());
        assert!(r
            .provenance
            .observations
            .iter()
            .all(|s| s.person_id != r.target_id));
        assert_eq!(r.calls.len(), 2464);
        assert_eq!(
            r.summary.two_copy + r.summary.one_copy + r.summary.unresolved + r.summary.conflict,
            r.summary.total
        );
        let mut chromosomes = HashSet::new();
        for call in r.calls {
            chromosomes.insert(call.chromosome);
            assert_eq!(
                call.alleles.len(),
                match call.state {
                    State::TwoCopy => 2,
                    State::OneCopy => 1,
                    _ => 0,
                }
            );
        }
        assert_eq!(chromosomes.len(), 22);
    }
    assert!(reconstruct("../wallachia").is_err());
}
