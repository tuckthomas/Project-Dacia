import { readFileSync, readdirSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import postcss from 'postcss';
import ts from 'typescript';

// Values are rem so browser font preferences also enlarge controls and diagrams.
const minimum = { note: 1.125, control: 1.1875, body: 1.25, subheading: 1.5, section: 1.875, title: 2.5, metric: 2.75 };
const roles = Object.keys(minimum);
const token = `var\\(--text-(?:${roles.join('|')})\\)`;
const size = new RegExp(`^${token}$`);
const shorthand = new RegExp(`^(?:(?:normal|italic|bold|[1-9]00)\\s+)*${token}(?:/(?:[.\\d]+|normal))?\\s+[^/;]+$`);
const utility = /\btext-(?:(?:xs|sm|base|lg|(?:\d+)?xl)\b|\[(?:length:|[.\d]|calc\(|clamp\())/;
const sourceFile = /\.(?:css|[cm]?[jt]sx?|html|svg)$/i;
const webRoot = fileURLToPath(new URL('../', import.meta.url));

export function inspectSource(file: string, source: string): string[] {
  const errors: string[] = [];
  function fail(line: number, reason: string) { errors.push(`${file}:${line} ${reason}`); }
  function font(property: string, value: string, line: number) {
    if (property.startsWith('--text-')) { fail(line, 'Shared typography roles cannot be redefined in components'); return; }
    if (value === 'inherit') return;
    if (!(property === 'font' ? shorthand : size).test(value)) {
      fail(line, `${property}: ${value} — use a shared --text-* role`);
    }
  }
  function inlineCSS(value: string, line: number) {
    for (const match of value.matchAll(/(?:^|[;{\s])(font-size|font|--text-[\w-]+)\s*:\s*([^;}\n]+)/g)) {
      font(match[1], match[2].trim(), line);
    }
  }
  if (file.endsWith('.css')) {
    const sheet = postcss.parse(source, { from: file });
    const values = new Map<string, number>();
    sheet.walkDecls(decl => {
      const line = decl.source?.start?.line ?? 1;
      if (decl.prop === 'font' || decl.prop === 'font-size') font(decl.prop, decl.value, line);
      if (!decl.prop.startsWith('--text-')) return;
      const role = decl.prop.slice(7);
      const value = /^(\d+(?:\.\d+)?)rem$/.exec(decl.value);
      const root = decl.parent;
      if (file !== 'src/styles.css' || root?.type !== 'rule' || root.selector !== ':root' ||
          root.parent?.type !== 'root' || !roles.includes(role) || !value || values.has(role)) {
        fail(line, `Define ${decl.prop} once in the root type scale using rem`);
      } else {
        values.set(role, Number(value[1]));
      }
    });
    if (file === 'src/styles.css') {
      let previous = 0;
      for (const [role, floor] of Object.entries(minimum)) {
        const value = values.get(role) ?? 0;
        if (value < floor || value <= previous) fail(1, `--text-${role} must be at least ${floor}rem and larger than the preceding role`);
        previous = value;
      }
    }
  } else if (/\.[cm]?[jt]sx?$/.test(file)) {
    const tree = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true);
    const isFont = (key: string) => /^(fontSize|font-size|font|--text-[\w-]+)$/.test(key);
    function literals(node: ts.Node | undefined): string[] {
      if (!node) return [];
      if (ts.isStringLiteralLike(node) || ts.isNumericLiteral(node)) return [node.text];
      function combine(left: string[], right: string[]) {
        if (left.length * right.length > 64) {
          fail(tree.getLineAndCharacterOfPosition(node!.getStart()).line + 1, 'Use semantic typography instead of generating utility combinations');
          return ['<dynamic>'];
        }
        return left.flatMap(a => right.map(b => a + b));
      }
      if (ts.isConditionalExpression(node)) return [...literals(node.whenTrue), ...literals(node.whenFalse)];
      if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.PlusToken) {
        return combine(literals(node.left).length ? literals(node.left) : ['<dynamic>'],
          literals(node.right).length ? literals(node.right) : ['<dynamic>']);
      }
      if (ts.isTemplateExpression(node)) {
        let values = [node.head.text];
        for (const span of node.templateSpans) {
          const choices = literals(span.expression);
          values = combine(values, choices.length ? choices : ['<dynamic>']).map(value => value + span.literal.text);
        }
        return values;
      }
      const values: string[] = [];
      ts.forEachChild(node, child => { values.push(...literals(child)); });
      return values;
    }
    function attribute(node: ts.JsxOpeningLikeElement, name: string) {
      return node.attributes.properties.find((prop): prop is ts.JsxAttribute => ts.isJsxAttribute(prop) && prop.name.getText(tree) === name);
    }
    function classes(node: ts.JsxOpeningLikeElement) {
      return literals(attribute(node, 'className')?.initializer).join(' ');
    }
    function separateSurface(node: ts.JsxOpeningLikeElement) {
      return node.tagName.getText(tree) === 'dialog' || Boolean(attribute(node, 'popover')) ||
        literals(attribute(node, 'role')?.initializer).some(role => role === 'dialog' || role === 'alertdialog');
    }
    function bordered(node: ts.JsxOpeningLikeElement) {
      const name = node.tagName.getText(tree);
      if (name === 'Surface') {
        const variants = literals(attribute(node, 'variant')?.initializer);
        return variants.length !== 1 || variants[0] !== 'inset';
      }
      if (/^(Card|Panel)$/.test(name)) return true;
      if (!/^(div|section|article|aside|figure|details|li|dl)$/.test(name)) return false;
      if (/(?:^|\s)(?:[\w-]+:)*border(?:-(?:[1-9]\d*|\[(?:\d*\.)?\d+(?:px|rem|em)\]))?(?:\s|$)/.test(classes(node))) return true;
      // Also catch literal inline card borders; computed CSS is checked in Chromium.
      const style = attribute(node, 'style')?.initializer;
      let hasBorder = false;
      if (style) {
        function findBorder(child: ts.Node) {
          if (ts.isPropertyAssignment(child) && /^(border|borderWidth)$/.test(child.name.getText(tree).replace(/['"]/g, '')) &&
            !/^(0|none)$/.test(child.initializer.getText(tree).replace(/['"]/g, ''))) hasBorder = true;
          ts.forEachChild(child, findBorder);
        }
        findBorder(style);
      }
      return hasBorder;
    }
    function visit(node: ts.Node) {
      const line = tree.getLineAndCharacterOfPosition(node.getStart()).line + 1;
      if ((ts.isStringLiteralLike(node) || ts.isTemplateExpression(node) || ts.isBinaryExpression(node)) &&
        literals(node).some(value => utility.test(value) || /\btext-(?:\[)?<dynamic>/.test(value))) {
        fail(line, 'Use a shared typography role instead of a font-size utility');
      }
      if (ts.isJsxOpeningElement(node) || ts.isJsxSelfClosingElement(node)) {
        const name = node.tagName.getText(tree);
        const graphic = attribute(node, 'aria-hidden')?.initializer?.getText(tree).replace(/[{}'"\s]/g, '') === 'true';
        const action = name === 'ActionTag' || name === 'button' && Boolean(attribute(node, 'onClick')) ||
          name === 'a' && Boolean(attribute(node, 'href'));
        const tokens = classes(node).split(/\s+/).map(value => value.split(':').at(-1) ?? value);
        if (!action && !graphic && tokens.includes('rounded-full') &&
          tokens.some(value => value.startsWith('bg-') && !['bg-transparent', 'bg-inherit', 'bg-none'].includes(value))) {
          fail(line, 'Decorative pill badges are forbidden; use plain Text or an ActionTag with an action');
        }
        if (bordered(node) && !separateSurface(node)) {
          for (let parent: ts.Node | undefined = node.parent; parent; parent = parent.parent) {
            // node.parent is its own JSX element; only inspect enclosing elements.
            if (ts.isJsxElement(parent) && parent.openingElement !== node) {
              if (separateSurface(parent.openingElement)) break;
              if (bordered(parent.openingElement)) {
                fail(line, 'Nested bordered cards are forbidden; use a borderless Surface variant="inset"');
                break;
              }
            }
          }
        }
      }
      if (ts.isNoSubstitutionTemplateLiteral(node) || ts.isTemplateExpression(node)) {
        inlineCSS(node.getText(tree).slice(1, -1), tree.getLineAndCharacterOfPosition(node.getStart()).line + 1);
      }
      if (ts.isPropertyAssignment(node) || ts.isJsxAttribute(node)) {
        const prop = node.name.getText(tree).replace(/^['"]|['"]$/g, '');
        if (isFont(prop)) {
          const init = node.initializer;
          const value = init && ts.isJsxExpression(init) ? init.expression : init;
          font(prop, value && ts.isStringLiteralLike(value) ? value.text : '<expression>', tree.getLineAndCharacterOfPosition(node.getStart()).line + 1);
        }
      }
      if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.EqualsToken) {
        const left = node.left;
        const name = ts.isPropertyAccessExpression(left) ? left.name.text :
          ts.isElementAccessExpression(left) && ts.isStringLiteralLike(left.argumentExpression) ? left.argumentExpression.text : '';
        if (isFont(name)) font(name, ts.isStringLiteralLike(node.right) ? node.right.text : '<expression>', tree.getLineAndCharacterOfPosition(node.getStart()).line + 1);
      }
      if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression) &&
          ['setProperty', 'setAttribute'].includes(node.expression.name.text)) {
        const [key, value] = node.arguments;
        if (key && ts.isStringLiteralLike(key) && isFont(key.text)) {
          font(key.text, value && ts.isStringLiteralLike(value) ? value.text : '<expression>', tree.getLineAndCharacterOfPosition(node.getStart()).line + 1);
        }
      }
      ts.forEachChild(node, visit);
    }
    visit(tree);
  } else {
    for (const m of source.matchAll(/\bstyle\s*=\s*["']([^"']+)["']|<style\b[^>]*>([\s\S]*?)<\/style>/gi)) {
      inlineCSS(m[1] ?? m[2], source.slice(0, m.index).split('\n').length);
    }
    for (const m of source.matchAll(/\b(font-size|font)\s*=\s*["']([^"']+)["']|\b(font-size|font)\s*:\s*([^;"'}]+)/gi)) {
      font(m[1] ?? m[3], (m[2] ?? m[4]).trim(), source.slice(0, m.index).split('\n').length);
    }
  }
  if (!/\.[cm]?[jt]sx?$/.test(file)) for (const [index, line] of source.split('\n').entries()) {
    if (utility.test(line)) fail(index + 1, 'Use a shared typography role instead of a font-size utility');
  }
  return errors;
}

export function checkReadability(root = webRoot) {
  const files: string[] = [];
  const tooling = new Set(['dist', 'coverage', 'test', 'tests', 'tools']);
  function walk(dir: string) {
    for (const item of readdirSync(dir, { withFileTypes: true })) {
      const full = join(dir, item.name);
      if (item.isDirectory()) {
        if (item.name === 'node_modules' || item.name.startsWith('.') || (dir === root && tooling.has(item.name))) continue;
        walk(full);
      } else if (sourceFile.test(item.name) && item.name !== 'vite.config.ts') {
        files.push(relative(root, full).replaceAll('\\', '/'));
      }
    }
  }
  walk(root);
  if (!files.includes('src/styles.css')) throw new Error('Missing canonical typography scale');
  const errors = files.flatMap(file => inspectSource(file, readFileSync(join(root, file), 'utf8')));
  if (errors.length) throw new Error('UI readability check failed\n' + errors.join('\n'));
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  checkReadability();
  console.log('UI typography passed.');
}
