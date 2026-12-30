import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { PointerEvent } from 'react';
import { nodeHeight, nodeWidth, splitPersonLabel } from './pedigree';
import type { IndexedPerson, TreeLayout } from './pedigree';

const initialZoom = 1;
const defaultMinZoom = 0.2;
const maxZoom = 1.5;
const boardMarginX = 1200;
const boardMarginY = 900;

export function Avatar({ person, large = false }: { person: IndexedPerson; large?: boolean }) {
  const { name } = splitPersonLabel(person.label);
  const initials = name.trim().split(/\s+/).slice(0, 2)
    .map((word) => [...word][0]).join('').toUpperCase();
  return <span aria-hidden="true" className={`avatar tone-${person.order % 4}${large ? ' avatar-large' : ''}`}>{initials}</span>;
}

function Connectors({ layout, unit }: { layout: TreeLayout; unit: number }) {
  const w = Math.ceil(layout.width * unit);
  const h = Math.ceil(layout.height * unit);
  return (
    <svg
      aria-hidden="true"
      className="tree-edges"
      width={w}
      height={h}
      viewBox={`0 0 ${layout.width} ${layout.height}`}
    >
      {layout.segments.map((seg, idx) => (
        <line
          key={`${idx}:${seg.x1}:${seg.y1}:${seg.x2}:${seg.y2}`}
          x1={seg.x1}
          y1={seg.y1}
          x2={seg.x2}
          y2={seg.y2}
          className={`tree-line${seg.union ? ' tree-line-union' : ''}${seg.dashed ? ' tree-line-other' : ''}`}
        />
      ))}
    </svg>
  );
}

interface TreeProps {
  layout: TreeLayout | undefined;
  mode: 'family' | 'pedigree';
  focus: IndexedPerson;
  selectedId: string;
  selectedFromDirectory: { id: string } | undefined;
  expanded: ReadonlySet<string>;
  onSelect: (id: string) => void;
  onToggleBranch?: (id: string) => void;
  onShowTable: () => void;
}

interface PanStart {
  x: number;
  y: number;
  left: number;
  top: number;
}

interface ZoomAnchor {
  worldX: number;
  worldY: number;
  cursorX: number;
  cursorY: number;
}

