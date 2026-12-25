import { useEffect, useState } from 'react'
import { api } from '../api.js'

// Shows the real PDF pages, so what you see is what you download.
export default function DesignPreview({ session, look, version }) {
  const [url, setUrl] = useState('')
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let current = true // ignore a slow answer for a design that is no longer chosen
    setProblem('')
    // Wait a moment first: dragging in the color picker changes the look many times a second.
    const timer = setTimeout(() => {
      api
        .preview(session, look)
        .then((blob) => current && setUrl(URL.createObjectURL(blob)))
        .catch((error) => current && setProblem(error.message))
    }, 300)
    return () => {
      current = false
      clearTimeout(timer)
    }
  }, [session.id, look.template, look.photo, look.accent, version])

  useEffect(() => () => url && URL.revokeObjectURL(url), [url])

  if (problem) return <p className="warning" role="alert">{problem}</p>
  return url ? <img className="design-preview" src={url} alt="Your CV in the chosen design" /> : <p className="help" role="status">Drawing your CV…</p>
}
