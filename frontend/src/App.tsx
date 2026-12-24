import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, type JobDetail, type Match, type Message, type Profile, type ResumeComparison, type Session } from './api'
import { Preferences, ProfileOverview, ResumeUpload } from './WorkspacePanels'
import { Tracker, type Saved, type Stage } from './Tracker'
import { MessageContent } from './MessageContent'

type Pane = 'chat' | 'jobs' | 'tracker' | 'resume' | 'search' | 'profile'
const SAMPLE_RESUME = 'Software engineer with experience building React and TypeScript applications. Built Python APIs using FastAPI and PostgreSQL. Created a search project using embeddings and language models. Comfortable with Git and Docker.'
const SAMPLE_JOBS: Match[] = [
  { job_id: -1, rank: 0, score: 8, title: 'AI Application Engineer', company: 'Northstar Labs (sample)', location: 'Bengaluru, India', remote: false, url: '', closed: false, verdict: null, reason: 'A sample role for someone interested in Python, language models, and building useful products.', evidence: ['Build AI-powered applications with Python and APIs.', 'Work with product teams on search and retrieval.'] },
  { job_id: -2, rank: 1, score: 7, title: 'Full Stack Developer', company: 'Monsoon Works (sample)', location: 'Pune, India · Hybrid', remote: false, url: '', closed: false, verdict: null, reason: 'A sample role combining React, backend APIs, and ownership across a product.', evidence: ['Build interfaces with React and TypeScript.', 'Design and maintain backend services.'] },
  { job_id: -3, rank: 2, score: 7, title: 'Backend Engineer', company: 'Atlas Digital (sample)', location: 'Hyderabad, India', remote: false, url: '', closed: false, verdict: null, reason: 'A sample backend role focused on Python services and data.', evidence: ['Develop Python APIs and work with PostgreSQL.', 'Improve reliability and observability.'] },
]

function readSaved(): Saved[] { try { return JSON.parse(localStorage.getItem('kareer.saved') || '[]') as Saved[] } catch { return [] } }

