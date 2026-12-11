# AutoTube Compiler (ytc)

**Demo interaktif (GitHub Pages):** https://antonocik.github.io/autotube-compiler/

> Halaman demo di GitHub Pages adalah versi statis (simulasi 5 pass). Pipeline asli berjalan lokal dengan Python + FastAPI seperti dijelaskan di bawah.

**AutoTube Compiler** adalah orchestrator CLI + Web yang menyatukan 5 repositori menjadi satu pipeline produksi konten YouTube otomatis — dari riset tren 30 hari terakhir hingga render MP4 dan penjadwalan posting via Postiz.

```
Riset Tren → Strategi & Copywriting → Humanizer → Produksi Video (HyperFrames) → Publikasi (Postiz)
  last30days     marketingskills         blader          heygen-com            gitroomhq
```

## Fitur

| Pass | Sumber | Output |
|------|--------|--------|
| 1. Riset Tren | `mvanhorn/last30days-skill` | `01_research.json` — sinyal viral Reddit, X, YouTube, TikTok, HN |
| 2. Strategi & Copywriting | `coreyhaines31/marketingskills` | `02_ir_storyboard.json` — judul CTR, deskripsi SEO, hook 3 detik, storyboard |
| 3. Naturalisasi Naskah | `blader/humanizer` | `03_optimized_ir.json` — naskah bebas 26 pola tulisan AI |
| 4. Produksi Video | `heygen-com/hyperframes` | `voiceover.mp3`, `index.html`, `output.mp4` |
| 5. Publikasi | `gitroomhq/postiz-app` | `manifest.json` — respons status penjadwalan Postiz API |

Semua artefak disimpan di `./build/<slug-topik>/`.

## Instalasi

### Otomatis (disarankan)

**Linux / macOS:**
```bash
chmod +x setup.sh setup_env.sh
./setup.sh
```

**Windows (PowerShell):**
```powershell
.\setup.ps1
```

Script setup akan:
1. Menginstal global agent skills via `npx skills add ... -g`
2. Membuat virtual environment Python (`venv`)
3. Menginstal dependensi: `fastapi`, `uvicorn`, `edge-tts`, `requests`, `pydantic`, `python-dotenv`, `httpx`
4. Membuat file `.env.example`

### Manual

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: .\venv\Scripts\Activate.ps1
pip install fastapi uvicorn edge-tts requests pydantic python-dotenv httpx
cp .env.example .env              # Windows: Copy-Item .env.example .env
```

> **Catatan:** Instal `ffmpeg` jika ingin MP4 dengan video (bukan hanya audio voiceover). Pipeline akan otomatis memakai fallback jika `ffmpeg` atau `edge-tts` tidak tersedia.

## Konfigurasi `.env`

Salin `.env.example` menjadi `.env`, lalu isi nilai berikut:

| Variabel | Keterangan | Contoh |
|----------|------------|--------|
| `OPENAI_API_KEY` | API key LLM (OpenAI / OpenRouter / Ollama) | `sk-...` |
| `LLM_BASE_URL` | Base URL API kompatibel OpenAI | `https://api.openai.com/v1` |
| `LLM_MODEL` | Model yang dipakai | `gpt-4o-mini` |
| `POSTIZ_API_URL` | Endpoint Postiz Public API | `https://api.postiz.com/api/public/v1` |
| `POSTIZ_API_KEY` | API key Postiz | `your-key` |

Untuk **Ollama**, set `LLM_BASE_URL=http://localhost:11434/v1` dan `LLM_MODEL=llama3`.
Untuk **OpenRouter**, set `LLM_BASE_URL=https://openrouter.ai/api/v1`.

## Dependensi Pipeline

Tiap pass memakai satu sumber eksternal. Daftar lengkapnya ada di
[`pipeline.json`](pipeline.json) (sumber tunggal, dibaca oleh `ytc.py --deps`):

