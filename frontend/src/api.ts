export type Profile = {
  summary: string
  target_roles: string[]
  skills: string[]
  seniority: 'intern' | 'entry' | 'mid' | 'senior' | 'staff' | null
  locations: string[]
  remote: 'required' | 'preferred' | 'no_preference'
  wants: string[]
  dealbreakers: string[]
  avoid_companies: string[]
}

export type Message = { role: 'user' | 'assistant'; content: string }

export type Match = {
  job_id: number
  rank: number
  score: number
  reason: string
  evidence: string[]
  verdict: 'good' | 'bad' | null
  title: string
  company: string
  location: string
  remote: boolean
  url: string
  closed: boolean
}

export type Session = { id: string; profile: Profile; messages: Message[]; matches: Match[] }

export type Stats = { open_jobs: number; companies: number; last_refresh: string | null }

export type ResumeComparison = { strengths: string[]; gaps: string[]; suggestions: string[] }

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const base = import.meta.env.VITE_API_BASE_URL || ''
  const res = await fetch(`${base}/api${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new Error(body?.detail ?? `Request failed (${res.status})`)
  }
  return res.json()
}

export const api = {
  createSession: () => call<Session>('/sessions', { method: 'POST' }),
  getSession: (id: string) => call<Session>(`/sessions/${id}`),
  chat: (id: string, message: string) =>
    call<Session>(`/sessions/${id}/chat`, { method: 'POST', body: JSON.stringify({ message }) }),
  editProfile: (id: string, update: Partial<Profile>) =>
    call<Session>(`/sessions/${id}/profile`, { method: 'PATCH', body: JSON.stringify(update) }),
  refreshMatches: (id: string) => call<Session>(`/sessions/${id}/matches`, { method: 'POST' }),
  feedback: (id: string, job_id: number, verdict: 'good' | 'bad') =>
    call<{ ok: boolean }>(`/sessions/${id}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ job_id, verdict }),
    }),
  stats: () => call<Stats>('/stats'),
  compareResume: (job_id: number, resume: string) => call<ResumeComparison>('/resume/compare', {
    method: 'POST', body: JSON.stringify({ job_id, resume }),
  }),
}
