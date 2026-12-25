const PARTS = {
  must_have: ['Must-have skills', 45],
  nice_to_have: ['Nice-to-have skills', 15],
  keywords: ['Other keywords', 10],
  sections: ['Standard sections', 15],
  length: ['Length', 10],
  formatting: ['Simple layout', 5],
}

function Chips({ items, kind, empty }) {
  return items.length ? <ul className={`chips ${kind}`}>{items.map((x) => <li key={x}>{x}</li>)}</ul> : <p>{empty}</p>
}

// The ATS score with its parts, and the honest match level beside it.
export default function AtsReport({ before, after, match }) {
  return (
    <section className="ats">
      <h2>ATS score</h2>
      <div className="score">
        <div className="ring" style={{ '--score': after.score }} role="img" aria-label={`${after.score} of 100`}><strong>{after.score}</strong></div>
        <p>{before ? `Your old CV scored ${before.score}. This one scores ${after.score} of 100.` : `This CV scores ${after.score} of 100.`}</p>
      </div>
      <p className={`match ${match.level}`}>{match.message}</p>
      <h3>Found in your CV</h3>
      <Chips items={after.matched} kind="good" empty="None of the keywords yet." />
      <h3>Not in your CV</h3>
      <Chips items={after.missing} kind="bad" empty="Nothing is missing." />
      <details>
        <summary>How the score adds up</summary>
        <table>
          <tbody>
            {Object.entries(PARTS).map(([key, [label, most]]) => (
              <tr key={key}><th scope="row">{label}</th><td>{after.parts[key]} of {most}</td></tr>
            ))}
          </tbody>
        </table>
        <p className="help">If the job post names no skills of one kind, that part is left out and the rest is scaled to 100.</p>
      </details>
    </section>
  )
}
