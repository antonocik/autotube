#!/usr/bin/env python3
"""
AutoTube Compiler (ytc) - Web Dashboard (FastAPI)

Lightweight local web interface at http://localhost:8000 for:
  - Input topic + format (shorts 9:16 / long 16:9) + language
  - Real-time monitoring of each compilation pass
  - Video preview playback (output.mp4)
  - One-click "Publish to Postiz" button

Run: python server.py   (or: uvicorn server:app --reload --port 8000)
"""

import os
import sys
import json
import uuid
import shutil
import asyncio
import threading
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional

# Load environment
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

# Import ytc core
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ytc


# ─── Application Setup ───────────────────────────────────────────────────

app = FastAPI(
    title="AutoTube Compiler Dashboard",
    description="Web orchestrator for the ytc 5-pass compilation pipeline",
    version="1.0.0",
)

# In-memory job store (for demo/local use; not persisted across restarts)
JOBS: Dict[str, Dict[str, Any]] = {}

BUILD_ROOT = Path("./build")
BUILD_ROOT.mkdir(parents=True, exist_ok=True)


# ─── Helper Functions ────────────────────────────────────────────────────

def new_job(topic: str, format_type: str, lang: str, publish: bool, source_url: str = "") -> str:
    """Create a new job record and return its ID."""
    job_id = str(uuid.uuid4())
    slug = f"remix_{ytc.extract_video_id(source_url)[:12]}" if source_url else ytc.slugify(topic)
    JOBS[job_id] = {
        "id": job_id,
        "topic": topic,
        "slug": slug,
        "format": format_type,
        "lang": lang,
        "publish": publish,
        "mode": "remix" if source_url else "compile",
        "source_url": source_url,
        "status": "queued",  # queued | running | done | error
        "current_pass": 0,
        "passes": [
            {"num": 1, "name": "Research", "status": "pending"},
            {"num": 2, "name": "Strategy & Copywriting", "status": "pending"},
            {"num": 3, "name": "Humanizer", "status": "pending"},
            {"num": 4, "name": "Video Production", "status": "pending"},
            {"num": 5, "name": "Publication", "status": "pending"},
        ],
        "error": None,
        "logs": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "finished_at": None,
        "result": None,
    }
    return job_id


def log_job(job_id: str, message: str):
    """Append a log line to a job."""
    if job_id in JOBS:
        timestamp = datetime.now().strftime("%H:%M:%S")
        JOBS[job_id]["logs"].append(f"[{timestamp}] {message}")
        if len(JOBS[job_id]["logs"]) > 200:
            JOBS[job_id]["logs"] = JOBS[job_id]["logs"][-200:]


def set_pass_status(job_id: str, pass_num: int, status: str):
    """Update the status of a specific pass."""
    if job_id in JOBS and 1 <= pass_num <= 5:
        JOBS[job_id]["passes"][pass_num - 1]["status"] = status
        if status == "running":
            JOBS[job_id]["current_pass"] = pass_num


