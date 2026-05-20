/**
 * ImageDisplay — shows the selected test image in a styled frame.
 * Clicking selects if multiple images exist.
 */
export default function ImageDisplay({ image, onClick, isSelected }) {
  if (!image) {
    return (
      <div className="img-placeholder card">
        <span style={{ fontSize: "3rem" }}>🖼</span>
        <p style={{ marginTop: "0.5rem", color: "var(--text-muted)" }}>No image selected</p>
      </div>
    );
  }

  const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

  return (
    <div
      className={`img-frame card ${isSelected ? "img-selected" : ""} ${onClick ? "img-clickable" : ""}`}
      onClick={onClick}
      role={onClick ? "button" : undefined}
      tabIndex={onClick ? 0 : undefined}
    >
      <img
        src={`${BASE_URL}${image.url}`}
        alt={`Test image: ${image.filename}`}
        className="img-display"
        draggable={false}
      />
      <div className="img-meta">
        <span className="badge badge-purple">{image.image_type.replace("_", " ")}</span>
        <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{image.filename}</span>
      </div>
      {isSelected && <div className="img-selected-badge">✓ Selected</div>}

      <style>{`
        .img-placeholder {
          aspect-ratio: 4/3;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          min-height: 200px;
        }
        .img-frame {
          overflow: hidden;
          position: relative;
          padding: 0;
        }
        .img-clickable { cursor: pointer; }
        .img-selected  { border-color: var(--accent-1) !important; box-shadow: 0 0 0 2px var(--accent-1), var(--glass-shadow); }
        .img-display {
          width: 100%;
          display: block;
          object-fit: contain;
          max-height: 420px;
          background: #000;
        }
        .img-meta {
          display: flex;
          align-items: center;
          justify-content: space-between;
          padding: 0.6rem 1rem;
          background: rgba(0,0,0,0.4);
        }
        .img-selected-badge {
          position: absolute;
          top: 10px;
          right: 10px;
          background: var(--accent-1);
          color: #fff;
          font-size: 0.75rem;
          font-weight: 700;
          padding: 0.25rem 0.6rem;
          border-radius: 50px;
        }
      `}</style>
    </div>
  );
}
