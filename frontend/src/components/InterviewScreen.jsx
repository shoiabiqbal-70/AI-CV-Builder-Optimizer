import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import GapList from './GapList.jsx'
import VoiceButton from './VoiceButton.jsx'

// Screens 2 and 3: the interview chat, with the gap analysis beside it in Path B.
export default function InterviewScreen({ session, state, setState, run, busy }) {
  const [text, setText] = useState('')
  const [sending, setSending] = useState('') // shows the answer at once, before the server replies
  const box = useRef(null)
  const end = useRef(null)
  const { question, transcript, gaps } = state

  // After each turn, scroll to the newest question and put the cursor back in the answer box.
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'nearest' })
    if (!busy) box.current?.focus()
  }, [transcript.length, question?.number, busy])

  async function send(action, answer = '') {
    setSending(action === 'answer' ? answer : '')
    const next = await run('Reading your answer…', () => api.answer(session, action, answer))
    setSending('')
    if (next) {
      setText('') // keep the text if it failed, so nothing has to be typed again
      setState(next)
    } else {
      api.state(session).then(setState).catch(() => {}) // the answer may already be saved
    }
  }

  function submit(event) {
    event.preventDefault()
    if (text.trim() && !busy) send('answer', text)
  }

  return (
    <div className={gaps ? 'split' : 'single'}>
      {gaps && <GapList gaps={gaps} before={state.ats_before} />}
      <section className="panel chat" aria-label="Interview">
        <div className="chat-head">
          <h2>{state.job?.title || 'Interview'}</h2>
          {question && <span>Question {question.number} of at most {question.limit}</span>}
        </div>
        {state.warnings.map((w) => <p key={w} className="warning">{w}</p>)}

        <div className="messages" aria-live="polite">
          {transcript.map((turn, i) => (
            <div key={i}>
              <p className="them">{turn.question}</p>
              <p className="me">{turn.answer}</p>
            </div>
          ))}
          {question?.notice && <p className="hint">{question.notice}</p>}
          {question && <p className="them">{question.text}</p>}
          {sending && <p className="me">{sending}</p>}
          <div ref={end} />
        </div>

        {question ? (
          <form onSubmit={submit}>
            <label className="field">
              Your answer
              <textarea
                ref={box}
                rows="3"
                value={text}
                maxLength="2000"
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && submit(e)}
                placeholder="Names, dates and numbers help"
              />
            </label>
            <div className="actions">
              <button className="primary" disabled={!text.trim() || !!busy}>Send answer</button>
              <VoiceButton disabled={!!busy} onText={(words) => setText((old) => `${old} ${words}`.trim().slice(0, 2000))} />
              <button type="button" onClick={() => send('no_experience')} disabled={!!busy}>I don’t have this</button>
              <button type="button" className="quiet" onClick={() => send('finish')} disabled={!!busy}>Finish and check facts</button>
            </div>
          </form>
        ) : (
          // The model failed after saving the answer. The backend carries on from that point.
          <div className="actions">
            <p>Your answer is saved, but the next question did not arrive.</p>
            <button className="primary" onClick={() => send('no_experience')} disabled={!!busy}>Try again</button>
          </div>
        )}
      </section>
    </div>
  )
}
