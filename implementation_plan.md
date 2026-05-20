# PTE Describe Image — Automated Scoring MVP

## Overview

A production-ready MVP that lets a student view an image, record a spoken description, and receive automated scores for **Content (0–6)**, **Pronunciation (0–5)**, and **Oral Fluency (0–5)** (total 0–16). The system uses only pretrained models — no custom training required.

---

## User Review Required

> [!IMPORTANT]
> **Azure Speech API Key**: Pronunciation scoring uses Azure Cognitive Services Speech SDK for phoneme-level assessment. You will need a free-tier Azure account and a Speech resource key. If you don't have one, the system will fall back to a `wav2vec2`-based open-source scorer automatically.

> [!IMPORTANT]
> **Python version**: The backend requires Python **3.10 or 3.11**. `faster-whisper` and `parselmouth` have known issues on Python 3.12+.

> [!WARNING]
> **First run is slow**: BLIP, whisper, wav2vec2, and sentence-transformer models will be downloaded on first startup (~2–4 GB total). Subsequent runs use the local cache.

---

## Open Questions

> [!IMPORTANT]
> 1. Do you have an **Azure Speech** subscription key? If not, should we default to the `wav2vec2` fallback from the start?
> 2. Should the app support **multiple images** (test-set mode) or single image only for now?
> 3. Do you want a **dark-mode React UI** or a neutral/academic look?
> 4. Should the **audio be saved to disk** for future dataset collection, or in-memory only?

*(These won't block building — we'll use sensible defaults and make them configurable via `.env`.)*

---

## Proposed Changes

### Folder Structure

```
pte-describe-image/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entry point
│   │   ├── config.py                # Settings (env vars, model paths)
│   │   ├── routers/
│   │   │   ├── score.py             # POST /api/score
│   │   │   ├── images.py            # GET  /api/images
│   │   │   └── health.py            # GET  /api/health
│   │   ├── services/
│   │   │   ├── stt_service.py       # faster-whisper STT
│   │   │   ├── image_service.py     # BLIP captioning + OCR
│   │   │   ├── content_scorer.py    # Content scoring (0-6)
│   │   │   ├── pronunciation_scorer.py  # Azure / wav2vec2 (0-5)
│   │   │   └── fluency_scorer.py    # librosa / webrtcvad (0-5)
│   │   ├── models/
│   │   │   └── schemas.py           # Pydantic request/response models
│   │   └── utils/
│   │       ├── audio_utils.py       # pydub / librosa helpers
│   │       └── nlp_utils.py         # spaCy, NLTK helpers
│   ├── data/
│   │   ├── images/                  # Sample test images
│   │   └── submissions/             # Saved audio + transcripts (dataset)
│   ├── requirements.txt
│   ├── .env.example
│   └── run.py
│
├── frontend/
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   ├── index.css
│   │   ├── pages/
│   │   │   ├── HomePage.jsx         # Image display + record
│   │   │   └── ResultPage.jsx       # Score display
│   │   ├── components/
│   │   │   ├── ImageDisplay.jsx
│   │   │   ├── AudioRecorder.jsx
│   │   │   ├── ScoreCard.jsx
│   │   │   └── LoadingSpinner.jsx
│   │   └── api/
│   │       └── client.js            # Axios API calls
│   ├── package.json
│   └── vite.config.js
│
├── docker-compose.yml               # Optional one-command start
└── README.md
```

---

### Backend — FastAPI

#### [NEW] `backend/app/main.py`
FastAPI app creation, CORS middleware, router inclusion, lifespan startup (model preloading).

#### [NEW] `backend/app/config.py`
Pydantic `Settings` class reading from `.env`:
- `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION`
- `USE_AZURE_PRONUNCIATION` (bool, default True)
- `WHISPER_MODEL_SIZE` (default `base`)
- `SAVE_SUBMISSIONS` (bool, default True)
- `DATA_DIR`

