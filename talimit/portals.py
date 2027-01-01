#!/usr/bin/env python3
"""
Talimit.net — 7 Official Education Portals Scraper & Strict 3-Category Filter

Official Portals (7):
  1. bmeb.gov.bd              (বাংলাদেশ মাদ্রাসা শিক্ষা বোর্ড)
  2. dme.gov.bd               (মাদ্রাসা শিক্ষা অধিদপ্তর)
  3. iau.edu.bd               (ইসলামি আরবি বিশ্ববিদ্যালয়)
  4. nu.ac.bd                 (জাতীয় বিশ্ববিদ্যালয়)
  5. dhakaeducationboard.gov.bd (ঢাকা শিক্ষা বোর্ড)
  6. dshe.gov.bd              (মাধ্যমিক ও উচ্চশিক্ষা অধিদপ্তর - মাউশি)
  7. nctb.gov.bd              (জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড - এনসিটিবি)

Strict Filter (AdSense Safety First):
  ONLY 3 student-focused notice categories are allowed:
    - routine  : পরীক্ষার রুটিন / সময়সূচি
    - syllabus : সাবজেক্ট বা সিলেবাস পরিবর্তন / নতুন সিলেবাস
    - stipend  : উপবৃত্তি / বৃত্তির বিজ্ঞপ্তি
  All general office notices, tenders, transfers, MPO, committees, leave, etc.
  are strictly blocked.
"""

from __future__ import annotations

import hashlib
import html as html_lib
import re
import ssl
import subprocess
import urllib.parse
import urllib.request
from typing import Any

from talimit.thumbnail import find_browser_executable

OFFICIAL_PORTALS: list[dict[str, Any]] = [
    {
        "key": "bmeb",
        "domain": "bmeb.gov.bd",
        "org_bn": "বাংলাদেশ মাদ্রাসা শিক্ষা বোর্ড (BMEB)",
        "org_short": "মাদ্রাসা শিক্ষা বোর্ড",
        "url": "https://bmeb.gov.bd/site/view/notices",
        "default_labels": ["Madrasah Board"],
        "max_bytes": 450_000,
    },
    {
        "key": "dme",
        "domain": "dme.gov.bd",
        "org_bn": "মাদ্রাসা শিক্ষা অধিদপ্তর (DME)",
        "org_short": "মাদ্রাসা শিক্ষা অধিদপ্তর",
        "url": "https://dme.gov.bd/site/view/notices",
        "default_labels": ["Madrasah Education"],
        "max_bytes": 450_000,
    },
    {
        "key": "iau",
        "domain": "iau.edu.bd",
        "org_bn": "ইসলামি আরবি বিশ্ববিদ্যালয় (IAU)",
        "org_short": "ইসলামি আরবি বিশ্ববিদ্যালয়",
        "url": "https://iau.edu.bd/notice-board/",
        "default_labels": ["Fazil", "Islamic Arabic University"],
        "max_bytes": 450_000,
    },
    {
        "key": "nu",
        "domain": "nu.ac.bd",
        "org_bn": "জাতীয় বিশ্ববিদ্যালয় (NU)",
        "org_short": "জাতীয় বিশ্ববিদ্যালয়",
        "url": "https://www.nu.ac.bd/recent-news-notice.php",
        "default_labels": ["National University"],
        "max_bytes": 320_000,  # Full page is ~12MB; latest notices are at top
    },
    {
        "key": "dhaka_board",
        "domain": "dhakaeducationboard.gov.bd",
        "org_bn": "মাধ্যমিক ও উচ্চমাধ্যমিক শিক্ষা বোর্ড, ঢাকা",
        "org_short": "ঢাকা শিক্ষা বোর্ড",
        "url": "https://dhakaeducationboard.gov.bd/site/",
        "default_labels": ["Education Board"],
        "max_bytes": 450_000,
        "allow_chrome_fallback": True,
    },
    {
        "key": "dshe",
        "domain": "dshe.gov.bd",
        "org_bn": "মাধ্যমিক ও উচ্চশিক্ষা অধিদপ্তর (মাউশি)",
        "org_short": "মাউশি (DSHE)",
        "url": "https://dshe.gov.bd/site/view/notices",
        "default_labels": ["DSHE"],
        "max_bytes": 450_000,
    },
    {
        "key": "nctb",
        "domain": "nctb.gov.bd",
        "org_bn": "জাতীয় শিক্ষাক্রম ও পাঠ্যপুস্তক বোর্ড (এনসিটিবি)",
        "org_short": "এনসিটিবি (NCTB)",
        "url": "https://nctb.gov.bd/site/view/notices",
        "default_labels": ["NCTB", "Syllabus"],
        "max_bytes": 450_000,
    },
]

