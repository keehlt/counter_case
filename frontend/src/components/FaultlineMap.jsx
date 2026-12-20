import { useMemo } from "react";

const VIEW_W = 600;
const NODE_W = 448;
const NODE_H = 92;
const ROW_GAP = 54;
const TOP = 14;
const BOTTOM = 14;
const LANE_X = [34, 118];

const STATUS_META = {
  unproven: { label: "Unproven", short: "UNPROVEN" },
  partial: { label: "Partially supported", short: "PARTIAL" },
  strong: { label: "Strongly supported", short: "STRONG" },
  contradicted: { label: "Contradicted / needs clarification", short: "CONTRADICTED" },
};

function shortText(value, max = 108) {
  const text = String(value || "");
  return text.length > max ? `${text.slice(0, max).trim()}…` : text;
}

function buildLayout(claims, edges) {
  if (!claims.length) return { nodes: [], links: [], height: 0 };
  const ids = new Set(claims.map(claim => claim.id));
  const validEdges = (edges || []).filter(edge => ids.has(edge.source) && ids.has(edge.target) && edge.source !== edge.target);
  const outgoing = new Map(claims.map(claim => [claim.id, []]));
  const indegree = new Map(claims.map(claim => [claim.id, 0]));
  validEdges.forEach(edge => {
    outgoing.get(edge.source).push(edge.target);
    indegree.set(edge.target, indegree.get(edge.target) + 1);
  });

  const layer = new Map(claims.map(claim => [claim.id, 0]));
  const queue = claims.filter(claim => indegree.get(claim.id) === 0).map(claim => claim.id);
  const processed = new Set();
  while (queue.length) {
    const id = queue.shift();
    processed.add(id);
    outgoing.get(id).forEach(target => {
      layer.set(target, Math.max(layer.get(target), layer.get(id) + 1));
      indegree.set(target, indegree.get(target) - 1);
      if (indegree.get(target) === 0) queue.push(target);
    });
  }
  // Defensive fallback if a malformed cycle ever reaches the client.
  claims.forEach((claim, index) => {
    if (!processed.has(claim.id)) layer.set(claim.id, index);
  });
  if (!validEdges.length && claims.length > 1) {
    claims.forEach((claim, index) => layer.set(claim.id, index));
  }

  // Nodes in the same dependency layer are stacked in separate rows rather than overlapped.
  const maxLayer = Math.max(...claims.map(claim => layer.get(claim.id)));
  const orderedRows = [];
  for (let current = 0; current <= maxLayer; current += 1) {
    claims
      .filter(claim => layer.get(claim.id) === current)
      .forEach(claim => orderedRows.push(claim));
  }
  const rowById = new Map(orderedRows.map((claim, index) => [claim.id, index]));
  const rows = orderedRows.length;
  const nodes = claims.map((claim, index) => {
    const row = rowById.get(claim.id);
    return {
      ...claim,
      index,
      row,
      x: LANE_X[row % 2],
      y: TOP + row * (NODE_H + ROW_GAP),
    };
  });
  const byId = new Map(nodes.map(node => [node.id, node]));
  const links = validEdges.map((edge, index) => {
    const source = byId.get(edge.source);
    const target = byId.get(edge.target);
    const sx = source.x + NODE_W / 2;
    const sy = source.y + NODE_H;
    const tx = target.x + NODE_W / 2;
    const ty = target.y - 3;
    const midY = (sy + ty) / 2;
    // Long edges span stacked nodes; place their label near the source so it is never hidden.
    const labelT = target.row - source.row > 1 ? 0.2 : 0.5;
    const smooth = 3 * labelT * labelT - 2 * labelT * labelT * labelT;
    return {
      ...edge,
      index,
      path: `M ${sx} ${sy} C ${sx} ${midY}, ${tx} ${midY}, ${tx} ${ty}`,
      labelX: sx + (tx - sx) * smooth,
      labelY: sy + (ty - sy) * smooth + 3,
      risk: Boolean(source.failed || source.status === "contradicted" || source.at_risk),
    };
  });
  const height = TOP * 2 + rows * NODE_H + (rows - 1) * ROW_GAP;
  return { nodes, links, height };
}

