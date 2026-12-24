import { useState } from 'react'
import { api, type Profile, type ResumeProfile, type Session } from './api'

type SaveProfile = (patch: Partial<Profile>) => Promise<boolean>

const split = (value: string) => value.split(',').map(x => x.trim()).filter(Boolean)

export function ProfileOverview({ session, onSave, onResume }: { session: Session | null; onSave: SaveProfile; onResume: () => void }) {
  const [background, setBackground] = useState(session?.profile.background || '')
  const [summary, setSummary] = useState(session?.profile.summary || '')
  const [saved, setSaved] = useState(false)
  return <><div className="section-title"><div><span className="eyebrow">ABOUT YOU</span><h2>Your profile</h2><p>Review the context Kareer AI uses for advice and matching.</p></div></div>
    <div className="form-card"><label className="field-label">Background, projects and education<textarea rows={8} value={background} onChange={e => setBackground(e.target.value)} placeholder="Upload your resume or add your experience and projects here." /></label><label className="field-label">Career goals<textarea rows={3} value={summary} onChange={e => setSummary(e.target.value)} placeholder="What do you want to do next?" /></label><p className="muted-note">Profile information is stored with your session on the server. Inactive sessions older than 24 hours are removed when a new session is created. Avoid sensitive personal details.</p><div className="resume-actions"><button className="outline-button" onClick={onResume}>Upload resume</button><button className="dark-button" disabled={!session} onClick={async () => setSaved(await onSave({ background, summary }))}>Save profile</button></div>{saved && <p className="message-note">Profile saved.</p>}</div></>
}

export function Preferences({ session, onSave }: { session: Session | null; onSave: SaveProfile }) {
  const p = session?.profile
  const [roles, setRoles] = useState(p?.target_roles.join(', ') || '')
  const [locations, setLocations] = useState(p?.locations.join(', ') || '')
  const [skills, setSkills] = useState(p?.skills.join(', ') || '')
  const [seniority, setSeniority] = useState(p?.seniority || '')
  const [jobType, setJobType] = useState(p?.job_type || 'any')
  const [remote, setRemote] = useState(p?.remote || 'no_preference')
  const [wants, setWants] = useState(p?.wants.join(', ') || '')
  const [dealbreakers, setDealbreakers] = useState(p?.dealbreakers.join(', ') || '')
  const [stage, setStage] = useState<Profile['stage']>(p?.stage || '')
  const [availability, setAvailability] = useState(p?.availability || '')
  const [expectedPay, setExpectedPay] = useState(p?.expected_pay || '')
  const [saved, setSaved] = useState(false)
  return <div className="preferences">
    <div className="section-title"><div><span className="eyebrow">YOUR PREFERENCES</span><h2>Your search</h2><p>These settings guide matching and can be changed any time.</p></div></div>
    {!session && <div className="sample-note">Connect to the live service to save preferences.</div>}
    <div className="form-card"><h3>The job you want</h3>
      <label className="field-label">Target roles <span className="field-hint">Separate multiple values with commas</span><input value={roles} onChange={e => setRoles(e.target.value)} placeholder="Full-stack engineer, AI engineer" /></label>
      <label className="field-label">Locations <span className="field-hint">Leave blank for all available India locations</span><input value={locations} onChange={e => setLocations(e.target.value)} placeholder="Bengaluru, Noida, Hyderabad" /></label>
      <div className="form-grid"><label className="field-label">Experience<select value={seniority} onChange={e => setSeniority(e.target.value)}><option value="">Any</option><option value="intern">Intern</option><option value="entry">Entry level</option><option value="mid">Mid level</option><option value="senior">Senior</option><option value="staff">Staff</option></select></label>
      <label className="field-label">Job type<select value={jobType} onChange={e => setJobType(e.target.value as 'any' | 'internship')}><option value="any">Any</option><option value="internship">Internships</option></select></label></div>
      <label className="field-label">Work style<select value={remote} onChange={e => setRemote(e.target.value as Profile['remote'])}><option value="no_preference">Any</option><option value="preferred">Remote preferred</option><option value="required">Remote only</option></select></label>
    </div><div className="form-card"><h3>About you</h3><label className="field-label">Skills<input value={skills} onChange={e => setSkills(e.target.value)} placeholder="React, TypeScript, Python" /></label><div className="form-grid"><label className="field-label">Career stage<select value={stage} onChange={e => setStage(e.target.value as Profile['stage'])}><option value="">Not specified</option><option value="student">Student</option><option value="graduate">Graduate</option><option value="working">Working</option></select></label><label className="field-label">Availability<input value={availability} onChange={e => setAvailability(e.target.value)} placeholder="e.g. 1 month" /></label></div><label className="field-label">Expected pay (optional)<input value={expectedPay} onChange={e => setExpectedPay(e.target.value)} placeholder="e.g. ₹50,000 per month" /></label><label className="field-label">What matters to you<input value={wants} onChange={e => setWants(e.target.value)} placeholder="Mentorship, product ownership" /></label><label className="field-label">Dealbreakers<input value={dealbreakers} onChange={e => setDealbreakers(e.target.value)} placeholder="Weekly on-call, relocation" /></label><p className="muted-note">Internship filtering uses job titles, so some internships may be missed. Pay and availability guide the AI; they are not strict filters when employers do not publish details.</p></div>
    <button className="dark-button" disabled={!session} onClick={async () => { const ok = await onSave({ target_roles: split(roles), locations: split(locations), skills: split(skills), seniority: (seniority || null) as Profile['seniority'], job_type: jobType, remote, wants: split(wants), dealbreakers: split(dealbreakers), stage, availability, expected_pay: expectedPay }); setSaved(ok) }}>Save preferences</button>{saved && <span className="saved-note"> Saved. Search again to refresh results.</span>}
  </div>
}

