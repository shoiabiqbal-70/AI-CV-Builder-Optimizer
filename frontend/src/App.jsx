import { useEffect, useState } from 'react'
import { api, savedSession, saveSession } from './api.js'
import InterviewScreen from './components/InterviewScreen.jsx'
import MonitorScreen from './components/MonitorScreen.jsx'
import ResultsScreen from './components/ResultsScreen.jsx'
import ReviewScreen from './components/ReviewScreen.jsx'
import StartScreen from './components/StartScreen.jsx'

// The backend's stage decides which screen is shown, so the two can never disagree.
const STEPS = [
  ['start', 'Job'],
  ['interview', 'Questions'],
  ['review', 'Check facts'],
  ['completed', 'Your CV'],
]

export default function App() {
  const [session, setSession] = useState(savedSession) // { id, token }
  const [state, setState] = useState(null) // the latest SessionState from the backend
  const [busy, setBusy] = useState('') // a message while a request is running
  const [error, setError] = useState('')
  const [waking, setWaking] = useState(false)
  const [monitoring, setMonitoring] = useState(window.location.hash === '#monitoring')

  useEffect(() => {
    const onHash = () => setMonitoring(window.location.hash === '#monitoring')
    window.addEventListener('hashchange', onHash)
    // The free server sleeps when nobody uses it. Say so if it does not answer quickly.
    const timer = setTimeout(() => setWaking(true), 2500)
    api
      .health()
      .then(() => session && api.state(session).then(setState))
      .catch((problem) => {
        if (problem.status === 404) leave() // the saved session has expired
        else setError(problem.message)
      })
      .finally(() => {
        clearTimeout(timer)
        setWaking(false)
      })
    return () => window.removeEventListener('hashchange', onHash)
  }, []) // run once, when the page opens

  // Run one request: show a message, block double clicks and catch errors in a single place.
  async function run(message, task) {
    setBusy(message)
    setError('')
    try {
      return await task()
    } catch (problem) {
      setError(problem.message)
    } finally {
      setBusy('')
    }
  }

  function leave() {
    saveSession(null)
    setSession(null)
    setState(null)
  }

  const start = (input) =>
    run(input.cvFile ? 'Reading your CV and the job…' : 'Reading the job…', async () => {
      const created = await api.create(input)
      const next = { id: created.session_id, token: created.token }
      saveSession(next)
      setSession(next)
      setState(created)
    })

  async function remove() {
    if (!window.confirm('Delete this session, your answers and your CV? This cannot be undone.')) return
    await run('Deleting…', async () => {
      await api.remove(session)
      leave()
    })
  }

  // These two stages mean that a step failed half-way. Show the screen that can try it again.
  const screens = { reading_answer: 'interview', writing: 'review' }
  const stage = state ? (screens[state.stage] ?? state.stage) : 'start'
  const shared = { session, state, setState, run, busy }

  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="#">CV Builder</a>
        <ol className="steps" aria-label="Progress">
          {STEPS.map(([key, label]) => (
            <li key={key} aria-current={key === stage ? 'step' : undefined}>{label}</li>
          ))}
        </ol>
        {session && <button className="quiet" onClick={remove} disabled={!!busy}>Delete my data</button>}
      </header>

      {waking && <p className="notice" role="status">The server is waking up. This takes about a minute.</p>}
      {error && <p className="notice error" role="alert">{error}</p>}
      {busy && <p className="notice working" role="status">{busy}</p>}

      <main>
        {monitoring ? (
          <MonitorScreen run={run} />
        ) : (
          <>
            {stage === 'start' && <StartScreen onStart={start} busy={busy} />}
            {stage === 'interview' && <InterviewScreen {...shared} />}
            {stage === 'review' && <ReviewScreen {...shared} />}
            {stage === 'completed' && <ResultsScreen {...shared} onNew={leave} />}
          </>
        )}
      </main>

      <footer>
        <p>Sessions are deleted after 24 hours. Your name, email and phone number are never sent to the AI model.</p>
        <a href={monitoring ? '#' : '#monitoring'}>{monitoring ? 'Back to the CV' : 'Monitoring'}</a>
      </footer>
    </div>
  )
}
