export function Loading() {
  return <p className="py-16 text-ink-3">Loading data…</p>
}
export function LoadError({ message }) {
  return (
    <p className="py-16 text-hawk">
      {message}. The data files are created by the pipeline (step 17); check that web/public/data exists.
    </p>
  )
}
export function Gate({ states, children }) {
  const err = states.find((s) => s.error)
  if (err) return <LoadError message={err.error} />
  if (states.some((s) => s.loading)) return <Loading />
  return children(...states.map((s) => s.data))
}