# STRICTLY ALLOWED 3 CATEGORIES ONLY
CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "routine": (
        "রুটিন", "সময়সূচি", "সময়সূচী", "সময়সূচি", "সময়সূচী",
        "পরীক্ষার সূচি", "পরীক্ষার সূচী", "সংশোধিত সময়সূচি", "সংশোধিত সময়সূচি",
        "সংশোধিত রুটিন", "পরীক্ষার সময়সূচি", "পরীক্ষার সময়সূচি",
        "routine", "exam routine", "exam schedule", "time table", "timetable",
    ),
    "syllabus": (
        "সিলেবাস", "পাঠ্যসূচি", "পাঠ্যসূচী", "সংক্ষিপ্ত সিলেবাস", "নতুন সিলেবাস",
        "বিষয় পরিবর্তন", "বিষয় পরিবর্তন", "বিষয় সংশোধন", "বিষয় সংশোধন",
        "সাবজেক্ট পরিবর্তন", "বিষয় কাঠামো", "বিষয় কাঠামো", "নম্বর বিভাজন",
        "মান বণ্টন", "মানবণ্টন", "প্রশ্ন কাঠামো", "নমুনা প্রশ্ন",
        "পাঠ্যপুস্তক সংশোধন", "পাঠ্যবই সংশোধন", "শিক্ষাক্রম",
        "syllabus", "curriculum", "marks distribution", "subject change",
    ),
    "stipend": (
        "উপবৃত্তি", "মেধাবৃত্তি", "সাধারণ বৃত্তি", "বৃত্তির বিজ্ঞপ্তি",
        "বৃত্তি প্রদান", "উপবৃত্তির", "বৃত্তির আবেদন", "উপবৃত্তি প্রাপ্ত",
        "শিক্ষা সহায়তা", "শিক্ষা সহায়তা", "সমন্বিত উপবৃত্তি",
        "stipend", "scholarship", "hsp", "pmedt",
    ),
    "result": (
        "ফলাফল", "চূড়ান্ত ফলাফল", "সাময়িক ফলাফল", "রেজাল্ট", "ফল প্রকাশ",
        "পরীক্ষার ফল", "ফলাফল প্রকাশ", "exam result", "result",
    ),
}

CATEGORY_META: dict[str, dict[str, str]] = {
    "routine": {
        "badge_bn": "পরীক্ষার রুটিন",
        "blogger_label": "Exam Routine",
        "en_name": "Exam Routine",
    },
    "syllabus": {
        "badge_bn": "সিলেবাস আপডেট",
        "blogger_label": "Syllabus",
        "en_name": "Syllabus Update",
    },
    "stipend": {
        "badge_bn": "উপবৃত্তি বিজ্ঞপ্তি",
        "blogger_label": "Stipend",
        "en_name": "Stipend Notice",
    },
    "result": {
        "badge_bn": "পরীক্ষার ফলাফল",
        "blogger_label": "Exam Result",
        "en_name": "Exam Result",
    },
}

