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

test('micro-font classes fail in JSX literals, templates, helpers and responsive variants', () => {
  for (const utility of ['text-xs', 'text-[10px]', 'text-[11px]', 'text-[12px]', 'text-[13px]']) {
    for (const source of [
      `<span className="${utility}"/>`,
      `<span className={\`md:hover:${utility} \${active ? 'selected' : ''}\`}/>`,
      `<span className={classes('flex', active && '${utility}')}/>`,
    ]) assert.match(inspectSource('src/future.tsx', source).join('\n'), /font-size utility/, source);
  }
  assert.deepEqual(inspectSource('src/future.tsx', '// text-xs is forbidden\n<Text variant="label">Count</Text>'), []);
  for (const source of [
    '<span className={`text-${small ? "xs" : "sm"}`}>Label</span>',
    '<span className={"text-" + "xs"}>Label</span>',
    '<span className={`text-[${12}px]`}>Label</span>',
    '<span className={`text-${size}`}>Label</span>',
  ]) assert.match(inspectSource('src/future.tsx', source).join('\n'), /font-size utility/, source);
});

test('static tinted pills and nested bordered cards fail the source guard', () => {
  for (const source of [
    '<span className="rounded-full bg-green-100">Metadata</span>',
    '<div className={`rounded-full ${active ? "bg-green-100" : "bg-slate-100"}`}>Metadata</div>',
    '<Surface><div><Surface>Nested</Surface></div></Surface>',
    '<Surface><Surface variant={active ? "inset" : "section"}>Nested</Surface></Surface>',
    '<div className="rounded border"><section className="border-2 rounded">Nested</section></div>',
    '<section style={{border:"1px solid green"}}><div style={{borderWidth:1}}>Nested</div></section>',
  ]) assert.ok(inspectSource('src/future.tsx', source).length, source);
  for (const source of [
    '<Surface><Surface variant="inset">Content</Surface></Surface>',
    '<Surface><button className="border">Action</button></Surface>',
    '<Surface><div className="border-t">Divider</div></Surface>',
    '<Surface><div className="border-0">Borderless</div></Surface>',
    '<Text variant="label">Static metadata</Text>',
    '<ActionTag label="Filter" onRemove={() => remove()}/>',
    '<button className="rounded-full bg-green-100" onClick={() => filter()}>Filter</button>',
    '<a className="rounded-full bg-green-100" href="/reports">Reports</a>',
    '<span aria-hidden="true" className="rounded-full bg-green-100">AB</span>',
    '<Surface><dialog open><Surface>Dialog content</Surface></dialog></Surface>',
    '<Surface><div popover><Surface>Popover content</Surface></div></Surface>',
  ]) assert.deepEqual(inspectSource('src/future.tsx', source), [], source);
});

test('a forbidden pattern in an unimported feature blocks the build check', t => {
  const root = mkdtempSync(join(tmpdir(), 'dacia-pattern-'));
  t.after(() => rmSync(root, {recursive:true, force:true}));
  mkdirSync(join(root, 'src'));
  mkdirSync(join(root, 'features'));
  writeFileSync(join(root, 'src/styles.css'), readFileSync(new URL('../src/styles.css', import.meta.url)));
  writeFileSync(join(root, 'features/new.tsx'), '<span className="rounded-full bg-green-100">Static</span>');
  assert.throws(() => checkReadability(root), /features\/new\.tsx:1.*pill/);
});