export default function FaultlineMap({ claims = [], edges = [], selectedClaimId, onSelect }) {
  const layout = useMemo(() => buildLayout(claims, edges), [claims, edges]);
  if (!claims.length) return null;

  return (
    <div className="faultline-wrap">
      <div
        className="faultline-canvas"
        style={{ height: `${layout.height}px` }}
        role="group"
        aria-label="Faultline dependency map of claims extracted from your pitch"
      >
        <svg
          className="faultline-lines"
          viewBox={`0 0 ${VIEW_W} ${layout.height}`}
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <defs>
            <marker id="arrow-normal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
              <path d="M 0 1 L 9 5 L 0 9 z" fill="#6FC3BC" />
            </marker>
            <marker id="arrow-risk" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
              <path d="M 0 1 L 9 5 L 0 9 z" fill="#F07A7A" />
            </marker>
            <filter id="risk-glow" x="-30%" y="-60%" width="160%" height="220%">
              <feGaussianBlur stdDeviation="3.2" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>
          {layout.links.map(link => (
            <g key={`${link.source}-${link.target}-${link.index}`} className={link.risk ? "fault-edge risk" : "fault-edge"}>
              <path
                d={link.path}
                fill="none"
                stroke={link.risk ? "#F07A7A" : "#6FC3BC"}
                strokeWidth={link.risk ? "2.6" : "1.8"}
                strokeLinecap="round"
                opacity={link.risk ? "0.95" : "0.62"}
                markerEnd={`url(#${link.risk ? "arrow-risk" : "arrow-normal"})`}
                filter={link.risk ? "url(#risk-glow)" : undefined}
              />
              <g transform={`translate(${link.labelX}, ${link.labelY})`}>
                <rect x="-27" y="-7.5" width="54" height="14" rx="7" className={link.risk ? "edge-label-bg risk" : "edge-label-bg"} />
                <text textAnchor="middle" y="2.7" className={link.risk ? "edge-label risk" : "edge-label"}>
                  {(link.relation || "supports").toUpperCase()}
                </text>
              </g>
            </g>
          ))}
        </svg>

        {layout.nodes.map(node => {
          const selected = selectedClaimId === node.id;
          const meta = STATUS_META[node.status] || STATUS_META.unproven;
          const atRisk = Boolean(node.at_risk);
          return (
            <button
              type="button"
              key={node.id}
              className={`faultline-node status-${node.status} ${atRisk ? "at-risk" : ""} ${selected ? "selected" : ""}`}
              style={{
                left: `${(node.x / VIEW_W) * 100}%`,
                top: `${node.y}px`,
                width: `${(NODE_W / VIEW_W) * 100}%`,
                height: `${NODE_H}px`,
              }}
              onClick={() => onSelect(node.id)}
              aria-pressed={selected}
              aria-label={`${node.text}. Status: ${meta.label}${atRisk ? ". At risk from a failed dependency" : ""}`}
              title={atRisk ? node.risk_reason : node.text}
            >
              <span className="node-meta">
                <b>
                  {String(node.index + 1).padStart(2, "0")} · {node.category || "general"}
                  {node.is_core && <em className="core-chip">CORE</em>}
                </b>
                <i>{meta.short}</i>
              </span>
              <span className="node-text">{shortText(node.text)}</span>
              <span className="node-foot">
                <span>{node.evidence_count || 0} evidence card{node.evidence_count === 1 ? "" : "s"}</span>
                {atRisk && <span className="risk-tag">AT RISK</span>}
              </span>
            </button>
          );
        })}
      </div>

      <div className="faultline-legend">
        <span><i className="legend-dot unproven-dot" /> Unproven</span>
        <span><i className="legend-dot partial-dot" /> Partially supported</span>
        <span><i className="legend-dot strong-dot" /> Strongly supported</span>
        <span><i className="legend-dot contradicted-dot" /> Contradicted</span>
        <span className="legend-risk"><i className="legend-risk-swatch" /> Glow = at risk</span>
        <span className="legend-note">Arrow A → B means “B depends on A”. If A fails, everything downstream glows red.</span>
      </div>
    </div>
  );
}
