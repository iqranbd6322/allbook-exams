#!/usr/bin/env python3
"""
AllBook.bd — All-Sector Bangladesh Govt Job News, Exam Date & Result Monitor Bot
Monitors official Bangladesh government portals across ALL sectors:
  - BCS & Non-Cadre (bpsc.gov.bd)
  - Primary, NTRCA & Education (dpe.gov.bd, ntrca.gov.bd, dshe.gov.bd)
  - Banks (erecruitment.bb.org.bd)
  - Armed Forces / Defence (Army, Navy, Air Force)
  - Police & Forces (Police, BGB, Ansar-VDP, Coast Guard, Fire Service)
  - Ministries, Teletalk AllJobs, Railway, NBR, DGHS, Judicial (BJS)

When a brand-new official circular, exam schedule, admit card, or result is detected:
  1. Generates a 100% original, AdSense-safe Bengali news article via Groq/Gemini AI
     citing the exact official .gov.bd / .mil.bd source URL
  2. Publishes to AllBook.bd via Blogger API v3 (live or --draft)
  3. Sends instant push notifications via OneSignal Web Push API + Telegram + WhatsApp

Usage:
  python scripts/job_news_bot.py --dry-run
  python scripts/job_news_bot.py --init
  python scripts/job_news_bot.py --run [--draft] [--max-posts 3]
"""

import argparse
import hashlib
import html as html_lib
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

BD_TZ = timezone(timedelta(hours=6))
ROOT = Path(__file__).resolve().parent.parent
SEEN_FILE = ROOT / "data" / "seen_job_notices.json"
BLOG_ID = os.environ.get("BLOGGER_BLOG_ID", "2310551399154438372")

BRAND_PRIMARY = "#097969"
BRAND_DARK = "#064e3b"
BRAND_TEXT = "#1f2937"
BRAND_SOFT_BG = "#f0fdf4"

# All major official Bangladesh government job portals (A-to-Z sectors)
OFFICIAL_PORTALS = [
    # 1. BCS & Non-Cadre
    {
        "key": "bpsc",
        "org_bn": "বাংলাদেশ সরকারি কর্ম কমিশন (BPSC)",
        "sector": "BCS",
        "labels": ["Job Circular", "BCS", "Govt Job"],
        "url": "https://bpsc.gov.bd/",
    },
    # 2. Primary, NTRCA & Secondary Teachers
    {
        "key": "dpe",
        "org_bn": "প্রাথমিক শিক্ষা অধিদপ্তর (DPE)",
        "sector": "Primary",
        "labels": ["Job Circular", "Primary", "Govt Job"],
        "url": "https://dpe.gov.bd/site/view/notices",
    },
    {
        "key": "ntrca",
        "org_bn": "বেসরকারি শিক্ষক নিবন্ধন ও প্রত্যয়ন কর্তৃপক্ষ (NTRCA)",
        "sector": "NTRCA",
        "labels": ["Job Circular", "NTRCA", "Govt Job"],
        "url": "https://ntrca.gov.bd/site/view/notices",
    },
    {
        "key": "dshe",
        "org_bn": "মাধ্যমিক ও উচ্চশিক্ষা অধিদপ্তর (DSHE)",
        "sector": "Education",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://dshe.gov.bd/site/view/notices",
    },
    # 3. Bangladesh Bank & Govt Banks
    {
        "key": "bb_bank",
        "org_bn": "বাংলাদেশ ব্যাংক (ব্যাংকার্স সিলেকশন কমিটি)",
        "sector": "Bank",
        "labels": ["Job Circular", "Bank", "Govt Job"],
        "url": "https://erecruitment.bb.org.bd/onlineapp/joblist.php",
    },
    # 4. Armed Forces (Army, Navy, Air Force)
    {
        "key": "army",
        "org_bn": "বাংলাদেশ সেনাবাহিনী (Bangladesh Army)",
        "sector": "Defence",
        "labels": ["Job Circular", "Defence", "Army", "Govt Job"],
        "url": "https://joinbangladesharmy.army.mil.bd/",
    },
    {
        "key": "navy",
        "org_bn": "বাংলাদেশ নৌবাহিনী (Bangladesh Navy)",
        "sector": "Defence",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://joinnavy.navy.mil.bd/",
    },
    {
        "key": "airforce",
        "org_bn": "বাংলাদেশ বিমান বাহিনী (Bangladesh Air Force)",
        "sector": "Defence",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://joinairforce.baf.mil.bd/",
    },
    # 5. Police, BGB, Ansar-VDP, Coast Guard, Fire Service
    {
        "key": "police",
        "org_bn": "বাংলাদেশ পুলিশ (Bangladesh Police)",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Police", "Defence", "Govt Job"],
        "url": "https://www.police.gov.bd/",
    },
    {
        "key": "bgb",
        "org_bn": "বর্ডার গার্ড বাংলাদেশ (BGB)",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://bgb.gov.bd/site/view/notices",
    },
    {
        "key": "ansarvdp",
        "org_bn": "বাংলাদেশ আনসার ও গ্রাম প্রতিরক্ষা বাহিনী (Ansar-VDP)",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://ansarvdp.gov.bd/site/view/notices",
    },
    {
        "key": "fireservice",
        "org_bn": "ফায়ার সার্ভিস ও সিভিল ডিফেন্স",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://fireservice.gov.bd/site/view/notices",
    },
    {
        "key": "coastguard",
        "org_bn": "বাংলাদেশ কোস্ট গার্ড",
        "sector": "Police & Forces",
        "labels": ["Job Circular", "Defence", "Govt Job"],
        "url": "https://coastguard.gov.bd/site/view/notices",
    },
    # 6. Ministries, Teletalk AllJobs, Railway, NBR, Health, Judicial
    {
        "key": "teletalk",
        "org_bn": "টেলিটক অলজবস (সরকারি চাকরির পোর্টাল)",
        "sector": "Ministry & Teletalk",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://alljobs.teletalk.com.bd/bn/jobs/government/list/",
    },
    {
        "key": "railway",
        "org_bn": "বাংলাদেশ রেলওয়ে",
        "sector": "Ministry & Teletalk",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://railway.gov.bd/site/view/notices",
    },
    {
        "key": "nbr",
        "org_bn": "জাতীয় রাজস্ব বোর্ড (NBR)",
        "sector": "Ministry & Teletalk",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://nbr.gov.bd/",
    },
    {
        "key": "dghs",
        "org_bn": "স্বাস্থ্য অধিদপ্তর (DGHS)",
        "sector": "Ministry & Teletalk",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://dghs.gov.bd/site/view/notices",
    },
    {
        "key": "bjs",
        "org_bn": "বাংলাদেশ জুডিশিয়াল সার্ভিস কমিশন (BJSC)",
        "sector": "Judicial",
        "labels": ["Job Circular", "Govt Job"],
        "url": "https://bjsc.gov.bd/site/view/notices",
    },
]

