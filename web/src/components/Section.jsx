export default function Section({ title, intro, children, id }) {
  return (
    <section id={id} className="border-t border-rule py-10 first:border-t-0">
      <h2 className="text-2xl font-semibold md:text-[28px]">{title}</h2>
      {intro && <div className="prose-col mt-2 text-ink-2">{intro}</div>}
      <div className="mt-6">{children}</div>
    </section>
  )
}
