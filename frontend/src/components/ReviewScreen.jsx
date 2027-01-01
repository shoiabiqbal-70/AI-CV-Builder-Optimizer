import { useState } from 'react'
import { api } from '../api.js'
import PhotoPicker from './PhotoPicker.jsx'

const SOURCE = { cv: 'CV', interview: 'Chat', user_edit: 'You' }
const NEW_SOURCE = { type: 'user_edit', location: 'Profile review', quote: '' }

function Badge({ source }) {
  const title = source.quote ? `${source.location}: “${source.quote}”` : source.location
  return <span className={`badge ${source.type}`} title={title}>{SOURCE[source.type]}</span>
}

// One editable list, such as jobs or awards. `fields` holds [key, label] pairs.
function EditList({ title, items, fields, empty, onChange, add = 'Add', onRemove }) {
  const change = (index, key, value) => onChange(items.map((item, i) => (i === index ? { ...item, [key]: value } : item)))
  return (
    <section className="panel">
      <h2>{title}</h2>
      {items.map((item, index) => (
        <div className="row" key={item.id || `new-${index}`}>
          {fields.map(([key, label]) => (
            <label key={key} className={`cell ${key}`}>
              <span>{label}</span>
              <input value={item[key]} onChange={(e) => change(index, key, e.target.value)} />
            </label>
          ))}
          <Badge source={item.source} />
          <button type="button" className="quiet" onClick={() => onChange(items.filter((_, i) => i !== index))} aria-label={`Delete ${item[fields[0][0]] || 'this row'}`}>
            Delete
          </button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...items, { ...empty, id: '', source: NEW_SOURCE }])}>{add}</button>
      {onRemove && <button type="button" className="quiet" onClick={onRemove}>Remove this section</button>}
    </section>
  )
}

const LEVELS = [['Native', 'Native'], ['C2', 'C2, near-native'], ['C1', 'C1, advanced'], ['B2', 'B2, upper intermediate'], ['B1', 'B1, intermediate'], ['A2', 'A2, elementary'], ['A1', 'A1, beginner']]

// The extra sections: [name in the API, title, text of the add button, fields]. They are printed exactly as typed.
const EXTRAS = [
  ['soft_skills', 'Soft skills', 'Add a soft skill', [['title', 'Soft skill']]],
  ['courses', 'Courses and training', 'Add a course', [['title', 'Course'], ['organisation', 'Given by'], ['date', 'Date'], ['detail', 'Details (optional)']]],
  ['awards', 'Awards', 'Add an award', [['title', 'Award'], ['organisation', 'Given by'], ['date', 'Date'], ['detail', 'Details (optional)']]],
  ['conferences', 'Conferences', 'Add a conference', [['title', 'Conference or talk'], ['organisation', 'Your role or the organiser'], ['date', 'Date'], ['detail', 'Details (optional)']]],
  ['publications', 'Publications', 'Add a publication', [['title', 'Title'], ['organisation', 'Published in'], ['date', 'Date'], ['detail', 'Authors or link (optional)']]],
  ['memberships', 'Memberships', 'Add a membership', [['title', 'Membership'], ['organisation', 'Organisation'], ['date', 'Date']]],
  ['volunteering', 'Volunteering', 'Add volunteer work', [['title', 'Role'], ['organisation', 'Organisation'], ['date', 'Dates'], ['detail', 'What you did (optional)']]],
  ['interests', 'Interests', 'Add an interest', [['title', 'Interest']]],
  ['references', 'References', 'Add a reference', [['title', 'Name'], ['organisation', 'Job title and company'], ['detail', 'Email or phone (ask them first)']]],
]
const EMPTY_EXTRA = { title: '', organisation: '', date: '', detail: '' }

const SECTIONS = [['summary', 'Summary'], ['skills', 'Technical skills'], ['experience', 'Work experience'], ['projects', 'Projects'], ['education', 'Education'],
  ['certifications', 'Certificates'], ['languages', 'Languages'], ...EXTRAS.map(([name, title]) => [name, title])]

// Which sections the CV shows. Turning one off keeps its facts, so it can come back.
function SectionPicker({ hidden, open, onToggle }) {
  return (
    <section className="panel">
      <h2>Sections in your CV</h2>
      <p className="help">Choose a section to add it or leave it out. Leaving one out keeps what you typed. A section with nothing in it is never printed.</p>
      <div className="actions sections">
        {SECTIONS.map(([name, title]) => {
          const on = !hidden.includes(name) && open(name)
          return <button key={name} type="button" className="toggle" aria-pressed={on} onClick={() => onToggle(name, !on)}>{on ? '✓' : '+'} {title}</button>
        })}
      </div>
    </section>
  )
}

const PERSONAL = ['Nationality', 'Driving licence', 'Work permit', 'Date of birth', 'Place of birth', 'Marital status', 'Availability']

