const PARTS = {
  must_have: ['Must-have skills', 45],
  nice_to_have: ['Nice-to-have skills', 15],
  keywords: ['Other keywords', 10],
  sections: ['Standard sections', 15],
  length: ['Length', 10],
  formatting: ['Simple layout', 5],
}

// The ATS score with its parts, and the honest match level beside it.
export default function AtsReport({ before, after, match }) {
  return (
    <section className="panel ats">
      <h2>ATS score</h2>
      <p className="score">
        {before && <><span className="old">{before.score}</span><span className="to"> to </span></>}
        <strong>{after.score}</strong> of 100
      </p>
      <p className={`match ${match.level}`}>{match.message}</p>
      <h3>Found in your CV</h3>
      <p>{after.matched.join(', ') || 'None of the keywords yet.'}</p>
      <h3>Not in your CV</h3>
      <p>{after.missing.join(', ') || 'Nothing is missing.'}</p>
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
