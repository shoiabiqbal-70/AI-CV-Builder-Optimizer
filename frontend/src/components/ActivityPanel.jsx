// Which agent ran, in what order, what it decided, and every Fact-Checker verdict.
export default function ActivityPanel({ events }) {
  return (
    <section className="panel activity">
      <h2>Agent activity</h2>
      <ol>
        {events.map((event, index) => {
          const rejected = event.verdicts.filter((v) => !v.supported)
          const supported = event.verdicts.filter((v) => v.supported)
          return (
            <li key={index} className={rejected.length ? 'has-rejected' : ''}>
              <p>
                <strong>{event.agent}</strong> {event.action}
                {event.latency_ms > 0 && <small> {(event.latency_ms / 1000).toFixed(1)} s</small>}
              </p>
              {event.detail && <small>{event.detail}</small>}
              {rejected.map((v) => (
                <p key={v.claim_id} className="rejected">
                  <del>{v.text}</del>
                  <small>{v.reason} Checked by {v.checked_by === 'code' ? 'an exact rule' : 'the AI fact-checker'}.</small>
                </p>
              ))}
              {supported.length > 0 && (
                <details>
                  <summary>{supported.length} supported claims</summary>
                  <ul>{supported.map((v) => <li key={v.claim_id}>{v.text} <small>{v.reason}</small></li>)}</ul>
                </details>
              )}
            </li>
          )
        })}
      </ol>
    </section>
  )
}
