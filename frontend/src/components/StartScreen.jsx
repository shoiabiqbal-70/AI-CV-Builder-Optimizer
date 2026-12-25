import { useState } from 'react'

// Screen 1: choose a path, give the job description and, for Path B, a CV.
export default function StartScreen({ onStart, busy }) {
  const [hasCv, setHasCv] = useState(false)
  const [jobText, setJobText] = useState('')
  const [jobFile, setJobFile] = useState(null)
  const [cvFile, setCvFile] = useState(null)
  const ready = (jobText.trim() || jobFile) && (!hasCv || cvFile) && !busy

  function submit(event) {
    event.preventDefault()
    onStart({ jobText, jobFile, cvFile: hasCv ? cvFile : null })
  }

  return (
    <div className="start-screen">
      <div className="pitch">
        <h1>A CV for this job, made only from things you have told us.</h1>
        <p>Every line links back to your own words. If something is missing, we ask. We never fill it in for you.</p>
        <figure className="proof">
          <p className="proof-line"><mark>Led a team of 4 building a Django app</mark></p>
          <figcaption>You said: “I led a team of 4 building a Django app.”</figcaption>
          <p className="proof-line struck">Expert in cloud architecture</p>
          <figcaption>Removed, because you never said this.</figcaption>
        </figure>
      </div>

      <form className="panel" onSubmit={submit}>
        <fieldset className="choice">
          <legend>What do you want to do?</legend>
          <label>
            <input type="radio" name="path" checked={!hasCv} onChange={() => setHasCv(false)} />
            <span><strong>Build a CV from scratch</strong>We interview you, up to 12 questions.</span>
          </label>
          <label>
            <input type="radio" name="path" checked={hasCv} onChange={() => setHasCv(true)} />
            <span><strong>Improve my CV</strong>Upload it, then answer up to 5 questions.</span>
          </label>
        </fieldset>

        {hasCv && (
          <label className="field">
            Your CV (PDF or DOCX, up to 5 MB)
            <input type="file" accept=".pdf,.docx" onChange={(e) => setCvFile(e.target.files[0] ?? null)} />
          </label>
        )}

        <label className="field">
          Job description
          <textarea rows="9" value={jobText} onChange={(e) => setJobText(e.target.value)} placeholder="Paste the full job post" disabled={!!jobFile} />
        </label>
        <label className="field">
          Or upload the job description (PDF, DOCX, TXT or MD)
          <input type="file" accept=".pdf,.docx,.txt,.md" onChange={(e) => setJobFile(e.target.files[0] ?? null)} />
        </label>

        <button className="primary" disabled={!ready}>{hasCv ? 'Compare my CV with the job' : 'Start the interview'}</button>
      </form>
    </div>
  )
}