def run_pipeline(job_id: str):
    """
    Execute the 5-pass pipeline in a background thread.
    Mirrors ytc.py's main() but reports progress to JOBS.
    """
    job = JOBS.get(job_id)
    if not job:
        return
    
    topic = job["topic"]
    format_type = job["format"]
    lang = job["lang"]
    do_publish = job["publish"]
    slug = job["slug"]
    
    job["status"] = "running"
    log_job(job_id, f"Starting compilation: topic='{topic}', format={format_type}, lang={lang}")
    
    build_dir = BUILD_ROOT / slug
    build_dir.mkdir(parents=True, exist_ok=True)
    
    # Redirect stdout to capture ytc module logs
    class JobLogWriter:
        def __init__(self, job_id):
            self.job_id = job_id
            self.buffer = ""
        
        def write(self, s):
            self.buffer += s
            if "\n" in self.buffer:
                lines = self.buffer.split("\n")
                for line in lines[:-1]:
                    line = line.strip()
                    if line:
                        log_job(self.job_id, line)
                self.buffer = lines[-1]
        
        def flush(self):
            pass
    
    old_stdout = sys.stdout
    sys.stdout = JobLogWriter(job_id)
    
    try:
        # ── Pass 1 ──
        set_pass_status(job_id, 1, "running")
        log_job(job_id, "=== PASS 1: Research ===")
        research = ytc.pass1_research(topic)
        set_pass_status(job_id, 1, "done")
        
        # ── Pass 2 ──
        set_pass_status(job_id, 2, "running")
        log_job(job_id, "=== PASS 2: Strategy & Copywriting ===")
        ir = ytc.pass2_strategy(topic, research)
        ir.lang = lang
        set_pass_status(job_id, 2, "done")
        
        # ── Pass 3 ──
        set_pass_status(job_id, 3, "running")
        log_job(job_id, "=== PASS 3: Humanizer ===")
        humanized = ytc.pass3_humanizer(ir)
        set_pass_status(job_id, 3, "done")
        
        # ── Voiceover (part of pass 4) ──
        set_pass_status(job_id, 4, "running")
        log_job(job_id, "=== PASS 4: Video Production ===")
        voiceover_path = build_dir / "voiceover.mp3"
        if not voiceover_path.exists():
            log_job(job_id, "Generating voiceover with edge-tts...")
            asyncio.run(ytc.generate_voiceover(voiceover_path, humanized, lang))
        
        manifest = ytc.pass4_hyperframes(humanized, format_type)
        set_pass_status(job_id, 4, "done")
        
        # ── Pass 5 ──
        set_pass_status(job_id, 5, "running")
        log_job(job_id, "=== PASS 5: Publication ===")
        if do_publish:
            mp4_path = build_dir / "output.mp4"
            publication = ytc.pass5_publication(humanized, mp4_path, format_type, publish=True)
        else:
            log_job(job_id, "Publication skipped (publish=false)")
            publication = {"status": "skipped", "published": False}
        set_pass_status(job_id, 5, "done")
        
        # ── Finalize ──
        job["status"] = "done"
        job["finished_at"] = datetime.now(timezone.utc).isoformat()
        job["result"] = {
            "title": humanized.title,
            "description": humanized.description[:200] + "..." if len(humanized.description) > 200 else humanized.description,
            "scene_count": len(humanized.scenes),
            "publication_status": publication.get("status", "unknown"),
            "published": publication.get("published", False),
            "artifacts": [
                "01_research.json", "02_ir_storyboard.json", "03_optimized_ir.json",
                "voiceover.mp3", "index.html", "output.mp4", "manifest.json",
            ],
        }
        log_job(job_id, "=== Compilation COMPLETE ===")
        
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)
        job["finished_at"] = datetime.now(timezone.utc).isoformat()
        log_job(job_id, f"!!! ERROR: {e}")
        import traceback
        log_job(job_id, traceback.format_exc()[-500:])
    finally:
        sys.stdout = old_stdout


