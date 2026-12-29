import { useState } from 'react'
import { api } from '../api.js'

// Reads a job post from its web address and puts the text in the form, where the user can check it.
export default function JobLink({ onText, disabled }) {
  const [link, setLink] = useState('')
  const [reading, setReading] = useState(false)
  const [result, setResult] = useState(null) // { ok, message }

  async function read() {
    if (!link.trim() || reading) return
    setReading(true)
    setResult(null)
    try {
      const job = await api.jobPost(link)
      onText(job.text)
      const title = job.title ? `“${job.title}”` : 'the page'
      setResult({ ok: true, message: `Found ${title}. Check the text below${job.shortened ? '. The page was long, so the end is missing' : ' before you start'}.` })
    } catch (problem) {
      setResult({ ok: false, message: problem.message })
    } finally {
      setReading(false)
    }
  }

  // Enter in this field reads the page. Without this it would send the whole form.
  function onKeyDown(event) {
    if (event.key !== 'Enter') return
    event.preventDefault()
    read()
  }

  return (
    <div className="field">
      <label htmlFor="job-link">Link to the job post (optional)</label>
      <div className="link-row">
        <input id="job-link" type="text" inputMode="url" autoComplete="off" maxLength="2000" placeholder="https://" value={link} onChange={(e) => setLink(e.target.value)} onKeyDown={onKeyDown} disabled={disabled} />
        <button type="button" onClick={read} disabled={disabled || reading || !link.trim()}>{reading ? 'Reading…' : 'Get the text'}</button>
      </div>
      <p className={result && !result.ok ? 'warning' : 'help'} role="status" hidden={!result}>{result?.message}</p>
    </div>
  )
}
