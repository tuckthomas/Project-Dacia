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
});
