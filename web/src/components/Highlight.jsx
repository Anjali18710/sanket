// Highlights the words that earned a sentence its hawkish / dovish points.
function terms(hits) {
  if (!hits) return []
  return hits.split(';').map((h) => h.trim()).filter(Boolean).flatMap((h) => {
    if (h.startsWith('inflation+') || h.startsWith('inflation-') || h.startsWith('growth+') || h.startsWith('growth-')) {
      return [h.slice(h.search(/[+-]/) + 1)]
    }
    return [h]
  })
}

export default function Highlight({ text, hawk, dove }) {
  const marks = [...terms(hawk).map((t) => [t, 'hawk']), ...terms(dove).map((t) => [t, 'dove'])]
  if (!marks.length) return <>{text}</>
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const re = new RegExp(`(\\b(?:${marks.map(([t]) => esc(t)).join('|')})\\w*)`, 'gi')
  return (
    <>
      {text.split(re).map((part, i) => {
        const m = marks.find(([t]) => part.toLowerCase().startsWith(t.toLowerCase()))
        return m && i % 2 === 1 ? <mark key={i} className={m[1]}>{part}</mark> : <span key={i}>{part}</span>
      })}
    </>
  )
}
