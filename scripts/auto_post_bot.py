#!/usr/bin/env python3
"""
AllBook.bd — Automated Daily AdSense-Safe Post Publisher
- Generates a fixed, consistent Emerald-Teal & Gold 1344x756 WebP thumbnail
  with crisp Bengali main keywords (via Headless Chrome + Hind Siliguri font)
- Generates 100% original, SEO-optimized Bengali content via Groq (free) or Gemini API
  in structured JSON and renders it into ONE fixed, uniform HTML/CSS post template
- Inserts SEO <img> + <span><!--more--></span> after intro paragraph
- Publishes directly to AllBook.bd via Blogger API v3 (OAuth Refresh Token)
- Optionally auto-shares published post to WhatsApp Group (Green-API) & Telegram Channel

Usage:
  python scripts/auto_post_bot.py --step thumb
  python scripts/auto_post_bot.py --step publish [--draft]
"""

import argparse
import html as html_lib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from PIL import Image, ImageDraw, ImageFont

BD_TZ = timezone(timedelta(hours=6))
ROOT = Path(__file__).resolve().parent.parent
QUEUE_FILE = ROOT / "data" / "topics_queue.json"
THUMBS_DIR = ROOT / "thumbs"
PENDING_FILE = ROOT / "data" / ".pending_topic.json"

BLOG_ID = os.environ.get("BLOGGER_BLOG_ID", "2310551399154438372")
GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "iqranbd6322/allbook-exams")
RAW_BASE = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main"

# Brand Theme Constants (Fixed across ALL posts & thumbnails)
BRAND_PRIMARY = "#097969"      # Emerald Teal
BRAND_DARK = "#064e3b"         # Deep Emerald
BRAND_GOLD = "#f5c542"         # Warm Gold Accent
BRAND_TEXT = "#1f2937"         # Charcoal Body Text
BRAND_SOFT_BG = "#f0fdf4"      # Soft Mint Box Background


def load_queue():
    return json.loads(QUEUE_FILE.read_text(encoding="utf-8"))


def save_queue(data):
    QUEUE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def pick_next_topic(data):
    published_slugs = set(data.get("published", []))
    for item in data.get("queue", []):
        if item["slug"] not in published_slugs:
            return item
    return None


def find_browser_executable() -> str | None:
    """Locate Chrome/Chromium/Edge for crisp Bengali HTML-to-WebP thumbnail rendering."""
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


def split_bengali_headline(title: str) -> tuple[str, str]:
    """Split a Bengali article title into a punchy main keyword headline + subtitle."""
    for sep in (":", "—", "–", "|"):
        if sep in title:
            left, right = title.split(sep, 1)
            if left.strip() and right.strip():
                return left.strip(), right.strip()
    words = title.split()
    if len(words) > 4:
        return " ".join(words[:3]), " ".join(words[3:])
    return title, "বিসিএস, প্রাইমারি, ব্যাংক ও সরকারি চাকরি প্রস্তুতি"


