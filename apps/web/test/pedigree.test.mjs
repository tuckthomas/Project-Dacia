import assert from 'node:assert/strict';
import test from 'node:test';
import { branchPeople, indexPeople, initialFocus, layoutBranch, parsePedigree } from '../src/pedigree.ts';

const pedigree = {
  synthetic: true,
  schema: 'test-fixture',
  persons: ['founder', 'focus', 'coparent', 'child-1', 'child-2', 'grandchild', 'unrelated'].map((id) => ({ id, label: id })),
  relationships: [
    ['founder', 'focus', 'biological'],
    ['focus', 'child-1', 'biological'],
    ['coparent', 'child-1', 'adoptive'],
    ['focus', 'child-2', 'biological'],
    ['coparent', 'child-2', 'adoptive'],
    ['child-1', 'grandchild', 'biological'],
  ].map(([parent_id, child_id, kind]) => ({ parent_id, child_id, kind })),
};

test('only the declared synthetic contract with valid person references is rendered', () => {
  assert.deepEqual(parsePedigree(pedigree), pedigree);
  assert.throws(() => parsePedigree({ ...pedigree, synthetic: false }), /Invalid synthetic pedigree/);
  assert.throws(() => parsePedigree({ ...pedigree, persons: [pedigree.persons[0], ...pedigree.persons] }), /Invalid synthetic profile/);
  assert.throws(() => parsePedigree({ ...pedigree, relationships: [{ parent_id: 'missing', child_id: 'focus', kind: 'biological' }] }), /Invalid synthetic relationship/);
  assert.deepEqual(parsePedigree({ ...pedigree, persons: [], relationships: [] }).persons, []);
});

test('one person can have multiple parent links and retain a co-parent when showing children', () => {
  const people = indexPeople(pedigree);
  assert.equal(initialFocus(people)?.id, 'focus');

  const open = branchPeople(people, 'focus', new Set(['focus']));
  assert.deepEqual(open, new Set(['focus', 'founder', 'coparent', 'child-1', 'child-2']));
  const layout = layoutBranch(people, open);
  assert.equal(layout.relationships.length, 5);
  assert.equal(layout.positions.get('focus').y, layout.positions.get('coparent').y);
  assert.ok(layout.positions.get('founder').y < layout.positions.get('focus').y);
  assert.ok(layout.positions.get('focus').y < layout.positions.get('child-1').y);

  const extended = branchPeople(people, 'focus', new Set(['focus', 'child-1']));
  assert.deepEqual(extended, new Set([...open, 'grandchild']));
  assert.deepEqual(branchPeople(people, 'focus', new Set()), new Set(['focus', 'founder']));
});

test('a circular branch cannot produce a misordered chart', () => {
  const people = indexPeople({
    ...pedigree,
    relationships: [...pedigree.relationships, { parent_id: 'child-1', child_id: 'focus', kind: 'adoptive' }],
  });
  const open = branchPeople(people, 'focus', new Set(['focus', 'child-1']));
  assert.equal(layoutBranch(people, open), undefined);
  assert.ok(layoutBranch(people, new Set(['focus', 'coparent', 'child-2']), 'focus'));
});

test('deep ancestor and descendant layouts place every generation in order', () => {
  const lineage = Array.from({ length: 10_000 }, (_, i) => ({ id: String(i), label: `Generation ${i}` }));
  const youngest = lineage.at(-1);
  const persons = [...lineage, { id: 'parent', label: 'Other parent' }, { id: 'grandparent', label: 'Other grandparent' }];
  const relationships = lineage.slice(1).map((child, i) => ({
    parent_id: lineage[i].id, child_id: child.id, kind: 'biological',
  }));
  // The second grandparent side requests the upward layout when the youngest is focused.
  relationships.push(
    { parent_id: 'grandparent', child_id: 'parent', kind: 'biological' },
    { parent_id: 'parent', child_id: youngest.id, kind: 'biological' },
  );
  const people = indexPeople({ ...pedigree, persons, relationships });
  const included = new Set(people.keys());
  for (const focus of [lineage[0], youngest]) {
    const layout = layoutBranch(people, included, focus.id);
    assert.equal(layout.positions.size, persons.length);
    assert.equal(layout.relationships.length, relationships.length);
    const firstY = layout.positions.get(lineage[0].id).y;
    const generationHeight = layout.positions.get(lineage[1].id).y - firstY;
    assert.ok(generationHeight > 0);
    for (const [i, person] of lineage.entries()) {
      assert.equal(layout.positions.get(person.id).y, firstY + i * generationHeight);
    }
  }
});

test('a two-sided family keeps shared ancestors and places sibling branches on their own sides', () => {
  const pairs = [
    ['shared', 'left'], ['shared', 'right'], ['left', 'focus'], ['right', 'focus'],
    ['left', 'sibling'], ['right', 'sibling'], ['other-parent', 'partner'],
    ['other-parent', 'partner-sibling'], ['focus', 'child'], ['partner', 'child'],
  ];
  const persons = [...new Set(pairs.flat()), 'disconnected'].map((id) => ({ id, label: id }));
  const relationships = pairs.map(([parent_id, child_id]) => ({ parent_id, child_id, kind: 'biological' }));
  relationships.push({ parent_id: 'partner', child_id: 'child', kind: 'adoptive' });
  const people = indexPeople({ ...pedigree, persons, relationships });
  const layout = layoutBranch(people, new Set(people.keys()), 'focus');
  const at = (id) => layout.positions.get(id);

  assert.equal(layout.positions.size, persons.length);
  assert.equal(layout.relationships.length, relationships.length);
  assert.equal((at('left').x + at('right').x) / 2, at('focus').x);
  assert.ok(at('shared').y < at('left').y);
  assert.ok(at('sibling').x < at('focus').x);
  assert.ok(at('partner-sibling').x > at('partner').x);
  assert.ok(at('disconnected').x > at('partner-sibling').x);
  assert.ok(layout.segments.some((s) => s.dashed && s.x2 === at('child').x && s.y2 === at('child').y));
});
