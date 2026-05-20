import axios from "axios";

const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: BASE_URL,
  timeout: 120_000,  // 2 min — model inference can be slow on CPU
});

/**
 * Fetch list of available test images.
 * @returns {Promise<Array<{image_id, filename, url, image_type}>>}
 */
export async function fetchImages() {
  const { data } = await api.get("/api/images");
  return data.images;
}

/**
 * Submit audio + image for scoring.
 * @param {Blob} audioBlob  - WebM audio blob from MediaRecorder
 * @param {string} imageId  - e.g. "img_001"
 * @param {Function} onProgress - optional upload progress callback (0-100)
 * @returns {Promise<ScoreResponse>}
 */
export async function submitScore(audioBlob, imageId, onProgress) {
  const form = new FormData();
  form.append("audio", audioBlob, "recording.webm");
  form.append("image_id", imageId);

  const { data } = await api.post("/api/score", form, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (evt) => {
      if (onProgress && evt.total) {
        onProgress(Math.round((evt.loaded / evt.total) * 100));
      }
    },
  });
  return data;
}

/**
 * Health check.
 */
export async function fetchHealth() {
  const { data } = await api.get("/api/health");
  return data;
}
