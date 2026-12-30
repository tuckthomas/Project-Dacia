import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Avatar, Tree } from './Tree';
import {
  branchPeople,
  indexPeople,
  initialFocus,
  layoutFamilyTree,
  layoutPedigreeChart,
  partnersOf,
  relationshipLabel,
  siblingsOf,
  splitPersonLabel,
} from './pedigree';
import type { IndexedPerson, Pedigree, PeopleIndex, Relationship } from './pedigree';

function relativeCount(edges: Relationship[], key: 'parent_id' | 'child_id') {
  return new Set(edges.map((edge) => edge[key])).size;
}

function profileSummary(person: IndexedPerson) {
  const { year } = splitPersonLabel(person.label);
  const parents = relativeCount(person.parents, 'parent_id');
  const children = relativeCount(person.children, 'child_id');
  const parts: string[] = [];
  if (year) parts.push(`b. ${year}`);
  if (parents) parts.push(`${parents} ${parents === 1 ? 'parent' : 'parents'}`);
  if (children) parts.push(`${children} ${children === 1 ? 'child' : 'children'}`);
  return parts.join(' · ') || 'No linked relatives';
}

type SelectProfile = (id: string) => void;

function RelativeGroup({
  title,
  items,
  onSelect,
}: {
  title: string;
  items: { person: IndexedPerson; note?: string }[];
  onSelect: SelectProfile;
}) {
  if (items.length === 0) return null;
  return (
    <section className="relative-group" aria-label={title}>
      <h4 className="relative-group-title">
        {title} <span className="relative-group-count">({items.length})</span>
      </h4>
      <ul className="relative-list">
        {items.map(({ person, note }) => {
          const { name, year } = splitPersonLabel(person.label);
          const subtitle = [year ? `b. ${year}` : undefined, note].filter(Boolean).join(' · ');
          return (
            <li key={`${title}:${person.id}:${note ?? ''}`}>
              <button
                type="button"
                className="relative-link"
                aria-label={person.label}
                onClick={() => onSelect(person.id)}
              >
                <Avatar person={person} />
                <span className="relative-link-text">
                  <span className="relative-link-name">{name}</span>
                  {subtitle && <span className="relative-link-meta">{subtitle}</span>}
                </span>
                <span className="directory-arrow" aria-hidden="true">›</span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function ProfileDetails({
  person,
  people,
  onSelect,
  onFocus,
}: {
  person: IndexedPerson;
  people: PeopleIndex;
  onSelect: SelectProfile;
  onFocus?: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const { name, year } = splitPersonLabel(person.label);

  useLayoutEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, [person.id]);

  const parentItems = person.parents.flatMap((edge) => {
    const parent = people.get(edge.parent_id);
    if (!parent) return [];
    return [{
      person: parent,
      note: edge.kind.toLowerCase() !== 'biological' ? relationshipLabel(edge.kind) : undefined,
    }];
  });

  const partnerItems = partnersOf(person, people).map((partner) => ({ person: partner }));
  const siblingItems = siblingsOf(person, people).map((sibling) => ({ person: sibling }));

  const childItems = person.children.flatMap((edge) => {
    const child = people.get(edge.child_id);
    if (!child) return [];
    return [{
      person: child,
      note: edge.kind.toLowerCase() !== 'biological' ? relationshipLabel(edge.kind) : undefined,
    }];
  });

  return (
    <section className="profile-inspector" aria-labelledby="profile-title">
      <div className="inspector-heading">
        <Avatar person={person} large />
        <div className="inspector-identity">
          <h3 id="profile-title" ref={heading} tabIndex={-1}>{name}</h3>
          {year && <p className="inspector-dates">Born {year}</p>}
        </div>
      </div>

      {onFocus && (
        <button type="button" className="focus-button" onClick={onFocus}>
          <span className="icon icon-focus" aria-hidden="true" /> Focus tree on {name}
        </button>
      )}

      <div className="relatives">
        <RelativeGroup title="Parents" items={parentItems} onSelect={onSelect} />
        <RelativeGroup title="Partners" items={partnerItems} onSelect={onSelect} />
        <RelativeGroup title="Siblings" items={siblingItems} onSelect={onSelect} />
        <RelativeGroup title="Children" items={childItems} onSelect={onSelect} />
        {parentItems.length === 0 && partnerItems.length === 0 && siblingItems.length === 0 && childItems.length === 0 && (
          <p className="no-relatives">No family links recorded in this pedigree.</p>
        )}
      </div>
    </section>
  );
}

function RelationshipTable({
  relationships,
  people,
  selectedId,
  onSelect,
  filtered,
}: {
  relationships: Relationship[];
  people: PeopleIndex;
  selectedId: string;
  onSelect: SelectProfile;
  filtered: boolean;
}) {
  if (relationships.length === 0) {
    return (
      <div className="state-panel">
        <h3>{filtered ? 'No matching relationships' : 'No recorded relationships'}</h3>
        <p>{filtered ? 'Try another name or clear the search.' : 'Open Find a person to browse individual profiles.'}</p>
      </div>
    );
  }

  return (
    <div className="table-viewport" role="region" aria-label="Relationship table" tabIndex={0}>
      <table>
        <caption className="sr-only">Parent–child relationships in the pedigree</caption>
        <thead>
          <tr>
            <th scope="col">Parent</th>
            <th scope="col">Child</th>
            <th scope="col">Relationship</th>
          </tr>
        </thead>
        <tbody>
          {relationships.map((edge) => (
            <tr
              key={JSON.stringify([edge.parent_id, edge.child_id, edge.kind])}
              className={edge.parent_id === selectedId || edge.child_id === selectedId ? 'selected-row' : undefined}
            >
              <td>
                <button type="button" aria-pressed={edge.parent_id === selectedId} onClick={() => onSelect(edge.parent_id)}>
                  {people.get(edge.parent_id)?.label}
                </button>
              </td>
              <td>
                <button type="button" aria-pressed={edge.child_id === selectedId} onClick={() => onSelect(edge.child_id)}>
                  {people.get(edge.child_id)?.label}
                </button>
              </td>
              <td className="kind-cell">{relationshipLabel(edge.kind)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface WorkspaceProps {
  pedigree: Pedigree;
  initialPersonId?: string;
  title?: string;
  reportHref?: string;
}

export function Workspace({ pedigree, initialPersonId, title, reportHref }: WorkspaceProps) {
  const people = useMemo(() => indexPeople(pedigree), [pedigree]);
  const [focusId, setFocusId] = useState(() => {
    if (initialPersonId && people.has(initialPersonId)) return initialPersonId;
    return initialFocus(people)?.id ?? '';
  });
  const [selectedId, setSelectedId] = useState(focusId);
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(() => new Set([focusId]));
  const [view, setView] = useState<'family' | 'pedigree' | 'table'>('family');
  const [wholeFamily, setWholeFamily] = useState(Boolean(title));
  const [panel, setPanel] = useState<'people' | 'profile'>();
  const [optionsOpen, setOptionsOpen] = useState(false);
  const optionsButton = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLElement>(null);
  const panelTrigger = useRef<HTMLElement | null>(null);
  const findButton = useRef<HTMLButtonElement>(null);
  const [query, setQuery] = useState('');
  const [reveal, setReveal] = useState<{ id: string }>();
  const searchInput = useRef<HTMLInputElement>(null);
  const treeHeading = useRef<HTMLHeadingElement>(null);
  const focusTreeHeading = useRef(false);

  const included = useMemo(
    () => (wholeFamily ? new Set(people.keys()) : branchPeople(people, focusId, expanded)),
    [people, focusId, expanded, wholeFamily],
  );
  const layout = useMemo(() => {
    if (view === 'pedigree') return layoutPedigreeChart(people, focusId);
    return layoutFamilyTree(people, included, focusId);
  }, [people, included, focusId, view]);

  const focus = people.get(focusId);
  const selected = people.get(selectedId);
  const search = query.trim().toLocaleLowerCase();
  const results = [...people.values()].filter((person) =>
    person.label.toLocaleLowerCase().includes(search) || person.id.toLocaleLowerCase().includes(search));
  const resultIds = new Set(results.map((person) => person.id));
  const filteredRelationships = search
    ? pedigree.relationships.filter((edge) => resultIds.has(edge.parent_id) || resultIds.has(edge.child_id))
    : pedigree.relationships;

  useLayoutEffect(() => {
    if (focusTreeHeading.current) treeHeading.current?.focus();
    focusTreeHeading.current = false;
  }, [reveal]);

  function changeFocus(id: string) {
    setFocusId(id);
    setExpanded((current) => new Set([...current, id]));
    setReveal({ id });
  }

  function openPanel(next: 'people' | 'profile') {
    setOptionsOpen(false);
    const active = document.activeElement;
    if (active instanceof HTMLElement && !panelRef.current?.contains(active)) panelTrigger.current = active;
    setPanel(next);
  }

  function closePanel() {
    setPanel(undefined);
    const trigger = panelTrigger.current;
    (trigger?.isConnected ? trigger : findButton.current)?.focus({ preventScroll: true });
  }

  function closeOptions() {
    if (optionsOpen) optionsButton.current?.focus();
    setOptionsOpen(false);
  }

  useLayoutEffect(() => {
    if (!panel) return;
    const target = panel === 'people'
      ? searchInput.current
      : panelRef.current?.querySelector<HTMLElement>('#profile-title');
    target?.focus({ preventScroll: true });
    if (panelRef.current) panelRef.current.scrollTop = 0;
  }, [panel]);

  function selectProfile(id: string) {
    setSelectedId(id);
    openPanel('profile');
    if (view === 'pedigree') {
      changeFocus(id);
    } else if (included.has(id)) {
      setReveal({ id });
    } else {
      setWholeFamily(false);
      changeFocus(id);
    }
  }

  function toggleBranch(id: string) {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  if (!focus || !selected) {
    return (
      <section className="pane state-panel" aria-labelledby="empty-title">
        <h2 id="empty-title">This pedigree is empty</h2>
        <p>This dataset contains no profiles to browse.</p>
      </section>
    );
  }

  return (
    <div
      className="workspace"
      onKeyDown={(event) => {
        if (event.key === 'Escape' && panel) { event.preventDefault(); closePanel(); }
        else if (event.key === 'Escape' && optionsOpen) closeOptions();
      }}
    >
      <section className="pane pedigree-pane" aria-labelledby="pedigree-title">
        <div className="pane-heading">
          <div className="workspace-identity">
            {title
              ? <h1 id="pedigree-title" ref={treeHeading} tabIndex={-1}>{title}</h1>
              : <h2 id="pedigree-title" ref={treeHeading} tabIndex={-1}>Pedigree</h2>}
          </div>

          <div className="workspace-tools">
            <button
              className="tree-options-button"
              type="button"
              ref={optionsButton}
              aria-controls="tree-view-options"
              aria-expanded={optionsOpen}
              onClick={() => { setPanel(undefined); setOptionsOpen(!optionsOpen); }}
            >
              Options
            </button>

            <div id="tree-view-options" className="tree-view-options" data-open={optionsOpen}>
              {reportHref && <a className="study-link" href={reportHref}>Read study</a>}
              {view === 'family' && (
                <select
                  aria-label="Tree coverage"
                  value={wholeFamily ? 'all' : 'branch'}
                  onChange={(event) => {
                    setWholeFamily(event.target.value === 'all');
                    setReveal({ id: focusId });
                    closeOptions();
                  }}
                >
                  <option value="all">Whole family</option>
                  <option value="branch">Focused branch</option>
                </select>
              )}
              <div className="view-switch" role="group" aria-label="Pedigree view">
                <button
                  type="button"
                  aria-pressed={view === 'family'}
                  onClick={() => { setView('family'); closeOptions(); }}
                >
                  Family
                </button>
                <button
                  type="button"
                  aria-pressed={view === 'pedigree'}
                  onClick={() => { setView('pedigree'); closeOptions(); }}
                >
                  Pedigree
                </button>
                <button
                  type="button"
                  aria-pressed={view === 'table'}
                  onClick={() => { setView('table'); closeOptions(); }}
                >
                  Table
                </button>
              </div>
            </div>

            <button
              ref={findButton}
              type="button"
              className="find-person"
              aria-expanded={Boolean(panel)}
              aria-controls="people-panel"
              onClick={() => {
                if (panel === 'people') closePanel();
                else openPanel('people');
              }}
            >
              <span className="icon icon-search" aria-hidden="true" /> Find a person
            </button>
          </div>
        </div>

        {view === 'table'
          ? (
            <RelationshipTable
              relationships={filteredRelationships}
              people={people}
              selectedId={selected.id}
              onSelect={selectProfile}
              filtered={Boolean(search)}
            />
          )
          : (
            <Tree
              layout={layout}
              mode={view}
              focus={focus}
              selectedId={selected.id}
              selectedFromDirectory={reveal}
              expanded={expanded}
              onSelect={(id) => { setSelectedId(id); openPanel('profile'); }}
              onToggleBranch={view === 'family' && !wholeFamily ? toggleBranch : undefined}
              onShowTable={() => setView('table')}
            />
          )}
      </section>

      <aside
        ref={panelRef}
        id="people-panel"
        className="pane people-pane"
        data-panel={panel}
        hidden={!panel}
        aria-label="Person details and search"
      >
        <div className="drawer-bar">
          <div className="drawer-tabs" role="tablist" aria-label="Inspector view">
            <button
              type="button"
              role="tab"
              aria-selected={panel === 'profile'}
              onClick={() => setPanel('profile')}
            >
              Profile
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={panel === 'people'}
              onClick={() => setPanel('people')}
            >
              All people ({people.size})
            </button>
          </div>
          <button type="button" className="drawer-close" onClick={closePanel}>Close</button>
        </div>

        <form
          className="drawer-search"
          onSubmit={(event) => { event.preventDefault(); if (results.length) selectProfile(results[0].id); }}
        >
          <label htmlFor="profile-search" className="sr-only">Search people by name or ID</label>
          <div className="search-field">
            <span className="icon icon-search" aria-hidden="true" />
            <input
              id="profile-search"
              type="search"
              placeholder="Search people…"
              ref={searchInput}
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
                if (panel !== 'people') setPanel('people');
              }}
            />
          </div>
        </form>

        {panel === 'people' && (
          <section className="people-directory" aria-label="Search people">
            <p className="sr-only" role="status">
              {search ? `${results.length} matching ${results.length === 1 ? 'profile' : 'profiles'}` : ''}
            </p>
            {results.length > 0 ? (
              <ul className="people-list" aria-label={search ? 'Search results' : 'All profiles'}>
                {results.map((person) => {
                  const { name } = splitPersonLabel(person.label);
                  return (
                    <li key={person.id}>
                      <button
                        type="button"
                        className="directory-profile"
                        aria-label={person.label}
                        aria-pressed={person.id === selected.id}
                        onClick={() => selectProfile(person.id)}
                      >
                        <Avatar person={person} />
                        <span className="directory-description">
                          <strong>{name}</strong>
                          <span className="directory-meta">{profileSummary(person)}</span>
                        </span>
                        <span className="directory-arrow" aria-hidden="true">›</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <div className="no-results">
                <strong>No matching profiles</strong>
                <p>Try another name or ID.</p>
                <button
                  type="button"
                  className="text-button"
                  onClick={() => { setQuery(''); searchInput.current?.focus(); }}
                >
                  Clear search
                </button>
              </div>
            )}
          </section>
        )}

        {panel === 'profile' && (
          <ProfileDetails
            person={selected}
            people={people}
            onSelect={selectProfile}
            onFocus={selected.id !== focus.id || view === 'table' ? () => {
              focusTreeHeading.current = true;
              setWholeFamily(false);
              changeFocus(selected.id);
              setPanel(undefined);
              if (view === 'table') setView('family');
            } : undefined}
          />
        )}
      </aside>
    </div>
  );
}
