#!/usr/bin/env python3
"""
AllBook.bd — Automated Bangladesh Govt Exam Notice & Date Checker
Checks official portals (bpsc.gov.bd, dpe.gov.bd, ntrca.gov.bd, erecruitment.bb.org.bd),
updates latest official notice + auto-enables live countdown if a future exam date is found,
and auto-clears expired exam countdowns.
"""

import html
import json
import re
import ssl
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BD_TZ = timezone(timedelta(hours=6))
DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "exams.json"

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
MONTHS_MAP = {
    "january": 1, "jan": 1, "জানুয়ারি": 1, "জানুয়ারি": 1,
    "february": 2, "feb": 2, "ফেব্রুয়ারি": 2, "ফেব্রুয়ারি": 2,
    "march": 3, "mar": 3, "মার্চ": 3,
    "april": 4, "apr": 4, "এপ্রিল": 4,
    "may": 5, "মে": 5,
    "june": 6, "jun": 6, "জুন": 6,
    "july": 7, "jul": 7, "জুলাই": 7,
    "august": 8, "aug": 8, "আগস্ট": 8,
    "september": 9, "sep": 9, "সেপ্টেম্বর": 9,
    "october": 10, "oct": 10, "অক্টোবর": 10,
    "november": 11, "nov": 11, "নভেম্বর": 11,
    "december": 12, "dec": 12, "ডিসেম্বর": 12,
}

EXAM_KEYWORDS = [
    "পরীক্ষা", "সময়সূচি", "সময়সূচি", "তারিখ", "প্রিলিমিনারি", "লিখিত",
    "exam", "preliminary", "written", "schedule", "admit", "bcs", "নিবন্ধন", "সহকারী শিক্ষক"
]


def fetch_html(url: str) -> str:
    ctx = ssl.create_default_context()
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AllBookExamBot/1.0",
            "Accept-Language": "bn-BD,bn;q=0.9,en;q=0.8",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        print(f"  [WARN] Could not fetch {url}: {e}")
        return ""


def parse_future_date(text: str, now_bd: datetime) -> str:
    """Extract a future exam date from Bengali or English notice text, returning ISO-8601 (+06:00) or ''."""
    norm = text.translate(BN_DIGITS)

    # Pattern 1: DD/MM/YYYY or DD-MM-YYYY or DD.MM.YYYY
    for m in re.finditer(r"\b(\d{1,2})[./-](\d{1,2})[./-](20\d{2})\b", norm):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            dt = datetime(y, mo, d, 10, 0, 0, tzinfo=BD_TZ)
            if dt > now_bd + timedelta(hours=2):
                return dt.isoformat()
        except ValueError:
            pass

    # Pattern 2: DD Month YYYY (English or Bengali)
    month_pat = "|".join(re.escape(k) for k in MONTHS_MAP.keys())
    for m in re.finditer(rf"\b(\d{{1,2}})\s+({month_pat})[,\s]+(20\d{{2}})\b", norm, flags=re.I):
        d, mo_str, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        mo = MONTHS_MAP.get(mo_str)
        if mo:
            try:
                dt = datetime(y, mo, d, 10, 0, 0, tzinfo=BD_TZ)
                if dt > now_bd + timedelta(hours=2):
                    return dt.isoformat()
            except ValueError:
                pass

    return ""


def find_latest_exam_notice(page_html: str, base_url: str):
    """Scan anchor tags on the portal page for the most relevant recent exam notice."""
    if not page_html:
        return "", ""
    links = re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page_html, flags=re.S | re.I)
    for href, raw_txt in links:
        txt = re.sub(r"<[^>]+>", " ", raw_txt)
        txt = re.sub(r"\s+", " ", html.unescape(txt)).strip()
        if len(txt) < 15 or len(txt) > 220:
            continue
        low = txt.lower()
        if any(k in low for k in EXAM_KEYWORDS):
            full_url = urllib.parse.urljoin(base_url, href)
            if full_url.startswith("http"):
                return txt, full_url
    return "", ""


def main():
    now_bd = datetime.now(BD_TZ)
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))

    for exam in data.get("exams", []):
        # 1. Auto-clear expired countdowns
        if exam.get("targetISO"):
            try:
                target_dt = datetime.fromisoformat(exam["targetISO"])
                if target_dt <= now_bd:
                    print(f"[EXPIRED] Clearing past countdown for {exam['id']} ({exam['targetISO']})")
                    exam["targetISO"] = ""
            except ValueError:
                exam["targetISO"] = ""

        # 2. Check official government portal
        src_url = exam.get("sourceUrl", "")
        print(f"[CHECK] {exam['id']} -> {src_url}")
        page_html = fetch_html(src_url)
        notice_title, notice_url = find_latest_exam_notice(page_html, src_url)
        if notice_title:
            exam["latestNoticeTitle"] = notice_title
            exam["latestNoticeUrl"] = notice_url
            print(f"  Latest notice: {notice_title[:80]}")

            # Only auto-set targetISO if a future date is explicitly present in an exam notice
            detected_iso = parse_future_date(notice_title, now_bd)
            if detected_iso and not exam.get("targetISO"):
                exam["targetISO"] = detected_iso
                print(f"  [AUTO-DATE] Set live countdown -> {detected_iso}")

    data["lastChecked"] = now_bd.isoformat(timespec="seconds")
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] Updated {DATA_FILE} at {data['lastChecked']}")


if __name__ == "__main__":
    main()