# Strict keywords: ONLY public job circulars, job exam schedules, admit cards, seat plans, or job results
JOB_NEWS_KEYWORDS = [
    "নিয়োগ বিজ্ঞপ্তি", "নিয়োগ বিজ্ঞপ্তি", "নিয়োগ", "নিয়োগ", "চাকরি", "সার্কুলার",
    "প্রবেশপত্র", "আসন বিন্যাস", "ফলাফল", "রেজাল্ট", "ফল প্রকাশ", "মেধাতালিকা",
    "লিখিত পরীক্ষা", "প্রিলিমিনারি", "মৌখিক পরীক্ষা", "ভাইভা", "ব্যবহারিক পরীক্ষা",
    "পরীক্ষার সময়সূচি", "পরীক্ষার সময়সূচি", "পরীক্ষার তারিখ", "চূড়ান্ত ফলাফল", "চূড়ান্ত ফলাফল",
    "সুপারিশ", "সৈনিক", "কনস্টেবল", "সাব-ইন্সপেক্টর", "ক্যাডেট",
    "job circular", "recruitment", "vacancy", "admit card", "seat plan",
    "exam schedule", "written result", "preliminary result", "final result", "viva schedule", "merit list",
]

# Strict blocklist: reject auctions, tenders, internal/departmental exams, officer lists, transfers, etc.
IGNORE_LINK_WORDS = [
    "নিলাম", "পুনঃনিলাম", "auction", "টেন্ডার", "দরপত্র", "tender", "e-gp", "কোটেশন", "ইজারা",
    "সিনিয়র স্কেল", "সিনিয়র স্কেল", "বিভাগীয় পরীক্ষা", "বিভাগীয় পরীক্ষা", "departmental exam",
    "অফিসার তালিকা", "কর্মকর্তার তালিকা", "জ্যেষ্ঠতা", "পদোন্নতি", "পদায়ন", "পদায়ন", "বদলি",
    "অফিস আদেশ", "প্রজ্ঞাপন", "ছুটি", "বহিঃবাংলাদেশ", "পাসপোর্ট", "অনাপত্তি", "noc",
    "ভ্রমণ", "প্রশিক্ষণ", "সেমিনার", "সভার", "কর্মশালা", "বাজেট", "অডিট", "পেনশন",
    "ভাতা", "উপবৃত্তি", "বই বিতরণ", "ভর্তি বিজ্ঞপ্তি", "তদন্ত", "বরখাস্ত", "বিভাগীয় মামলা",
    "কাস্টম", "শুল্ক", "ভ্যাট", "আয়কর", "আয়কর", "শোক", "দিবস", "উদযাপন", "কমিটি গঠন",
]


