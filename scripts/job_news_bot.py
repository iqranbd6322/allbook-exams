#!/usr/bin/env python3
"""
AllBook.bd — All-Sector Bangladesh Govt Job News, Exam Date & Result Monitor Bot
Monitors 18 official Bangladesh government portals across ALL sectors:
  - BCS & Non-Cadre (bpsc.gov.bd)
  - Primary, NTRCA & Education (dpe.gov.bd, ntrca.gov.bd, dshe.gov.bd)
  - Banks (erecruitment.bb.org.bd)
  - Armed Forces / Defence (Army, Navy, Air Force)
  - Police & Forces (Police, BGB, Ansar-VDP, Coast Guard, Fire Service)
  - Ministries, Teletalk AllJobs, Railway, NBR, DGHS, Judicial (BJSC)

Strict 2-Layer Filter:
  Layer 1: Strict job-only keywords + negative blocklist (blocks auctions, tenders,
           officer lists, transfers, senior scale/departmental exams, internal notices)
  Layer 2: AI Gatekeeper (`is_valid_job_news`) verifying ONLY:
           (1) New Job Circulars, (2) Job Exam Dates/Schedules,
           (3) Admit Cards / Seat Plans, (4) Job Exam Results / Merit Lists

Auto-generates a professional bilingual (Bengali + English keywords) 1344x756 WebP
Job Alert thumbnail via Headless Chrome + Hind Siliguri font, embeds SEO <img> +
JSON-LD schema in Blogger, and sends OneSignal Web Push + Telegram + WhatsApp alerts.

Usage:
  python scripts/job_news_bot.py --dry-run
  python scripts/job_news_bot.py --init
  python scripts/job_news_bot.py --test-thumb <output.webp>
  python scripts/job_news_bot.py --step prep [--max-posts 3]
  python scripts/job_news_bot.py --step publish [--draft]
"""

import argparse
import hashlib
import html as html_lib
import json
import os
import re
import shutil
import ssl
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from PIL import Image, ImageDraw, ImageFont

BD_TZ = timezone(timedelta(hours=6))
ROOT = Path(__file__).resolve().parent.parent
SEEN_FILE = ROOT / "data" / "seen_job_notices.json"
PENDING_FILE = ROOT / "data" / ".pending_job_posts.json"
THUMBS_DIR = ROOT / "thumbs"

BLOG_ID = os.environ.get("BLOGGER_BLOG_ID", "2310551399154438372")
GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "iqranbd6322/allbook-exams")
RAW_BASE = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main"

BRAND_PRIMARY = "#097969"
BRAND_DARK = "#064e3b"
BRAND_TEXT = "#1f2937"
BRAND_SOFT_BG = "#f0fdf4"

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_MONTHS = [
    "", "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
    "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
]

OFFICIAL_PORTALS = [
    {
        "key": "bpsc",
        "org_bn": "বাংলাদেশ সরকারি কর্ম কমিশন (BPSC)",
        "org_en": "BPSC • BCS & NON-CADRE",
        "sector": "BCS",
        "labels": ["Job Circular", "BCS", "Govt Job"],
        "url": "https://bpsc.gov.bd/",
    },
    {
        "key": "dpe",
        "org_bn": "প্রাথমিক শিক্ষা অধিদপ্তর (DPE)",
        "org_en": "DPE • PRIMARY TEACHER JOB",
        "sector": "Primary",
        "labels": ["Job Circular", "Primary", "Govt Job"],
        "url": "https://dpe.gov.bd/site/view/notices",
    },
    {
        "key": "ntrca",
        "org_bn": "বেসরকারি শিক্ষক নিবন্ধন কর্তৃপক্ষ (NTRCA)",
        "org_en": "NTRCA • TEACHER REGISTRATION",
        "sector": "NTRCA",
        "labels": ["Job Circular", "NTRCA", "Govt Job"],
        "url": "https://ntrca.gov.bd/site/view/notices",
    },
    {
        "key": "dshe",
        "org_bn": "মাধ্যমিক ও উচ্চশিক্ষা অধিদপ্তর (DSHE)",
        "org_en": "DSHE • EDUCATION GOVT JOB",
        "sector": "Education",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://dshe.gov.bd/site/view/notices",
    },
    {
        "key": "bb_bank",
        "org_bn": "বাংলাদেশ ব্যাংক (ব্যাংকার্স সিলেকশন কমিটি)",
        "org_en": "BANGLADESH BANK • GOVT BANK JOB",
        "sector": "Bank",
        "labels": ["Job Circular", "Bank", "Govt Job"],
        "url": "https://erecruitment.bb.org.bd/onlineapp/joblist.php",
    },
    {
        "key": "army",
        "org_bn": "বাংলাদেশ সেনাবাহিনী (Bangladesh Army)",
        "org_en": "BANGLADESH ARMY • DEFENCE JOB",
        "sector": "Defence",
        "labels": ["Job Circular", "Defence", "Army", "Govt Job"],
        "url": "https://joinbangladesharmy.army.mil.bd/",
    },
    {
        "key": "navy",
        "org_bn": "বাংলাদেশ নৌবাহিনী (Bangladesh Navy)",
        "org_en": "BANGLADESH NAVY • DEFENCE JOB",
        "sector": "Defence",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://joinnavy.navy.mil.bd/",
    },
    {
        "key": "airforce",
        "org_bn": "বাংলাদেশ বিমান বাহিনী (Bangladesh Air Force)",
        "org_en": "BANGLADESH AIR FORCE • DEFENCE",
        "sector": "Defence",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://joinairforce.baf.mil.bd/",
    },
    {
        "key": "police",
        "org_bn": "বাংলাদেশ পুলিশ (Bangladesh Police)",
        "org_en": "BANGLADESH POLICE • FORCE JOB",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Police", "Defence", "Govt Job"],
        "url": "https://www.police.gov.bd/",
    },
    {
        "key": "bgb",
        "org_bn": "বর্ডার গার্ড বাংলাদেশ (BGB)",
        "org_en": "BGB • BORDER GUARD JOB",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://bgb.gov.bd/site/view/notices",
    },
    {
        "key": "ansarvdp",
        "org_bn": "বাংলাদেশ আনসার ও ভিডিপি (Ansar-VDP)",
        "org_en": "ANSAR-VDP • GOVT FORCE JOB",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://ansarvdp.gov.bd/site/view/notices",
    },
    {
        "key": "fireservice",
        "org_bn": "ফায়ার সার্ভিস ও সিভিল ডিফেন্স",
        "org_en": "FIRE SERVICE • GOVT JOB",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://fireservice.gov.bd/site/view/notices",
    },
    {
        "key": "coastguard",
        "org_bn": "বাংলাদেশ কোস্ট গার্ড (Coast Guard)",
        "org_en": "COAST GUARD • DEFENCE JOB",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://coastguard.gov.bd/site/view/notices",
    },
    {
        "key": "teletalk",
        "org_bn": "টেলিটক অলজবস (সরকারি চাকরির পোর্টাল)",
        "org_en": "TELETALK ALLJOBS • GOVT CIRCULAR",
        "sector": "Ministry & Teletalk",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://alljobs.teletalk.com.bd/bn/jobs/government/list/",
    },
    {
        "key": "railway",
        "org_bn": "বাংলাদেশ রেলওয়ে (Bangladesh Railway)",
        "org_en": "BANGLADESH RAILWAY • GOVT JOB",
        "sector": "Ministry & Teletalk",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://railway.gov.bd/site/view/notices",
    },
    {
        "key": "nbr",
        "org_bn": "জাতীয় রাজস্ব বোর্ড (NBR)",
        "org_en": "NBR • GOVT JOB CIRCULAR",
        "sector": "Ministry & Teletalk",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://nbr.gov.bd/",
    },
    {
        "key": "dghs",
        "org_bn": "স্বাস্থ্য অধিদপ্তর (DGHS)",
        "org_en": "DGHS HEALTH • GOVT JOB",
        "sector": "Ministry & Teletalk",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://dghs.gov.bd/site/view/notices",
    },
    {
        "key": "bjs",
        "org_bn": "বাংলাদেশ জুডিশিয়াল সার্ভিস কমিশন (BJSC)",
        "org_en": "BJSC • JUDICIAL SERVICE JOB",
        "sector": "Judicial",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://bjsc.gov.bd/site/view/notices",
    },
]

