use std::collections::{BTreeMap, HashMap};

use crate::{ParentPair, Snapshot};

const ANY: u8 = 0b111;
// Rows and columns index the parents' ALT dosages. Each bit is a possible child dosage.
const OFFSPRING: [[u8; 3]; 3] = [[1, 3, 2], [3, 7, 6], [2, 6, 4]];

#[derive(Debug)]
struct Family {
    father: usize,
    mother: usize,
    children: Vec<usize>,
}

enum Step {
    Person {
        index: usize,
        branches: Vec<usize>,
    },
    Family {
        index: usize,
        family: usize,
        receiver: usize,
    },
}

pub(super) struct Pedigree<'a> {
    target: usize,
    families: Vec<Family>,
    observations: Vec<Option<&'a [u8]>>,
    steps: Vec<Step>,
    messages: Vec<u8>,
}

impl<'a> Pedigree<'a> {
    pub(super) fn new(input: &'a Snapshot, markers: usize) -> Result<Self, String> {
        let people: HashMap<&str, usize> = input
            .people
            .iter()
            .enumerate()
            .map(|(i, p)| (p.as_str(), i))
            .collect();
        if people.len() != input.people.len() {
            return Err("duplicate pedigree person".into());
        }
        let id = |p: &str| {
            people
                .get(p)
                .copied()
                .ok_or_else(|| "unknown pedigree person".to_owned())
        };
        let target = id(&input.target_id)?;
        let mut count = people.len();
        let mut group: BTreeMap<(usize, usize), Vec<usize>> = BTreeMap::new();
        let mut assigned = vec![false; count];
        for ParentPair {
            child,
            father,
            mother,
        } in &input.parents
        {
            let child = id(child)?;
            if std::mem::replace(&mut assigned[child], true)
                || (father.is_none() && mother.is_none())
            {
                return Err("duplicate or empty parent record".into());
            }
            // An unrecorded parent is distinct for each child. It cannot silently join two families.
            let mut parent = |p: &Option<String>| -> Result<usize, String> {
                if let Some(p) = p {
                    return id(p);
                }
                count += 1;
                Ok(count - 1)
            };
            let pair = (parent(father)?, parent(mother)?);
            if pair.0 == pair.1 || child == pair.0 || child == pair.1 {
                return Err("invalid parent identities".into());
            }
            group.entry(pair).or_default().push(child);
        }
        let families: Vec<_> = group
            .into_iter()
            .map(|((father, mother), children)| Family {
                father,
                mother,
                children,
            })
            .collect();
        let mut graph = vec![Vec::new(); count + families.len()];
        for (i, f) in families.iter().enumerate() {
            let node = count + i;
            for person in [f.father, f.mother].iter().chain(&f.children).copied() {
                graph[node].push(person);
                graph[person].push(node);
            }
        }
        // Orient the target's component only. Unrelated untyped people have no bearing on its calls.
        let mut upstream = vec![None; graph.len()];
        upstream[target] = Some(target);
        let mut order = vec![target];
        let mut cursor = 0;
        while cursor < order.len() {
            let node = order[cursor];
            cursor += 1;
            for &next in &graph[node] {
                if Some(next) == upstream[node] {
                    continue;
                }
                if upstream[next].replace(node).is_some() {
                    return Err("pedigree contains a loop in the target component".into());
                }
                order.push(next);
            }
        }
        let mut observations = vec![None; count];
        for obs in &input.observations {
            let who = id(&obs.source.person_id)?;
            if who == target || upstream[who].is_none() || observations[who].is_some() {
                return Err(
                    "masked target, unrelated observer or duplicate sample in cohort".into(),
                );
            }
            let row = obs.dosages.as_bytes();
            if row.len() != markers || !row.iter().all(|b| matches!(b, b'0' | b'1' | b'2' | b'.')) {
                return Err("invalid observed dosage or marker count".into());
            }
            observations[who] = Some(row);
        }
        let steps = order
            .into_iter()
            .rev()
            .map(|index| {
                if index < count {
                    let branches = graph[index]
                        .iter()
                        .filter(|&&node| Some(node) != upstream[index])
                        .copied()
                        .collect();
                    Step::Person { index, branches }
                } else {
                    Step::Family {
                        index,
                        family: index - count,
                        receiver: upstream[index].expect("visited family has a parent"),
                    }
                }
            })
            .collect();
        Ok(Self {
            target,
            families,
            observations,
            steps,
            messages: vec![ANY; graph.len()],
        })
    }

    pub(super) fn feasible(&mut self, marker: usize) -> u8 {
        for step in &self.steps {
            match step {
                Step::Person { index, branches } => {
                    let observed = match self.observations[*index].map(|row| row[marker]) {
                        Some(b'0') => 1,
                        Some(b'1') => 2,
                        Some(b'2') => 4,
                        _ => ANY,
                    };
                    self.messages[*index] = branches
                        .iter()
                        .fold(observed, |mask, &node| mask & self.messages[node]);
                }
                Step::Family {
                    index,
                    family,
                    receiver,
                } => {
                    self.messages[*index] =
                        self.families[*family].message(*receiver, &self.messages);
                }
            }
        }
        self.messages[self.target]
    }
}

impl Family {
    fn message(&self, receiver: usize, incoming: &[u8]) -> u8 {
        let available = |person| {
            if person == receiver {
                ANY
            } else {
                incoming[person]
            }
        };
        let mut allowed = 0;
        for (father, options) in OFFSPRING.iter().enumerate() {
            if available(self.father) & (1 << father) == 0 {
                continue;
            }
            for (mother, &possible) in options.iter().enumerate() {
                if available(self.mother) & (1 << mother) == 0 {
                    continue;
                }
                if self
                    .children
                    .iter()
                    .all(|&c| c == receiver || incoming[c] & possible != 0)
                {
                    allowed |= if self.father == receiver {
                        1 << father
                    } else if self.mother == receiver {
                        1 << mother
                    } else {
                        possible
                    };
                }
            }
        }
        allowed
    }
}
