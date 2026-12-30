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

export function splitPersonLabel(label: string): { name: string; year?: string } {
  const match = /^(.+?)\s*\((\d{3,4}(?:\s*[–-]\s*\d{3,4})?)\)\s*$/.exec(label.trim());
  if (!match) return { name: label.trim() };
  return { name: match[1].trim(), year: match[2].trim() };
}

export function partnersOf(person: IndexedPerson, people: PeopleIndex): IndexedPerson[] {
  const seen = new Set<string>();
  const partners: IndexedPerson[] = [];
  for (const childEdge of person.children) {
    const child = people.get(childEdge.child_id);
    if (!child) continue;
    for (const parentEdge of child.parents) {
      if (parentEdge.parent_id === person.id || seen.has(parentEdge.parent_id)) continue;
      seen.add(parentEdge.parent_id);
      const partner = people.get(parentEdge.parent_id);
      if (partner) partners.push(partner);
    }
  }
  return partners.sort((a, b) => a.order - b.order);
}

export function siblingsOf(person: IndexedPerson, people: PeopleIndex): IndexedPerson[] {
  const seen = new Set<string>([person.id]);
  const siblings: IndexedPerson[] = [];
  for (const parentEdge of person.parents) {
    const parent = people.get(parentEdge.parent_id);
    if (!parent) continue;
    for (const childEdge of parent.children) {
      if (seen.has(childEdge.child_id)) continue;
      seen.add(childEdge.child_id);
      const sibling = people.get(childEdge.child_id);
      if (sibling) siblings.push(sibling);
    }
  }
  return siblings.sort((a, b) => a.order - b.order);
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

export interface LineSegment {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  dashed: boolean;
  union?: boolean;
}

export interface TreeLayout {
  nodes: IndexedPerson[];
  relationships: Relationship[];
  width: number;
  height: number;
  positions: Map<string, Position>;
  segments: LineSegment[];
}

export const nodeWidth = 264;
export const nodeHeight = 108;
export const topPadding = 48;
const coupleGap = 36;
const siblingGap = 36;
const rowSpacing = 188;

function hasCycle(people: PeopleIndex, nodes: IndexedPerson[], included: ReadonlySet<string>): boolean {
  const incoming = new Map<string, number>();
  const queue: IndexedPerson[] = [];
  for (const person of nodes) {
    let count = 0;
    for (const edge of person.parents) {
      if (included.has(edge.parent_id)) count += 1;
    }
    incoming.set(person.id, count);
    if (count === 0) queue.push(person);
  }
  for (let i = 0; i < queue.length; i += 1) {
    for (const edge of queue[i].children) {
      const count = incoming.get(edge.child_id);
      if (count === undefined) continue;
      incoming.set(edge.child_id, count - 1);
      if (count === 1) queue.push(people.get(edge.child_id)!);
    }
  }
  return queue.length !== nodes.length;
}

export function layoutBranch(people: PeopleIndex, included: ReadonlySet<string>, focusId?: string): TreeLayout | undefined {
  return layoutFamilyTree(people, included, focusId);
}

interface DescendantBranch {
  person: IndexedPerson;
  partner?: IndexedPerson;
  children: DescendantBranch[];
  offsetX: number;
  centerX: number;
  minX: number;
  maxX: number;
}

interface AncestorBranch {
  person: IndexedPerson;
  parents: AncestorBranch[];
  cardX: number;
  ancestorX: number;
  minX: number;
  maxX: number;
}

const coupleOffset = (nodeWidth + coupleGap) / 2;

function fitCanvas(positions: Map<string, Position>, bottomPadding: number, segments: LineSegment[] = []) {
  let left = Infinity;
  let right = -Infinity;
  let top = Infinity;
  let bottom = -Infinity;
  for (const { x, y } of positions.values()) {
    left = Math.min(left, x);
    right = Math.max(right, x);
    top = Math.min(top, y);
    bottom = Math.max(bottom, y);
  }
  left -= nodeWidth / 2 + 48;
  right += nodeWidth / 2 + 48;
  top -= topPadding;
  bottom += nodeHeight + bottomPadding;

  for (const pos of positions.values()) {
    pos.x -= left;
    pos.y -= top;
  }
  for (const segment of segments) {
    segment.x1 -= left;
    segment.x2 -= left;
    segment.y1 -= top;
    segment.y2 -= top;
  }
  return { width: Math.max(640, right - left), height: Math.max(420, bottom - top) };
}

// Compute each union's vertical parent-child and marriage connector segments from placed coordinates.
function buildSegments(
  people: PeopleIndex,
  nodes: IndexedPerson[],
  included: ReadonlySet<string>,
  positions: Map<string, Position>,
): LineSegment[] {
  const segments: LineSegment[] = [];
  const unions = new Map<string, { parents: string[]; children: { pos: Position; dashed: boolean }[] }>();

  for (const child of nodes) {
    const pos = positions.get(child.id);
    if (!pos || !child.parents.length) continue;
    const parents = new Set<string>();
    let dashed = false;
    for (const edge of child.parents) {
      if (!included.has(edge.parent_id)) continue;
      parents.add(edge.parent_id);
      if (edge.kind.toLowerCase() !== 'biological') dashed = true;
    }
    if (!parents.size) continue;
    const parentIds = [...parents].sort((a, b) => (people.get(a)?.order ?? 0) - (people.get(b)?.order ?? 0));
    const key = parentIds.join('+');
    let union = unions.get(key);
    if (!union) {
      union = { parents: parentIds, children: [] };
      unions.set(key, union);
    }
    union.children.push({ pos, dashed });
  }

  const drawnPairs = new Set<string>();
  const usedRailYs = new Map<number, { minX: number; maxX: number }[]>();

  function allocRailY(baseY: number, minX: number, maxX: number): number {
    let y = baseY;
    for (let step = 0; step < 8; step += 1) {
      const existing = usedRailYs.get(y) ?? [];
      // Occupied spans at this height are disjoint. Only the first span ending
      // within reach of the new one can block its insertion.
      let low = 0;
      let high = existing.length;
      while (low < high) {
        const mid = Math.floor((low + high) / 2);
        if (existing[mid].maxX + 8 < minX) low = mid + 1;
        else high = mid;
      }
      if (low === existing.length || maxX + 8 < existing[low].minX) {
        existing.splice(low, 0, { minX, maxX });
        usedRailYs.set(y, existing);
        return y;
      }
      y += step % 2 === 0 ? 10 : -18;
    }
    return baseY;
  }

  for (const union of unions.values()) {
    const parentPositions = union.parents
      .flatMap((id) => {
        const pos = positions.get(id);
        return pos ? [{ id, pos }] : [];
      })
      .sort((a, b) => a.pos.x - b.pos.x);
    if (parentPositions.length === 0) continue;

    let originX: number;
    let originY: number;

    if (parentPositions.length >= 2) {
      const left = parentPositions[0];
      const right = parentPositions[parentPositions.length - 1];
      const pairKey = [left.id, right.id].sort().join('+');
      const midY = left.pos.y + nodeHeight / 2;
      if (Math.abs(left.pos.y - right.pos.y) < 4) {
        if (!drawnPairs.has(pairKey)) {
          drawnPairs.add(pairKey);
          segments.push({
            x1: left.pos.x + nodeWidth / 2,
            y1: midY,
            x2: right.pos.x - nodeWidth / 2,
            y2: midY,
            dashed: false,
            union: true,
          });
        }
        originX = (left.pos.x + right.pos.x) / 2;
        originY = midY;
      } else {
        originX = left.pos.x;
        originY = left.pos.y + nodeHeight;
      }
    } else {
      originX = parentPositions[0].pos.x;
      originY = parentPositions[0].pos.y + nodeHeight;
    }

    let parentBottomY = -Infinity;
    for (const { pos } of parentPositions) parentBottomY = Math.max(parentBottomY, pos.y + nodeHeight);
    let minChildY = Infinity;
    let minX = originX;
    let maxX = originX;
    for (const { pos } of union.children) {
      minChildY = Math.min(minChildY, pos.y);
      minX = Math.min(minX, pos.x);
      maxX = Math.max(maxX, pos.x);
    }
    const baseRailY = Math.round(parentBottomY + Math.max(24, (minChildY - parentBottomY) / 2));
    const railY = maxX > minX ? allocRailY(baseRailY, minX, maxX) : baseRailY;

    segments.push({ x1: originX, y1: originY, x2: originX, y2: railY, dashed: false });
    if (maxX > minX) {
      segments.push({ x1: minX, y1: railY, x2: maxX, y2: railY, dashed: false });
    }
    for (const child of union.children) {
      segments.push({ x1: child.pos.x, y1: railY, x2: child.pos.x, y2: child.pos.y, dashed: child.dashed });
    }
  }

  return segments;
}

export function layoutFamilyTree(people: PeopleIndex, included: ReadonlySet<string>, focusId?: string): TreeLayout | undefined {
  const nodes: IndexedPerson[] = [];
  const relationships: Relationship[] = [];
  for (const id of included) {
    const person = people.get(id);
    if (!person) continue;
    nodes.push(person);
    for (const edge of person.children) {
      if (included.has(edge.child_id)) relationships.push(edge);
    }
  }

  if (nodes.length === 0) {
    return { nodes, relationships, width: 640, height: 400, positions: new Map(), segments: [] };
  }
  if (hasCycle(people, nodes, included)) return undefined;

  const placed = new Set<string>();
  const positions = new Map<string, Position>();

  function availableParents(person: IndexedPerson) {
    const parents: IndexedPerson[] = [];
    for (const edge of person.parents) {
      if (!included.has(edge.parent_id) || placed.has(edge.parent_id)) continue;
      const parent = people.get(edge.parent_id);
      if (parent) parents.push(parent);
      if (parents.length === 2) break;
    }
    return parents;
  }

  function highestUnplacedAncestor(person: IndexedPerson) {
    let root = person;
    let parent = availableParents(root)[0];
    while (parent) {
      root = parent;
      parent = availableParents(root)[0];
    }
    return root;
  }

  function descendantFrame(person: IndexedPerson, partner?: IndexedPerson) {
    placed.add(person.id);
    partner ??= partnersOf(person, people).find((p) => included.has(p.id) && !placed.has(p.id));
    if (partner) placed.add(partner.id);
    const halfWidth = partner ? nodeWidth + coupleGap / 2 : nodeWidth / 2;
    const branch: DescendantBranch = {
      person, partner, children: [], offsetX: 0, centerX: 0, minX: -halfWidth, maxX: halfWidth,
    };
    const edges = partner ? [...person.children, ...partner.children] : person.children;
    return { branch, edges, nextChild: 0 };
  }

  // Claim people depth-first so a shared descendant belongs to the same branch
  // regardless of how many other paths reach them. Measure children before parents.
  function measureDescendants(person: IndexedPerson, partner?: IndexedPerson) {
    const root = descendantFrame(person, partner);
    const stack = [root];
    while (stack.length) {
      const frame = stack[stack.length - 1];
      if (frame.nextChild < frame.edges.length) {
        const id = frame.edges[frame.nextChild++].child_id;
        if (!included.has(id) || placed.has(id)) continue;
        const child = people.get(id);
        if (child) {
          const next = descendantFrame(child);
          frame.branch.children.push(next.branch);
          stack.push(next);
        }
        continue;
      }

      stack.pop();
      const branch = frame.branch;
      const { children } = branch;
      if (!children.length) continue;
      let cursor = 0;
      for (const child of children) {
        child.offsetX = cursor - child.minX;
        cursor = child.offsetX + child.maxX + siblingGap;
      }
      const first = children[0];
      const last = children[children.length - 1];
      branch.centerX = (first.offsetX + first.centerX + last.offsetX + last.centerX) / 2;
      branch.minX = Math.min(0, branch.centerX + branch.minX);
      branch.maxX = Math.max(cursor - siblingGap, branch.centerX + branch.maxX);
    }
    return root.branch;
  }

  function placeDescendants(root: DescendantBranch, x = 0) {
    const stack = [{ branch: root, x, y: 0, nextChild: 0 }];
    while (stack.length) {
      const frame = stack[stack.length - 1];
      const { branch } = frame;
      if (frame.nextChild < branch.children.length) {
        const child = branch.children[frame.nextChild++];
        stack.push({ branch: child, x: frame.x + child.offsetX, y: frame.y + rowSpacing, nextChild: 0 });
        continue;
      }
      const center = frame.x + branch.centerX;
      const offset = branch.partner ? coupleOffset : 0;
      positions.set(branch.person.id, { x: center - offset, y: frame.y });
      if (branch.partner) positions.set(branch.partner.id, { x: center + offset, y: frame.y });
      stack.pop();
    }
  }

  function ancestorBranch(person: IndexedPerson): AncestorBranch {
    return { person, parents: [], cardX: 0, ancestorX: 0, minX: -nodeWidth / 2, maxX: nodeWidth / 2 };
  }

  function placeAncestors(person: IndexedPerson, parents: IndexedPerson[], centerX: number, keepLeftBranchFixed: boolean) {
    const root = ancestorBranch(person);
    const pending = [root];
    const branches: AncestorBranch[] = [];
    while (pending.length) {
      const branch = pending.pop()!;
      branches.push(branch);
      // Reserve both parents before following either side of a shared ancestry.
      const nextParents = branch === root ? parents : availableParents(branch.person);
      branch.parents = nextParents.map(ancestorBranch);
      for (const parent of nextParents) placed.add(parent.id);
      for (let i = branch.parents.length - 1; i >= 0; i--) pending.push(branch.parents[i]);
    }

    for (let i = branches.length - 1; i >= 0; i--) {
      const branch = branches[i];
      const [left, right] = branch.parents;
      if (!left) continue;
      if (!right) {
        branch.minX = left.minX;
        branch.maxX = left.maxX;
        continue;
      }

      // Parent cards stay together. Only the generations above them move apart.
      left.cardX = left.ancestorX = -coupleOffset;
      right.cardX = right.ancestorX = coupleOffset;
      if (left.parents.length && right.parents.length) {
        const overlap = Math.max(0, left.ancestorX + left.maxX + coupleGap - (right.ancestorX + right.minX));
        const shiftLeft = branch === root && keepLeftBranchFixed ? 0 : overlap / 2;
        left.ancestorX -= shiftLeft;
        right.ancestorX += overlap - shiftLeft;
      }
      branch.minX = Math.min(left.cardX - nodeWidth / 2, left.ancestorX + left.minX);
      branch.maxX = Math.max(right.cardX + nodeWidth / 2, right.ancestorX + right.maxX);
    }

    const stack = [{ branch: root, x: centerX, y: 0 }];
    while (stack.length) {
      const { branch, x, y } = stack.pop()!;
      const parentY = y - rowSpacing;
      for (const parent of branch.parents) {
        positions.set(parent.person.id, { x: x + parent.cardX, y: parentY });
      }
      for (let i = branch.parents.length - 1; i >= 0; i--) {
        const parent = branch.parents[i];
        stack.push({ branch: parent, x: x + parent.ancestorX, y: parentY });
      }
    }
  }

  function siblingIds(person: IndexedPerson, parents: IndexedPerson[]) {
    const ids = new Set<string>();
    for (const parent of parents) {
      for (const { child_id } of parent.children) {
        if (child_id !== person.id && included.has(child_id) && !placed.has(child_id)) ids.add(child_id);
      }
    }
    return [...ids];
  }

  const focalPerson = (focusId ? people.get(focusId) : undefined) ?? initialFocus(people) ?? nodes[0];
  const partners = partnersOf(focalPerson, people).filter((p) => included.has(p.id));
  const partnerHasAncestors = partners.some((p) => p.parents.some((e) => included.has(e.parent_id)));
  const focalIncludedParents = focalPerson.parents.filter((e) => included.has(e.parent_id));
  const focalHasGrandparentsOnEachSide = focalIncludedParents.length >= 2 && focalIncludedParents.every((e) =>
    people.get(e.parent_id)?.parents.some((pe) => included.has(pe.parent_id)));

  if (!partnerHasAncestors && !focalHasGrandparentsOnEachSide) {
    placeDescendants(measureDescendants(highestUnplacedAncestor(focalPerson)));
  } else {
    const partner = partners[0];
    const center = measureDescendants(focalPerson, partner);
    placeDescendants(center);

    const focalParents = availableParents(focalPerson);
    if (focalParents.length) {
      let leftEdge = center.minX - siblingGap;
      for (const id of siblingIds(focalPerson, focalParents).reverse()) {
        const sibling = people.get(id);
        if (!sibling || placed.has(id)) continue;
        const branch = measureDescendants(sibling);
        const x = leftEdge - branch.maxX;
        placeDescendants(branch, x);
        leftEdge = x + branch.minX - siblingGap;
      }
      placeAncestors(focalPerson, focalParents, positions.get(focalPerson.id)!.x, false);
    }

    const partnerParents = partner ? availableParents(partner) : [];
    if (partner && partnerParents.length) {
      const partnerX = positions.get(partner.id)!.x;
      let rightmostSibling = partnerX;
      let rightEdge = center.maxX + siblingGap;
      for (const id of siblingIds(partner, partnerParents)) {
        const sibling = people.get(id);
        if (!sibling || placed.has(id)) continue;
        const branch = measureDescendants(sibling);
        const x = rightEdge - branch.minX;
        placeDescendants(branch, x);
        rightmostSibling = Math.max(rightmostSibling, x + branch.centerX);
        rightEdge = x + branch.maxX + siblingGap;
      }

      let ancestorRight = -Infinity;
      for (const pos of positions.values()) {
        if (pos.y === -rowSpacing || pos.y === -2 * rowSpacing) {
          ancestorRight = Math.max(ancestorRight, pos.x + nodeWidth / 2);
        }
      }
      const parentOffset = partnerParents.length === 2 ? coupleOffset : 0;
      const centerX = Math.max((partnerX + rightmostSibling) / 2, ancestorRight + coupleGap + nodeWidth / 2 + parentOffset);
      placeAncestors(partner, partnerParents, centerX, true);
    }
  }

  // Disconnected components start beyond the rightmost card already on the canvas.
  let rightEdge = -Infinity;
  for (const pos of positions.values()) rightEdge = Math.max(rightEdge, pos.x + nodeWidth / 2);
  for (const node of nodes) {
    if (placed.has(node.id)) continue;
    const branch = measureDescendants(highestUnplacedAncestor(node));
    const x = rightEdge + siblingGap * 2 - branch.minX;
    placeDescendants(branch, x);
    rightEdge = x + branch.maxX;
  }

  const size = fitCanvas(positions, 64);
  return { nodes, relationships, ...size, positions, segments: buildSegments(people, nodes, included, positions) };
}

// Classic Ancestry-style horizontal pedigree chart:
// Focus person on the left (with partner & children quick-strip), parents to the right,
// grandparents further right, connected by crisp pedigree brackets.
export function layoutPedigreeChart(people: PeopleIndex, focusId: string): TreeLayout | undefined {
  const focus = people.get(focusId);
  if (!focus) return undefined;

  const positions = new Map<string, Position>();
  const includedNodes = new Map<string, IndexedPerson>();
  const segments: LineSegment[] = [];
  const relationships: Relationship[] = [];
  const colStep = nodeWidth + 72;
  const maxGenerations = 4;

  interface PedigreeSlot {
    person: IndexedPerson;
    parents: PedigreeSlot[];
    leafSpan: number;
    x: number;
    y: number;
    dashedFromChild?: boolean;
  }

  const visitedAncestors = new Set<string>();

  function buildAncestorSlot(person: IndexedPerson, gen: number): PedigreeSlot {
    visitedAncestors.add(person.id);
    if (gen >= maxGenerations) {
      return { person, parents: [], leafSpan: 1, x: 0, y: 0 };
    }
    const parentEdges = person.parents
      .flatMap((edge) => {
        const parent = people.get(edge.parent_id);
        return parent && !visitedAncestors.has(parent.id) ? [{ edge, parent }] : [];
      })
      .slice(0, 2);

    const parents = parentEdges.map(({ edge, parent }) => {
      relationships.push(edge);
      const slot = buildAncestorSlot(parent, gen + 1);
      slot.dashedFromChild = edge.kind.toLowerCase() !== 'biological';
      return slot;
    });

    const leafSpan = parents.length === 0 ? 1 : parents.reduce((sum, p) => sum + p.leafSpan, 0);
    return { person, parents, leafSpan, x: 0, y: 0 };
  }

  const rootSlot = buildAncestorSlot(focus, 0);
  const leafHeight = nodeHeight + 28;
  const totalAncestorHeight = Math.max(1, rootSlot.leafSpan) * leafHeight;

  function placeAncestorSlot(slot: PedigreeSlot, gen: number, topY: number, spanHeight: number) {
    const y = topY + spanHeight / 2 - nodeHeight / 2;
    const x = 48 + nodeWidth / 2 + gen * colStep;
    slot.x = x;
    slot.y = y;
    includedNodes.set(slot.person.id, slot.person);
    positions.set(slot.person.id, { x, y });

    if (slot.parents.length === 0) return;
    let cursorY = topY;
    const childRightX = x + nodeWidth / 2;
    const childMidY = y + nodeHeight / 2;
    const branchX = childRightX + 34;

    if (slot.parents.length === 1) {
      const parentSlot = slot.parents[0];
      placeAncestorSlot(parentSlot, gen + 1, topY, spanHeight);
      const pLeftX = parentSlot.x - nodeWidth / 2;
      const pMidY = parentSlot.y + nodeHeight / 2;
      segments.push({ x1: childRightX, y1: childMidY, x2: pLeftX, y2: pMidY, dashed: Boolean(parentSlot.dashedFromChild) });
      return;
    }

    segments.push({ x1: childRightX, y1: childMidY, x2: branchX, y2: childMidY, dashed: false });

    const parentMidYs: number[] = [];
    for (const parentSlot of slot.parents) {
      const h = (parentSlot.leafSpan / slot.leafSpan) * spanHeight;
      placeAncestorSlot(parentSlot, gen + 1, cursorY, h);
      const pLeftX = parentSlot.x - nodeWidth / 2;
      const pMidY = parentSlot.y + nodeHeight / 2;
      parentMidYs.push(pMidY);
      segments.push({ x1: branchX, y1: pMidY, x2: pLeftX, y2: pMidY, dashed: Boolean(parentSlot.dashedFromChild) });
      cursorY += h;
    }

    if (parentMidYs.length >= 2) {
      segments.push({
        x1: branchX,
        y1: Math.min(...parentMidYs),
        x2: branchX,
        y2: Math.max(...parentMidYs),
        dashed: false,
      });
    }
  }

  placeAncestorSlot(rootSlot, 0, topPadding, totalAncestorHeight);
  const rootX = rootSlot.x;
  let cursorY = Math.max(rootSlot.y + nodeHeight + 48, topPadding + totalAncestorHeight + 24);
  for (const partner of partnersOf(focus, people)) {
    if (positions.has(partner.id)) continue;
    includedNodes.set(partner.id, partner);
    positions.set(partner.id, { x: rootX, y: cursorY });
    segments.push({ x1: rootX, y1: rootSlot.y + nodeHeight, x2: rootX, y2: cursorY, dashed: false, union: true });
    cursorY += nodeHeight + 24;
  }

  const railX = rootX - nodeWidth / 2 - 22;
  const startY = rootSlot.y + nodeHeight / 2;
  let lastChildMidY = startY;
  for (const edge of focus.children) {
    const child = people.get(edge.child_id);
    if (!child || positions.has(child.id)) continue;
    relationships.push(edge);
    includedNodes.set(child.id, child);
    positions.set(child.id, { x: rootX, y: cursorY });
    lastChildMidY = cursorY + nodeHeight / 2;
    segments.push({
      x1: railX, y1: lastChildMidY, x2: rootX - nodeWidth / 2, y2: lastChildMidY,
      dashed: edge.kind.toLowerCase() !== 'biological',
    });
    cursorY += nodeHeight + 22;
  }
  if (lastChildMidY > startY) {
    segments.push({ x1: railX, y1: startY, x2: rootX - nodeWidth / 2, y2: startY, dashed: false });
    segments.push({ x1: railX, y1: startY, x2: railX, y2: lastChildMidY, dashed: false });
  }

  return {
    nodes: [...includedNodes.values()],
    relationships,
    ...fitCanvas(positions, 48, segments),
    positions,
    segments,
  };
}

export function relationshipLabel(kind: string) {
  const words = kind.replace(/[_-]+/g, ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}
