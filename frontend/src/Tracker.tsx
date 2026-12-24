import { useState } from 'react'
import type { Match } from './api'

export type Stage = 'Saved' | 'Applying' | 'Applied' | 'Interview' | 'Offer' | 'Closed'
export type Saved = { job: Match; stage: Stage; sample: boolean }
export const STAGES: Stage[] = ['Saved', 'Applying', 'Applied', 'Interview', 'Offer', 'Closed']

export function Tracker({ items, onStage, onExplore, view, onView }: { items: Saved[]; onStage: (item: Saved, stage: Stage) => void; onExplore: () => void; view: 'board' | 'list'; onView: (view: 'board' | 'list') => void }) {
  const [dragged, setDragged] = useState<Saved | null>(null)
  return <><div className="section-title"><div><span className="eyebrow">STAY ORGANISED</span><h2>Your tracker</h2><p>Track applications you update manually.</p></div><div className="view-switch"><button className={view === 'board' ? 'selected' : ''} onClick={() => onView('board')}>Board</button><button className={view === 'list' ? 'selected' : ''} onClick={() => onView('list')}>List</button></div></div>
    {!items.length ? <div className="empty-state">No saved jobs yet. Explore Jobs and save one to get started.<br/><button className="outline-button" onClick={onExplore}>Explore jobs →</button></div> : view === 'list' ? items.map(item => <Card key={`${item.sample}-${item.job.job_id}`} item={item} onStage={onStage} onDrag={setDragged} />) : <div className="board">{STAGES.map(stage => <section key={stage} className="board-column" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (dragged) onStage(dragged, stage); setDragged(null) }}><h3>{stage} <span>{items.filter(i => i.stage === stage).length}</span></h3>{items.filter(i => i.stage === stage).map(item => <Card key={`${item.sample}-${item.job.job_id}`} item={item} onStage={onStage} onDrag={setDragged} />)}{!items.some(i => i.stage === stage) && <div className="board-empty">Drop a job here</div>}</section>)}</div>}
    <p className="muted-note">Your tracker stays in this browser on this device. Moving a card does not submit an application.</p></>
}

function Card({ item, onStage, onDrag }: { item: Saved; onStage: (item: Saved, stage: Stage) => void; onDrag: (item: Saved | null) => void }) {
  return <article className="job-card tracker-card" draggable onDragStart={() => onDrag(item)} onDragEnd={() => onDrag(null)}><div className="tracker-row"><div><strong>{item.job.title}</strong><small>{item.job.company} · {item.job.location}</small></div><select aria-label={`Status for ${item.job.title}`} value={item.stage} onChange={e => onStage(item, e.target.value as Stage)}>{STAGES.map(stage => <option key={stage}>{stage}</option>)}</select></div>{item.sample && <span className="sample-label">Sample job</span>}</article>
}