export function ResumeUpload({ session, onSave, onText }: { session: Session | null; onSave: SaveProfile; onText: (text: string) => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [draft, setDraft] = useState<ResumeProfile | null>(null)
  const [background, setBackground] = useState('')
  const [skills, setSkills] = useState('')
  const [roles, setRoles] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  async function extract() {
    if (!session || !file) return
    setBusy(true); setMessage('')
    try {
      const result = await api.resumeProfile(session.id, file)
      setDraft(result); setBackground(result.background); setSkills(result.skills.join(', ')); setRoles(result.target_roles.join(', ')); onText(result.resume_text)
    } catch (e) { setMessage((e as Error).message) } finally { setBusy(false) }
  }
  async function useProfile() {
    const update: Partial<Profile> = { background, skills: split(skills) }
    if (roles.trim()) update.target_roles = split(roles)
    if (await onSave(update)) setMessage('Profile saved. Your next chat response and searches can use it.')
    else setMessage('Could not save the profile. Please try again.')
  }
  return <div className="resume-upload"><div className="section-title"><div><span className="eyebrow">YOUR EXPERIENCE</span><h2>Your resume</h2><p>Upload a resume to create a profile you can review and edit.</p></div></div>
    <div className="form-card"><div className="upload-box"><strong>Upload your resume</strong><p>PDF, DOCX or TXT · up to 2 MB</p><label className="outline-button upload-label">Choose file<input type="file" accept=".pdf,.docx,.txt" onChange={e => { setFile(e.target.files?.[0] || null); setDraft(null); setMessage('') }} /></label>{file && <span className="filename">{file.name}</span>}</div>
      <p className="muted-note">When you choose “Analyze resume,” the file is sent to Kareer AI’s server and its extracted text to Groq. The upload is processed temporarily and may briefly use the server’s temporary storage; it is not kept as a resume file. The extracted text stays in this browser until you leave or refresh. The draft profile is saved with your session only if you select “Use profile.” Sessions are accessible via a private browser identifier and are not protected by accounts. Remove sensitive details first.</p>
      <button className="dark-button" disabled={!file || !session || busy} onClick={extract}>{busy ? 'Analyzing…' : 'Analyze resume'}</button>{!session && <p className="muted-note">Connect to the live service to analyze your resume.</p>}
    </div>
    {draft && <div className="form-card"><h3>Review your profile</h3><p className="muted-note">AI extraction can be wrong. Edit these details before using them.</p><label className="field-label">Background<textarea rows={6} value={background} onChange={e => setBackground(e.target.value)} /></label><label className="field-label">Skills, separated by commas<input value={skills} onChange={e => setSkills(e.target.value)} /></label><label className="field-label">Target roles, optional<input value={roles} onChange={e => setRoles(e.target.value)} placeholder="e.g. Software engineer, AI intern" /></label><button className="dark-button" onClick={useProfile}>Use profile</button></div>}
    {session?.profile.background && !draft && <div className="form-card"><h3>Saved profile</h3><p>{session.profile.background}</p><p className="muted-note">{session.profile.skills.join(' · ')}</p></div>}
    {message && <p className="message-note" role="status">{message}</p>}
  </div>
}