# Strict Layer-1 keywords: ONLY public job circulars, job exam schedules, admit cards, or job results
JOB_NEWS_KEYWORDS = [
    "নিয়োগ বিজ্ঞপ্তি", "নিয়োগ বিজ্ঞপ্তি", "নিয়োগ", "নিয়োগ", "চাকরি", "সার্কুলার",
    "প্রবেশপত্র", "আসন বিন্যাস", "ফলাফল", "রেজাল্ট", "ফল প্রকাশ", "মেধাতালিকা",
    "লিখিত পরীক্ষা", "প্রিলিমিনারি", "মৌখিক পরীক্ষা", "ভাইভা", "ব্যবহারিক পরীক্ষা",
    "পরীক্ষার সময়সূচি", "পরীক্ষার সময়সূচি", "পরীক্ষার তারিখ", "চূড়ান্ত ফলাফল", "চূড়ান্ত ফলাফল",
    "সুপারিশ", "সৈনিক", "কনস্টেবল", "সাব-ইন্সপেক্টর", "ক্যাডেট",
    "job circular", "recruitment", "vacancy", "admit card", "seat plan",
    "exam schedule", "written result", "preliminary result", "final result", "viva schedule", "merit list",
]

IGNORE_LINK_WORDS = [
    "নিলাম", "পুনঃনিলাম", "auction", "টেন্ডার", "দরপত্র", "tender", "e-gp", "কোটেশন", "ইজারা",
    "সিনিয়র স্কেল", "সিনিয়র স্কেল", "বিভাগীয় পরীক্ষা", "বিভাগীয় পরীক্ষা", "departmental exam",
    "অফিসার তালিকা", "কর্মকর্তার তালিকা", "জ্যেষ্ঠতা", "পদোন্নতি", "পদায়ন", "পদায়ন", "বদলি",
    "অফিস আদেশ", "প্রজ্ঞাপন", "ছুটি", "বহিঃবাংলাদেশ", "পাসপোর্ট", "অনাপত্তি", "noc",
    "ভ্রমণ", "প্রশিক্ষণ", "সেমিনার", "সভার", "কর্মশালা", "বাজেট", "অডিট", "পেনশন",
    "ভাতা", "উপবৃত্তি", "বই বিতরণ", "ভর্তি বিজ্ঞপ্তি", "তদন্ত", "বরখাস্ত", "বিভাগীয় মামলা",
    "কাস্টম", "শুল্ক", "ভ্যাট", "আয়কর", "আয়কর", "শোক", "দিবস", "উদযাপন", "কমিটি গঠন",
]

TYPE_EN_MAP = {
    "নিয়োগ বিজ্ঞপ্তি": ("GOVT JOB CIRCULAR", "#0d9488", "#f59e0b"),
    "রেজাল্ট": ("EXAM RESULT PUBLISHED", "#059669", "#fbbf24"),
    "অ্যাডমিট ও সিট প্ল্যান": ("ADMIT CARD & SEAT PLAN", "#0284c7", "#f59e0b"),
    "পরীক্ষার সময়সূচি": ("EXAM DATE & SCHEDULE", "#d97706", "#34d399"),
    "গুরুত্বপূর্ণ নোটিশ": ("OFFICIAL JOB UPDATE", "#0f766e", "#f59e0b"),
}


def to_bn(val) -> str:
    return str(val).translate(BN_DIGITS)


def format_bn_date(dt: datetime) -> str:
    return f"{to_bn(dt.day)} {BN_MONTHS[dt.month]} {to_bn(dt.year)}"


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


