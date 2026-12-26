export function StatCard({
  label,
  value,
  note,
}: {
  label: string;
  value: string;
  note?: string;
}) {
  return (
    <article className="rounded-xl border border-mist bg-white p-4 shadow-card">
      <p className="text-xs uppercase tracking-wide text-navy/70">{label}</p>
      <p className="mt-2 font-serif text-2xl text-navy">{value}</p>
      {note ? <p className="mt-2 text-sm text-ink/70">{note}</p> : null}
    </article>
  );
}