// Extra personal details. None is asked for; the user adds the ones they want.
function PersonalDetails({ items, onChange }) {
  const change = (index, part) => onChange(items.map((x, i) => (i === index ? { ...x, ...part } : x)))
  return (
    <section>
      <h3>More personal information</h3>
      <p className="help">Optional. In many countries employers prefer a CV without details such as age or marital status.</p>
      <datalist id="personal-labels">{PERSONAL.map((x) => <option key={x} value={x} />)}</datalist>
      {items.map((item, index) => (
        <div className="row" key={index}>
          <label className="cell"><span>Detail</span><input list="personal-labels" maxLength="60" value={item.label} onChange={(e) => change(index, { label: e.target.value })} /></label>
          <label className="cell"><span>Your answer</span><input maxLength="200" value={item.value} onChange={(e) => change(index, { value: e.target.value })} /></label>
          <button type="button" className="quiet" onClick={() => onChange(items.filter((_, i) => i !== index))} aria-label={`Delete ${item.label || 'this detail'}`}>Delete</button>
        </div>
      ))}
      <div className="actions">
        {PERSONAL.filter((x) => !items.some((i) => i.label === x)).slice(0, 3).map((x) => (
          <button key={x} type="button" onClick={() => onChange([...items, { label: x, value: '' }])}>Add {x.toLowerCase()}</button>
        ))}
        <button type="button" onClick={() => onChange([...items, { label: '', value: '' }])}>Add another detail</button>
      </div>
    </section>
  )
}