def fetch_html(url: str, timeout: int = 18) -> str:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # Some BD .gov.bd portals have misconfigured intermediate SSL certs
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AllBookJobMonitor/1.0",
            "Accept-Language": "bn-BD,bn;q=0.9,en;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"  [WARN] Fetch failed ({url}): {e}")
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

    # Match anchor tags with meaningful text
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
    # Keep last 2000 seen IDs to avoid unbounded growth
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
            "User-Agent": "AllBookJobMonitor/1.0",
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


def build_news_post_html(notice: dict) -> tuple[str, str, str] | None:
    """
    Validate via AI gatekeeper that the notice is strictly a public job circular,
    job exam date/schedule, admit card/seat plan, or job exam result.
    Returns (post_title, meta_desc, html_body) or None if rejected.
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
  "seo_title": "আকর্ষণীয় ও নির্ভুল বাংলা শিরোনাম (সর্বোচ্চ ৯৫ অক্ষর)",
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
        print(f"  [SKIPPED BY AI FILTER] {notice['title'][:75]} | Reason: {data.get('reject_reason', 'Not a job circular/exam/result')}")
        return None

    esc = html_lib.escape
    post_title = str(data.get("seo_title") or f"{notice['org_bn']} — {notice['notice_type']}: {notice['title'][:65]}").strip()
    meta_desc = str(data.get("meta_description") or f"{notice['org_bn']}-এর নতুন {notice['notice_type']} প্রকাশিত হয়েছে। বিস্তারিত ও অফিশিয়াল লিংক দেখুন AllBook.bd-এ।").strip()

    pts_html = "".join(
        f'<li style="margin-bottom:8px;">{esc(str(p).strip())}</li>'
        for p in data.get("key_points", [])
        if str(p).strip()
    )

    body = f"""<div style="font-family:'Kohinoor Bangla','Hind Siliguri',sans-serif;line-height:1.9;color:{BRAND_TEXT};font-size:16.5px;">
  <p style="margin:0 0 14px 0;font-weight:500;">{esc(meta_desc)}</p>
  <span><!--more--></span>
  <div style="background:{BRAND_SOFT_BG};border-left:5px solid {BRAND_PRIMARY};border-radius:8px;padding:14px 18px;margin:16px 0 22px 0;">
    <div><strong>প্রতিষ্ঠান:</strong> {esc(notice['org_bn'])}</div>
    <div><strong>বিজ্ঞপ্তির ধরন:</strong> {esc(notice['notice_type'])}</div>
    <div><strong>অফিশিয়াল শিরোনাম:</strong> {esc(notice['title'])}</div>
  </div>
  <h2 style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;padding-bottom:8px;margin:24px 0 12px 0;font-size:21px;">বিস্তারিত সংবাদ</h2>
  <p style="margin:0 0 14px 0;">{esc(str(data.get('summary', '')).strip())}</p>
  <h2 style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;padding-bottom:8px;margin:24px 0 12px 0;font-size:21px;">একনজরে গুরুত্বপূর্ণ তথ্য</h2>
  <ul style="margin:0 0 16px 0;padding-left:22px;">{pts_html}</ul>
  <h2 style="color:{BRAND_PRIMARY};border-bottom:2px solid #d1fae5;padding-bottom:8px;margin:24px 0 12px 0;font-size:21px;">যেভাবে অফিশিয়াল নোটিশ যাচাই করবেন</h2>
  <p style="margin:0 0 14px 0;">{esc(str(data.get('how_to_check', '')).strip())}</p>
  <p style="margin:14px 0 20px 0;">
    <a href="{esc(notice['source_url'])}" target="_blank" rel="noopener noreferrer nofollow" style="display:inline-block;background:{BRAND_PRIMARY};color:#ffffff;padding:12px 22px;border-radius:8px;font-weight:700;text-decoration:none;">অফিশিয়াল নোটিশ / ওয়েবসাইট দেখুন ↗</a>
  </p>
  <div style="background:#f8fafc;border:1.5px solid #d1fae5;border-radius:10px;padding:16px 18px;margin-top:22px;">
    <h3 style="margin:0 0 8px 0;color:{BRAND_DARK};font-size:18px;">প্রস্তুতি পরামর্শ ও ফ্রি টুলস</h3>
    <p style="margin:0 0 10px 0;">{esc(str(data.get('prep_tip', '')).strip())}</p>
    <ul style="margin:0;padding-left:20px;">
      <li><a href="/p/teletalk-photo-signature-resizer.html" style="color:{BRAND_PRIMARY};font-weight:700;text-decoration:none;">টেলিটক ছবি ও স্বাক্ষর রিসাইজার (ফ্রি টুল)</a></li>
      <li><a href="/p/govt-job-age-calculator.html" style="color:{BRAND_PRIMARY};font-weight:700;text-decoration:none;">সরকারি চাকরির বয়স ক্যালকুলেটর</a></li>
    </ul>
  </div>
