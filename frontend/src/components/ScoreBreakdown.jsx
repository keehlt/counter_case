const STATUS_LABELS = {
  unproven: "Unproven",
  partial: "Partially supported",
  strong: "Strongly supported",
  contradicted: "Contradicted / needs clarification",
};

export default function ScoreBreakdown({ result }) {
  if (!result) return null;
  const points = Number(result.points_awarded || 0);
  const signed = `${points >= 0 ? "+" : ""}${points}`;
  const contradicts = result.stance === "contradicts";
  const status = result.claim_status || "unproven";
  return (
    <div className={`score-breakdown ${contradicts ? "contradicted" : ""}`} aria-live="polite">
      <div className="sb-head">
        <div>
          <small>SCORE BREAKDOWN · {String(result.claim_id || "").toUpperCase()}</small>
          <div className="sb-formula">
            {(result.breakdown || []).map((item, index) => (
              <span key={item.key}>
                <b>+{item.points}</b> {item.label}
                {index < result.breakdown.length - 1 && <i aria-hidden="true">·</i>}
              </span>
            ))}
          </div>
        </div>
        <div className="sb-total">
          <strong>{signed}</strong>
          <span>point{Math.abs(points) === 1 ? "" : "s"}</span>
        </div>
      </div>
      {contradicts && (
        <p className="sb-warning">
          This evidence contradicts your claim. Quality score: {result.quality_points ?? 0}/9 · 0 conviction points added.
        </p>
      )}
      {result.explanation && <p className="sb-explain">{result.explanation}</p>}
      {result.what_would_raise?.length > 0 && (
        <div className="raise-box">
          <b>What would raise this score?</b>
          <ul>
            {result.what_would_raise.map((tip, index) => <li key={index}>{tip}</li>)}
          </ul>
        </div>
      )}
      <div className="sb-foot">
        <span>Claim status</span>
        <b className={`state-pill state-${status}`}>{STATUS_LABELS[status] || status}</b>
      </div>
    </div>
  );
}
