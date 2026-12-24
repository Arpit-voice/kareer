import { useEffect, useRef, useState, type FormEvent } from 'react'
import { api, type Match, type Message, type ResumeComparison, type Session } from './api'

type Pane = 'chat' | 'jobs' | 'tracker' | 'resume' | 'search'
type Stage = 'Saved' | 'Applying' | 'Applied' | 'Interview' | 'Offer' | 'Closed'
type Saved = { job: Match; stage: Stage; sample: boolean }
const STAGES: Stage[] = ['Saved', 'Applying', 'Applied', 'Interview', 'Offer', 'Closed']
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
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const savedId = localStorage.getItem('kareer.session')
    const start = savedId ? api.getSession(savedId).catch(() => api.createSession()) : api.createSession()
    start.then(s => { setSession(s); setMessages(s.messages); localStorage.setItem('kareer.session', s.id); setMode('live') })
      .catch(() => setMode('sample'))
  }, [])
  useEffect(() => { localStorage.setItem('kareer.saved', JSON.stringify(saved)) }, [saved])
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [messages, busy])

  const jobs = mode === 'sample' ? SAMPLE_JOBS : session?.matches || []
  const activeJob = selected || jobs[0] || null
  const isSaved = (job: Match) => saved.some(s => s.job.job_id === job.job_id && s.sample === (mode === 'sample'))
  function save(job: Match) { if (!isSaved(job)) setSaved(items => [...items, { job, stage: 'Saved', sample: mode === 'sample' }]) }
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
    { id: 'tracker', icon: '▥', label: 'Tracker' }, { id: 'resume', icon: '▤', label: 'Resumes' }, { id: 'search', icon: '☷', label: 'Your search' },
  ]
  return <div className="app-shell">
    <aside className="sidebar"><div className="brand">kareer<span>.</span></div><nav>{nav.map(n => <button key={n.id} className={pane === n.id ? 'active' : ''} onClick={() => { setPane(n.id); setError('') }}><span className="nav-icon">{n.icon}</span>{n.label}{n.id === 'tracker' && saved.length > 0 && <span className="count">{saved.length}</span>}</button>)}</nav><div className="sidebar-bottom"><div className="avatar">K</div><div><strong>Your career workspace</strong><small>Made for your next move</small></div></div></aside>
    <main className={'workspace ' + (pane !== 'chat' ? 'split' : '')}>
      <section className="chat-panel"><header className="topbar"><button className="location-pill" onClick={() => setPane('search')}>⌑ &nbsp; Your search · India <span>⌄</span></button><div className="top-actions"><span className={'mode ' + mode}>{mode === 'loading' ? 'Connecting…' : mode === 'live' ? '● Connected' : '● Sample mode'}</span>{mode !== 'loading' && <button className="mode-switch" onClick={() => { setMode(mode === 'live' ? 'sample' : session ? 'live' : 'sample'); setSelected(null); setAnalysis(null); setError(''); setMessages(mode === 'live' ? [] : session?.messages || []) }}>{mode === 'live' ? 'Try sample' : session ? 'Use live' : 'Sample only'}</button>}<button className="dark-button" onClick={() => setPane('tracker')}>↗ &nbsp; Tracker</button></div></header>
        <div className="chat-scroll"><div className="chat-content"><div className="welcome"><div className="spark">✳</div><div><span className="eyebrow">YOUR CAREER, IN MOTION</span><h1>Good work starts here.</h1><p>Tell me what you’re looking for. I’ll help you find opportunities that fit and keep everything moving.</p></div></div>
          {messages.length === 0 && <div className="starter-grid"><button onClick={() => send('I am looking for an AI engineer role in Bengaluru.')}><strong>Find my next role</strong><span>Explore opportunities that fit →</span></button><button onClick={() => setPane('resume')}><strong>Make my resume stronger</strong><span>Compare it to a role →</span></button><button onClick={() => setPane('tracker')}><strong>Organise my search</strong><span>Keep track of applications →</span></button></div>}
          {messages.map((m, i) => <div className={'message ' + m.role} key={i}>{m.role === 'assistant' && <div className="mini-avatar">✳</div>}<div className="bubble">{m.content}</div></div>)}
          {busy && <div className="thinking">✳ &nbsp; Working on it…</div>}<div ref={end} /></div></div>
        <div className="composer-wrap">{error && <div className="error" role="alert">{error}</div>}<form className="composer" onSubmit={(e: FormEvent) => { e.preventDefault(); send() }}><textarea value={draft} onChange={e => setDraft(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() } }} placeholder="Message Kareer" aria-label="Message Kareer" rows={2}/><div className="composer-bottom"><button type="button" className="subtle" onClick={() => setPane('search')}>✧ &nbsp; Your search</button><div><span className="hint">Enter to send</span><button className="send" aria-label="Send message" disabled={busy || !draft.trim()}>↑</button></div></div></form><p className="disclaimer">Kareer can make mistakes. Check important details on the original posting.</p></div>
      </section>
      {pane !== 'chat' && <section className="side-panel"><header className="panel-header"><div><span className="panel-back" onClick={() => setPane('chat')}>←</span><strong>{nav.find(n => n.id === pane)?.label}</strong></div><button className="icon-button" aria-label="Close panel" onClick={() => setPane('chat')}>×</button></header>
      <div className="panel-body">
        {mode === 'sample' && <div className="sample-note"><strong>Sample mode</strong> · Example roles and responses are fictional. Connect the backend for AI and live listings.</div>}
        {pane === 'jobs' && <><div className="section-title"><div><span className="eyebrow">DISCOVER</span><h2>Jobs for you</h2><p>{mode === 'sample' ? 'Explore example roles in India.' : 'Matches based on your conversation.'}</p></div><span className="round-icon">✧</span></div>{jobs.length === 0 && <div className="empty-state">No matches yet. Tell Kareer what kind of work you want and ask it to find jobs.</div>}{jobs.map(job => <article className={'job-card ' + (selected?.job_id === job.job_id ? 'selected' : '')} key={job.job_id}><button className="job-main" onClick={() => setSelected(job)}><span className="company-icon">{job.company.charAt(0)}</span><span><strong>{job.title}</strong><small>{job.company} · {job.location}</small></span><span className="arrow">↗</span></button><p>{job.reason}</p>{selected?.job_id === job.job_id && <div className="evidence"><b>From the {mode === 'sample' ? 'sample ' : ''}posting</b>{job.evidence.map(q => <blockquote key={q}>“{q}”</blockquote>)}{job.url && <a href={job.url} target="_blank" rel="noreferrer">View original posting ↗</a>}</div>}<div className="card-actions"><button onClick={() => save(job)}>{isSaved(job) ? '✓ Saved' : '+ Save job'}</button><button onClick={() => { setSelected(job); setAnalysis(null); setPane('resume') }}>Compare resume →</button></div></article>)}</>}
        {pane === 'tracker' && <><div className="section-title"><div><span className="eyebrow">STAY ORGANISED</span><h2>Your tracker</h2><p>Keep your opportunities in one place.</p></div></div>{saved.length === 0 ? <div className="empty-state">No saved jobs yet. Explore Jobs and save one to get started.<br/><button className="outline-button" onClick={() => setPane('jobs')}>Explore jobs →</button></div> : saved.map(item => <article className="job-card" key={`${item.sample}-${item.job.job_id}`}><div className="tracker-row"><div><strong>{item.job.title}</strong><small>{item.job.company} · {item.job.location}</small></div><select aria-label={`Status for ${item.job.title}`} value={item.stage} onChange={e => setSaved(items => items.map(s => s.job.job_id === item.job.job_id && s.sample === item.sample ? { ...s, stage: e.target.value as Stage } : s))}>{STAGES.map(stage => <option key={stage}>{stage}</option>)}</select></div>{item.sample && <span className="sample-label">Sample job</span>}</article>)}<p className="muted-note">Your tracker is stored in this browser on this device.</p></>}
        {pane === 'resume' && <><div className="section-title"><div><span className="eyebrow">YOUR EXPERIENCE</span><h2>Resume comparison</h2><p>See how your experience relates to a role.</p></div></div><label className="field-label">Choose a job<select value={activeJob?.job_id ?? ''} onChange={e => { setSelected(jobs.find(j => j.job_id === Number(e.target.value)) || null); setAnalysis(null) }}><option value="" disabled>Select a job</option>{jobs.map(j => <option key={j.job_id} value={j.job_id}>{j.title} · {j.company}</option>)}</select></label><label className="field-label">Paste your resume text<textarea value={resume} onChange={e => setResume(e.target.value)} placeholder="Paste your skills, experience and projects here…" rows={9}/></label><p className="muted-note">{mode === 'live' ? 'Your resume text and the selected posting are sent to the configured AI provider for this comparison.' : 'Sample mode uses a simple keyword comparison on this device; it is not an AI assessment.'} Avoid including contact details or other sensitive information.</p><div className="resume-actions"><button className="outline-button" onClick={() => setResume(SAMPLE_RESUME)}>Use sample resume</button><button className="dark-button" disabled={busy} onClick={compare}>{busy ? 'Comparing…' : 'Compare resume →'}</button></div>{analysis && <div className="analysis">{([['Strengths', analysis.strengths], ['Areas to review', analysis.gaps], ['Suggestions', analysis.suggestions]] as [string, string[]][]).map(([title, items]) => <div key={title}><h3>{title}</h3><ul>{items.map((item, i) => <li key={i}>{item}</li>)}</ul></div>)}</div>}</>}
        {pane === 'search' && <><div className="section-title"><div><span className="eyebrow">YOUR PREFERENCES</span><h2>Your search</h2><p>Tell Kareer what matters to you in the chat.</p></div></div><div className="preference-card"><span>LOCATION</span><strong>{session?.profile.locations.length ? session.profile.locations.join(', ') : 'India'}</strong><span>LOOKING FOR</span><strong>{session?.profile.target_roles.length ? session.profile.target_roles.join(', ') : 'Tell us about your ideal role'}</strong><span>WORK STYLE</span><strong>{session?.profile.remote === 'required' ? 'Remote' : 'Open to options'}</strong></div><button className="outline-button" onClick={() => setPane('chat')}>Update in chat →</button></>}
      </div></section>}
    </main>
  </div>
}
