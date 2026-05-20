/**
 * ScoreCard — animated circular ring + label for a scoring dimension.
 *
 * Props:
 *   label       string   e.g. "Content"
 *   score       number   actual score (e.g. 5)
 *   maxScore    number   max possible (e.g. 6)
 *   color       string   CSS color for ring
 *   icon        string   emoji icon
 *   delay       number   animation delay index (0-3)
 *   details     object   optional key-value pairs shown below ring
 */
export default function ScoreCard({ label, score, maxScore, color, icon, delay = 0, details = {} }) {
  const pct = maxScore > 0 ? score / maxScore : 0;
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - pct);

  const bandColor =
    pct >= 0.8 ? "var(--score-high)"
    : pct >= 0.5 ? "var(--score-mid)"
    : pct > 0 ? "var(--score-low)"
    : "var(--score-zero)";

  const ringColor = color || bandColor;

  return (
    <div
      className={`card score-card slide-up slide-up-delay-${delay}`}
      style={{ "--ring-color": ringColor }}
    >
      {/* Header */}
      <div className="sc-header">
        <span className="sc-icon">{icon}</span>
        <span className="sc-label">{label}</span>
      </div>

      {/* Ring */}
      <div className="sc-ring-wrapper">
        <svg width="110" height="110" viewBox="0 0 110 110">
          {/* Track */}
          <circle
            cx="55" cy="55" r={radius}
            fill="none"
            stroke="rgba(255,255,255,0.06)"
            strokeWidth="8"
          />
          {/* Fill */}
          <circle
            cx="55" cy="55" r={radius}
            fill="none"
            stroke={ringColor}
            strokeWidth="8"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            style={{
              transform: "rotate(-90deg)",
              transformOrigin: "55px 55px",
              transition: "stroke-dashoffset 1s cubic-bezier(0.4,0,0.2,1)",
              filter: `drop-shadow(0 0 6px ${ringColor}80)`,
            }}
          />
        </svg>
        {/* Label inside ring */}
        <div className="sc-ring-label">
          <span className="sc-score-num">{score}</span>
          <span className="sc-score-denom">/ {maxScore}</span>
        </div>
      </div>

      {/* Band label */}
      <div className="sc-band" style={{ color: bandColor }}>
        {getBandLabel(pct)}
      </div>

      {/* Detail rows */}
      {Object.keys(details).length > 0 && (
        <div className="sc-details">
          {Object.entries(details).map(([key, val]) => (
            <div key={key} className="sc-detail-row">
              <span className="sc-detail-key">{key}</span>
              <span className="sc-detail-val">
                {typeof val === "number" ? formatVal(val) : val}
              </span>
            </div>
          ))}
        </div>
      )}

      <style>{`
        .score-card {
          padding: 1.5rem 1.25rem;
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 0.6rem;
          text-align: center;
          min-width: 200px;
          flex: 1;
        }
        .sc-header {
          display: flex;
          align-items: center;
          gap: 0.4rem;
        }
        .sc-icon  { font-size: 1.2rem; }
        .sc-label { font-size: 0.85rem; font-weight: 600; color: var(--text-secondary); letter-spacing: 0.05em; text-transform: uppercase; }
        .sc-ring-wrapper {
          position: relative;
          width: 110px;
          height: 110px;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        .sc-ring-wrapper svg {
          position: absolute;
          inset: 0;
        }
        .sc-ring-label {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          z-index: 1;
        }
        .sc-score-num   { font-size: 2rem; font-weight: 800; color: var(--text-primary); line-height: 1; }
        .sc-score-denom { font-size: 0.75rem; color: var(--text-muted); font-weight: 500; }
        .sc-band {
          font-size: 0.75rem;
          font-weight: 700;
          letter-spacing: 0.06em;
          text-transform: uppercase;
        }
        .sc-details {
          width: 100%;
          margin-top: 0.5rem;
          border-top: 1px solid var(--glass-border);
          padding-top: 0.75rem;
          display: flex;
          flex-direction: column;
          gap: 0.35rem;
        }
        .sc-detail-row {
          display: flex;
          justify-content: space-between;
          font-size: 0.78rem;
        }
        .sc-detail-key { color: var(--text-muted); }
        .sc-detail-val { color: var(--text-secondary); font-weight: 500; font-family: 'JetBrains Mono', monospace; }
      `}</style>
    </div>
  );
}

function getBandLabel(pct) {
  if (pct >= 0.9) return "Excellent";
  if (pct >= 0.75) return "Proficient";
  if (pct >= 0.58) return "Good";
  if (pct >= 0.40) return "Developing";
  if (pct > 0)     return "Beginning";
  return "Not Scored";
}

function formatVal(v) {
  if (Number.isInteger(v)) return String(v);
  return v.toFixed(2);
}
