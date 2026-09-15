---
title: Tactical Sketch Engine
emoji: ⚽
colorFrom: gray
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Tactical Sketch Engine (TSE)

Turns football footage into a clean, minimalist tactical-sketch animation — dark
structural lines on a white field, like a coach's whiteboard that moves.

Classical computer vision only. No ML model, no training, no GPU.

**Live API:** see the Space URL above · **Docs:** `/docs` · **Health:** `/health`

## How it works

Six stages, each a module under `backend/engine/`, all driven by the presets in
`backend/config/style_profiles.json`:

| # | Stage | What happens |
|---|-------|--------------|
| 1 | Extract | OpenCV reads every frame and the source FPS |
| 2 | Normalize | CLAHE on the LAB *L* channel evens out stadium lighting; a strong bilateral filter erases grass and crowd texture while keeping real edges |
| 3 | Edges | Canny → morphological close → contour-area filter to drop noise blobs → slight dilation |
| 4 | Stabilize | Shi-Tomasi corners + Lucas-Kanade optical flow + RANSAC homography warp the previous frame's edges onto the current one, blended at low alpha. Kills flicker without leaving ghost trails; wild homographies from camera cuts are rejected |
| 5 | Render | Threshold to binary → dilate for line weight → light anti-alias → composite near-black lines on white |
| 6 | Export | ffmpeg H.264 (`yuv420p`, CRF 18, `+faststart`) so it streams in a browser; falls back to OpenCV's writer if ffmpeg is absent |

Three presets ship by default: `default` (Tactical Sketch), `high_contrast`
(broadcast footage) and `soft_sketch` (drone/aerial).

## API

| Method | Route | Purpose |
|--------|-------|---------|
| `POST` | `/upload` | Send a video, get back a `job_id` |
| `POST` | `/process/{job_id}?profile=default` | Start the pipeline (returns immediately) |
| `GET`  | `/status/{job_id}` | Poll `{status, stage, progress}` |
| `GET`  | `/stream/{job_id}` | Inline playback, supports HTTP Range for scrubbing |
| `GET`  | `/download/{job_id}` | Download the result |

Accepts MP4, MOV, AVI, MKV and WebM up to 500 MB.

## Running locally

Backend — run it from inside `backend/`, the imports and scratch dirs are relative:

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The UI defaults to `http://localhost:8000` and the
API allows `localhost:3000` through CORS, so no configuration is needed.

ffmpeg must be on your PATH for the high-quality encoder path.

## Configuration

| Variable | Where | Purpose |
|----------|-------|---------|
| `ALLOWED_ORIGINS` | backend | Comma-separated CORS origins. Defaults to localhost. **Set this to your deployed frontend URL in production.** |
| `NEXT_PUBLIC_API_URL` | frontend | Backend base URL, no trailing slash. Defaults to `http://localhost:8000`. |

## Deployment

The frontend is a standard Next.js app — deploy `frontend/` to Vercel.

The backend needs real RAM and a persistent process, so it does **not** fit a
serverless host: the pipeline runs in a background thread, tracks jobs in memory,
and writes to local disk. The included `Dockerfile` targets Hugging Face Spaces
(Docker SDK, port 7860) and runs anywhere else Docker does.

### Known limits

- **Memory.** Every frame is held in RAM across five separate stage lists. A
  10-second 1080p clip needs roughly 6 GB. Short clips, or a host with headroom.
- **Ephemeral storage.** Jobs live in a process-local dict and files on local
  disk; a restart loses both. Redis plus object storage is the fix.
- **Single process.** The in-memory job store means the API cannot be scaled
  horizontally as written.

## Stack

FastAPI · OpenCV · NumPy · ffmpeg · Next.js 14 · React 18 · TypeScript · Framer Motion
