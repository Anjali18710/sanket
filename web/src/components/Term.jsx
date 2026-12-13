import { useId, useState } from 'react'
import { GLOSSARY } from '../lib/glossary'

// A dotted-underlined term; hover, focus or tap shows a plain-language definition.
export default function Term({ id, children }) {
  const [open, setOpen] = useState(false)
  const tipId = useId()
  return (
    <span className="relative inline-block">
      <button
        type="button"
        className="cursor-help border-b border-dotted border-ink-3 text-inherit"
        aria-describedby={open ? tipId : undefined}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={() => setOpen((o) => !o)}
      >
        {children}
      </button>
      {open && (
        <span
          role="tooltip"
          id={tipId}
          className="absolute left-0 top-full z-30 mt-1 w-72 rounded bg-ink px-3 py-2 text-left font-sans text-[13px] font-normal leading-snug text-paper shadow-lg"
        >
          {GLOSSARY[id]}
        </span>
      )}
    </span>
  )
}