def run_remix_pipeline(job_id: str):
    """Remix a YouTube URL into fresh content, reporting progress to JOBS."""
    job = JOBS.get(job_id)
    if not job:
        return

    url = job["source_url"]
    format_type = job["format"]
    lang = job["lang"]
    do_publish = job["publish"]

    job["status"] = "running"
    log_job(job_id, f"Starting REMIX: source='{url}', format={format_type}, lang={lang}")

    class JobLogWriter:
        def __init__(self, job_id):
            self.job_id = job_id
            self.buffer = ""

        def write(self, s):
            self.buffer += s
            if "\n" in self.buffer:
                lines = self.buffer.split("\n")
                for line in lines[:-1]:
                    line = line.strip()
                    if line:
                        log_job(self.job_id, line)
                self.buffer = lines[-1]

        def flush(self):
            pass

    old_stdout = sys.stdout
    sys.stdout = JobLogWriter(job_id)

    try:
        set_pass_status(job_id, 1, "running")
        log_job(job_id, "=== PASS 0: Extract YouTube Source ===")
        source = ytc.extract_youtube_content(url)
        log_job(job_id, f"  Method: {source['method']} | Transcript: {len(source['transcript'])} chars")
        log_job(job_id, f"  Title: {source['title'][:90]}")

        log_job(job_id, "=== PASS 1: Distil Insights ===")
        insights = ytc.distill_insights(source)
        log_job(job_id, f"  {len(insights)} insights distilled")
        set_pass_status(job_id, 1, "done")

        set_pass_status(job_id, 2, "running")
        log_job(job_id, "=== PASS 2: Fresh Strategy & Copywriting ===")
        ir = ytc.build_fresh_ir(source, insights, lang, job["slug"])
        similarity = ytc.freshness_score(" ".join(insights), ir.naskah)
        log_job(job_id, f"  Fresh title: {ir.title[:80]}")
        log_job(job_id, f"  Overlap with source: {similarity:.1%} (target < 15%)")
        set_pass_status(job_id, 2, "done")

        set_pass_status(job_id, 3, "running")
        log_job(job_id, "=== PASS 3: Humanizer ===")
        humanized = ytc.pass3_humanizer(ir)
        set_pass_status(job_id, 3, "done")

        set_pass_status(job_id, 4, "running")
        log_job(job_id, "=== PASS 4: Video Production ===")
        build_dir = BUILD_ROOT / job["slug"]
        build_dir.mkdir(parents=True, exist_ok=True)
        voiceover_path = build_dir / "voiceover.mp3"
        if not voiceover_path.exists():
            asyncio.run(ytc.generate_voiceover(voiceover_path, humanized, lang))
        ytc.pass4_hyperframes(humanized, format_type)
        set_pass_status(job_id, 4, "done")

        set_pass_status(job_id, 5, "running")
        log_job(job_id, "=== PASS 5: Publication ===")
        mp4_path = build_dir / "output.mp4"
        if do_publish:
            publication = ytc.pass5_publication(humanized, mp4_path, format_type, publish=True)
        else:
            log_job(job_id, "Publication skipped")
            publication = {"status": "skipped", "published": False}
        set_pass_status(job_id, 5, "done")

        job["status"] = "done"
        job["finished_at"] = datetime.now(timezone.utc).isoformat()
        job["result"] = {
            "title": humanized.title,
            "description": humanized.description[:200] + "..." if len(humanized.description) > 200 else humanized.description,
            "scene_count": len(humanized.scenes),
            "publication_status": publication.get("status", "unknown"),
            "published": publication.get("published", False),
            "mode": "remix",
            "source_url": url,
            "freshness": round(1 - similarity, 4),
            "artifacts": [
                "00_source.json", "01_research.json", "02_ir_storyboard.json",
                "03_optimized_ir.json", "voiceover.mp3", "index.html",
                "output.mp4", "manifest.json",
            ],
        }
        log_job(job_id, f"=== REMIX COMPLETE · freshness {1 - similarity:.1%} ===")
    except Exception as e:
        job["status"] = "error"
        job["error"] = str(e)
        job["finished_at"] = datetime.now(timezone.utc).isoformat()
        log_job(job_id, f"!!! ERROR: {e}")
        import traceback
        log_job(job_id, traceback.format_exc()[-500:])
    finally:
        sys.stdout = old_stdout


