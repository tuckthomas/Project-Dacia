// Inspect painted text, including transforms inherited from a chart or SVG viewBox.
// Return selectors rather than page contents so failures can safely be logged.
() => {
  const rem = Math.max(16, parseFloat(getComputedStyle(document.documentElement).fontSize));
  const issues = new Set();
  function inspect(el, pseudo) {
    if (el.closest('.sr-only, [hidden], script, style, option, title, desc') || !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return;
    let matrix = new DOMMatrix();
    let zoom = 1;
    if (el instanceof SVGGraphicsElement) {
      matrix = el.getScreenCTM() ?? matrix;
    } else {
      for (let parent = el; parent; parent = parent.parentElement) {
        const style = getComputedStyle(parent);
        if (style.transform !== 'none') matrix = new DOMMatrix(style.transform).multiply(matrix);
        if (style.scale !== 'none') {
          const [x, y = x] = style.scale.split(' ').map(Number);
          matrix = new DOMMatrix().scale(x, y).multiply(matrix);
        }
        zoom *= Number.parseFloat(style.zoom) || 1;
      }
    }
    const scale = Math.min(Math.hypot(matrix.a, matrix.b), Math.hypot(matrix.c, matrix.d)) * zoom;
    const pixels = parseFloat(getComputedStyle(el, pseudo).fontSize) * scale;
    const control = el.closest('button,[role="button"],select,nav a,.report-download,.report-card-actions a');
    const supporting = el.closest('small,.avatar,.relative-kind,.demo-badge,.pane-subtitle,.report-card-region,.report-category,.section-label,.tree-focus,.no-relatives') ||
      (!control && el.closest('.ui-text[data-variant="label"]'));
    let role = 1.125;
    if (el.closest('input,textarea,td,.node-name,.directory-description strong')) role = 1.25;
    else if (control && !supporting) role = 1.1875;
    else if (el.closest('p') && !supporting) role = 1.25;
    const variant = el.closest('.ui-text[data-variant]')?.dataset.variant;
    const semantic = { body: 1.25, label: 1.125, heading: 1.5, mono: 1.25 }[variant] ?? 0;
    role = Math.max(role, semantic);
    const floor = Math.max(14, role * rem);
    if (pixels + .05 < floor) issues.add(el.localName + '.' + [...el.classList].join('.') + (pseudo || '') + ' at ' + pixels.toFixed(1) + 'px');
  }
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.textContent.trim()) inspect(node.parentElement);
  }
  for (const el of document.querySelectorAll('input, select, textarea')) {
    inspect(el);
    if (el.hasAttribute('placeholder')) inspect(el, '::placeholder');
  }
  for (const el of document.body.querySelectorAll('*')) {
    for (const pseudo of ['::before', '::after']) {
      const content = getComputedStyle(el, pseudo).content;
      if (/^["']./.test(content) && content !== '""' && content !== "''") inspect(el, pseudo);
    }
  }
  const selector = el => el.localName + '.' + [...el.classList].join('.');
  const visible = el => !el.closest('.sr-only,[hidden],[aria-hidden="true"]') &&
    el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const interactive = 'button,a[href],input,select,textarea,summary,[role="button"],[role="tab"],[role="switch"]';
  for (const el of document.body.querySelectorAll('*')) {
    if (!visible(el) || !el.textContent.trim() || el.closest(interactive)) continue;
    const style = getComputedStyle(el);
    const box = el.getBoundingClientRect();
    const radius = parseFloat(style.borderTopLeftRadius);
    const tinted = style.backgroundColor !== 'transparent' && !/rgba\([^)]*,\s*0\)$/.test(style.backgroundColor);
    if (box.width > box.height * 1.15 && radius >= box.height / 2 && tinted) {
      issues.add(selector(el) + ' is a decorative static pill');
    }
  }
  function card(el) {
    if (!el.matches('article,section,aside,div,figure,details,li,dl') || !visible(el)) return false;
    const children = [...el.children];
    const controlGroup = el.matches('[role="group"],[role="tablist"]') && children.length &&
      children.every(child => child.matches(interactive));
    const inputBoundary = children.some(child => child.matches('input,select,textarea')) &&
      children.every(child => child.matches('input,select,textarea,[aria-hidden="true"]'));
    if (controlGroup || inputBoundary) return false;
    const style = getComputedStyle(el);
    return ['Top', 'Right', 'Bottom', 'Left'].every(side => parseFloat(style[`border${side}Width`]) > 0 &&
      style[`border${side}Color`] !== 'transparent' && !/rgba\([^)]*,\s*0\)$/.test(style[`border${side}Color`]));
  }
  function overlay(el) {
    const style = getComputedStyle(el);
    return el.matches('dialog,[popover]') || ['absolute', 'fixed'].includes(style.position) &&
      (style.zIndex !== 'auto' || el.matches('[role="dialog"],[role="alertdialog"]'));
  }
  for (const el of document.querySelectorAll('article,section,aside,div,figure,details,li,dl')) {
    if (!card(el) || overlay(el)) continue;
    for (let parent = el.parentElement; parent; parent = parent.parentElement) {
      if (card(parent)) { issues.add(selector(el) + ' is a nested bordered card'); break; }
      if (overlay(parent)) break;
    }
  }
  return [...issues];
}
