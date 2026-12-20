import EvidenceCard from "./EvidenceCard";

const STATUS_LABELS = {
  unproven: "Unproven",
  partial: "Partially supported",
  strong: "Strongly supported",
  contradicted: "Contradicted / needs clarification",
};

function ClaimGroup({ title, kicker, claims, statusClass, empty }) {
  return (
    <div className={`report-group group-${statusClass}`}>
      <div className="report-group-head">
        <div>
          <small>{kicker}</small>
          <h3>{title} <span>{claims.length}</span></h3>
        </div>
        <i className={`legend-dot ${statusClass}-dot`} />
      </div>
      {claims.length === 0 ? <p className="muted small">{empty}</p> : claims.map(claim => {
        const cards = claim.evidence_cards || [];
        const latest = cards[cards.length - 1];
        return (
          <article className="report-claim" key={claim.id}>
            <div className="report-claim-top">
              <b>{String(claim.id).replace("claim-", "CLAIM ")} · {claim.category}</b>
              <span className={`state-pill state-${claim.status}`}>{STATUS_LABELS[claim.status] || claim.status}</span>
            </div>
            <p>{claim.text}</p>
            {claim.status === "contradicted" && claim.contradiction_note && (
              <div className="claim-note purple">Needs clarification: {claim.contradiction_note}</div>
            )}
            {claim.at_risk && claim.risk_reason && <div className="claim-note risk">{claim.risk_reason}</div>}
            {latest && statusClass !== "contradicted" && <EvidenceCard card={latest} />}
            {cards.length > 1 && <small className="more-cards">+ {cards.length - 1} earlier evidence card{cards.length > 2 ? "s" : ""}</small>}
          </article>
        );
      })}
    </div>
  );
}

export default function Report({ report, onNewMatch }) {
  if (!report) return null;
  const strong = report.strong_claims || report.supported_claims || [];
  const partial = report.partial_claims || [];
  const unproven = report.unproven_claims || [];
  const contradicted = report.contradicted_claims || [];
  const bluff = report.bluff_drill;
  const falseCalls = (report.bluff_calls || []).filter(call => !call.correct);
  const won = report.status === "won";

  return (
    <section className="panel report" aria-label="Final battle report">
      <div className="report-head">
        <div>
          <small>FINAL REPORT · {String(report.player_name || "PLAYER").toUpperCase()}</small>
          <h2>{won ? "Case defended." : "Case needs more evidence."}</h2>
          <p className="report-sub">
            {won
              ? `You reached ${report.milestone?.label || "the target"} territory in ${report.rounds_used} round${report.rounds_used === 1 ? "" : "s"}.`
              : `Eight rounds used. The audit below shows exactly which claims still need proof.`}
          </p>
        </div>
        <div className="report-score-block">
          <strong className="score">{report.score}<small> / 100</small></strong>
          <span className={`tier-pill tier-${report.milestone?.key || "fragile"}`}>{report.milestone?.label}</span>
        </div>
      </div>

      <div className="report-summary-strip">
        <div><span>Status</span><b className={won ? "win" : "not-yet"}>{won ? "Defended" : "Not yet defensible"}</b></div>
        <div><span>Rounds used</span><b>{report.rounds_used} / {report.max_rounds || 8}</b></div>
        <div><span>Win threshold</span><b>{report.target_score || 70} · Defendable</b></div>
        <div><span>Evidence cards</span><b>{report.evidence_history?.length || 0}</b></div>
      </div>

      <section className="report-section">
        <div className="report-section-head">
          <div><small>CLAIM AUDIT</small><h3>What held, what partly held, what broke</h3></div>
        </div>
        <div className="report-groups">
          <ClaimGroup title="Strongly supported" kicker="TEAL" claims={strong} statusClass="strong" empty="No claim reached strongly supported yet." />
          <ClaimGroup title="Partially supported" kicker="AMBER" claims={partial} statusClass="partial" empty="No claim is partially supported yet." />
          <ClaimGroup title="Unproven" kicker="RED" claims={unproven} statusClass="unproven" empty="Every claim has at least partial support." />
          <ClaimGroup title="Contradicted / needs clarification" kicker="PURPLE" claims={contradicted} statusClass="contradicted" empty="No contradictions or clarification flags." />
        </div>
      </section>

      <section className="report-section">
        <div className="bluff-reveal">
          <div className="bluff-reveal-head">
            <div>
              <small>BLUFF DRILL REVEAL</small>
              <h3>{bluff ? (bluff.was_caught ? "You caught CounterCase's bluff." : "CounterCase's bluff went unchallenged.") : "No bluff was reached."}</h3>
            </div>
            {bluff && <span className={`bluff-status ${bluff.was_caught ? "caught" : "missed"}`}>{bluff.was_caught ? "Caught by you" : "Missed"}</span>}
          </div>
          {bluff ? (
            <>
              <p className="bluff-meta">
                Planted in round {bluff.round} on {String(bluff.claim_id).replace("claim-", "claim ")} · {bluff.flaw_type || "Flawed reasoning"}
                {bluff.called_via === "challenge" ? " · caught through your challenge" : ""}
              </p>
              <blockquote>“{bluff.objection}”</blockquote>
              <p className="bluff-why"><b>Why it was a bluff:</b> {bluff.flaw}</p>
              {falseCalls.length > 0 && (
                <p className="bluff-why muted">
                  False bluff calls: {falseCalls.length} ({falseCalls.reduce((sum, call) => sum + (call.penalty || 0), 0)} point penalty).
                </p>
              )}
            </>
          ) : (
            <p className="muted">The match ended before the Bluff Drill round. Reach round two to see the planted objection.</p>
          )}
        </div>
      </section>

      <section className="report-section">
        <div className="report-section-head">
          <div><small>YOUR NEXT MOVES</small><h3>Claim-specific action plan</h3></div>
          <p>Each task attacks one claim, not the pitch in general.</p>
        </div>
        <div className="action-plan">
          {(report.action_plan || []).map((item, index) => (
            <article className="action-plan-item" key={item.claim_id || index}>
              <div className="action-plan-top">
                <span>CLAIM {String(item.claim_id || index + 1).replace("claim-", "").padStart(2, "0")} · {(item.claim_text || "").slice(0, 74)}{(item.claim_text || "").length > 74 ? "…" : ""}</span>
                <i>{item.effort || "1 week"}</i>
              </div>
              <p className="action-task">{item.task}</p>
              {item.why && <p className="action-why">{item.why}</p>}
            </article>
          ))}
        </div>
      </section>

      {report.contradictions?.length > 0 && (
        <section className="report-section">
          <div className="report-section-head"><div><small>CONTRADICTION AUDIT</small><h3>Statements that needed resolving</h3></div></div>
          <div className="contradiction-list">
            {report.contradictions.map((item, index) => (
              <div className="audit-item" key={index}>
                <b>Round {item.round}{item.claim_id ? ` · ${item.claim_id}` : ""}</b>
                <p>{item.explanation}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      <div className="report-foot">
        <p>{report.disclaimer}</p>
        <button type="button" onClick={onNewMatch}>Run another pitch <span>→</span></button>
      </div>
    </section>
  );
}
