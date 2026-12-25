import { Fragment } from 'react'
import CopyButton from './CopyButton.jsx'
import LineButton from './LineButton.jsx'

const KINDS = { technical: 'Technical', behavioural: 'Behavioural', motivation: 'Motivation', gap: 'Gap in your CV' }

export function CoverLetter({ result, busy, onWrite, onDownload, onEdit }) {
  const lines = result.cover_letter
  const name = result.document.contact.name
  const body = lines.map((line) => line.text).join(' ')
  return (
    <section>
      <h2>Cover letter</h2>
      {lines.length > 0 ? (
        <>
          <div className="letter">
            <p>Dear Hiring Manager,</p>
            <p>{lines.map((line) => <Fragment key={line.text}><LineButton item={line} title="Edit this sentence" onSelect={onEdit} />{' '}</Fragment>)}</p>
            <p>Kind regards,<br />{name}</p>
          </div>
          <p className="help">Choose a sentence to edit it. The files use the design and color of your CV.</p>
          <div className="actions">
            <button className="primary" onClick={() => onDownload('pdf')} disabled={!!busy}>Download PDF</button>
            <button onClick={() => onDownload('docx')} disabled={!!busy}>Download Word</button>
            <CopyButton text={`Dear Hiring Manager,\n\n${body}\n\nKind regards,\n${name}`} />
          </div>
        </>
      ) : <p>A short letter for this job, from the same facts and with the same checks.</p>}
      <button className={lines.length ? 'quiet' : 'primary'} onClick={onWrite} disabled={!!busy}>{lines.length ? 'Write it again' : 'Write a cover letter'}</button>
    </section>
  )
}

export function InterviewPrep({ questions, busy, onWrite }) {
  return (
    <section>
      <h2>Interview coach</h2>
      <p>{questions.length ? 'Try to answer each question aloud before you open it.' : 'See the questions this employer is likely to ask, with talking points from your own work.'}</p>
      {questions.map((q) => (
        <details key={q.question} className="question">
          <summary><span className={`tag ${q.kind}`}>{KINDS[q.kind]}</span>{q.question}</summary>
          {q.why && <p className="help">{q.why}</p>}
          {q.points.length > 0 ? <ul>{q.points.map((p) => <li key={p.text}>{p.text}</li>)}</ul> : <p>None of your facts answers this directly, so prepare your own honest answer.</p>}
          {q.tip && <p><strong>Tip:</strong> {q.tip}</p>}
        </details>
      ))}
      <button className={questions.length ? 'quiet' : 'primary'} onClick={onWrite} disabled={!!busy}>{questions.length ? 'Make new questions' : 'Prepare me'}</button>
    </section>
  )
}

export function Outreach({ texts, name, busy, onWrite }) {
  const message = texts.message && `Hello,\n\n${texts.message}\n\nKind regards,\n${name}`
  const parts = [['LinkedIn headline', texts.headline], ['LinkedIn About', texts.about], ['Message to a recruiter', message]].filter(([, text]) => text)
  return (
    <section>
      <h2>LinkedIn and recruiter texts</h2>
      {parts.length === 0 && <p>A headline, an About section and a short message, all from your checked facts.</p>}
      {parts.map(([title, text]) => (
        <div key={title} className="snippet">
          <div className="snippet-head"><h3>{title}</h3><CopyButton text={text} /></div>
          <p>{text}</p>
        </div>
      ))}
      <button className={parts.length ? 'quiet' : 'primary'} onClick={onWrite} disabled={!!busy}>{parts.length ? 'Write them again' : 'Write the texts'}</button>
    </section>
  )
}
