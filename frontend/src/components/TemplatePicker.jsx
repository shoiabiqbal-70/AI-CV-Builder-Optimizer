import { useEffect, useState } from 'react'
import { api } from '../api.js'

const HELP = {
  All: 'Every design has the same content. Only the look changes.',
  'ATS-safe': 'One column. The best choice for online application forms.',
  Designer: 'Two columns. Best for sending to a person, because some application software reads columns badly.',
  Europass: 'Follows the European CV layout. It is not an official Europass document and has no EU logo.',
}

// The design gallery. The small pictures show an invented person.
export default function TemplatePicker({ value, onChange, busy }) {
  const [templates, setTemplates] = useState([])
  const [group, setGroup] = useState('All')
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    api.templates().then(setTemplates).catch(() => setFailed(true))
  }, [])

  const shown = templates.filter((t) => group === 'All' || t.group === group)
  return (
    <section className="designs">
      <h2>Choose a design</h2>
      {failed && <p className="warning">The designs could not be loaded. Reload the page to try again.</p>}
      <div className="actions" role="group" aria-label="Filter the designs">
        {Object.keys(HELP).map((name) => (
          <button key={name} type="button" className="filter" aria-pressed={group === name} onClick={() => setGroup(name)}>
            {name} {templates.length > 0 && `(${name === 'All' ? templates.length : templates.filter((t) => t.group === name).length})`}
          </button>
        ))}
      </div>
      <p className="help">{HELP[group]}</p>
      <div className="design-grid">
        {shown.map((t) => (
          <button key={t.id} type="button" className="design" aria-pressed={value === t.id} title={t.about} onClick={() => onChange(t.id)} disabled={!!busy}>
            <img src={`/templates/${t.id}.png`} alt="" loading="lazy" width="360" height="509" />
            <span>{t.name}</span>
          </button>
        ))}
      </div>
    </section>
  )
}
