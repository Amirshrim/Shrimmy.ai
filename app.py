"""
app.py — Clip It Pro: Commercial SaaS Podcast Highlights Dashboard
Light-mode, clean professional UI.
"""

import os
import json
import time
import shutil
import datetime

import streamlit as st
from dotenv import load_dotenv

from modules.downloader  import download_from_google_drive, save_uploaded_file
from modules.transcriber import transcribe, format_transcript_for_llm
from modules.analyzer    import analyze_transcript
from modules.editor      import cut_clips

# ─────────────────────────────────────────────
#  Config
# ─────────────────────────────────────────────

load_dotenv()

st.set_page_config(
    page_title="Clip It Pro — AI Podcast Highlights",
    page_icon="✂️",
    layout="wide",
    initial_sidebar_state="expanded",
)

_TMP_BASE   = "/tmp/clipitpro"
TEMP_DIR    = f"{_TMP_BASE}/temp"
OUTPUT_DIR  = f"{_TMP_BASE}/output"
EXPORTS_DIR = f"{_TMP_BASE}/exports"

# ─────────────────────────────────────────────
#  Light-mode SaaS CSS  (full Streamlit override)
# ─────────────────────────────────────────────

st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">

<style>
/* ── Base ──────────────────────────────────── */
*, *::before, *::after { box-sizing: border-box; }

html, body, [class*="css"],
.stApp, .stApp > div,
div[data-testid="stAppViewContainer"],
div[data-testid="stVerticalBlock"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    background-color: #f5f6ff !important;
    color: #1a1a2e !important;
}

/* Main content area */
.block-container {
    padding: 1.5rem 2rem 4rem !important;
    max-width: 1200px !important;
    background: transparent !important;
}

