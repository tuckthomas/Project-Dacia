import { useLayoutEffect, useRef, useState } from 'react';
import type { PointerEvent, ReactNode } from 'react';
import { nodeHeight, nodeWidth } from './pedigree';
import type { IndexedPerson, layoutBranch } from './pedigree';
import { Text } from './ui';

type Layout = NonNullable<ReturnType<typeof layoutBranch>>;

const initialZoom = 1;
const standardMinZoom = 0.45;
const maxZoom = 1.5;

export function Avatar({ person, large = false }: { person: IndexedPerson; large?: boolean }) {
  const initials = person.label.trim().split(/\s+/).slice(0, 2)
    .map((word) => [...word][0]).join('').toUpperCase();
  return <span aria-hidden="true" className={`avatar tone-${person.order % 4}${large ? ' avatar-large' : ''}`}>{initials}</span>;
}

function Edges({ layout, scale }: { layout: Layout; scale: number }) {
  const segments = new Map<string, ReactNode>();
  function segment(x: number, y: number, length: number, vertical: boolean, biological: boolean) {
    if (length === 0) return;
    const key = `${x}:${y}:${length}:${vertical}:${biological}`;
    segments.set(key, <span
      key={key}
      className={`edge${vertical ? ' edge-vertical' : ''}${biological ? '' : ' edge-other'}`}
      style={{ left: x, top: y, [vertical ? 'height' : 'width']: length }}
    />);
  }
  for (const edge of layout.relationships) {
    const from = layout.positions.get(edge.parent_id);
    const to = layout.positions.get(edge.child_id);
    if (!from || !to) continue;
    const biological = edge.kind.toLowerCase() === 'biological';
    const fromX = from.x + (biological ? 0 : 4);
    const toX = to.x + (biological ? 0 : 4);
    const startY = from.y + nodeHeight;
    const middle = Math.round((startY + to.y) / 2) + (biological ? 0 : 9);
    segment(fromX, startY, middle - startY, true, biological);
    segment(Math.min(fromX, toX), middle, Math.abs(fromX - toX), false, biological);
    segment(toX, middle, to.y - middle, true, biological);
  }
  return <div aria-hidden="true" className="tree-edges" style={{ transform: `scale(${scale})` }}>{[...segments.values()]}</div>;
}

