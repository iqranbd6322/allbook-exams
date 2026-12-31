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
import uuid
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
    Fixed, 100% original AllBook.bd 1344x756 Bengali thumbnail template:
    - Bright clean warm-ivory & soft-teal modern EdTech editorial canvas
    - Asymmetric split layout: big bold Bengali main keyword + feature chips on the left,
      sleek white interactive-style Study Sheet preview card + floating badge on the right
    - Clean flat dark-slate brand footer bar
    """
    main_kw, sub_bn = split_bengali_headline(topic["title"])
    main_kw_esc = html_lib.escape(main_kw)
    sub_bn_esc = html_lib.escape(sub_bn)

    def short_bn(text: str, limit: int = 24) -> str:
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
        raw_tags = ["সহজ শর্টকাট নিয়ম", "গুরুত্বপূর্ণ চার্ট", "বিগত প্রশ্ন সমাধান"]
    chip_1 = html_lib.escape(str(raw_tags[0]))
    chip_2 = html_lib.escape(str(raw_tags[1]))
    chip_3 = html_lib.escape(str(raw_tags[2]))
    card_kw = html_lib.escape(short_bn(main_kw, 24))

    kw_len = len(main_kw)
    if kw_len <= 18:
        h1_size = "74px"
    elif kw_len <= 28:
        h1_size = "62px"
    else:
        h1_size = "52px"

    sub_len = len(sub_bn)
    sub_size = "30px" if sub_len <= 48 else "26px"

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
    font-family: 'Hind Siliguri', 'Noto Sans Bengali', 'SolaimanLipi', sans-serif;
    background: #f8fafc;
  }}
  .canvas {{
    position: relative;
    width: 1344px;
    height: 756px;
    overflow: hidden;
    background:
      radial-gradient(circle at 90% 15%, rgba(13, 148, 136, 0.16) 0%, rgba(13, 148, 136, 0) 44%),
      radial-gradient(circle at 12% 85%, rgba(245, 158, 11, 0.15) 0%, rgba(245, 158, 11, 0) 42%),
      linear-gradient(125deg, #ffffff 0%, #f0fdfa 52%, #fefce8 100%);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .top-accent {{
    width: 100%;
    height: 10px;
    background: linear-gradient(90deg, #0d9488 0%, #0d9488 65%, #f59e0b 65%, #f59e0b 100%);
  }}
  .dot-pattern {{
    position: absolute;
    top: 84px;
    right: 48px;
    width: 210px;
    height: 140px;
    background-image: radial-gradient(rgba(13, 148, 136, 0.22) 2.5px, transparent 2.5px);
    background-size: 20px 20px;
    z-index: 1;
  }}
  .header-row {{
    position: relative;
    z-index: 3;
    padding: 28px 64px 0 64px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }}
  .brand-wrap {{
    display: flex;
    align-items: center;
    gap: 14px;
  }}
  .brand-icon {{
    width: 48px;
    height: 48px;
    border-radius: 14px;
    background: linear-gradient(135deg, #0f766e 0%, #14b8a6 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    color: #ffffff;
    font-size: 28px;
    font-weight: 700;
    box-shadow: 0 8px 18px rgba(13, 148, 136, 0.28);
  }}
  .brand-name {{
    font-size: 32px;
    font-weight: 700;
    color: #0f172a;
    letter-spacing: -0.3px;
  }}
  .brand-name span {{
    color: #0d9488;
  }}
  .exam-tag {{
    padding: 9px 22px;
    border-radius: 12px;
    background: #ffffff;
    border: 2px solid #ccfbf1;
    color: #0f766e;
    font-size: 21px;
    font-weight: 700;
    box-shadow: 0 6px 16px rgba(15, 23, 42, 0.06);
  }}
  .body-split {{
    position: relative;
    z-index: 3;
    flex: 1;
    padding: 18px 64px 26px 64px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 46px;
  }}
  .left-panel {{
    flex: 1;
    max-width: 740px;
  }}
  .kicker {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 18px;
    border-radius: 8px;
    background: #fef3c7;
    border-left: 5px solid #d97706;
    color: #92400e;
    font-size: 22px;
    font-weight: 700;
    margin-bottom: 18px;
  }}
  .headline {{
    font-size: {h1_size};
    font-weight: 700;
    line-height: 1.15;
    color: #0f172a;
    margin-bottom: 14px;
  }}
  .accent-underline {{
    display: flex;
    gap: 8px;
    margin-bottom: 20px;
  }}
  .u-teal {{
    width: 126px;
    height: 7px;
    border-radius: 999px;
    background: #0d9488;
  }}
  .u-gold {{
    width: 34px;
    height: 7px;
    border-radius: 999px;
    background: #f59e0b;
  }}
  .subtitle {{
    font-size: {sub_size};
    font-weight: 600;
    line-height: 1.42;
    color: #334155;
    margin-bottom: 28px;
  }}
  .chips-row {{
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
  }}
  .chip {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 9px 18px;
    border-radius: 12px;
    background: #ffffff;
    border: 2px solid #e2e8f0;
    color: #0f172a;
    font-size: 21px;
    font-weight: 700;
    box-shadow: 0 6px 14px rgba(15, 23, 42, 0.06);
  }}
  .chip-check {{
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: #0d9488;
    color: #ffffff;
    font-size: 15px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
  }}
  /* Right Side: Original Sleek Study Sheet Preview Card */
  .right-panel {{
    position: relative;
    width: 415px;
    flex-shrink: 0;
  }}
  .sheet-back {{
    position: absolute;
    inset: 14px -10px -14px 16px;
    border-radius: 24px;
    background: linear-gradient(145deg, #0d9488 0%, #0f766e 100%);
    opacity: 0.18;
    transform: rotate(3deg);
  }}
  .sheet-card {{
    position: relative;
    background: #ffffff;
    border-radius: 24px;
    border: 2px solid #e2e8f0;
    box-shadow: 0 24px 48px rgba(15, 23, 42, 0.12);
    overflow: hidden;
  }}
  .sheet-head {{
    background: linear-gradient(135deg, #0f766e 0%, #0d9488 100%);
    padding: 20px 24px;
    color: #ffffff;
  }}
  .sheet-head-mini {{
    font-size: 16px;
    font-weight: 600;
    color: #ccfbf1;
    margin-bottom: 4px;
  }}
  .sheet-head-title {{
    font-size: 25px;
    font-weight: 700;
    line-height: 1.25;
  }}
  .sheet-body {{
    padding: 20px 22px 22px 22px;
    display: flex;
    flex-direction: column;
    gap: 13px;
  }}
  .qa-item {{
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 14px;
    border-radius: 14px;
    background: #f8fafc;
    border: 1.5px solid #e2e8f0;
  }}
  .qa-num {{
    width: 34px;
    height: 34px;
    border-radius: 10px;
    background: #ccfbf1;
    color: #0f766e;
    font-size: 18px;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .qa-text {{
    font-size: 20px;
    font-weight: 700;
    color: #1e293b;
  }}
  .qa-sub {{
    font-size: 15px;
    font-weight: 600;
    color: #64748b;
  }}
  .sheet-pill {{
    margin-top: 4px;
    padding: 11px 16px;
    border-radius: 12px;
    background: #fef3c7;
    color: #92400e;
    font-size: 19px;
    font-weight: 700;
    text-align: center;
  }}
  .float-badge {{
    position: absolute;
    top: -18px;
    right: -14px;
    padding: 10px 18px;
    border-radius: 14px;
    background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
    color: #ffffff;
    font-size: 20px;
    font-weight: 700;
    box-shadow: 0 10px 22px rgba(217, 119, 6, 0.35);
    border: 3px solid #ffffff;
  }}
  .footer-strip {{
    position: relative;
    z-index: 3;
    background: #0f172a;
    padding: 16px 64px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: #f1f5f9;
    font-size: 23px;
    font-weight: 600;
  }}
  .footer-url {{
    color: #fbbf24;
    font-weight: 700;
    letter-spacing: 0.4px;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="top-accent"></div>
    <div class="dot-pattern"></div>

    <div class="header-row">
      <div class="brand-wrap">
        <div class="brand-icon">A</div>
        <div class="brand-name">AllBook<span>.bd</span></div>
      </div>
      <div class="exam-tag">বিসিএস • প্রাইমারি • ব্যাংক • NTRCA</div>
    </div>

    <div class="body-split">
      <div class="left-panel">
        <div class="kicker">২০২৬ সরকারি চাকরি প্রস্তুতি নোট</div>
        <div class="headline">{main_kw_esc}</div>
        <div class="accent-underline">
          <div class="u-teal"></div>
          <div class="u-gold"></div>
        </div>
        <div class="subtitle">{sub_bn_esc}</div>
        <div class="chips-row">
          <div class="chip"><span class="chip-check">✓</span>{chip_1}</div>
          <div class="chip"><span class="chip-check">✓</span>{chip_2}</div>
          <div class="chip"><span class="chip-check">✓</span>{chip_3}</div>
        </div>
      </div>

      <div class="right-panel">
        <div class="sheet-back"></div>
        <div class="sheet-card">
          <div class="sheet-head">
            <div class="sheet-head-mini">সম্পূর্ণ স্টাডি গাইড</div>
            <div class="sheet-head-title">{card_kw}</div>
          </div>
          <div class="sheet-body">
            <div class="qa-item">
              <div class="qa-num">০১</div>
              <div>
                <div class="qa-text">সহজ নিয়ম ও শর্টকাট</div>
                <div class="qa-sub">কম সময়ে মনে রাখার টেকনিক</div>
              </div>
            </div>
            <div class="qa-item">
              <div class="qa-num">০২</div>
              <div>
                <div class="qa-text">বিগত সালের প্রশ্নোত্তর</div>
                <div class="qa-sub">ব্যাখ্যাসহ নির্ভুল সমাধান</div>
              </div>
            </div>
            <div class="qa-item">
              <div class="qa-num">০৩</div>
              <div>
                <div class="qa-text">তুলনামূলক চার্ট ও FAQ</div>
                <div class="qa-sub">পরীক্ষার আগে দ্রুত রিভিশন</div>
              </div>
            </div>
            <div class="sheet-pill">★ কমন উপযোগী সাজেশন নোট</div>
          </div>
        </div>
        <div class="float-badge">১০০% ফ্রি</div>
      </div>
    </div>

    <div class="footer-strip">
      <div>ফ্রি নোট, শর্টকাট কৌশল ও মডেল টেস্ট — প্রতিদিন নতুন আপডেট</div>
      <div class="footer-url">www.AllBook.bd</div>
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


def normalize_meta_description(raw_desc: str, topic: dict) -> str:
    """Ensure Bengali SEO meta description is cleanly within 130-140 characters."""
    text = re.sub(r"\s+", " ", str(raw_desc or "").strip())
    if len(text) < 120:
        fallback = f"{topic['title']} — সহজ নিয়ম, গুরুত্বপূর্ণ চার্ট ও বিগত সালের প্রশ্নোত্তর সমাধান পড়ুন AllBook.bd-এ।"
        text = (text + " " + fallback).strip() if text else fallback
        text = re.sub(r"\s+", " ", text)

    # Pad gently if under 130 chars
    if len(text) < 130:
        addon = " বিসিএস, প্রাইমারি ও সরকারি চাকরির ফ্রি প্রস্তুতি নোট পড়ুন AllBook.bd-এ।"
        text = (text.rstrip("।") + "।" + addon).strip()

    # Trim on whole-word boundary so it stays within 130-140 chars
    if len(text) > 140:
        words = text.split()
        out = ""
        for w in words:
            cand = (out + " " + w).strip()
            if len(cand) <= 139:
                out = cand
            else:
                break
        text = (out or text[:139]).rstrip(" ,;:-—–") + "।"
    return text


def render_fixed_article_html(topic: dict, content: dict) -> str:
    """
    ONE fixed, uniform AllBook.bd HTML/CSS template for every single post.
    Ensures every post shares the exact same Emerald-Teal (#097969) design,
    130-140 char Bengali SEO description, responsive table, Q&A cards, FAQ boxes, and internal tool links.
    """
    esc = html_lib.escape

    intro_paras = content.get("intro", [])
    if isinstance(intro_paras, str):
        intro_paras = [intro_paras]
    intro_paras = [p.strip() for p in intro_paras if str(p).strip()]
    if not intro_paras:
        intro_paras = [f"{topic['title']} — বাংলাদেশের সকল সরকারি চাকরির পরীক্ষার জন্য অত্যন্ত গুরুত্বপূর্ণ একটি অধ্যায়।"]

    meta_desc = normalize_meta_description(content.get("meta_description") or intro_paras[0], topic)
    print(f"[SEO META DESC ({len(meta_desc)} chars)] {meta_desc}")

    thumb_url = f"{RAW_BASE}/thumbs/{topic['slug']}.webp"
    ld_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": topic["title"],
            "description": meta_desc,
            "image": thumb_url,
            "author": {"@type": "Organization", "name": "AllBook.bd"},
            "publisher": {"@type": "Organization", "name": "AllBook.bd"},
            "inLanguage": "bn",
        },
        ensure_ascii=False,
    )

    parts: list[str] = [
        f'<script type="application/ld+json">{ld_json}</script>',
        f'<div style="font-family:\'Kohinoor Bangla\',\'Hind Siliguri\',sans-serif;line-height:1.9;color:{BRAND_TEXT};font-size:16.5px;">',
    ]

    # Lead 130-140 char SEO description paragraph + <!--more--> so Blogger auto-description & og:description match exactly
    parts.append(f'  <p style="margin:0 0 14px 0;font-weight:500;">{esc(meta_desc)}</p>')
    parts.append("  <span><!--more--></span>")
    for p in intro_paras:
        if p != meta_desc:
            parts.append(f'  <p style="margin:0 0 14px 0;">{esc(p)}</p>')

    # BoiMate-style Auto Table of Contents (সূচিপত্র)
    toc_items = []
    for idx, sec in enumerate(content.get("sections", []), start=1):
        h = str(sec.get("heading", "")).strip()
        if h:
            toc_items.append((f"ab-sec-{idx}", h))
    if content.get("mcqs"):
        toc_items.append(("ab-mcq", "বিগত সালের গুরুত্বপূর্ণ প্রশ্নোত্তর ও ব্যাখ্যা"))
    if content.get("faqs"):
        toc_items.append(("ab-faq", "সাধারণ জিজ্ঞাসা (FAQ)"))
    toc_items.append(("ab-pdf", "ফ্রি রিভিশন নোট PDF সংগ্রহ করুন (Telegram)"))

    if toc_items:
        toc_links = "".join(
            f'<li style="margin-bottom:6px;"><a href="#{aid}" style="color:{BRAND_DARK};text-decoration:none;font-weight:600;">{esc(label)}</a></li>'
            for aid, label in toc_items
        )
        parts.append(
            f'  <div style="background:#f8fafc;border:1.5px solid #cbd5e1;border-left:5px solid {BRAND_PRIMARY};'
            f'border-radius:10px;padding:15px 18px;margin:18px 0 22px 0;">'
            f'<div style="font-size:16.5px;font-weight:700;color:{BRAND_DARK};margin-bottom:8px;">📑 সূচিপত্র (এক ক্লিকে পড়ুন)</div>'
            f'<ol style="margin:0;padding-left:20px;font-size:15px;">{toc_links}</ol>'
            f"</div>"
        )

    # Main Content Sections
    for idx, sec in enumerate(content.get("sections", []), start=1):
        heading = str(sec.get("heading", "")).strip()
        if heading:
            parts.append(
                f'  <h2 id="ab-sec-{idx}" style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;'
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
            f'  <h2 id="ab-mcq" style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;'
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
            f'  <h2 id="ab-faq" style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;'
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
    source_notes = str(topic.get("source_notes", "")).strip()
    source_block = ""
    if source_notes:
        source_block = (
            "\nনিচের যাচাইকৃত বিসিএস প্রশ্ন ব্যাংক (১০ম–৫০তম বিসিএস) থেকে সংগৃহীত অধ্যায়ভিত্তিক মূল তথ্য ও প্রশ্নোত্তরগুলো "
            "ভিত্তি হিসেবে ব্যবহার করে নিজের ভাষায় ১০০% মৌলিক, গোছানো ও নির্ভুল আর্টিকেল তৈরি করো (কোনো বই/পিডিএফের নাম উল্লেখ না করে তথ্যগুলো ব্যবহার করো):\n"
            f"{source_notes}\n"
        )

    prompt = f"""তুমি বাংলাদেশের সবচেয়ে নির্ভরযোগ্য চাকরি প্রস্তুতি ওয়েবসাইট AllBook.bd-এর একজন সিনিয়র সম্পাদক।
নিচের বিষয়ে ১০০% মৌলিক, তথ্যনির্ভর, নির্ভুল এবং Google AdSense ও SEO-ফ্রেন্ডলি বাংলা আর্টিকেলের কন্টেন্ট শুধুমাত্র একটি valid JSON অবজেক্ট আকারে দাও।

শিরোনাম: {topic['title']}
মূল আলোচ্য বিষয়: {topic['focus']}
{source_block}
কঠোর নিয়মাবলি:
1. শুধুমাত্র valid JSON আউটপুট দাও (কোনো markdown ব্যাকটিক ```json বা বাড়তি লেখা দেবে না, কোনো HTML ট্যাগ দেবে না)।
2. কোনো কাল্পনিক/ভুয়া পরীক্ষার তারিখ বা কপিরাইটেড PDF ডাউনলোডের কথা লিখবে না।
3. মোট লেখা যেন সমৃদ্ধ ও বিস্তারিত (৮০০–১০০০ শব্দ) হয়।
4. JSON-এর ঠিক এই কাঠামো অনুসরণ করো:
{{
  "meta_description": "ঠিক ১৩০ থেকে ১৪০ বর্ণের (characters) মধ্যে মূল কিওয়ার্ডসহ আকর্ষণীয় বাংলা SEO মেটা ডেসক্রিপশন।",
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


def generate_study_note_pdf(topic: dict, body_html: str, out_dir: Path) -> Path | None:
    """Generate a clean, AdSense-safe AllBook.bd branded Revision Note PDF via Headless Chrome."""
    browser = find_browser_executable()
    if not browser:
        print("[PDF WARN] Headless browser not found; skipping study note PDF generation.")
        return None

    clean_body = body_html.replace("<span><!--more--></span>", "").replace("<!--more-->", "")
    safe_title = html_lib.escape(topic["title"])
    pdf_html = f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  @page {{ size: A4; margin: 10mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: 'Hind Siliguri', 'Nirmala UI', sans-serif;
    color: #1e293b;
    font-size: 13.5px;
    line-height: 1.72;
    margin: 0;
    background: #ffffff;
  }}
  .watermark {{
    position: fixed;
    top: 46%;
    left: 50%;
    transform: translate(-50%, -50%) rotate(-30deg);
    font-size: 64px;
    font-weight: 700;
    color: rgba(9, 121, 105, 0.055);
    letter-spacing: 3px;
    pointer-events: none;
    z-index: 0;
    white-space: nowrap;
  }}
  .page-frame {{
    border: 2.5px solid #064e3b;
    border-radius: 14px;
    padding: 4px;
    background: #ffffff;
  }}
  .page-inner {{
    border: 1px solid #d97706;
    border-radius: 10px;
    padding: 18px 20px;
    position: relative;
  }}
  .content {{ position: relative; z-index: 1; }}
  .pdf-cover {{
    background: linear-gradient(135deg, #064e3b 0%, #097969 65%, #0f766e 100%);
    color: #ffffff;
    padding: 20px 24px;
    border-radius: 12px;
    margin-bottom: 16px;
    border-bottom: 4px solid #f59e0b;
  }}
  .cover-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
  }}
  .brand-pill {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-weight: 700;
    font-size: 15px;
  }}
  .brand-logo {{
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: #f59e0b;
    color: #064e3b;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-weight: 800;
    font-size: 15px;
  }}
  .pdf-badge {{
    display: inline-block;
    background: rgba(245, 158, 11, 0.22);
    border: 1px solid #fbbf24;
    color: #fef3c7;
    font-size: 11px;
    font-weight: 700;
    padding: 3px 11px;
    border-radius: 999px;
  }}
  .pdf-cover h1 {{
    margin: 0 0 8px 0;
    font-size: 20px;
    line-height: 1.35;
    color: #ffffff;
  }}
  .pdf-meta {{ font-size: 12px; color: #d1fae5; }}
  .info-strip {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    margin-bottom: 16px;
  }}
  .info-card {{
    background: #f0fdf4;
    border: 1px solid #a7f3d0;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 12px;
  }}
  .info-card span {{ display: block; color: #065f46; font-weight: 700; font-size: 11px; }}
  table {{ width: 100%; border-collapse: collapse; page-break-inside: avoid; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 7px 10px; font-size: 12.5px; }}
  th {{ background: #064e3b; color: #ffffff; border-color: #064e3b; }}
  h2, h3 {{ page-break-after: avoid; }}
  li {{ page-break-inside: avoid; }}
  .pdf-footer {{
    margin-top: 22px;
    padding: 12px 16px;
    background: linear-gradient(135deg, #f0fdf4, #e0f2fe);
    border: 1.5px solid #097969;
    border-radius: 10px;
    text-align: center;
    font-size: 12px;
    color: #064e3b;
    page-break-inside: avoid;
  }}
</style>
</head>
<body>
  <div class="watermark">AllBook.bd</div>
  <div class="page-frame">
    <div class="page-inner">
      <div class="content">
        <div class="pdf-cover">
          <div class="cover-top">
            <div class="brand-pill">
              <span class="brand-logo">A</span>
              <span>AllBook<span style="color:#fbbf24;">.bd</span></span>
            </div>
            <span class="pdf-badge">অফিশিয়াল ফ্রি রিভিশন নোট PDF</span>
          </div>
          <h1>{safe_title}</h1>
          <div class="pdf-meta">🌐 ওয়েবসাইট: www.allbook.bd &nbsp;|&nbsp; 📲 টেলিগ্রাম: @allbook_bd &nbsp;|&nbsp; 📝 প্রতিদিন দুপুর ২টায় ফ্রি লাইভ MCQ এক্সাম</div>
        </div>
        <div class="info-strip">
          <div class="info-card"><span>প্রকাশক</span>AllBook.bd অফিসিয়াল টিম</div>
          <div class="info-card"><span>মান যাচাই</span>১০০% বিগত সাল + রেফারেন্স</div>
          <div class="info-card"><span>ডেইলি লাইভ এক্সাম</span>প্রতিদিন দুপুর ২:০০টা (ফ্রি)</div>
        </div>
        {clean_body}
        <div class="pdf-footer">
          <strong>© AllBook.bd — বাংলাদেশের চাকরিপ্রত্যাশীদের নির্ভরযোগ্য ডিজিটাল শিক্ষা প্ল্যাটফর্ম</strong><br>
          নিয়মিত ফ্রি লাইভ MCQ এক্সাম, সরকারি চাকরির সার্কুলার ও স্টাডি নোট PDF পেতে জয়েন করুন:<br>
          <strong>🌐 https://www.allbook.bd &nbsp;|&nbsp; 📲 https://t.me/allbook_bd</strong>
        </div>
      </div>
    </div>
  </div>
</body>
</html>"""

    html_file = out_dir / f"{topic['slug']}-note.html"
    pdf_file = out_dir / f"{topic['slug']}-AllBook-bd.pdf"
    html_file.write_text(pdf_html, encoding="utf-8")

    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        "--virtual-time-budget=6000",
        f"--print-to-pdf={pdf_file}",
        html_file.resolve().as_uri(),
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
        if pdf_file.exists() and pdf_file.stat().st_size > 2048:
            print(f"[PDF] Generated branded study note PDF: {pdf_file.name} ({pdf_file.stat().st_size // 1024} KB)")
            return pdf_file
    except Exception as e:
        print(f"[PDF WARN] Could not generate PDF: {e}")
    return None


def upload_pdf_to_telegram(pdf_path: Path, topic: dict) -> tuple[int | None, str | None]:
    """Upload AllBook.bd branded Study Note PDF to @allbook_bd and return (message_id, direct_deep_link)."""
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or "@allbook_bd"
    if not (tg_token and tg_chat and pdf_path and pdf_path.exists()):
        return None, None

    caption = (
        f"📄 ফ্রি স্টাডি নোট PDF — AllBook.bd\n\n"
        f"📌 {topic['title']}\n\n"
        f"🌐 বিস্তারিত আর্টিকেল ও অনুশীলন: https://www.allbook.bd\n"
        f"🔔 প্রতিদিন দুপুর ২টায় ফ্রি লাইভ MCQ এক্সাম পেতে সাথেই থাকুন — @allbook_bd\n\n"
        f"#AllBookBD #StudyNotePDF #BCS #JobPrep"
    )[:1020]

    boundary = f"----AllBookPDF{uuid.uuid4().hex}"
    parts: list[bytes] = []
    for name, val in [("chat_id", tg_chat), ("caption", caption)]:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{val}\r\n".encode("utf-8")
        )

    pdf_bytes = pdf_path.read_bytes()
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="document"; filename="{pdf_path.name}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n".encode("utf-8")
        + pdf_bytes
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    url = f"https://api.telegram.org/bot{tg_token}/sendDocument"
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            res = json.loads(resp.read().decode("utf-8", errors="replace"))
        msg_id = res.get("result", {}).get("message_id")
        if msg_id and tg_chat.startswith("@"):
            deep_link = f"https://t.me/{tg_chat.lstrip('@')}/{msg_id}"
            print(f"[TELEGRAM PDF] Uploaded to {tg_chat} -> direct link: {deep_link}")
            return int(msg_id), deep_link
        return msg_id, "https://t.me/allbook_bd"
    except Exception as e:
        print(f"[TELEGRAM PDF WARN] Could not upload PDF: {e}")
        return None, None


def update_telegram_pdf_caption(message_id: int, title: str, post_url: str):
    """Update the uploaded Telegram PDF caption so it links directly to the published AllBook.bd article."""
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or "@allbook_bd"
    if not (tg_token and tg_chat and message_id):
        return

    caption = (
        f"📘 নতুন চাকরি প্রস্তুতি গাইড ও ফ্রি রিভিশন PDF — AllBook.bd\n\n"
        f"📌 {title}\n\n"
        f"🔗 সম্পূর্ণ আর্টিকেল ও বিস্তারিত পড়ুন:\n{post_url}\n\n"
        f"📥 উপরের ফাইলটি থেকে সরাসরি ফ্রি স্টাডি নোট PDF ডাউনলোড করুন।\n"
        f"#BCS #PrimaryJob #BankJob #AllBookBD"
    )[:1020]
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tg_token}/editMessageCaption",
            data=json.dumps({"chat_id": tg_chat, "message_id": message_id, "caption": caption}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=20).read()
        print(f"[TELEGRAM PDF] Updated caption with live article URL (msg #{message_id})")
    except Exception as e:
        print(f"[TELEGRAM PDF WARN] Could not update caption: {e}")


def build_telegram_pdf_cta_html(title: str, pdf_deep_link: str) -> str:
    """AdSense-safe CTA card linking directly to the exact AllBook.bd Revision Note PDF in @allbook_bd."""
    safe_link = html_lib.escape(pdf_deep_link or "https://t.me/allbook_bd", quote=True)
    safe_title = html_lib.escape(title)
    return (
        '\n<div id="ab-pdf" style="margin:26px 0 12px 0;padding:20px 22px;border-radius:14px;'
        'background:linear-gradient(135deg,#f0fdf4 0%,#e0f2fe 100%);'
        'border:1.5px solid #097969;text-align:center;">'
        '<div style="font-size:18px;font-weight:700;color:#064e3b;margin-bottom:8px;">'
        '📥 এই টপিকের ফ্রি রিভিশন নোট PDF সংগ্রহ করুন (AllBook.bd অফিসিয়াল)</div>'
        f'<p style="margin:0 0 14px 0;font-size:14.5px;color:#334155;line-height:1.65;">'
        f'<strong>{safe_title}</strong> — এর সম্পূর্ণ সারমর্ম, শর্টকাট টেবিল ও বিগত সালের প্রশ্নোত্তর '
        'একসাথে PDF আকারে আমাদের অফিসিয়াল টেলিগ্রাম চ্যানেলে দেওয়া আছে। '
        'নিচের বাটনে ক্লিক করলেই সরাসরি এই নির্দিষ্ট PDF ফাইলটি আপনার সামনে ওপেন হবে।</p>'
        f'<a href="{safe_link}" target="_blank" rel="noopener" '
        'style="display:inline-block;padding:12px 24px;border-radius:10px;'
        'background:linear-gradient(90deg,#0284c7,#097969);color:#ffffff;'
        'font-weight:700;font-size:15px;text-decoration:none;'
        'box-shadow:0 4px 12px rgba(9,121,105,0.25);">'
        '📲 টেলিগ্রাম থেকে সরাসরি PDF নিন</a>'
        '</div>\n'
    )


def share_to_channels(
    title: str,
    post_url: str,
    pdf_deep_link: str | None = None,
    skip_telegram_text: bool = False,
):
    """Auto-share to WhatsApp Group (Green-API) and Telegram Channel (@allbook_bd)."""
    pdf_line = f"\n📥 ফ্রি রিভিশন নোট PDF (Telegram):\n{pdf_deep_link}\n" if pdf_deep_link else ""
    msg = (
        f"📘 নতুন চাকরি প্রস্তুতি গাইড — AllBook.bd\n\n"
        f"📌 {title}\n\n"
        f"🔗 বিস্তারিত পড়ুন ও অনুশীলন করুন:\n{post_url}\n"
        f"{pdf_line}\n"
        f"#BCS #PrimaryJob #BankJob #AllBookBD"
    )

    wa_id = os.environ.get("GREEN_API_ID", "").strip()
    wa_token = os.environ.get("GREEN_API_TOKEN", "").strip()
    wa_group = os.environ.get("WHATSAPP_GROUP_ID", "").strip()
    wa_api_url = os.environ.get("GREEN_API_URL", "").strip().rstrip("/")
    if wa_id and wa_token and wa_group:
        try:
            if not wa_api_url:
                if len(wa_id) >= 10 and wa_id[:4].isdigit():
                    wa_api_url = f"https://{wa_id[:4]}.api.greenapi.com"
                else:
                    wa_api_url = "https://api.green-api.com"
            url = f"{wa_api_url}/waInstance{wa_id}/sendMessage/{wa_token}"
            payload = {"chatId": wa_group, "message": msg}
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                resp_body = r.read().decode("utf-8", errors="replace")
                print(f"[WHATSAPP] Shared to group! Status: {r.status} | {resp_body[:200]}")
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            print(f"[WHATSAPP WARN] HTTP {e.code}: {err_body[:300]}")
        except Exception as e:
            print(f"[WHATSAPP WARN] Could not share: {e}")

    if skip_telegram_text:
        return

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

        # Generate AllBook.bd branded Revision Note PDF & upload to @allbook_bd for direct deep-link
        tg_pdf_msg_id = None
        tg_pdf_link = "https://t.me/allbook_bd"
        if not args.draft:
            with tempfile.TemporaryDirectory() as tmpdir:
                pdf_path = generate_study_note_pdf(topic, body_html, Path(tmpdir))
                if pdf_path:
                    msg_id, deep_link = upload_pdf_to_telegram(pdf_path, topic)
                    if msg_id and deep_link:
                        tg_pdf_msg_id = msg_id
                        tg_pdf_link = deep_link

        pdf_cta_html = build_telegram_pdf_cta_html(topic["title"], tg_pdf_link)
        full_html = img_html + body_html + pdf_cta_html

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
            if tg_pdf_msg_id:
                update_telegram_pdf_caption(tg_pdf_msg_id, topic["title"], post_url)
            share_to_channels(
                topic["title"],
                post_url,
                pdf_deep_link=tg_pdf_link if tg_pdf_msg_id else None,
                skip_telegram_text=bool(tg_pdf_msg_id),
            )


if __name__ == "__main__":
    main()
