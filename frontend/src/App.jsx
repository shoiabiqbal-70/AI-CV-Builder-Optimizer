import { useEffect, useState } from 'react'
import { api, savedSession, saveSession } from './api.js'
import InterviewScreen from './components/InterviewScreen.jsx'
import Logo from './components/Logo.jsx'
import { AnswersView, JobView } from './components/LookBack.jsx'
import MonitorScreen from './components/MonitorScreen.jsx'
import ResultsScreen from './components/ResultsScreen.jsx'
import ReviewScreen from './components/ReviewScreen.jsx'
import StartScreen from './components/StartScreen.jsx'
import { applyTheme, savedTheme } from './theme.js'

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
  const [view, setView] = useState('') // an earlier step the user is looking back at
  const [busy, setBusy] = useState('') // a message while a request is running
  const [error, setError] = useState('')
  const [waking, setWaking] = useState(false)
  const [theme, setTheme] = useState(savedTheme)
  const [monitoring, setMonitoring] = useState(window.location.hash === '#monitoring')

  useEffect(() => applyTheme(theme), [theme])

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
  const landing = stage === 'start' && !monitoring

  // A new screen starts at its top.
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' })
  }, [stage, monitoring, view])

  useEffect(() => setView(''), [stage]) // moving on always shows the new screen

  function startOver() {
    if (window.confirm('Start with another job? You will leave this CV, so download it first if you want to keep it.')) leave()
  }

  async function finishInterview() {
    if (!window.confirm('Finish the questions and check your facts? You cannot come back to the questions.')) return
    const next = await run('Opening your facts…', () => api.answer(session, 'finish'))
    if (next) setState(next)
  }

  async function changeFacts() {
    if (!window.confirm('Go back to your facts? This CV, your line edits and the extra texts will be replaced when you generate again.')) return
    const next = await run('Opening your facts…', () => api.reopen(session))
    if (next) setState(next)
  }

  const position = STEPS.findIndex(([key]) => key === stage)
  const stageLabel = STEPS[position]?.[1]
  const canFinish = state?.stage === 'interview'

  // The steps at the top. An earlier step opens for reading; the facts open for editing.
  function openStep(key) {
    if (monitoring) window.location.hash = ''
    if (key === stage) setView('')
    else if (key === 'review') stage === 'completed' ? changeFacts() : finishInterview()
    else setView(key)
  }

  const shared = { session, state, setState, run, busy }

  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="#" aria-label="Proovita home"><Logo /></a>
        {landing ? (
          <nav className="links" aria-label="On this page">
            <a href="#features">Features</a>
            <a href="#designs">Designs</a>
            <a href="#how">How it works</a>
            <a href="#faq">Questions</a>
          </nav>
        ) : (
          <ol className="steps" aria-label="Progress">
            {STEPS.map(([key, label], index) => {
              const open = index <= position || (key === 'review' && canFinish)
              return (
                <li key={key}>
                  <button type="button" aria-current={key === (view || stage) ? 'step' : undefined} disabled={!open || !!busy} title={open ? undefined : 'Finish the step before this one first'} onClick={() => openStep(key)}>{label}</button>
                </li>
              )
            })}
          </ol>
        )}
        <button className="small" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>{theme === 'dark' ? 'Light' : 'Dark'}<span className="wide-only"> mode</span></button>
        {session && <button className="quiet" onClick={remove} disabled={!!busy}>Delete my data</button>}
      </header>

      {waking && <p className="notice" role="status">The server is waking up. This takes about a minute.</p>}
      {error && (
        <div className="notice error" role="alert">
          <p>{error}</p>
          <button className="small" onClick={() => setError('')}>Close</button>
        </div>
      )}
      {busy && <p className="working" role="status"><span className="orbit" aria-hidden="true" />{busy}</p>}

      <main>
        {monitoring && <MonitorScreen run={run} />}
        {!monitoring && view === 'start' && <JobView job={state?.job} back={stageLabel} onBack={() => setView('')} onNew={startOver} />}
        {!monitoring && view === 'interview' && <AnswersView transcript={state?.transcript ?? []} back={stageLabel} onBack={() => setView('')} />}
        {/* The current screen is hidden, not removed, so text that is not saved yet stays in it. */}
        <div hidden={monitoring || !!view}>
          {stage === 'start' && <StartScreen onStart={start} busy={busy} />}
          {stage === 'interview' && <InterviewScreen {...shared} />}
          {stage === 'review' && <ReviewScreen {...shared} />}
          {stage === 'completed' && <ResultsScreen {...shared} onNew={startOver} onChangeFacts={changeFacts} />}
        </div>
      </main>

      <footer>
        <p>Sessions are deleted after 24 hours. Your name, email and phone number are never sent to the AI model.</p>
        <a href={monitoring ? '#' : '#monitoring'}>{monitoring ? 'Back to the CV' : 'Monitoring'}</a>
      </footer>
    </div>
  )
}
