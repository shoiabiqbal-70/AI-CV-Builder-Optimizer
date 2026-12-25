const NAMES = { matched: 'Matched', transferable: 'Related experience', missing: 'Not in your CV' }

// Path B: what already matches the job, what is related and what is missing.
export default function GapList({ gaps, before }) {
  return (
    <section className="panel gaps">
      <h2>Your CV and this job</h2>
      {before && (
        <p className="before">
          ATS score now <strong>{before.score}</strong> of 100
          <meter min="0" max="100" value={before.score}>{before.score}</meter>
        </p>
      )}
      {Object.entries(NAMES).map(([status, name]) => {
        const items = gaps.items.filter((item) => item.status === status)
        if (!items.length) return null
        return (
          <div key={status} className={`gap-group ${status}`}>
            <h3>{name}</h3>
            <ul>
              {items.map((item) => (
                <li key={item.requirement}>
                  {item.requirement}
                  {item.importance === 'nice_to_have' && <small> (nice to have)</small>}
                  {item.note && <small className="note">{item.note}</small>}
                </li>
              ))}
            </ul>
          </div>
        )
      })}
    </section>
  )
}