#### [NEW] `backend/app/models/schemas.py`
```python
class ScoreRequest(BaseModel):
    image_id: str

class ContentFeatures(BaseModel):
    main_features: list[str]
    relationships: list[str]
    details: list[str]

class PronunciationResult(BaseModel):
    pronunciation_score: int  # 0-5
    accuracy: float
    stress_quality: float
    intelligibility: float

class FluencyResult(BaseModel):
    fluency_score: int  # 0-5
    wpm: float
    pause_count: int
    long_pause_count: int
    repetitions: int
    false_starts: int

class ScoreResponse(BaseModel):
    transcript: str
    content_score: int          # 0-6
    content_features: ContentFeatures
    pronunciation: PronunciationResult
    fluency: FluencyResult
    final_score: int            # 0-16
    image_description: str
```

#### [NEW] `backend/app/routers/score.py`
`POST /api/score` — multipart: `audio` (WebM/WAV) + `image_id` (str)

Pipeline:
1. Convert audio → WAV via pydub
2. Run STT → transcript
3. Run BLIP → image description + feature JSON
4. Run Content Scorer → score 0–6
5. If content == 0 → return final = 0
6. Run Pronunciation Scorer → score 0–5
7. Run Fluency Scorer → score 0–5
8. Aggregate → return JSON
9. Optionally persist to `data/submissions/`

#### [NEW] `backend/app/routers/images.py`
`GET /api/images` — returns list of available images from `data/images/` with IDs and URLs.

---

### Backend — STT Service

#### [NEW] `backend/app/services/stt_service.py`
- Uses `faster-whisper` (`WhisperModel`)
- Input: WAV path
- Output: `{"transcript": str, "language": str, "segments": [...]}`
- Word-level timestamps preserved for fluency analysis

---

### Backend — Image Service (BLIP)

#### [NEW] `backend/app/services/image_service.py`
- Load `Salesforce/blip-image-captioning-large` via HuggingFace `transformers`
- Generate primary caption
- Run spaCy NER + noun extraction to produce:
```json
{
  "caption": "A bar chart showing...",
  "main_features": ["bar chart", "revenue", "2020-2024"],
  "relationships": ["revenue increases over time"],
  "details": ["Y-axis shows millions", "X-axis shows years"]
}
```
- Optional: `pytesseract` OCR for text in charts

---

### Backend — Content Scorer

#### [NEW] `backend/app/services/content_scorer.py`

**Features computed:**
| Feature | Method |
|---|---|
| Semantic similarity | cosine(embed(transcript), embed(caption)) using `all-MiniLM-L6-v2` |
| Keyword coverage | % of BLIP-extracted nouns found in transcript |
| Entity coverage | spaCy NER overlap |
| Relationship detection | dependency parse for subject-verb-object in transcript |
| Lexical richness | type-token ratio |
| Repetition ratio | repeated unigrams / total words |

**Scoring rubric (weighted sum → 0–6):**
```
score = round(
    semantic_sim * 2.5 +
    keyword_coverage * 1.5 +
    entity_coverage * 0.5 +
    relationship_bonus * 0.8 +
    lexical_richness * 0.4 +
    (1 - repetition_ratio) * 0.3
)
score = clamp(score, 0, 6)
```

---

### Backend — Pronunciation Scorer

#### [NEW] `backend/app/services/pronunciation_scorer.py`

**Primary path — Azure Speech:**
- Uses `azure-cognitiveservices-speech`
- Phoneme-level accuracy, completeness, fluency, prosody
- Maps Azure scores → 0–5 scale

**Fallback path — wav2vec2:**
- `facebook/wav2vec2-base-960h`
- Phoneme error rate estimation via forced alignment (using `torchaudio`)
- Map PER → 0–5 scale

**Output:**
```json
{
  "pronunciation_score": 4,
  "accuracy": 0.87,
  "stress_quality": 0.79,
  "intelligibility": 0.91
}
```

---

### Backend — Fluency Scorer

#### [NEW] `backend/app/services/fluency_scorer.py`

Using `librosa`, `webrtcvad`, `pydub`, and whisper word timestamps:

