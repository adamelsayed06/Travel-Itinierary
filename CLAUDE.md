# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

Fetches public TikTok / Instagram Reels collections, extracts transcripts, and uses Claude to generate a personalized travel itinerary ranked by what appears most across the videos.

## Running the App

All services run inside Docker — never install dependencies on the host.

```bash
cp .env.example .env          # add ANTHROPIC_API_KEY
docker compose up --build     # starts db + backend + frontend
```

| Service  | URL                    |
|----------|------------------------|
| Frontend | http://localhost:5173  |
| Backend  | http://localhost:8000  |
| Postgres | localhost:5432         |

Run database migrations (first time or after schema changes):
```bash
docker compose exec backend alembic upgrade head
```

## Architecture

```
frontend/   React + TypeScript (Vite). Three views: URL input → loading → itinerary.
backend/    Python + FastAPI. Background task pipeline: fetch → transcribe → LLM.
```

### Backend Pipeline (`backend/app/`)

| File | Purpose |
|------|---------|
| `services/fetcher.py` | `yt-dlp` integration — enumerate videos from a collection URL, extract VTT captions |
| `services/transcriber.py` | Whisper STT fallback when a video has no captions |
| `services/llm.py` | Two-pass Claude API call: extract ranked place mentions, then generate itinerary JSON |
| `api/collections.py` | Three endpoints + `_process_collection` background task that chains the services |
| `models/collection.py` | SQLAlchemy models: `Collection`, `Video`, `Itinerary` |
| `config.py` | Pydantic settings (reads `.env`) |

### Frontend (`frontend/src/`)

| File | Purpose |
|------|---------|
| `api.ts` | Typed wrappers around the three backend endpoints |
| `App.tsx` | All three views in one file: `HomeView`, `LoadingView`, `ItineraryView` |

### API Endpoints

```
POST /api/collections                     — submit URL, returns { id, status, platform }
GET  /api/collections/{id}/status         — poll: { status, error, video_count }
GET  /api/collections/{id}/itinerary      — returns itinerary JSON when status=done
```

### Itinerary JSON Shape

```json
{
  "destination": "...",
  "days": [{ "day": 1, "theme": "...", "slots": [{ "time": "morning", "place": "...", "type": "activity|food|stay|neighborhood", "why": "..." }] }],
  "categories": { "restaurants": [], "activities": [], "neighborhoods": [], "stays": [] }
}
```

## Key Constraints

- **Public URLs only** — no OAuth. TikTok shareable collection links and public Instagram profiles/reels.
- **yt-dlp** handles both platforms. Caption extraction is in-memory (temp dir); no video files persist.
- **Whisper** (`base` model) is the fallback only — it's slow, so avoid relying on it.
- The LLM model is `gpt-4o-mini` (two API calls per collection).
