import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { checkReadability, inspectSource } from '../tools/readability.ts';

test('new styles, components and vector labels must use shared type roles', () => {
  for (const [file, source] of [
    ['src/future.css', '@media(max-width:30rem){.note{font-size:12px}}'],
    ['src/future.css', '.note{font:600 .75rem/1.4 system-ui}'],
    ['src/future.css', '.note{font-size:clamp(.8rem,2vw,1.4rem)}'],
    ['src/future.tsx', '<input style={{fontSize: 12}} />'],
    ['src/future.tsx', '<div style={{"--text-body": "12px"}} />'],
    ['src/future.tsx', 'heading.style.fontSize = "12px"'],
    ['src/future.tsx', 'node.style.setProperty("--text-note", "12px")'],
    ['src/future.tsx', '<text fontSize="12">Label</text>'],
    ['src/future.tsx', '<button className="lg:text-xs"/>'],
    ['src/future.tsx', '<span className="text-[13px]"/>'],
    ['public/map.svg', '<text font-size="12">Place</text>'],
    ['src/future.css', '.widget{--text-body: .75rem}'],
  ]) assert.ok(inspectSource(file, source).length, source);
  assert.deepEqual(inspectSource('src/future.css', '.note{font-size:var(--text-note)}'), []);
  assert.deepEqual(inspectSource('src/future.tsx', '<input style={{fontSize: "var(--text-control)"}}/>'), []);
});

test('a future feature directory is covered before its screen has a browser test', t => {
  const root = mkdtempSync(join(tmpdir(), 'dacia-ui-'));
  t.after(() => rmSync(root, {recursive: true, force: true}));
  mkdirSync(join(root, 'src'));
  mkdirSync(join(root, 'features'));
  writeFileSync(join(root, 'src/styles.css'), readFileSync(new URL('../src/styles.css', import.meta.url)));
  writeFileSync(join(root, 'features/next.tsx'), '<span style={{ fontSize: 10 }} />');
  assert.throws(() => checkReadability(root), /features\/next\.tsx/);
});

test('lowering the shared minimum or flattening the hierarchy fails the guard', () => {
  const sheet = readFileSync(new URL('../src/styles.css', import.meta.url), 'utf8');
  assert.deepEqual(inspectSource('src/styles.css', sheet), []);
  for (const [role, bad] of [['note', '.75rem'], ['section', '1.5rem']]) {
    const change = sheet.replace(new RegExp(`--text-${role}: [\\d.]+rem`), `--text-${role}: ${bad}`);
    assert.ok(inspectSource('src/styles.css', change).length);
  }
});
