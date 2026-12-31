# Shorts Factory

Local tool for producing YouTube Shorts across five channels using stock footage, original scripts, local voiceovers, captions, and FFmpeg. Built to run locally with no paid APIs required.

## Stack

- **Backend:** FastAPI, SQLAlchemy, SQLite
- **Frontend:** React, TypeScript, Vite, Tailwind CSS
- **Media:** FFmpeg (via `imageio-ffmpeg` or system PATH), Pillow, offline Windows SAPI5 / Piper / `edge-tts`

## Setup

```bash
python start.py
```

Or run them separately:

```bash
# backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# frontend
cd frontend
npm install
npm run dev
```

UI runs at `http://localhost:5173`, API docs at `http://127.0.0.1:8000/docs`.

## Layout

- `backend/` — FastAPI routes, SQLite models, script planner, stock search, TTS, captions, FFmpeg renderer, batch worker
- `frontend/` — dashboard, channels, topics, scripts, asset library, batch queue, render preview & approval
- `config/` — default channel and style configs
- `scripts/` — standalone end-to-end render test (`render_first_amul_short.py`)
- `storage/` — local DB, assets, audio, renders, exports, and optional `.secrets.json` (gitignored)

## Optional API keys

Keys are optional and can be added in Settings (saved locally to `storage/.secrets.json`):

- `pexels_api_key` — free stock video search
- `pixabay_api_key` — free stock video/image search

Wikimedia Commons works without a key. Manual uploads always work as long as a source URL and licence are recorded.

## Test render

```bash
python scripts/render_first_amul_short.py
```

Outputs a 1080×1920 H.264/AAC MP4 into `storage/renders/`.
