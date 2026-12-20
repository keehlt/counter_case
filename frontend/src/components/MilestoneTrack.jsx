export const DEFAULT_MILESTONES = [
  { key: "fragile", label: "Fragile idea", range: "20–49", min: 20, max: 49, summary: "Core assumptions are still untested." },
  { key: "improving", label: "Improving case", range: "50–69", min: 50, max: 69, summary: "Some claims are gaining real support." },
  { key: "defendable", label: "Defendable", range: "70–84", min: 70, max: 84, summary: "The case clears the win threshold." },
  { key: "investor", label: "Investor-ready evidence", range: "85–100", min: 85, max: 100, summary: "The strongest claims are backed by checkable evidence." },
];

export default function MilestoneTrack({ score = 20, milestone, milestones, compact = false }) {
  const list = milestones?.length ? milestones : DEFAULT_MILESTONES;
  const current = milestone || [...list].reverse().find(item => score >= item.min) || list[0];
  const pct = Math.min(100, Math.max(0, Number(score) || 0));
  return (
    <div className={`milestone-track tier-${current.key} ${compact ? "compact" : ""}`}>
      <div className="meter" aria-hidden="true">
        <div className="meter-track">
          <div className="meter-fill" style={{ width: `${pct}%` }} />
          {list.slice(1).map(item => (
            <span className="meter-tick" style={{ left: `${item.min}%` }} key={item.key} />
          ))}
        </div>
        <div className="meter-labels">
          <span className="meter-start">20 start</span>
          {list.slice(1).map(item => (
            <span key={item.key} style={{ left: `${item.min}%` }}>{item.min}{item.key === "defendable" ? " win" : ""}</span>
          ))}
        </div>
      </div>
      <div className="milestone-grid">
        {list.map(item => {
          const state = item.key === current.key ? "current" : score > item.max ? "passed" : "upcoming";
          return (
            <div className={`milestone-cell ${state}`} key={item.key}>
              <span className="milestone-range">{item.range}</span>
              <b>{item.label}</b>
              {!compact && <p>{item.summary}</p>}
            </div>
          );
        })}
      </div>
    </div>
  );
}