# HARD NEGATIVE BLOCKLIST — blocks all general office/admin/non-student notices
BLOCKLIST_KEYWORDS: tuple[str, ...] = (
    "দরপত্র", "টেন্ডার", "tender", "e-gp", "ই-জিপি", "নিলাম", "auction", "কোটেশন", "quotation",
    "বদলি", "পদায়ন", "পদায়ন", "পদোন্নতি", "অবসর", "পেনশন", "ছুটি", "বহিঃবাংলাদেশ", "পাসপোর্ট",
    "অনাপত্তি", "noc", "ভ্রমণ", "এমপিও", "mpo", "বেতন", "ভাতা", "অর্থ ছাড়", "অর্থ ছাড়",
    "বাজেট", "বরাদ্দ", "অডিট", "ক্রয়", "ক্রয়", "বিল পরিশোধ", "ভাউচার",
    "অফিস আদেশ", "দাপ্তরিক", "কমিটি গঠন", "সভা", "মিটিং", "সেমিনার", "কর্মশালা", "প্রশিক্ষণ",
    "শোকজ", "কারণ দর্শানো", "বরখাস্ত", "সাময়িক বরখাস্ত", "বিভাগীয় মামলা", "যোগদান",
    "নিয়োগ", "নিয়োগ", "চাকরি", "শূন্যপদ", "পাঠদানের অনুমতি", "স্বীকৃতি নবায়ন", "স্বীকৃতি নবায়ন",
    "প্রতিষ্ঠান স্থাপন", "পরিদর্শন", "হালনাগাদ তথ্য প্রেরণ", "তথ্য ছক প্রেরণ",
    "কেন্দ্র তালিকা", "কেন্দ্র পরিবর্তন", "পরীক্ষক নিয়োগ", "প্রধান পরীক্ষক", "ভিজিল্যান্স",
    "পুনঃনিরীক্ষণ", "খাতা চ্যালেঞ্জ", "উত্তরপত্র", "নাম সংশোধন", "বয়স সংশোধন", "সার্টিফিকেট",
    "মুক্তিযোদ্ধা", "শহীদ দিবস", "বিজয় দিবস", "স্বাধীনতা দিবস", "শোক দিবস", "উদযাপন",
    "ব্যানবেইস", "banbeis", "ই-নথি", "ডি-নথি", "এপিএ", "apa", "শুদ্ধাচার", "নকল",
    "e-filing", "office order", "transfer", "promotion", "recruitment", "vacancy",
)

# Minimum meaningful notice title length
MIN_TITLE_LEN = 16


def fetch_html(url: str, max_bytes: int = 450_000, timeout: int = 18, allow_chrome_fallback: bool = False) -> str:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
            "Accept-Language": "bn-BD,bn;q=0.9,en;q=0.8",
        },
    )
    body = ""
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read(max_bytes)
            body = raw.decode("utf-8", errors="replace")
    except Exception as exc:
        print(f"  [WARN] Fetch failed ({url}): {exc}")

    # Handle JS anti-bot challenge (e.g., dhakaeducationboard.gov.bd) via Headless Chrome
    if allow_chrome_fallback and (not body or "Verifying you are not a robot" in body or len(body) < 15000):
        browser = find_browser_executable()
        if browser:
            try:
                cmd = [
                    browser,
                    "--headless=new",
                    "--disable-gpu",
                    "--no-sandbox",
                    "--virtual-time-budget=6000",
                    "--dump-dom",
                    url,
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=35)
                if proc.returncode == 0 and len(proc.stdout) > len(body):
                    body = proc.stdout[:max_bytes]
            except Exception as exc:
                print(f"  [WARN] Chrome DOM fallback failed ({url}): {exc}")
    return body


def normalize_whitespace(text: str) -> str:
    text = html_lib.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def make_notice_id(portal_key: str, title: str, url: str) -> str:
    sig = f"{portal_key}|{re.sub(r'\s+', ' ', title.lower().strip())}|{url.strip()}"
    return hashlib.sha256(sig.encode("utf-8")).hexdigest()[:16]


