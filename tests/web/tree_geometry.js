// Check every rendered card, including cards outside the scroll viewport.
// Failures contain selectors/IDs from synthetic fixtures, not page contents.
() => {
  const issues = [];
  const canvas = document.querySelector('.tree-viewport');
  const selected = canvas?.querySelector('.profile-node[aria-pressed="true"]');
  if (!canvas || !selected) return ['Missing focal card'];
  const viewport = canvas.getBoundingClientRect();
  const focal = selected.getBoundingClientRect();
  const visible = { left: Math.max(0, viewport.left), top: Math.max(0, viewport.top),
    right: Math.min(innerWidth, viewport.right), bottom: Math.min(innerHeight, viewport.bottom) };
  if (focal.left < visible.left - 1 || focal.right > visible.right + 1 ||
      focal.top < visible.top - 1 || focal.bottom > visible.bottom + 1) issues.push('Focal card outside visible canvas');
  const cards = [...canvas.querySelectorAll('[data-person]')].map(node => ({ id: node.dataset.person, box: node.getBoundingClientRect() }));
  for (let i = 0; i < cards.length; i++) for (let j = i + 1; j < cards.length; j++) {
    const a = cards[i].box, b = cards[j].box;
    if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 &&
        Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1) {
      issues.push(`Overlapping cards ${cards[i].id} / ${cards[j].id}`);
    }
  }
  return issues;
}
