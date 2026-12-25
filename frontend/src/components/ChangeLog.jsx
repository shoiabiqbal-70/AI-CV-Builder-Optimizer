const NAMES = { reworded: 'Reworded', added: 'Added from your answers', reordered: 'Reordered', removed: 'Left out', kept: 'Kept as it was' }

// Mark the words that differ. This is the classic "longest common subsequence" method: fill a table
// with the length of the best match from each position, then walk through it from the start.
export function diffWords(before, after) {
  const a = before.split(/\s+/).filter(Boolean)
  const b = after.split(/\s+/).filter(Boolean)
  const table = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0))
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      table[i][j] = a[i] === b[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1])
    }
  }
  const parts = []
  let i = 0
  let j = 0
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) parts.push(['same', a[i++], j++])
    else if (j >= b.length || (i < a.length && table[i + 1][j] >= table[i][j + 1])) parts.push(['gone', a[i++]])
    else parts.push(['new', b[j++]])
  }
  return parts
}

function Diff({ before, after }) {
  return (
    <p className="diff">
      {diffWords(before, after).map(([type, word], index) => {
        if (type === 'gone') return <del key={index}>{word} </del>
        if (type === 'new') return <ins key={index}>{word} </ins>
        return <span key={index}>{word} </span>
      })}
    </p>
  )
}

// Path B: what changed and why, grouped by the kind of change.
export default function ChangeLog({ changes }) {
  return (
    <section className="panel">
      <h2>What changed and why</h2>
      {Object.entries(NAMES).map(([type, name]) => {
        const items = changes.filter((change) => change.type === type)
        if (!items.length) return null
        return (
          <details key={type} open={type === 'reworded' || type === 'added'}>
            <summary>{name} ({items.length})</summary>
            {items.map((change, index) => (
              <div className="change" key={index}>
                {change.type === 'reworded' ? <Diff before={change.before} after={change.after} /> : <p>{change.after || change.before}</p>}
                <small>{change.section}. {change.reason}</small>
              </div>
            ))}
          </details>
        )
      })}
    </section>
  )
}
