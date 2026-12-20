import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./services/api";
import FaultlineMap from "./components/FaultlineMap";
import MilestoneTrack, { DEFAULT_MILESTONES } from "./components/MilestoneTrack";
import ScoreBreakdown from "./components/ScoreBreakdown";
import EvidenceCard from "./components/EvidenceCard";
import Report from "./components/Report";

const SOURCE_TYPES = [
  "Primary survey",
  "Customer interviews",
  "A/B test or pilot",
  "Company data",
  "Academic study",
  "Government data",
  "Industry report",
  "News article",
  "Internal notes",
  "Other",
];

const STATUS_LABELS = {
  unproven: "Unproven",
  partial: "Partially supported",
  strong: "Strongly supported",
  contradicted: "Contradicted / needs clarification",
};

const FALLBACK_SAMPLES = [
  {
    id: "campus-food-delivery",
    title: "Campus food delivery",
    tagline: "₹15 delivery for hostellers, run by nearby student riders.",
    pitch: "Students on our campus will order food delivery at least twice a week. A ₹15 delivery fee is low enough to win orders from hostellers. We can keep delivery cost under ₹10 per order. That depends on recruiting enough nearby student riders for peak hours. Campus density gives us 1,000+ weekly orders within a 2 km radius.",
  },
  {
    id: "ai-attendance-app",
    title: "AI attendance app",
    tagline: "Sub-five-minute setup for lecturers, 30-second roll call.",
    pitch: "Lecturers will adopt our AI attendance app if setup takes under five minutes. Face recognition can mark a 60-student class in under 30 seconds. Students will accept continuous camera-based attendance without a privacy backlash. Colleges will pay ₹20,000 per department per year for the tool. The app can run accurately on low-end classroom phones.",
  },
  {
    id: "sustainable-packaging",
    title: "Sustainable packaging",
    tagline: "Compostable takeaway boxes at a 10% premium for cafes.",
    pitch: "Cafes will switch to our compostable packaging at a 10% price premium. Our packaging costs less than ₹12 per box at 5,000-unit volumes. We can secure 5,000 units per month from a certified supplier. Compostable boxes keep food fresh and leak-free for 45 minutes. Customers will pay the premium once cafes label it clearly.",
  },
];

const HEALTH_LABELS = {
  checking: "Checking API",
  live: "Live AI",
  demo: "Demo mode",
  offline: "API offline",
};

