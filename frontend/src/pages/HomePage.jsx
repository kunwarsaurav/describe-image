import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { fetchImages, submitScore } from "../api/client";
import AudioRecorder from "../components/AudioRecorder";
import ImageDisplay from "../components/ImageDisplay";
import LoadingSpinner from "../components/LoadingSpinner";

const PREP_TIME = 25; // seconds — PTE standard

export default function HomePage() {
  const navigate = useNavigate();

  const [images, setImages] = useState([]);
  const [selectedImage, setSelectedImage] = useState(null);
  const [audioBlob, setAudioBlob] = useState(null);
  const [phase, setPhase] = useState("select"); // select | prep | record | submit
  const [prepSeconds, setPrepSeconds] = useState(PREP_TIME);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [uploadPct, setUploadPct] = useState(0);
  const [imgLoadError, setImgLoadError] = useState(false);

  const prepTimerRef = useRef(null);

  // ── Load images ──────────────────────────────────────────────
  useEffect(() => {
    fetchImages()
      .then((imgs) => {
        setImages(imgs);
        if (imgs.length > 0) setSelectedImage(imgs[0]);
      })
      .catch(() => setError("Could not load images. Is the backend running?"));
  }, []);

  // ── Prep countdown ───────────────────────────────────────────
  useEffect(() => {
    if (phase !== "prep") return;
    setPrepSeconds(PREP_TIME);
    prepTimerRef.current = setInterval(() => {
      setPrepSeconds((s) => {
        if (s <= 1) {
          clearInterval(prepTimerRef.current);
          setPhase("record");
          return 0;
        }
        return s - 1;
      });
    }, 1000);
    return () => clearInterval(prepTimerRef.current);
  }, [phase]);

  // ── Handlers ─────────────────────────────────────────────────
  const handleStartPrep = () => {
    if (!selectedImage) return;
    setAudioBlob(null);
    setPhase("prep");
  };

  const handleRecordingComplete = (blob) => {
    setAudioBlob(blob);
  };

  const handleSubmit = async () => {
    if (!audioBlob || !selectedImage) return;
    setError("");
    setLoading(true);
    setUploadPct(0);

    try {
      const result = await submitScore(
        audioBlob,
        selectedImage.image_id,
        setUploadPct
      );
      navigate("/result", { state: { result, image: selectedImage } });
    } catch (err) {
      const msg =
        err?.response?.data?.detail ||
        err?.message ||
        "Scoring failed. Please try again.";
      setError(msg);
      setLoading(false);
    }
  };

  const handleReset = () => {
    clearInterval(prepTimerRef.current);
    setPhase("select");
    setAudioBlob(null);
    setError("");
    setPrepSeconds(PREP_TIME);
  };

  // ── Derived ───────────────────────────────────────────────────
  const prepPct = ((PREP_TIME - prepSeconds) / PREP_TIME) * 100;
  const canSubmit = audioBlob !== null;

  return (
    <div className="page-wrapper">
      {loading && (
        <LoadingSpinner
          message="Scoring your response…"
          subMessage="This may take 30–60 seconds on first run."
        />
      )}

      {/* ── Header ────────────────────────────────────────────── */}
      <header className="home-header">
        <div className="container" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "1.25rem 1.5rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
            <div className="logo-icon">🎓</div>
            <div>
              <h2 style={{ fontSize: "1.1rem", fontWeight: 800, margin: 0 }}>
                PTE <span className="gradient-text">Describe Image</span>
              </h2>
              <p style={{ fontSize: "0.72rem", color: "var(--text-muted)", margin: 0 }}>
                Automated Speaking Assessment
              </p>
            </div>
          </div>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <span className="badge badge-purple">Content 0–6</span>
            <span className="badge badge-cyan">Total 0–16</span>
          </div>
        </div>
      </header>

      <main className="container home-main">

        {/* ── Instructions banner ──────────────────────────────── */}
        {phase === "select" && (
          <div className="card instructions-banner slide-up">
            <div className="instructions-grid">
              {INSTRUCTION_STEPS.map((step, i) => (
                <div key={i} className="instr-step">
                  <span className="instr-num">{i + 1}</span>
                  <span className="instr-text">{step}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ── Prep countdown ──────────────────────────────────── */}
        {phase === "prep" && (
          <div className="card prep-banner slide-up">
            <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
              <div className="prep-timer">
                <span className="prep-num">{prepSeconds}</span>
                <span className="prep-unit">sec</span>
              </div>
              <div>
                <h3 style={{ margin: 0 }}>Preparation Time</h3>
                <p style={{ margin: "0.2rem 0 0.6rem", fontSize: "0.85rem" }}>
                  Study the image carefully. Recording starts automatically.
                </p>
                <div className="progress-bar-track" style={{ width: "100%", minWidth: 200 }}>
                  <div
                    className="progress-bar-fill"
                    style={{ width: `${prepPct}%`, background: "linear-gradient(90deg,#06b6d4,#6c63ff)" }}
                  />
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ── Image gallery selector (only when selecting) ─────── */}
        {phase === "select" && images.length > 1 && (
          <div className="gallery-row">
            {images.map((img) => (
              <button
                key={img.image_id}
                className={`gallery-thumb card ${selectedImage?.image_id === img.image_id ? "gallery-selected" : ""}`}
                onClick={() => setSelectedImage(img)}
                id={`select-${img.image_id}`}
              >
                <img
                  src={`${import.meta.env.VITE_API_URL || "http://localhost:8000"}${img.url}`}
                  alt={img.filename}
                  onError={(e) => (e.target.style.display = "none")}
                />
                <span>{img.image_id}</span>
              </button>
            ))}
          </div>
        )}

        {/* ── Main layout ─────────────────────────────────────── */}
        <div className="home-layout">
          {/* Left — image */}
          <div className="home-image-col">
            <ImageDisplay
              image={selectedImage}
              isSelected={phase !== "select"}
            />

            {/* No images placeholder */}
            {images.length === 0 && !error && (
              <div className="card" style={{ padding: "1.5rem", marginTop: "1rem", textAlign: "center" }}>
                <p style={{ color: "var(--text-muted)", fontSize: "0.85rem" }}>
                  No images found. Add images to <code>backend/data/images/</code>
                </p>
              </div>
            )}
          </div>

          {/* Right — controls */}
          <div className="home-controls-col">
            <div className="card control-card">
              <h3 style={{ marginBottom: "0.25rem" }}>
                {phase === "select" ? "Ready to start?" : phase === "prep" ? "Get ready…" : "Record your response"}
              </h3>
              <p style={{ fontSize: "0.85rem", marginBottom: "1.25rem" }}>
                {phase === "select"
                  ? "Select an image and press Start to begin the 25-second preparation."
                  : phase === "prep"
                  ? "Recording will begin automatically when the countdown reaches zero."
                  : "Describe the image clearly and completely. Be specific about trends, values, and relationships."}
              </p>

              {/* Recorder (only in record phase) */}
              {(phase === "record" || phase === "submit") && (
                <AudioRecorder
                  onRecordingComplete={handleRecordingComplete}
                  disabled={loading}
                />
              )}

              {/* Action buttons */}
              <div className="action-row">
                {phase === "select" && (
                  <button
                    className="btn btn-primary"
                    onClick={handleStartPrep}
                    disabled={!selectedImage || images.length === 0}
                    id="start-prep-btn"
                    style={{ width: "100%", justifyContent: "center" }}
                  >
                    ▶ Start Preparation
                  </button>
                )}

                {phase === "prep" && (
                  <button className="btn btn-ghost" onClick={handleReset} style={{ width: "100%" }}>
                    ✕ Cancel
                  </button>
                )}

                {phase === "record" && (
                  <>
                    {canSubmit && (
                      <button
                        className="btn btn-primary"
                        onClick={handleSubmit}
                        disabled={loading}
                        id="submit-btn"
                        style={{ flex: 1 }}
                      >
                        Submit for Scoring →
                      </button>
                    )}
                    <button
                      className="btn btn-ghost"
                      onClick={handleReset}
                      style={{ flex: canSubmit ? "0 0 auto" : 1 }}
                    >
                      ↺ Reset
                    </button>
                  </>
                )}
              </div>

              {/* Upload progress */}
              {loading && uploadPct > 0 && uploadPct < 100 && (
                <div style={{ marginTop: "0.75rem" }}>
                  <div className="progress-bar-track">
                    <div className="progress-bar-fill" style={{ width: `${uploadPct}%`, background: "var(--gradient-brand)" }} />
                  </div>
                  <p style={{ fontSize: "0.75rem", marginTop: "0.3rem", color: "var(--text-muted)" }}>
                    Uploading… {uploadPct}%
                  </p>
                </div>
              )}

              {error && (
                <div className="error-banner">
                  ⚠ {error}
                </div>
              )}
            </div>

            {/* Scoring rubric quick reference */}
            <div className="card rubric-card">
              <h3 style={{ marginBottom: "0.75rem", fontSize: "0.9rem" }}>Scoring Breakdown</h3>
              {RUBRIC_ROWS.map((r) => (
                <div key={r.label} className="rubric-row">
                  <span className="rubric-label">{r.label}</span>
                  <div className="rubric-bar-wrap">
                    <div className="rubric-bar" style={{ width: `${(r.max / 16) * 100}%`, background: r.color }} />
                  </div>
                  <span className="rubric-range">0–{r.max}</span>
                </div>
              ))}
              <div className="rubric-total">
                <span>Total Score</span>
                <span style={{ color: "#a5b4fc", fontWeight: 700 }}>0 – 16</span>
              </div>
            </div>
          </div>
        </div>
      </main>

      <style>{`
        .home-header {
          background: rgba(15,20,32,0.8);
          border-bottom: 1px solid var(--glass-border);
          backdrop-filter: blur(12px);
          position: sticky;
          top: 0;
          z-index: 100;
        }
        .logo-icon { font-size: 1.8rem; }
        .home-main {
          padding-top: 2rem;
          padding-bottom: 3rem;
          display: flex;
          flex-direction: column;
          gap: 1.25rem;
        }
        .instructions-banner {
          padding: 1rem 1.5rem;
        }
        .instructions-grid {
          display: flex;
          gap: 1.5rem;
          flex-wrap: wrap;
        }
        .instr-step {
          display: flex;
          align-items: center;
          gap: 0.5rem;
          font-size: 0.82rem;
          color: var(--text-secondary);
        }
        .instr-num {
          width: 22px;
          height: 22px;
          border-radius: 50%;
          background: var(--gradient-brand);
          color: #fff;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 0.7rem;
          font-weight: 700;
          flex-shrink: 0;
        }
        .prep-banner {
          padding: 1.25rem 1.5rem;
          border-color: rgba(6,182,212,0.3);
          background: rgba(6,182,212,0.05);
        }
        .prep-timer {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          background: rgba(6,182,212,0.12);
          border-radius: var(--radius-md);
          padding: 0.5rem 1.25rem;
          min-width: 72px;
          border: 1px solid rgba(6,182,212,0.25);
        }
        .prep-num { font-size: 2.2rem; font-weight: 800; color: #67e8f9; line-height: 1; }
        .prep-unit { font-size: 0.7rem; color: var(--text-muted); }
        .gallery-row {
          display: flex;
          gap: 0.75rem;
          overflow-x: auto;
          padding-bottom: 0.25rem;
        }
        .gallery-thumb {
          background: var(--bg-card);
          border: 1px solid var(--glass-border);
          border-radius: var(--radius-md);
          padding: 0.5rem;
          cursor: pointer;
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 0.3rem;
          min-width: 100px;
          font-size: 0.72rem;
          color: var(--text-muted);
          transition: all var(--transition);
        }
        .gallery-thumb img { width: 80px; height: 60px; object-fit: cover; border-radius: 6px; }
        .gallery-thumb:hover { border-color: var(--accent-1); background: var(--bg-card-hover); }
        .gallery-selected { border-color: var(--accent-1) !important; background: rgba(108,99,255,0.08) !important; color: #a5b4fc !important; }
        .home-layout {
          display: grid;
          grid-template-columns: 1fr 380px;
          gap: 1.25rem;
          align-items: start;
        }
        @media (max-width: 900px) {
          .home-layout { grid-template-columns: 1fr; }
        }
        .home-image-col { display: flex; flex-direction: column; gap: 1rem; }
        .home-controls-col { display: flex; flex-direction: column; gap: 1rem; }
        .control-card { padding: 1.5rem; display: flex; flex-direction: column; gap: 0; }
        .action-row {
          display: flex;
          gap: 0.75rem;
          margin-top: 1.25rem;
          flex-wrap: wrap;
        }
        .error-banner {
          margin-top: 0.75rem;
          padding: 0.75rem 1rem;
          background: rgba(239,68,68,0.1);
          border: 1px solid rgba(239,68,68,0.25);
          border-radius: var(--radius-sm);
          font-size: 0.83rem;
          color: #f87171;
        }
        .rubric-card {
          padding: 1.25rem 1.5rem;
          display: flex;
          flex-direction: column;
          gap: 0.4rem;
        }
        .rubric-row {
          display: flex;
          align-items: center;
          gap: 0.75rem;
          font-size: 0.8rem;
        }
        .rubric-label { min-width: 100px; color: var(--text-secondary); }
        .rubric-bar-wrap { flex: 1; height: 6px; background: rgba(255,255,255,0.06); border-radius: 50px; overflow: hidden; }
        .rubric-bar { height: 100%; border-radius: 50px; }
        .rubric-range { min-width: 32px; text-align: right; color: var(--text-muted); font-family: 'JetBrains Mono', monospace; }
        .rubric-total {
          display: flex;
          justify-content: space-between;
          font-size: 0.82rem;
          font-weight: 600;
          border-top: 1px solid var(--glass-border);
          padding-top: 0.5rem;
          margin-top: 0.25rem;
          color: var(--text-secondary);
        }
      `}</style>
    </div>
  );
}

const INSTRUCTION_STEPS = [
  "Select an image from the gallery",
  "Press Start — you get 25s to study the image",
  "Recording begins automatically",
  "Describe the image clearly (trends, labels, relationships)",
  "Press Stop then Submit for scoring",
];

const RUBRIC_ROWS = [
  { label: "Content",       max: 6,  color: "linear-gradient(90deg,#6c63ff,#a855f7)" },
  { label: "Pronunciation", max: 5,  color: "linear-gradient(90deg,#06b6d4,#6c63ff)" },
  { label: "Oral Fluency",  max: 5,  color: "linear-gradient(90deg,#a855f7,#ec4899)" },
];