</div>"""
    return post_title, meta_desc, body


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


def send_telegram_and_whatsapp(title: str, notice: dict, post_url: str):
    msg = (
        f"🔔 নতুন {notice['notice_type']} — {notice['org_bn']}\n\n"
        f"📌 {title}\n\n"
        f"👉 বিস্তারিত ও অফিশিয়াল লিংক:\n{post_url}\n\n"
        f"✅ প্রতিদিন ফ্রি লাইভ এক্সাম ও জব আপডেট পেতে সাথেই থাকুন — AllBook.bd"
    )
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat:
        try:
            req = urllib.request.Request(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                data=json.dumps({"chat_id": tg_chat, "text": msg}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=15).read()
            print("  [TELEGRAM] Alert sent")
        except Exception as e:
            print(f"  [TELEGRAM WARN] {e}")

    wa_id = os.environ.get("GREEN_API_ID", "").strip()
    wa_token = os.environ.get("GREEN_API_TOKEN", "").strip()
    wa_group = os.environ.get("WHATSAPP_GROUP_ID", "").strip()
    if wa_id and wa_token and wa_group:
        try:
            req = urllib.request.Request(
                f"https://api.green-api.com/waInstance{wa_id}/sendMessage/{wa_token}",
                data=json.dumps({"chatId": wa_group, "message": msg}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=15).read()
            print("  [WHATSAPP] Alert sent")
        except Exception as e:
            print(f"  [WHATSAPP WARN] {e}")


def scan_all_portals() -> list[dict]:
    found = []
    for portal in OFFICIAL_PORTALS:
        html_text = fetch_html(portal["url"])
        items = extract_notices(html_text, portal)
        print(f"  [{portal['key']:12s}] {len(items):2d} job notices | {portal['org_bn']}")
        found.extend(items)
    return found


def main():
    parser = argparse.ArgumentParser(description="AllBook.bd All-Sector Govt Job News & Result Monitor")
    parser.add_argument("--dry-run", action="store_true", help="Scan portals and print detected notices only")
    parser.add_argument("--init", action="store_true", help="Seed data/seen_job_notices.json with current notices")
    parser.add_argument("--run", action="store_true", help="Detect new notices, publish posts, and send push alerts")
    parser.add_argument("--draft", action="store_true", help="Publish new notices as Blogger drafts")
    parser.add_argument("--max-posts", type=int, default=3, help="Max new posts to publish per run (default: 3)")
    args = parser.parse_args()

    print(f"=== AllBook.bd All-Sector Job Monitor ({datetime.now(BD_TZ).strftime('%Y-%m-%d %H:%M BD')}) ===")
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

    if args.run:
        new_notices = [n for n in all_notices if n["id"] not in seen_set]
        print(f"New unseen official notices found: {len(new_notices)}")
        if not new_notices:
            return

        blogger = get_blogger_service()
        published_count = 0

        for n in new_notices:
            seen_data["seen_ids"].append(n["id"])
            seen_set.add(n["id"])

            if published_count >= args.max_posts:
                continue

            try:
                built = build_news_post_html(n)
                if built is None:
                    continue
                post_title, meta_desc, html_body = built
                labels = list(dict.fromkeys(n["labels"] + [n["notice_type"]]))
                body = {"kind": "blogger#post", "title": post_title, "content": html_body, "labels": labels}
                res = blogger.posts().insert(blogId=BLOG_ID, body=body, isDraft=args.draft).execute()
                post_url = res.get("url", "https://www.allbook.bd/")
                print(f"[PUBLISHED {'DRAFT' if args.draft else 'LIVE'}] {post_title} -> {post_url}")

                if not args.draft:
                    send_onesignal_push(
                        title=f"🔔 {n['notice_type']} — {n['org_bn']}",
                        message=post_title,
                        url=post_url,
                    )
                    send_telegram_and_whatsapp(post_title, n, post_url)

                seen_data["published"].append(
                    {
                        "id": n["id"],
                        "title": post_title,
                        "url": post_url,
                        "at": datetime.now(BD_TZ).isoformat(),
                    }
                )
                published_count += 1
            except Exception as e:
                print(f"  [ERROR] Failed to publish {n['id']}: {e}")

        save_seen(seen_data)
        print(f"Done. Published {published_count} new official job/result post(s).")


if __name__ == "__main__":
    main()
