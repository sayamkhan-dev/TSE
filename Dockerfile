# ─────────────────────────────────────────────────────────────
# Tactical Sketch Engine — backend image
# Built for Hugging Face Spaces (Docker SDK, listens on 7860).
# Also runs anywhere else Docker does.
# ─────────────────────────────────────────────────────────────
FROM python:3.11-slim

# ffmpeg = the primary H.264 encoder used by engine/export.py.
# Without it the pipeline silently degrades to the OpenCV fallback.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# HF Spaces runs containers as UID 1000; writing as root fails there.
RUN useradd -m -u 1000 user
USER user

ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PORT=7860

WORKDIR $HOME/app

# Dependencies first — this layer caches across code edits.
COPY --chown=user backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY --chown=user backend/ ./

# Job scratch dirs (ephemeral — wiped on container restart).
RUN mkdir -p uploads outputs

EXPOSE 7860

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860}"]