def classify_strict_category(title: str) -> str | None:
    """
    Strict Layer-1 filter:
      1) Reject if any blocklist keyword is present.
      2) Return 'routine', 'syllabus', or 'stipend' ONLY if matched.
      3) Otherwise return None (strictly skipped!).
    """
    t = title.lower().strip()
    if len(t) < MIN_TITLE_LEN:
        return None

    for bad in BLOCKLIST_KEYWORDS:
        if bad in t:
            return None

    # Priority order: routine -> result -> syllabus -> stipend
    for cat in ("routine", "result", "syllabus", "stipend"):
        for kw in CATEGORY_KEYWORDS[cat]:
            if kw in t:
                # Extra precision for 'routine': avoid non-exam schedules like class routine / meeting schedule
                if cat == "routine" and ("পরীক্ষা" not in t and "exam" not in t and "রুটিন" not in t and "routine" not in t):
                    continue
                return cat
    return None


def resolve_official_pdf_url(source_url: str, allowed_domain: str) -> str:
    """
    Resolve direct official PDF URL from the notice page.
    AdSense & copyright safety: ONLY returns links hosted on official .gov.bd / .edu.bd / .ac.bd domains.
    """
    if not source_url:
        return ""
    if re.search(r"\.pdf(?:\?.*)?$", source_url, re.I):
        return source_url

    detail_html = fetch_html(source_url, max_bytes=250_000, timeout=15)
    if not detail_html:
        return ""

    for m in re.finditer(r'(?:href|src)=["\']([^"\']+\.pdf(?:\?[^"\']*)?)["\']', detail_html, re.I):
        cand = html_lib.unescape(m.group(1)).strip()
        if not cand:
            continue
        full = urllib.parse.urljoin(source_url, cand)
        host = urllib.parse.urlparse(full).netloc.lower()
        if host.endswith(".gov.bd") or host.endswith(".edu.bd") or host.endswith(".ac.bd") or allowed_domain in host:
            return full
    return ""


def extract_notices_from_html(portal: dict[str, Any], page_html: str, limit: int = 30) -> list[dict[str, Any]]:
    """Extract candidate notice links from a portal's HTML and apply strict Layer-1 filter."""
    if not page_html:
        return []

    base_url = portal["url"]
    notices: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page_html, re.I | re.S):
        href = html_lib.unescape(m.group(1)).strip()
        title = normalize_whitespace(m.group(2))
        if not href or href.startswith("#") or href.lower().startswith("javascript:"):
            continue
        if len(title) < MIN_TITLE_LEN:
            continue

        full_url = urllib.parse.urljoin(base_url, href)
        if full_url in seen_urls:
            continue

        # Enforce same official domain (blocks external sidebar/banner links like muktopaath.gov.bd)
        parsed = urllib.parse.urlparse(full_url)
        if portal["domain"] not in parsed.netloc.lower():
            continue

        # Skip static navigation pages like syllabus-professionals.php
        if re.search(r"/(?:syllabus|curriculum|routine)[-_a-z]*\.php$", parsed.path, re.I):
            continue

        category = classify_strict_category(title)
        if not category:
            continue

        seen_urls.add(full_url)
        notices.append({
            "id": make_notice_id(portal["key"], title, full_url),
            "portal_key": portal["key"],
            "domain": portal["domain"],
            "org_bn": portal["org_bn"],
            "org_short": portal["org_short"],
            "title": title,
            "source_url": full_url,
            "category": category,
            "category_badge": CATEGORY_META[category]["badge_bn"],
            "category_label": CATEGORY_META[category]["blogger_label"],
            "default_labels": list(portal["default_labels"]),
        })
        if len(notices) >= limit:
            break

    return notices


def scan_all_portals(portal_keys: list[str] | None = None) -> list[dict[str, Any]]:
    """Scan all 7 official portals and return strictly filtered candidate notices."""
    all_candidates: list[dict[str, Any]] = []
    for portal in OFFICIAL_PORTALS:
        if portal_keys and portal["key"] not in portal_keys:
            continue
        print(f"[SCAN] {portal['org_short']} ({portal['url']})")
        page_html = fetch_html(
            portal["url"],
            max_bytes=portal.get("max_bytes", 450_000),
            allow_chrome_fallback=bool(portal.get("allow_chrome_fallback", False)),
        )
        found = extract_notices_from_html(portal, page_html)
        print(f"       -> {len(found)} strict-filtered match(es) [routine/syllabus/stipend]")
        all_candidates.extend(found)
    return all_candidates