| Metric | Method |
|---|---|
| WPM | word_count / (audio_duration_sec / 60) |
| Pause count | VAD silence segments > 0.25s |
| Long pause count | silence segments > 1.0s |
| Repetitions | consecutive duplicate word bigrams |
| False starts | words < 0.2s followed by silence |
| Phrase continuity | avg inter-word gap |

**Rubric:**
```
score 5: wpm 120-160, pauses≤1, long_pauses=0, reps=0
score 4: wpm 100-170, pauses≤2, long_pauses=0
score 3: wpm 80-180, pauses≤4, long_pauses≤1
score 2: wpm <80 or >190, pauses≤7
score 1: pauses>7 or long_pauses>2
score 0: highly fragmented
```

---

### Frontend — React + Vite

#### [NEW] `frontend/src/pages/HomePage.jsx`
- Fetch image list from `/api/images`
- Display selected image (full width, centered)
- 25-second countdown timer (PTE standard)
- `AudioRecorder` component — MediaRecorder API (WebM)
- "Submit" button → POST multipart to `/api/score`
- Navigate to `ResultPage` with response data

#### [NEW] `frontend/src/pages/ResultPage.jsx`
- Animated score cards for Content / Pronunciation / Fluency / Total
- Color-coded bands (green ≥ 80%, amber 50–79%, red < 50%)
- Transcript display
- Image description generated by BLIP
- "Try Again" button

#### [NEW] `frontend/src/components/AudioRecorder.jsx`
- Uses `MediaRecorder` with `audio/webm;codecs=opus`
- Live waveform visualization (Canvas API)
- Recording state: idle → countdown → recording → done
- Returns blob to parent

#### [NEW] `frontend/src/index.css`
Premium dark-mode UI with glassmorphism cards, gradient accents, smooth transitions.

---

## API Contract

### `POST /api/score`
**Request**: `multipart/form-data`
- `audio`: binary (WebM blob)
- `image_id`: string

**Response** (`200 OK`):
```json
{
  "transcript": "The bar chart shows...",
  "content_score": 5,
  "content_features": {
    "main_features": ["bar chart", "sales data"],
    "relationships": ["sales increase from 2020 to 2024"],
    "details": ["Y-axis in millions USD"]
  },
  "pronunciation": {
    "pronunciation_score": 4,
    "accuracy": 0.86,
    "stress_quality": 0.78,
    "intelligibility": 0.92
  },
  "fluency": {
    "fluency_score": 4,
    "wpm": 132,
    "pause_count": 2,
    "long_pause_count": 0,
    "repetitions": 0,
    "false_starts": 1
  },
  "final_score": 13,
  "image_description": "A bar chart showing annual sales..."
}
```

---

## Dataset Storage Schema

Saved to `data/submissions/<uuid>.json`:
```json
{
  "image_id": "img_001",
  "image_type": "bar_chart",
  "audio": "submissions/uuid.wav",
  "transcript": "...",
  "content_score": 5,
  "pronunciation_score": 4,
  "fluency_score": 4,
  "final_score": 13,
  "timestamp": "2026-05-20T23:00:00Z"
}
```

---

## Verification Plan

### Automated
- `pytest backend/tests/` — unit tests for each scorer with mock audio/transcript
- `uvicorn` health check: `GET /api/health → 200`

### Manual
- Upload a sample image → record 20-second speech → verify JSON response structure
- Test content=0 path (silent/random noise audio) → verify final_score=0
- Verify Azure fallback: run with `USE_AZURE_PRONUNCIATION=false`

---

## Deployment Instructions

### Local Dev
```bash
# Backend
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev   # http://localhost:5173
```

### Docker (optional)
```bash
docker-compose up --build
```

---

## Future Extension: Custom Model Training

Architecture supports drop-in replacement:
- Replace `content_scorer.py` with a fine-tuned regression model trained on stored submissions
- Replace `fluency_scorer.py` with a BiLSTM trained on prosody features
- Submissions stored in `data/submissions/` become the training corpus
- Add a `/api/export-dataset` endpoint to dump all submissions as CSV/JSON
