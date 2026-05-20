[u# PTE Describe Image — Automated Scoring MVP

> Automated scoring for PTE Academic **Describe Image** speaking task.  
> Records speech → transcribes → analyses image → scores **Content (0-6)**, **Pronunciation (0-5)**, **Oral Fluency (0-5)** → returns **Final Score (0-16)**.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      FRONTEND (React + Vite)            │
│  Image Display  →  AudioRecorder  →  ResultPage         │
│  http://localhost:5173                                   │
└──────────────────────┬──────────────────────────────────┘
                       │  POST /api/score  (multipart)
                       ▼
┌─────────────────────────────────────────────────────────┐
│                    BACKEND (FastAPI)                     │
│  http://localhost:8000                                   │
│                                                         │
│  ┌──────────┐   ┌──────────┐   ┌────────────────────┐  │
│  │  Whisper │   │   BLIP   │   │  sentence-transformers│ │
│  │  (STT)   │   │ (Image)  │   │  (all-MiniLM-L6-v2)│  │
│  └──────────┘   └──────────┘   └────────────────────┘  │
│  ┌──────────────────────────────────────────────────┐   │
│  │           Scoring Engine                         │   │
│  │  content_scorer  │  pronunciation_scorer         │   │
│  │  fluency_scorer  │  (Azure Speech / wav2vec2)    │   │
│  └──────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

## Scoring Formula

```
IF content_score == 0:
    FINAL = 0
ELSE:
    FINAL = content_score + pronunciation_score + fluency_score
    Range = 0 – 16
```

---

## Quick Start (Local Dev)

### Prerequisites

- Python **3.10 or 3.11** (not 3.12+)
- Node.js **18+** and npm
- **ffmpeg** installed and on PATH  
  → Windows: `winget install ffmpeg` or download from https://ffmpeg.org/download.html

### 1 — Backend Setup

```powershell
cd "Describe Image Model\backend"

# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\activate

# Install Python dependencies (~5-10 min first time)
pip install -r requirements.txt

# Download spaCy English model
python -m spacy download en_core_web_sm

# Copy env template
Copy-Item .env.example .env

# Start the API server
python run.py
# → http://localhost:8000
# → Docs: http://localhost:8000/docs
```

> **First startup** downloads ~2-3 GB of models (Whisper, BLIP, sentence-transformers, wav2vec2).  
> Subsequent starts are instant from cache.

### 2 — Frontend Setup

```powershell
cd "Describe Image Model\frontend"

npm install
npm run dev
# → http://localhost:5173
```

---

## Adding Your Own Images

Drop any `.jpg`, `.png`, or `.webp` file into:
```
backend/data/images/
```
The API and frontend will detect it automatically. Name it descriptively — e.g. `bar_chart_gdp.png` — to get the right type label.

---

## API Reference

### `GET /api/health`
```json
{ "status": "ok", "models_loaded": { "whisper": true, "blip": true, ... } }
```

### `GET /api/images`
```json
{
  "images": [
    { "image_id": "img_001", "filename": "bar_chart_revenue.png", "url": "/images/bar_chart_revenue.png", "image_type": "bar_chart" }
  ]
}
```

### `POST /api/score`
**Request** — `multipart/form-data`:
- `audio` — WebM/WAV blob
- `image_id` — e.g. `"img_001"`

**Response**:
```json
{
  "image_id": "img_001",
  "submission_id": "uuid",
  "transcript": "The bar chart shows annual revenue...",
  "content_score": 5,
  "content_features": {
    "main_features": ["bar chart", "revenue", "region"],
    "relationships": ["revenue increases over time"],
    "details": ["North America highest", "Latin America lowest"]
  },
  "pronunciation": {
    "pronunciation_score": 4,
    "accuracy": 0.87,
    "stress_quality": 0.79,
    "intelligibility": 0.91,
    "provider": "wav2vec2"
  },
  "fluency": {
    "fluency_score": 4,
    "wpm": 132.0,
    "pause_count": 2,
    "long_pause_count": 0,
    "repetitions": 0,
    "false_starts": 1,
    "speech_ratio": 0.84
  },
  "final_score": 13,
  "final_score_breakdown": "5 (content) + 4 (pronunciation) + 4 (fluency) = 13",
  "image_description": "a bar chart showing annual revenue by region",
  "semantic_similarity": 0.7234,
  "processing_time_s": 14.2
}
```

---

## Environment Variables (`.env`)

| Variable | Default | Description |
|---|---|---|
| `AZURE_SPEECH_KEY` | `""` | Azure Speech subscription key (optional) |
| `AZURE_SPEECH_REGION` | `eastus` | Azure region |
| `USE_AZURE_PRONUNCIATION` | `false` | Use Azure scorer (auto-enables if key set) |
| `WHISPER_MODEL_SIZE` | `base` | `tiny` / `base` / `small` / `medium` |
| `WHISPER_DEVICE` | `cpu` | `cpu` or `cuda` |
| `BLIP_DEVICE` | `cpu` | `cpu` or `cuda` |
| `SAVE_SUBMISSIONS` | `true` | Persist audio + scores to disk |

---

## Enabling Azure Pronunciation (Optional — Better Accuracy)

1. Create a free Azure account → **Cognitive Services → Speech**
2. Copy your key and region
3. Edit `.env`:
   ```
   AZURE_SPEECH_KEY=your_key_here
   AZURE_SPEECH_REGION=eastus
   USE_AZURE_PRONUNCIATION=true
   ```
4. Uncomment `azure-cognitiveservices-speech` in `requirements.txt` and re-run `pip install -r requirements.txt`

---

## GPU Acceleration

On a CUDA-capable machine:
```env
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=float16
BLIP_DEVICE=cuda
```

---

## Dataset Collection

Every submission is saved (if `SAVE_SUBMISSIONS=true`) to:
```
backend/data/submissions/<uuid>.json
backend/data/submissions/<uuid>.wav
```

Schema:
```json
{
  "submission_id": "...",
  "image_id": "img_001",
  "image_type": "bar_chart",
  "audio_path": "data/submissions/uuid.wav",
  "transcript": "...",
  "content_score": 5,
  "pronunciation_score": 4,
  "fluency_score": 4,
  "final_score": 13,
  "timestamp": "2026-05-20T18:00:00Z"
}
```

These records form a dataset for future custom model fine-tuning.

---

## Folder Structure

```
pte-describe-image/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app + lifespan
│   │   ├── config.py                # Pydantic settings
│   │   ├── routers/
│   │   │   ├── health.py            # GET /api/health
│   │   │   ├── images.py            # GET /api/images
│   │   │   └── score.py             # POST /api/score
│   │   ├── services/
│   │   │   ├── stt_service.py       # faster-whisper
│   │   │   ├── image_service.py     # BLIP + OCR
│   │   │   ├── content_scorer.py    # 0-6 scoring
│   │   │   ├── pronunciation_scorer.py  # Azure/wav2vec2 0-5
│   │   │   └── fluency_scorer.py    # VAD + WPM 0-5
│   │   ├── models/schemas.py        # Pydantic schemas
│   │   └── utils/
│   │       ├── audio_utils.py       # pydub + librosa + webrtcvad
│   │       └── nlp_utils.py         # spaCy + NLTK helpers
│   ├── data/
│   │   ├── images/                  # Test images (4 samples included)
│   │   └── submissions/             # Saved responses (dataset)
│   ├── requirements.txt
│   ├── .env.example
│   ├── run.py
│   └── Dockerfile
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx                  # Router
│   │   ├── index.css                # Dark glassmorphism design
│   │   ├── api/client.js            # Axios helpers
│   │   ├── components/
│   │   │   ├── AudioRecorder.jsx    # Waveform + MediaRecorder
│   │   │   ├── ScoreCard.jsx        # Animated score ring
│   │   │   ├── ImageDisplay.jsx     # Image frame
│   │   │   └── LoadingSpinner.jsx   # Processing overlay
│   │   └── pages/
│   │       ├── HomePage.jsx         # Image select + record
│   │       └── ResultPage.jsx       # Score report
│   ├── Dockerfile
│   └── nginx.conf
│
└── docker-compose.yml
```

---

## Troubleshooting

| Issue | Fix |
|---|---|
| `ffmpeg not found` | Install ffmpeg and ensure it's on PATH |
| `webrtcvad` install fails on Windows | Run: `pip install webrtcvad-wheels` instead |
| BLIP takes 60+ seconds | Normal on first run; use `WHISPER_MODEL_SIZE=tiny` for faster testing |
| `spacy.errors.E050` | Run `python -m spacy download en_core_web_sm` |
| Frontend can't reach backend | Ensure backend runs on port 8000; check CORS_ORIGINS in .env |
| `No images found` | Add images to `backend/data/images/` folder |

---

## Future Extensions

- **Custom model training**: Swap `content_scorer.py` for a fine-tuned regression model using stored submissions
- **Per-phoneme feedback**: Show which phonemes were mispronounced (requires Azure)  
- **Batch test mode**: Score multiple responses against the same image
- **Teacher dashboard**: Aggregate class-level analytics
- **Streaming inference**: Use WebSockets for real-time partial transcription
