import { Fragment } from 'react'
import LineButton from './LineButton.jsx'

// The CV preview. Choosing a line shows the facts behind it, which is the point of this product.
export default function CVPaper({ document, selected, onSelect }) {
  const { contact, sections } = document
  const details = [contact.email, contact.phone, contact.location, ...contact.links].filter(Boolean)

  const line = (item) => <LineButton item={item} selected={selected?.text === item.text} onSelect={onSelect} />
  // Put text such as ", " between lines that share one paragraph.
  const joined = (lines, separator) => lines.map((item, i) => <Fragment key={item.text}>{i > 0 && separator}{line(item)}</Fragment>)

  return (
    <article className="paper" aria-label="CV preview">
      <h2 className="cv-name">{contact.name || 'Curriculum Vitae'}</h2>
      {details.length > 0 && <p className="cv-contact">{details.join(' | ')}</p>}
      {contact.personal_details && <p className="cv-contact">{contact.personal_details}</p>}
      {sections.map((section) => (
        <section key={section.name}>
          <h3>{section.title}</h3>
          {['skills', 'soft_skills', 'languages', 'interests'].includes(section.name) && <p>{joined(section.lines, ', ')}</p>}
          {section.name === 'summary' && <p>{joined(section.lines, ' ')}</p>}
          {section.name === 'projects' && <ul>{section.lines.map((x) => <li key={x.text}>{line(x)}</li>)}</ul>}
          {section.entries.map((entry) => (
            <div className="cv-entry" key={entry.fact_ids[0] || entry.heading}>
              <h4>{entry.heading}</h4>
              <p>{[entry.subheading, entry.dates].filter(Boolean).join(' | ')}</p>
              {entry.bullets.length > 0 && <ul>{entry.bullets.map((x) => <li key={x.text}>{line(x)}</li>)}</ul>}
            </div>
          ))}
        </section>
      ))}
    </article>
  )
}