// Facts of one kind: technical skills, projects, or the rest.
function Facts({ title, help, facts, kinds, kind, add, jobs, onChange, field }) {
  const update = (index, change) => onChange(facts.map((f, i) => (i === index ? { ...f, ...change } : f)))
  return (
    <section className="panel">
      <h2>{title}</h2>
      {help && <p className="help">{help}</p>}
      {facts.map((fact, index) => kinds(fact.kind) && (
        <div className="row" key={fact.id || `new-${index}`}>
          <label className="cell text">
            <span>{field}</span>
            <input value={fact.text} onChange={(e) => update(index, { text: e.target.value })} />
          </label>
          <label className="cell job">
            <span>Job</span>
            <select value={fact.experience_id} onChange={(e) => update(index, { experience_id: e.target.value })}>
              {jobs.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select>
          </label>
          <Badge source={fact.source} />
          <button type="button" className="quiet" onClick={() => onChange(facts.filter((_, i) => i !== index))} aria-label={`Delete ${fact.text || 'this row'}`}>Delete</button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...facts, { id: '', kind, text: '', experience_id: '', source: NEW_SOURCE }])}>{add}</button>
    </section>
  )
}

// Languages with their level on the European scale, which Europass uses too.
function Languages({ items, onChange }) {
  const change = (index, part) => onChange(items.map((x, i) => (i === index ? { ...x, ...part } : x)))
  return (
    <section className="panel">
      <h2>Languages</h2>
      {items.map((item, index) => (
        <div className="row" key={index}>
          <label className="cell"><span>Language</span><input value={item.name} maxLength="60" onChange={(e) => change(index, { name: e.target.value })} /></label>
          <label className="cell">
            <span>Level</span>
            <select value={item.level} onChange={(e) => change(index, { level: e.target.value })}>
              {LEVELS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <button type="button" className="quiet" onClick={() => onChange(items.filter((_, i) => i !== index))} aria-label={`Delete ${item.name || 'this language'}`}>Delete</button>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...items, { name: '', level: 'B1' }])}>Add a language</button>
    </section>
  )
}

// Screen 4: every fact with its source. Nothing is written until the user confirms it.
export default function ReviewScreen({ session, state, setState, run, busy }) {
  const [profile, setProfile] = useState(state.profile)
  const set = (key) => (value) => setProfile({ ...profile, [key]: value })
  const setContact = (key, value) => setProfile({ ...profile, contact: { ...profile.contact, [key]: value } })
  const editable = state.stage === 'review' // after a failed try the facts are already in use, so a change would be lost
  const extras = profile.extras || []
  const hidden = profile.hidden_sections || []
  const [opened, setOpened] = useState([]) // extra sections the user opened but has not filled in yet
  const isExtra = (name) => EXTRAS.some(([key]) => key === name)
  const open = (name) => !isExtra(name) || opened.includes(name) || extras.some((x) => x.kind === name)
  const shown = (name) => !hidden.includes(name) && open(name)

  function toggle(name, on) {
    const more = { hidden_sections: on ? hidden.filter((x) => x !== name) : [...hidden, name] }
    if (on && isExtra(name) && !extras.some((x) => x.kind === name)) {
      more.extras = [...extras, { ...EMPTY_EXTRA, kind: name, id: '', source: NEW_SOURCE }] // the first empty row
    }
    if (on) setOpened([...opened, name])
    setProfile({ ...profile, ...more })
  }

  const jobs = [['', 'No specific job'], ...profile.experiences.filter((e) => e.id).map((e) => [e.id, `${e.title}, ${e.employer}`])]

  async function generate() {
    const done = await run('Writing your CV and checking every line. This can take a minute…', async () => {
      // After a failed try the facts are already confirmed, so only save them on the first one.
      if (editable) await api.saveProfile(session, profile)
      await api.generate(session)
      return api.state(session)
    })
    const next = done || (await api.state(session).catch(() => null))
    if (next) setState(next)
  }

  return (
    <div className="review">
      <div className="intro">
        <h1>Check your facts</h1>
        <p>Your CV will use only what is on this page. Fix anything that is wrong. Point at a label to see where a fact came from.</p>
        {state.warnings.map((w) => <p key={w} className="warning">{w}</p>)}
        {!editable && <p className="warning">Your facts are saved, but writing the CV did not finish. Try again with the button below. Once the CV is ready, “Change my facts” opens them again.</p>}
      </div>

      <fieldset className="facts" disabled={!editable}>

      <section className="panel">
        <h2>Personal information</h2>
        <p className="help">These go straight into the file and are never sent to the AI model.</p>
        <div className="contact">
          {[['name', 'Full name'], ['email', 'Email'], ['phone', 'Phone'], ['location', 'City and country']].map(([key, label]) => (
            <label key={key} className="field">
              {label}
              <input value={profile.contact[key]} onChange={(e) => setContact(key, e.target.value)} />
            </label>
          ))}
          <label className="field">
            Links, separated by commas
            <input value={profile.contact.links.join(', ')} onChange={(e) => setContact('links', e.target.value.split(',').map((x) => x.trimStart()))} />
          </label>
          <label className="field">
            Personal details in your own words (optional)
            <input value={profile.contact.personal_details} onChange={(e) => setContact('personal_details', e.target.value)} />
          </label>
        </div>
        <PersonalDetails items={profile.contact.personal || []} onChange={(value) => setContact('personal', value)} />
        <PhotoPicker session={session} run={run} busy={busy} />
      </section>

      <SectionPicker hidden={hidden} open={open} onToggle={toggle} />

      {shown('skills') && (
        <Facts title="Technical skills" field="Skill" kinds={(k) => k === 'skill'} kind="skill" add="Add a technical skill" facts={profile.facts} jobs={jobs} onChange={set('facts')} />
      )}
      {shown('experience') && (
        <EditList title="Work experience" add="Add a job" items={profile.experiences} onChange={set('experiences')}
          fields={[['title', 'Job title'], ['employer', 'Employer'], ['start', 'Start'], ['end', 'End']]} empty={{ title: '', employer: '', start: '', end: '' }} />
      )}
      <Facts title="What you have done" help="Your tasks and results. Choose the job each one belongs to." field="Fact" kinds={(k) => !['skill', 'project'].includes(k)} kind="achievement" add="Add a fact"
        facts={profile.facts} jobs={jobs} onChange={set('facts')} />
      {shown('projects') && (
        <Facts title="Projects" field="Project" kinds={(k) => k === 'project'} kind="project" add="Add a project" facts={profile.facts} jobs={jobs} onChange={set('facts')} />
      )}
      {shown('education') && (
        <EditList title="Education" add="Add education" items={profile.education} onChange={set('education')}
          fields={[['degree', 'Degree'], ['institution', 'School or university'], ['start', 'Start'], ['end', 'End']]} empty={{ degree: '', institution: '', start: '', end: '' }} />
      )}
      {shown('certifications') && (
        <EditList title="Certificates" add="Add a certificate" items={profile.certifications} onChange={set('certifications')}
          fields={[['name', 'Certificate'], ['issuer', 'Issued by'], ['date', 'Date']]} empty={{ name: '', issuer: '', date: '' }} />
      )}
      {shown('languages') && <Languages items={profile.languages} onChange={set('languages')} />}
      {EXTRAS.filter(([name]) => shown(name)).map(([name, title, add, fields]) => (
        <EditList key={name} title={title} add={add} fields={fields} empty={{ ...EMPTY_EXTRA, kind: name }} items={extras.filter((x) => x.kind === name)}
          onChange={(items) => { setOpened([...opened, name]); set('extras')([...extras.filter((x) => x.kind !== name), ...items]) }} onRemove={() => toggle(name, false)} />
      ))}

      {profile.confirmed_gaps.length > 0 && (
        <p className="help">You told us you don’t have {profile.confirmed_gaps.join(', ')}. Your CV won’t claim it.</p>
      )}
      </fieldset>
      <div className="sticky">
        <button className="primary" onClick={generate} disabled={!!busy}>These facts are right. Generate my CV</button>
      </div>
    </div>
  )
}
