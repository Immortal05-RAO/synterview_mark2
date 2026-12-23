# Synterview AI Backend — Cloud-Ready REST API

Synterview is an AI-powered mock interview platform that conducts automated technical and behavioral interviews, transcribes candidate audio answers via Cloud Speech-to-Text, calculates speech metrics (words per minute, filler word rates, pauses), evaluates answers using AI LLM models, and generates final performance report summaries.

This repository contains the **100% Cloud-Ready REST API Backend** built with **FastAPI**, **SQLAlchemy**, **Pydantic**. There are no accounts or logins.

> **Speech-to-Text:** with `SPEECH_PROVIDER=openai` and a key, OpenAI Whisper transcribes each answer; otherwise Whisper runs on the server itself (faster-whisper, CPU only). Local Whisper plus the Sentence-BERT model needs roughly 600 MB of memory, more than a 512 MB instance has. Set `SEMANTIC_SIMILARITY=false` to save about 150 MB, or `SPEECH_PROVIDER=fallback` to rely on the browser's transcript (pauses are then not measured).

---

## 🏗️ Architecture

```text
College Computer / Client Browser / Frontend
                    ↓
            HTTPS REST API
                    ↓
         Synterview FastAPI Backend
                    ↓
 ┌──────────────────┼──────────────────┐
 ↓                  ↓                  ↓
SQLAlchemy DB   Cloud STT API     AI Provider API
(SQLite / PG) (OpenAI Speech)  (OpenAI / Gemini)
 ↓                  ↓                  ↓
 └──────────────────┴──────────────────┘
                    ↓
            Evaluation Engine
                    ↓
           Final Performance Report
```

---

## ⚡ Quick Start (Local Development)

### 1. Prerequisites
- Python 3.10+ installed
- Virtual environment created

### 2. Installation
```bash
# Clone the repository
git clone https://github.com/Immortal05-RAO/synterview_mark2.git
cd synterview_mark2

# Activate virtual environment (Windows)
.\.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration
Copy `.env.example` to `.env`:
```env
ENVIRONMENT=development
PORT=5000
DATABASE_URL=sqlite:///./synterview.db

# AI Provider: openai, gemini, or fallback
AI_PROVIDER=openai
AI_MODEL=gpt-4o-mini
AI_API_KEY=your_openai_api_key_here

# Speech Provider: openai, local (faster-whisper) or fallback (SPEECH_API_KEY defaults to AI_API_KEY when AI_PROVIDER=openai)
SPEECH_PROVIDER=openai
SPEECH_API_KEY=your_openai_api_key_here

CORS_ORIGIN=*
DEMO_MODE=false
```

### 4. Run Server
```bash
python main.py
```
The server will start at `http://localhost:5000`.
- **Interactive Swagger Docs:** `http://localhost:5000/docs`
- **ReDoc Docs:** `http://localhost:5000/redoc`
- **Health Check:** `http://localhost:5000/api/health`

### 5. Run Test Suite
```bash
pytest -v tests/
```

---

## 🔍 How an answer is analysed

Each answer is looked at on three levels, shown separately and never combined into an overall score:

- **Words (lexical):** NLTK counts words and sentences, question terms used and missed, and signposting.
- **Meaning (semantic):** cosine similarity of Sentence-BERT embeddings between question and answer.
- **Observations (generative):** an AI model writes relevance, missing concepts, clarity and a follow-up question. Without an AI key, simple rules produce these, and the app says so.

Pauses are the gaps between Whisper's word timestamps (0.5 s or more; long from 2 s). Camera-based indicators from MediaPipe run in the browser and are not a measure of confidence or attention.

## 🧪 Analysis tool (Streamlit + OpenCV)

The same speech and text pipeline, plus OpenCV and MediaPipe on a video, for a single recording:

```bash
pip install -r requirements.txt -r prototype/requirements.txt
streamlit run prototype/streamlit_app.py
```

## ☁️ Cloud Deployment Guide (Render / Docker)

### Option 1: Deploy with Docker
```bash
# Build Docker image
docker build -t synterview-backend .

# Run Docker container
docker run -p 5000:5000 -e PORT=5000 --env-file .env synterview-backend
```

### Option 2: Deploy to Render
1. Create a **Web Service** on Render from your GitHub repository (Runtime: Docker, or Python with the start command below).
2. Set Environment Variables in the platform dashboard:
   - `ENVIRONMENT=production`
   - `PORT` is injected by Render automatically; do not hard-code it
   - `DATABASE_URL` = PostgreSQL connection URL (e.g., `postgresql://user:pass@host:5432/dbname`)
   - `AI_PROVIDER` = `openai` or `gemini` or `fallback`
   - `AI_API_KEY` = your API key
   - `CORS_ORIGIN` = your frontend URL (e.g. `https://your-app.vercel.app`)
3. Render notes:
   - The free web service's disk is ephemeral and the service sleeps when idle, so use a Render PostgreSQL database for `DATABASE_URL` (SQLite data is lost on every deploy/restart). Free Render Postgres databases expire after a limited period; check Render's current free-tier terms.
   - Set `VITE_API_URL` on the frontend (Vercel) to your Render URL.
4. Start Command:
   ```bash
   python main.py
   ```

---

## 📑 API Endpoint Documentation

### 1. Health Check
- `GET /api/health`
  Returns service operational status and database connection health.

### 2. Identifying the browser
There is no login. Every `/api/interviews` request carries an `X-Client-Id` header: a random ID (16-64 letters, digits or dashes) that the frontend generates once and keeps in the browser. Each ID sees only its own interviews.

### 3. Interview Lifecycle
- `POST /api/interviews` — Create a new interview session
  ```json
  {
    "role": "Software Engineer",
    "experience": "Fresher",
    "difficulty": "Medium",
    "interviewType": "Technical",
    "numberOfQuestions": 5
  }
  ```
- `POST /api/interviews/{id}/start` — Generate/initialize questions and start interview
- `GET /api/interviews/{id}/current` — Get active question (hides future questions)
- `POST /api/interviews/{id}/answer` — Submit answer (Text JSON or Multipart Audio File)
- `GET /api/interviews/{id}/report` — Retrieve aggregated performance report
- `GET /api/interviews` — List this browser's past interview sessions
- `GET /api/interviews/{id}` — Get interview configuration details
- `DELETE /api/interviews/{id}` — Delete an interview session

---

## 🔄 End-to-End Demo Sequence

```text
Create Interview -> Start Interview -> Receive Question 1 ->
Submit Answer (Text or Audio) -> Receive Answer Evaluation & Speech Metrics -> Receive Question 2 ->
Submit Answer 2 -> ... -> Final Question -> Complete Interview -> Fetch Final Report
```

If external AI API keys are omitted or external services fail, Synterview automatically degrades to its **Deterministic Fallback Question Bank & Rule-Based Evaluation Engine**, ensuring 100% demo availability.

---

## 🛡️ Security & Privacy
- There are no accounts or passwords. Anyone who can reach the site can use it, including the paid AI and voice APIs.
- Interview history is tied to one browser; clearing its site data loses access to it.
- Without a real STT engine, audio yields an empty transcript (a canned one is only used when `DEMO_MODE=true`).
- Temporary audio uploads (limited by `MAX_UPLOAD_MB`) processed and unlinked from filesystem immediately after transcription.
