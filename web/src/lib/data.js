import { useEffect, useState } from 'react'

const cache = {}

// Loads /data/<name>.json once and shares it between pages.
export function useData(name) {
  const [state, setState] = useState(cache[name] ? { data: cache[name] } : { loading: true })
  useEffect(() => {
    if (cache[name]) return
    let alive = true
    fetch(`/data/${name}.json`)
      .then((r) => {
        if (!r.ok) throw new Error(`Could not load ${name}.json (HTTP ${r.status})`)
        return r.json()
      })
      .then((d) => { cache[name] = d; if (alive) setState({ data: d }) })
      .catch((e) => alive && setState({ error: e.message }))
    return () => { alive = false }
  }, [name])
  return state
}
