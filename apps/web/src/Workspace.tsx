import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Avatar, Tree } from './Tree';
import { Text } from './ui';
import { branchPeople, indexPeople, initialFocus, layoutBranch, relationshipLabel } from './pedigree';
import type { IndexedPerson, Pedigree, PeopleIndex, Relationship } from './pedigree';

function relativeCount(edges: Relationship[], key: 'parent_id' | 'child_id') {
  return new Set(edges.map((edge) => edge[key])).size;
}

function profileSummary(person: IndexedPerson) {
  const parents = relativeCount(person.parents, 'parent_id');
  const children = relativeCount(person.children, 'child_id');
  const links = [];
  if (parents) links.push(`${parents} ${parents === 1 ? 'parent' : 'parents'}`);
  if (children) links.push(`${children} ${children === 1 ? 'child' : 'children'}`);
  return links.join(' · ') || 'No linked profiles';
}

type SelectProfile = (id: string) => void;

function ProfileDetails({ person, people, onSelect, onFocus }: {
  person: IndexedPerson;
  people: PeopleIndex;
  onSelect: SelectProfile;
  onFocus?: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const focusHeading = useRef(false);

  useLayoutEffect(() => {
    if (focusHeading.current) heading.current?.focus();
    focusHeading.current = false;
  }, [person.id]);

  function relatives(edges: Relationship[], key: 'parent_id' | 'child_id') {
    if (edges.length === 0) return <p className="no-relatives">None in this pedigree</p>;
    return <ul className="relative-list">
      {edges.map((edge) => <li key={JSON.stringify([edge[key], edge.kind])}>
        <button type="button" className="relative-link" onClick={(event) => {
          focusHeading.current = event.detail === 0;
          onSelect(edge[key]);
        }}>
          {people.get(edge[key])?.label}<span className="relative-kind">{relationshipLabel(edge.kind)}</span>
        </button>
      </li>)}
    </ul>;
  }

  return <section className="profile-inspector" aria-labelledby="profile-title">
    <div className="inspector-heading">
      <Avatar person={person} large />
      <div className="inspector-identity">
        <p className="section-label">Selected profile</p>
        <h3 id="profile-title" ref={heading} tabIndex={-1}>{person.label}</h3>
      </div>
    </div>
    {onFocus && <button type="button" className="focus-button" onClick={onFocus}>
      <span className="icon icon-focus" aria-hidden="true" /> Focus tree on {person.label}
    </button>}
    <div className="relatives">
      <details key={`${person.id}-parents`} open={person.parents.length > 0}>
        <summary>Parents <Text variant="label" className="relation-count">{relativeCount(person.parents, 'parent_id')}</Text></summary>
        {relatives(person.parents, 'parent_id')}
      </details>
      <details key={`${person.id}-children`} open={person.parents.length === 0 && person.children.length > 0}>
        <summary>Children <Text variant="label" className="relation-count">{relativeCount(person.children, 'child_id')}</Text></summary>
        {relatives(person.children, 'child_id')}
      </details>
    </div>
  </section>;
}

function RelationshipTable({ relationships, people, selectedId, onSelect, filtered }: {
  relationships: Relationship[];
  people: PeopleIndex;
  selectedId: string;
  onSelect: SelectProfile;
  filtered: boolean;
}) {
  if (relationships.length === 0) return <div className="state-panel">
    <h3>{filtered ? 'No matching relationships' : 'No recorded relationships'}</h3>
    <p>{filtered ? 'Try another name or clear the search.' : 'You can still open profiles from the People panel.'}</p>
  </div>;

  return <div className="table-viewport" role="region" aria-label="Relationship table" tabIndex={0}>
    <table>
      <caption className="sr-only">Parent–child relationships in the synthetic pedigree</caption>
      <thead><tr><th scope="col">Parent</th><th scope="col">Child</th><th scope="col">Type</th></tr></thead>
      <tbody>
        {relationships.map((edge) => <tr key={JSON.stringify([edge.parent_id, edge.child_id, edge.kind])}
          className={edge.parent_id === selectedId || edge.child_id === selectedId ? 'selected-row' : undefined}>
          <td><button type="button" aria-pressed={edge.parent_id === selectedId} onClick={() => onSelect(edge.parent_id)}>{people.get(edge.parent_id)?.label}</button></td>
          <td><button type="button" aria-pressed={edge.child_id === selectedId} onClick={() => onSelect(edge.child_id)}>{people.get(edge.child_id)?.label}</button></td>
          <td><span className="kind-label">{relationshipLabel(edge.kind)}</span></td>
        </tr>)}
      </tbody>
    </table>
  </div>;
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
  const [view, setView] = useState<'tree' | 'table'>('tree');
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
  const included = useMemo(() => wholeFamily ? new Set(people.keys()) : branchPeople(people, focusId, expanded), [people, focusId, expanded, wholeFamily]);
  const layout = useMemo(() => layoutBranch(people, included, focusId), [people, included, focusId]);
  const focus = people.get(focusId);
  const selected = people.get(selectedId);
  const search = query.trim().toLocaleLowerCase();
  const results = [...people.values()].filter((person) =>
    person.label.toLocaleLowerCase().includes(search) || person.id.toLocaleLowerCase().includes(search));
  const resultIds = new Set(results.map((person) => person.id));
  const filteredRelationships = search ? pedigree.relationships.filter((edge) =>
    resultIds.has(edge.parent_id) || resultIds.has(edge.child_id)) : pedigree.relationships;

  useLayoutEffect(() => {
    if (focusTreeHeading.current) treeHeading.current?.focus();
    focusTreeHeading.current = false;
  }, [reveal]);

  function changeFocus(id: string) {
    setWholeFamily(false);
    setFocusId(id);
    setExpanded(new Set([id]));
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
    const target = panel === 'people' ? searchInput.current : panelRef.current?.querySelector<HTMLElement>('#profile-title');
    target?.focus({ preventScroll: true });
    if (panelRef.current) panelRef.current.scrollTop = 0;
  }, [panel]);

  function selectProfile(id: string) {
    setSelectedId(id);
    openPanel('profile');
    if (included.has(id)) setReveal({ id });
    else changeFocus(id);
  }

  function toggleBranch(id: string) {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  if (!focus || !selected) return <section className="pane state-panel" aria-labelledby="empty-title">
    <p className="state-mark" aria-hidden="true"><span className="icon icon-tree" /></p>
    <h2 id="empty-title">This pedigree is empty</h2>
    <p>The synthetic dataset contains no profiles to browse.</p>
  </section>;

  return <div className="workspace" onKeyDown={(event) => {
    if (event.key === 'Escape' && panel) { event.preventDefault(); closePanel(); }
    else if (event.key === 'Escape' && optionsOpen) closeOptions();
  }}>
    <section className="pane pedigree-pane" aria-labelledby="pedigree-title">
      <div className="pane-heading">
        <div className="workspace-identity">
          {title ? <h1 id="pedigree-title" ref={treeHeading} tabIndex={-1}>{title}</h1>
            : <h2 id="pedigree-title" ref={treeHeading} tabIndex={-1}>Pedigree</h2>}
          <p className="pane-subtitle">{view === 'tree'
            ? `${included.size} of ${people.size} profiles visible`
            : `${filteredRelationships.length} ${filteredRelationships.length === 1 ? 'relationship' : 'relationships'}`}
          </p>
        </div>
        <div className="workspace-tools">
          <button className="tree-options-button" type="button" ref={optionsButton} aria-controls="tree-view-options"
            aria-expanded={optionsOpen} onClick={() => { setPanel(undefined); setOptionsOpen(!optionsOpen); }}>Tree options</button>
          <div id="tree-view-options" className="tree-view-options" data-open={optionsOpen}>
            {reportHref && <a className="study-link" href={reportHref}>Read study</a>}
            {view === 'tree' && <select aria-label="Tree coverage" value={wholeFamily ? 'all' : 'branch'} onChange={(event) => {
              setWholeFamily(event.target.value === 'all');
              setReveal({ id: focusId });
              closeOptions();
            }}>
              <option value="all">Whole family</option>
              <option value="branch">Focused branch</option>
            </select>}
            <div className="view-switch" role="group" aria-label="Pedigree view">
              <button type="button" aria-pressed={view === 'tree'} onClick={() => { setView('tree'); closeOptions(); }}><span className="icon icon-tree" aria-hidden="true" /> Tree</button>
              <button type="button" aria-pressed={view === 'table'} onClick={() => { setView('table'); closeOptions(); }}><span className="icon icon-table" aria-hidden="true" /> Table</button>
            </div>
          </div>
          <button ref={findButton} type="button" className="find-person" aria-expanded={Boolean(panel)} aria-controls="people-panel" onClick={() => {
            if (panel === 'people') closePanel();
            else openPanel('people');
          }}>Find a person</button>
        </div>
      </div>
      {view === 'tree'
        ? <Tree layout={layout} focus={focus} selectedId={selected.id} selectedFromDirectory={reveal}
          expanded={expanded} onSelect={(id) => { setSelectedId(id); openPanel('profile'); }}
          onToggleBranch={wholeFamily ? undefined : toggleBranch} onShowTable={() => setView('table')} />
        : <RelationshipTable relationships={filteredRelationships} people={people} selectedId={selected.id} onSelect={selectProfile} filtered={Boolean(search)} />}
    </section>

    <aside ref={panelRef} id="people-panel" className="pane people-pane" data-panel={panel} hidden={!panel} aria-labelledby="people-title">
      <button type="button" className="drawer-close" onClick={closePanel}>Close panel</button>
      <section className="people-directory">
        <div className="directory-heading"><h2 id="people-title">People</h2><Text variant="label" className="directory-count">{people.size}</Text></div>
        <p className="pane-subtitle">Read-only workspace</p>
        <form role="search" onSubmit={(event) => { event.preventDefault(); if (results.length) selectProfile(results[0].id); }}>
          <label htmlFor="profile-search" className="sr-only">Search people by name or ID</label>
          <div className="search-field"><span className="icon icon-search" aria-hidden="true" />
            <input id="profile-search" type="search" placeholder="Search people…" ref={searchInput} value={query} onChange={(event) => setQuery(event.target.value)} />
          </div>
        </form>
        <p className="sr-only" role="status">{search ? `${results.length} matching ${results.length === 1 ? 'profile' : 'profiles'}` : ''}</p>
        {results.length > 0
          ? <ul className="people-list" aria-label={search ? 'Search results' : 'All profiles'}>
            {results.map((person) => <li key={person.id}>
              <button type="button" className="directory-profile" aria-pressed={person.id === selected.id} onClick={() => selectProfile(person.id)}>
                <Avatar person={person} />
                <span className="directory-description"><strong>{person.label}</strong><small>{profileSummary(person)}</small></span>
                <span className="directory-arrow" aria-hidden="true">›</span>
              </button>
            </li>)}
          </ul>
          : <div className="no-results"><strong>No matching profiles</strong><p>Try another name or fixture ID.</p><button type="button" className="text-button" onClick={() => { setQuery(''); searchInput.current?.focus(); }}>Clear search</button></div>}
      </section>
      <ProfileDetails person={selected} people={people} onSelect={selectProfile}
        onFocus={selected.id !== focus.id || view === 'table' ? () => {
          focusTreeHeading.current = true;
          changeFocus(selected.id);
          setPanel(undefined);
          setView('tree');
        } : undefined} />
    </aside>
  </div>;
}