function today() {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

function emptyEvidence(sourceType = "Primary survey") {
  return {
    source_link: "",
    source_type: sourceType,
    sample_size: "",
    evidence_date: today(),
    finding: "",
  };
}

function pretty(value) {
  return String(value || "").replaceAll("_", " ");
}

function signed(value) {
  const number = Number(value || 0);
  return `${number >= 0 ? "+" : ""}${number}`;
}

export default function App() {
  const [game, setGame] = useState(null);
  const [playerName, setPlayerName] = useState("Player");
  const [pitch, setPitch] = useState("");
  const [reply, setReply] = useState("");
  const [evidence, setEvidence] = useState(() => emptyEvidence());
  const [challenge, setChallenge] = useState("");
  const [claimId, setClaimId] = useState("");
  const [report, setReport] = useState(null);
  const [samples, setSamples] = useState(FALLBACK_SAMPLES);
  const [pendingSample, setPendingSample] = useState("");
  const [bluffArmed, setBluffArmed] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [health, setHealth] = useState("checking");
  const chatRef = useRef(null);
  const reportRef = useRef(null);

  useEffect(() => {
    let alive = true;
    api.health()
      .then(data => { if (alive) setHealth(data.mode === "live" ? "live" : "demo"); })
      .catch(() => { if (alive) setHealth("offline"); });
    api.samples()
      .then(data => { if (alive && data.samples?.length) setSamples(data.samples); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight;
  }, [game?.messages?.length]);

  useEffect(() => {
    setBluffArmed(false);
  }, [game?.last_objection?.objection, game?.last_objection?.bluff_call_resolved]);

  useEffect(() => {
    if (report && reportRef.current) {
      reportRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [report]);

  async function run(fn) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message || "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  function resetForNewMatch() {
    setGame(null);
    setReport(null);
    setPitch("");
    setReply("");
    setChallenge("");
    setEvidence(emptyEvidence());
    setClaimId("");
    setBluffArmed(false);
    setError("");
  }

  const startBlank = () => run(async () => {
    const started = await api.start(playerName);
    resetForNewMatch();
    setGame(started);
  });

  const startWithSample = sample => {
    setPendingSample(sample.id);
    run(async () => {
      const started = await api.start(playerName);
      const playing = await api.pitch(started.id, sample.pitch);
      resetForNewMatch();
      setGame(playing);
      setPitch(sample.pitch);
      setClaimId(playing.claims[0]?.id || "");
    }).finally(() => setPendingSample(""));
  };

  const sendPitch = event => {
    event.preventDefault();
    run(async () => {
      const updated = await api.pitch(game.id, pitch);
      setGame(updated);
      setClaimId(updated.claims[0]?.id || "");
    });
  };

  const sendReply = event => {
    event.preventDefault();
    run(async () => {
      const updated = await api.reply(game.id, reply);
      setGame(updated);
      setReply("");
    });
  };

  const sendEvidence = event => {
    event.preventDefault();
    run(async () => {
      const payload = {
        claim_id: claimId,
        source_link: evidence.source_link.trim(),
        source_type: evidence.source_type,
        sample_size: evidence.sample_size.trim(),
        evidence_date: evidence.evidence_date,
        finding: evidence.finding.trim(),
      };
      const result = await api.evidence(game.id, payload);
      setGame(result.game);
      setEvidence(prev => emptyEvidence(prev.source_type));
    });
  };

  const sendChallenge = event => {
    event.preventDefault();
    run(async () => {
      const result = await api.challenge(game.id, challenge);
      setGame(result.game);
      setChallenge("");
    });
  };

  const callBluff = () => {
    run(async () => {
      const result = await api.bluff(game.id);
      setGame(result.game);
      setBluffArmed(false);
    });
  };

  const showReport = () => run(async () => {
    setReport(await api.report(game.id));
  });

  const claims = game?.claims || [];
  const edges = game?.edges || [];
  const messages = game?.messages || [];
  const lastCountercaseIndex = messages.reduce((last, message, index) => (message.speaker === "countercase" ? index : last), -1);
  const milestone = game?.milestone || DEFAULT_MILESTONES[0];
  const nextMilestone = game?.next_milestone;
  const selectedClaim = useMemo(() => claims.find(claim => claim.id === claimId) || null, [claims, claimId]);
  const selectedDependencies = useMemo(() => edges.filter(edge => edge.target === claimId), [edges, claimId]);
  const selectedDependents = useMemo(() => edges.filter(edge => edge.source === claimId), [edges, claimId]);
  const claimsById = useMemo(() => Object.fromEntries(claims.map(claim => [claim.id, claim])), [claims]);
  const strongCount = claims.filter(claim => claim.status === "strong").length;
  const atRiskCount = claims.filter(claim => claim.at_risk).length;
  const canCallBluff = Boolean(
    game?.status === "playing"
    && game?.last_objection
    && !game.last_objection.bluff_call_resolved
  );
  const lastBluffCall = game?.last_bluff_call;
  const lastChallenge = game?.last_challenge;
  const selectedCards = selectedClaim?.evidence_cards || [];

  return (
    <main className="wrap">
      <header>
        <div className="logo"><b>C</b><span>COUNTERCASE</span></div>
        <div className="header-right">
          <span className="tagline">YOUR IDEA&apos;S TOUGHEST OPPONENT</span>
          <span className={`health ${health}`}>● {HEALTH_LABELS[health] || health}</span>
        </div>
      </header>

      {error && <div className="error" role="alert"><b>Something went wrong</b><span>{error}</span></div>}

      {!game && (
        <>
          <section className="hero">
            <div className="hero-copy">
              <small>PITCH IT · DEFEND IT · FIND THE FAULTLINE</small>
              <h1>Make your idea<br /><i>prove itself.</i></h1>
              <p>
                An AI opponent challenges your assumptions, maps what depends on what,
                and moves the score only when evidence holds up. Confidence earns nothing.
              </p>
              <div className="start-row">
                <input
                  aria-label="Player name"
                  value={playerName}
                  onChange={event => setPlayerName(event.target.value)}
                  placeholder="Your name"
                  maxLength={60}
                />
                <button type="button" onClick={startBlank} disabled={busy}>Start a match <span>→</span></button>
              </div>
              <div className="hero-chips">
                <span>Starts at 20</span>
                <span>Win at 70</span>
                <span>8 rounds</span>
                <span>1 Bluff Drill</span>
              </div>
            </div>
            <div className="hero-orbit" aria-hidden="true">
              <div className="orbit-ring ring-outer"><i /></div>
              <div className="orbit-ring ring-mid"><i /></div>
              <div className="orbit-ring ring-inner"><i /></div>
              <div className="orbit-center"><small>WIN AT</small><b>70</b><span>defendable</span></div>
              <div className="orbit-tag tag-a">CLAIM</div>
              <div className="orbit-tag tag-b">EVIDENCE</div>
              <div className="orbit-tag tag-c">SCORE</div>
            </div>
          </section>

          <section className="samples-section">
            <div className="section-head">
              <div>
                <small>JUDGE DEMO · ONE CLICK</small>
                <h2>Try a sample pitch</h2>
              </div>
              <p>Pick a case. CounterCase extracts its claims, maps the dependencies and starts the cross-examination immediately.</p>
            </div>
            <div className="samples-grid">
              {samples.map((sample, index) => (
                <button
                  type="button"
                  className="sample-card"
                  key={sample.id || sample.title}
                  onClick={() => startWithSample(sample)}
                  disabled={busy}
                >
                  <span className="sample-num">SAMPLE 0{index + 1}</span>
                  <h3>{sample.title}</h3>
                  <p>{sample.tagline}</p>
                  <span className="sample-cta">
                    {pendingSample === sample.id ? "Preparing debate…" : "Start this debate"} <i>→</i>
                  </span>
                </button>
              ))}
            </div>
          </section>

          <section className="landing-explainer">
            <div className="landing-rules">
              <small>SCORING WITHOUT THE MYSTERY</small>
              <h2>Start at 20. Reach 70. Every point is explained.</h2>
              <div className="rule-cards">
                <div className="rule-card"><b>+4 <span>Relevant</span></b><p>Does the finding directly test this exact claim?</p></div>
                <div className="rule-card"><b>+3 <span>Specific</span></b><p>Does it include real numbers, a segment and a time period?</p></div>
                <div className="rule-card"><b>+2 <span>Verifiable</span></b><p>Can a reviewer locate the source, sample and date?</p></div>
                <div className="rule-card rule-bluff"><b>+6 <span>Bluff caught</span></b><p>CounterCase plants one flawed objection per match. Catch it for a bonus.</p></div>
              </div>
            </div>
            <div className="landing-milestones">
              <MilestoneTrack score={20} milestone={DEFAULT_MILESTONES[0]} milestones={DEFAULT_MILESTONES} />
            </div>
          </section>
        </>
      )}

      {game && (
        <section className="grid">
          <article className="panel main-panel">
            <div className="score-header">
              <div>
                <small>LIVE MATCH · {String(game.player_name || "PLAYER").toUpperCase()}</small>
                <h2>{game.status === "created" ? "Start with your pitch" : game.status === "won" ? "Case defended" : "Defend your case"}</h2>
              </div>
              <div className="score-block">
                <strong className="score">{game.score}<small> / 100</small></strong>
                <span className={`tier-pill tier-${milestone.key}`}>{milestone.label}</span>
              </div>
            </div>

            <div className="score-progress">
              <MilestoneTrack score={game.score} milestone={milestone} milestones={game.milestones} compact />
              <div className="goal-line">
                {nextMilestone
                  ? <span><b>+{nextMilestone.points_needed} pts</b> to {nextMilestone.label} ({nextMilestone.at})</span>
                  : <span>Top milestone reached</span>}
                <span>Win at {game.target_score || 70} · Defendable</span>
              </div>
            </div>

            <div className="round-row">
              <span>ROUND {game.round} / {game.max_rounds || 8}</span>
              <b className={`status ${game.status}`}>{pretty(game.status).toUpperCase()}</b>
            </div>

            {game.status === "created" ? (
              <form onSubmit={sendPitch}>
                <label htmlFor="pitch">Your project or business idea</label>
                <textarea
                  id="pitch"
                  minLength="20"
                  maxLength="5000"
                  required
                  value={pitch}
                  onChange={event => setPitch(event.target.value)}
                  placeholder="Describe the idea, who it helps, and the assumptions behind it..."
                />
                <div className="form-foot">
                  <small>{pitch.length}/5000 characters</small>
                  <button disabled={busy || pitch.trim().length < 20}>{busy ? "Mapping claims…" : "Analyse my pitch →"}</button>
                </div>
              </form>
            ) : (
              <>
                <div className="chat" ref={chatRef}>
                  {messages.map((message, index) => (
                    <div className={`msg ${message.speaker} ${index === lastCountercaseIndex ? "latest" : ""}`} key={index}>
                      <small>{message.speaker === "countercase" ? "COUNTERCASE" : message.speaker === "user" ? "YOU" : "MATCH UPDATE"}</small>
                      <p>{message.text}</p>
                    </div>
                  ))}
                </div>

                {game.status === "playing" && game.last_objection && (
                  <div className={`bluff-bar ${canCallBluff ? "open" : "resolved"} ${bluffArmed ? "armed" : ""}`}>
                    <div className="bluff-copy">
                      <span className="bluff-badge">BLUFF DRILL</span>
                      {canCallBluff ? (
                        <p>
                          CounterCase plants exactly <b>one flawed objection</b> per match. Call it correctly for
                          <b> +{game.bluff_bonus || 6}</b>; a false call costs <b>−{game.bluff_penalty || 3}</b>.
                        </p>
                      ) : (
                        <p>This objection has already been called. Keep pressing with evidence and reasoned challenges.</p>
                      )}
                    </div>
                    {canCallBluff && (
                      bluffArmed ? (
                        <div className="bluff-confirm">
                          <span>Sure? A wrong call costs −{game.bluff_penalty || 3}.</span>
                          <button type="button" className="danger-soft" onClick={callBluff} disabled={busy}>
                            {busy ? "Checking…" : "Yes, it's a bluff"}
                          </button>
                          <button type="button" className="ghost small" onClick={() => setBluffArmed(false)} disabled={busy}>Cancel</button>
                        </div>
                      ) : (
                        <button type="button" className="bluff-button" onClick={() => setBluffArmed(true)} disabled={busy}>
                          That&apos;s a bluff
                        </button>
                      )
                    )}
                  </div>
                )}

                {lastBluffCall && (
                  <div className={`result-box wide-result ${lastBluffCall.correct ? "accepted" : "rejected"}`}>
                    <b>
                      {lastBluffCall.correct
                        ? `Bluff caught · ${signed(lastBluffCall.points_awarded)} points`
                        : `Not a bluff · ${signed(lastBluffCall.points_awarded)} points`}
                    </b>
                    <p>{lastBluffCall.explanation}</p>
                  </div>
                )}

                {game.status === "playing" ? (
                  <div className="action-grid">
                    <form onSubmit={sendReply} className="action-card wide">
                      <div className="form-title">
                        <span>01</span>
                        <div>
                          <label htmlFor="reply">Defend your case</label>
                          <small>Answer the latest objection in your own words. This advances the round.</small>
                        </div>
                      </div>
                      <textarea
                        id="reply"
                        required
                        minLength="2"
                        maxLength="3000"
                        value={reply}
                        onChange={event => setReply(event.target.value)}
                        placeholder="Respond to the latest objection…"
                      />
                      <div className="card-foot">
                        <small className="hint">Evidence cards, accepted challenges and caught bluffs are what move the score.</small>
                        <button className="alt" disabled={busy || !reply.trim()}>{busy ? "Thinking…" : "Submit response →"}</button>
                      </div>
                    </form>

                    <form onSubmit={sendEvidence} className="action-card evidence-form">
                      <div className="form-title">
                        <span>02</span>
                        <div>
                          <label htmlFor="claim">Defend with evidence</label>
                          <small>Attach a structured evidence card to the selected claim.</small>
                        </div>
                      </div>
                      <label className="mini-label" htmlFor="claim">Target claim</label>
                      <select id="claim" value={claimId} onChange={event => setClaimId(event.target.value)}>
                        {claims.map((claim, index) => (
                          <option key={claim.id} value={claim.id}>
                            Claim {index + 1} · {claim.category} · {STATUS_LABELS[claim.status] || claim.status}
                          </option>
                        ))}
                      </select>
                      <div className="field-grid two">
                        <div>
                          <label className="mini-label" htmlFor="source_link">Source link</label>
                          <input
                            id="source_link"
                            type="text"
                            required
                            minLength={3}
                            maxLength={500}
                            value={evidence.source_link}
                            onChange={event => setEvidence(prev => ({ ...prev, source_link: event.target.value }))}
                            placeholder="https://… or notes reference"
                          />
                        </div>
                        <div>
                          <label className="mini-label" htmlFor="source_type">Source type</label>
                          <select
                            id="source_type"
                            value={evidence.source_type}
                            onChange={event => setEvidence(prev => ({ ...prev, source_type: event.target.value }))}
                          >
                            {SOURCE_TYPES.map(type => <option key={type} value={type}>{type}</option>)}
                          </select>
                        </div>
                      </div>
                      <div className="field-grid two">
                        <div>
                          <label className="mini-label" htmlFor="sample_size">Sample size</label>
                          <input
                            id="sample_size"
                            type="text"
                            required
                            maxLength={60}
                            value={evidence.sample_size}
                            onChange={event => setEvidence(prev => ({ ...prev, sample_size: event.target.value }))}
                            placeholder="e.g. 60 students / 3 cafes"
                          />
                        </div>
                        <div>
                          <label className="mini-label" htmlFor="evidence_date">Date</label>
                          <input
                            id="evidence_date"
                            type="date"
                            required
                            value={evidence.evidence_date}
                            onChange={event => setEvidence(prev => ({ ...prev, evidence_date: event.target.value }))}
                          />
                        </div>
                      </div>
                      <label className="mini-label" htmlFor="finding">One-line finding</label>
                      <textarea
                        id="finding"
                        className="finding-input"
                        required
                        minLength={10}
                        maxLength={500}
                        value={evidence.finding}
                        onChange={event => setEvidence(prev => ({ ...prev, finding: event.target.value }))}
                        placeholder="e.g. 41 of 60 hostellers ordered twice in the last 7 days and paid a median ₹25 delivery fee."
                      />
                      <div className="card-foot">
                        <small className="hint">Relevant /4 · Specific /3 · Verifiable /2</small>
                        <button disabled={busy || !claimId || !evidence.source_link.trim() || !evidence.sample_size.trim() || evidence.finding.trim().length < 10}>
                          {busy ? "Grading…" : "Grade evidence"}
                        </button>
                      </div>
                      <ScoreBreakdown result={game.last_evidence} />
                    </form>

                    <form onSubmit={sendChallenge} className="action-card challenge-card">
                      <div className="form-title">
                        <span>03</span>
                        <div>
                          <label htmlFor="challenge">Challenge a real objection</label>
                          <small>Name the flawed assumption or mismatch. Accepted: +{game.challenge_bonus || 3}.</small>
                        </div>
                      </div>
                      <textarea
                        id="challenge"
                        required
                        minLength="5"
                        maxLength="2000"
                        value={challenge}
                        onChange={event => setChallenge(event.target.value)}
                        placeholder="This objection assumes… / It ignores the fact that…"
                      />
                      <div className="card-foot">
                        <small className="hint">A fair objection is not a bluff.</small>
                        <button className="alt" disabled={busy || !challenge.trim()}>Submit challenge</button>
                      </div>
                      {lastChallenge && (
                        <div className={`result-box ${lastChallenge.accepted ? "accepted" : "rejected"}`}>
                          <b>
                            {lastChallenge.accepted
                              ? `${lastChallenge.caught_bluff ? "Caught the planted bluff" : "Challenge accepted"} · ${signed(lastChallenge.points_awarded)} points`
                              : "Challenge not accepted"}
                          </b>
                          <p>{lastChallenge.explanation}</p>
                        </div>
                      )}
                    </form>
                  </div>
                ) : (
                  <div className="finished">
                    <small>{game.status === "won" ? "CASE DEFENDED" : "ROUND LIMIT REACHED"}</small>
                    <h3>{game.status === "won" ? "You made the idea prove itself." : "The case is not yet defensible."}</h3>
                    <p>
                      {game.status === "won"
                        ? `You reached ${game.score}/100 — ${milestone.label} — in ${game.round} round${game.round === 1 ? "" : "s"}. The report shows what held and what still needs proof.`
                        : `You finished at ${game.score}/100 (${milestone.label}). The report turns every weak claim into a concrete next test.`}
                    </p>
                    <div className="finished-actions">
                      <button type="button" onClick={showReport} disabled={busy}>{busy ? "Building report…" : "View final report →"}</button>
                      <button type="button" className="ghost" onClick={resetForNewMatch}>New match</button>
                    </div>
                  </div>
                )}
              </>
            )}
          </article>

          <aside className="panel side-panel">
            <div className="side-head">
              <div>
                <small>FAULTLINE MAP</small>
                <h3>Claims under pressure</h3>
              </div>
              {claims.length > 0 && <span className="side-count">{claims.length} claims · {edges.length} links</span>}
            </div>

            {claims.length === 0 ? (
              <p className="muted">Your testable claims and their dependencies will appear here after you submit your pitch.</p>
            ) : (
              <>
                <p className="map-intro">
                  AI-mapped dependencies. Follow each arrow from prerequisite to dependent claim.
                  If a core claim fails, everything connected downstream glows red.
                </p>
                <FaultlineMap claims={claims} edges={edges} selectedClaimId={claimId} onSelect={setClaimId} />

                <div className="map-selection">
                  {selectedClaim ? (
                    <>
                      <div className="selection-top">
                        <span>SELECTED CLAIM</span>
                        <span className={`state-pill state-${selectedClaim.status}`}>{STATUS_LABELS[selectedClaim.status] || selectedClaim.status}</span>
                      </div>
                      <b className="selection-text">{selectedClaim.text}</b>
                      <div className="selection-tags">
                        <span>{selectedClaim.category}</span>
                        {selectedClaim.is_core && <span className="core-tag">CORE DEPENDENCY</span>}
                        <span>{selectedClaim.evidence_count || 0} evidence card{selectedClaim.evidence_count === 1 ? "" : "s"}</span>
                      </div>

                      {selectedClaim.at_risk && selectedClaim.risk_reason && (
                        <div className="claim-note risk">{selectedClaim.risk_reason}</div>
                      )}
                      {selectedClaim.status === "contradicted" && selectedClaim.contradiction_note && (
                        <div className="claim-note purple">Needs clarification: {selectedClaim.contradiction_note}</div>
                      )}

                      {(selectedDependencies.length > 0 || selectedDependents.length > 0) && (
                        <div className="dep-list">
                          {selectedDependencies.length > 0 && (
                            <div>
                              <span className="dep-label">DEPENDS ON</span>
                              {selectedDependencies.map(edge => (
                                <p key={`${edge.source}-${edge.target}`}>
                                  <b>{edge.source}</b> {claimsById[edge.source]?.text || ""}
                                  <i>{edge.relation}</i>
                                </p>
                              ))}
                            </div>
                          )}
                          {selectedDependents.length > 0 && (
                            <div>
                              <span className="dep-label">SUPPORTS</span>
                              {selectedDependents.map(edge => (
                                <p key={`${edge.source}-${edge.target}`}>
                                  <b>{edge.target}</b> {claimsById[edge.target]?.text || ""}
                                  <i>{edge.relation}</i>
                                </p>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      <div className="evidence-stack">
                        <div className="stack-title">
                          <span>EVIDENCE CARDS</span>
                          <b>{selectedCards.length}</b>
                        </div>
                        {selectedCards.length === 0 ? (
                          <p className="muted small">No evidence submitted for this claim yet. Use “Defend with evidence” to attach a source, sample and finding.</p>
                        ) : (
                          [...selectedCards].reverse().map(card => <EvidenceCard key={card.id} card={card} />)
                        )}
                      </div>
                    </>
                  ) : <span>Select a claim node to inspect it.</span>}
                </div>
              </>
            )}

            <div className="side-stats">
              <div className="side-stat"><span>STRONGLY BACKED</span><b>{strongCount}/{claims.length}</b></div>
              <div className="side-stat"><span>CLAIMS AT RISK</span><b className={atRiskCount ? "warn" : ""}>{atRiskCount}</b></div>
              <div className="side-stat"><span>CONTRADICTIONS FLAGGED</span><b>{game.contradictions?.length || 0}</b></div>
            </div>
            <div className="note">
              <b>Scoring principle</b>
              <p>
                Start at 20. Evidence cards earn up to 9 points (Relevant 4 · Specific 3 · Verifiable 2).
                Win at 70. A source mention is never treated as independently verified.
              </p>
            </div>
          </aside>
        </section>
      )}

      {report && (
        <div ref={reportRef}>
          <Report report={report} onNewMatch={resetForNewMatch} />
        </div>
      )}

      <footer>
        <b>COUNTERCASE</b>
        <span>Better to lose here than after launch.</span>
      </footer>
    </main>
  );
}
