import { useEffect, useState } from 'react'
import { api } from '../api.js'
import ActivityPanel from './ActivityPanel.jsx'
import AtsReport from './AtsReport.jsx'
import ChangeLog from './ChangeLog.jsx'
import CVPaper from './CVPaper.jsx'

// Find the user's own words behind a CV line.
function findSources(profile, ids) {
  const everything = [...profile.experiences, ...profile.education, ...profile.certifications, ...profile.facts]
  return ids.map((id) => everything.find((item) => item.id === id)).filter(Boolean)
}

// Screen 5: the CV, its downloads and every report.
export default function ResultsScreen({ session, state, run, busy, onNew }) {
  const [result, setResult] = useState(null)
  const [events, setEvents] = useState([])
  const [selected, setSelected] = useState(null)
  const [template, setTemplate] = useState('classic')

  useEffect(() => {
    run('Loading your CV…', async () => {
      const [report, activity] = await Promise.all([api.report(session), api.activity(session)])
      setResult(report)
      setEvents(activity)
    })
  }, [session.id])

  if (!result) return null

  const writeLetter = () =>
    run('Writing and checking a cover letter…', async () => {
      setResult(await api.coverLetter(session))
      setEvents(await api.activity(session))
    })

  return (
    <div className="results">
      <div className="left">
        <div className="toolbar">
          <label>
            Template
            <select value={template} onChange={(e) => setTemplate(e.target.value)}>
              <option value="classic">Classic</option>
              <option value="modern">Modern</option>
            </select>
          </label>
          <button className="primary" onClick={() => run('Preparing the PDF…', () => api.download(session, 'pdf', template))} disabled={!!busy}>Download PDF</button>
          <button onClick={() => run('Preparing the DOCX…', () => api.download(session, 'docx', template))} disabled={!!busy}>Download DOCX</button>
        </div>
        <CVPaper document={result.document} selected={selected} onSelect={setSelected} />
      </div>

      <div className="right">
        <section className="panel evidence" aria-live="polite">
          <h2>Where a line comes from</h2>
          {selected ? (
            <>
              <p className="chosen"><mark>{selected.text}</mark></p>
              {findSources(state.profile, selected.fact_ids).map((item) => (
                <blockquote key={item.id}>
                  {item.source.quote || item.text || `${item.title || item.degree || item.name}, ${item.employer || item.institution || item.issuer}`}
                  <cite>{item.source.type === 'cv' ? 'Your CV, ' : ''}{item.source.location}</cite>
                </blockquote>
              ))}
            </>
          ) : (
            <p>Choose any line in the CV to see your own words behind it.</p>
          )}
        </section>
        <AtsReport before={result.ats_before} after={result.ats_after} match={result.match} />
        {result.change_log.length > 0 && <ChangeLog changes={result.change_log} />}
        <ActivityPanel events={events} />
        <section className="panel">
          <h2>Cover letter</h2>
          {result.cover_letter.length > 0 ? (
            <div className="letter">
              <p>Dear Hiring Manager,</p>
              <p>{result.cover_letter.map((line) => line.text).join(' ')}</p>
              <p>Kind regards,<br />{result.document.contact.name}</p>
            </div>
          ) : (
            <p>We can write one from the same facts, with the same checks.</p>
          )}
          <button onClick={writeLetter} disabled={!!busy}>{result.cover_letter.length ? 'Write it again' : 'Write a cover letter'}</button>
        </section>
        <button className="quiet" onClick={onNew}>Start a CV for another job</button>
      </div>
    </div>
  )
}
