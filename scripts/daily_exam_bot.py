#!/usr/bin/env python3
"""
AllBook.bd — Daily Live MCQ Exam Auto-Publisher (2:00 PM BD Time)
- Validates 100% verified question bank (data/question_bank.json) with exam references & source platforms
- Selects 25-30 MCQs (Sat-Thu) or 50 MCQs (Friday Mega Test) with least-recently-used rotation
- Generates a branded 1344x756 WebP Live Exam thumbnail (Headless Chrome + Hind Siliguri)
- Renders an interactive Live Exam + Reference Solution + Google Sheets Live Leaderboard post
- Publishes directly to AllBook.bd via Blogger API v3
- Auto-shares the Live Exam link to WhatsApp Group via Green-API

Usage:
  python scripts/daily_exam_bot.py --validate
  python scripts/daily_exam_bot.py --step thumb [--day fri]
  python scripts/daily_exam_bot.py --step publish [--draft] [--day fri]
"""

import argparse
import html as html_lib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from PIL import Image, ImageDraw, ImageFont

BD_TZ = timezone(timedelta(hours=6))
ROOT = Path(__file__).resolve().parent.parent
BANK_FILE = ROOT / "data" / "question_bank.json"
HISTORY_FILE = ROOT / "data" / "exam_history.json"
PENDING_EXAM_FILE = ROOT / "data" / ".pending_exam.json"
THUMBS_DIR = ROOT / "thumbs"

BLOG_ID = os.environ.get("BLOGGER_BLOG_ID", "2310551399154438372")
GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "iqranbd6322/allbook-exams")
RAW_BASE = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main"
LEADERBOARD_API_URL = os.environ.get("LEADERBOARD_API_URL", "").strip()

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_MONTHS = [
    "", "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
    "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"
]

# Python weekday(): 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
WEEKLY_SCHEDULE = {
    5: {
        "key": "sat",
        "day_bn": "শনিবার",
        "category": "bcs",
        "title_prefix": "বিসিএস প্রিলিমিনারি স্পেশাল লাইভ এক্সাম",
        "short_tag": "বিসিএস স্পেশাল",
        "count": 30,
        "minutes": 25,
        "neg_mark": 0.50,
        "labels": ["Live Exam", "BCS Preparation", "Model Test"],
    },
    6: {
        "key": "sun",
        "day_bn": "রবিবার",
        "category": "primary",
        "title_prefix": "প্রাইমারি সহকারী শিক্ষক স্পেশাল লাইভ এক্সাম",
        "short_tag": "প্রাইমারি স্পেশাল",
        "count": 30,
        "minutes": 25,
        "neg_mark": 0.25,
        "labels": ["Live Exam", "Primary Job", "Model Test"],
    },
    0: {
        "key": "mon",
        "day_bn": "সোমবার",
        "category": "bangla",
        "title_prefix": "বাংলা ভাষা ও সাহিত্য স্পেশাল লাইভ এক্সাম",
        "short_tag": "বাংলা স্পেশাল",
        "count": 25,
        "minutes": 20,
        "neg_mark": 0.25,
        "labels": ["Live Exam", "Bangla Grammar", "Job Preparation"],
    },
    1: {
        "key": "tue",
        "day_bn": "মঙ্গলবার",
        "category": "english",
        "title_prefix": "English Grammar ও Vocabulary লাইভ এক্সাম",
        "short_tag": "ইংরেজি স্পেশাল",
        "count": 25,
        "minutes": 20,
        "neg_mark": 0.25,
        "labels": ["Live Exam", "English Grammar", "Job Preparation"],
    },
    2: {
        "key": "wed",
        "day_bn": "বুধবার",
        "category": "math",
        "title_prefix": "গণিত ও মানসিক দক্ষতা স্পেশাল লাইভ এক্সাম",
        "short_tag": "গণিত স্পেশাল",
        "count": 25,
        "minutes": 25,
        "neg_mark": 0.25,
        "labels": ["Live Exam", "Math Shortcut", "Job Preparation"],
    },
    3: {
        "key": "thu",
        "day_bn": "বৃহস্পতিবার",
        "category": "gk",
        "title_prefix": "সাধারণ জ্ঞান, বিজ্ঞান ও আইসিটি লাইভ এক্সাম",
        "short_tag": "জিকে ও বিজ্ঞান",
        "count": 30,
        "minutes": 20,
        "neg_mark": 0.25,
        "labels": ["Live Exam", "General Knowledge", "Job Preparation"],
    },
    4: {
        "key": "fri",
        "day_bn": "শুক্রবার",
        "category": "mega",
        "title_prefix": "শুক্রবার মেগা লাইভ মডেল টেস্ট (৫০ মার্কস)",
        "short_tag": "মেগা মডেল টেস্ট",
        "count": 50,
        "minutes": 40,
        "neg_mark": 0.50,
        "labels": ["Live Exam", "Mega Model Test", "BCS Preparation", "Primary Job"],
    },
}

DAY_NAME_TO_WEEKDAY = {v["key"]: k for k, v in WEEKLY_SCHEDULE.items()}


def to_bn(val) -> str:
    return str(val).translate(BN_DIGITS)


def format_bn_date(dt: datetime) -> str:
    return f"{to_bn(dt.day)} {BN_MONTHS[dt.month]} {to_bn(dt.year)}"


def load_bank() -> list[dict]:
    data = json.loads(BANK_FILE.read_text(encoding="utf-8"))
    return data.get("questions", [])


def validate_bank(questions: list[dict]) -> list[str]:
    errors = []
    seen_ids = set()
    seen_q = set()
    for i, item in enumerate(questions, 1):
        qid = str(item.get("id", "")).strip()
        qtxt = str(item.get("q", "")).strip()
        opts = item.get("options", [])
        ans = item.get("answer")
        exp = str(item.get("explain", "")).strip()
        ref = str(item.get("exam_ref", "")).strip()
        src = str(item.get("source_platform", "")).strip()

        if not qid:
            errors.append(f"Row {i}: missing id")
        elif qid in seen_ids:
            errors.append(f"Row {i}: duplicate id '{qid}'")
        seen_ids.add(qid)

        if not qtxt:
            errors.append(f"{qid}: missing question text")
        elif qtxt in seen_q:
            errors.append(f"{qid}: duplicate question text")
        seen_q.add(qtxt)

        if not isinstance(opts, list) or len(opts) != 4 or any(not str(o).strip() for o in opts):
            errors.append(f"{qid}: must have exactly 4 non-empty options")
        elif len(set(str(o).strip() for o in opts)) != 4:
            errors.append(f"{qid}: options contain duplicates")

        if not isinstance(ans, int) or not (0 <= ans <= 3):
            errors.append(f"{qid}: answer index must be int 0..3 (got {ans!r})")

        if not exp:
            errors.append(f"{qid}: missing explanation")
        if not ref:
            errors.append(f"{qid}: missing exam_ref")
        if not src:
            errors.append(f"{qid}: missing source_platform")
    return errors


def load_history() -> dict:
    if HISTORY_FILE.exists():
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    return {"used": {}, "exams": []}


