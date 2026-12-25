// Every call to the backend goes through this file.

const BASE = '/api/v1'
const SAVED = 'cv-session'

// sessionStorage lets the user reload the page without losing the interview. It is private to
// this tab and is cleared when the tab closes. It can be blocked, so every use is protected.
export function savedSession() {
  try {
    return JSON.parse(sessionStorage.getItem(SAVED))
  } catch {
    return null
  }
}

export function saveSession(session) {
  try {
    if (session) sessionStorage.setItem(SAVED, JSON.stringify(session))
    else sessionStorage.removeItem(SAVED)
  } catch {
    // The app still works without it. Only resuming after a reload is lost.
  }
}

// Send a request and turn every failure into an Error with a message we can show.
async function send(method, path, { session, json, form } = {}) {
  const headers = {}
  if (session) headers['X-Session-Token'] = session.token
  if (json) headers['Content-Type'] = 'application/json'
  let response
  try {
    response = await fetch(BASE + path, { method, headers, body: json ? JSON.stringify(json) : form })
  } catch {
    throw new Error('The server cannot be reached. Check your connection and try again.')
  }
  if (response.ok) return response
  const body = await response.json().catch(() => ({}))
  const error = new Error(body.message || 'Something went wrong. Please try again.')
  error.status = response.status
  throw error
}

const read = async (promise) => (await promise).json()
const at = (session, path = '') => `/sessions/${session.id}${path}`

// `look` holds the design, whether to print the photo, and the user's own color.
const query = (look) => new URLSearchParams(look).toString()

export const api = {
  health: () => send('GET', '/health'),
  metrics: () => read(send('GET', '/metrics')),

  create({ jobText, jobFile, cvFile }) {
    const form = new FormData()
    form.append('job_description', jobText)
    if (jobFile) form.append('job_file', jobFile)
    if (cvFile) form.append('cv_file', cvFile) // the backend picks the path from this file
    return read(send('POST', '/sessions', { form }))
  },

  state: (session) => read(send('GET', at(session), { session })),
  answer: (session, action, answer = '') => read(send('POST', at(session, '/answers'), { session, json: { action, answer } })),
  saveProfile: (session, profile) => read(send('PUT', at(session, '/profile'), { session, json: { profile } })),
  generate: (session) => read(send('POST', at(session, '/generate'), { session })),
  report: (session) => read(send('GET', at(session, '/report'), { session })),
  activity: (session) => read(send('GET', at(session, '/activity'), { session })),
  coverLetter: (session) => read(send('POST', at(session, '/cover-letter'), { session })),
  templates: () => read(send('GET', '/templates')),
  async photo(session) {
    const response = await send('GET', at(session, '/photo'), { session })
    return response.status === 204 ? null : response.blob() // 204 means there is no photo
  },
  savePhoto(session, file) {
    const form = new FormData()
    form.append('photo_file', file)
    return send('PUT', at(session, '/photo'), { session, form })
  },
  deletePhoto: (session) => send('DELETE', at(session, '/photo'), { session }),
  preview: async (session, look) => (await send('GET', at(session, `/preview?${query(look)}`), { session })).blob(),

  remove: (session) => send('DELETE', at(session), { session }),

  interviewPrep: (session) => read(send('POST', at(session, '/interview-prep'), { session })),
  outreach: (session) => read(send('POST', at(session, '/outreach'), { session })),
  editLine: (session, before, after) => read(send('PUT', at(session, '/lines'), { session, json: { before, after } })),
  reopen: (session) => read(send('POST', at(session, '/reopen'), { session })),

  // A normal link cannot send the session token, so fetch the file first and then save it.
  async download(session, path, name, look) {
    const response = await send('GET', at(session, `${path}?${query(look)}`), { session })
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = name
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  },
}
