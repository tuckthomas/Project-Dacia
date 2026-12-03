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
    const supporting = el.closest('small,.avatar,.relative-kind,.demo-badge,.pane-subtitle,.report-card-region,.report-category,.section-label,.tree-focus,.no-relatives');
    let role = 1.125;
    if (el.closest('input,textarea,td,.node-name,.directory-description strong')) role = 1.25;
    else if (control && !supporting) role = 1.1875;
    else if (el.closest('p') && !supporting) role = 1.25;
    const floor = role * rem;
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
  return [...issues];
}
