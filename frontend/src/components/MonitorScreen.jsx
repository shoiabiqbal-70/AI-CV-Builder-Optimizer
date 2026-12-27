import { useEffect, useState } from 'react'
import { api } from '../api.js'

const seconds = (ms) => `${(ms / 1000).toFixed(1)} s`

function Table({ caption, first, rows }) {
  return (
    <div className="table-wrap">
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr><th scope="col">{first}</th><th>Steps</th><th>Typical (p50)</th><th>Slow (p95)</th><th>Tokens in</th><th>Tokens out</th><th>Cost</th><th>Errors</th></tr>
        </thead>
        <tbody>
          {Object.entries(rows).map(([name, r]) => (
            <tr key={name}>
              <th scope="row">{{ build: 'Build from scratch', optimize: 'Improve a CV' }[name] || name}</th>
              <td>{r.steps}</td><td>{seconds(r.p50_ms)}</td><td>{seconds(r.p95_ms)}</td>
              <td>{r.input_tokens.toLocaleString()}</td><td>{r.output_tokens.toLocaleString()}</td>
              <td>${r.cost_usd.toFixed(4)}</td><td>{(r.error_rate * 100).toFixed(1)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

// Speed, tokens, cost and errors for each agent and each path. It holds no personal data.
export default function MonitorScreen({ run }) {
  const [data, setData] = useState(null)
  const load = () => run('Loading the numbers…', async () => setData(await api.metrics()))
  useEffect(() => { load() }, [])
  if (!data) return null
  const empty = !Object.keys(data.by_agent).length
  return (
    <section className="panel monitor">
      <h1>Monitoring</h1>
      {empty ? <p>No sessions have run yet. Create a CV and come back.</p> : (
        <>
          <Table caption="By agent" first="Agent" rows={data.by_agent} />
          <Table caption="By path" first="Path" rows={data.by_path} />
          <p>
            Cost per CV: {Object.entries(data.by_path).map(([p, r]) => `${p === 'build' ? 'build from scratch' : 'improve a CV'} ${r.cvs ? `$${r.cost_per_cv_usd.toFixed(4)} (average of ${r.cvs})` : 'no finished CV yet'}`).join(', ')}
          </p>
        </>
      )}
      <button onClick={load}>Refresh</button>
    </section>
  )
}
