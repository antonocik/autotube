# AutoTube Compiler (ytc)

Orchestrator CLI + Web yang menyatukan pipeline produksi konten YouTube otomatis:
riset tren → strategi & copywriting → humanisasi naskah → produksi video → publikasi.

Lihat [README-ytc.md](README-ytc.md) untuk dokumentasi lengkap dan
[youtube-content-plan.md](youtube-content-plan.md) untuk rencana konten.

## Setup

```bash
cp .env.example .env   # isi API key
./setup.sh            # Linux / macOS
```

Windows: `.\setup.ps1`

## Jalankan

```bash
python ytc.py         # CLI
python server.py     # web orchestrator
```

## Deploy (server web)

`server.py` adalah FastAPI dan butuh host yang menjalankan proses Python.
GitHub Pages hanya statis, jadi tidak bisa menjalankan server ini.

```bash
# lokal / VPS
PORT=8000 python server.py

# container
docker build -t autotube .
docker run -p 8000:8000 --env-file .env autotube
```

Image juga dibangun otomatis oleh workflow `.github/workflows/container.yml`
dan dipublikasikan ke `ghcr.io/antonocik/autotube:latest` saat push ke `main`.
Di host container (Render/Fly/Railway/VPS) set variabel `.env` dan `PORT`
akan diisi otomatis oleh platform.

## Cek dependensi pipeline

```bash
python ytc.py --deps           # status skill/npx/env tiap pass
python ytc.py --deps-install   # perintah pemasangan
```

Daftar sumber tiap pass (last30days, marketingskills, humanizer, hyperframes,
postiz) ada di [`pipeline.json`](pipeline.json).
