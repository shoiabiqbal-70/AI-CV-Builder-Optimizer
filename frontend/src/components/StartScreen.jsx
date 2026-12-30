import { useState } from 'react'
import JobLink from './JobLink.jsx'

const FEATURES = [
  ['Proof behind every line', 'An independent AI fact-checker compares each sentence with your own words. What it cannot support is removed.', 'wide'],
  ['27 designs, any color', 'From strict one-column layouts to sidebars and a Europass format.', ''],
  ['Interview coach', 'Likely questions for this job, with talking points from your real work.', ''],
  ['A score you can read', 'See which keywords the job asks for, which you have, and how each point adds up.', ''],
  ['LinkedIn and recruiter texts', 'A headline, an About section and a message, from the same checked facts.', ''],
  ['Edit any line', 'Change the wording yourself. You get a warning if a number or skill is not in your facts.', ''],
  ['Your details stay private', 'Your name, email, phone and photo are never sent to the AI model. CVs are deleted after 24 hours, or after 30 days if you sign in.', 'wide'],
]
const STEPS = [
  ['Add the job', 'Paste the job post or its link. Upload your current CV if you have one.'],
  ['Answer a few questions', 'We ask only about what the job needs and your CV does not show.'],
  ['Check your facts', 'Fix anything that is wrong. Only these facts go into the CV.'],
  ['Apply', 'Pick a design, download your CV and letter, and practise for the interview.'],
]
const FAQ = [
  ['Will it invent experience to match the job?', 'No. Every sentence must point to something you said. If a skill is missing, we ask about it. If you do not have it, the CV does not claim it.'],
  ['Which design should I use for online applications?', 'Any of the 18 ATS-safe designs. They have one column, which application software reads best. The others look better to people.'],
  ['Is the Europass design an official document?', 'No. It follows the European layout and section names, but it does not come from the EU and has no EU logo.'],
  ['Can I change the CV afterwards?', 'Yes. Edit any line on the page, go back to your facts, or download the Word file and change it there.'],
  ['What happens to my data?', 'Your CV and answers expire after 24 hours, or after 30 days if you save them to an account, and are then removed. You can delete them yourself at any time.'],
  ['Do I need an account?', 'No. An account only lets you open your CVs later or on another device. It needs an email and a password, and we never send you emails.'],
]
const SHOWCASE = ['atlas', 'europass', 'horizon', 'elegant', 'studio', 'corporate', 'timeline', 'burgundy', 'nordic', 'engineer', 'prestige', 'slate']

function StartForm({ onStart, busy }) {
  const [hasCv, setHasCv] = useState(false)
  const [jobText, setJobText] = useState('')
  const [jobFile, setJobFile] = useState(null)
  const [cvFile, setCvFile] = useState(null)
  const ready = (jobText.trim() || jobFile) && (!hasCv || cvFile) && !busy

  function submit(event) {
    event.preventDefault()
    onStart({ jobText, jobFile, cvFile: hasCv ? cvFile : null })
  }

  return (
    <form className="panel start-form" id="start" onSubmit={submit}>
      <h2>Start with the job</h2>
      <fieldset className="choice">
        <legend className="visually-hidden">What do you want to do?</legend>
        <label>
          <input type="radio" name="path" checked={!hasCv} onChange={() => setHasCv(false)} />
          <span><strong>Build a new CV</strong>Up to 12 questions</span>
        </label>
        <label>
          <input type="radio" name="path" checked={hasCv} onChange={() => setHasCv(true)} />
          <span><strong>Improve my CV</strong>Up to 5 questions</span>
        </label>
      </fieldset>
      {hasCv && (
        <label className="field">
          Your CV (PDF, DOCX, TXT or MD, up to 5 MB)
          <input type="file" accept=".pdf,.docx,.txt,.md" onChange={(e) => setCvFile(e.target.files[0] ?? null)} />
        </label>
      )}
      <JobLink onText={setJobText} disabled={!!jobFile} />
      <label className="field">
        Job description
        <textarea rows="7" value={jobText} onChange={(e) => setJobText(e.target.value)} placeholder="Paste the full job post" disabled={!!jobFile} />
      </label>
      <label className="field">
        Or upload it (PDF, DOCX, TXT or MD)
        <input type="file" accept=".pdf,.docx,.txt,.md" onChange={(e) => setJobFile(e.target.files[0] ?? null)} />
      </label>
      <button className="primary big" disabled={!ready}>{hasCv ? 'Compare my CV with the job' : 'Start the interview'}</button>
      <p className="help">No account needed.</p>
    </form>
  )
}

// Screen 1: what Proovita is, and the form that starts a session.
export default function StartScreen({ onStart, busy }) {
  return (
    <div className="landing">
      <section className="hero">
        <div className="hero-text">
          <h1>The CV that <span className="glow">proves every line.</span></h1>
          <p className="lead">Tell us about the job and your work. Proovita writes a CV for that job, checks each sentence against your own words, and removes anything it cannot prove.</p>
          <figure className="proof">
            <p className="proof-line"><mark>Led a team of 4 building a Django app</mark></p>
            <figcaption>You said: “I led a team of 4 building a Django app.”</figcaption>
            <p className="proof-line struck">Expert in cloud architecture</p>
            <figcaption>Removed, because you never said this.</figcaption>
          </figure>
        </div>
        <StartForm onStart={onStart} busy={busy} />
      </section>

      <section className="showcase" id="designs" aria-label="CV designs">
        <h2 className="center">27 designs, one honest story</h2>
        <p className="center help">Switch at any time. Your content stays the same.</p>
        <div className="marquee">
          <div className="track">
            {[...SHOWCASE, ...SHOWCASE].map((id, i) => <img key={i} src={`/templates/${id}.png`} alt="" width="360" height="509" loading="lazy" />)}
          </div>
        </div>
      </section>

      <section id="features">
        <h2 className="center">Everything between the job post and the interview</h2>
        <div className="bento">
          {FEATURES.map(([title, text, size]) => (
            <article key={title} className={`card ${size}`}>
              <h3>{title}</h3>
              <p>{text}</p>
            </article>
          ))}
        </div>
      </section>

      <section id="how">
        <h2 className="center">How it works</h2>
        <ol className="how">
          {STEPS.map(([title, text]) => <li key={title}><h3>{title}</h3><p>{text}</p></li>)}
        </ol>
      </section>

      <section id="faq" className="faq">
        <h2 className="center">Questions</h2>
        {FAQ.map(([question, answer]) => <details key={question}><summary>{question}</summary><p>{answer}</p></details>)}
      </section>

      <section className="last-call">
        <h2>Found a job you want?</h2>
        <a className="button primary big" href="#start">Build my CV</a>
      </section>
    </div>
  )
}