export default function App() {
  const [session, setSession] = useState<Session | null>(null)
  const [mode, setMode] = useState<'loading' | 'live' | 'sample'>('loading')
  const [pane, setPane] = useState<Pane>('chat')
  const [messages, setMessages] = useState<Message[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState<Match | null>(null)
  const [saved, setSaved] = useState<Saved[]>(readSaved)
  const [resume, setResume] = useState('')
  const [analysis, setAnalysis] = useState<ResumeComparison | null>(null)
  const [resumeTab, setResumeTab] = useState<'resume' | 'compare'>('resume')
  const [detail, setDetail] = useState<JobDetail | null>(null)
  const [expanded, setExpanded] = useState(false)
  const [trackerView, setTrackerView] = useState<'board' | 'list'>('board')
  const end = useRef<HTMLDivElement>(null)

  async function connect() {
    setMode('loading')
    const savedId = localStorage.getItem('kareer.session')
    try {
      const s = await (savedId ? api.getSession(savedId).catch(() => api.createSession()) : api.createSession())
      setSession(s); setMessages(s.messages); localStorage.setItem('kareer.session', s.id); setMode('live'); setError('')
    } catch { setMode('sample'); setError('The live service is unavailable. You can retry the connection; sample jobs are fictional.') }
  }
  useEffect(() => { void connect() }, [])
  useEffect(() => { localStorage.setItem('kareer.saved', JSON.stringify(saved)) }, [saved])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [messages, busy])

  const jobs = mode === 'sample' ? SAMPLE_JOBS : session?.matches || []
  const activeJob = selected || jobs[0] || null
  const isSaved = (job: Match) => saved.some(s => s.job.job_id === job.job_id && s.sample === (mode === 'sample'))
  function save(job: Match) { if (!isSaved(job)) setSaved(items => [...items, { job, stage: 'Saved', sample: mode === 'sample' }]) }
  async function saveProfile(patch: Partial<Profile>): Promise<boolean> {
    if (!session) return false
    try { setSession(await api.editProfile(session.id, patch)); setError(''); return true }
    catch (e) { setError((e as Error).message); return false }
  }
  async function selectJob(job: Match) {
    setSelected(job); setDetail(null)
    if (mode === 'live') {
      try { const result = await api.job(job.job_id); setDetail(result) }
      catch { setError('Could not load the full job description. Please use the original posting link.') }
    }
  }
  async function refreshJobs() {
    if (!session || mode !== 'live' || busy) return
    setBusy(true); setError('')
    try { const next = await api.refreshMatches(session.id); setSession(next) }
    catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }
  async function send(text = draft) {
    if (!text.trim() || busy || mode === 'loading') return
    const message = text.trim(); setDraft(''); setError(''); setBusy(true)
    setMessages(m => [...m, { role: 'user', content: message }])
    if (mode === 'sample' || !session) {
      setMessages(m => [...m, { role: 'assistant', content: 'This is a sample conversation. Explore the example India-based roles in Jobs, save one to your tracker, or try a sample resume comparison. Connect the backend to use AI-powered conversation and live job search.' }])
      setBusy(false); return
    }
    try { const next = await api.chat(session.id, message); setSession(next); setMessages(next.messages); if (next.matches.length) setPane('jobs') }
    catch (e) { setError((e as Error).message); setMessages(session.messages); setDraft(message) }
    finally { setBusy(false) }
  }
  async function compare() {
    if (!activeJob || resume.trim().length < 50) { setError('Choose a job and enter at least 50 characters of resume text.'); return }
    setError(''); setAnalysis(null); setBusy(true)
    try {
      if (mode === 'sample') {
        const lower = resume.toLowerCase()
        const words = ['Python', 'React', 'TypeScript', 'PostgreSQL', 'API'].filter(w => lower.includes(w.toLowerCase()) && activeJob.evidence.join(' ').toLowerCase().includes(w.toLowerCase()))
        setAnalysis({ strengths: words.length ? [`Shared terms found in your text and this sample posting: ${words.join(', ')}.`] : ['No shared technical terms detected in this simple sample comparison.'], gaps: ['This sample comparison does not assess qualifications or infer missing skills.'], suggestions: ['Describe relevant work with specific outcomes and only include experience you actually have.'] })
      } else setAnalysis(await api.compareResume(activeJob.job_id, resume))
    } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }
  const nav: { id: Pane; icon: string; label: string }[] = [
    { id: 'chat', icon: '▱', label: 'Chat' }, { id: 'jobs', icon: '▣', label: 'Jobs' },
    { id: 'tracker', icon: '▥', label: 'Tracker' }, { id: 'resume', icon: '▤', label: 'Resumes' }, { id: 'search', icon: '☷', label: 'Your search' }, { id: 'profile', icon: '◉', label: 'Profile' },
  ]
  return <div className="app-shell">
    <aside className="sidebar"><div className="brand">kareer AI<span>.</span></div><nav>{nav.map(n => <button key={n.id} className={pane === n.id ? 'active' : ''} onClick={() => { setPane(n.id); setError('') }}><span className="nav-icon">{n.icon}</span>{n.label}{n.id === 'tracker' && saved.length > 0 && <span className="count">{saved.length}</span>}</button>)}</nav><div className="sidebar-bottom"><div className="avatar">K</div><div><strong>Your career workspace</strong><small>Made for your next move</small></div></div></aside>
    <main className={'workspace ' + (pane !== 'chat' ? 'split' : '') + (expanded && pane !== 'chat' ? ' expanded' : '')}>
      <section className="chat-panel"><header className="topbar"><button className="location-pill" onClick={() => setPane('search')}>⌑ &nbsp; Your search · India <span>⌄</span></button><div className="top-actions"><span className={'mode ' + mode}>{mode === 'loading' ? 'Connecting…' : mode === 'live' ? '● Connected' : '● Sample mode'}</span>{mode !== 'loading' && <button className="mode-switch" onClick={() => { if (mode === 'sample' && !session) { void connect(); return } setMode(mode === 'live' ? 'sample' : 'live'); setSelected(null); setAnalysis(null); setError(''); setMessages(mode === 'live' ? [] : session?.messages || []) }}>{mode === 'live' ? 'Try sample' : session ? 'Use live' : 'Retry connection'}</button>}<button className="dark-button" onClick={() => setPane('tracker')}>↗ &nbsp; Tracker</button></div></header>
        <div className="chat-scroll"><div className="chat-content"><div className="welcome"><div className="spark">✳</div><div><span className="eyebrow">YOUR CAREER, IN MOTION</span><h1>Good work starts here.</h1><p>Tell me what you’re looking for. I’ll help you find opportunities that fit and keep everything moving.</p></div></div>
          {messages.length === 0 && <div className="starter-grid"><button onClick={() => send('I am looking for an AI engineer role in Bengaluru.')}><strong>Find my next role</strong><span>Explore opportunities that fit →</span></button><button onClick={() => setPane('resume')}><strong>Make my resume stronger</strong><span>Compare it to a role →</span></button><button onClick={() => setPane('tracker')}><strong>Organise my search</strong><span>Keep track of applications →</span></button></div>}
          {messages.map((m, i) => <div className={'message ' + m.role} key={i}>{m.role === 'assistant' && <div className="mini-avatar">✳</div>}<div className="bubble">{m.role === 'assistant' ? <MessageContent text={m.content} /> : m.content}</div></div>)}
          {busy && <div className="thinking">✳ &nbsp; Working on it…</div>}<div ref={end} /></div></div>
        <div className="composer-wrap">{error && <div className="error" role="alert">{error}</div>}<form className="composer" onSubmit={(e: FormEvent) => { e.preventDefault(); send() }}><textarea value={draft} onChange={e => setDraft(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} placeholder="Message Kareer AI" aria-label="Message Kareer AI" rows={2}/><div className="composer-bottom"><button type="button" className="subtle" onClick={() => setPane('search')}>✧ &nbsp; Your search</button><div><button type="button" className="attach-button" onClick={() => { setResumeTab('resume'); setPane('resume') }}>⌁ &nbsp; Attach resume</button><span className="hint">Enter to send</span><button className="send" aria-label="Send message" disabled={busy || !draft.trim()}>↑</button></div></div></form><p className="disclaimer">Kareer AI can make mistakes. Check important details on the original posting.</p></div>
      </section>
      {pane !== 'chat' && <section className="side-panel"><header className="panel-header"><div><button className="panel-back" aria-label="Back to chat" onClick={() => { setPane('chat'); setExpanded(false) }}>←</button><strong>{nav.find(n => n.id === pane)?.label}</strong></div><div><button className="icon-button" aria-label={expanded ? 'Exit full screen' : 'Expand panel'} onClick={() => setExpanded(!expanded)}>⤢</button><button className="icon-button" aria-label="Close panel" onClick={() => { setPane('chat'); setExpanded(false) }}>×</button></div></header>
      <div className="panel-body">
        {mode === 'sample' && <div className="sample-note"><strong>Sample mode</strong> · Example roles and responses are fictional. Connect the backend for AI and live listings.</div>}
        {pane === 'jobs' && <><div className="section-title"><div><span className="eyebrow">DISCOVER</span><h2>Jobs for you</h2><p>{mode === 'sample' ? 'Explore example roles in India.' : 'Matches based on your conversation.'}</p></div><button className="outline-button" disabled={mode !== 'live' || busy} onClick={refreshJobs}>{busy ? 'Searching…' : 'Find jobs'}</button></div><p className="muted-note">India-based listings from public company boards. Check the original posting before applying.</p>{jobs.length === 0 && <div className="empty-state">No matches yet. Tell Kareer AI what kind of work you want and ask it to find jobs.</div>}{jobs.map(job => <article className={'job-card ' + (selected?.job_id === job.job_id ? 'selected' : '')} key={job.job_id}><button className="job-main" onClick={() => selectJob(job)}><span className="company-icon">{job.company.charAt(0)}</span><span><strong>{job.title}</strong><small>{job.company} · {job.location}</small></span><span className="arrow">↗</span></button><p>{job.reason}</p>{job.last_seen_at && <p className="muted-note">Last checked {new Date(job.last_seen_at).toLocaleDateString()}</p>}{selected?.job_id === job.job_id && <div className="evidence"><b>From the {mode === 'sample' ? 'sample ' : ''}posting</b>{job.evidence.map(q => <blockquote key={q}>“{q}”</blockquote>)}{detail?.id === job.job_id && <div className="job-description"><h3>Full description</h3><p>{detail.description}</p></div>}{job.url && <a href={job.url} target="_blank" rel="noreferrer">View original posting ↗</a>}</div>}<div className="card-actions"><button onClick={() => save(job)}>{isSaved(job) ? '✓ Saved' : '+ Save job'}</button><button onClick={() => { setSelected(job); setAnalysis(null); setResumeTab('compare'); setPane('resume') }}>Compare resume →</button></div></article>)}</>}
        {pane === 'tracker' && <Tracker items={saved} view={trackerView} onView={setTrackerView} onExplore={() => setPane('jobs')} onStage={(item, stage: Stage) => setSaved(items => items.map(s => s.job.job_id === item.job.job_id && s.sample === item.sample ? { ...s, stage } : s))} />}
        {pane === 'resume' && <><div className="view-switch resume-tabs"><button className={resumeTab === 'resume' ? 'selected' : ''} onClick={() => setResumeTab('resume')}>Your resume</button><button className={resumeTab === 'compare' ? 'selected' : ''} onClick={() => setResumeTab('compare')}>Compare with a job</button></div>{resumeTab === 'resume' ? <ResumeUpload session={mode === 'live' ? session : null} onSave={saveProfile} onText={setResume} /> : <><div className="section-title"><div><span className="eyebrow">YOUR EXPERIENCE</span><h2>Resume comparison</h2><p>See how your experience relates to a role.</p></div></div><label className="field-label">Choose a job<select value={activeJob?.job_id ?? ''} onChange={e => { setSelected(jobs.find(j => j.job_id === Number(e.target.value)) || null); setAnalysis(null) }}><option value="" disabled>Select a job</option>{jobs.map(j => <option key={j.job_id} value={j.job_id}>{j.title} · {j.company}</option>)}</select></label><label className="field-label">Paste your resume text<textarea value={resume} onChange={e => setResume(e.target.value)} placeholder="Paste your skills, experience and projects here…" rows={9}/></label><p className="muted-note">{mode === 'live' ? 'Your resume text and the selected posting are sent to the configured AI provider for this comparison.' : 'Sample mode uses a simple keyword comparison on this device; it is not an AI assessment.'} Avoid including contact details or other sensitive information.</p><div className="resume-actions"><button className="outline-button" onClick={() => setResume(SAMPLE_RESUME)}>Use sample resume</button><button className="dark-button" disabled={busy} onClick={compare}>{busy ? 'Comparing…' : 'Compare resume →'}</button></div>{analysis && <div className="analysis">{([['Strengths', analysis.strengths], ['Areas to review', analysis.gaps], ['Suggestions', analysis.suggestions]] as [string, string[]][]).map(([title, items]) => <div key={title}><h3>{title}</h3><ul>{items.map((item, i) => <li key={i}>{item}</li>)}</ul></div>)}</div>}</>}</>}
        {pane === 'search' && <Preferences key={session?.id || 'sample'} session={mode === 'live' ? session : null} onSave={saveProfile} />}
        {pane === 'profile' && <ProfileOverview key={session?.id || 'sample'} session={mode === 'live' ? session : null} onSave={saveProfile} onResume={() => { setResumeTab('resume'); setPane('resume') }} />}
      </div></section>}
    </main>
  </div>
}