interface TreeProps {
  layout: Layout | undefined;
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

export function Tree({ layout, focus, selectedId, selectedFromDirectory, expanded, onSelect, onToggleBranch, onShowTable }: TreeProps) {
  const viewport = useRef<HTMLDivElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const drag = useRef<PanStart | undefined>(undefined);
  const zoomCenter = useRef<{ x: number; y: number } | undefined>(undefined);
  const [zoom, setZoom] = useState(initialZoom);
  const [fitted, setFitted] = useState(false);
  const [minZoom, setMinZoom] = useState(standardMinZoom);
  const [panning, setPanning] = useState(false);
  const detailWindow = useRef<{ x: number; y: number; width: number; height: number; personId?: string } | undefined>(undefined);
  // Geometry is stored in the layout's 16px-reference coordinates. Only DOM
  // measurements cross into pixels, using the current rem unit and zoom.
  const [metrics, setMetrics] = useState({ unit: 1, width: 0, height: 0 });
  const { unit, width: viewportWidth, height: viewportHeight } = metrics;
  const measure = useRef<HTMLSpanElement>(null);
  const lastReveal = useRef(selectedFromDirectory);
  const lastSelection = useRef(selectedId);
  useLayoutEffect(() => {
    const element = measure.current;
    if (!element) return;
    const sync = () => {
      const next = { unit: element.getBoundingClientRect().width / 16,
        width: viewport.current?.clientWidth ?? 0, height: viewport.current?.clientHeight ?? 0 };
      setMetrics(previous => previous.unit === next.unit && previous.width === next.width && previous.height === next.height
        ? previous : next);
    };
    sync();
    const observer = new ResizeObserver(sync);
    observer.observe(element);
    if (viewport.current) observer.observe(viewport.current);
    return () => observer.disconnect();
  }, [Boolean(layout)]);
  const geometry = Math.min(1, zoom) * unit;
  const overview = zoom < .76;
  let returnWindow = detailWindow.current;
  if (returnWindow && viewportWidth && viewportHeight) {
    const width = viewportWidth / unit, height = viewportHeight / unit;
    const position = returnWindow.personId ? layout?.positions.get(returnWindow.personId) : undefined;
    const halfCard = Math.min(nodeWidth, Math.max(1, width - 16)) / 2;
    // Preserve the remembered area. If its selected card was visible, keep it
    // visible when a new font size or viewport makes that area smaller.
    returnWindow = { ...returnWindow, width, height,
      x: position ? Math.max(position.x + halfCard - width / 2,
        Math.min(returnWindow.x, position.x - halfCard + width / 2)) : returnWindow.x,
      y: position ? Math.max(position.y + nodeHeight - height / 2,
        Math.min(returnWindow.y, position.y + height / 2)) : returnWindow.y,
    };
  }

  function rememberDetailWindow() {
    const element = viewport.current;
    const chart = frame.current;
    if (!element || !chart || overview) return;
    const selected = element.querySelector('.profile-node[aria-pressed="true"]')?.getBoundingClientRect();
    const bounds = element.getBoundingClientRect();
    const selectionVisible = selected && selected.left >= bounds.left - 1 && selected.right <= bounds.right + 1 &&
      selected.top >= bounds.top - 1 && selected.bottom <= bounds.bottom + 1;
    detailWindow.current = {
      x: (element.scrollLeft + element.clientWidth / 2 - chart.offsetLeft) / (zoom * unit),
      y: (element.scrollTop + element.clientHeight / 2 - chart.offsetTop) / (zoom * unit),
      width: element.clientWidth / (zoom * unit),
      height: element.clientHeight / (zoom * unit),
      personId: selectionVisible ? selectedId : undefined,
    };
  }

  function returnToCards(x = returnWindow?.x, y = returnWindow?.y) {
    if (x !== undefined && y !== undefined) zoomCenter.current = { x, y };
    setFitted(false);
    setZoom(1);
    viewport.current?.focus({ preventScroll: true });
  }

  useLayoutEffect(() => {
    const element = viewport.current;
    const chart = frame.current;
    if (!element || !chart || !layout) return;
    const center = zoomCenter.current;
    if (center) {
      zoomCenter.current = undefined;
      element.scrollTo(
        center.x * zoom * unit + chart.offsetLeft - element.clientWidth / 2,
        center.y * zoom * unit + chart.offsetTop - element.clientHeight / 2,
      );
    }
  }, [layout, zoom, unit]);

  useLayoutEffect(() => {
    const element = viewport.current;
    const chart = frame.current;
    const revealChanged = lastReveal.current !== selectedFromDirectory;
    const selectionChanged = lastSelection.current !== selectedId;
    lastReveal.current = selectedFromDirectory;
    lastSelection.current = selectedId;
    const personId = revealChanged && selectedFromDirectory ? selectedFromDirectory.id : selectedId;
    const person = [...(chart?.querySelectorAll<HTMLElement>('[data-person]') ?? [])]
      .find((node) => node.dataset.person === personId);
    if (overview) {
      const position = (revealChanged || selectionChanged) && layout?.positions.get(personId);
      if (position) {
        zoomCenter.current = { x: position.x, y: position.y + nodeHeight / 2 };
        setFitted(false);
        setZoom(1);
      }
      return;
    }
    if (fitted && !revealChanged && !selectionChanged) return;
    if (!element || !chart || !person) return;
    const bounds = person.getBoundingClientRect();
    const viewportBounds = element.getBoundingClientRect();
    const centeredLeft = element.scrollLeft + bounds.left + bounds.width / 2 - viewportBounds.left - element.clientWidth / 2;
    const centeredTop = element.scrollTop + bounds.top + bounds.height / 2 - viewportBounds.top - element.clientHeight / 2;
    element.scrollTo(centeredLeft, centeredTop);
  }, [focus.id, selectedId, selectedFromDirectory, layout, unit, viewportWidth, viewportHeight]);

  useLayoutEffect(() => {
    if (fitted) fitTree(false);
  }, [fitted, layout, unit, viewportWidth, viewportHeight]);

  function changeZoom(value: number) {
    const next = Math.min(maxZoom, Math.max(minZoom, value));
    if (next === zoom) return;
    setFitted(false);
    if (next < .76) rememberDetailWindow();
    const element = viewport.current;
    const chart = frame.current;
    if (element && chart) {
      zoomCenter.current = {
        x: (element.scrollLeft + element.clientWidth / 2 - chart.offsetLeft) / (zoom * unit),
        y: (element.scrollTop + element.clientHeight / 2 - chart.offsetTop) / (zoom * unit),
      };
    }
    setZoom(next);
  }

  function fitTree(rememberLocation = true) {
    const element = viewport.current;
    if (!layout || !element) return;
    const fits = Math.min(element.clientWidth / (layout.width * unit), element.clientHeight / (layout.height * unit), maxZoom);
    const next = Math.floor(fits * 1000) / 1000;
    if (next <= 0) return;
    setFitted(true);
    if (rememberLocation) rememberDetailWindow();
    zoomCenter.current = {
      x: layout.width / 2,
      y: layout.height / 2,
    };
    setMinZoom(Math.min(standardMinZoom, next));
    if (next === zoom) {
      zoomCenter.current = undefined;
      element.scrollTo((element.scrollWidth - element.clientWidth) / 2, (element.scrollHeight - element.clientHeight) / 2);
    } else {
      setZoom(next);
    }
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
    return <div className="state-panel">
      <h3>This branch can’t be drawn</h3>
      <p>It contains a circular parent–child path. Open the table to inspect the individual relationships.</p>
      <button className="text-button" type="button" onClick={onShowTable}>Show relationship table <span aria-hidden="true">→</span></button>
    </div>;
  }

  return <>
    <div className="tree-toolbar" data-overview={overview}>
      <p className="tree-focus"><span className="icon icon-focus" aria-hidden="true" /> {overview ? 'Overview · Choose an area to zoom in' : <>Focus <strong>{focus.label}</strong></>}</p>
      <div className="zoom-controls" role="group" aria-label="Tree zoom">
        <button type="button" className="zoom-step" disabled={zoom <= minZoom} onClick={() => changeZoom(zoom - 0.12)} aria-label="Zoom out">−</button>
        <output aria-label="Zoom level">{Math.round(zoom * 100)}%</output>
        <button type="button" className="zoom-step" disabled={zoom >= maxZoom} onClick={() => changeZoom(zoom + 0.12)} aria-label="Zoom in">+</button>
        <button type="button" className="fit-button" onClick={() => fitTree()}><span className="icon icon-fit" aria-hidden="true" /> Fit tree</button>
        {overview && <button type="button" className="fit-button" onClick={() => returnToCards()}>Actual size</button>}
      </div>
    </div>
    <div
      aria-label="Family tree canvas"
      aria-describedby="tree-instructions"
      className={`tree-viewport${overview ? ' is-overview' : ''}${panning ? ' is-panning' : ''}`}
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
      <div className="tree-frame" ref={frame} style={{ width: Math.ceil(layout.width * zoom * unit), height: Math.ceil(layout.height * zoom * unit) }}>
        <div className={`tree-chart${overview ? ' tree-overview' : ''}`} style={{ width: layout.width * geometry, height: layout.height * geometry, transform: `scale(${Math.max(1, zoom)})` }}>
          <Edges layout={layout} scale={geometry} />
          {layout.nodes.map((person) => {
            const position = layout.positions.get(person.id);
            const open = expanded.has(person.id);
            if (!position) return null;
            const width = overview || !viewportWidth ? nodeWidth * geometry
              : Math.min(nodeWidth * geometry, Math.max(1, viewportWidth / Math.max(1, zoom) - 16 * unit));
            const bounds = { left: position.x * geometry - width / 2, top: position.y * geometry, width, height: nodeHeight * geometry };
            if (overview) return <span key={person.id} className="overview-marker" aria-hidden="true" style={bounds} />;
            return <div key={person.id} className="tree-node" data-person={person.id} style={bounds}>
              <button
                type="button"
                className="profile-node"
                aria-label={person.label}
                aria-pressed={person.id === selectedId}
                onClick={() => onSelect(person.id)}
              >
                {zoom >= 1 && <Avatar person={person} />}
                <Text className="node-name">{person.label}</Text>
              </button>
              {onToggleBranch && person.children.length > 0 && <button
                type="button"
                className="branch-toggle"
                aria-label={`${open ? 'Collapse' : 'Expand'} children of ${person.label}`}
                aria-expanded={open}
                onClick={() => onToggleBranch(person.id)}
              ><span aria-hidden="true">{open ? '−' : '+'}</span></button>}
            </div>;
          })}
          {overview && returnWindow && <span className="overview-window" aria-hidden="true" style={{
            left: (returnWindow.x - returnWindow.width / 2) * zoom * unit,
            top: (returnWindow.y - returnWindow.height / 2) * zoom * unit,
            width: returnWindow.width * zoom * unit,
            height: returnWindow.height * zoom * unit,
          }} />}
        </div>
        {overview && <button type="button" className="overview-surface" aria-label="Explore this area at actual size" onClick={event => {
          const chart = frame.current?.querySelector('.tree-chart')?.getBoundingClientRect();
          if (!chart || event.detail === 0) { returnToCards(); return; }
          const x = (event.clientX - chart.x) / (zoom * unit);
          const y = (event.clientY - chart.y) / (zoom * unit);
          returnToCards(Math.max(0, Math.min(layout.width, x)), Math.max(0, Math.min(layout.height, y)));
        }} />}
      </div>
    </div>
    <p className="sr-only" id="tree-instructions">{overview
      ? 'Choose an area to zoom to readable cards. Actual size returns to your previous location. Find a person opens the searchable directory.'
      : 'Scroll or drag to move the tree. Tab to a profile or a branch toggle. Use the relationship table for a text view.'}</p>
    <div className="tree-footer">
      <div className="edge-legend" aria-label="Relationship legend">
        {layout.relationships.some((edge) => edge.kind.toLowerCase() === 'biological') && <span><i aria-hidden="true" /> Biological</span>}
        {layout.relationships.some((edge) => edge.kind.toLowerCase() !== 'biological') && <span><i className="legend-dashed" aria-hidden="true" /> Other</span>}
      </div>
      <span className="pan-help">Scroll or drag to explore</span>
    </div>
  </>;
}