def build_thumbnail_html(topic: dict) -> str:
    """
    Fixed, original high-CTR AllBook.bd 1344x756 Bengali thumbnail template:
    - Bright soft aqua-mint subtle radial burst background (high visibility on mobile & Discover)
    - Centered bold Bengali main keyword + subtitle with crisp white sticker-outline
    - 3 original sleek study-guide cards showing topic-specific Bengali keywords
    - Curved Deep Emerald bottom banner with warm gold rim + AllBook.bd branding
    """
    main_kw, sub_bn = split_bengali_headline(topic["title"])
    main_kw_esc = html_lib.escape(main_kw)
    sub_bn_esc = html_lib.escape(sub_bn)

    # 3 Bengali card labels (topic-aware or clean defaults, never cutting a word mid-character)
    def short_bn(text: str, limit: int = 26) -> str:
        if len(text) <= limit:
            return text
        words = text.split()
        out = ""
        for w in words:
            cand = (out + " " + w).strip()
            if len(cand) <= limit:
                out = cand
            else:
                break
        return out or text[:limit]

    raw_tags = topic.get("bnKeywords")
    if not raw_tags or len(raw_tags) < 3:
        raw_tags = ["সহজ শর্টকাট নিয়ম", short_bn(main_kw, 26), "বিগত প্রশ্ন সমাধান"]
    card_left = html_lib.escape(str(raw_tags[0]))
    card_mid = html_lib.escape(str(raw_tags[1]))
    card_right = html_lib.escape(str(raw_tags[2]))

    # Dynamic headline sizing so short or long Bengali keywords stay balanced
    kw_len = len(main_kw)
    if kw_len <= 18:
        h1_size = "82px"
    elif kw_len <= 28:
        h1_size = "68px"
    else:
        h1_size = "56px"

    sub_len = len(sub_bn)
    sub_size = "36px" if sub_len <= 44 else "30px"

    return f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@600;700&display=swap" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1344px;
    height: 756px;
    overflow: hidden;
    font-family: 'Hind Siliguri', 'Noto Sans Bengali', 'SolaimanLipi', sans-serif;
    background: #ecfdf5;
  }}
  .canvas {{
    position: relative;
    width: 1344px;
    height: 756px;
    overflow: hidden;
    /* Original bright soft mint-ivory subtle sunburst */
    background:
      radial-gradient(circle at 50% 42%, rgba(255, 255, 255, 0.92) 0%, rgba(236, 253, 245, 0.45) 44%, rgba(167, 243, 208, 0.55) 100%),
      repeating-conic-gradient(
        from 0deg at 50% 48%,
        rgba(16, 185, 129, 0.11) 0deg 10deg,
        rgba(255, 255, 255, 0.55) 10deg 20deg
      );
    display: flex;
    flex-direction: column;
    align-items: center;
  }}
  /* Subtle corner accents */
  .top-pill {{
    margin-top: 26px;
    padding: 6px 24px;
    border-radius: 999px;
    background: #064e3b;
    color: #fef08a;
    font-size: 21px;
    font-weight: 700;
    letter-spacing: 0.3px;
    box-shadow: 0 6px 16px rgba(6, 78, 59, 0.18);
    z-index: 3;
  }}
  .title-wrap {{
    position: relative;
    z-index: 3;
    text-align: center;
    padding: 12px 60px 0 60px;
    max-width: 1240px;
  }}
  .headline {{
    font-size: {h1_size};
    font-weight: 700;
    line-height: 1.15;
    color: #be123c;
    paint-order: stroke fill;
    -webkit-text-stroke: 12px #ffffff;
    filter: drop-shadow(0 6px 12px rgba(15, 23, 42, 0.16));
  }}
  .subtitle {{
    margin-top: 10px;
    font-size: {sub_size};
    font-weight: 700;
    line-height: 1.28;
    color: #065f46;
    paint-order: stroke fill;
    -webkit-text-stroke: 8px #ffffff;
    filter: drop-shadow(0 4px 8px rgba(15, 23, 42, 0.12));
  }}
  /* Centerpiece 3 Original Study-Guide Cards */
  .cards-stage {{
    position: relative;
    z-index: 2;
    margin-top: 22px;
    display: flex;
    align-items: flex-end;
    justify-content: center;
    gap: 24px;
    height: 300px;
  }}
  .guide-card {{
    width: 248px;
    height: 276px;
    border-radius: 18px;
    padding: 18px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 18px 34px rgba(15, 23, 42, 0.22);
    border: 4px solid #ffffff;
    position: relative;
  }}
  .card-left {{
    background: linear-gradient(155deg, #0f766e 0%, #064e3b 100%);
    transform: rotate(-7deg) translateY(14px);
  }}
  .card-mid {{
    width: 272px;
    height: 298px;
    background: linear-gradient(155deg, #1d4ed8 0%, #1e3a8a 100%);
    transform: translateY(-4px);
    z-index: 3;
  }}
  .card-right {{
    background: linear-gradient(155deg, #d97706 0%, #b45309 100%);
    transform: rotate(7deg) translateY(14px);
  }}
  .card-badge {{
    display: inline-block;
    align-self: flex-start;
    padding: 4px 12px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.20);
    color: #fef9c3;
    font-size: 16px;
    font-weight: 700;
  }}
  .card-label-box {{
    background: #ffffff;
    border-radius: 12px;
    padding: 14px 12px;
    text-align: center;
    box-shadow: 0 4px 10px rgba(0, 0, 0, 0.12);
  }}
  .card-label-title {{
    font-size: 23px;
    font-weight: 700;
    color: #0f172a;
    line-height: 1.25;
  }}
  .card-label-sub {{
    margin-top: 4px;
    font-size: 16px;
    font-weight: 600;
    color: #097969;
  }}
  .card-lines {{
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 0 6px 6px 6px;
  }}
  .c-line {{
    height: 8px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.32);
  }}
  .c-line.short {{ width: 68%; }}
  /* Curved Deep Emerald Bottom Banner */
  .bottom-arc {{
    position: absolute;
    left: -80px;
    right: -80px;
    bottom: -145px;
    height: 295px;
    border-radius: 50% 50% 0 0 / 72px 72px 0 0;
    background: linear-gradient(180deg, #065f46 0%, #022c22 100%);
    border-top: 8px solid #f5c542;
    box-shadow: 0 -10px 28px rgba(2, 44, 34, 0.25);
    z-index: 4;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding-top: 26px;
  }}
  .cta-main {{
    color: #ffffff;
    font-size: 46px;
    font-weight: 700;
    line-height: 1.12;
    letter-spacing: 0.4px;
  }}
  .cta-brand {{
    margin-top: 4px;
    color: #f5c542;
    font-size: 32px;
    font-weight: 700;
    letter-spacing: 0.8px;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="top-pill">★ বিসিএস • প্রাইমারি • ব্যাংক • NTRCA প্রস্তুতি</div>

    <div class="title-wrap">
      <div class="headline">{main_kw_esc}</div>
      <div class="subtitle">{sub_bn_esc}</div>
    </div>

    <div class="cards-stage">
      <div class="guide-card card-left">
        <span class="card-badge">অধ্যায় ১</span>
        <div class="card-label-box">
          <div class="card-label-title">{card_left}</div>
          <div class="card-label-sub">AllBook.bd নোট</div>
        </div>
        <div class="card-lines">
          <div class="c-line"></div>
          <div class="c-line short"></div>
        </div>
      </div>

      <div class="guide-card card-mid">
        <span class="card-badge">★ মূল গাইড</span>
        <div class="card-label-box">
          <div class="card-label-title">{card_mid}</div>
          <div class="card-label-sub">সম্পূর্ণ প্রস্তুতি ২০২৬</div>
        </div>
        <div class="card-lines">
          <div class="c-line"></div>
          <div class="c-line"></div>
          <div class="c-line short"></div>
        </div>
      </div>

      <div class="guide-card card-right">
        <span class="card-badge">MCQ টেস্ট</span>
        <div class="card-label-box">
          <div class="card-label-title">{card_right}</div>
          <div class="card-label-sub">ব্যাখ্যাসহ সমাধান</div>
        </div>
        <div class="card-lines">
          <div class="c-line"></div>
          <div class="c-line short"></div>
        </div>
      </div>
    </div>

    <div class="bottom-arc">
      <div class="cta-main">ফ্রি নোট ও প্রশ্ন সমাধান</div>
      <div class="cta-brand">www.AllBook.bd</div>
    </div>
  </div>
</body>
</html>"""


def generate_thumbnail(topic: dict) -> Path:
    """Create a crisp 1344x756 Emerald-Teal & Gold WebP thumbnail with Bengali keywords."""
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = THUMBS_DIR / f"{topic['slug']}.webp"

    browser = find_browser_executable()
    if browser:
        with tempfile.TemporaryDirectory() as tmpdir:
            html_file = Path(tmpdir) / "thumb.html"
            png_file = Path(tmpdir) / "thumb.png"
            html_file.write_text(build_thumbnail_html(topic), encoding="utf-8")

            cmd = [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                "--virtual-time-budget=5000",
                "--window-size=1344,756",
                f"--screenshot={png_file}",
                html_file.as_uri(),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
            if png_file.exists():
                with Image.open(png_file) as im:
                    im = im.convert("RGB").resize((1344, 756), Image.Resampling.LANCZOS)
                    im.save(out_path, "WEBP", quality=90)
                print(f"[THUMB] Saved {out_path} ({out_path.stat().st_size // 1024} KB) via headless browser")
                return out_path

    # Fallback (only if headless browser is unavailable): Emerald-Teal Pillow thumbnail
    W, H = 1344, 756
    img = Image.new("RGB", (W, H), (6, 78, 59))
    draw = ImageDraw.Draw(img)
    for x in range(W):
        ratio = x / W
        r = int(4 + (9 - 4) * ratio)
        g = int(47 + (121 - 47) * ratio)
        b = int(46 + (105 - 46) * ratio)
        draw.line([(x, 0), (x, H)], fill=(r, g, b))
    draw.rounded_rectangle([76, 86, 360, 152], radius=33, fill=(4, 47, 46), outline=(245, 197, 66), width=3)
    draw.text((120, 104), "AllBook.bd", font=ImageFont.load_default(), fill=(255, 255, 255))
    draw.text((76, 260), topic.get("thumbTitle", "GOVT JOB PREP").upper(), font=ImageFont.load_default(), fill=(255, 255, 255))
    img.save(out_path, "WEBP", quality=88)
    print(f"[THUMB] Saved fallback {out_path} ({out_path.stat().st_size // 1024} KB)")
    return out_path


def render_fixed_article_html(topic: dict, content: dict) -> str:
    """
    ONE fixed, uniform AllBook.bd HTML/CSS template for every single post.
    Ensures every post shares the exact same Emerald-Teal (#097969) design,
    clean typography, responsive table, Q&A cards, FAQ boxes, and internal tool links.
    """
    esc = html_lib.escape

    intro_paras = content.get("intro", [])
    if isinstance(intro_paras, str):
        intro_paras = [intro_paras]
    intro_paras = [p.strip() for p in intro_paras if str(p).strip()]
    if not intro_paras:
        intro_paras = [f"{topic['title']} — বাংলাদেশের সকল সরকারি চাকরির পরীক্ষার জন্য অত্যন্ত গুরুত্বপূর্ণ একটি অধ্যায়।"]

    parts: list[str] = [
        f'<div style="font-family:\'Kohinoor Bangla\',\'Hind Siliguri\',sans-serif;line-height:1.9;color:{BRAND_TEXT};font-size:16.5px;">'
    ]

    # Intro + <!--more--> immediately after first paragraph
    parts.append(f'  <p style="margin:0 0 14px 0;">{esc(intro_paras[0])}</p>')
    parts.append("  <span><!--more--></span>")
    for p in intro_paras[1:]:
        parts.append(f'  <p style="margin:0 0 14px 0;">{esc(p)}</p>')

    # Main Content Sections
    for idx, sec in enumerate(content.get("sections", []), start=1):
        heading = str(sec.get("heading", "")).strip()
        if heading:
            parts.append(
                f'  <h2 style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;'
                f'padding-bottom:8px;margin:28px 0 14px 0;font-size:21px;font-weight:700;">'
                f"{esc(heading)}</h2>"
            )
        body = str(sec.get("body", "")).strip()
        if body:
            parts.append(f'  <p style="margin:0 0 14px 0;">{esc(body)}</p>')
        bullets = sec.get("bullets", [])
        if bullets:
            parts.append('  <ul style="margin:0 0 16px 0;padding-left:22px;">')
            for b in bullets:
                b_str = str(b).strip()
                if b_str:
                    parts.append(f'    <li style="margin-bottom:8px;">{esc(b_str)}</li>')
            parts.append("  </ul>")

    # Fixed Responsive Table Section
    tbl = content.get("table") or {}
    tbl_headers = tbl.get("headers", [])
    tbl_rows = tbl.get("rows", [])
    if tbl_headers and tbl_rows:
        tbl_title = str(tbl.get("title", "গুরুত্বপূর্ণ সারসংক্ষেপ ও চার্ট")).strip()
        parts.append(
            f'  <h2 style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;'
            f'padding-bottom:8px;margin:28px 0 14px 0;font-size:21px;font-weight:700;">'
            f"{esc(tbl_title)}</h2>"
        )
        parts.append('  <div style="overflow-x:auto;margin:16px 0 22px 0;">')
        parts.append('    <table style="width:100%;border-collapse:collapse;border:1px solid #d1d5db;font-size:15.5px;">')
        parts.append("      <thead>")
        parts.append(f'        <tr style="background:{BRAND_PRIMARY};color:#ffffff;">')
        for h in tbl_headers:
            parts.append(f'          <th style="padding:11px 12px;border:1px solid #047857;text-align:left;">{esc(str(h))}</th>')
        parts.append("        </tr>")
        parts.append("      </thead>")
        parts.append("      <tbody>")
        for r_idx, row in enumerate(tbl_rows):
            bg = "#f9fafb" if r_idx % 2 == 1 else "#ffffff"
            parts.append(f'        <tr style="background:{bg};">')
            for c_idx, cell in enumerate(row):
                cell_html = f"<strong>{esc(str(cell))}</strong>" if c_idx == 0 else esc(str(cell))
                parts.append(f'          <td style="padding:10px 12px;border:1px solid #d1d5db;">{cell_html}</td>')
            parts.append("        </tr>")
        parts.append("      </tbody>")
        parts.append("    </table>")
        parts.append("  </div>")

    # Fixed Exam Q&A / MCQ Section
    mcqs = content.get("mcqs", [])
    if mcqs:
        parts.append(
            f'  <h2 style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;'
            f'padding-bottom:8px;margin:28px 0 16px 0;font-size:21px;font-weight:700;">'
            f"বিগত সালের গুরুত্বপূর্ণ প্রশ্নোত্তর ও ব্যাখ্যা</h2>"
        )
        parts.append('  <ol style="margin:0 0 20px 0;padding-left:0;list-style:none;">')
        for i, item in enumerate(mcqs, start=1):
            q = esc(str(item.get("question", "")).strip())
            a = esc(str(item.get("answer", "")).strip())
            exp = esc(str(item.get("explanation", "")).strip())
            if not q:
                continue
            exp_line = f'<div style="color:#4b5563;font-size:15px;margin-top:4px;"><strong>ব্যাখ্যা:</strong> {exp}</div>' if exp else ""
            parts.append(
                f'    <li style="background:#f8fafc;border-left:4px solid {BRAND_PRIMARY};'
                f'border-radius:6px;padding:12px 15px;margin-bottom:12px;">'
                f'<div style="font-weight:700;color:#111827;">প্রশ্ন {i}: {q}</div>'
                f'<div style="color:{BRAND_DARK};font-weight:700;margin-top:5px;">উত্তর: {a}</div>'
                f"{exp_line}</li>"
            )
        parts.append("  </ol>")

    # Fixed FAQ Section
    faqs = content.get("faqs", [])
    if faqs:
        parts.append(
            f'  <h2 style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;'
            f'padding-bottom:8px;margin:28px 0 16px 0;font-size:21px;font-weight:700;">'
            f"সাধারণ জিজ্ঞাসা (FAQ)</h2>"
        )
        for fq in faqs:
            q = esc(str(fq.get("q", "")).strip())
            a = esc(str(fq.get("a", "")).strip())
            if q and a:
                parts.append(
                    f'  <div style="background:#ffffff;border:1px solid #d1fae5;border-radius:8px;'
                    f'padding:13px 16px;margin-bottom:12px;">'
                    f'<div style="font-weight:700;color:{BRAND_DARK};margin-bottom:4px;">❓ {q}</div>'
                    f'<div style="color:{BRAND_TEXT};">{a}</div></div>'
                )

    # Fixed Conclusion & AllBook.bd Free Tools Box
    conclusion = str(content.get("conclusion", "")).strip() or (
        "নিয়মিত অনুশীলন এবং বিগত সালের প্রশ্ন বিশ্লেষণ করলে যেকোনো সরকারি চাকরির পরীক্ষায় ভালো নম্বর পাওয়া সম্ভব। "
        "প্রতিদিনের নতুন নোট ও মডেল টেস্ট পেতে AllBook.bd-এর সাথেই থাকুন।"
    )
    parts.append(
        f'  <div style="background:{BRAND_SOFT_BG};border:1.5px solid {BRAND_PRIMARY};'
        f'border-radius:10px;padding:18px 20px;margin-top:26px;">'
        f'<h3 style="margin:0 0 10px 0;color:{BRAND_DARK};font-size:19px;">উপসংহার ও প্রয়োজনীয় ফ্রি টুলস</h3>'
        f'<p style="margin:0 0 12px 0;">{esc(conclusion)}</p>'
        f'<ul style="margin:0;padding-left:20px;">'
        f'<li style="margin-bottom:6px;"><a href="/p/teletalk-photo-signature-resizer.html" style="color:{BRAND_PRIMARY};font-weight:700;text-decoration:none;">টেলিটক ছবি ও স্বাক্ষর রিসাইজার (ফ্রি টুল)</a></li>'
        f'<li style="margin-bottom:6px;"><a href="/p/govt-job-age-calculator.html" style="color:{BRAND_PRIMARY};font-weight:700;text-decoration:none;">সরকারি চাকরির বয়স ক্যালকুলেটর</a></li>'
        f'<li><a href="/2026/12/daily-free-job-mcq-model-test-01.html" style="color:{BRAND_PRIMARY};font-weight:700;text-decoration:none;">ডেইলি ফ্রি জব MCQ মডেল টেস্ট দিন</a></li>'
        f"</ul></div>"
    )

    parts.append("</div>")
    return "\n".join(parts)


def parse_json_response(raw: str) -> dict:
    """Safely extract JSON object from LLM output."""
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def call_ai_text(prompt: str) -> str:
    """Call Groq (auto-discovering active chat models) or Gemini API."""
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not groq_key and not gemini_key:
        raise RuntimeError("Missing GROQ_API_KEY or GEMINI_API_KEY environment variable!")

    if groq_key:
        groq_headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {groq_key}",
            "User-Agent": "AllBookAutoPublisher/1.0",
        }
        candidate_models = [
            "openai/gpt-oss-120b",
            "llama-3.3-70b-versatile",
            "qwen/qwen3.8-27b",
            "openai/gpt-oss-20b",
            "llama-3.1-8b-instant",
        ]
        try:
            m_req = urllib.request.Request(
                "https://api.groq.com/openai/v1/models",
                headers=groq_headers,
                method="GET",
            )
            with urllib.request.urlopen(m_req, timeout=20) as m_resp:
                m_data = json.loads(m_resp.read().decode("utf-8"))
            skip_kw = ("whisper", "tts", "guard", "orpheus", "playai", "embed", "moderation")
            available = [
                m["id"]
                for m in m_data.get("data", [])
                if m.get("id") and not any(k in m["id"].lower() for k in skip_kw)
            ]
            print(f"[GROQ] Available chat models: {available[:10]}")
            ordered = [m for m in candidate_models if m in available] + [
                m for m in available if m not in candidate_models
            ]
            if ordered:
                candidate_models = ordered
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            print(f"[GROQ MODELS WARN] HTTP {e.code}: {err_body}")
        except Exception as e:
            print(f"[GROQ MODELS WARN] {e}")

        last_err = None
        for model_id in candidate_models[:5]:
            try:
                url = "https://api.groq.com/openai/v1/chat/completions"
                payload = {
                    "model": model_id,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.6,
                    "max_tokens": 6000,
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=groq_headers,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=60) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                print(f"[AI] Generated content via Groq ({model_id})")
                return res["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="replace")
                print(f"[GROQ WARN] ({model_id}) HTTP {e.code}: {err_body}")
                last_err = e
            except Exception as e:
                print(f"[GROQ WARN] ({model_id}) {e}")
                last_err = e

        if not gemini_key and last_err is not None:
            raise last_err

    # Gemini API fallback
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.6, "maxOutputTokens": 6000},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    print("[AI] Generated content via Gemini (gemini-2.5-flash)")
    return res["candidates"][0]["content"]["parts"][0]["text"]


def generate_article_html(topic: dict) -> str:
    """Ask AI for structured JSON only, then render into our ONE fixed HTML/CSS template."""
    prompt = f"""তুমি বাংলাদেশের সবচেয়ে নির্ভরযোগ্য চাকরি প্রস্তুতি ওয়েবসাইট AllBook.bd-এর একজন সিনিয়র সম্পাদক।
নিচের বিষয়ে ১০০% মৌলিক, তথ্যনির্ভর, নির্ভুল এবং Google AdSense ও SEO-ফ্রেন্ডলি বাংলা আর্টিকেলের কন্টেন্ট শুধুমাত্র একটি valid JSON অবজেক্ট আকারে দাও।

শিরোনাম: {topic['title']}
মূল আলোচ্য বিষয়: {topic['focus']}

কঠোর নিয়মাবলি:
1. শুধুমাত্র valid JSON আউটপুট দাও (কোনো markdown ব্যাকটিক ```json বা বাড়তি লেখা দেবে না, কোনো HTML ট্যাগ দেবে না)।
2. কোনো কাল্পনিক/ভুয়া পরীক্ষার তারিখ বা কপিরাইটেড PDF ডাউনলোডের কথা লিখবে না।
3. মোট লেখা যেন সমৃদ্ধ ও বিস্তারিত (৮০০–১০০০ শব্দ) হয়।
4. JSON-এর ঠিক এই কাঠামো অনুসরণ করো:
{{
  "intro": ["২-৩ লাইনের আকর্ষণীয় প্রথম অনুচ্ছেদ", "দ্বিতীয় অনুচ্ছেদ (এই আর্টিকেলে কী থাকছে)"],
  "sections": [
    {{
      "heading": "১. প্রথম সেকশনের শিরোনাম",
      "body": "বিস্তারিত সহজবোধ্য ব্যাখ্যা",
      "bullets": ["গুরুত্বপূর্ণ পয়েন্ট ১", "গুরুত্বপূর্ণ পয়েন্ট ২", "গুরুত্বপূর্ণ পয়েন্ট ৩"]
    }},
    {{
      "heading": "২. দ্বিতীয় সেকশনের শিরোনাম",
      "body": "বিস্তারিত ব্যাখ্যা ও শর্টকাট কৌশল",
      "bullets": ["পয়েন্ট ১", "পয়েন্ট ২", "পয়েন্ট ৩"]
    }},
    {{
      "heading": "৩. তৃতীয় সেকশনের শিরোনাম",
      "body": "মনে রাখার টিপস ও পরীক্ষার কৌশল",
      "bullets": ["টিপস ১", "টিপস ২", "টিপস ৩"]
    }}
  ],
  "table": {{
    "title": "গুরুত্বপূর্ণ চার্ট / তুলনামূলক টেবিল",
    "headers": ["কলাম ১", "কলাম ২", "কলাম ৩"],
    "rows": [
      ["তথ্য ১", "ব্যাখ্যা ১", "উদাহরণ ১"],
      ["তথ্য ২", "ব্যাখ্যা ২", "উদাহরণ ২"],
      ["তথ্য ৩", "ব্যাখ্যা ৩", "উদাহরণ ৩"],
      ["তথ্য ৪", "ব্যাখ্যা ৪", "উদাহরণ ৪"],
      ["তথ্য ৫", "ব্যাখ্যা ৫", "উদাহরণ ৫"]
    ]
  }},
  "mcqs": [
    {{"question": "বিগত সালের গুরুত্বপূর্ণ প্রশ্ন ১?", "answer": "সঠিক উত্তর", "explanation": "সংক্ষিপ্ত নির্ভুল ব্যাখ্যা"}}
  ],
  "faqs": [
    {{"q": "সাধারণ প্রশ্ন ১?", "a": "সংক্ষিপ্ত ও স্পষ্ট উত্তর ১।"}},
    {{"q": "সাধারণ প্রশ্ন ২?", "a": "সংক্ষিপ্ত ও স্পষ্ট উত্তর ২।"}},
    {{"q": "সাধারণ প্রশ্ন ৩?", "a": "সংক্ষিপ্ত ও স্পষ্ট উত্তর ৩।"}}
  ],
  "conclusion": "২-৩ লাইনের অনুপ্রেরণামূলক উপসংহার।"
}}
বিশেষ দ্রষ্টব্য: "mcqs" অ্যারেতে অবশ্যই ১০ থেকে ১৫টি নির্ভুল বিগত সালের চাকরির প্রশ্নোত্তর দেবে।"""

    raw = call_ai_text(prompt)
    content = parse_json_response(raw)
    return render_fixed_article_html(topic, content)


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

    # Local fallback using token.json
    token_path = ROOT / "token.json"
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(
            str(token_path), ["https://www.googleapis.com/auth/blogger"]
        )
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        return build("blogger", "v3", credentials=creds)

    raise RuntimeError("Missing Blogger credentials (GitHub Secrets or local token.json)!")


def share_to_channels(title: str, post_url: str):
    """Optionally auto-share to WhatsApp Group (Green-API) and/or Telegram Channel."""
    msg = (
        f"📘 নতুন চাকরি প্রস্তুতি গাইড — AllBook.bd\n\n"
        f"📌 {title}\n\n"
        f"🔗 বিস্তারিত পড়ুন ও অনুশীলন করুন:\n{post_url}\n\n"
        f"#BCS #PrimaryJob #BankJob #AllBookBD"
    )

    wa_id = os.environ.get("GREEN_API_ID", "").strip()
    wa_token = os.environ.get("GREEN_API_TOKEN", "").strip()
    wa_group = os.environ.get("WHATSAPP_GROUP_ID", "").strip()
    if wa_id and wa_token and wa_group:
        try:
            url = f"https://api.green-api.com/waInstance{wa_id}/sendMessage/{wa_token}"
            payload = {"chatId": wa_group, "message": msg}
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                print(f"[WHATSAPP] Shared to group! Status: {r.status}")
        except Exception as e:
            print(f"[WHATSAPP WARN] Could not share: {e}")

    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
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
                print(f"[TELEGRAM] Shared to channel! Status: {r.status}")
        except Exception as e:
            print(f"[TELEGRAM WARN] Could not share: {e}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", choices=["thumb", "publish"], required=True)
    parser.add_argument("--draft", action="store_true", help="Publish as Draft instead of Live")
    args = parser.parse_args()

    data = load_queue()
    topic = pick_next_topic(data)
    if not topic:
        print("[INFO] All topics in data/topics_queue.json have been published! Add new topics to continue.")
        sys.exit(0)

    if args.step == "thumb":
        generate_thumbnail(topic)
        PENDING_FILE.write_text(json.dumps(topic, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[READY] Prepared thumbnail for: {topic['title']}")
        return

    if args.step == "publish":
        if PENDING_FILE.exists():
            topic = json.loads(PENDING_FILE.read_text(encoding="utf-8"))

        thumb_url = f"{RAW_BASE}/thumbs/{topic['slug']}.webp"
        safe_title = topic["title"].replace('"', "'")
        img_html = (
            f'<div style="text-align:center;margin-bottom:18px;">'
            f'<img alt="{safe_title}" border="0" data-original-height="756" '
            f'data-original-width="1344" src="{thumb_url}" title="{safe_title}" '
            f'style="max-width:100%;height:auto;border-radius:10px;"/>'
            f"</div>\n"
        )

        body_html = generate_article_html(topic)
        full_html = img_html + body_html

        svc = get_blogger_service()
        post_body = {
            "kind": "blogger#post",
            "title": topic["title"],
            "content": full_html,
            "labels": topic.get("labels", ["Job Preparation"]),
        }
        created = svc.posts().insert(blogId=BLOG_ID, body=post_body, isDraft=args.draft).execute()
        post_url = created.get("url", "(draft)")
        print(f"[PUBLISHED] {'DRAFT' if args.draft else 'LIVE'}: {created.get('title')}")
        print(f"            URL: {post_url}")

        if topic["slug"] not in data["published"]:
            data["published"].append(topic["slug"])
        save_queue(data)
        if PENDING_FILE.exists():
            PENDING_FILE.unlink()

        if not args.draft and post_url.startswith("http"):
            share_to_channels(topic["title"], post_url)


if __name__ == "__main__":
    main()
