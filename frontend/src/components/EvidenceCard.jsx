function safeHref(value) {
  const raw = String(value || "").trim();
  if (/^https?:\/\//i.test(raw)) return raw;
  return null;
}

export default function EvidenceCard({ card }) {
  if (!card) return null;
  const href = safeHref(card.source_link);
  const breakdown = card.breakdown || [];
  return (
    <article className="evidence-card">
      <header>
        <span className="ev-type">{card.source_type || "Source"}</span>
        <b className={`ev-points ${card.points_awarded > 0 ? "" : "zero"}`}>
          {card.points_awarded > 0 ? `+${card.points_awarded}` : "0"} pts
        </b>
      </header>
      <p className="ev-finding">“{card.finding}”</p>
      <div className="ev-meta">
        <span>n = {card.sample_size || "—"}</span>
        <span>{card.evidence_date || "undated"}</span>
        <span>round {card.round}</span>
      </div>
      {breakdown.length > 0 && (
        <div className="ev-breakdown" title="Relevant · Specific · Verifiable">
          {breakdown.map(item => <span key={item.key}>+{item.points} {item.label.slice(0, 3)}</span>)}
        </div>
      )}
      {href
        ? <a className="ev-link" href={href} target="_blank" rel="noreferrer">Open source link ↗</a>
        : <span className="ev-link muted">Source ref: {card.source_link || "not provided"}</span>}
    </article>
  );
}
