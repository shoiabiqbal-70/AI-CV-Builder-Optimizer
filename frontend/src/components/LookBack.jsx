// Read-only pages for steps that are already done. They open from the steps at the top.

function List({ title, items }) {
  return items.length > 0 && (
    <section>
      <h3>{title}</h3>
      <ul className="chips">{items.map((x) => <li key={x}>{x}</li>)}</ul>
    </section>
  )
}

export function JobView({ job, back, onBack, onNew }) {
  return (
    <div className="single panel">
      <h1>{job?.title || 'Your job'}</h1>
      <p>This is what Proovita understood from the job post.</p>
      {job && (
        <>
          <List title="Must have" items={job.must_have.map((s) => s.name)} />
          <List title="Nice to have" items={job.nice_to_have.map((s) => s.name)} />
          {job.responsibilities.length > 0 && (
            <section>
              <h3>What you would do</h3>
              <ul className="plain">{job.responsibilities.map((x) => <li key={x}>{x}</li>)}</ul>
            </section>
          )}
        </>
      )}
      <div className="actions">
        <button className="primary" onClick={onBack}>Back to “{back}”</button>
        <button onClick={onNew}>Use another job</button>
      </div>
    </div>
  )
}

export function AnswersView({ transcript, back, onBack }) {
  return (
    <div className="single panel">
      <h1>Your answers</h1>
      <p>The interview is finished. To correct something, open “Check facts”.</p>
      {transcript.length === 0 && <p>You did not answer any questions.</p>}
      <div className="messages">
        {transcript.map((turn, i) => (
          <div key={i}>
            <p className="them">{turn.question}</p>
            <p className="me">{turn.answer}</p>
          </div>
        ))}
      </div>
      <div className="actions"><button className="primary" onClick={onBack}>Back to “{back}”</button></div>
    </div>
  )
}
