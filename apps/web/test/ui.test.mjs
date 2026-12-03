import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

test('text, surface and tag APIs reject size overrides and decorative tags', t => {
  const folder = mkdtempSync(fileURLToPath(new URL('./types-', import.meta.url)));
  t.after(() => rmSync(folder, {recursive:true, force:true}));
  const file = join(folder, 'primitives.tsx');
  writeFileSync(file, `import { Text, Surface, ActionTag } from '../../src/ui';
    const accepted = <Surface><Text as="p" variant="body">Body</Text><Text variant="label">Label</Text>
      <Text as="h2" variant="heading">Heading</Text><Text as="code" variant="mono">Code</Text>
      <Surface variant="inset">Group</Surface><ActionTag label="Filter" onClick={() => {}} />
      <ActionTag label="Filter" onRemove={() => {}} /></Surface>;
    // @ts-expect-error No small size escape hatch.
    const small = <Text size="xs">Small</Text>;
    // @ts-expect-error Only the four semantic typography variants exist.
    const micro = <Text variant="xs">Small</Text>;
    // @ts-expect-error Typography cannot be overridden with inline styles.
    const styled = <Text style={{fontSize:10}}>Small</Text>;
    // @ts-expect-error Tags need an actual action.
    const decoration = <ActionTag label="Static metadata" />;
    // @ts-expect-error Soft decorative variants do not exist.
    const soft = <ActionTag label="Filter" variant="soft" onClick={() => {}} />;
    // @ts-expect-error Surface variants are limited to section and borderless inset.
    const card = <Surface variant="card">Card</Surface>;
  `);
  const program = ts.createProgram([file], { strict:true, noEmit:true, skipLibCheck:true,
    target:ts.ScriptTarget.ES2022, module:ts.ModuleKind.ESNext,
    moduleResolution:ts.ModuleResolutionKind.Bundler, jsx:ts.JsxEmit.ReactJSX });
  const errors = ts.getPreEmitDiagnostics(program).map(error => ts.flattenDiagnosticMessageText(error.messageText, '\n'));
  assert.deepEqual(errors, []);
});
