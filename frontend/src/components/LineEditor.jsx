import { useEffect, useState } from 'react'

// Find the user's own words behind a CV line.
function findSources(profile, ids) {
  const everything = [...profile.experiences, ...profile.education, ...profile.certifications, ...(profile.extras || []), ...profile.facts]
  return ids.map((id) => everything.find((item) => item.id === id)).filter(Boolean)
}

// The proof behind the chosen line, and a box to change it.
export default function LineEditor({ line, profile, busy, onSave }) {
  const [text, setText] = useState('')
  useEffect(() => setText(line?.text || ''), [line])

  if (!line) {
    return (
      <section>
        <h2>Edit and proof</h2>
        <p>Choose any line in the CV to see your own words behind it, or to change it.</p>
        <p className="help">Names, employers and dates come from your facts. Use “Change my facts” above the CV for those.</p>
      </section>
    )
  }
  return (
    <section className="evidence">
      <h2>Edit and proof</h2>
      {findSources(profile, line.fact_ids).map((item) => (
        <blockquote key={item.id}>
          {item.source.quote || item.text || `${item.title || item.degree || item.name}, ${item.employer || item.institution || item.issuer}`}
          <cite>{item.source.type === 'cv' ? 'Your CV, ' : ''}{item.source.location}</cite>
        </blockquote>
      ))}
      {line.edited && <p className="warning">You edited this line, so the fact-checker has not checked it. {line.warning}</p>}
      <label className="field">
        This line
        <textarea rows="4" maxLength="600" value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      <div className="actions">
        <button className="primary" onClick={() => onSave(line, text)} disabled={!!busy || !text.trim() || text.trim() === line.text}>Save the change</button>
        <button className="quiet" onClick={() => onSave(line, '')} disabled={!!busy}>Remove this line</button>
      </div>
    </section>
  )
}
