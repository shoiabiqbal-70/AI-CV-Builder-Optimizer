import { useEffect, useState } from 'react'
import { api } from '../api.js'

// Add, change or remove the passport photo. `onChange` tells the parent to redraw the CV.
export default function PhotoPicker({ session, run, busy, onChange }) {
  const [url, setUrl] = useState('')

  async function load() {
    const blob = await api.photo(session).catch(() => null)
    setUrl(blob ? URL.createObjectURL(blob) : '')
  }

  useEffect(() => {
    load()
  }, [session.id])

  // Free the old picture's memory when it is replaced or the screen closes.
  useEffect(() => () => url && URL.revokeObjectURL(url), [url])

  const change = (message, task) =>
    run(message, async () => {
      await task()
      await load()
      onChange?.()
    })

  function choose(event) {
    const file = event.target.files[0]
    event.target.value = '' // so the same file can be chosen again
    if (file) change('Adding your photo…', () => api.savePhoto(session, file))
  }

  return (
    <div className="photo">
      {url ? <img src={url} alt="Your photo as it will be printed" /> : <div className="photo-empty" aria-hidden="true">35 × 45 mm</div>}
      <div className="photo-text">
        <label className="field">
          {url ? 'Change the photo' : 'Add a passport-size photo (optional)'}
          <input type="file" accept="image/jpeg,image/png,image/webp" onChange={choose} disabled={!!busy} />
        </label>
        <p className="help">JPG, PNG or WEBP. We crop it to 35 × 45 mm. It is never sent to the AI model.</p>
        <p className="help">Photos are normal in much of Europe and Asia. Leave it out for the UK, USA, Canada and Ireland.</p>
        {url && <button type="button" className="quiet" onClick={() => change('Removing your photo…', () => api.deletePhoto(session))} disabled={!!busy}>Remove the photo</button>}
      </div>
    </div>
  )
}
