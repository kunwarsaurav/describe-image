import { useEffect, useRef, useState } from "react";

/**
 * AudioRecorder
 * - Requests mic access
 * - Shows live waveform (Canvas API)
 * - Records via MediaRecorder (WebM/Opus)
 * - Calls onRecordingComplete(blob) when done
 */
export default function AudioRecorder({ onRecordingComplete, disabled }) {
  const [state, setState] = useState("idle"); // idle | recording | done | error
  const [seconds, setSeconds] = useState(0);
  const [errorMsg, setErrorMsg] = useState("");

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const timerRef = useRef(null);
  const animFrameRef = useRef(null);
  const analyserRef = useRef(null);
  const canvasRef = useRef(null);

  const MAX_DURATION = 40; // seconds

  // ── Waveform drawing ──────────────────────────────────────────
  const drawWaveform = () => {
    const canvas = canvasRef.current;
    const analyser = analyserRef.current;
    if (!canvas || !analyser) return;

    const ctx = canvas.getContext("2d");
    const W = canvas.width;
    const H = canvas.height;
    const bufLen = analyser.fftSize;
    const dataArr = new Uint8Array(bufLen);

    const draw = () => {
      animFrameRef.current = requestAnimationFrame(draw);
      analyser.getByteTimeDomainData(dataArr);

      ctx.clearRect(0, 0, W, H);

      // Background
      ctx.fillStyle = "rgba(0,0,0,0.3)";
      ctx.fillRect(0, 0, W, H);

      // Waveform gradient
      const grad = ctx.createLinearGradient(0, 0, W, 0);
      grad.addColorStop(0, "#6c63ff");
      grad.addColorStop(0.5, "#a855f7");
      grad.addColorStop(1, "#06b6d4");

      ctx.lineWidth = 2.5;
      ctx.strokeStyle = grad;
      ctx.beginPath();

      const sliceW = W / bufLen;
      let x = 0;
      for (let i = 0; i < bufLen; i++) {
        const v = dataArr[i] / 128.0;
        const y = (v * H) / 2;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
        x += sliceW;
      }
      ctx.lineTo(W, H / 2);
      ctx.stroke();
    };

    draw();
  };

  // ── Start recording ───────────────────────────────────────────
  const startRecording = async () => {
    setErrorMsg("");
    chunksRef.current = [];
    setSeconds(0);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      // Set up analyser for waveform
      const audioCtx = new AudioContext();
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 1024;
      source.connect(analyser);
      analyserRef.current = analyser;

      // MediaRecorder
      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
        ? "audio/webm;codecs=opus"
        : "audio/webm";

      const recorder = new MediaRecorder(stream, { mimeType });
      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: mimeType });
        onRecordingComplete(blob);
        setState("done");
      };

      recorder.start(250); // collect chunks every 250ms
      setState("recording");
      drawWaveform();

      // Timer
      timerRef.current = setInterval(() => {
        setSeconds((s) => {
          if (s + 1 >= MAX_DURATION) {
            stopRecording();
            return MAX_DURATION;
          }
          return s + 1;
        });
      }, 1000);
    } catch (err) {
      setErrorMsg("Microphone access denied. Please allow microphone access and try again.");
      setState("error");
    }
  };

  // ── Stop recording ────────────────────────────────────────────
  const stopRecording = () => {
    clearInterval(timerRef.current);
    cancelAnimationFrame(animFrameRef.current);

    if (mediaRecorderRef.current?.state !== "inactive") {
      mediaRecorderRef.current?.stop();
    }
    streamRef.current?.getTracks().forEach((t) => t.stop());

    // Clear waveform to flat line
    const canvas = canvasRef.current;
    if (canvas) {
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "rgba(0,0,0,0.3)";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }
  };

  // ── Reset ─────────────────────────────────────────────────────
  const reset = () => {
    stopRecording();
    chunksRef.current = [];
    setSeconds(0);
    setState("idle");
    onRecordingComplete(null);
  };

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      clearInterval(timerRef.current);
      cancelAnimationFrame(animFrameRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const progressPct = (seconds / MAX_DURATION) * 100;
  const isRecording = state === "recording";
  const isDone = state === "done";

  return (
    <div className="recorder-wrapper">
      {/* Waveform */}
      <div className="waveform-box">
        <canvas
          ref={canvasRef}
          className="waveform-canvas"
          width={600}
          height={64}
        />
        {!isRecording && !isDone && (
          <div className="waveform-idle-label">
            🎤 Press record to begin
          </div>
        )}
      </div>

      {/* Timer bar */}
      {isRecording && (
        <div style={{ marginTop: "0.75rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.4rem" }}>
            <span style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Recording</span>
            <span style={{ fontSize: "0.85rem", fontWeight: 600, color: "#f87171", fontFamily: "JetBrains Mono, monospace" }}>
              {seconds}s / {MAX_DURATION}s
            </span>
          </div>
          <div className="progress-bar-track">
            <div
              className="progress-bar-fill"
              style={{
                width: `${progressPct}%`,
                background: progressPct > 80
                  ? "linear-gradient(90deg,#ef4444,#dc2626)"
                  : "linear-gradient(90deg,#6c63ff,#a855f7)",
              }}
            />
          </div>
        </div>
      )}

      {/* Controls */}
      <div className="recorder-controls">
        {state === "idle" && (
          <button
            className="btn btn-primary record-btn"
            onClick={startRecording}
            disabled={disabled}
            id="start-recording-btn"
          >
            <span className="rec-icon">⏺</span>
            Start Recording
          </button>
        )}

        {isRecording && (
          <button
            className="btn btn-danger record-btn"
            onClick={stopRecording}
            id="stop-recording-btn"
          >
            <span className="pulse-dot" />
            Stop Recording
          </button>
        )}

        {isDone && (
          <div style={{ display: "flex", gap: "1rem", flexWrap: "wrap", justifyContent: "center" }}>
            <div className="badge badge-cyan">
              ✓ Recording ready ({seconds}s)
            </div>
            <button
              className="btn btn-ghost"
              style={{ padding: "0.5rem 1.2rem", fontSize: "0.85rem" }}
              onClick={reset}
              id="retry-recording-btn"
            >
              ↺ Re-record
            </button>
          </div>
        )}
      </div>

      {errorMsg && (
        <p style={{ color: "#f87171", fontSize: "0.85rem", marginTop: "0.5rem", textAlign: "center" }}>
          ⚠ {errorMsg}
        </p>
      )}

      <style>{`
        .recorder-wrapper {
          display: flex;
          flex-direction: column;
          gap: 0.5rem;
        }
        .waveform-box {
          position: relative;
          border-radius: 10px;
          overflow: hidden;
        }
        .waveform-idle-label {
          position: absolute;
          inset: 0;
          display: flex;
          align-items: center;
          justify-content: center;
          color: var(--text-muted);
          font-size: 0.85rem;
          pointer-events: none;
        }
        .recorder-controls {
          display: flex;
          justify-content: center;
          margin-top: 0.75rem;
        }
        .record-btn {
          min-width: 200px;
          font-size: 1rem;
          padding: 0.85rem 2rem;
        }
        .rec-icon {
          font-size: 0.9rem;
        }
      `}</style>
    </div>
  );
}