def build_job_thumbnail_html(notice: dict, post_title: str, en_subtitle: str) -> str:
    """
    Distinct, executive 1344x756 bilingual (Bengali + English keywords) Job Alert thumbnail.
    Designed to complement AllBook.bd's Emerald-Teal & Gold brand while standing out as a
    verified Official Job Circular / Exam Date / Admit Card / Result Alert card.
    """
    esc = html_lib.escape
    en_type, accent_a, accent_b = TYPE_EN_MAP.get(
        notice["notice_type"], ("OFFICIAL JOB UPDATE", "#0d9488", "#f59e0b")
    )
    now_bd = datetime.now(BD_TZ)
    date_bn = format_bn_date(now_bd)
    date_en = now_bd.strftime("%d %b %Y").upper()

    headline = post_title.strip()
    if len(headline) > 74:
        headline = headline[:71].rstrip(" ,;:-—–|") + "..."
    h1_size = "46px" if len(headline) <= 44 else ("40px" if len(headline) <= 60 else "36px")

    org_bn = notice["org_bn"]
    org_en = notice.get("org_en", f"{notice['sector'].upper()} • BD GOVT JOB")
    notice_type_bn = notice["notice_type"]

    return f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@500;600;700&family=Plus+Jakarta+Sans:wght@700;800&display=swap" rel="stylesheet" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1344px;
    height: 756px;
    overflow: hidden;
    font-family: 'Hind Siliguri', 'Plus Jakarta Sans', sans-serif;
    background: #062c2b;
  }}
  .canvas {{
    position: relative;
    width: 1344px;
    height: 756px;
    background: linear-gradient(132deg, #042f2e 0%, #064e3b 48%, #0f172a 100%);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    overflow: hidden;
  }}
  .glow-1 {{
    position: absolute;
    width: 520px;
    height: 520px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(20, 184, 166, 0.28) 0%, rgba(20, 184, 166, 0) 70%);
    top: -150px;
    right: 260px;
  }}
  .glow-2 {{
    position: absolute;
    width: 460px;
    height: 460px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(245, 197, 66, 0.22) 0%, rgba(245, 197, 66, 0) 70%);
    bottom: -140px;
    left: -80px;
  }}
  .grid-overlay {{
    position: absolute;
    inset: 0;
    background-image:
      linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
    background-size: 38px 38px;
    z-index: 1;
  }}
  .top-bar {{
    position: relative;
    z-index: 3;
    height: 9px;
    background: linear-gradient(90deg, #f5c542 0%, {accent_a} 55%, #34d399 100%);
  }}
  .header {{
    position: relative;
    z-index: 3;
    padding: 32px 60px 0 60px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 14px;
  }}
  .brand-badge {{
    width: 52px;
    height: 52px;
    border-radius: 14px;
    background: linear-gradient(135deg, #f5c542 0%, #d97706 100%);
    color: #0f172a;
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 30px;
    font-weight: 800;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 8px 20px rgba(245, 197, 66, 0.35);
  }}
  .brand-text {{
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 32px;
    font-weight: 800;
    color: #ffffff;
    letter-spacing: -0.5px;
  }}
  .brand-text span {{ color: #f5c542; }}
  .alert-pill {{
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 10px 22px;
    border-radius: 999px;
    background: rgba(245, 197, 66, 0.14);
    border: 2px solid #f5c542;
    color: #fef3c7;
    font-family: 'Plus Jakarta Sans', 'Hind Siliguri', sans-serif;
    font-size: 19px;
    font-weight: 700;
    letter-spacing: 0.5px;
  }}
  .dot {{
    width: 11px;
    height: 11px;
    border-radius: 50%;
    background: #34d399;
    box-shadow: 0 0 12px #34d399;
  }}
  .main {{
    position: relative;
    z-index: 3;
    flex: 1;
    padding: 20px 60px 24px 60px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 40px;
  }}
  .left {{
    flex: 1;
    max-width: 775px;
  }}
  .en-kicker {{
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 7px 18px;
    border-radius: 10px;
    background: {accent_a};
    color: #ffffff;
    font-family: 'Plus Jakarta Sans', 'Hind Siliguri', sans-serif;
    font-size: 19px;
    font-weight: 800;
    letter-spacing: 0.8px;
    margin-bottom: 18px;
    box-shadow: 0 8px 18px rgba(0, 0, 0, 0.22);
  }}
  .headline {{
    font-size: {h1_size};
    font-weight: 700;
    line-height: 1.24;
    color: #ffffff;
    margin-bottom: 18px;
    text-shadow: 0 4px 16px rgba(0, 0, 0, 0.35);
  }}
  .en-sub {{
    font-family: 'Plus Jakarta Sans', 'Hind Siliguri', sans-serif;
    font-size: 22px;
    font-weight: 700;
    color: #fde68a;
    line-height: 1.38;
    margin-bottom: 24px;
  }}
  .tags {{
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
  }}
  .tag {{
    padding: 8px 18px;
    border-radius: 10px;
    background: rgba(255, 255, 255, 0.1);
    border: 1.5px solid rgba(255, 255, 255, 0.22);
    color: #ecfdf5;
    font-size: 19px;
    font-weight: 600;
  }}
  .right {{
    width: 395px;
    flex-shrink: 0;
  }}
  .card {{
    background: #ffffff;
    border-radius: 22px;
    overflow: hidden;
    box-shadow: 0 24px 50px rgba(0, 0, 0, 0.42);
    border: 2px solid rgba(245, 197, 66, 0.65);
  }}
  .card-top {{
    background: linear-gradient(135deg, #064e3b 0%, #097969 100%);
    padding: 20px 24px;
    color: #ffffff;
  }}
  .card-en {{
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 1px;
    color: #fde68a;
    margin-bottom: 5px;
  }}
  .card-bn {{
    font-size: 25px;
    font-weight: 700;
    line-height: 1.25;
  }}
  .card-body {{
    padding: 20px 22px 22px 22px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .row {{
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 11px 14px;
    border-radius: 12px;
    background: #f8fafc;
    border: 1.5px solid #e2e8f0;
  }}
  .chk {{
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: #097969;
    color: #ffffff;
    font-size: 16px;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }}
  .r-title {{ font-size: 19px; font-weight: 700; color: #0f172a; line-height: 1.2; }}
  .r-sub {{ font-size: 14px; font-weight: 600; color: #64748b; }}
  .date-pill {{
    margin-top: 4px;
    padding: 10px 14px;
    border-radius: 11px;
    background: #fef3c7;
    color: #92400e;
    font-size: 17px;
    font-weight: 700;
    text-align: center;
  }}
  .footer {{
    position: relative;
    z-index: 3;
    background: rgba(2, 6, 23, 0.85);
    border-top: 1px solid rgba(255, 255, 255, 0.12);
    padding: 16px 60px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: #e2e8f0;
    font-size: 21px;
    font-weight: 600;
  }}
  .footer-url {{
    font-family: 'Plus Jakarta Sans', sans-serif;
    color: #f5c542;
    font-weight: 800;
    letter-spacing: 0.4px;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="glow-1"></div>
    <div class="glow-2"></div>
    <div class="grid-overlay"></div>
    <div class="top-bar"></div>

    <div class="header">
      <div class="brand">
        <div class="brand-badge">A</div>
        <div class="brand-text">AllBook<span>.bd</span></div>
      </div>
      <div class="alert-pill"><span class="dot"></span> {esc(en_type)} • {esc(notice_type_bn)}</div>
    </div>

    <div class="main">
      <div class="left">
        <div class="en-kicker">{esc(org_en)}</div>
        <div class="headline">{esc(headline)}</div>
        <div class="en-sub">{esc(en_subtitle)}</div>
        <div class="tags">
          <div class="tag">✓ {esc(org_bn[:34])}</div>
          <div class="tag">✓ Official .gov.bd Verified</div>
        </div>
      </div>

      <div class="right">
        <div class="card">
          <div class="card-top">
            <div class="card-en">OFFICIAL ALERT • {esc(date_en)}</div>
            <div class="card-bn">{esc(notice_type_bn)} আপডেট</div>
          </div>
          <div class="card-body">
            <div class="row">
              <div class="chk">✓</div>
              <div>
                <div class="r-title">১০০% অফিশিয়াল ও যাচাইকৃত</div>
                <div class="r-sub">Direct Govt Portal Notice</div>
              </div>
            </div>
            <div class="row">
              <div class="chk">✓</div>
              <div>
                <div class="r-title">আবেদন, তারিখ ও বয়সসীমা</div>
                <div class="r-sub">Apply Link, Date &amp; Eligibility</div>
              </div>
            </div>
            <div class="row">
              <div class="chk">✓</div>
              <div>
                <div class="r-title">প্রস্তুতি ও ফ্রি মডেল টেস্ট</div>
                <div class="r-sub">Daily Live Exam at 2:00 PM</div>
              </div>
            </div>
            <div class="date-pill">আপডেট: {esc(date_bn)}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="footer">
      <div>সরকারি চাকরির বিজ্ঞপ্তি, পরীক্ষার তারিখ ও রেজাল্ট — AllBook.bd Official Alert</div>
      <div class="footer-url">www.AllBook.bd</div>
    </div>
  </div>
</body>
</html>"""


def generate_job_thumbnail(slug: str, notice: dict, post_title: str, en_subtitle: str, out_override: Path | None = None) -> Path:
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = out_override or (THUMBS_DIR / f"{slug}.webp")

    browser = find_browser_executable()
    if browser:
        with tempfile.TemporaryDirectory() as tmpdir:
            html_file = Path(tmpdir) / "thumb.html"
            png_file = Path(tmpdir) / "thumb.png"
            html_file.write_text(build_job_thumbnail_html(notice, post_title, en_subtitle), encoding="utf-8")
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
                print(f"  [THUMB] Saved {out_path} ({out_path.stat().st_size // 1024} KB)")
                return out_path

    # Pillow fallback if headless browser unavailable
    img = Image.new("RGB", (1344, 756), (6, 78, 59))
    draw = ImageDraw.Draw(img)
    draw.text((80, 120), "AllBook.bd — OFFICIAL JOB ALERT", font=ImageFont.load_default(), fill=(245, 197, 66))
    draw.text((80, 220), en_subtitle[:70], font=ImageFont.load_default(), fill=(255, 255, 255))
    img.save(out_path, "WEBP", quality=88)
    print(f"  [THUMB] Saved fallback {out_path}")
    return out_path


def fetch_html(url: str, timeout: int = 18) -> str:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AllBookJobMonitor/2.0",
            "Accept-Language": "bn-BD,bn;q=0.9,en;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"  [WARN] Fetch failed ({url}): {e}")
        return ""


def resolve_official_pdf_url(source_url: str) -> str:
    """
    Find the direct official .pdf URL for a government job notice.
    1) If source_url itself is a .pdf link, return it directly.
    2) Otherwise fetch the official notice detail page and extract its embedded/linked .pdf URL.
    Returns '' if no direct PDF file exists on the official page.
    """
    if not source_url:
        return ""
    if re.search(r"\.pdf(?:\?.*)?$", source_url, re.I):
        return source_url

    detail_html = fetch_html(source_url, timeout=15)
    if not detail_html:
        return ""

    # Look for href="..." or src="..." ending in .pdf
    for m in re.finditer(r'(?:href|src)=["\']([^"\']+\.pdf(?:\?[^"\']*)?)["\']', detail_html, re.I):
        cand = html_lib.unescape(m.group(1)).strip()
        if cand:
            return urllib.parse.urljoin(source_url, cand)
    return ""


def classify_notice(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ("ফলাফল", "রেজাল্ট", "ফল প্রকাশ", "মেধাতালিকা", "result", "merit", "নির্বাচিত")):
        return "রেজাল্ট"
    if any(k in t for k in ("প্রবেশপত্র", "admit", "আসন বিন্যাস", "seat plan")):
        return "অ্যাডমিট ও সিট প্ল্যান"
    if any(k in t for k in ("সময়সূচি", "সময়সূচি", "পরীক্ষার তারিখ", "schedule", "viva", "মৌখিক", "ভাইভা")):
        return "পরীক্ষার সময়সূচি"
    if any(k in t for k in ("নিয়োগ", "নিয়োগ", "সার্কুলার", "circular", "recruitment", "vacancy", "সৈনিক", "কনস্টেবল")):
        return "নিয়োগ বিজ্ঞপ্তি"
    return "গুরুত্বপূর্ণ নোটিশ"


def extract_notices(html_text: str, portal: dict, limit: int = 8) -> list[dict]:
    if not html_text:
        return []
    notices = []
    seen_local = set()

    for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html_text, re.I | re.S):
        href = html_lib.unescape(m.group(1)).strip()
        raw_txt = re.sub(r"<[^>]+>", " ", m.group(2))
        title = re.sub(r"\s+", " ", html_lib.unescape(raw_txt)).strip()

        if len(title) < 18 or len(title) > 260:
            continue
        if href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue

        tl = title.lower()
        if any(bad in tl for bad in IGNORE_LINK_WORDS):
            continue
        if not any(kw in tl for kw in JOB_NEWS_KEYWORDS):
            continue

        full_url = urllib.parse.urljoin(portal["url"], href)
        nid = hashlib.sha1(f"{portal['key']}:{title}".encode("utf-8")).hexdigest()[:12]
        if nid in seen_local:
            continue
        seen_local.add(nid)

        notices.append(
            {
                "id": f"{portal['key']}-{nid}",
                "portal_key": portal["key"],
                "org_bn": portal["org_bn"],
                "org_en": portal["org_en"],
                "sector": portal["sector"],
                "labels": list(portal["labels"]),
                "notice_type": classify_notice(title),
                "title": title,
                "source_url": full_url,
                "portal_url": portal["url"],
            }
        )
        if len(notices) >= limit:
            break
    return notices


def load_seen() -> dict:
    if SEEN_FILE.exists():
        return json.loads(SEEN_FILE.read_text(encoding="utf-8"))
    return {"seen_ids": [], "published": []}


def save_seen(data: dict):
    data["seen_ids"] = data.get("seen_ids", [])[-2000:]
    data["published"] = data.get("published", [])[-500:]
    SEEN_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def call_ai_text(prompt: str) -> str:
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not groq_key and not gemini_key:
        raise RuntimeError("Missing GROQ_API_KEY or GEMINI_API_KEY!")

    if groq_key:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {groq_key}",
            "User-Agent": "AllBookJobMonitor/2.0",
        }
        for model_id in ("llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant"):
            try:
                payload = {
                    "model": model_id,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.4,
                    "max_tokens": 3000,
                }
                req = urllib.request.Request(
                    "https://api.groq.com/openai/v1/chat/completions",
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=50) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                return res["choices"][0]["message"]["content"]
            except Exception as e:
                print(f"  [GROQ WARN] {model_id}: {e}")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 3000},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=50) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    return res["candidates"][0]["content"]["parts"][0]["text"]


def build_news_post_package(notice: dict) -> dict | None:
    """
    Validate via AI gatekeeper that the notice is strictly a public job circular,
    job exam date/schedule, admit card/seat plan, or job exam result.
    Returns structured package dict or None if rejected.
    """
    now_str = datetime.now(BD_TZ).strftime("%d %B %Y")
    prompt = f"""তুমি বাংলাদেশের বিশ্বস্ত চাকরি ও প্রস্তুতি পোর্টাল AllBook.bd-এর সিনিয়র সম্পাদক।
প্রথমে কঠোরভাবে যাচাই করো নিচের নোটিশটি সাধারণ চাকরিপ্রার্থীদের জন্য **সত্যিকারের চাকরির বিজ্ঞপ্তি (নতুন নিয়োগ), চাকরির পরীক্ষার তারিখ/সময়সূচি, চাকরির অ্যাডমিট কার্ড/সিট প্ল্যান, অথবা চাকরির পরীক্ষার রেজাল্ট/ফলাফল** কি না।

প্রতিষ্ঠান: {notice['org_bn']}
ধরন: {notice['notice_type']}
অফিশিয়াল নোটিশ শিরোনাম: {notice['title']}
অফিশিয়াল লিংক: {notice['source_url']}
প্রকাশের তারিখ: {now_str}

কঠোর যাচাইকরণ নিয়ম:
- যদি এটি নিলাম/পুনঃনিলাম, টেন্ডার/দরপত্র, অফিসার তালিকা, বদলি/পদায়ন/পদোন্নতি, সিনিয়র স্কেল/বিভাগীয় পরীক্ষা, প্রশিক্ষণ, অফিস আদেশ, ছুটি, শুল্ক/ভ্যাট বা সাধারণ প্রশাসনিক নোটিশ হয় — তাহলে অবশ্যই "is_valid_job_news": false দেবে।
- শুধুমাত্র নতুন চাকরির নিয়োগ বিজ্ঞপ্তি (পদের নাম/আবেদন/বয়সসীমা), চাকরির পরীক্ষার তারিখ/সময়সূচি (প্রিলিমিনারি/লিখিত/ভাইভা), অ্যাডমিট কার্ড/আসন বিন্যাস, অথবা চাকরির পরীক্ষার ফলাফল/রেজাল্ট হলেই "is_valid_job_news": true দেবে।
- নোটিশে যা নেই তেমন কোনো কাল্পনিক পদসংখ্যা, বেতন বা তারিখ বানাবে না।
- শুধুমাত্র একটি valid JSON অবজেক্ট দাও (কোনো markdown ```json দেবে না):
{{
  "is_valid_job_news": true,
  "reject_reason": "",
  "seo_title": "আকর্ষণীয় ও নির্ভুল বাংলা শিরোনাম (সর্বোচ্চ ৮৫ অক্ষর)",
  "en_keywords": "Short punchy English SEO keyword subtitle (max 58 chars, e.g. Primary Teacher Job Circular 2027 • Apply & Exam Info)",
  "meta_description": "ঠিক ১৩০-১৪০ অক্ষরের মধ্যে বাংলা SEO বিবরণ।",
  "summary": "৩-৪ লাইনের সহজ ও নির্ভুল মূল সংবাদ।",
  "key_points": ["গুরুত্বপূর্ণ তথ্য ১", "গুরুত্বপূর্ণ তথ্য ২", "গুরুত্বপূর্ণ তথ্য ৩"],
  "how_to_check": "প্রার্থীরা কীভাবে অফিশিয়াল ওয়েবসাইট থেকে নোটিশ/রেজাল্ট/আবেদন যাচাই করবেন তার ধাপ।",
  "prep_tip": "এই পরীক্ষার জন্য প্রার্থীদের করণীয় ও প্রস্তুতির সংক্ষিপ্ত পরামর্শ।"
}}"""

    raw = call_ai_text(prompt).strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.I)
    raw = re.sub(r"\s*```$", "", raw)
    s, e = raw.find("{"), raw.rfind("}")
    data = json.loads(raw[s : e + 1])

    if not data.get("is_valid_job_news", False):
        print(f"  [SKIPPED BY AI FILTER] {notice['title'][:75]} | Reason: {data.get('reject_reason', 'Not job news')}")
        return None

    slug = f"job-{notice['id']}"
    post_title = str(data.get("seo_title") or f"{notice['org_bn']} — {notice['notice_type']}").strip()
    en_subtitle = str(
        data.get("en_keywords")
        or f"{notice['org_en']} • Official Circular, Result & Apply Guide"
    ).strip()
    meta_desc = str(
        data.get("meta_description")
        or f"{notice['org_bn']}-এর নতুন {notice['notice_type']} প্রকাশিত হয়েছে। বিস্তারিত ও অফিশিয়াল লিংক দেখুন AllBook.bd-এ।"
    ).strip()

    thumb_url = f"{RAW_BASE}/thumbs/{slug}.webp"
    pdf_url = resolve_official_pdf_url(notice["source_url"])
    esc = html_lib.escape

    ld_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "NewsArticle",
            "headline": post_title,
            "description": meta_desc,
            "image": thumb_url,
            "author": {"@type": "Organization", "name": "AllBook.bd"},
            "publisher": {"@type": "Organization", "name": "AllBook.bd"},
            "inLanguage": "bn",
        },
        ensure_ascii=False,
    )

    pts_html = "".join(
        f'<li style="margin-bottom:8px;">{esc(str(p).strip())}</li>'
        for p in data.get("key_points", [])
        if str(p).strip()
    )

    if pdf_url:
        gview_url = f"https://docs.google.com/gview?embedded=true&url={urllib.parse.quote(pdf_url, safe='')}"
        official_pdf_section = f"""  <div style="background:#f0fdf4;border:2px solid {BRAND_PRIMARY};border-radius:12px;padding:18px 20px;margin-top:26px;">
    <h2 style="margin:0 0 8px 0;color:{BRAND_DARK};font-size:20px;">📄 মূল অফিশিয়াল বিজ্ঞপ্তি (PDF) — ১ ক্লিকে দেখুন ও ডাউনলোড করুন</h2>
    <p style="margin:0 0 14px 0;font-size:15px;color:#374151;">১০০% নির্ভুল তথ্য নিশ্চিত করতে সরাসরি <strong>{esc(notice['org_bn'])}</strong>-এর অফিশিয়াল ওয়েবসাইটের মূল পিডিএফ কপি নিচে যুক্ত করা হলো:</p>
    <div style="display:flex;flex-wrap:wrap;gap:12px;margin-bottom:16px;">
      <a href="{esc(pdf_url)}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:{BRAND_PRIMARY};color:#ffffff;padding:12px 22px;border-radius:8px;font-weight:700;text-decoration:none;">👁️ মূল পিডিএফ দেখুন (View Official PDF)</a>
      <a href="{esc(pdf_url)}" download="" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:#d97706;color:#ffffff;padding:12px 22px;border-radius:8px;font-weight:700;text-decoration:none;">📥 পিডিএফ ডাউনলোড করুন (Download PDF)</a>
    </div>
    <div style="border:1px solid #cbd5e1;border-radius:10px;overflow:hidden;background:#ffffff;">
      <iframe src="{esc(gview_url)}" style="width:100%;height:560px;border:0;" loading="lazy" title="Official Notice PDF"></iframe>
    </div>
    <p style="margin:10px 0 0 0;font-size:13.5px;color:#4b5563;">অফিশিয়াল সোর্স: <a href="{esc(notice['source_url'])}" target="_blank" rel="noopener noreferrer nofollow" style="color:{BRAND_PRIMARY};font-weight:600;">{esc(notice['source_url'])}</a></p>
  </div>"""
    else:
        official_pdf_section = f"""  <div style="background:#f0fdf4;border:2px solid {BRAND_PRIMARY};border-radius:12px;padding:18px 20px;margin-top:26px;">
    <h2 style="margin:0 0 8px 0;color:{BRAND_DARK};font-size:20px;">📄 মূল অফিশিয়াল বিজ্ঞপ্তি (Official Notice)</h2>
    <p style="margin:0 0 14px 0;font-size:15px;color:#374151;">১০০% নির্ভুল তথ্য যাচাই করতে নিচের বাটনে ক্লিক করে সরাসরি <strong>{esc(notice['org_bn'])}</strong>-এর মূল বিজ্ঞপ্তিটি দেখুন ও ডাউনলোড করুন:</p>
    <a href="{esc(notice['source_url'])}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:{BRAND_PRIMARY};color:#ffffff;padding:12px 24px;border-radius:8px;font-weight:700;text-decoration:none;">👁️ মূল অফিশিয়াল বিজ্ঞপ্তি / পিডিএফ দেখুন ↗</a>
  </div>"""

    html_body = f"""<script type="application/ld+json">{ld_json}</script>
<div style="font-family:'Kohinoor Bangla','Hind Siliguri',sans-serif;line-height:1.9;color:{BRAND_TEXT};font-size:16.5px;">
  <p style="margin:0 0 14px 0;font-weight:500;">{esc(meta_desc)}</p>
  <div class="separator" style="clear:both;text-align:center;margin:16px 0 20px 0;">
    <img src="{esc(thumb_url)}" alt="{esc(post_title)}" title="{esc(post_title)}" width="1344" height="756" style="max-width:100%;height:auto;border-radius:12px;box-shadow:0 8px 24px rgba(15,23,42,0.12);" />
  </div>
  <span><!--more--></span>
  <div style="background:#f8fafc;border:1.5px solid #cbd5e1;border-left:5px solid {BRAND_PRIMARY};border-radius:10px;padding:15px 18px;margin:16px 0 22px 0;">
    <div style="font-size:16.5px;font-weight:700;color:{BRAND_DARK};margin-bottom:8px;">📑 সূচিপত্র (এক ক্লিকে দেখুন)</div>
    <ol style="margin:0;padding-left:20px;font-size:15px;">
      <li style="margin-bottom:5px;"><a href="#job-info" style="color:{BRAND_DARK};text-decoration:none;font-weight:600;">এক নজরে নিয়োগ/নোটিশ তথ্য (ইনফো টেবিল)</a></li>
      <li style="margin-bottom:5px;"><a href="#job-details" style="color:{BRAND_DARK};text-decoration:none;font-weight:600;">বিস্তারিত সংবাদ ও গুরুত্বপূর্ণ পয়েন্ট</a></li>
      <li style="margin-bottom:5px;"><a href="#job-check" style="color:{BRAND_DARK};text-decoration:none;font-weight:600;">যেভাবে অফিশিয়াল নোটিশ যাচাই করবেন</a></li>
      <li style="margin-bottom:5px;"><a href="#job-pdf-guide" style="color:{BRAND_DARK};text-decoration:none;font-weight:600;">AllBook.bd ফ্রি সার্কুলার গাইড PDF (Telegram)</a></li>
      <li><a href="#job-official-pdf" style="color:{BRAND_DARK};text-decoration:none;font-weight:600;">মূল অফিশিয়াল বিজ্ঞপ্তি / আবেদন লিংক</a></li>
    </ol>
  </div>
  <h2 id="job-info" style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;padding-bottom:8px;margin:22px 0 12px 0;font-size:21px;">এক নজরে নিয়োগ/নোটিশ তথ্য</h2>
  <div style="overflow-x:auto;margin:0 0 22px 0;border:1.5px solid #d1fae5;border-radius:10px;">
    <table style="width:100%;border-collapse:collapse;font-size:15.5px;">
      <tbody>
        <tr style="background:{BRAND_SOFT_BG};">
          <th style="text-align:left;padding:10px 14px;border-bottom:1px solid #d1fae5;width:34%;color:{BRAND_DARK};">প্রতিষ্ঠানের নাম</th>
          <td style="padding:10px 14px;border-bottom:1px solid #d1fae5;font-weight:600;">{esc(notice['org_bn'])}</td>
        </tr>
        <tr>
          <th style="text-align:left;padding:10px 14px;border-bottom:1px solid #d1fae5;color:{BRAND_DARK};">বিজ্ঞপ্তির ধরন</th>
          <td style="padding:10px 14px;border-bottom:1px solid #d1fae5;color:{BRAND_PRIMARY};font-weight:700;">{esc(notice['notice_type'])}</td>
        </tr>
        <tr style="background:{BRAND_SOFT_BG};">
          <th style="text-align:left;padding:10px 14px;border-bottom:1px solid #d1fae5;color:{BRAND_DARK};">সেক্টর</th>
          <td style="padding:10px 14px;border-bottom:1px solid #d1fae5;">{esc(notice.get('sector', 'Govt Job'))}</td>
        </tr>
        <tr>
          <th style="text-align:left;padding:10px 14px;border-bottom:1px solid #d1fae5;color:{BRAND_DARK};">অফিশিয়াল শিরোনাম</th>
          <td style="padding:10px 14px;border-bottom:1px solid #d1fae5;">{esc(notice['title'])}</td>
        </tr>
        <tr style="background:{BRAND_SOFT_BG};">
          <th style="text-align:left;padding:10px 14px;color:{BRAND_DARK};">অফিশিয়াল ওয়েবসাইট</th>
          <td style="padding:10px 14px;"><a href="{esc(notice['source_url'])}" target="_blank" rel="noopener noreferrer nofollow" style="color:#0284c7;font-weight:700;word-break:break-all;">{esc(notice['source_url'])}</a></td>
        </tr>
      </tbody>
    </table>
  </div>
  <h2 id="job-details" style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;padding-bottom:8px;margin:24px 0 12px 0;font-size:21px;">বিস্তারিত সংবাদ</h2>
  <p style="margin:0 0 14px 0;">{esc(str(data.get('summary', '')).strip())}</p>
  <h2 style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;padding-bottom:8px;margin:24px 0 12px 0;font-size:21px;">একনজরে গুরুত্বপূর্ণ তথ্য</h2>
  <ul style="margin:0 0 16px 0;padding-left:22px;">{pts_html}</ul>
  <h2 id="job-check" style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;padding-bottom:8px;margin:24px 0 12px 0;font-size:21px;">যেভাবে অফিশিয়াল নোটিশ যাচাই করবেন</h2>
  <p style="margin:0 0 14px 0;">{esc(str(data.get('how_to_check', '')).strip())}</p>
  <div style="background:#f8fafc;border:1.5px solid #d1fae5;border-radius:10px;padding:16px 18px;margin-top:22px;">
    <h3 style="margin:0 0 8px 0;color:{BRAND_DARK};font-size:18px;">প্রস্তুতি পরামর্শ ও ফ্রি টুলস</h3>
    <p style="margin:0 0 10px 0;">{esc(str(data.get('prep_tip', '')).strip())}</p>
    <ul style="margin:0;padding-left:20px;">
      <li><a href="/p/teletalk-photo-signature-resizer.html" style="color:{BRAND_PRIMARY};font-weight:700;text-decoration:none;">টেলিটক ছবি ও স্বাক্ষর রিসাইজার (ফ্রি টুল)</a></li>
      <li><a href="/p/govt-job-age-calculator.html" style="color:{BRAND_PRIMARY};font-weight:700;text-decoration:none;">সরকারি চাকরির বয়স ক্যালকুলেটর</a></li>
    </ul>
  </div>
  <!--TG_PDF_CTA_PLACEHOLDER-->
  <div id="job-official-pdf">
{official_pdf_section}
  </div>
</div>"""

    return {
        "slug": slug,
        "notice": notice,
        "post_title": post_title,
        "en_subtitle": en_subtitle,
        "meta_desc": meta_desc,
        "html_body": html_body,
        "thumb_url": thumb_url,
        "pdf_url": pdf_url,
    }


def get_blogger_service():
    client_id = os.environ.get("BLOGGER_CLIENT_ID", "").strip()
    client_secret = os.environ.get("BLOGGER_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("BLOGGER_REFRESH_TOKEN", "").strip()
    if not (client_id and client_secret and refresh_token):
        raise RuntimeError("Missing Blogger OAuth credentials!")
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


def send_onesignal_push(title: str, message: str, url: str):
    app_id = os.environ.get("ONESIGNAL_APP_ID", "").strip()
    api_key = os.environ.get("ONESIGNAL_REST_API_KEY", "").strip()
    if not (app_id and api_key):
        return
    payload = {
        "app_id": app_id,
        "included_segments": ["Subscribed Users"],
        "headings": {"en": title, "bn": title},
        "contents": {"en": message, "bn": message},
        "url": url,
    }
    req = urllib.request.Request(
        "https://api.onesignal.com/notifications",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Key {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(f"  [ONESIGNAL] Push sent (HTTP {resp.status})")
    except Exception as e:
        print(f"  [ONESIGNAL WARN] {e}")


def generate_circular_guide_pdf(pkg: dict, out_dir: Path) -> Path | None:
    """Generate a Zero-Hallucination AllBook.bd branded Circular Summary Guide PDF via Headless Chrome."""
    browser = find_browser_executable()
    if not browser:
        print("  [JOB PDF WARN] Headless browser not found; skipping PDF guide.")
        return None

    notice = pkg["notice"]
    esc = html_lib.escape
    clean_body = re.sub(r"<script[^>]*>.*?</script>", "", pkg["html_body"], flags=re.S | re.I)
    clean_body = re.sub(r"<iframe[^>]*>.*?</iframe>", "", clean_body, flags=re.S | re.I)
    clean_body = clean_body.replace("<span><!--more--></span>", "").replace("<!--TG_PDF_CTA_PLACEHOLDER-->", "")

    pdf_html = f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  @page {{ size: A4; margin: 10mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: 'Hind Siliguri', 'Nirmala UI', sans-serif; color: #1e293b; font-size: 13.5px; line-height: 1.72; margin: 0; background: #ffffff; }}
  .watermark {{ position: fixed; top: 46%; left: 50%; transform: translate(-50%, -50%) rotate(-30deg); font-size: 64px; font-weight: 700; color: rgba(9, 121, 105, 0.055); letter-spacing: 3px; pointer-events: none; z-index: 0; white-space: nowrap; }}
  .page-frame {{ border: 2.5px solid #064e3b; border-radius: 14px; padding: 4px; background: #ffffff; }}
  .page-inner {{ border: 1px solid #d97706; border-radius: 10px; padding: 18px 20px; position: relative; }}
  .content {{ position: relative; z-index: 1; }}
  .cover {{ background: linear-gradient(135deg, #064e3b 0%, #097969 65%, #0f766e 100%); color: #fff; padding: 20px 24px; border-radius: 12px; margin-bottom: 16px; border-bottom: 4px solid #f59e0b; }}
  .cover-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
  .brand-pill {{ display: inline-flex; align-items: center; gap: 8px; font-weight: 700; font-size: 15px; }}
  .brand-logo {{ width: 28px; height: 28px; border-radius: 50%; background: #f59e0b; color: #064e3b; display: inline-flex; align-items: center; justify-content: center; font-weight: 800; font-size: 15px; }}
  .badge {{ display: inline-block; background: rgba(245,158,11,0.22); border: 1px solid #fbbf24; color: #fef3c7; font-size: 11px; font-weight: 700; padding: 3px 11px; border-radius: 999px; }}
  .cover h1 {{ margin: 0 0 8px 0; font-size: 19.5px; line-height: 1.35; color: #fff; }}
  .meta {{ font-size: 12px; color: #d1fae5; word-break: break-all; }}
  .info-strip {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 16px; }}
  .info-card {{ background: #f0fdf4; border: 1px solid #a7f3d0; border-radius: 8px; padding: 8px 12px; font-size: 12px; }}
  .info-card span {{ display: block; color: #065f46; font-weight: 700; font-size: 11px; }}
  img {{ max-width: 100%; height: auto; border-radius: 10px; }}
  table {{ width: 100%; border-collapse: collapse; page-break-inside: avoid; }}
  .footer {{ margin-top: 22px; padding: 12px 16px; background: linear-gradient(135deg, #f0fdf4, #e0f2fe); border: 1.5px solid #097969; border-radius: 10px; text-align: center; font-size: 12px; color: #064e3b; page-break-inside: avoid; }}
</style>
</head>
<body>
  <div class="watermark">AllBook.bd</div>
  <div class="page-frame">
    <div class="page-inner">
      <div class="content">
        <div class="cover">
          <div class="cover-top">
            <div class="brand-pill">
              <span class="brand-logo">A</span>
              <span>AllBook<span style="color:#fbbf24;">.bd</span></span>
            </div>
            <span class="badge">অফিশিয়াল {esc(notice['notice_type'])} গাইড PDF</span>
          </div>
          <h1>{esc(pkg['post_title'])}</h1>
          <div class="meta">🌐 www.allbook.bd &nbsp;|&nbsp; 📲 @allbook_bd &nbsp;|&nbsp; ✓ অফিশিয়াল সোর্স: {esc(notice['source_url'])}</div>
        </div>
        <div class="info-strip">
          <div class="info-card"><span>প্রতিষ্ঠান</span>{esc(notice['org_bn'][:38])}</div>
          <div class="info-card"><span>তথ্যের মান</span>১০০% অফিশিয়াল পোর্টাল যাচাইকৃত</div>
          <div class="info-card"><span>ডেইলি লাইভ এক্সাম</span>প্রতিদিন দুপুর ২:০০টা (ফ্রি)</div>
        </div>
        {clean_body}
        <div class="footer">
          <strong>© AllBook.bd — বাংলাদেশের চাকরিপ্রত্যাশীদের নির্ভরযোগ্য প্ল্যাটফর্ম</strong><br>
          প্রতিদিন দুপুর ২টায় ফ্রি লাইভ MCQ এক্সাম ও সরকারি চাকরির আপডেট পেতে জয়েন করুন:<br>
          <strong>🌐 https://www.allbook.bd &nbsp;|&nbsp; 📲 https://t.me/allbook_bd</strong>
        </div>
      </div>
    </div>
  </div>
</body>
</html>"""

    html_file = out_dir / f"{pkg['slug']}.html"
    pdf_file = out_dir / f"{pkg['slug']}-AllBook-bd.pdf"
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
            print(f"  [JOB PDF] Generated {pdf_file.name} ({pdf_file.stat().st_size // 1024} KB)")
            return pdf_file
    except Exception as e:
        print(f"  [JOB PDF WARN] Could not generate PDF: {e}")
    return None


def upload_job_pdf_to_telegram(pdf_path: Path, pkg: dict) -> tuple[int | None, str | None]:
    """Upload AllBook.bd Circular Guide PDF to @allbook_bd and return (message_id, direct_deep_link)."""
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or "@allbook_bd"
    if not (tg_token and tg_chat and pdf_path and pdf_path.exists()):
        return None, None

    n = pkg["notice"]
    caption = (
        f"🔔 নতুন {n['notice_type']} ও ফ্রি গাইড PDF — {n['org_bn']}\n\n"
        f"📌 {pkg['post_title']}\n\n"
        f"🌐 বিস্তারিত ও অফিশিয়াল লিংক: https://www.allbook.bd\n"
        f"✅ সাথেই থাকুন — @allbook_bd"
    )[:1020]

    boundary = f"----AllBookJobPDF{uuid.uuid4().hex}"
    parts: list[bytes] = []
    for name, val in [("chat_id", tg_chat), ("caption", caption)]:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
            f"{val}\r\n".encode("utf-8")
        )
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="document"; filename="{pdf_path.name}"\r\n'
        f"Content-Type: application/pdf\r\n\r\n".encode("utf-8")
        + pdf_path.read_bytes()
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))

    req = urllib.request.Request(
        f"https://api.telegram.org/bot{tg_token}/sendDocument",
        data=b"".join(parts),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            res = json.loads(resp.read().decode("utf-8", errors="replace"))
        msg_id = res.get("result", {}).get("message_id")
        if msg_id and tg_chat.startswith("@"):
            deep_link = f"https://t.me/{tg_chat.lstrip('@')}/{msg_id}"
            print(f"  [TELEGRAM PDF] Uploaded job guide -> {deep_link}")
            return int(msg_id), deep_link
        return msg_id, "https://t.me/allbook_bd"
    except Exception as e:
        print(f"  [TELEGRAM PDF WARN] Could not upload job PDF: {e}")
        return None, None


def update_job_pdf_caption(message_id: int, title: str, notice: dict, post_url: str):
    """Update uploaded Telegram job PDF caption with the exact published AllBook.bd article URL."""
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or "@allbook_bd"
    if not (tg_token and tg_chat and message_id):
        return

    caption = (
        f"🔔 নতুন {notice['notice_type']} ও ফ্রি গাইড PDF — {notice['org_bn']}\n\n"
        f"📌 {title}\n\n"
        f"👉 বিস্তারিত ও অফিশিয়াল লিংক:\n{post_url}\n\n"
        f"📥 উপরের ফাইলটি থেকে সরাসরি ফ্রি সার্কুলার গাইড PDF ডাউনলোড করুন — AllBook.bd"
    )[:1020]
    try:
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tg_token}/editMessageCaption",
            data=json.dumps({"chat_id": tg_chat, "message_id": message_id, "caption": caption}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=20).read()
        print(f"  [TELEGRAM PDF] Updated job caption with live URL (msg #{message_id})")
    except Exception as e:
        print(f"  [TELEGRAM PDF WARN] Could not update caption: {e}")


def build_job_telegram_pdf_cta(title: str, pdf_deep_link: str) -> str:
    """AdSense-safe Telegram direct PDF deep-link CTA box for job posts."""
    safe_link = html_lib.escape(pdf_deep_link or "https://t.me/allbook_bd", quote=True)
    safe_title = html_lib.escape(title)
    return (
        f'  <div id="job-pdf-guide" style="margin:24px 0 6px 0;padding:20px 22px;border-radius:14px;'
        f'background:linear-gradient(135deg,#f0fdf4 0%,#e0f2fe 100%);'
        f'border:1.5px solid {BRAND_PRIMARY};text-align:center;">'
        f'<div style="font-size:18px;font-weight:700;color:{BRAND_DARK};margin-bottom:8px;">'
        f'📥 AllBook.bd ফ্রি সার্কুলার গাইড PDF সংগ্রহ করুন (Telegram)</div>'
        f'<p style="margin:0 0 14px 0;font-size:14.5px;color:#334155;line-height:1.65;">'
        f'<strong>{safe_title}</strong> — এর যাচাইকৃত মূল তথ্য ও আবেদন গাইড PDF আকারে আমাদের অফিসিয়াল টেলিগ্রাম চ্যানেলে দেওয়া আছে। '
        f'নিচের বাটনে ক্লিক করলেই সরাসরি এই নির্দিষ্ট PDF ফাইলটি আপনার সামনে ওপেন হবে।</p>'
        f'<a href="{safe_link}" target="_blank" rel="noopener" '
        f'style="display:inline-block;padding:12px 24px;border-radius:10px;'
        f'background:linear-gradient(90deg,#0284c7,{BRAND_PRIMARY});color:#ffffff;'
        f'font-weight:700;font-size:15px;text-decoration:none;'
        f'box-shadow:0 4px 12px rgba(9,121,105,0.25);">'
        f'📲 টেলিগ্রাম থেকে সরাসরি PDF নিন</a>'
        f'</div>'
    )


def send_telegram_and_whatsapp(
    title: str,
    notice: dict,
    post_url: str,
    pdf_deep_link: str | None = None,
    skip_telegram_text: bool = False,
):
    pdf_line = f"\n📥 ফ্রি সার্কুলার গাইড PDF (Telegram):\n{pdf_deep_link}\n" if pdf_deep_link else ""
    msg = (
        f"🔔 নতুন {notice['notice_type']} — {notice['org_bn']}\n\n"
        f"📌 {title}\n\n"
        f"👉 বিস্তারিত ও অফিশিয়াল লিংক:\n{post_url}\n"
        f"{pdf_line}\n"
        f"✅ প্রতিদিন ফ্রি লাইভ এক্সাম ও চাকরির আপডেট পেতে সাথেই থাকুন — AllBook.bd"
    )
    if not skip_telegram_text:
        tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip() or "@allbook_bd"
        if tg_token and tg_chat:
            try:
                req = urllib.request.Request(
                    f"https://api.telegram.org/bot{tg_token}/sendMessage",
                    data=json.dumps({"chat_id": tg_chat, "text": msg}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=15).read()
                print(f"  [TELEGRAM] Alert sent to {tg_chat}")
            except Exception as e:
                print(f"  [TELEGRAM WARN] {e}")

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
            req = urllib.request.Request(
                f"{wa_api_url}/waInstance{wa_id}/sendMessage/{wa_token}",
                data=json.dumps({"chatId": wa_group, "message": msg}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=15).read()
            print("  [WHATSAPP] Alert sent")
        except Exception as e:
            print(f"  [WHATSAPP WARN] {e}")


OFFICIAL_CIRCULAR_DOMAINS = (
    ".teletalk.com.bd",
    ".gov.bd",
    ".edu.bd",
    ".bb.org.bd",
    ".mil.bd",
)

TG_PIRACY_BLOCK_WORDS = (
    "জব সল্যুশন",
    "job solution",
    "পৃষ্ঠা সংখ্যা",
    "ডাইজেস্ট",
    "গাইড বই",
    "বইয়ের পিডিএফ",
    "বইয়ের পিডিএফ",
    "pdf বই",
    "রকমারি",
    "rokomari",
    "referral",
    "usdt",
    "binance",
)


def scan_bdjobnews_telegram(limit: int = 8) -> list[dict]:
    """AdSense-safe discovery scanner for @BDJobNews01.

    STRICT POLICY:
    - Accepts ONLY notices that contain a verified official Bangladesh domain
      (.teletalk.com.bd, .gov.bd, .edu.bd, .bb.org.bd, .mil.bd).
    - Blocks 100% of copyrighted book/solution PDFs, screenshots, and third-party blogs.
    - Extracts only public-domain factual metadata (org, posts, dates, official apply link)
      so AllBook.bd writes a 100% original Bengali SEO article linking strictly to the
      official government/teletalk/university portal.
    """
    html_text = fetch_html("https://t.me/s/BDJobNews01", timeout=20)
    if not html_text:
        print("  [bdjobnews_tg]  0 job notices | @BDJobNews01 (unreachable)")
        return []

    msgs = re.findall(
        r'<div class="tgme_widget_message_text js-message_text"[^>]*>(.*?)</div>',
        html_text,
        re.S,
    )
    notices = []
    seen_local = set()

    for raw_msg in reversed(msgs):
        plain = re.sub(r"<br\s*/?>", "\n", raw_msg, flags=re.I)
        plain = html_lib.unescape(re.sub(r"<[^>]+>", " ", plain))
        plain_clean = re.sub(r"[ \t]+", " ", plain).strip()
        pl = plain_clean.lower()

        if any(bad in pl for bad in TG_PIRACY_BLOCK_WORDS):
            continue
        if any(bad in pl for bad in IGNORE_LINK_WORDS):
            continue
        if not any(kw in pl for kw in JOB_NEWS_KEYWORDS):
            continue

        # Extract all URLs and require an official BD govt/teletalk/edu domain
        urls = re.findall(r"https?://[^\s\"'<>]+", plain_clean)
        official_url = ""
        for u in urls:
            u_clean = u.rstrip(").,;।")
            host = urllib.parse.urlparse(u_clean).netloc.lower()
            if any(host.endswith(dom) or host == dom.lstrip(".") for dom in OFFICIAL_CIRCULAR_DOMAINS):
                official_url = u_clean
                break

        if not official_url:
            continue

        # Extract clean factual fields (public domain facts only)
        org_m = re.search(r"প্রতিষ্ঠান[ঃ:]\s*([^\n♦🛑]+)", plain_clean)
        posts_m = re.search(r"পদ\s*সংখ্যা[ঃ:]\s*([^\n♦🛑]+)", plain_clean)
        start_m = re.search(r"আবেদন\s*শুরু[ঃ:]\s*([^\n♦🛑]+)", plain_clean)
        end_m = re.search(r"আবেদনের?\s*শেষ\s*(?:তারিখ|সময়)?[ঃ:]\s*([^\n♦🛑]+)", plain_clean)

        org_bn = org_m.group(1).strip(" ।-") if org_m else "সরকারি প্রতিষ্ঠান (টেলিটক)"
        org_bn = org_bn[:110]
        notice_type = classify_notice(plain_clean[:220])
        if notice_type == "গুরুত্বপূর্ণ নোটিশ":
            notice_type = "নিয়োগ বিজ্ঞপ্তি"

        title_parts = [f"{org_bn} {notice_type}"]
        if posts_m:
            title_parts.append(f"পদ সংখ্যা: {posts_m.group(1).strip()[:40]}")
        if start_m:
            title_parts.append(f"আবেদন শুরু: {start_m.group(1).strip()[:35]}")
        elif end_m:
            title_parts.append(f"শেষ তারিখ: {end_m.group(1).strip()[:35]}")

        title = " — ".join(title_parts)[:240]
        nid = hashlib.sha1(f"bdjobnews_tg:{official_url}:{org_bn}".encode("utf-8")).hexdigest()[:12]
        if nid in seen_local:
            continue
        seen_local.add(nid)

        host = urllib.parse.urlparse(official_url).netloc.lower()
        is_edu = host.endswith(".edu.bd")
        org_en = "UNIVERSITY • OFFICIAL CIRCULAR" if is_edu else "OFFICIAL TELETALK • GOVT CIRCULAR"
        labels = ["Job Circular", "University Job" if is_edu else "Govt Job", "Teletalk"]

        notices.append(
            {
                "id": f"bdjobnews_tg-{nid}",
                "portal_key": "bdjobnews_tg",
                "org_bn": org_bn,
                "org_en": org_en,
                "sector": "University" if is_edu else "Ministry & Teletalk",
                "labels": labels,
                "notice_type": notice_type,
                "title": title,
                "source_url": official_url,
                "portal_url": official_url,
            }
        )
        if len(notices) >= limit:
            break

    print(f"  [{'bdjobnews_tg':12s}] {len(notices):2d} verified official notices | @BDJobNews01 (.gov/.teletalk/.edu only)")
    return notices


def scan_all_portals() -> list[dict]:
    found = []
    for portal in OFFICIAL_PORTALS:
        html_text = fetch_html(portal["url"])
        items = extract_notices(html_text, portal)
        print(f"  [{portal['key']:12s}] {len(items):2d} job notices | {portal['org_bn']}")
        found.extend(items)
    found.extend(scan_bdjobnews_telegram())
    return found


def main():
    parser = argparse.ArgumentParser(description="AllBook.bd All-Sector Govt Job News & Result Monitor")
    parser.add_argument("--dry-run", action="store_true", help="Scan portals and print detected notices only")
    parser.add_argument("--init", action="store_true", help="Seed data/seen_job_notices.json with current notices")
    parser.add_argument("--test-thumb", help="Generate a sample bilingual job thumbnail at the given path")
    parser.add_argument("--step", choices=["prep", "publish"], help="2-step workflow: prep (filter+thumb) -> publish")
    parser.add_argument("--draft", action="store_true", help="Publish new notices as Blogger drafts")
    parser.add_argument("--max-posts", type=int, default=3, help="Max new posts to publish per run (default: 3)")
    args = parser.parse_args()

    if args.test_thumb:
        sample_notice = {
            "id": "dpe-sample",
            "org_bn": "প্রাথমিক শিক্ষা অধিদপ্তর (DPE)",
            "org_en": "DPE • PRIMARY TEACHER JOB",
            "sector": "Primary",
            "notice_type": "নিয়োগ বিজ্ঞপ্তি",
            "title": "সরকারি প্রাথমিক বিদ্যালয়ে সহকারী শিক্ষক নিয়োগ বিজ্ঞপ্তি ২০২৭",
        }
        generate_job_thumbnail(
            "sample-job",
            sample_notice,
            "প্রাথমিক সহকারী শিক্ষক নিয়োগ বিজ্ঞপ্তি ২০২৭: আবেদন ও বয়সসীমা",
            "Primary Teacher Govt Job Circular 2027 • Apply & Exam Guide",
            out_override=Path(args.test_thumb),
        )
        return

    print(f"=== AllBook.bd All-Sector Job Monitor ({datetime.now(BD_TZ).strftime('%Y-%m-%d %H:%M BD')}) ===")

    if args.step == "publish":
        if not PENDING_FILE.exists():
            print("No pending verified job posts to publish.")
            return
        pending = json.loads(PENDING_FILE.read_text(encoding="utf-8"))
        if not pending:
            PENDING_FILE.unlink(missing_ok=True)
            print("Pending queue empty.")
            return

        seen_data = load_seen()
        blogger = get_blogger_service()
        published_count = 0

        for pkg in pending:
            n = pkg["notice"]
            try:
                tg_pdf_msg_id = None
                tg_pdf_link = "https://t.me/allbook_bd"
                if not args.draft:
                    with tempfile.TemporaryDirectory() as tmpdir:
                        pdf_path = generate_circular_guide_pdf(pkg, Path(tmpdir))
                        if pdf_path:
                            msg_id, deep_link = upload_job_pdf_to_telegram(pdf_path, pkg)
                            if msg_id and deep_link:
                                tg_pdf_msg_id = msg_id
                                tg_pdf_link = deep_link

                cta_html = build_job_telegram_pdf_cta(pkg["post_title"], tg_pdf_link)
                final_html = pkg["html_body"].replace("<!--TG_PDF_CTA_PLACEHOLDER-->", cta_html)
                if "<!--TG_PDF_CTA_PLACEHOLDER-->" not in pkg["html_body"]:
                    final_html = pkg["html_body"] + "\n" + cta_html

                labels = list(dict.fromkeys(n["labels"] + [n["notice_type"]]))
                body = {
                    "kind": "blogger#post",
                    "title": pkg["post_title"],
                    "content": final_html,
                    "labels": labels,
                }
                res = blogger.posts().insert(blogId=BLOG_ID, body=body, isDraft=args.draft).execute()
                post_url = res.get("url", "https://www.allbook.bd/")
                print(f"[PUBLISHED {'DRAFT' if args.draft else 'LIVE'}] {pkg['post_title']} -> {post_url}")

                if not args.draft:
                    if tg_pdf_msg_id:
                        update_job_pdf_caption(tg_pdf_msg_id, pkg["post_title"], n, post_url)
                    send_onesignal_push(
                        title=f"🔔 {n['notice_type']} — {n['org_bn']}",
                        message=pkg["post_title"],
                        url=post_url,
                    )
                    send_telegram_and_whatsapp(
                        pkg["post_title"],
                        n,
                        post_url,
                        pdf_deep_link=tg_pdf_link if tg_pdf_msg_id else None,
                        skip_telegram_text=bool(tg_pdf_msg_id),
                    )

                seen_data["published"].append(
                    {
                        "id": n["id"],
                        "title": pkg["post_title"],
                        "url": post_url,
                        "thumb": pkg["thumb_url"],
                        "at": datetime.now(BD_TZ).isoformat(),
                    }
                )
                published_count += 1
            except Exception as e:
                print(f"  [ERROR] Failed to publish {n['id']}: {e}")

        save_seen(seen_data)
        PENDING_FILE.unlink(missing_ok=True)
        print(f"Done. Published {published_count} verified job/result post(s) with bilingual thumbnails.")
        return

    all_notices = scan_all_portals()
    print(f"\nTotal active official notices scanned: {len(all_notices)}")

    seen_data = load_seen()
    seen_set = set(seen_data.get("seen_ids", []))

    if args.dry_run:
        for n in all_notices[:15]:
            print(f"  • [{n['sector']} | {n['notice_type']}] {n['title'][:90]} -> {n['source_url']}")
        return

    if args.init:
        for n in all_notices:
            if n["id"] not in seen_set:
                seen_set.add(n["id"])
                seen_data["seen_ids"].append(n["id"])
        save_seen(seen_data)
        print(f"[INIT] Seeded {len(seen_data['seen_ids'])} baseline official notices in {SEEN_FILE}")
        return

    if args.step == "prep":
        new_notices = [n for n in all_notices if n["id"] not in seen_set]
        print(f"New unseen official notices found: {len(new_notices)}")
        pending = []

        for n in new_notices:
            seen_data["seen_ids"].append(n["id"])
            seen_set.add(n["id"])
            if len(pending) >= args.max_posts:
                continue
            try:
                pkg = build_news_post_package(n)
                if pkg is None:
                    continue
                generate_job_thumbnail(pkg["slug"], n, pkg["post_title"], pkg["en_subtitle"])
                pending.append(pkg)
            except Exception as e:
                print(f"  [ERROR] Prep failed for {n['id']}: {e}")

        save_seen(seen_data)
        if pending:
            PENDING_FILE.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"[PREP] Prepared {len(pending)} verified job post(s) + WebP thumbnails.")
        else:
            PENDING_FILE.unlink(missing_ok=True)
            print("[PREP] No valid new job/exam/result notices to publish.")


if __name__ == "__main__":
    main()
