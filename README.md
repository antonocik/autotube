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