/* ── Sidebar ───────────────────────────────── */
[data-testid="stSidebar"] {
    background: #eeeeff !important;
    border-right: 1px solid rgba(124,58,237,0.18) !important;
}
[data-testid="stSidebar"] * { color: #3b3b5c !important; }
[data-testid="stSidebar"] .stButton button {
    background: rgba(124,58,237,0.08) !important;
    border: 1px solid rgba(124,58,237,0.3) !important;
    color: #5b21b6 !important;
    border-radius: 10px !important;
}
[data-testid="stSidebar"] .stButton button:hover {
    background: rgba(124,58,237,0.18) !important;
    border-color: #7c3aed !important;
    color: #4c1d95 !important;
}

/* ── Tabs ──────────────────────────────────── */
div[data-testid="stTabs"] button {
    color: #6b7280 !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    border-radius: 10px 10px 0 0 !important;
    background: transparent !important;
}
div[data-testid="stTabs"] button[aria-selected="true"] {
    color: #7c3aed !important;
    border-bottom: 2px solid #7c3aed !important;
}
div[data-baseweb="tab-highlight"] { background: #7c3aed !important; }

/* ── Inputs ────────────────────────────────── */
input, textarea, [data-baseweb="input"] input,
div[data-baseweb="textarea"] textarea {
    background: #ffffff !important;
    border: 1.5px solid rgba(124,58,237,0.25) !important;
    border-radius: 12px !important;
    color: #1a1a2e !important;
    font-family: 'Inter', sans-serif !important;
}
input:focus, textarea:focus {
    border-color: #7c3aed !important;
    box-shadow: 0 0 0 3px rgba(124,58,237,0.12) !important;
}
input::placeholder, textarea::placeholder { color: #9ca3af !important; }

/* ── File uploader ─────────────────────────── */
[data-testid="stFileUploader"] {
    background: rgba(124,58,237,0.04) !important;
    border: 2px dashed rgba(124,58,237,0.3) !important;
    border-radius: 15px !important;
    padding: 1rem !important;
}

/* ── Primary buttons ───────────────────────── */
.stButton > button[kind="primary"],
button[data-testid="baseButton-primary"] {
    background: linear-gradient(135deg, #7c3aed, #5b21b6) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    letter-spacing: 0.3px !important;
    box-shadow: 0 4px 20px rgba(124,58,237,0.3) !important;
    transition: all 0.2s !important;
}
.stButton > button[kind="primary"]:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 28px rgba(124,58,237,0.45) !important;
}

/* Secondary buttons */
.stButton > button[kind="secondary"],
button[data-testid="baseButton-secondary"] {
    background: rgba(124,58,237,0.07) !important;
    border: 1.5px solid rgba(124,58,237,0.35) !important;
    color: #7c3aed !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
}
.stButton > button[kind="secondary"]:hover {
    background: rgba(124,58,237,0.14) !important;
    color: #5b21b6 !important;
}

/* Download buttons */
[data-testid="stDownloadButton"] button {
    background: linear-gradient(135deg, #059669, #047857) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    box-shadow: 0 4px 16px rgba(5,150,105,0.25) !important;
}

/* ── Expanders ─────────────────────────────── */
[data-testid="stExpander"] {
    background: #ffffff !important;
    border: 1px solid rgba(124,58,237,0.15) !important;
    border-radius: 15px !important;
}

/* ── Metrics ───────────────────────────────── */
[data-testid="stMetric"] {
    background: #ffffff !important;
    border: 1px solid rgba(124,58,237,0.15) !important;
    border-radius: 15px !important;
    padding: 1rem !important;
}
[data-testid="stMetricValue"] { color: #7c3aed !important; }
[data-testid="stMetricLabel"] { color: #6b7280 !important; }

/* ── Alerts / info ─────────────────────────── */
[data-testid="stAlert"] {
    border-radius: 12px !important;
    border: none !important;
}
.stInfo    { background: rgba(6,182,212,0.08) !important;  border-left: 3px solid #06b6d4 !important; }
.stSuccess { background: rgba(16,185,129,0.08) !important; border-left: 3px solid #10b981 !important; }
.stWarning { background: rgba(245,158,11,0.08) !important; border-left: 3px solid #f59e0b !important; }
.stError   { background: rgba(239,68,68,0.08) !important;  border-left: 3px solid #ef4444 !important; }

/* ── Progress bar ──────────────────────────── */
[data-testid="stProgressBar"] > div { border-radius: 99px !important; background: #e5e7eb !important; }
[data-testid="stProgressBar"] > div > div { background: linear-gradient(90deg,#7c3aed,#06b6d4) !important; border-radius: 99px !important; }

/* ── Divider ───────────────────────────────── */
hr { border-color: rgba(124,58,237,0.15) !important; }

/* ── Video player ──────────────────────────── */
video { border-radius: 12px !important; }

/* ── Select box ────────────────────────────── */
[data-baseweb="select"] > div {
    background: #ffffff !important;
    border: 1.5px solid rgba(124,58,237,0.25) !important;
    border-radius: 12px !important;
    color: #1a1a2e !important;
}

/* ── Slider ────────────────────────────────── */
[data-testid="stSlider"] [data-baseweb="slider"] [data-testid="stTickBarMin"],
[data-testid="stSlider"] [data-baseweb="slider"] [data-testid="stTickBarMax"] {
    color: #6b7280 !important;
}

/* ═══════════════════════════════════════════ */
/*  Custom component styles                    */
/* ═══════════════════════════════════════════ */

/* ── Top nav bar ───────────────────────────── */
.topnav {
    display: flex; align-items: center; justify-content: space-between;
    padding: 0.75rem 1.5rem;
    background: rgba(255,255,255,0.92);
    border: 1px solid rgba(124,58,237,0.15);
    border-radius: 15px;
    margin-bottom: 1.8rem;
    backdrop-filter: blur(12px);
    box-shadow: 0 4px 20px rgba(124,58,237,0.08);
}
.topnav-logo {
    font-size: 1.4rem; font-weight: 900; letter-spacing: -0.5px;
    background: linear-gradient(135deg, #7c3aed, #06b6d4);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.topnav-pro {
    background: linear-gradient(135deg, #f59e0b, #ef4444);
    color: #fff; font-size: 0.65rem; font-weight: 800;
    padding: 0.15rem 0.5rem; border-radius: 6px; margin-left: 0.4rem;
    text-transform: uppercase; letter-spacing: 1px;
    vertical-align: middle;
}
.topnav-links { display: flex; gap: 1.5rem; align-items: center; }
.topnav-link  { color: #6b7280; font-size: 0.85rem; font-weight: 500;
    text-decoration: none; cursor: pointer;
    transition: color 0.2s; }
.topnav-link:hover { color: #7c3aed; }

/* ── Hero section ──────────────────────────── */
.hero {
    text-align: center;
    padding: 3.5rem 2rem 3rem;
    background: radial-gradient(ellipse at 50% 0%, rgba(124,58,237,0.10) 0%, transparent 70%);
    border: 1px solid rgba(124,58,237,0.12);
    border-radius: 20px;
    margin-bottom: 2rem;
    background-color: #ffffff;
}
.hero-badge {
    display: inline-block;
    background: rgba(124,58,237,0.10);
    border: 1px solid rgba(124,58,237,0.3);
    color: #7c3aed; font-size: 0.78rem; font-weight: 700;
    padding: 0.3rem 0.9rem; border-radius: 99px; margin-bottom: 1.2rem;
    letter-spacing: 0.5px;
}
.hero h1 {
    font-size: 3rem; font-weight: 900; line-height: 1.15;
    background: linear-gradient(135deg, #1a1a2e 30%, #7c3aed 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    margin: 0 0 1rem;
}
.hero p {
    font-size: 1.1rem; color: #6b7280; max-width: 520px;
    margin: 0 auto 2rem; line-height: 1.65;
}
.hero-steps {
    display: flex; justify-content: center; gap: 1.5rem;
    flex-wrap: wrap; margin-top: 0.5rem;
}
.hero-step {
    background: rgba(124,58,237,0.05);
    border: 1px solid rgba(124,58,237,0.12);
    border-radius: 12px; padding: 0.6rem 1.1rem;
    font-size: 0.82rem; color: #6b7280; font-weight: 500;
}
.hero-step span { color: #7c3aed; font-weight: 700; }

/* ── Clip card ─────────────────────────────── */
.clip-card {
    background: #ffffff;
    border: 1px solid rgba(124,58,237,0.15);
    border-radius: 20px;
    padding: 1.6rem 1.8rem;
    margin-bottom: 1.6rem;
    box-shadow: 0 4px 20px rgba(124,58,237,0.07), 0 1px 4px rgba(0,0,0,0.04);
    transition: border-color 0.25s, box-shadow 0.25s;
}
.clip-card:hover {
    border-color: rgba(124,58,237,0.35);
    box-shadow: 0 8px 32px rgba(124,58,237,0.13), 0 2px 8px rgba(0,0,0,0.06);
}
.card-top {
    display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.7rem;
}
.rank-pill {
    background: linear-gradient(135deg,#7c3aed,#5b21b6);
    color: #fff; font-size: 0.72rem; font-weight: 800;
    padding: 0.25rem 0.7rem; border-radius: 99px;
    white-space: nowrap;
}
.viral-badge-high   { background: rgba(239,68,68,0.10);  color:#dc2626; border:1px solid rgba(239,68,68,0.25);  font-size:0.72rem; font-weight:700; padding:0.2rem 0.65rem; border-radius:99px; }
.viral-badge-medium { background: rgba(245,158,11,0.10); color:#d97706; border:1px solid rgba(245,158,11,0.25); font-size:0.72rem; font-weight:700; padding:0.2rem 0.65rem; border-radius:99px; }
.viral-badge-good   { background: rgba(16,185,129,0.10); color:#059669; border:1px solid rgba(16,185,129,0.25); font-size:0.72rem; font-weight:700; padding:0.2rem 0.65rem; border-radius:99px; }
.platform-tag {
    background: rgba(6,182,212,0.08); color:#0891b2;
    border: 1px solid rgba(6,182,212,0.2);
    font-size:0.7rem; font-weight:600; padding:0.18rem 0.55rem; border-radius:99px;
}
.card-headline {
    font-size: 1.3rem; font-weight: 800; color: #1a1a2e;
    line-height: 1.3; margin: 0.4rem 0 0.5rem;
}
.card-meta { font-size: 0.8rem; color: #9ca3af; margin-bottom: 1.2rem; }

/* ── Quote block ───────────────────────────── */
.quote-block {
    border-left: 3px solid #7c3aed;
    background: rgba(124,58,237,0.05);
    padding: 0.8rem 1.1rem;
    border-radius: 0 12px 12px 0;
    font-style: italic;
    color: #4b5563;
    font-size: 0.93rem;
    line-height: 1.6;
    margin: 0 0 1rem;
}

/* ── Article box ───────────────────────────── */
.article-box {
    background: #f9fafb;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    padding: 1rem 1.2rem;
    font-size: 0.91rem;
    line-height: 1.7;
    color: #374151;
}

/* ── Copy button ───────────────────────────── */
.copy-btn {
    display: inline-flex; align-items: center; gap: 0.4rem;
    background: rgba(124,58,237,0.08);
    border: 1px solid rgba(124,58,237,0.25);
    color: #7c3aed; font-size: 0.78rem; font-weight: 600;
    padding: 0.35rem 0.85rem; border-radius: 99px;
    cursor: pointer; transition: all 0.2s;
    font-family: 'Inter', sans-serif;
    margin-top: 0.6rem;
}
.copy-btn:hover { background: rgba(124,58,237,0.16); color: #5b21b6; }

/* ── Missing clip warning ──────────────────── */
.missing-clip {
    background: rgba(245,158,11,0.07);
    border: 1px solid rgba(245,158,11,0.25);
    border-radius: 12px;
    padding: 1rem 1.2rem;
    color: #b45309; font-size: 0.88rem;
}

/* ── Download success ──────────────────────── */
.dl-success {
    background: rgba(16,185,129,0.08);
    border: 1px solid rgba(16,185,129,0.25);
    border-radius: 10px; padding: 0.45rem 0.9rem;
    color: #059669; font-size: 0.82rem; font-weight: 600;
    text-align: center; margin-top: 0.5rem;
}

/* ── Step tracker ──────────────────────────── */
.step-pill {
    display: inline-flex; align-items: center; gap: 0.4rem;
    background: #f3f4f6;
    border: 1px solid #e5e7eb;
    color: #6b7280; font-size: 0.78rem; font-weight: 600;
    padding: 0.35rem 0.9rem; border-radius: 99px; margin: 0.2rem;
}
.step-pill.active {
    background: rgba(124,58,237,0.12);
    border-color: #7c3aed; color: #7c3aed;
    box-shadow: 0 0 10px rgba(124,58,237,0.15);
}
.step-pill.done {
    background: rgba(16,185,129,0.10);
    border-color: rgba(16,185,129,0.3); color: #059669;
}

/* ── Loading animation ─────────────────────── */
.loader-wrap {
    display: flex; flex-direction: column;
    align-items: center; justify-content: center;
    padding: 2rem 1rem; gap: 1.2rem;
}
.loader-dots { display: flex; gap: 0.5rem; }
.loader-dot {
    width: 10px; height: 10px; border-radius: 50%;
    background: #7c3aed;
    animation: pulse-dot 1.4s ease-in-out infinite;
}
.loader-dot:nth-child(2) { animation-delay: 0.2s; background: #a78bfa; }
.loader-dot:nth-child(3) { animation-delay: 0.4s; background: #06b6d4; }
@keyframes pulse-dot {
    0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
    40%           { transform: scale(1.1); opacity: 1; }
}
.loader-ring {
    width: 52px; height: 52px; border-radius: 50%;
    border: 3px solid rgba(124,58,237,0.12);
    border-top: 3px solid #7c3aed;
    animation: spin 0.9s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
.loader-label {
    font-size: 1rem; font-weight: 600; color: #7c3aed; letter-spacing: 0.3px;
}
.loader-sub { font-size: 0.82rem; color: #9ca3af; }

/* ── Victory banner ────────────────────────── */
.victory {
    background: linear-gradient(135deg,rgba(124,58,237,0.08),rgba(6,182,212,0.06));
    border: 1px solid rgba(124,58,237,0.2);
    border-radius: 20px; padding: 1.6rem 2rem;
    text-align: center; margin-bottom: 1.8rem;
    background-color: #ffffff;
}
.victory h2 { font-size:1.7rem; font-weight:900; color:#1a1a2e; margin:0; }
.victory p  { color:#6b7280; margin:0.4rem 0 0; font-size:0.93rem; }

/* ── Stats bar ─────────────────────────────── */
.stats-bar {
    display: grid; grid-template-columns: repeat(3, 1fr);
    gap: 1rem; margin-bottom: 1.8rem;
}
.stat-card {
    background: #ffffff;
    border: 1px solid rgba(124,58,237,0.12);
    border-radius: 15px; padding: 1.1rem 1.3rem;
    text-align: center;
    box-shadow: 0 2px 12px rgba(124,58,237,0.06);
}
.stat-val { font-size: 1.8rem; font-weight: 900; color: #7c3aed; line-height: 1; }
.stat-lbl { font-size: 0.75rem; color: #9ca3af; margin-top: 0.3rem; font-weight: 500; }

/* ── Credits widget ────────────────────────── */
.credits-card {
    background: linear-gradient(135deg, rgba(124,58,237,0.08), rgba(6,182,212,0.05));
    border: 1px solid rgba(124,58,237,0.2);
    border-radius: 15px; padding: 1rem 1.1rem; margin-bottom: 0.8rem;
}
.credits-label  { font-size: 0.72rem; color: #6b7280; font-weight: 600;
    text-transform: uppercase; letter-spacing: 0.8px; margin-bottom: 0.4rem; }
.credits-val    { font-size: 1.4rem; font-weight: 900; color: #7c3aed; }
.credits-sub    { font-size: 0.72rem; color: #9ca3af; margin-top: 0.2rem; }
.credits-bar-bg { background: rgba(124,58,237,0.1); border-radius:99px;
    height: 5px; margin-top: 0.6rem; overflow: hidden; }
.credits-bar-fg { background: linear-gradient(90deg,#7c3aed,#06b6d4);
    border-radius:99px; height: 100%; }

/* ── History item ──────────────────────────── */
.hist-item {
    background: #ffffff;
    border: 1px solid rgba(124,58,237,0.12);
    border-radius: 12px; padding: 0.65rem 0.85rem; margin-bottom: 0.5rem;
    box-shadow: 0 1px 6px rgba(124,58,237,0.06);
}
.hist-name { font-size: 0.82rem; font-weight: 700; color: #1a1a2e;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hist-meta { font-size: 0.72rem; color: #9ca3af; margin-top: 0.2rem; }
.hist-clips { font-size: 0.72rem; color: #7c3aed; font-weight: 600; }

/* ── Footer ────────────────────────────────── */
.footer {
    border-top: 1px solid rgba(124,58,237,0.12);
    padding: 2rem 0 1rem;
    text-align: center;
    margin-top: 3rem;
}
.footer-links { display:flex; justify-content:center; gap:2rem; margin-bottom:0.75rem; flex-wrap:wrap; }
.footer-link  { color: #9ca3af; font-size: 0.8rem; text-decoration: none;
    transition: color 0.2s; cursor: pointer; }
.footer-link:hover { color: #7c3aed; }
.footer-copy  { font-size: 0.72rem; color: #d1d5db; }

/* ── Scrollbar ─────────────────────────────── */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: #f5f6ff; }
::-webkit-scrollbar-thumb { background: #c4b5fd; border-radius: 99px; }
::-webkit-scrollbar-thumb:hover { background: #7c3aed; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
#  Session state
# ─────────────────────────────────────────────

def _init_state():
    defaults = {
        "stage": "idle", "source_path": None, "transcript": None,
        "highlights": None, "clips": None, "error": None,
        "downloaded": set(), "loaded_session": None,
        "_drive_url": None, "_resume": None, "_uploaded": None,
        "runs_this_session": 0, "mins_processed": 0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()

# ─────────────────────────────────────────────
#  Export helpers
# ─────────────────────────────────────────────

def save_export(clips, transcript, source_name):
    ts     = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    safe   = "".join(c if c.isalnum() or c in "-_." else "_"
                     for c in os.path.splitext(source_name)[0])[:40]
    folder = os.path.join(EXPORTS_DIR, f"{ts}_{safe}")
    clips_d = os.path.join(folder, "clips")
    os.makedirs(clips_d, exist_ok=True)
    for h in clips:
        src = h.get("clip_path")
        if src and os.path.exists(src):
            shutil.copy2(src, os.path.join(clips_d, os.path.basename(src)))
    session = {
        "timestamp": ts, "source_name": source_name,
        "duration_s": transcript.get("duration", 0),
        "word_count": len(transcript.get("text", "").split()),
        "transcript_text": transcript.get("text", ""),
        "highlights": [{k: v for k, v in h.items() if k != "clip_path"} for h in clips],
    }
    with open(os.path.join(folder, "session.json"), "w") as f:
        json.dump(session, f, indent=2)
    return folder


def list_exports():
    if not os.path.exists(EXPORTS_DIR):
        return []
    runs = []
    for name in sorted(os.listdir(EXPORTS_DIR), reverse=True):
        folder = os.path.join(EXPORTS_DIR, name)
        sfile  = os.path.join(folder, "session.json")
        if os.path.isdir(folder) and os.path.exists(sfile):
            try:
                with open(sfile) as f:
                    meta = json.load(f)
                runs.append({
                    "folder": folder, "name": name,
                    "timestamp":    meta.get("timestamp", name[:19]),
                    "source_name":  meta.get("source_name", "Unknown"),
                    "duration_s":   meta.get("duration_s", 0),
                    "n_highlights": len(meta.get("highlights", [])),
                })
            except Exception:
                pass
    return runs


def load_export(folder):
    with open(os.path.join(folder, "session.json")) as f:
        session = json.load(f)
    clips_d = os.path.join(folder, "clips")
    for h in session.get("highlights", []):
        stored = h.get("clip_path", "") or ""
        fname  = os.path.basename(stored)
        if fname and os.path.exists(os.path.join(clips_d, fname)):
            h["clip_path"] = os.path.join(clips_d, fname)
        else:
            rank  = h.get("rank", 0)
            found = [os.path.join(clips_d, f) for f in os.listdir(clips_d)
                     if f.startswith(f"{rank:02d}_")] if os.path.isdir(clips_d) else []
            h["clip_path"] = found[0] if found else None
    return session

# ─────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────

def viral_badge(rank):
    if rank <= 2:
        return "<span class='viral-badge-high'>🔥 Viral: Explosive</span>"
    elif rank <= 4:
        return "<span class='viral-badge-medium'>⚡ Viral: High</span>"
    else:
        return "<span class='viral-badge-good'>📈 Viral: Strong</span>"


def copy_button(text, key):
    """Inject a JS copy-to-clipboard button."""
    safe = text.replace("`", "'").replace('"', '&quot;').replace("\n", "\\n")
    st.markdown(f"""
    <button class="copy-btn" onclick="
        (function(){{
            var t='{safe}';
            if(navigator.clipboard){{navigator.clipboard.writeText(t);}}
            else{{var e=document.createElement('textarea');e.value=t;
                  document.body.appendChild(e);e.select();
                  document.execCommand('copy');document.body.removeChild(e);}}
            this.innerHTML='✅ &nbsp;Copied!';
            var b=this;setTimeout(function(){{b.innerHTML='📋 &nbsp;Copy Article';}},2200);
        }}).call(this)">
        📋 &nbsp;Copy Article
    </button>
    """, unsafe_allow_html=True)

# ─────────────────────────────────────────────
#  Top navigation bar
# ─────────────────────────────────────────────

exports_all = list_exports()
n_runs = len(exports_all)

st.markdown(f"""
<div class="topnav">
    <div>
        <span class="topnav-logo">✂️ Clip It</span>
        <span class="topnav-pro">PRO</span>
    </div>
    <div class="topnav-links">
        <span class="topnav-link">Dashboard</span>
        <span class="topnav-link">History ({n_runs})</span>
        <span class="topnav-link">Docs</span>
    </div>
</div>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
#  Sidebar
# ─────────────────────────────────────────────

with st.sidebar:
    st.markdown("### ✂️ Clip It Pro")

    # Credits widget
    runs_done = st.session_state.runs_this_session
    mins_proc = st.session_state.mins_processed
    st.markdown(f"""
    <div class="credits-card">
        <div class="credits-label">⚡ Session Usage</div>
        <div class="credits-val">{runs_done} run{'s' if runs_done!=1 else ''}</div>
        <div class="credits-sub">{mins_proc:.0f} minutes of audio processed</div>
        <div class="credits-bar-bg">
            <div class="credits-bar-fg" style="width:{min(runs_done*15,100)}%"></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Try st.secrets first (Streamlit Cloud), then fall back to .env / environment variable
    try:
        openai_key = st.secrets["OPENAI_API_KEY"]
    except (KeyError, FileNotFoundError):
        openai_key = os.getenv("OPENAI_API_KEY", "")

    st.divider()

    # Settings
    with st.expander("🎬 Clip Settings", expanded=False):
        num_highlights = st.select_slider("Clips to generate", options=[5,6,7], value=6)
        clip_padding   = st.slider("Buffer around clips", 0.0, 3.0, 0.5, 0.5, format="%.1f sec")

    st.divider()

    # History panel
    st.markdown("### 📁 History")
    if not exports_all:
        st.caption("No runs yet.")
    else:
        for run in exports_all[:8]:   # show last 8
            dt  = run["timestamp"][:16].replace("_"," ")
            dur = f"{int(run['duration_s']//60)}m"
            lbl = run["source_name"][:22] + ("…" if len(run["source_name"])>22 else "")
            col_b, col_i = st.columns([1,3])
            with col_b:
                if st.button("▶", key=f"ld_{run['folder']}"):
                    st.session_state.loaded_session = run["folder"]
                    st.session_state.stage = "idle"
                    st.session_state.clips = None
                    st.rerun()
            with col_i:
                st.markdown(f"""
                <div class="hist-item">
                    <div class="hist-name">{lbl}</div>
                    <div class="hist-meta">{dt}</div>
                    <div class="hist-clips">✂️ {run['n_highlights']} clips · {dur}</div>
                </div>""", unsafe_allow_html=True)

    st.divider()
    if st.button("🗑️ Start Fresh", use_container_width=True):
        for d in [TEMP_DIR, OUTPUT_DIR]:
            if os.path.exists(d): shutil.rmtree(d)
        for k in list(st.session_state.keys()): del st.session_state[k]
        _init_state(); st.rerun()

# ─────────────────────────────────────────────
#  Main tabs
# ─────────────────────────────────────────────

tab_new, tab_history = st.tabs(["🆕  New Upload", "📁  Project History"])

# ══════════════════════════════════════════════
#  TAB 1 — New Upload
# ══════════════════════════════════════════════

with tab_new:

    if st.session_state.stage == "idle":

        # ── Hero section ──
        st.markdown("""
        <div class="hero">
            <div class="hero-badge">✨ Powered by GPT-4o + Whisper</div>
            <h1>Turn Podcasts Into<br>Viral Clips — Instantly</h1>
            <p>Upload any long-form audio or video. Our AI transcribes it,
            finds the most compelling moments, and cuts the clips automatically.</p>
            <div class="hero-steps">
                <div class="hero-step"><span>01</span> Upload or link</div>
                <div class="hero-step"><span>02</span> AI transcribes</div>
                <div class="hero-step"><span>03</span> Highlights found</div>
                <div class="hero-step"><span>04</span> Clips downloaded</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # ── Input ──
        c1, c2, c3 = st.columns([1, 2, 1])
        with c2:
            drive_tab, upload_tab_inner = st.tabs(["🔗 Google Drive Link", "📂 Upload File"])
            drive_url, uploaded_file = None, None

            with drive_tab:
                drive_url = st.text_input("Link", label_visibility="collapsed",
                    placeholder="https://drive.google.com/file/d/XXXX/view?usp=sharing")
                st.caption("ℹ️ Set sharing to **'Anyone with the link can view'**")

            with upload_tab_inner:
                uploaded_file = st.file_uploader("File", label_visibility="collapsed",
                    type=["mp3","mp4","wav","m4a","mov","avi","webm","ogg"])
                if uploaded_file:
                    st.success(f"✅ **{uploaded_file.name}** · {uploaded_file.size/1_048_576:.0f} MB ready")

            has_input = bool(drive_url or uploaded_file)

            # Resume
            existing = [os.path.join(TEMP_DIR, f) for f in os.listdir(TEMP_DIR)
                        if not f.startswith("_") and os.path.isfile(os.path.join(TEMP_DIR,f))
                       ] if os.path.exists(TEMP_DIR) else []
            resume_path = None
            if existing:
                gb = os.path.getsize(existing[0]) / 1_073_741_824
                st.info(f"⚡ **Cached file found** ({gb:.2f} GB) — skip download and process now.")
                if st.button("⚡ Use cached file", type="secondary", use_container_width=True):
                    resume_path = existing[0]; has_input = True

            st.markdown("<div style='margin-top:0.8rem'></div>", unsafe_allow_html=True)
            go = st.button("🚀  Generate My Clips", disabled=not has_input,
                           type="primary", use_container_width=True)

            if go or resume_path:
                if not openai_key:
                    st.error("⚠️ Enter your OpenAI API key in the sidebar first.")
                    st.stop()
                st.session_state.update({
                    "stage":"downloading","source_path":None,"transcript":None,
                    "highlights":None,"clips":None,"error":None,"downloaded":set(),
                    "loaded_session":None,
                    "_drive_url":drive_url,"_resume":resume_path,"_uploaded":uploaded_file,
                })
                st.rerun()

    # ── Pipeline ──────────────────────────────────

    STAGES = ["downloading","transcribing","analyzing","editing"]
    SLABELS = {"downloading":"📥 Fetching","transcribing":"📝 Transcribing",
               "analyzing":"🤖 Analysing","editing":"✂️ Cutting"}
    STIPS = {
        "downloading":  ("Getting your file ready…", "This usually takes under a minute."),
        "transcribing": ("Transcribing every word…", "~1–2 min for a 45-min podcast."),
        "analyzing":    ("Finding the best moments…", "GPT-4o is reading the full transcript."),
        "editing":      ("Cutting your clips…", "Almost done — sit tight!"),
    }

    if st.session_state.stage not in ("idle","done"):
        cur = st.session_state.stage

        # Step pills
        st.markdown("<div style='margin:1rem 0 0.8rem'>", unsafe_allow_html=True)
        pills_html = ""
        for i, s in enumerate(STAGES):
            if s == cur:
                pills_html += f"<span class='step-pill active'>{SLABELS[s]}</span>"
            elif STAGES.index(s) < STAGES.index(cur):
                pills_html += f"<span class='step-pill done'>✓ {SLABELS[s]}</span>"
            else:
                pills_html += f"<span class='step-pill'>{SLABELS[s]}</span>"
        st.markdown(pills_html, unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # Loading animation + tip
        tip_main, tip_sub = STIPS.get(cur, ("Processing…", ""))
        st.markdown(f"""
        <div class="loader-wrap">
            <div class="loader-ring"></div>
            <div class="loader-dots">
                <div class="loader-dot"></div>
                <div class="loader-dot"></div>
                <div class="loader-dot"></div>
            </div>
            <div class="loader-label">{tip_main}</div>
            <div class="loader-sub">{tip_sub}</div>
        </div>
        """, unsafe_allow_html=True)

        prog   = st.progress(0)
        status = st.empty()
        def upd(msg, pct): prog.progress(min(pct,1.0)); status.caption(f"↳ {msg}")

        try:
            if st.session_state.stage == "downloading":
                os.makedirs(TEMP_DIR, exist_ok=True)
                rp=st.session_state.get("_resume"); du=st.session_state.get("_drive_url"); uf=st.session_state.get("_uploaded")
                if rp:
                    src=rp; upd("Using cached file.",0.15)
                elif du:
                    upd("Connecting to Google Drive…",0.05); src=download_from_google_drive(du,TEMP_DIR)
                else:
                    upd("Saving your file…",0.05); src=save_uploaded_file(uf,TEMP_DIR)
                upd(f"File ready · {os.path.getsize(src)/1_048_576:.0f} MB",0.20)
                st.session_state.source_path=src; st.session_state.stage="transcribing"; st.rerun()

            if st.session_state.stage == "transcribing":
                def tp(c,t): upd(f"Transcribing part {c} of {t}…", 0.25+(c/t)*0.30)
                tr=transcribe(st.session_state.source_path, openai_key, tp)
                upd(f"Done — {len(tr.get('text','').split()):,} words captured",0.55)
                st.session_state.transcript=tr; st.session_state.stage="analyzing"; st.rerun()

            if st.session_state.stage == "analyzing":
                upd("Scanning for viral moments…",0.60)
                hl=analyze_transcript(format_transcript_for_llm(st.session_state.transcript),
                                      openai_key, num_highlights=num_highlights)
                upd(f"{len(hl)} highlights identified",0.72)
                st.session_state.highlights=hl; st.session_state.stage="editing"; st.rerun()

            if st.session_state.stage == "editing":
                os.makedirs(OUTPUT_DIR, exist_ok=True)
                def cp(c,t): upd(f"Cutting clip {c} of {t}…", 0.72+(c/t)*0.25)
                clips=cut_clips(st.session_state.source_path, st.session_state.highlights,
                                OUTPUT_DIR, clip_padding, cp)
                st.session_state.clips=clips
                # Save export + update usage stats
                src_name=os.path.basename(st.session_state.source_path)
                export_folder=save_export(clips, st.session_state.transcript, src_name)
                st.session_state.loaded_session=export_folder
                dur_min = st.session_state.transcript.get("duration",0)/60
                st.session_state.runs_this_session += 1
                st.session_state.mins_processed    += dur_min
                st.session_state.stage="done"
                upd("All done!",1.0); time.sleep(0.4); st.rerun()

        except Exception as exc:
            st.session_state.error=str(exc); st.session_state.stage="idle"
            st.error(f"😕 **Something went wrong:** {exc}")
            st.caption("Check your file link and API key, then try again.")
            with st.expander("🔍 Technical details"):
                st.exception(exc)

# ══════════════════════════════════════════════
#  TAB 2 — Project History
# ══════════════════════════════════════════════

with tab_history:
    exports_all2 = list_exports()
    if not exports_all2:
        st.markdown("""
        <div style="text-align:center;padding:3rem 1rem;color:#555577">
            <div style="font-size:2.5rem;margin-bottom:1rem">📭</div>
            <div style="font-size:1rem;font-weight:600;color:#8888bb">No previous runs yet</div>
            <div style="font-size:0.85rem;margin-top:0.4rem">
                Process a podcast and it will appear here automatically.</div>
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown(f"### 📁 {len(exports_all2)} Saved Run{'s' if len(exports_all2)!=1 else ''}")
        for run in exports_all2:
            dt  = run["timestamp"].replace("_"," ")
            dur = f"{int(run['duration_s']//60)}m {int(run['duration_s']%60)}s"
            with st.expander(f"**{run['source_name']}** · {dt[:16]} · {run['n_highlights']} clips · {dur}"):
                if st.button("📂 Load into dashboard", key=f"h2_{run['folder']}", type="primary"):
                    st.session_state.loaded_session=run["folder"]
                    st.session_state.stage="idle"; st.session_state.clips=None; st.rerun()

# ══════════════════════════════════════════════
#  Results renderer
# ══════════════════════════════════════════════

def render_results(highlights, meta):
    n_clips = sum(1 for h in highlights if h.get("clip_path") and os.path.exists(h["clip_path"]))
    dur_s   = meta.get("duration_s", 0)

    # Victory banner
    st.markdown(f"""
    <div class="victory">
        <h2>🎉 {n_clips} Clips Ready to Share!</h2>
        <p>From <strong>{meta.get('source_name','your podcast')}</strong>
        &nbsp;·&nbsp; Processed {meta.get('timestamp','')[:16].replace('_',' ')}</p>
    </div>
    """, unsafe_allow_html=True)

    # Stats
    st.markdown(f"""
    <div class="stats-bar">
        <div class="stat-card">
            <div class="stat-val">{int(dur_s//60)}m {int(dur_s%60)}s</div>
            <div class="stat-lbl">📼 Podcast Length</div>
        </div>
        <div class="stat-card">
            <div class="stat-val">{meta.get('word_count',0):,}</div>
            <div class="stat-lbl">📝 Words Transcribed</div>
        </div>
        <div class="stat-card">
            <div class="stat-val">{n_clips}</div>
            <div class="stat-lbl">✂️ Clips Generated</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("## 🎬 Content Library")
    st.caption("Each card contains your AI-generated clip, article, and download button.")

    for h in highlights:
        rank      = h.get("rank", "?")
        headline  = h.get("headline", f"Highlight {rank}")
        article   = h.get("article", "")
        quote     = h.get("quote", "")
        start     = h.get("start_time", "")
        end       = h.get("end_time", "")
        duration  = h.get("duration_s", 0)
        platforms = h.get("platforms", [])
        clip_path = h.get("clip_path")
        clip_ok   = bool(clip_path and os.path.exists(clip_path))
        already_dl = rank in st.session_state.downloaded

        platform_tags = "".join(f"<span class='platform-tag'>{p}</span>" for p in platforms)

        st.markdown(f"""
        <div class="clip-card">
            <div class="card-top">
                <span class="rank-pill">#{rank}</span>
                {viral_badge(rank)}
                {platform_tags}
            </div>
            <div class="card-headline">{headline}</div>
            <div class="card-meta">🕐 {start} → {end} &nbsp;·&nbsp; {int(duration)}s</div>
        </div>
        """, unsafe_allow_html=True)

        # 2-column: article left, video right
        col_txt, col_vid = st.columns([1, 1], gap="large")

        with col_txt:
            st.markdown(f'<div class="quote-block">"{quote}"</div>', unsafe_allow_html=True)
            st.markdown("**Mini-Article**")
            st.markdown(f'<div class="article-box">{article}</div>', unsafe_allow_html=True)
            copy_button(article, f"copy_{rank}")

        with col_vid:
            if clip_ok:
                ext = os.path.splitext(clip_path)[1].lower()
                if ext == ".mp4":
                    st.video(clip_path)
                else:
                    st.audio(clip_path)

                with open(clip_path, "rb") as f:
                    clip_bytes = f.read()
                mime = "video/mp4" if ext == ".mp4" else "audio/mpeg"
                dl = st.download_button(
                    label=f"⬇️  Download Clip #{rank}",
                    data=clip_bytes,
                    file_name=os.path.basename(clip_path),
                    mime=mime,
                    use_container_width=True,
                    type="primary",
                    key=f"dl_{rank}_{meta.get('timestamp','')}",
                )
                if dl:
                    st.session_state.downloaded.add(rank); already_dl = True
                if already_dl:
                    st.markdown('<div class="dl-success">✅ Saved to Downloads!</div>',
                                unsafe_allow_html=True)
            else:
                st.markdown("""
                <div class="missing-clip">
                    ⚠️ <strong>Clip file not found.</strong><br>
                    The video for this highlight is missing from the export folder.
                    Re-process the podcast to regenerate it.
                </div>""", unsafe_allow_html=True)

        st.markdown("<hr>", unsafe_allow_html=True)

    # Transcript + Export row
    col_tr, col_ex = st.columns([2,1])
    with col_tr:
        with st.expander("📄 Full Transcript"):
            st.text_area("", value=meta.get("transcript_text",""), height=260,
                         label_visibility="collapsed")
    with col_ex:
        st.markdown("**📦 Export All Content**")
        st.caption("All headlines, articles & timestamps in one JSON file.")
        payload = {
            "source": meta.get("source_name"), "timestamp": meta.get("timestamp"),
            "highlights": [{k:v for k,v in h.items() if k!="clip_path"} for h in highlights],
            "transcript":  meta.get("transcript_text",""),
        }
        st.download_button("⬇️  Download highlights.json",
            data=json.dumps(payload,indent=2), file_name="highlights.json",
            mime="application/json", use_container_width=True)

    # Footer
    st.markdown("""
    <div class="footer">
        <div class="footer-links">
            <span class="footer-link">Terms of Service</span>
            <span class="footer-link">Privacy Policy</span>
            <span class="footer-link">Contact Support</span>
            <span class="footer-link">Documentation</span>
            <span class="footer-link">Pricing</span>
        </div>
        <div class="footer-copy">
            © 2025 Clip It Pro · Powered by OpenAI Whisper + GPT-4o + moviepy
        </div>
    </div>
    """, unsafe_allow_html=True)


# ── Show results ───────────────────────────────

if st.session_state.stage == "done" and st.session_state.clips:
    st.balloons()
    tr = st.session_state.transcript or {}
    meta = {
        "source_name":     os.path.basename(st.session_state.get("source_path") or "podcast.mp4"),
        "timestamp":       datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "duration_s":      tr.get("duration", 0),
        "word_count":      len(tr.get("text","").split()),
        "transcript_text": tr.get("text",""),
    }
    render_results(st.session_state.clips, meta)

elif st.session_state.loaded_session and st.session_state.stage == "idle":
    folder = st.session_state.loaded_session
    sfile  = os.path.join(folder, "session.json")
    if os.path.exists(sfile):
        session = load_export(folder)
        meta = {
            "source_name":     session.get("source_name","Unknown"),
            "timestamp":       session.get("timestamp",""),
            "duration_s":      session.get("duration_s",0),
            "word_count":      session.get("word_count",0),
            "transcript_text": session.get("transcript_text",""),
        }
        render_results(session["highlights"], meta)
    else:
        st.warning("⚠️ Session file not found for this run.")
