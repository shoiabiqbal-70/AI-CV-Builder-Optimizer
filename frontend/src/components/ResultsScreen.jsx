import { useEffect, useState } from 'react'
import { api } from '../api.js'
import ActivityPanel from './ActivityPanel.jsx'
import AtsReport from './AtsReport.jsx'
import ChangeLog from './ChangeLog.jsx'
import CVPaper from './CVPaper.jsx'
import DesignPreview from './DesignPreview.jsx'
import { CoverLetter, InterviewPrep, Outreach } from './Extras.jsx'
import LineEditor from './LineEditor.jsx'
import PhotoPicker from './PhotoPicker.jsx'
import TemplatePicker from './TemplatePicker.jsx'

const TABS = [['design', 'Design'], ['edit', 'Edit and proof'], ['score', 'Score'], ['letter', 'Cover letter'], ['interview', 'Interview'], ['outreach', 'LinkedIn'], ['activity', 'Activity']]
const COLORS = [['1f4e79', 'Navy'], ['0f766e', 'Teal'], ['166534', 'Green'], ['6d28d9', 'Violet'], ['9d174d', 'Berry'], ['b45309', 'Amber'], ['334155', 'Slate']]

// Screen 5: the CV on the left, and everything you can do with it on the right.
export default function ResultsScreen({ session, state, setState, run, busy, onNew }) {
  const [result, setResult] = useState(null)
  const [events, setEvents] = useState([])
  const [tab, setTab] = useState('design')
  const [selected, setSelected] = useState(null)
  const [template, setTemplate] = useState('classic')
  const [accent, setAccent] = useState('') // empty means the design's own color
  const [photo, setPhoto] = useState(true) // print the photo, if there is one
  const [version, setVersion] = useState(0) // goes up when the photo or a line changes, to redraw the preview
  const look = { template, photo, accent }

  useEffect(() => {
    run('Loading your CV…', async () => {
      const [report, activity] = await Promise.all([api.report(session), api.activity(session)])
      setResult(report)
      setEvents(activity)
    })
  }, [session.id])

  if (!result) return null

  // Run a request that returns the whole result, then refresh the activity list.
  const update = (message, task) =>
    run(message, async () => {
      setResult(await task())
      setEvents(await api.activity(session))
      return true
    })

  async function saveLine(line, text) {
    if (await update('Saving your change…', () => api.editLine(session, line.text, text))) {
      setSelected(null)
      setVersion((n) => n + 1)
    }
  }

  function editSentence(line) {
    setSelected(line)
    setTab('edit')
  }

  async function changeFacts() {
    if (!window.confirm('Go back to your facts? This CV, your line edits and the extra texts will be replaced when you generate again.')) return
    const next = await run('Opening your facts…', () => api.reopen(session))
    if (next) setState(next)
  }

  const file = (format, label) => () => run(`Preparing the ${label}…`, () => api.download(session, `/files/${format}`, format === 'json' ? 'resume.json' : `CV.${format}`, look))
  const name = result.document.contact.name

  return (
    <div className="results">
      <div className="left">
        <div className="toolbar">
          <button className="primary" onClick={file('pdf', 'PDF')} disabled={!!busy}>Download PDF</button>
          <button onClick={file('docx', 'Word file')} disabled={!!busy}>Word</button>
          <button onClick={file('txt', 'text')} disabled={!!busy} title="For pasting into application forms">Plain text</button>
          <button onClick={file('json', 'JSON file')} disabled={!!busy} title="JSON Resume, for other CV tools">JSON</button>
          <button className="quiet" onClick={changeFacts} disabled={!!busy}>Change my facts</button>
        </div>
        {tab === 'edit' ? <CVPaper document={result.document} selected={selected} onSelect={setSelected} /> : <DesignPreview session={session} look={look} version={version} />}
      </div>

      <div className="right">
        <div className="tabs" role="group" aria-label="Tools">
          {TABS.map(([id, label]) => <button key={id} type="button" aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</button>)}
        </div>
        <div className="panel">
          {tab === 'design' && (
            <>
              <TemplatePicker value={template} onChange={setTemplate} busy={busy} />
              <section>
                <h2>Color</h2>
                <div className="swatches">
                  <button type="button" className="small" aria-pressed={!accent} onClick={() => setAccent('')}>Original</button>
                  {COLORS.map(([color, label]) => <button key={color} type="button" className="swatch" style={{ background: `#${color}` }} aria-label={label} title={label} aria-pressed={accent === color} onClick={() => setAccent(color)} />)}
                  <label className="own-color">Your own <input type="color" value={`#${accent || '6d28d9'}`} onChange={(e) => setAccent(e.target.value.slice(1))} /></label>
                </div>
                <p className="help">Very light colors are darkened a little so your CV stays easy to read.</p>
              </section>
              <section>
                <h2>Photo</h2>
                <PhotoPicker session={session} run={run} busy={busy} onChange={() => setVersion((n) => n + 1)} />
                <label className="check"><input type="checkbox" checked={photo} onChange={(e) => setPhoto(e.target.checked)} />Print the photo on the CV</label>
              </section>
            </>
          )}
          {tab === 'edit' && <LineEditor line={selected} profile={state.profile} busy={busy} onSave={saveLine} />}
          {tab === 'score' && (
            <>
              <AtsReport before={result.ats_before} after={result.ats_after} match={result.match} />
              {result.change_log.length > 0 && <ChangeLog changes={result.change_log} />}
            </>
          )}
          {tab === 'letter' && (
            <CoverLetter result={result} busy={busy} onEdit={editSentence}
              onWrite={() => update('Writing and checking your letter. This can take a minute…', () => api.coverLetter(session))}
              onDownload={(format) => run('Preparing your letter…', () => api.download(session, `/cover-letter/${format}`, `Cover-letter.${format}`, { template, accent }))} />
          )}
          {tab === 'interview' && <InterviewPrep questions={result.interview_prep} busy={busy} onWrite={() => update('Preparing your interview. This can take a minute…', () => api.interviewPrep(session))} />}
          {tab === 'outreach' && <Outreach texts={result.outreach} name={name} busy={busy} onWrite={() => update('Writing and checking your texts. This can take a minute…', () => api.outreach(session))} />}
          {tab === 'activity' && <ActivityPanel events={events} />}
        </div>
        <button className="quiet" onClick={onNew}>Start a CV for another job</button>
      </div>
    </div>
  )
}
