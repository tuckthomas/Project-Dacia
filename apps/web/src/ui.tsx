import type { HTMLAttributes, MouseEventHandler } from 'react';
import './ui.css';

type TextVariant = 'body' | 'label' | 'heading' | 'mono';
type TextElement = 'p' | 'span' | 'strong' | 'small' | 'h1' | 'h2' | 'h3' | 'h4' | 'code';
type Attributes = Omit<HTMLAttributes<HTMLElement>, 'style'>;

export function Text({ as: Element = 'span', variant = 'body', className = '', ...props }:
  Attributes & { as?: TextElement; variant?: TextVariant }) {
  return <Element {...props} className={`ui-text ${className}`} data-variant={variant} />;
}

export function Surface({ as: Element = 'section', variant = 'section', className = '', ...props }:
  Attributes & { as?: 'section' | 'article' | 'aside' | 'div'; variant?: 'section' | 'inset' }) {
  return <Element {...props} className={`ui-surface ${className}`} data-surface={variant} />;
}

type TagAction = { onClick: MouseEventHandler<HTMLButtonElement>; onRemove?: never }
  | { onRemove: () => void; onClick?: never };

export function ActionTag({ label, onClick, onRemove, disabled = false }:
  TagAction & { label: string; disabled?: boolean }) {
  return <button type="button" className="ui-action-tag" disabled={disabled}
    onClick={onRemove ?? onClick} aria-label={onRemove ? `Remove ${label}` : undefined}>
    {label}{onRemove && <span aria-hidden="true"> ×</span>}
  </button>;
}