def save_history(hist: dict):
    HISTORY_FILE.write_text(json.dumps(hist, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def select_exam_questions(questions: list[dict], category: str, count: int, history: dict, seed_str: str) -> list[dict]:
    used_map = history.get("used", {})
    rng = random.Random(seed_str)

    primary_pool = [q for q in questions if category in q.get("categories", [])]
    fallback_pool = [q for q in questions if category not in q.get("categories", [])]

    def sort_key(q):
        # Least-recently-used first, with deterministic daily shuffle inside ties
        return (used_map.get(q["id"], "0000-00-00"), rng.random())

    primary_pool.sort(key=sort_key)
    selected = primary_pool[:count]

    if len(selected) < count:
        fallback_pool.sort(key=sort_key)
        need = count - len(selected)
        selected.extend(fallback_pool[:need])

    return selected


def find_browser_executable() -> str | None:
    candidates = [
        shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("chrome"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return str(path)
    return None


def build_exam_thumbnail_html(exam_meta: dict) -> str:
    title_esc = html_lib.escape(exam_meta["title_prefix"])
    date_bn_esc = html_lib.escape(exam_meta["date_bn"])
    day_bn_esc = html_lib.escape(exam_meta["day_bn"])
    count_bn = to_bn(exam_meta["count"])
    min_bn = to_bn(exam_meta["minutes"])
    neg_bn = to_bn(f"{exam_meta['neg_mark']:.2f}")
    short_tag_esc = html_lib.escape(exam_meta["short_tag"])
    tlen = len(exam_meta["title_prefix"])
    h1_size = "56px" if tlen <= 30 else ("48px" if tlen <= 44 else "42px")

    return f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@500;600;700&display=swap" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1344px;
    height: 756px;
    overflow: hidden;
    font-family: 'Hind Siliguri', 'Noto Sans Bengali', 'Lohit Bengali', 'Nirmala UI', sans-serif;
    background: #064e3b;
  }}
  .canvas {{
    width: 1344px;
    height: 756px;
    position: relative;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    background:
      radial-gradient(circle at 88% 18%, rgba(245, 197, 66, 0.22) 0%, rgba(245, 197, 66, 0) 42%),
      radial-gradient(circle at 15% 85%, rgba(20, 184, 166, 0.25) 0%, rgba(20, 184, 166, 0) 46%),
      linear-gradient(130deg, #064e3b 0%, #097969 58%, #0f172a 100%);
    color: #ffffff;
  }}
  .top-bar {{
    width: 100%;
    height: 10px;
    background: linear-gradient(90deg, #ef4444 0%, #ef4444 35%, #f5c542 35%, #f5c542 100%);
  }}
  .header {{
    padding: 30px 64px 0 64px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }}
  .brand {{
    font-size: 34px;
    font-weight: 700;
    letter-spacing: -0.3px;
  }}
  .brand span {{ color: #f5c542; }}
  .live-pill {{
    display: inline-flex;
    align-items: center;
    gap: 12px;
    background: #dc2626;
    color: #fff;
    padding: 10px 26px;
    border-radius: 999px;
    font-size: 24px;
    font-weight: 700;
    box-shadow: 0 8px 24px rgba(220, 38, 38, 0.45);
  }}
  .live-dot {{
    width: 14px;
    height: 14px;
    border-radius: 50%;
    background: #ffffff;
  }}
  .main {{
    flex: 1;
    padding: 20px 64px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 48px;
  }}
  .left {{ flex: 1; max-width: 780px; }}
  .date-badge {{
    display: inline-block;
    background: rgba(245, 197, 66, 0.18);
    border: 2px solid #f5c542;
    color: #fef08a;
    padding: 6px 20px;
    border-radius: 10px;
    font-size: 24px;
    font-weight: 700;
    margin-bottom: 18px;
  }}
  .headline {{
    font-size: {h1_size};
    line-height: 1.22;
    font-weight: 700;
    color: #ffffff;
    margin-bottom: 24px;
    text-shadow: 0 4px 18px rgba(0, 0, 0, 0.28);
  }}
  .chips {{
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
  }}
  .chip {{
    background: rgba(255, 255, 255, 0.14);
    border: 1.5px solid rgba(255, 255, 255, 0.28);
    padding: 10px 22px;
    border-radius: 12px;
    font-size: 22px;
    font-weight: 600;
    color: #f8fafc;
  }}
  .right-card {{
    width: 390px;
    background: #ffffff;
    color: #0f172a;
    border-radius: 22px;
    padding: 30px;
    box-shadow: 0 22px 45px rgba(0, 0, 0, 0.35);
    border-top: 8px solid #f5c542;
  }}
  .card-tag {{
    display: inline-block;
    background: #ecfdf5;
    color: #065f46;
    font-size: 20px;
    font-weight: 700;
    padding: 6px 16px;
    border-radius: 8px;
    margin-bottom: 16px;
  }}
  .stat-row {{
    display: flex;
    justify-content: space-between;
    padding: 13px 0;
    border-bottom: 1px solid #e2e8f0;
    font-size: 22px;
    font-weight: 600;
  }}
  .stat-row:last-child {{ border-bottom: none; }}
  .stat-val {{ color: #097969; font-weight: 700; }}
  .footer {{
    background: rgba(15, 23, 42, 0.85);
    padding: 18px 64px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 22px;
    color: #e2e8f0;
  }}
  .footer strong {{ color: #f5c542; }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="top-bar"></div>
    <div class="header">
      <div class="brand">AllBook<span>.bd</span></div>
      <div class="live-pill"><span class="live-dot"></span> DAILY LIVE EXAM • দুপুর ২:০০ টা</div>
    </div>
    <div class="main">
      <div class="left">
        <div class="date-badge">📅 {day_bn_esc}, {date_bn_esc}</div>
        <h1 class="headline">{title_esc}</h1>
        <div class="chips">
          <div class="chip">✅ ১০০% যাচাইকৃত বিগত সাল</div>
          <div class="chip">📌 রেফারেন্স ও ব্যাখ্যা</div>
          <div class="chip">🏆 লাইভ মেরিট লিস্ট</div>
        </div>
      </div>
      <div class="right-card">
        <div class="card-tag">🎯 {short_tag_esc}</div>
        <div class="stat-row"><span>মোট প্রশ্ন</span><span class="stat-val">{count_bn}টি MCQ</span></div>
        <div class="stat-row"><span>মোট সময়</span><span class="stat-val">{min_bn} মিনিট</span></div>
        <div class="stat-row"><span>নেগেটিভ মার্ক</span><span class="stat-val">-{neg_bn}</span></div>
        <div class="stat-row"><span>রেজাল্ট</span><span class="stat-val">তাৎক্ষণিক + র‍্যাংক</span></div>
      </div>
    </div>
    <div class="footer">
      <div>🌐 <strong>www.allbook.bd</strong> — বাংলাদেশের বিশ্বস্ত সরকারি চাকরি প্রস্তুতি প্ল্যাটফর্ম</div>
      <div>ফ্রি লাইভ মডেল টেস্ট</div>
    </div>
  </div>
</body>
</html>"""


def generate_exam_thumbnail(exam_meta: dict) -> Path:
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = THUMBS_DIR / f"{exam_meta['slug']}.webp"

    browser = find_browser_executable()
    if browser:
        with tempfile.TemporaryDirectory() as td:
            html_path = Path(td) / "thumb.html"
            png_path = Path(td) / "thumb.png"
            html_path.write_text(build_exam_thumbnail_html(exam_meta), encoding="utf-8")
            cmd = [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                "--font-render-hinting=none",
                "--virtual-time-budget=8000",
                "--window-size=1344,756",
                f"--screenshot={png_path}",
                html_path.as_uri(),
            ]
            subprocess.run(cmd, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            if png_path.exists() and png_path.stat().st_size > 1000:
                img = Image.open(png_path).convert("RGB").resize((1344, 756), Image.Resampling.LANCZOS)
                img.save(out_path, "WEBP", quality=90, method=6)
                print(f"[THUMB] Generated Chrome WebP: {out_path}")
                return out_path

    # Pillow fallback
    img = Image.new("RGB", (1344, 756), "#097969")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 1344, 16], fill="#f5c542")
    draw.rectangle([0, 680, 1344, 756], fill="#064e3b")
    font = ImageFont.load_default()
    draw.text((80, 260), f"AllBook.bd DAILY LIVE EXAM ({exam_meta['date_iso']})", fill="#ffffff", font=font)
    draw.text((80, 340), f"{exam_meta['count']} MCQs | {exam_meta['minutes']} Minutes", fill="#f5c542", font=font)
    img.save(out_path, "WEBP", quality=88)
    print(f"[THUMB] Generated Pillow fallback WebP: {out_path}")
    return out_path


def render_live_exam_post_html(exam_meta: dict, questions: list[dict], thumb_url: str) -> str:
    safe_title = html_lib.escape(exam_meta["full_title"])
    date_bn = html_lib.escape(exam_meta["date_bn"])
    day_bn = html_lib.escape(exam_meta["day_bn"])
    count_bn = to_bn(exam_meta["count"])
    min_bn = to_bn(exam_meta["minutes"])
    neg_bn = to_bn(f"{exam_meta['neg_mark']:.2f}")
    exam_id = exam_meta["slug"]

    # Unique source platforms summary for transparency/SEO
    sources = sorted(set(q["source_platform"] for q in questions))
    sources_str = ", ".join(sources[:5])

    # Subject breakdown for intro
    subj_counts: dict[str, int] = {}
    for q in questions:
        s = q.get("subject", "সাধারণ")
        subj_counts[s] = subj_counts.get(s, 0) + 1
    subj_summary = " | ".join(f"{k}: {to_bn(v)}টি" for k, v in subj_counts.items())

    # Use ensure_ascii=True so Blogger's HTML sanitizer NEVER converts Bengali/emoji
    # inside <script> tags into literal HTML numeric entities like &#2494; or &#9201;
    questions_json = json.dumps(questions, ensure_ascii=True).replace("</", "<\\/")
    config_json = json.dumps({
        "examId": exam_id,
        "title": exam_meta["full_title"],
        "dateIso": exam_meta["date_iso"],
        "minutes": exam_meta["minutes"],
        "negMark": exam_meta["neg_mark"],
        "leaderboardApi": LEADERBOARD_API_URL,
    }, ensure_ascii=True).replace("</", "<\\/")
    ui_json = json.dumps({
        "bnDigits": ["০", "১", "২", "৩", "৪", "৫", "৬", "৭", "৮", "৯"],
        "optLbl": ["ক", "খ", "গ", "ঘ"],
        "liveBadge": "🔴 LIVE EXAM চলছে (দুপুর ২:০০ – রাত ১০:০০)",
        "practiceBadge": "📘 PRACTICE MODE (সবার জন্য উন্মুক্ত)",
        "clockIcon": "⏱ ",
        "answeredPrefix": "উত্তর দিয়েছেন: ",
        "qPrefix": "প্রশ্ন ",
        "noSubmitYet": "এখনো কেউ খাতা জমা দেয়নি—আপনিই প্রথম হন! 🚀",
        "totalPartPrefix": "মোট অংশগ্রহণকারী: ",
        "personUnit": " জন",
        "minUnit": " মি. ",
        "secUnit": " সে.",
        "lbNotSet": "লাইভ লিডারবোর্ড সক্রিয় করতে Google Sheets Web App URL যুক্ত করুন। পরীক্ষা ও রেফারেন্স সল্যুশন সম্পূর্ণ সচল আছে!",
        "lbLoading": "মেরিট লিস্ট লোড হচ্ছে...",
        "lbError": "মেরিট লিস্ট এই মুহূর্তে লোড করা যায়নি। একটু পর রিফ্রেশ করুন।",
        "skippedLbl": "⚪ উত্তর দেননি",
        "correctLbl": "✅ সঠিক উত্তর!",
        "wrongPrefix": "❌ ভুল উত্তর (সঠিক: ",
        "explainPrefix": "💡 ব্যাখ্যা:",
        "refPrefix": "📌 রেফারেন্স: ",
        "srcPrefix": "🏛️ প্ল্যাটফর্ম: ",
        "anonName": "অজ্ঞাত পরীক্ষার্থী",
        "defaultDist": "বাংলাদেশ",
        "defaultStartName": "পরীক্ষার্থী",
        "timeUpPrefix": "⏰ সময় শেষ! ",
        "congratsPrefix": "🎉 অভিনন্দন, ",
        "scoreMid": "! আপনার প্রাপ্ত নম্বর: ",
        "statCorrect": "সঠিক উত্তর",
        "statWrong": "ভুল উত্তর",
        "statSkipped": "বাদ দিয়েছেন",
        "statNeg": "নেগেটিভ কাটা",
        "statTime": "সময় লেগেছে",
        "waTitle": "🏆 AllBook.bd দৈনিক লাইভ এক্সাম রেজাল্ট",
        "waExam": "📚 ",
        "waUser": "👤 পরীক্ষার্থী: ",
        "waScore": "✅ প্রাপ্ত নম্বর: ",
        "waRight": "সঠিক: ",
        "waWrong": ", ভুল: ",
        "waJoin": "🔗 তুমিও পরীক্ষা দাও: ",
        "rankCalc": "⏳ আপনার র‍্যাংক হিসাব করা হচ্ছে...",
        "rankPrefix": "🏅 আজকের লাইভ মেরিট লিস্টে আপনার অবস্থান: ",
        "rankMid": " জনের মধ্যে ",
        "rankSuffix": "তম!",
        "colRank": "র‍্যাংক",
        "colName": "নাম",
        "colDist": "জেলা",
        "colScore": "নম্বর",
        "colTime": "সময়",
        "medals": ["🥇 ", "🥈 ", "🥉 "],
    }, ensure_ascii=True).replace("</", "<\\/")

    exam_meta_desc = (
        f"{exam_meta['title_prefix']} ({day_bn}, {date_bn}): "
        f"{count_bn}টি যাচাইকৃত MCQ, {min_bn} মিনিট সময়, রেফারেন্স ও ব্যাখ্যাসহ লাইভ মেরিট লিস্ট — AllBook.bd।"
    )
    if len(exam_meta_desc) > 155:
        exam_meta_desc = exam_meta_desc[:152].rstrip(" ,;:-—–") + "।"
    exam_ld_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": exam_meta["full_title"],
            "description": exam_meta_desc,
            "image": thumb_url,
            "author": {"@type": "Organization", "name": "AllBook.bd"},
            "publisher": {"@type": "Organization", "name": "AllBook.bd"},
            "inLanguage": "bn",
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    return f"""<script type="application/ld+json">{exam_ld_json}</script>
<p style="font-size:16.5px;line-height:1.8;color:#1f2937;font-weight:500;margin:0 0 14px 0;">{html_lib.escape(exam_meta_desc)}</p>
<div style="text-align:center;margin-bottom:18px;">
  <img alt="{safe_title}" border="0" data-original-height="756" data-original-width="1344" src="{thumb_url}" title="{safe_title}" style="max-width:100%;height:auto;border-radius:12px;"/>
</div>
<span><!--more--></span>

<p style="font-size:17px;line-height:1.8;color:#1f2937;">
  সরকারি চাকরি প্রস্তুতির ধারাবাহিকতা বজায় রাখতে <strong>AllBook.bd</strong>-এর নিয়মিত আয়োজন <strong>দৈনিক লাইভ এমসিকিউ এক্সাম ({day_bn}, {date_bn})</strong>-এ আপনাকে স্বাগতম। আজকের পরীক্ষায় বিগত সালের বিসিএস, প্রাথমিক সহকারী শিক্ষক নিয়োগ, নিবন্ধন ও ব্যাংক পরীক্ষার প্রশ্ন অ্যানালাইসিস করে বাছাইকৃত <strong>{count_bn}টি ১০০% যাচাইকৃত প্রশ্ন</strong> রাখা হয়েছে। প্রতিটি প্রশ্নের নিচে <strong>পরীক্ষার রেফারেন্স, নির্ভরযোগ্য সোর্স প্ল্যাটফর্ম ও নির্ভুল ব্যাখ্যা</strong> যুক্ত আছে।
</p>

<div style="background:#f0fdf4;border:1px solid #bbf7d0;border-left:5px solid #097969;border-radius:10px;padding:16px 18px;margin:18px 0;font-size:15.5px;line-height:1.75;color:#1f2937;text-align:left;">
  <div style="font-weight:700;color:#065f46;font-size:17px;margin-bottom:6px;">📋 আজকের লাইভ এক্সামের নিয়মাবলি ও প্রশ্ন বণ্টন</div>
  <div>• <strong>মোট প্রশ্ন:</strong> {count_bn}টি MCQ &nbsp;|&nbsp; <strong>মোট সময়:</strong> {min_bn} মিনিট &nbsp;|&nbsp; <strong>নেগেটিভ মার্কিং:</strong> প্রতিটি ভুল উত্তরে -{neg_bn} কাটা যাবে।</div>
  <div>• <strong>বিষয়ভিত্তিক বণ্টন:</strong> {html_lib.escape(subj_summary)}</div>
  <div>• <strong>প্রশ্ন সোর্স প্ল্যাটফর্ম:</strong> {html_lib.escape(sources_str)}</div>
  <div>• <strong>লাইভ মেরিট লিস্ট:</strong> পরীক্ষা শুরুর আগে আপনার নাম ও জেলা লিখুন—সাবমিট করার সাথে সাথেই আপনার প্রাপ্ত নম্বর, র‍্যাংক ও বিস্তারিত সল্যুশন দেখতে পাবেন।</div>
</div>

<style>
  #ab-live-app {{
    max-width: 780px;
    margin: 22px auto;
    font-family: 'Hind Siliguri', 'Noto Sans Bengali', sans-serif;
    color: #1f2937;
    text-align: left;
  }}
  #ab-live-app * {{
    text-align: inherit;
  }}
  #ab-start-screen, .ab-stat-box {{
    text-align: center !important;
  }}
  .ab-card {{
    background: #ffffff;
    border: 1px solid #d1e7dd;
    border-radius: 14px;
    box-shadow: 0 8px 24px rgba(9, 121, 105, 0.09);
    overflow: hidden;
  }}
  .ab-head {{
    background: linear-gradient(125deg, #064e3b 0%, #097969 100%);
    color: #ffffff;
    padding: 18px 22px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
  }}
  .ab-live-badge {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: #dc2626;
    color: #fff;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
  }}
  .ab-practice-badge {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: #f5c542;
    color: #0f172a;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 700;
  }}
  .ab-timer-pill {{
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.35);
    padding: 7px 16px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 16px;
  }}
  .ab-body {{ padding: 20px 22px; }}
  .ab-start-box {{
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 20px;
    text-align: center;
  }}
  .ab-input-row {{
    display: flex;
    gap: 12px;
    justify-content: center;
    flex-wrap: wrap;
    margin: 14px 0 18px 0;
  }}
  .ab-input {{
    padding: 10px 14px;
    border: 1.5px solid #cbd5e1;
    border-radius: 8px;
    font-size: 15px;
    min-width: 220px;
    font-family: inherit;
  }}
  .ab-btn {{
    background: #097969;
    color: #fff;
    border: none;
    padding: 12px 26px;
    border-radius: 10px;
    font-size: 16px;
    font-weight: 700;
    cursor: pointer;
    font-family: inherit;
  }}
  .ab-btn:hover {{ background: #065f46; }}
  .ab-btn-sec {{
    background: #e2e8f0;
    color: #0f172a;
    border: none;
    padding: 11px 20px;
    border-radius: 10px;
    font-size: 15px;
    font-weight: 600;
    cursor: pointer;
    font-family: inherit;
  }}
  .ab-btn-wa {{
    background: #16a34a;
    color: #fff;
    border: none;
    padding: 11px 20px;
    border-radius: 10px;
    font-size: 15px;
    font-weight: 700;
    cursor: pointer;
    font-family: inherit;
  }}
  .ab-progress-bar {{
    position: sticky;
    top: 0;
    z-index: 20;
    background: #ecfdf5;
    border: 1px solid #a7f3d0;
    border-radius: 10px;
    padding: 10px 14px;
    margin-bottom: 16px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    font-size: 14px;
    font-weight: 700;
    color: #065f46;
  }}
  .ab-q-card {{
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 16px;
    background: #ffffff;
  }}
  .ab-q-meta {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 8px;
    font-size: 12.5px;
  }}
  .ab-subj-tag {{
    background: #e0f2fe;
    color: #0369a1;
    padding: 3px 10px;
    border-radius: 6px;
    font-weight: 700;
  }}
  .ab-q-title {{
    font-size: 16.5px;
    font-weight: 700;
    color: #0f172a;
    margin-bottom: 12px;
    line-height: 1.55;
  }}
  .ab-opt {{
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 10px 12px;
    margin-bottom: 8px;
    border: 1.5px solid #e2e8f0;
    border-radius: 9px;
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s;
    font-size: 15.5px;
  }}
  .ab-opt:hover {{ background: #f0fdf4; border-color: #097969; }}
  .ab-opt.correct {{ background: #dcfce7; border-color: #16a34a; color: #14532d; font-weight: 700; }}
  .ab-opt.wrong {{ background: #fee2e2; border-color: #dc2626; color: #7f1d1d; }}
  .ab-sol-box {{
    margin-top: 12px;
    padding: 12px 14px;
    border-radius: 10px;
    background: #f8fafc;
    border-left: 4px solid #097969;
    font-size: 14.5px;
    line-height: 1.65;
  }}
  .ab-ref-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
  }}
  .ab-ref-pill {{
    background: #fef3c7;
    color: #92400e;
    padding: 3px 10px;
    border-radius: 6px;
    font-size: 12.5px;
    font-weight: 700;
  }}
  .ab-src-pill {{
    background: #ede9fe;
    color: #5b21b6;
    padding: 3px 10px;
    border-radius: 6px;
    font-size: 12.5px;
    font-weight: 700;
  }}
  .ab-result-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(125px, 1fr));
    gap: 10px;
    margin: 14px 0;
  }}
  .ab-stat-box {{
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 12px;
    text-align: center;
  }}
  .ab-stat-num {{ font-size: 22px; font-weight: 700; color: #097969; }}
  .ab-stat-lbl {{ font-size: 13px; color: #475569; }}
  .ab-lb-table {{
    width: 100%;
    border-collapse: collapse;
    margin-top: 12px;
    font-size: 14.5px;
  }}
  .ab-lb-table th, .ab-lb-table td {{
    padding: 9px 10px;
    border-bottom: 1px solid #e2e8f0;
    text-align: left;
  }}
  .ab-lb-table th {{
    background: #064e3b;
    color: #ffffff;
  }}
  .ab-lb-table tr:nth-child(even) {{ background: #f8fafc; }}
</style>

<div id="ab-live-app">
  <div class="ab-card">
    <div class="ab-head">
      <div>
        <div id="ab-mode-badge" class="ab-live-badge">🔴 LIVE EXAM</div>
        <h2 style="margin:8px 0 2px 0;font-size:21px;color:#fff;">{safe_title}</h2>
        <div style="font-size:13.5px;opacity:0.9;">মোট প্রশ্ন: {count_bn}টি | সময়: {min_bn} মিনিট | নেগেটিভ মার্ক: -{neg_bn}</div>
      </div>
      <div id="ab-timer" class="ab-timer-pill">⏱ {min_bn}:০০</div>
    </div>

    <div class="ab-body">
      <div id="ab-start-screen" class="ab-start-box">
        <div style="font-size:18px;font-weight:700;color:#065f46;margin-bottom:6px;">🎯 লাইভ এক্সামে অংশগ্রহণ করুন</div>
        <div style="font-size:14.5px;color:#475569;">মেরিট লিস্টে (Leaderboard) আপনার নাম দেখতে নিচে নাম ও জেলা লিখে পরীক্ষা শুরু করুন।</div>
        <div class="ab-input-row">
          <input id="ab-user-name" class="ab-input" type="text" maxlength="40" placeholder="আপনার নাম লিখুন (যেমন: তানভীর আহমেদ)" />
          <input id="ab-user-dist" class="ab-input" type="text" maxlength="30" placeholder="আপনার জেলা (যেমন: ঢাকা)" />
        </div>
        <button id="ab-start-btn" type="button" class="ab-btn">🚀 পরীক্ষা শুরু করুন</button>
      </div>

      <div id="ab-exam-screen" style="display:none;">
        <div class="ab-progress-bar">
          <span id="ab-progress-txt">উত্তর দিয়েছেন: ০ / {count_bn}</span>
          <span id="ab-sticky-timer">⏱ {min_bn}:০০</span>
        </div>
        <div id="ab-questions-wrap"></div>
        <div style="display:flex;gap:12px;flex-wrap:wrap;margin-top:18px;">
          <button id="ab-submit-btn" type="button" class="ab-btn">✅ খাতা জমা দিন ও ফলাফল দেখুন</button>
          <button id="ab-retry-btn" type="button" class="ab-btn-sec" style="display:none;">🔄 আবার অনুশীলন করুন</button>
        </div>
      </div>

      <div id="ab-result-screen" style="display:none;margin-top:20px;background:#ecfdf5;border:1.5px solid #097969;border-radius:12px;padding:18px;">
        <div id="ab-result-header" style="font-size:20px;font-weight:700;color:#065f46;"></div>
        <div id="ab-rank-banner" style="margin-top:8px;font-size:15.5px;font-weight:700;color:#b45309;"></div>
        <div class="ab-result-grid" id="ab-result-grid"></div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:12px;">
          <button id="ab-wa-share-btn" type="button" class="ab-btn-wa">📲 WhatsApp-এ স্কোর শেয়ার করুন</button>
          <a href="#ab-questions-wrap" class="ab-btn-sec" style="text-decoration:none;display:inline-block;">📖 রেফারেন্সসহ সল্যুশন দেখুন</a>
        </div>
      </div>

      <div id="ab-leaderboard-box" style="margin-top:22px;background:#ffffff;border:1px solid #d1e7dd;border-radius:12px;padding:16px;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <h3 style="margin:0;color:#065f46;font-size:18px;">🏆 আজকের লাইভ মেরিট লিস্ট (Top 30)</h3>
          <button id="ab-lb-refresh" type="button" class="ab-btn-sec" style="padding:6px 12px;font-size:13px;">↻ রিফ্রেশ</button>
        </div>
        <div id="ab-lb-content" style="margin-top:10px;font-size:14.5px;color:#475569;">লোড হচ্ছে...</div>
      </div>
    </div>
  </div>
</div>

<script>
(function() {{
  const CFG = {config_json};
  const QUESTIONS = {questions_json};
  const UI = {ui_json};
  const BN = UI.bnDigits;
  const OPT_LBL = UI.optLbl;
  const toBn = (s) => String(s).replace(/[0-9]/g, d => BN[d]);

  const modeBadge = document.getElementById("ab-mode-badge");
  const timerEl = document.getElementById("ab-timer");
  const stickyTimerEl = document.getElementById("ab-sticky-timer");
  const startScreen = document.getElementById("ab-start-screen");
  const examScreen = document.getElementById("ab-exam-screen");
  const resultScreen = document.getElementById("ab-result-screen");
  const qWrap = document.getElementById("ab-questions-wrap");
  const progTxt = document.getElementById("ab-progress-txt");
  const startBtn = document.getElementById("ab-start-btn");
  const submitBtn = document.getElementById("ab-submit-btn");
  const retryBtn = document.getElementById("ab-retry-btn");
  const lbContent = document.getElementById("ab-lb-content");
  const lbRefresh = document.getElementById("ab-lb-refresh");

  let totalSeconds = CFG.minutes * 60;
  let secondsLeft = totalSeconds;
  let timerId = null;
  let submitted = false;
  let startTimeMs = 0;
  let userAnswers = {{}};
  let lastScoreSummary = "";

  // Check LIVE window (2:00 PM to 10:00 PM BD Time on exam date)
  function updateLiveBadge() {{
    const now = new Date();
    const bdNow = new Date(now.getTime() + (6 * 60 + now.getTimezoneOffset()) * 60000);
    const isoToday = bdNow.getFullYear() + "-" + String(bdNow.getMonth()+1).padStart(2,"0") + "-" + String(bdNow.getDate()).padStart(2,"0");
    const hr = bdNow.getHours();
    if (isoToday === CFG.dateIso && hr >= 14 && hr < 22) {{
      modeBadge.className = "ab-live-badge";
      modeBadge.textContent = UI.liveBadge;
    }} else {{
      modeBadge.className = "ab-practice-badge";
      modeBadge.textContent = UI.practiceBadge;
    }}
  }}
  updateLiveBadge();

  function formatTime(sec) {{
    const m = String(Math.floor(sec / 60)).padStart(2, "0");
    const s = String(sec % 60).padStart(2, "0");
    return UI.clockIcon + toBn(m) + ":" + toBn(s);
  }}

  function renderQuestions() {{
    qWrap.innerHTML = "";
    userAnswers = {{}};
    submitted = false;
    progTxt.textContent = UI.answeredPrefix + toBn(0) + " / " + toBn(QUESTIONS.length);

    QUESTIONS.forEach((item, idx) => {{
      const card = document.createElement("div");
      card.className = "ab-q-card";
      card.id = "ab-q-" + idx;

      let optsHtml = "";
      item.options.forEach((opt, oIdx) => {{
        optsHtml += '<label class="ab-opt" data-q="' + idx + '" data-o="' + oIdx + '">' +
          '<input type="radio" name="abq_' + idx + '" value="' + oIdx + '" style="margin-top:4px;accent-color:#097969;" />' +
          '<span><strong>' + OPT_LBL[oIdx] + ')</strong> ' + opt + '</span></label>';
      }});

      card.innerHTML =
        '<div class="ab-q-meta">' +
          '<span class="ab-subj-tag">' + item.subject + ' \\u2022 ' + item.topic + '</span>' +
          '<span style="color:#64748b;font-weight:600;">' + UI.qPrefix + toBn(idx + 1) + ' / ' + toBn(QUESTIONS.length) + '</span>' +
        '</div>' +
        '<div class="ab-q-title">' + toBn(idx + 1) + '. ' + item.q + '</div>' +
        '<div class="ab-opts-wrap">' + optsHtml + '</div>' +
        '<div class="ab-sol-box" id="ab-sol-' + idx + '" style="display:none;"></div>';
      qWrap.appendChild(card);
    }});

    qWrap.querySelectorAll('input[type="radio"]').forEach(inp => {{
      inp.addEventListener("change", function() {{
        if (submitted) return;
        const qi = Number(this.name.replace("abq_", ""));
        userAnswers[qi] = Number(this.value);
        progTxt.textContent = UI.answeredPrefix + toBn(Object.keys(userAnswers).length) + " / " + toBn(QUESTIONS.length);
      }});
    }});
  }}

  function startTimer() {{
    clearInterval(timerId);
    secondsLeft = totalSeconds;
    timerEl.textContent = formatTime(secondsLeft);
    stickyTimerEl.textContent = formatTime(secondsLeft);
    timerId = setInterval(() => {{
      secondsLeft--;
      timerEl.textContent = formatTime(secondsLeft);
      stickyTimerEl.textContent = formatTime(secondsLeft);
      if (secondsLeft <= 0) {{
        clearInterval(timerId);
        gradeExam(true);
      }}
    }}, 1000);
  }}

  function escapeHtml(str) {{
    return String(str).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
  }}

  function renderLeaderboard(data) {{
    if (!data || !data.ok || !data.top || data.top.length === 0) {{
      lbContent.innerHTML = '<div style="padding:8px 0;color:#64748b;">' + UI.noSubmitYet + '</div>';
      return;
    }}
    let html = '<div style="margin-bottom:6px;font-weight:600;color:#065f46;">' + UI.totalPartPrefix + toBn(data.totalParticipants) + UI.personUnit + '</div>';
    html += '<div style="overflow-x:auto;"><table class="ab-lb-table"><thead><tr><th>' + UI.colRank + '</th><th>' + UI.colName + '</th><th>' + UI.colDist + '</th><th>' + UI.colScore + '</th><th>' + UI.colTime + '</th></tr></thead><tbody>';
    data.top.forEach((r, i) => {{
      const medal = i < 3 ? UI.medals[i] : "";
      const mins = Math.floor((r.timeSec || 0) / 60);
      const secs = (r.timeSec || 0) % 60;
      html += '<tr><td><strong>' + medal + toBn(i + 1) + '</strong></td>' +
        '<td>' + escapeHtml(r.name) + '</td>' +
        '<td>' + escapeHtml(r.district || "-") + '</td>' +
        '<td><strong>' + toBn(Number(r.score).toFixed(2)) + '</strong> / ' + toBn(r.total || QUESTIONS.length) + '</td>' +
        '<td>' + toBn(mins) + UI.minUnit + toBn(secs) + UI.secUnit + '</td></tr>';
    }});
    html += '</tbody></table></div>';
    lbContent.innerHTML = html;
  }}

  function loadLeaderboard() {{
    if (!CFG.leaderboardApi) {{
      lbContent.innerHTML = '<div style="padding:6px 0;color:#64748b;">' + UI.lbNotSet + '</div>';
      return;
    }}
    lbContent.textContent = UI.lbLoading;
    fetch(CFG.leaderboardApi + "?examId=" + encodeURIComponent(CFG.examId))
      .then(r => r.json())
      .then(renderLeaderboard)
      .catch(() => {{
        lbContent.innerHTML = '<div style="color:#64748b;">' + UI.lbError + '</div>';
      }});
  }}

  function gradeExam(autoTimeUp) {{
    if (submitted) return;
    submitted = true;
    clearInterval(timerId);
    const timeTakenSec = Math.max(1, Math.round((Date.now() - startTimeMs) / 1000));

    let correct = 0, wrong = 0, skipped = 0;
    QUESTIONS.forEach((item, idx) => {{
      const chosen = userAnswers.hasOwnProperty(idx) ? userAnswers[idx] : -1;
      const card = document.getElementById("ab-q-" + idx);
      card.querySelectorAll('input[type="radio"]').forEach(r => r.disabled = true);

      const labels = card.querySelectorAll(".ab-opt");
      labels.forEach((lbl, oIdx) => {{
        if (oIdx === item.answer) lbl.classList.add("correct");
        if (oIdx === chosen && chosen !== item.answer) lbl.classList.add("wrong");
      }});

      let statusTxt = "";
      if (chosen === -1) {{
        skipped++;
        statusTxt = '<span style="color:#b45309;font-weight:700;">' + UI.skippedLbl + '</span>';
      }} else if (chosen === item.answer) {{
        correct++;
        statusTxt = '<span style="color:#15803d;font-weight:700;">' + UI.correctLbl + '</span>';
      }} else {{
        wrong++;
        statusTxt = '<span style="color:#b91c1c;font-weight:700;">' + UI.wrongPrefix + OPT_LBL[item.answer] + ')</span>';
      }}

      const sol = document.getElementById("ab-sol-" + idx);
      sol.style.display = "block";
      sol.innerHTML =
        '<div>' + statusTxt + '</div>' +
        '<div style="margin-top:4px;"><strong>' + UI.explainPrefix + '</strong> ' + item.explain + '</div>' +
        '<div class="ab-ref-row">' +
          '<span class="ab-ref-pill">' + UI.refPrefix + item.exam_ref + '</span>' +
          '<span class="ab-src-pill">' + UI.srcPrefix + item.source_platform + '</span>' +
        '</div>';
    }});

    const negDeduct = wrong * CFG.negMark;
    const finalScore = Math.max(0, Number((correct - negDeduct).toFixed(2)));
    const pct = Math.round((finalScore / QUESTIONS.length) * 100);
    const name = (document.getElementById("ab-user-name").value || "").trim() || UI.anonName;
    const dist = (document.getElementById("ab-user-dist").value || "").trim() || UI.defaultDist;

    document.getElementById("ab-result-header").textContent =
      (autoTimeUp ? UI.timeUpPrefix : UI.congratsPrefix) + name + UI.scoreMid + toBn(finalScore.toFixed(2)) + " / " + toBn(QUESTIONS.length) + " (" + toBn(pct) + "%)";

    document.getElementById("ab-result-grid").innerHTML =
      '<div class="ab-stat-box"><div class="ab-stat-num" style="color:#16a34a;">' + toBn(correct) + '</div><div class="ab-stat-lbl">' + UI.statCorrect + '</div></div>' +
      '<div class="ab-stat-box"><div class="ab-stat-num" style="color:#dc2626;">' + toBn(wrong) + '</div><div class="ab-stat-lbl">' + UI.statWrong + '</div></div>' +
      '<div class="ab-stat-box"><div class="ab-stat-num" style="color:#64748b;">' + toBn(skipped) + '</div><div class="ab-stat-lbl">' + UI.statSkipped + '</div></div>' +
      '<div class="ab-stat-box"><div class="ab-stat-num" style="color:#b45309;">-' + toBn(negDeduct.toFixed(2)) + '</div><div class="ab-stat-lbl">' + UI.statNeg + '</div></div>' +
      '<div class="ab-stat-box"><div class="ab-stat-num">' + toBn(Math.floor(timeTakenSec/60)) + UI.minUnit + toBn(timeTakenSec%60) + UI.secUnit + '</div><div class="ab-stat-lbl">' + UI.statTime + '</div></div>';

    resultScreen.style.display = "block";
    submitBtn.style.display = "none";
    retryBtn.style.display = "inline-block";
    resultScreen.scrollIntoView({{ behavior: "smooth", block: "center" }});

    lastScoreSummary = UI.waTitle + "\\n" +
      UI.waExam + CFG.title + "\\n" +
      UI.waUser + name + " (" + dist + ")\\n" +
      UI.waScore + toBn(finalScore.toFixed(2)) + " / " + toBn(QUESTIONS.length) + " (" + UI.waRight + toBn(correct) + UI.waWrong + toBn(wrong) + ")\\n" +
      UI.waJoin + window.location.href;

    if (CFG.leaderboardApi) {{
      document.getElementById("ab-rank-banner").textContent = UI.rankCalc;
      fetch(CFG.leaderboardApi, {{
        method: "POST",
        headers: {{ "Content-Type": "text/plain;charset=utf-8" }},
        body: JSON.stringify({{
          examId: CFG.examId,
          name: name,
          district: dist,
          score: finalScore,
          correct: correct,
          wrong: wrong,
          total: QUESTIONS.length,
          timeSec: timeTakenSec
        }})
      }})
      .then(r => r.json())
      .then(res => {{
        if (res && res.ok) {{
          document.getElementById("ab-rank-banner").textContent =
            UI.rankPrefix + toBn(res.totalParticipants) + UI.rankMid + toBn(res.rank) + UI.rankSuffix;
          renderLeaderboard(res);
        }} else {{
          document.getElementById("ab-rank-banner").textContent = "";
        }}
      }})
      .catch(() => {{
        document.getElementById("ab-rank-banner").textContent = "";
      }});
    }}
  }}

  startBtn.addEventListener("click", () => {{
    const nameInput = document.getElementById("ab-user-name");
    if (!nameInput.value.trim()) {{
      nameInput.value = UI.defaultStartName;
    }}
    startScreen.style.display = "none";
    examScreen.style.display = "block";
    resultScreen.style.display = "none";
    submitBtn.style.display = "inline-block";
    retryBtn.style.display = "none";
    renderQuestions();
    startTimeMs = Date.now();
    startTimer();
  }});

  submitBtn.addEventListener("click", () => gradeExam(false));

  retryBtn.addEventListener("click", () => {{
    resultScreen.style.display = "none";
    submitBtn.style.display = "inline-block";
    retryBtn.style.display = "none";
    renderQuestions();
    startTimeMs = Date.now();
    startTimer();
    examScreen.scrollIntoView({{ behavior: "smooth" }});
  }});

  document.getElementById("ab-wa-share-btn").addEventListener("click", () => {{
    window.open("https://wa.me/?text=" + encodeURIComponent(lastScoreSummary), "_blank");
  }});

  lbRefresh.addEventListener("click", loadLeaderboard);
  loadLeaderboard();
}})();
</script>
"""


def get_blogger_service():
    client_id = os.environ.get("BLOGGER_CLIENT_ID", "").strip()
    client_secret = os.environ.get("BLOGGER_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("BLOGGER_REFRESH_TOKEN", "").strip()

    if client_id and client_secret and refresh_token:
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
            scopes=["https://www.googleapis.com/auth/blogger"],
        )
        creds.refresh(Request())
        return build("blogger", "v3", credentials=creds)

    token_path = ROOT / "token.json"
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(
            str(token_path), ["https://www.googleapis.com/auth/blogger"]
        )
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        return build("blogger", "v3", credentials=creds)

    raise RuntimeError("Missing Blogger credentials!")


def share_live_exam_to_whatsapp(exam_meta: dict, post_url: str):
    count_bn = to_bn(exam_meta["count"])
    min_bn = to_bn(exam_meta["minutes"])
    neg_bn = to_bn(f"{exam_meta['neg_mark']:.2f}")

    msg = (
        f"🔴 আজকের লাইভ এক্সাম শুরু হয়েছে! — AllBook.bd\n\n"
        f"📚 {exam_meta['full_title']}\n"
        f"📝 মোট প্রশ্ন: {count_bn}টি MCQ (১০০% যাচাইকৃত বিগত সাল + রেফারেন্স)\n"
        f"⏱ সময়: {min_bn} মিনিট | ➖ নেগেটিভ মার্ক: -{neg_bn}\n"
        f"🏆 ফলাফল: তাৎক্ষণিক রেজাল্ট, ব্যাখ্যা ও লাইভ মেরিট লিস্ট\n\n"
        f"🔗 এখনই পরীক্ষা দিন:\n{post_url}\n\n"
        f"#LiveExam #BCS #{exam_meta.get('bcs_num', 51)}thBCS #PrimaryJob #AllBookBD"
    )

    wa_id = os.environ.get("GREEN_API_ID", "").strip()
    wa_token = os.environ.get("GREEN_API_TOKEN", "").strip()
    wa_group = os.environ.get("WHATSAPP_GROUP_ID", "").strip()
    wa_api_url = os.environ.get("GREEN_API_URL", "").strip().rstrip("/")

    if wa_id and wa_token and wa_group:
        if not wa_api_url:
            if len(wa_id) >= 10 and wa_id[:4].isdigit():
                wa_api_url = f"https://{wa_id[:4]}.api.greenapi.com"
            else:
                wa_api_url = "https://api.green-api.com"
        try:
            url = f"{wa_api_url}/waInstance{wa_id}/sendMessage/{wa_token}"
            payload = {"chatId": wa_group, "message": msg}
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                body = r.read().decode("utf-8", errors="replace")
                print(f"[WHATSAPP] Live Exam shared! Status: {r.status} | {body[:200]}")
        except urllib.error.HTTPError as e:
            print(f"[WHATSAPP WARN] HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:300]}")
        except Exception as e:
            print(f"[WHATSAPP WARN] Could not share: {e}")
    else:
        print("[WHATSAPP] Skipping share (secrets not configured).")

    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or "@allbook_bd"
    if tg_token and tg_chat:
        try:
            url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            payload = {"chat_id": tg_chat, "text": msg}
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                print(f"[TELEGRAM] Live Exam shared to {tg_chat}! Status: {r.status}")
        except urllib.error.HTTPError as e:
            print(f"[TELEGRAM WARN] HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:300]}")
        except Exception as e:
            print(f"[TELEGRAM WARN] Could not share: {e}")
    else:
        print("[TELEGRAM] Skipping share (TELEGRAM_BOT_TOKEN not configured).")


BCS_CYCLE_FILE = ROOT / "data" / "bcs_cycle.json"


def get_active_bcs_cycle() -> tuple[int, str]:
    """Read active BCS cycle from data/bcs_cycle.json and auto-advance once exam_date passes."""
    bcs_num = 51
    if BCS_CYCLE_FILE.exists():
        try:
            cfg = json.loads(BCS_CYCLE_FILE.read_text(encoding="utf-8"))
            bcs_num = int(cfg.get("active_bcs_number", 51))
            exam_date = str(cfg.get("exam_date", "")).strip()
            auto_adv = bool(cfg.get("auto_advance_after_exam", True))
            today_bd = datetime.now(BD_TZ).strftime("%Y-%m-%d")
            if auto_adv and exam_date and re.match(r"^\d{4}-\d{2}-\d{2}$", exam_date) and today_bd > exam_date:
                bcs_num += 1
                cfg["active_bcs_number"] = bcs_num
                cfg["exam_date"] = ""
                BCS_CYCLE_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(f"[BCS CYCLE] Exam date {exam_date} passed -> auto-switched to {bcs_num}th BCS!")
        except Exception as e:
            print(f"[BCS CYCLE WARN] Could not parse bcs_cycle.json: {e}")
    return bcs_num, f"{to_bn(bcs_num)}তম বিসিএস"


def build_today_meta(day_override: str | None = None) -> dict:
    now_bd = datetime.now(BD_TZ)
    wd = DAY_NAME_TO_WEEKDAY[day_override.lower()] if day_override else now_bd.weekday()
    sched = WEEKLY_SCHEDULE[wd]
    date_iso = now_bd.strftime("%Y-%m-%d")
    date_bn = format_bn_date(now_bd)
    slug = f"live-exam-{date_iso}-{sched['key']}"

    bcs_num, active_bcs_bn = get_active_bcs_cycle()
    title_prefix = sched["title_prefix"]
    labels = list(sched["labels"])
    if sched["key"] == "sat":
        title_prefix = f"{active_bcs_bn} প্রিলিমিনারি স্পেশাল লাইভ এক্সাম"
        if active_bcs_bn not in labels:
            labels.append(active_bcs_bn)
    elif sched["key"] == "fri":
        if active_bcs_bn not in labels:
            labels.append(active_bcs_bn)

    full_title = f"{title_prefix} — {date_bn} | AllBook.bd"

    return {
        "slug": slug,
        "date_iso": date_iso,
        "date_bn": date_bn,
        "day_bn": sched["day_bn"],
        "key": sched["key"],
        "category": sched["category"],
        "title_prefix": title_prefix,
        "short_tag": sched["short_tag"],
        "full_title": full_title,
        "count": sched["count"],
        "minutes": sched["minutes"],
        "neg_mark": sched["neg_mark"],
        "labels": labels,
        "bcs_num": bcs_num,
        "active_bcs_bn": active_bcs_bn,
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser()
    parser.add_argument("--validate", action="store_true", help="Validate data/question_bank.json only")
    parser.add_argument("--step", choices=["thumb", "publish"], help="Execution step")
    parser.add_argument("--draft", action="store_true", help="Publish as Draft instead of Live")
    parser.add_argument("--day", choices=list(DAY_NAME_TO_WEEKDAY.keys()), help="Override day schedule (e.g. fri)")
    args = parser.parse_args()

    questions = load_bank()
    errors = validate_bank(questions)
    if errors:
        print(f"[ERROR] Question bank validation failed ({len(errors)} issues):")
        for err in errors[:20]:
            print("  -", err)
        sys.exit(1)

    print(f"[OK] Question bank validated: {len(questions)} verified MCQs with references & source platforms.")
    if args.validate:
        return

    if not args.step:
        parser.error("Provide --validate or --step thumb|publish")

    if args.step == "thumb":
        exam_meta = build_today_meta(args.day)
        generate_exam_thumbnail(exam_meta)
        PENDING_EXAM_FILE.write_text(json.dumps(exam_meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[READY] Prepared Live Exam thumbnail: {exam_meta['full_title']}")
        return

    if args.step == "publish":
        if PENDING_EXAM_FILE.exists():
            exam_meta = json.loads(PENDING_EXAM_FILE.read_text(encoding="utf-8"))
        else:
            exam_meta = build_today_meta(args.day)

        history = load_history()
        selected = select_exam_questions(
            questions=questions,
            category=exam_meta["category"],
            count=exam_meta["count"],
            history=history,
            seed_str=exam_meta["slug"],
        )

        thumb_url = f"{RAW_BASE}/thumbs/{exam_meta['slug']}.webp"
        post_html = render_live_exam_post_html(exam_meta, selected, thumb_url)

        svc = get_blogger_service()
        post_body = {
            "kind": "blogger#post",
            "title": exam_meta["full_title"],
            "content": post_html,
            "labels": exam_meta["labels"],
        }
        created = svc.posts().insert(blogId=BLOG_ID, body=post_body, isDraft=args.draft).execute()
        post_url = created.get("url", "(draft)")
        print(f"[PUBLISHED] {'DRAFT' if args.draft else 'LIVE'}: {created.get('title')}")
        print(f"            URL: {post_url}")

        # Update question usage history
        for q in selected:
            history.setdefault("used", {})[q["id"]] = exam_meta["date_iso"]
        history.setdefault("exams", []).append({
            "slug": exam_meta["slug"],
            "date": exam_meta["date_iso"],
            "category": exam_meta["category"],
            "count": len(selected),
            "url": post_url,
        })
        save_history(history)
        if PENDING_EXAM_FILE.exists():
            PENDING_EXAM_FILE.unlink()

        if not args.draft and post_url.startswith("http"):
            share_live_exam_to_whatsapp(exam_meta, post_url)


if __name__ == "__main__":
    main()
