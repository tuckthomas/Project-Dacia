export interface Person {
  id: string;
  label: string;
}

export interface Relationship {
  parent_id: string;
  child_id: string;
  kind: string;
}

export interface Pedigree {
  schema: string;
  synthetic: true;
  persons: Person[];
  relationships: Relationship[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isText(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}

export function parsePedigree(value: unknown): Pedigree {
  if (!isRecord(value) || value.synthetic !== true || !isText(value.schema)
    || !Array.isArray(value.persons) || !Array.isArray(value.relationships)) {
    throw new Error('Invalid synthetic pedigree');
  }

  const ids = new Set<string>();
  const persons = value.persons.map((person: unknown) => {
    if (!isRecord(person) || !isText(person.id) || !isText(person.label) || ids.has(person.id)) {
      throw new Error('Invalid synthetic profile');
    }
    ids.add(person.id);
    return { id: person.id, label: person.label };
  });

  const keys = new Set<string>();
  const relationships = value.relationships.map((edge: unknown) => {
    if (!isRecord(edge) || !isText(edge.parent_id) || !isText(edge.child_id)
      || !isText(edge.kind) || !ids.has(edge.parent_id) || !ids.has(edge.child_id)
      || edge.parent_id === edge.child_id) {
      throw new Error('Invalid synthetic relationship');
    }
    const key = JSON.stringify([edge.parent_id, edge.child_id, edge.kind]);
    if (keys.has(key)) throw new Error('Duplicate synthetic relationship');
    keys.add(key);
    return { parent_id: edge.parent_id, child_id: edge.child_id, kind: edge.kind };
  });

  return { schema: value.schema, synthetic: true, persons, relationships };
}

export async function loadPedigree(signal: AbortSignal): Promise<Pedigree> {
  const response = await fetch('/api/v1/demo/pedigree', { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('Pedigree request failed');
  return parsePedigree(await response.json());
}

export interface IndexedPerson extends Person {
  parents: Relationship[];
  children: Relationship[];
  order: number;
}

export type PeopleIndex = Map<string, IndexedPerson>;

export function indexPeople(pedigree: Pedigree): PeopleIndex {
  const people: PeopleIndex = new Map(pedigree.persons.map((person, order) => [
    person.id, { ...person, parents: [], children: [], order },
  ]));

  for (const edge of pedigree.relationships) {
    people.get(edge.parent_id)?.children.push(edge);
    people.get(edge.child_id)?.parents.push(edge);
  }

  return people;
}

export function initialFocus(people: PeopleIndex): IndexedPerson | undefined {
  let focus: IndexedPerson | undefined;
  let mostChildren = -1;

  for (const person of people.values()) {
    const childCount = new Set(person.children.map((edge) => edge.child_id)).size;
    if (childCount > mostChildren) {
      mostChildren = childCount;
      focus = person;
    }
  }

  return focus;
}

export function branchPeople(people: PeopleIndex, focusId: string, expanded: ReadonlySet<string>) {
  const included = new Set<string>();
  const visitedChildren = new Set<string>();
  const childrenToVisit = [focusId];
  const branchesToVisit: string[] = [];

  function include(id: string) {
    if (included.has(id)) return;
    included.add(id);
    if (expanded.has(id)) branchesToVisit.push(id);
  }

  while (childrenToVisit.length || branchesToVisit.length) {
    const childId = childrenToVisit.pop();
    if (childId !== undefined) {
      if (visitedChildren.has(childId)) continue;
      visitedChildren.add(childId);
      include(childId);
      for (const edge of people.get(childId)?.parents ?? []) include(edge.parent_id);
    } else {
      const branchId = branchesToVisit.pop();
      if (branchId === undefined) break;
      for (const edge of people.get(branchId)?.children ?? []) childrenToVisit.push(edge.child_id);
    }
  }

  return included;
}

export interface Position {
  x: number;
  y: number;
}

const nodeSpacing = 280;
const rowSpacing = 180;
export const nodeWidth = 248;
export const nodeHeight = 102;
export const topPadding = 40;

export function layoutBranch(people: PeopleIndex, included: ReadonlySet<string>, focusId?: string) {
  const nodes = [...included].flatMap((id) => people.get(id) ?? []);
  const relationships = nodes.flatMap((person) => person.children.filter(
    (edge) => included.has(edge.child_id),
  ));
  const incoming = new Map(nodes.map((person) => [
    person.id, person.parents.filter((edge) => included.has(edge.parent_id)).length,
  ]));
  const queue = nodes.filter((person) => incoming.get(person.id) === 0);
  const depths = new Map(queue.map((person) => [person.id, 0]));

  for (const person of queue) {
    const depth = depths.get(person.id) ?? 0;
    for (const edge of person.children) {
      const count = incoming.get(edge.child_id);
      if (count === undefined) continue;
      depths.set(edge.child_id, Math.max(depth + 1, depths.get(edge.child_id) ?? 0));
      incoming.set(edge.child_id, count - 1);
      const child = people.get(edge.child_id);
      if (child && count === 1) queue.push(child);
    }
  }

  if (queue.length !== nodes.length) return undefined;

  // Place a parent with no further visible ancestry alongside the child's other
  // parents where the visible edges allow it.
  for (const person of queue.reverse()) {
    const childDepths = person.children.flatMap((edge) => depths.get(edge.child_id) ?? []);
    if (childDepths.length > 0) depths.set(person.id, Math.min(...childDepths) - 1);
  }

  const rows: IndexedPerson[][] = [];
  for (const person of nodes) (rows[depths.get(person.id) ?? 0] ??= []).push(person);

  const widestRow = rows.reduce((widest, row) => Math.max(widest, row.length), 1);
  const width = Math.max(550, widestRow * nodeSpacing + 48);
  const height = topPadding + (rows.length - 1) * rowSpacing + nodeHeight + 75;
  const positions = new Map<string, Position>();

  function familyCenter(person: IndexedPerson) {
    const placedParents = person.parents.flatMap((edge) => positions.get(edge.parent_id)?.x ?? []);
    return placedParents.length
      ? placedParents.reduce((sum, x) => sum + x, 0) / placedParents.length
      : width / 2;
  }

  rows.forEach((row, rowIndex) => {
    row.sort((a, b) => familyCenter(a) - familyCenter(b) || a.order - b.order);
    const startX = width / 2 - (row.length - 1) * nodeSpacing / 2;
    row.forEach((person, i) => positions.set(person.id, {
      x: startX + i * nodeSpacing,
      y: topPadding + rowIndex * rowSpacing,
    }));
  });

  // Keep the focal person's close relatives together across generations. Centering
  // each entire generation can otherwise place both parents several screens away.
  if (focusId && included.has(focusId)) {
    const distances = new Map([[focusId, 0]]);
    const pending = [focusId];
    for (const id of pending) {
      const person = people.get(id)!;
      const next = distances.get(id)! + 1;
      const neighbors = [...person.parents.map(edge => edge.parent_id), ...person.children.map(edge => edge.child_id)];
      for (const neighbor of neighbors) {
        if (!included.has(neighbor) || distances.has(neighbor)) continue;
        distances.set(neighbor, next);
        pending.push(neighbor);
      }
    }
    let left = 0;
    let right = 0;
    for (const row of rows) {
      const closest = row.reduce((best, person) => Math.min(best, distances.get(person.id) ?? Infinity), Infinity);
      const near = row.filter(person => (distances.get(person.id) ?? Infinity) === closest);
      const first = row.indexOf(near[0]);
      const other = row.filter(person => (distances.get(person.id) ?? Infinity) !== closest);
      const ordered = [...other.slice(0, first), ...near, ...other.slice(first)];
      const center = first + (near.length - 1) / 2;
      ordered.forEach((person, index) => {
        const x = (index - center) * nodeSpacing;
        positions.get(person.id)!.x = x;
        left = Math.min(left, x);
        right = Math.max(right, x);
      });
    }
    const extent = Math.max(right - left + nodeWidth + 64, 550);
    const shift = (extent - (right - left)) / 2 - left;
    for (const position of positions.values()) position.x += shift;
    return { nodes: rows.flat(), relationships, width: extent, height, positions };
  }
  return { nodes: rows.flat(), relationships, width, height, positions };
}

export function relationshipLabel(kind: string) {
  const words = kind.replace(/[_-]+/g, ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}