# ─── HTML Dashboard ──────────────────────────────────────────────────────

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AutoTube Compiler (ytc) - Dashboard</title>
<style>
  :root {
    --bg: #0f1117;
    --panel: #181b24;
    --panel2: #1f2330;
    --border: #2a2f3d;
    --text: #e8eaf0;
    --muted: #9aa0b0;
    --accent: #6c8cff;
    --green: #3ddc84;
    --red: #ff5c7c;
    --yellow: #ffc857;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
    padding: 24px; max-width: 1200px; margin: 0 auto;
  }
  header { margin-bottom: 24px; }
  h1 { font-size: 1.6rem; }
  h1 span { color: var(--accent); }
  .subtitle { color: var(--muted); font-size: 0.9rem; margin-top: 4px; }
  .card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 12px; padding: 20px; margin-bottom: 16px;
  }
  .card h2 { font-size: 1rem; margin-bottom: 16px; color: var(--accent); }
  label { display: block; font-size: 0.85rem; color: var(--muted); margin-bottom: 6px; }
  input[type=text] {
    width: 100%; padding: 12px; background: var(--panel2);
    border: 1px solid var(--border); border-radius: 8px; color: var(--text);
    font-size: 1rem; outline: none;
  }
  input[type=text]:focus { border-color: var(--accent); }
  .row { display: flex; gap: 16px; flex-wrap: wrap; margin-top: 14px; }
  .field { flex: 1; min-width: 160px; }
  select {
    width: 100%; padding: 12px; background: var(--panel2);
    border: 1px solid var(--border); border-radius: 8px; color: var(--text);
    font-size: 0.95rem;
  }
  .checkbox { display: flex; align-items: center; gap: 8px; padding-top: 24px; }
  .checkbox input { width: 18px; height: 18px; accent-color: var(--accent); }
  .checkbox label { margin: 0; color: var(--text); }
  button {
    padding: 12px 24px; border: none; border-radius: 8px; font-size: 0.95rem;
    font-weight: 600; cursor: pointer; transition: opacity 0.2s;
  }
  button:hover { opacity: 0.85; }
  button:disabled { opacity: 0.4; cursor: not-allowed; }
  .btn-primary { background: var(--accent); color: #fff; }
  .btn-publish { background: var(--green); color: #06180d; }
  .btn-small { padding: 6px 12px; font-size: 0.8rem; }
  .actions { margin-top: 18px; display: flex; gap: 12px; }
  .passes { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; }
  .pass {
    background: var(--panel2); border: 1px solid var(--border);
    border-radius: 8px; padding: 12px; display: flex; align-items: center; gap: 10px;
  }
  .pass .num {
    width: 28px; height: 28px; border-radius: 50%; background: var(--border);
    display: flex; align-items: center; justify-content: center; font-size: 0.8rem; font-weight: bold;
  }
  .pass .info { flex: 1; }
  .pass .name { font-size: 0.85rem; font-weight: 600; }
  .pass .status { font-size: 0.7rem; color: var(--muted); text-transform: uppercase; }
  .pass.pending .num { background: var(--border); color: var(--muted); }
  .pass.running .num { background: var(--yellow); color: #000; animation: pulse 1s infinite; }
  .pass.running { border-color: var(--yellow); }
  .pass.done .num { background: var(--green); color: #06180d; }
  .pass.done { border-color: rgba(61, 220, 132, 0.4); }
  .pass.error .num { background: var(--red); color: #fff; }
  @keyframes pulse { 50% { opacity: 0.4; } }
  .progress-bar { height: 6px; background: var(--border); border-radius: 4px; margin: 14px 0; overflow: hidden; }
  .progress-bar .fill { height: 100%; background: var(--accent); width: 0%; transition: width 0.4s; }
  .log {
    background: #0a0c12; border: 1px solid var(--border); border-radius: 8px;
    padding: 12px; height: 200px; overflow-y: auto; font-family: 'Courier New', monospace;
    font-size: 0.78rem; color: #b8c0d0; white-space: pre-wrap; word-break: break-word;
  }
  .log .ok { color: var(--green); }
  .log .err { color: var(--red); }
  .grid-2 { display: grid; grid-template-columns: 1.4fr 1fr; gap: 16px; }
  @media (max-width: 800px) { .grid-2 { grid-template-columns: 1fr; } }
  .preview video { width: 100%; border-radius: 8px; background: #000; }
  .empty { color: var(--muted); text-align: center; padding: 32px; font-size: 0.9rem; }
  .result-item { display: flex; justify-content: space-between; padding: 6px 0; border-bottom: 1px solid var(--border); font-size: 0.85rem; }
  .result-item .k { color: var(--muted); }
  .badge { padding: 2px 8px; border-radius: 12px; font-size: 0.75rem; }
  .badge.ok { background: rgba(61,220,132,0.2); color: var(--green); }
  .badge.skip { background: rgba(154,160,176,0.2); color: var(--muted); }
  .hidden { display: none; }
  .spinner { display: inline-block; width: 12px; height: 12px; border: 2px solid var(--muted); border-top-color: var(--accent); border-radius: 50%; animation: spin 0.8s linear infinite; }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>
<header>
  <h1><span>AutoTube</span> Compiler (ytc) — Dashboard</h1>
  <div class="subtitle">Riset tren → Storyboard → Humanizer → Render MP4 → Publish YouTube via Postiz</div>
</header>

<div class="card">
  <h2>Kompilasi Baru</h2>
  <div class="field" style="margin-bottom:12px;">
    <label>Mode</label>
    <select id="mode" onchange="toggleMode()">
      <option value="compile">Topik Baru</option>
      <option value="remix">♻️ Remix Video YouTube → Konten Fresh</option>
    </select>
  </div>
  <input type="text" id="topic" placeholder="Masukkan topik video, mis. 'Rahasia AI di Tahun 2026'">
  <input type="text" id="source_url" class="hidden" placeholder="https://www.youtube.com/watch?v=...">
  <div class="row">
    <div class="field">
      <label>Format</label>
      <select id="format">
        <option value="shorts">Shorts (9:16)</option>
        <option value="long">Long (16:9)</option>
      </select>
    </div>
    <div class="field">
      <label>Bahasa Voiceover</label>
      <select id="lang">
        <option value="id">Indonesia</option>
        <option value="en">English</option>
      </select>
    </div>
    <div class="field">
      <div class="checkbox">
        <input type="checkbox" id="publish">
        <label for="publish">Publish ke Postiz setelah selesai</label>
      </div>
    </div>
  </div>
  <div class="actions">
    <button class="btn-primary" id="btn-compile" onclick="startJob()">🚀 Mulai Kompilasi</button>
    <button class="btn-small" onclick="loadBuilds()">🔄 Muat Daftar Build</button>
  </div>
</div>

<div class="card" id="progress-card">
  <h2>Progres Kompilasi <span id="job-id-label"></span></h2>
  <div class="passes" id="passes"></div>
  <div class="progress-bar"><div class="fill" id="progress-fill"></div></div>
  <div class="log" id="log-box">Menunggu kompilasi...</div>
</div>

<div class="grid-2">
  <div class="card preview">
    <h2>Pratinjau Video</h2>
    <div id="preview-area">
      <div class="empty">Video akan muncul di sini setelah kompilasi selesai.</div>
    </div>
    <div class="actions" id="publish-actions" style="display:none;">
      <button class="btn-publish" onclick="publishVideo()">📤 Publish to Postiz</button>
    </div>
  </div>
  <div class="card">
    <h2>Hasil Kompilasi</h2>
    <div id="result-area">
      <div class="empty">Belum ada hasil.</div>
    </div>
  </div>
</div>

<script>
let currentJobId = null;
let pollTimer = null;
let currentSlug = null;

function renderPasses(passes) {
  const container = document.getElementById('passes');
  container.innerHTML = passes.map(p => `
    <div class="pass ${p.status}">
      <div class="num">${p.num}</div>
      <div class="info">
        <div class="name">${p.name}</div>
        <div class="status">${p.status}</div>
      </div>
    </div>
  `).join('');
  const done = passes.filter(p => p.status === 'done').length;
  document.getElementById('progress-fill').style.width = (done / passes.length * 100) + '%';
}

function toggleMode() {
  const mode = document.getElementById('mode').value;
  document.getElementById('topic').classList.toggle('hidden', mode === 'remix');
  document.getElementById('source_url').classList.toggle('hidden', mode !== 'remix');
}

function startJob() {
  const mode = document.getElementById('mode').value;
  if (mode === 'remix') {
    startRemix();
  } else {
    startCompile();
  }
}

function startRemix() {
  const url = document.getElementById('source_url').value.trim();
  if (!url) { alert('Masukkan URL video YouTube!'); return; }
  const format = document.getElementById('format').value;
  const lang = document.getElementById('lang').value;
  const publish = document.getElementById('publish').checked;
  submitJob({source_url: url, format, lang, publish}, '/api/remix', url);
}

function startCompile() {
  const topic = document.getElementById('topic').value.trim();
  if (!topic) { alert('Masukkan topik video terlebih dahulu!'); return; }
  const format = document.getElementById('format').value;
  const lang = document.getElementById('lang').value;
  const publish = document.getElementById('publish').checked;
  submitJob({topic, format, lang, publish}, '/api/compile', topic);
}

function submitJob(body, endpoint, label) {
  
  document.getElementById('btn-compile').disabled = true;
  document.getElementById('btn-compile').innerHTML = '<span class="spinner"></span> Memproses...';
  document.getElementById('log-box').textContent = '';
  document.getElementById('preview-area').innerHTML = '<div class="empty">Rendering video...</div>';
  document.getElementById('publish-actions').style.display = 'none';
  document.getElementById('result-area').innerHTML = '<div class="empty">Memproses...</div>';
  
  fetch(endpoint, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body)
  })
  .then(r => r.json())
  .then(data => {
    if (data.error) throw new Error(data.error);
    currentJobId = data.job_id;
    currentSlug = data.slug;
    document.getElementById('job-id-label').textContent = '· ' + data.job_id.slice(0, 8);
    renderPasses(data.passes);
    pollTimer = setInterval(pollStatus, 700);
  })
  .catch(err => {
    alert('Error: ' + err.message);
    document.getElementById('btn-compile').disabled = false;
    document.getElementById('btn-compile').textContent = '🚀 Mulai Kompilasi';
  });
}

function pollStatus() {
  if (!currentJobId) return;
  fetch('/api/status/' + currentJobId)
    .then(r => r.json())
    .then(data => {
      renderPasses(data.passes);
      const logBox = document.getElementById('log-box');
      logBox.innerHTML = data.logs.map(l => {
        let cls = '';
        if (l.includes('ERROR') || l.includes('❌')) cls = 'err';
        else if (l.includes('COMPLETE') || l.includes('✅')) cls = 'ok';
        return `<div class="${cls}">${escapeHtml(l)}</div>`;
      }).join('');
      logBox.scrollTop = logBox.scrollHeight;
      
      if (data.status === 'done' || data.status === 'error') {
        clearInterval(pollTimer);
        document.getElementById('btn-compile').disabled = false;
        document.getElementById('btn-compile').textContent = '🚀 Mulai Kompilasi';
        if (data.status === 'error') {
          document.getElementById('result-area').innerHTML = '<div class="empty" style="color:var(--red)">Error: ' + escapeHtml(data.error || 'unknown') + '</div>';
          return;
        }
        showResult(data.result);
        showPreview(currentSlug);
      }
    });
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

function showResult(r) {
  if (!r) return;
  const pubBadge = r.published
    ? '<span class="badge ok">Published</span>'
    : '<span class="badge skip">' + escapeHtml(r.publication_status || 'skipped') + '</span>';
  document.getElementById('result-area').innerHTML = `
    <div class="result-item"><span class="k">Judul</span><span>${escapeHtml(r.title)}</span></div>
    <div class="result-item"><span class="k">Jumlah Scene</span><span>${r.scene_count}</span></div>
    <div class="result-item"><span class="k">Status Publish</span>${pubBadge}</div>
    <div class="result-item"><span class="k">Deskripsi</span><span style="max-width:60%;text-align:right">${escapeHtml(r.description)}</span></div>
  `;
  if (!r.published) {
    document.getElementById('publish-actions').style.display = 'flex';
  }
}

function showPreview(slug) {
  const url = '/api/preview/' + encodeURIComponent(slug) + '?t=' + Date.now();
  document.getElementById('preview-area').innerHTML =
    `<video controls autoplay loop muted playsinline><source src="${url}" type="video/mp4">Browser tidak mendukung video.</video>`;
}

function publishVideo() {
  if (!currentSlug) { alert('Tidak ada video untuk dipublish.'); return; }
  const btn = document.querySelector('.btn-publish');
  btn.disabled = true;
  btn.textContent = '⏳ Publishing...';
  fetch('/api/publish/' + encodeURIComponent(currentSlug), {method: 'POST'})
    .then(r => r.json())
    .then(data => {
      if (data.published) {
        btn.textContent = '✅ Published!';
        const badge = document.querySelector('.badge');
        if (badge) { badge.className = 'badge ok'; badge.textContent = 'Published'; }
      } else {
        btn.disabled = false;
        btn.textContent = '📤 Publish to Postiz';
        alert('Publish gagal: ' + (data.error || data.status || 'unknown'));
      }
    })
    .catch(err => {
      btn.disabled = false;
      btn.textContent = '📤 Publish to Postiz';
      alert('Error: ' + err.message);
    });
}

function loadBuilds() {
  fetch('/api/builds')
    .then(r => r.json())
    .then(data => {
      console.log('Builds:', data.builds);
      if (data.builds && data.builds.length) {
        const first = data.builds[0];
        currentSlug = first.slug;
        document.getElementById('topic').value = first.topic || '';
        showPreview(first.slug);
      }
    });
}

// Load existing build on startup
loadBuilds();
</script>
</body>
</html>
"""


# ─── Routes ──────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index():
    """Serve the dashboard HTML."""
    return DASHBOARD_HTML


@app.post("/api/compile")
async def api_compile(request: Request, background_tasks: BackgroundTasks):
    """Start a new compilation job."""
    body = await request.json()
    topic = body.get("topic", "").strip()
    format_type = body.get("format", "shorts")
    lang = body.get("lang", "id")
    publish = body.get("publish", False)
    
    if not topic:
        raise HTTPException(status_code=400, detail="Topic is required")
    if format_type not in ("shorts", "long"):
        raise HTTPException(status_code=400, detail="Invalid format")
    if lang not in ("id", "en"):
        raise HTTPException(status_code=400, detail="Invalid language")
    
    job_id = new_job(topic, format_type, lang, publish)
    job = JOBS[job_id]
    
    # Run pipeline in a daemon thread so the event loop stays responsive
    thread = threading.Thread(target=run_pipeline, args=(job_id,), daemon=True)
    thread.start()
    
    return JSONResponse({
        "job_id": job_id,
        "slug": job["slug"],
        "status": job["status"],
        "passes": job["passes"],
    })


@app.post("/api/remix")
async def api_remix(request: Request, background_tasks: BackgroundTasks):
    """Start a remix job: extract a YouTube video and rebuild it as fresh content."""
    body = await request.json()
    source_url = body.get("source_url", "").strip()
    format_type = body.get("format", "shorts")
    lang = body.get("lang", "id")
    publish = body.get("publish", False)

    if not source_url:
        raise HTTPException(status_code=400, detail="source_url is required")
    if format_type not in ("shorts", "long"):
        raise HTTPException(status_code=400, detail="Invalid format")
    if lang not in ("id", "en"):
        raise HTTPException(status_code=400, detail="Invalid language")

    topic = f"Remix: {ytc.extract_video_id(source_url)}"
    job_id = new_job(topic, format_type, lang, publish, source_url=source_url)
    job = JOBS[job_id]

    thread = threading.Thread(target=run_remix_pipeline, args=(job_id,), daemon=True)
    thread.start()

    return JSONResponse({
        "job_id": job_id,
        "slug": job["slug"],
        "status": job["status"],
        "mode": "remix",
        "passes": job["passes"],
    })


@app.get("/api/status/{job_id}")
async def api_status(job_id: str):
    """Get the current status of a job (for polling)."""
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JSONResponse({
        "id": job["id"],
        "status": job["status"],
        "current_pass": job["current_pass"],
        "passes": job["passes"],
        "logs": job["logs"],
        "error": job["error"],
        "result": job["result"],
        "finished_at": job["finished_at"],
    })


@app.get("/api/builds")
async def api_builds():
    """List all available builds on disk."""
    builds = []
    if BUILD_ROOT.exists():
        for d in sorted(BUILD_ROOT.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if d.is_dir():
                manifest_path = d / "manifest.json"
                topic = d.name
                if manifest_path.exists():
                    try:
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            m = json.load(f)
                        topic = m.get("topic", topic)
                    except Exception:
                        pass
                builds.append({
                    "slug": d.name,
                    "topic": topic,
                    "path": str(d),
                    "has_video": (d / "output.mp4").exists(),
                    "has_voiceover": (d / "voiceover.mp3").exists(),
                })
    return JSONResponse({"builds": builds})


@app.get("/api/preview/{slug}")
async def api_preview(slug: str):
    """Serve the output.mp4 for preview."""
    # Sanitize slug to prevent path traversal
    slug = os.path.basename(slug)
    mp4_path = BUILD_ROOT / slug / "output.mp4"
    if not mp4_path.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(
        str(mp4_path),
        media_type="video/mp4",
        filename=f"{slug}.mp4",
    )


@app.get("/api/preview-voice/{slug}")
async def api_preview_voice(slug: str):
    """Serve the voiceover.mp3 for audio preview."""
    slug = os.path.basename(slug)
    mp3_path = BUILD_ROOT / slug / "voiceover.mp3"
    if not mp3_path.exists():
        raise HTTPException(status_code=404, detail="Voiceover not found")
    return FileResponse(
        str(mp3_path),
        media_type="audio/mpeg",
        filename=f"{slug}-voiceover.mp3",
    )


@app.post("/api/publish/{slug}")
async def api_publish(slug: str):
    """Publish an existing build's video to YouTube via Postiz."""
    slug = os.path.basename(slug)
    build_dir = BUILD_ROOT / slug
    mp4_path = build_dir / "output.mp4"
    manifest_path = build_dir / "manifest.json"
    
    if not mp4_path.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    
    # Reconstruct IR from manifest / optimized IR for publishing
    optimized_path = build_dir / "03_optimized_ir.json"
    title = slug
    description = ""
    focus_keyword = ""
    format_type = "shorts"
    
    if optimized_path.exists():
        try:
            with open(optimized_path, "r", encoding="utf-8") as f:
                opt = json.load(f)
            title = opt.get("title", slug)
            description = opt.get("description", "")
            focus_keyword = opt.get("focus_keyword", "")
        except Exception:
            pass
    
    if manifest_path.exists():
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                m = json.load(f)
            format_type = m.get("format", "shorts")
            title = m.get("topic", title)
        except Exception:
            pass
    
    # Build a minimal IR-compatible object for the publish call
    class PublishIR:
        def __init__(self, title, description, focus_keyword):
            self.title = title
            self.description = description
            self.focus_keyword = focus_keyword
    
    publish_ir = PublishIR(title, description, focus_keyword)
    
    # Call the publication pass
    result = ytc.pass5_publication(publish_ir, mp4_path, format_type, publish=True)
    
    return JSONResponse({
        "slug": slug,
        **result,
    })


@app.get("/api/health")
async def api_health():
    """Health check endpoint."""
    return JSONResponse({
        "status": "ok",
        "app": "AutoTube Compiler Dashboard",
        "jobs": len(JOBS),
        "builds": len(list(BUILD_ROOT.glob("*"))) if BUILD_ROOT.exists() else 0,
    })


# ─── Entry Point ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    print("=" * 60)
    print("AutoTube Compiler (ytc) - Web Dashboard")
    print(f"Open http://localhost:{port}")
    print("=" * 60)
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")