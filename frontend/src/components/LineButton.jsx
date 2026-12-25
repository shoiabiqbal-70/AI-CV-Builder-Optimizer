// A CV line or letter sentence that works as a button. It is a span, because a real button
// cannot wrap inside a paragraph: every sentence would start on a new line.
export default function LineButton({ item, selected, title, onSelect }) {
  function onKeyDown(event) {
    if (event.key !== 'Enter' && event.key !== ' ') return
    event.preventDefault() // the space key would scroll the page
    onSelect(item)
  }
  return (
    <span role="button" tabIndex={0} className={`cv-line ${item.edited ? 'edited' : ''}`} aria-pressed={selected} title={title} onClick={() => onSelect(item)} onKeyDown={onKeyDown}>
      {item.text}
    </span>
  )
}
