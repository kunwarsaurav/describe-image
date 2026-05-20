/**
 * LoadingSpinner — shown while the backend is processing.
 */
export default function LoadingSpinner({ message = "Processing…", subMessage = "" }) {
  return (
    <div className="loading-overlay">
      <div className="loading-box card">
        {/* Animated rings */}
        <div className="loading-rings">
          <div className="ring ring-1" />
          <div className="ring ring-2" />
          <div className="ring ring-3" />
          <span className="loading-emoji">🧠</span>
        </div>

        <h3 style={{ marginTop: "1.25rem", fontWeight: 700 }}>{message}</h3>
        {subMessage && (
          <p style={{ marginTop: "0.4rem", fontSize: "0.85rem", color: "var(--text-muted)" }}>
            {subMessage}
          </p>
        )}

        {/* Animated steps */}
        <div className="loading-steps">
          {STEPS.map((step, i) => (
            <StepRow key={step} label={step} delay={i * 0.9} />
          ))}
        </div>
      </div>

      <style>{`
        .loading-overlay {
          position: fixed;
          inset: 0;
          background: rgba(10,13,20,0.85);
          backdrop-filter: blur(8px);
          display: flex;
          align-items: center;
          justify-content: center;
          z-index: 9999;
        }
        .loading-box {
          padding: 2.5rem 2rem;
          max-width: 380px;
          width: 90%;
          text-align: center;
          display: flex;
          flex-direction: column;
          align-items: center;
        }
        .loading-rings {
          position: relative;
          width: 80px;
          height: 80px;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        .ring {
          position: absolute;
          border-radius: 50%;
          border: 2.5px solid transparent;
          animation: spin 1.4s linear infinite;
        }
        .ring-1 {
          width: 80px; height: 80px;
          border-top-color: #6c63ff;
          animation-duration: 1.2s;
        }
        .ring-2 {
          width: 60px; height: 60px;
          border-top-color: #a855f7;
          animation-duration: 1.7s;
          animation-direction: reverse;
        }
        .ring-3 {
          width: 40px; height: 40px;
          border-top-color: #06b6d4;
          animation-duration: 2.1s;
        }
        .loading-emoji {
          font-size: 1.3rem;
          z-index: 1;
          animation: pulse 2s ease-in-out infinite;
        }
        .loading-steps {
          margin-top: 1.5rem;
          width: 100%;
          display: flex;
          flex-direction: column;
          gap: 0.5rem;
          text-align: left;
        }
        @keyframes fadeInStep {
          from { opacity: 0; transform: translateX(-8px); }
          to   { opacity: 1; transform: translateX(0); }
        }
      `}</style>
    </div>
  );
}

const STEPS = [
  "Transcribing speech…",
  "Analysing image…",
  "Scoring content…",
  "Scoring pronunciation…",
  "Scoring fluency…",
];

function StepRow({ label, delay }) {
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: "0.6rem",
        opacity: 0,
        animation: `fadeInStep 0.4s ease forwards`,
        animationDelay: `${delay}s`,
        fontSize: "0.82rem",
        color: "var(--text-secondary)",
      }}
    >
      <span style={{ color: "#6c63ff" }}>▸</span>
      {label}
    </div>
  );
}
