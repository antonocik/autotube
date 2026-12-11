FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

# ffmpeg dibutuhkan untuk render/merge video
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Jalankan sebagai user non-root
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/build \
    && chown -R app:app /app
USER app

EXPOSE 8000
CMD ["python", "server.py"]