export function Tree({
  layout,
  mode,
  focus,
  selectedId,
  selectedFromDirectory,
  expanded,
  onSelect,
  onToggleBranch,
  onShowTable,
}: TreeProps) {
  const viewport = useRef<HTMLDivElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const drag = useRef<PanStart | undefined>(undefined);
  const zoomAnchor = useRef<ZoomAnchor | undefined>(undefined);
  const [zoom, setZoom] = useState(initialZoom);
  const [fitted, setFitted] = useState(false);
  const [minZoom, setMinZoom] = useState(defaultMinZoom);
  const zoomRef = useRef(zoom);
  const minZoomRef = useRef(minZoom);
  const padXRef = useRef(boardMarginX);
  const padYRef = useRef(boardMarginY);
  zoomRef.current = zoom;
  minZoomRef.current = minZoom;

  const padX = fitted ? 0 : boardMarginX;
  const padY = fitted ? 0 : boardMarginY;
  padXRef.current = padX;
  padYRef.current = padY;

  const [panning, setPanning] = useState(false);
  const [unit, setUnit] = useState(1);
  const measure = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const element = measure.current;
    if (!element) return;
    const sync = () => setUnit(element.getBoundingClientRect().width / 16 || 1);
    sync();
    const observer = new ResizeObserver(sync);
    observer.observe(element);
    return () => observer.disconnect();
  }, [Boolean(layout)]);

  // Ancestry-style scroll-wheel zoom anchored directly under the mouse pointer.
  useEffect(() => {
    const element = viewport.current;
    if (!element) return;

    function handleWheel(event: WheelEvent) {
      if (!element) return;
      const inFullTree = Boolean(element.closest('.tree-page'));
      const isFocused = element.contains(document.activeElement);
      if (!inFullTree && !event.ctrlKey && !isFocused) return;
      if (!event.ctrlKey && Math.abs(event.deltaX) > Math.abs(event.deltaY)) return;

      event.preventDefault();
      const frameEl = frame.current;
      if (!frameEl) return;

      const rect = element.getBoundingClientRect();
      const cursorX = event.clientX - rect.left;
      const cursorY = event.clientY - rect.top;
      const current = zoomRef.current;
      const factor = Math.exp(-event.deltaY * 0.0018);
      const next = Math.round(Math.min(maxZoom, Math.max(minZoomRef.current, current * factor)) * 1000) / 1000;
      if (next === current) return;

      const originX = frameEl.offsetLeft + padXRef.current;
      const originY = frameEl.offsetTop + padYRef.current;
      const worldX = (element.scrollLeft + cursorX - originX) / current;
      const worldY = (element.scrollTop + cursorY - originY) / current;
      zoomAnchor.current = { worldX, worldY, cursorX, cursorY };
      if (next > current) setFitted(false);
      zoomRef.current = next;
      setZoom(next);
    }

    element.addEventListener('wheel', handleWheel, { passive: false });
    return () => element.removeEventListener('wheel', handleWheel);
  }, [Boolean(layout)]);

  useLayoutEffect(() => {
    const element = viewport.current;
    const frameEl = frame.current;
    if (!element || !frameEl || !layout) return;
    const anchor = zoomAnchor.current;
    if (anchor) {
      zoomAnchor.current = undefined;
      const originX = frameEl.offsetLeft + padX;
      const originY = frameEl.offsetTop + padY;
      element.scrollTo(
        anchor.worldX * zoom + originX - anchor.cursorX,
        anchor.worldY * zoom + originY - anchor.cursorY,
      );
    }
  }, [layout, zoom, unit, padX, padY]);

  function centerOnPerson(personId: string, targetZoom = zoomRef.current) {
    const element = viewport.current;
    const frameEl = frame.current;
    if (!element || !frameEl || !layout) return;
    const pos = layout.positions.get(personId);
    if (!pos) return;
    const worldX = pos.x * unit;
    const worldY = (pos.y + nodeHeight / 2) * unit;
    setFitted(false);
    if (targetZoom !== zoomRef.current) {
      zoomAnchor.current = {
        worldX,
        worldY,
        cursorX: element.clientWidth / 2,
        cursorY: element.clientHeight / 2,
      };
      zoomRef.current = targetZoom;
      setZoom(targetZoom);
    } else {
      const originX = frameEl.offsetLeft + boardMarginX;
      const originY = frameEl.offsetTop + boardMarginY;
      element.scrollTo(
        worldX * targetZoom + originX - element.clientWidth / 2,
        worldY * targetZoom + originY - element.clientHeight / 2,
      );
    }
  }

  useLayoutEffect(() => {
    const personId = selectedFromDirectory?.id ?? focus.id;
    centerOnPerson(personId, selectedFromDirectory ? Math.max(1, zoomRef.current) : zoomRef.current);
  }, [focus.id, mode, selectedFromDirectory, Boolean(layout)]);

  function stepZoom(delta: number) {
    const element = viewport.current;
    const frameEl = frame.current;
    const current = zoomRef.current;
    const next = Math.round(Math.min(maxZoom, Math.max(minZoomRef.current, current + delta)) * 1000) / 1000;
    if (next === current) return;
    setFitted(false);
    if (element && frameEl) {
      const originX = frameEl.offsetLeft + padX;
      const originY = frameEl.offsetTop + padY;
      zoomAnchor.current = {
        worldX: (element.scrollLeft + element.clientWidth / 2 - originX) / current,
        worldY: (element.scrollTop + element.clientHeight / 2 - originY) / current,
        cursorX: element.clientWidth / 2,
        cursorY: element.clientHeight / 2,
      };
    }
    zoomRef.current = next;
    setZoom(next);
  }

  function fitTree() {
    const element = viewport.current;
    if (!layout || !element) return;
    const fits = Math.min(
      (element.clientWidth - 24) / (layout.width * unit),
      (element.clientHeight - 24) / (layout.height * unit),
      1,
    );
    const next = Math.max(0.05, Math.floor(fits * 1000) / 1000);
    setMinZoom(Math.min(defaultMinZoom, next));
    setFitted(true);
    zoomAnchor.current = {
      worldX: (layout.width * unit) / 2,
      worldY: (layout.height * unit) / 2,
      cursorX: element.clientWidth / 2,
      cursorY: element.clientHeight / 2,
    };
    zoomRef.current = next;
    setZoom(next);
  }

  function centerFocus() {
    centerOnPerson(focus.id, initialZoom);
    viewport.current?.focus({ preventScroll: true });
  }

  function startPan(event: PointerEvent<HTMLDivElement>) {
    if (event.pointerType !== 'mouse' || event.button !== 0 || !(event.target instanceof Element)
      || event.target.closest('button')) return;
    const element = event.currentTarget;
    const bounds = element.getBoundingClientRect();
    if (event.clientX >= bounds.left + element.clientWidth || event.clientY >= bounds.top + element.clientHeight) return;
    element.setPointerCapture(event.pointerId);
    drag.current = { x: event.clientX, y: event.clientY, left: element.scrollLeft, top: element.scrollTop };
    setPanning(true);
  }

  function movePan(event: PointerEvent<HTMLDivElement>) {
    if (!drag.current) return;
    const { x, y, left, top } = drag.current;
    event.currentTarget.scrollTo(left + x - event.clientX, top + y - event.clientY);
  }

  function stopPan() {
    drag.current = undefined;
    setPanning(false);
  }

  if (!layout) {
    return (
      <div className="state-panel">
        <h3>This branch can’t be drawn</h3>
        <p>It contains a circular parent–child path. Open the relationship table to inspect individual links.</p>
        <button className="text-button" type="button" onClick={onShowTable}>
          Show relationship table <span aria-hidden="true">→</span>
        </button>
      </div>
    );
  }

  const hasNonBiological = layout.relationships.some((edge) => edge.kind.toLowerCase() !== 'biological');
  const chartW = Math.ceil(layout.width * unit);
  const chartH = Math.ceil(layout.height * unit);

  return (
    <div className="tree-canvas-shell">
      <div
        aria-label="Family tree canvas"
        aria-describedby="tree-instructions"
        className={`tree-viewport${panning ? ' is-panning' : ''}`}
        ref={viewport}
        role="region"
        tabIndex={0}
        onPointerDown={startPan}
        onPointerMove={movePan}
        onPointerUp={stopPan}
        onPointerCancel={stopPan}
        onLostPointerCapture={stopPan}
      >
        <span className="tree-unit" aria-hidden="true" ref={measure} />
        <div
          className="tree-frame"
          ref={frame}
          style={{
            width: Math.ceil(chartW * zoom) + padX * 2,
            height: Math.ceil(chartH * zoom) + padY * 2,
          }}
        >
          <div
            className="tree-chart"
            style={{
              left: padX,
              top: padY,
              width: chartW,
              height: chartH,
              transform: zoom === 1 ? undefined : `scale(${zoom})`,
            }}
          >
            <Connectors layout={layout} unit={unit} />
            {layout.nodes.map((person) => {
              const position = layout.positions.get(person.id);
              if (!position) return null;
              const open = expanded.has(person.id);
              const { name, year } = splitPersonLabel(person.label);
              const childCount = new Set(person.children.map((e) => e.child_id)).size;
              const isFocus = person.id === focus.id;
              const bounds = {
                left: (position.x - nodeWidth / 2) * unit,
                top: position.y * unit,
                width: nodeWidth * unit,
                height: nodeHeight * unit,
              };

              return (
                <div
                  key={person.id}
                  className={`tree-node${isFocus ? ' is-focus' : ''}`}
                  data-person={person.id}
                  style={bounds}
                >
                  <button
                    type="button"
                    className="profile-node"
                    aria-label={person.label}
                    aria-pressed={person.id === selectedId}
                    onClick={() => onSelect(person.id)}
                  >
                    <Avatar person={person} />
                    <span className="node-text">
                      <span className="node-name">{name}</span>
                      {(year || childCount > 0) && (
                        <span className="node-meta">
                          {year ? `b. ${year}` : `${childCount} ${childCount === 1 ? 'child' : 'children'}`}
                        </span>
                      )}
                    </span>
                  </button>
                  {mode === 'family' && onToggleBranch && person.children.length > 0 && (
                    <button
                      type="button"
                      className="branch-toggle"
                      aria-label={`${open ? 'Collapse' : 'Expand'} children of ${person.label}`}
                      aria-expanded={open}
                      onClick={() => onToggleBranch(person.id)}
                    >
                      <span aria-hidden="true">{open ? '−' : '+'}</span>
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      <p className="sr-only" id="tree-instructions">
        Use the scroll wheel to zoom in or out, drag freely in any direction to pan the board, or tab to any person card to inspect their family.
      </p>

      <div className="tree-overlay-controls">
        <div className="zoom-controls" role="group" aria-label="Tree zoom">
          <button
            type="button"
            className="zoom-step"
            disabled={zoom <= minZoom}
            onClick={() => stepZoom(-0.15)}
            aria-label="Zoom out"
          >
            −
          </button>
          <output aria-label="Zoom level">{Math.round(zoom * 100)}%</output>
          <button
            type="button"
            className="zoom-step"
            disabled={zoom >= maxZoom}
            onClick={() => stepZoom(0.15)}
            aria-label="Zoom in"
          >
            +
          </button>
          <button type="button" className="fit-button" onClick={fitTree}>
            Fit
          </button>
          <button
            type="button"
            className="fit-button"
            aria-label={`Center on ${splitPersonLabel(focus.label).name}`}
            onClick={centerFocus}
          >
            <span className="icon icon-focus" aria-hidden="true" /> Center
          </button>
        </div>

        {hasNonBiological && (
          <div className="edge-legend" aria-label="Relationship line key">
            <span><i aria-hidden="true" /> Biological</span>
            <span><i className="legend-dashed" aria-hidden="true" /> Non-biological</span>
          </div>
        )}
      </div>
    </div>
  );
}