| Pass | Tahap | Repo | Dipakai sebagai |
|------|-------|------|-----------------|
| 1 | Riset Tren | [mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill) | skill `last30days` |
| 2 | Strategi & Copywriting | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | koleksi skill marketing |
| 3 | Naturalisasi Naskah | [blader/humanizer](https://github.com/blader/humanizer) | skill `humanizer` |
| 4 | Produksi Video | [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | skill `hyperframes` + CLI |
| 5 | Publikasi | [gitroomhq/postiz-app](https://github.com/gitroomhq/postiz-app) | API Postiz (`POSTIZ_API_URL`, `POSTIZ_API_KEY`) |

Periksa kesiapan dependensi kapan saja:

```bash
python ytc.py --deps            # status tiap pass
python ytc.py --deps --strict   # exit 1 bila ada yang belum siap
python ytc.py --deps-install    # cetak perintah pemasangan
```

`--deps` mencari skill di `~/.config/opencode/skills`, `~/.claude/skills`, dan
`~/.agents/skills`. Bila skill Anda ada di folder lain, set
`AUTO_TUBE_SKILLS_DIR=/path/ke/skills`.

> Postiz adalah aplikasi, bukan skill agent. Pasang instance sendiri
> (Docker) atau pakai akun Postiz hosted, lalu isi `POSTIZ_API_*` di `.env`.

## Penggunaan CLI

```bash
# Kompilasi dasar (shorts, Bahasa Indonesia, tanpa publish)
python ytc.py "Rahasia AI di Tahun 2026"

# Shorts + Bahasa Inggris + langsung publish ke Postiz
python ytc.py "Top 10 AI Tools" --format shorts --lang en --publish

# Video panjang 16:9, publish
python ytc.py "Panduan Lengkap ERP" --format long --lang id --publish

# Bersihkan folder build sebelum mulai
python ytc.py "Topik Baru" --clear --publish
```

Bantuan lengkap:
```bash
python ytc.py --help
```

### Artefak yang dihasilkan

```
build/<slug-topik>/
├── 01_research.json        # Sinyal tren 30 hari
├── 02_ir_storyboard.json   # Judul, deskripsi SEO, naskah, scenes
├── 03_optimized_ir.json    # Naskah tervalidasi humanizer
├── voiceover.mp3           # Audio TTS (edge-tts)
├── index.html              # Komposisi HyperFrames (GSAP/CSS)
├── output.mp4              # Hasil render video
└── manifest.json           # Ringkasan + status Postiz API
```

## Remix: YouTube → Konten Fresh

Mode remix mengubah video YouTube yang sudah ada menjadi konten **orisinal** — bukan menyalin, melainkan mengekstrak ide pokok lalu menulis ulang sudut pandang, hook, storyboard, dan voiceover yang benar-benar baru.

```bash
# Remix tanpa publish
python ytc.py --remix "https://www.youtube.com/watch?v=VIDEO_ID" --format shorts --lang id

# Remix + langsung jadwalkan ke YouTube via Postiz
python ytc.py --remix "https://youtu.be/VIDEO_ID" --lang id --publish
```

Alur kerja remix:

| Pass | Proses |
|------|--------|
| 0 | Ekstrak transkrip & metadata (`youtube-transcript-api` → `yt-dlp` → oEmbed → fallback) → `00_source.json` |
| 1 | Distil 6 insight paling informatif dari transkrip → `01_research.json` |
| 2 | Tulis judul CTR, hook, deskripsi, dan naskah baru dari insight → `02_ir_storyboard.json` |
| 3 | Humanizer: hapus 26 pola tulisan AI → `03_optimized_ir.json` |
| 4 | Voiceover + komposisi HyperFrames + `output.mp4` |
| 5 | Publish opsional via Postiz → `manifest.json` |

`manifest.json` mencatat `remix.ngram_overlap` (kemiripan 8-word n-gram dengan sumber). Target `< 15%` — makin rendah, makin fresh. Jika kemiripan terlalu tinggi, pipeline otomatis melakukan rewrite tambahan.

Dependensi tambahan: `youtube-transcript-api` dan `yt-dlp` (terpasang otomatis oleh `setup.sh` / `setup.ps1`). Jika keduanya gagal (mis. tanpa internet), pipeline tetap berjalan dengan transkrip fallback terstruktur.

Di dashboard web, pilih **Mode: Remix Video YouTube → Konten Fresh**, lalu masukkan URL video. Endpoint API: `POST /api/remix` dengan body `{source_url, format, lang, publish}`.

## Web Dashboard

```bash
python server.py
# atau
uvicorn server:app --reload --port 8000
```

Buka **http://localhost:8000** untuk:
- Memasukkan topik, memilih format (`shorts` 9:16 / `long` 16:9), dan bahasa
- Memantau progres 5 pass secara real-time
- Memutar pratinjau `output.mp4`
- Menekan tombol **Publish to Postiz**

### Endpoint API

| Method | Path | Fungsi |
|--------|------|--------|
| `GET` | `/` | Dashboard HTML |
| `POST` | `/api/compile` | Mulai kompilasi (`topic`, `format`, `lang`, `publish`) |
| `GET` | `/api/status/{job_id}` | Status & log kompilasi (polling) |
| `GET` | `/api/builds` | Daftar build yang tersedia |
| `GET` | `/api/preview/{slug}` | Stream `output.mp4` |
| `GET` | `/api/preview-voice/{slug}` | Stream `voiceover.mp3` |
| `POST` | `/api/publish/{slug}` | Publish ke Postiz |
| `GET` | `/api/health` | Health check |

## Arsitektur 5-Pass Deterministik

Setiap pass berjalan berurutan dan menyimpan artefak sebelum pass berikutnya dimulai. Jika pass gagal, pipeline menghentikan eksekusi dan log error ditulis. Agent skills dipanggil via `npx skills invoke` dengan fallback terstruktur jika tidak tersedia, sehingga pipeline tetap dapat berjalan tanpa koneksi internet untuk sebagian besar pass.

- **Pass 1** menghasilkan sinyal dari 5 platform. Jika skill tidak terpasang, fallback menghasilkan sinyal terstruktur berbasis topik.
- **Pass 2** mengubah sinyal menjadi judul CTR-tinggi, deskripsi SEO dengan timing, hook 3 detik, dan array scene.
- **Pass 3** menghapus 26 pola tulisan khas AI (pembuka basa-basi, "Bukan hanya X tapi Y", penutup klise, dll).
- **Pass 4** mengompilasi storyboard ke `index.html` dengan markup `data-composition-id`, `data-start`, `data-duration`, menghasilkan voiceover via `edge-tts`, lalu merender MP4 via `npx hyperframes render` (fallback: `ffmpeg`).
- **Pass 5** mengunggah video ke YouTube melalui `POST /api/public/v1/posts` dari Postiz API dengan metadata judul, deskripsi, dan tag.

## Struktur Proyek (file ytc)

```
autotube/
├── setup.sh               # Setup otomatis (Linux/macOS)
├── setup.ps1              # Setup otomatis (Windows)
├── setup_env.sh           # Setup lingkungan Python saja
├── .env.example           # Template konfigurasi
├── pipeline.json          # Daftar 5 sumber pipeline (dipakai --deps)
├── ytc.py                 # Core unified compiler (5-pass)
├── server.py              # Web dashboard FastAPI
├── README.md              # Ringkasan proyek
├── README-ytc.md          # Dokumentasi ini
├── ai-youtube-editors-guide.md   # Panduan editor YouTube
├── youtube-content-plan.md      # Rencana konten
└── build/                 # Artefak kompilasi per topik (generated)
```

## Troubleshooting

- **`ytc.py --help` error modul tidak ditemukan** → pastikan venv aktif dan `pip install` sudah dijalankan.
- **Voiceover gagal** → periksa koneksi internet (`edge-tts` butuh akses ke server Microsoft). Pipeline tetap melanjutkan dengan placeholder.
- **MP4 hanya placeholder** → instal `ffmpeg`; pipeline tetap menghasilkan `voiceover.mp3` dan `index.html`.
- **Publish gagal** → pastikan `POSTIZ_API_URL` dan `POSTIZ_API_KEY` benar, lalu cek log di `manifest.json`.

## Lisensi

Bagian dari proyek `db_erp_sap`. Gunakan sesuai lisensi repositori induk.