import { useState } from 'react'
import { api } from '../api.js'
import PhotoPicker from './PhotoPicker.jsx'

const SOURCE = { cv: 'CV', interview: 'Chat', user_edit: 'You' }
const NEW_SOURCE = { type: 'user_edit', location: 'Profile review', quote: '' }

function Badge({ source }) {
  const title = source.quote ? `${source.location}: “${source.quote}”` : source.location
  return <span className={`badge ${source.type}`} title={title}>{SOURCE[source.type]}</span>
}

// One editable list, such as jobs or degrees. `fields` holds [key, label] pairs.
function EditList({ title, items, fields, empty, onChange }) {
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
      <button type="button" onClick={() => onChange([...items, { ...empty, id: '', source: NEW_SOURCE }])}>Add</button>
    </section>
  )
}

const LEVELS = [['Native', 'Native'], ['C2', 'C2, near-native'], ['C1', 'C1, advanced'], ['B2', 'B2, upper intermediate'], ['B1', 'B1, intermediate'], ['A2', 'A2, elementary'], ['A1', 'A1, beginner']]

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
  const jobs = [['', 'No specific job'], ...profile.experiences.filter((e) => e.id).map((e) => [e.id, `${e.title}, ${e.employer}`])]

  async function generate() {
    const done = await run('Writing your CV and checking every line. This can take a minute…', async () => {
      // After a failed try the facts are already confirmed, so only save them on the first one.
      if (state.stage === 'review') await api.saveProfile(session, profile)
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
      </div>

      <section className="panel">
        <h2>Contact details</h2>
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
            Personal details (optional, usually best left out)
            <input value={profile.contact.personal_details} onChange={(e) => setContact('personal_details', e.target.value)} />
          </label>
        </div>
        <PhotoPicker session={session} run={run} busy={busy} />
      </section>

      <EditList title="Jobs" items={profile.experiences} onChange={set('experiences')}
        fields={[['title', 'Job title'], ['employer', 'Employer'], ['start', 'Start'], ['end', 'End']]} empty={{ title: '', employer: '', start: '', end: '' }} />
      <EditList title="Education" items={profile.education} onChange={set('education')}
        fields={[['degree', 'Degree'], ['institution', 'School or university'], ['start', 'Start'], ['end', 'End']]} empty={{ degree: '', institution: '', start: '', end: '' }} />
      <EditList title="Certificates" items={profile.certifications} onChange={set('certifications')}
        fields={[['name', 'Certificate'], ['issuer', 'Issued by'], ['date', 'Date']]} empty={{ name: '', issuer: '', date: '' }} />

      <Languages items={profile.languages} onChange={set('languages')} />

      <section className="panel">
        <h2>What you have done</h2>
        {profile.facts.map((fact, index) => {
          const update = (change) => set('facts')(profile.facts.map((f, i) => (i === index ? { ...f, ...change } : f)))
          return (
            <div className="row" key={fact.id || `new-${index}`}>
              <label className="cell text">
                <span>{fact.kind === 'skill' ? 'Skill' : 'Fact'}</span>
                <input value={fact.text} onChange={(e) => update({ text: e.target.value })} />
              </label>
              <label className="cell job">
                <span>Job</span>
                <select value={fact.experience_id} onChange={(e) => update({ experience_id: e.target.value })}>
                  {jobs.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
                </select>
              </label>
              <Badge source={fact.source} />
              <button type="button" className="quiet" onClick={() => set('facts')(profile.facts.filter((_, i) => i !== index))} aria-label={`Delete ${fact.text || 'this fact'}`}>Delete</button>
            </div>
          )
        })}
        <div className="actions">
          {[['skill', 'Add a skill'], ['achievement', 'Add a fact']].map(([kind, label]) => (
            <button key={kind} type="button" onClick={() => set('facts')([...profile.facts, { id: '', kind, text: '', experience_id: '', source: NEW_SOURCE }])}>{label}</button>
          ))}
        </div>
      </section>

      {profile.confirmed_gaps.length > 0 && (
        <p className="help">You told us you don’t have {profile.confirmed_gaps.join(', ')}. Your CV won’t claim it.</p>
      )}
      <div className="sticky">
        <button className="primary" onClick={generate} disabled={!!busy}>These facts are right. Generate my CV</button>
      </div>
    </div>
  )
}
