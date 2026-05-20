import { useLocation, useNavigate } from "react-router-dom";
import { useEffect, useRef } from "react";
import ScoreCard from "../components/ScoreCard";

export default function ResultPage() {
  const { state } = useLocation();
  const navigate = useNavigate();
  const topRef = useRef(null);

  useEffect(() => {
    if (!state?.result) navigate("/");
    topRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  if (!state?.result) return null;

  const { result, image } = state;
  const {
    transcript,
    content_score,
    content_features,
    pronunciation,
    fluency,
    final_score,
    final_score_breakdown,
    image_description,
    semantic_similarity,
    keyword_coverage,
    entity_coverage,
    lexical_richness,
    repetition_ratio,
    processing_time_s,
    detected_language,
    submission_id,
  } = result;

  const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
  const totalPct = final_score / 16;
  const totalColor =
    totalPct >= 0.75 ? "var(--score-high)"
    : totalPct >= 0.5 ? "var(--score-mid)"
    : totalPct > 0 ? "var(--score-low)"
    : "var(--score-zero)";

  return (
    <div className="page-wrapper" ref={topRef}>
      {/* ── Header ─────────────────────────────────────────────── */}
      <header className="result-header">
        <div className="container result-header-inner">
          <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
            <span style={{ fontSize: "1.5rem" }}>🎓</span>
            <span style={{ fontWeight: 800 }}>PTE <span className="gradient-text">Score Report</span></span>
          </div>
          <button className="btn btn-ghost" onClick={() => navigate("/")} id="try-again-btn"
            style={{ fontSize: "0.85rem", padding: "0.5rem 1.2rem" }}>
            ← Try Another Image
          </button>
        </div>
      </header>

      <main className="container result-main">

        {/* ── Hero total score ──────────────────────────────────── */}
        <div className="card hero-score-card slide-up">
          <div className="hero-left">
            <div className="total-ring-wrap">
              <svg width="160" height="160" viewBox="0 0 160 160">
                <circle cx="80" cy="80" r="68" fill="none" stroke="rgba(255,255,255,0.05)" strokeWidth="10" />
                <circle
                  cx="80" cy="80" r="68"
                  fill="none"
                  stroke={totalColor}
                  strokeWidth="10"
                  strokeLinecap="round"
                  strokeDasharray={2 * Math.PI * 68}
                  strokeDashoffset={2 * Math.PI * 68 * (1 - totalPct)}
                  style={{
                    transform: "rotate(-90deg)",
                    transformOrigin: "80px 80px",
                    transition: "stroke-dashoffset 1.4s cubic-bezier(0.4,0,0.2,1)",
                    filter: `drop-shadow(0 0 12px ${totalColor})`,
                  }}
                />
              </svg>
              <div className="total-ring-inner">
                <span className="total-score-num" style={{ color: totalColor }}>{final_score}</span>
                <span className="total-score-denom">/ 16</span>
              </div>
            </div>
          </div>

          <div className="hero-right">
            <div className="badge badge-purple" style={{ marginBottom: "0.5rem" }}>Score Report</div>
            <h1 style={{ marginBottom: "0.3rem" }}>
              {getOverallLabel(totalPct)}
            </h1>
            <p style={{ marginBottom: "1rem", fontSize: "0.9rem" }}>
              {getOverallFeedback(content_score, pronunciation.pronunciation_score, fluency.fluency_score)}
            </p>

            <div className="breakdown-pill">
              <span style={{ color: "var(--text-muted)", fontSize: "0.8rem" }}>Breakdown:</span>
              <span className="breakdown-text">{final_score_breakdown}</span>
            </div>

            <div className="meta-row">
              <MetaChip icon="🌐" label={`Language: ${detected_language?.toUpperCase()}`} />
              <MetaChip icon="⏱" label={`${processing_time_s?.toFixed(1)}s processing`} />
              <MetaChip icon="🔑" label={`ID: ${submission_id?.slice(0, 8)}…`} />
            </div>
          </div>
        </div>

        {/* ── Three score cards ─────────────────────────────────── */}
        <div className="score-cards-row">
          <ScoreCard
            label="Content"
            score={content_score}
            maxScore={6}
            icon="📊"
            color="#6c63ff"
            delay={1}
            details={{
              "Semantic Similarity": semantic_similarity,
              "Keyword Coverage":    keyword_coverage,
              "Entity Coverage":     entity_coverage,
              "Lexical Richness":    lexical_richness,
              "Repetition Ratio":    repetition_ratio,
            }}
          />
          <ScoreCard
            label="Pronunciation"
            score={pronunciation.pronunciation_score}
            maxScore={5}
            icon="🗣"
            color="#06b6d4"
            delay={2}
            details={{
              "Accuracy":        pronunciation.accuracy,
              "Stress Quality":  pronunciation.stress_quality,
              "Intelligibility": pronunciation.intelligibility,
              "Provider":        pronunciation.provider,
            }}
          />
          <ScoreCard
            label="Oral Fluency"
            score={fluency.fluency_score}
            maxScore={5}
            icon="🌊"
            color="#a855f7"
            delay={3}
            details={{
              "WPM":             fluency.wpm,
              "Pauses":          fluency.pause_count,
              "Long Pauses":     fluency.long_pause_count,
              "Repetitions":     fluency.repetitions,
              "False Starts":    fluency.false_starts,
              "Speech Ratio":    fluency.speech_ratio,
            }}
          />
        </div>

        {/* ── Content features ──────────────────────────────────── */}
        <div className="two-col-grid slide-up slide-up-delay-2">

          {/* Image understanding */}
          <div className="card detail-card">
            <h3 className="detail-heading">
              <span>🖼</span> Image Understanding
            </h3>
            {image && (
              <img
                src={`${BASE_URL}${image.url}`}
                alt="test"
                className="result-thumb"
              />
            )}
            <p className="detail-caption">
              <span style={{ color: "var(--text-muted)", fontSize: "0.75rem" }}>BLIP Caption</span><br />
              {image_description}
            </p>

            <FeatureSection title="Main Features" items={content_features?.main_features} color="#6c63ff" />
            <FeatureSection title="Relationships" items={content_features?.relationships} color="#06b6d4" />
            <FeatureSection title="Details"       items={content_features?.details}       color="#a855f7" />
          </div>

          {/* Transcript */}
          <div className="card detail-card">
            <h3 className="detail-heading">
              <span>📝</span> Your Transcript
            </h3>
            <div className="transcript-box">
              {transcript || <em style={{ color: "var(--text-muted)" }}>No transcript available.</em>}
            </div>

            {/* Fluency visual */}
            <h3 className="detail-heading" style={{ marginTop: "1.25rem" }}>
              <span>📈</span> Fluency Analysis
            </h3>
            <div className="fluency-grid">
              <FluencyMetric label="Words/Min"   value={fluency.wpm}            max={200} good={[110,160]} unit="" />
              <FluencyMetric label="Pauses"      value={fluency.pause_count}    max={12}  good={[0,3]}    unit="" invert />
              <FluencyMetric label="Long Pauses" value={fluency.long_pause_count} max={6} good={[0,1]}   unit="" invert />
              <FluencyMetric label="Reps"        value={fluency.repetitions}    max={8}   good={[0,1]}    unit="" invert />
            </div>

            {/* Pronunciation bars */}
            <h3 className="detail-heading" style={{ marginTop: "1.25rem" }}>
              <span>🎙</span> Pronunciation Sub-scores
            </h3>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
              <BarMetric label="Accuracy"        val={pronunciation.accuracy} />
              <BarMetric label="Stress Quality"  val={pronunciation.stress_quality} />
              <BarMetric label="Intelligibility" val={pronunciation.intelligibility} />
            </div>
          </div>
        </div>

        {/* ── Content = 0 notice ────────────────────────────────── */}
        {content_score === 0 && (
          <div className="card zero-content-banner slide-up">
            <span style={{ fontSize: "2rem" }}>⚠️</span>
            <div>
              <h3>Content Score = 0 → Final Score = 0</h3>
              <p style={{ fontSize: "0.87rem" }}>
                The response was irrelevant, blank, or too short to assess content.
                No pronunciation or fluency scores are applied when content is zero.
              </p>
            </div>
          </div>
        )}

        {/* ── CTA ──────────────────────────────────────────────── */}
        <div style={{ display: "flex", justifyContent: "center", gap: "1rem", marginTop: "1rem", flexWrap: "wrap" }}>
          <button className="btn btn-primary" onClick={() => navigate("/")} id="try-again-btn-bottom">
            ↺ Try Another Image
          </button>
          <button className="btn btn-ghost" onClick={() => window.print()}>
            🖨 Export Report
          </button>
        </div>

      </main>

      <style>{`
        .result-header {
          background: rgba(15,20,32,0.85);
          border-bottom: 1px solid var(--glass-border);
          backdrop-filter: blur(12px);
          position: sticky; top: 0; z-index: 100;
        }
        .result-header-inner {
          display: flex;
          align-items: center;
          justify-content: space-between;
          padding: 1rem 1.5rem;
        }
        .result-main {
          padding-top: 2rem;
          padding-bottom: 4rem;
          display: flex;
          flex-direction: column;
          gap: 1.5rem;
        }

        /* Hero */
        .hero-score-card {
          padding: 2rem;
          display: flex;
          gap: 2rem;
          align-items: center;
          flex-wrap: wrap;
        }
        .hero-left { display: flex; align-items: center; justify-content: center; }
        .hero-right { flex: 1; min-width: 260px; }
        .total-ring-wrap {
          position: relative;
          width: 160px;
          height: 160px;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        .total-ring-wrap svg { position: absolute; inset: 0; }
        .total-ring-inner {
          display: flex; flex-direction: column;
          align-items: center; z-index: 1;
        }
        .total-score-num  { font-size: 3.2rem; font-weight: 900; line-height: 1; }
        .total-score-denom{ font-size: 0.95rem; color: var(--text-muted); font-weight: 500; }
        .breakdown-pill {
          display: inline-flex;
          align-items: center;
          gap: 0.5rem;
          background: rgba(255,255,255,0.04);
          border: 1px solid var(--glass-border);
          border-radius: 50px;
          padding: 0.35rem 1rem;
          margin-bottom: 0.75rem;
        }
        .breakdown-text {
          font-family: 'JetBrains Mono', monospace;
          font-size: 0.82rem;
          color: var(--text-secondary);
        }
        .meta-row { display: flex; gap: 0.5rem; flex-wrap: wrap; }

        /* Score cards row */
        .score-cards-row {
          display: flex;
          gap: 1rem;
          flex-wrap: wrap;
        }
        .score-cards-row > * { flex: 1; min-width: 200px; }

        /* Two col */
        .two-col-grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 1rem;
        }
        @media (max-width: 800px) {
          .two-col-grid { grid-template-columns: 1fr; }
          .hero-score-card { flex-direction: column; text-align: center; }
          .score-cards-row { flex-direction: column; }
        }
        .detail-card { padding: 1.5rem; display: flex; flex-direction: column; gap: 0.75rem; }
        .detail-heading {
          font-size: 0.85rem;
          font-weight: 700;
          color: var(--text-secondary);
          letter-spacing: 0.05em;
          text-transform: uppercase;
          display: flex;
          align-items: center;
          gap: 0.4rem;
          margin: 0;
        }
        .result-thumb {
          width: 100%;
          border-radius: var(--radius-sm);
          object-fit: contain;
          max-height: 200px;
          background: #000;
        }
        .detail-caption {
          font-size: 0.85rem;
          line-height: 1.6;
          color: var(--text-secondary);
        }
        .transcript-box {
          background: rgba(0,0,0,0.3);
          border: 1px solid var(--glass-border);
          border-radius: var(--radius-sm);
          padding: 1rem;
          font-size: 0.88rem;
          line-height: 1.75;
          color: var(--text-primary);
          min-height: 100px;
          max-height: 200px;
          overflow-y: auto;
          font-family: 'Inter', sans-serif;
        }
        .fluency-grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 0.6rem;
        }

        /* Zero banner */
        .zero-content-banner {
          padding: 1.25rem 1.5rem;
          display: flex;
          align-items: center;
          gap: 1rem;
          background: rgba(239,68,68,0.07);
          border-color: rgba(239,68,68,0.2);
        }

        /* Print */
        @media print {
          .result-header, button { display: none !important; }
          .card { break-inside: avoid; }
        }
      `}</style>
    </div>
  );
}

// ── Sub-components ────────────────────────────────────────────────────────────

function MetaChip({ icon, label }) {
  return (
    <div style={{
      display: "inline-flex", alignItems: "center", gap: "0.3rem",
      fontSize: "0.75rem", color: "var(--text-muted)",
      background: "rgba(255,255,255,0.04)",
      border: "1px solid var(--glass-border)",
      borderRadius: "50px", padding: "0.2rem 0.6rem",
    }}>
      {icon} {label}
    </div>
  );
}

function FeatureSection({ title, items, color }) {
  if (!items?.length) return null;
  return (
    <div>
      <p style={{ fontSize: "0.72rem", fontWeight: 700, color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "0.3rem" }}>
        {title}
      </p>
      <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem" }}>
        {items.map((item, i) => (
          <span key={i} style={{
            fontSize: "0.75rem",
            background: `${color}1a`,
            border: `1px solid ${color}40`,
            color: color,
            borderRadius: "50px",
            padding: "0.15rem 0.6rem",
          }}>
            {item}
          </span>
        ))}
      </div>
    </div>
  );
}

function BarMetric({ label, val }) {
  const pct = Math.min(val * 100, 100);
  const color = pct >= 80 ? "var(--score-high)" : pct >= 50 ? "var(--score-mid)" : "var(--score-low)";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", fontSize: "0.8rem" }}>
      <span style={{ minWidth: "110px", color: "var(--text-secondary)" }}>{label}</span>
      <div className="progress-bar-track" style={{ flex: 1 }}>
        <div className="progress-bar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span style={{ minWidth: "36px", textAlign: "right", fontFamily: "JetBrains Mono, monospace", color: "var(--text-muted)" }}>
        {(val * 100).toFixed(0)}%
      </span>
    </div>
  );
}

function FluencyMetric({ label, value, max, good, unit, invert = false }) {
  const pct = Math.min((value / max) * 100, 100);
  const inRange = value >= good[0] && value <= good[1];
  const color = invert
    ? (value <= good[1] ? "var(--score-high)" : value <= good[1] * 2 ? "var(--score-mid)" : "var(--score-low)")
    : (inRange ? "var(--score-high)" : "var(--score-mid)");

  return (
    <div style={{
      background: "rgba(0,0,0,0.25)",
      borderRadius: "var(--radius-sm)",
      padding: "0.75rem",
      display: "flex",
      flexDirection: "column",
      gap: "0.35rem",
    }}>
      <span style={{ fontSize: "0.72rem", color: "var(--text-muted)", textTransform: "uppercase", letterSpacing: "0.05em" }}>{label}</span>
      <span style={{ fontSize: "1.5rem", fontWeight: 800, color, lineHeight: 1 }}>
        {typeof value === "number" ? (Number.isInteger(value) ? value : value.toFixed(1)) : value}{unit}
      </span>
      <div className="progress-bar-track">
        <div className="progress-bar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  );
}

// ── Feedback helpers ──────────────────────────────────────────────────────────

function getOverallLabel(pct) {
  if (pct >= 0.88) return "Outstanding Performance";
  if (pct >= 0.75) return "Strong Performance";
  if (pct >= 0.58) return "Good Performance";
  if (pct >= 0.40) return "Developing Skills";
  if (pct > 0)     return "Needs Improvement";
  return "Not Scored";
}

function getOverallFeedback(c, p, f) {
  const tips = [];
  if (c <= 2) tips.push("focus on covering more image features and relationships");
  if (p <= 2) tips.push("work on pronunciation clarity and stress patterns");
  if (f <= 2) tips.push("reduce pauses and speak at a more consistent pace");
  if (tips.length === 0) return "Excellent work! Keep practising to maintain this level.";
  return `To improve: ${tips.join("; ")}.`;
}
