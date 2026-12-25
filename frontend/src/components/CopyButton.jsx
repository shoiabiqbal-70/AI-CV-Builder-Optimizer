import { useState } from 'react'

export default function CopyButton({ text, label = 'Copy' }) {
  const [said, setSaid] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(text)
      setSaid('Copied')
    } catch {
      setSaid('Select the text and copy it')
    }
    setTimeout(() => setSaid(''), 2000)
  }
  return <button type="button" className="small" onClick={copy} aria-live="polite">{said || label}</button>
}
