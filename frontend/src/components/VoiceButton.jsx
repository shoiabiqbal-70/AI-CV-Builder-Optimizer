import { useEffect, useRef, useState } from 'react'

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition

// Speak an answer. The browser turns speech into text; the user can still edit it before sending.
export default function VoiceButton({ onText, disabled }) {
  const [listening, setListening] = useState(false)
  const [problem, setProblem] = useState('')
  const recognizer = useRef(null)

  useEffect(() => () => recognizer.current?.abort(), []) // stop the microphone when the screen closes
  if (!Recognition) return null

  function toggle() {
    if (listening) return recognizer.current.stop()
    const next = new Recognition()
    next.lang = navigator.language || 'en-US'
    next.continuous = true
    next.onresult = (event) => {
      for (let i = event.resultIndex; i < event.results.length; i++) if (event.results[i].isFinal) onText(event.results[i][0].transcript.trim())
    }
    next.onerror = (event) => setProblem(event.error === 'not-allowed' ? 'Allow the microphone in your browser first.' : 'Voice input did not work. Please type instead.')
    next.onend = () => setListening(false)
    recognizer.current = next
    setProblem('')
    setListening(true)
    next.start()
  }

  return (
    <>
      <button type="button" className={listening ? 'listening' : ''} onClick={toggle} disabled={disabled && !listening} aria-pressed={listening}>
        {listening ? 'Stop listening' : 'Speak'}
      </button>
      {listening && <small>Your browser may send the sound to its own speech service.</small>}
      {problem && <small role="alert">{problem}</small>}
    </>
  )
}
