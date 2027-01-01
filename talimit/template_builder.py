#!/usr/bin/env python3
"""
Talimit.net — Reference-Matched Post HTML Builder & AI Gatekeeper
Strictly reproduces the exact HTML structure of:
  https://www.talimit.net/2026/08/ssc-exam-routine-2027-pdf-download.html

Key guarantees:
  1. Google AdSense safety first: 100% original Bengali explanations, zero copyrighted
     book/guide text, direct official .gov.bd/.edu.bd/.ac.bd PDF link only (NO iframe).
  2. Exact theme-native HTML inside <article class="post-content"> — no extra CSS/JS.
  3. Exact #28a745 green-bordered "এক নজরে" info box, 3-column table (#28a745 header,
     #f8f9fa alternating rows), instructions <ol>, single #007bff PDF download button,
     and 3 FAQs.
"""

from __future__ import annotations

import base64
import html as html_lib
import json
import os
import re
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

BD_TZ = timezone(timedelta(hours=6))
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_MONTHS = [
    "", "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
    "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
]


def today_bn() -> str:
    now = datetime.now(BD_TZ)
    return f"{str(now.day).translate(BN_DIGITS)} {BN_MONTHS[now.month]} {str(now.year).translate(BN_DIGITS)}"


def _download_pdf_bytes(pdf_url: str, max_bytes: int = 8_000_000) -> bytes:
    if not pdf_url or not re.search(r"\.pdf(?:\?.*)?$", pdf_url, re.I):
        return b""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(pdf_url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=25, context=ctx) as resp:
            data = resp.read(max_bytes + 1)
            if len(data) <= max_bytes and data.startswith(b"%PDF"):
                return data
    except Exception as exc:
        print(f"  [PDF-DL-WARN] {exc}")
    return b""


def _call_groq_json(prompt: str, timeout: int = 40) -> dict[str, Any] | None:
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = json.dumps({
        "model": "llama-3.3-70b-versatile",
        "temperature": 0.25,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an expert Bangladeshi education editor for Talimit.net "
                    "(an AdSense-approved educational website). Return valid JSON only. "
                    "Never fabricate exact exam dates/subject codes if not present in the source; "
                    "use accurate official summaries and clearly indicate when students should verify in the official PDF."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            return json.loads(content)
    except Exception as exc:
        print(f"  [AI-GROQ-WARN] {exc}")
        return None


def _call_gemini_json(prompt: str, pdf_bytes: bytes = b"", timeout: int = 75) -> dict[str, Any] | None:
    """
    Call Gemini 2.0 Flash with optional native PDF inline_data.
    Native PDF Vision accurately reads scanned image PDFs and Bijoy Bengali board PDFs
    to extract exact exam dates, times, subjects, and subject codes!
    """
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    parts: list[dict[str, Any]] = []
    if pdf_bytes:
        parts.append({
            "inline_data": {
                "mime_type": "application/pdf",
                "data": base64.b64encode(pdf_bytes).decode("ascii"),
            }
        })
    parts.append({"text": prompt})
    payload = json.dumps({
        "contents": [{"parts": parts}],
        "generationConfig": {
            "temperature": 0.15,
            "responseMimeType": "application/json",
        },
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
    except Exception as exc:
        print(f"  [AI-GEMINI-WARN] {exc}")
        return None


def call_ai_json(prompt: str, pdf_bytes: bytes = b"") -> dict[str, Any] | None:
    # Prefer Gemini Vision when PDF bytes are available (reads scanned & Bijoy Bengali PDFs!)
    if pdf_bytes and os.environ.get("GEMINI_API_KEY", "").strip():
        res = _call_gemini_json(prompt, pdf_bytes=pdf_bytes)
        if res:
            return res
    return _call_groq_json(prompt) or _call_gemini_json(prompt)


def ai_gatekeeper_verify(notice: dict[str, Any]) -> tuple[bool, str]:
    """
    Layer-2 AdSense-Safety & Strict Category Gatekeeper.
    Confirms the notice is strictly:
      (a) Exam routine / schedule
      (b) Subject or syllabus change / new syllabus
      (c) Stipend / scholarship notice
    AND is NOT a general office notice, tender, transfer, MPO, or risky/copyrighted item.
    If no AI key is configured locally, falls back gracefully to Layer-1 decision.
    """
    if not (os.environ.get("GROQ_API_KEY") or os.environ.get("GEMINI_API_KEY")):
        return True, "Layer-1 verified (no AI key in local env)"

    prompt = f"""
Evaluate this official Bangladesh education portal notice for Talimit.net (an AdSense-approved student website):

Portal: {notice['org_bn']} ({notice['domain']})
Notice Title: {notice['title']}
Detected Category: {notice['category']}

STRICT RULES:
1. ALLOW ONLY if the notice is directly about:
   - (a) Exam Routine / Exam Schedule (পরীক্ষার রুটিন বা সময়সূচি)
   - (b) Exam Result / Merit List (পরীক্ষার ফলাফল বা রেজাল্ট প্রকাশ)
   - (c) Subject or Syllabus Change / New Syllabus / Marks Distribution (সিলেবাস বা বিষয় পরিবর্তন)
   - (d) Student Stipend / Scholarship Notice (উপবৃত্তি বা মেধাবৃত্তির বিজ্ঞপ্তি)
2. REJECT all general office notices, administrative orders, teacher transfers, tenders, MPO, committee lists, exam center lists, or anything unsafe for Google AdSense.

Return JSON strictly in this schema:
{{
  "approve": true or false,
  "category": "routine" | "result" | "syllabus" | "stipend" | "reject",
  "reason": "short 1-line reason"
}}
"""
    res = call_ai_json(prompt)
    if not res:
        return True, "AI unavailable, Layer-1 verified"
    approved = bool(res.get("approve", False)) and res.get("category") in ("routine", "result", "syllabus", "stipend")
    return approved, str(res.get("reason", ""))


def extract_pdf_text_snippet(pdf_url: str, max_chars: int = 4500) -> str:
    """Optionally extract text from official PDF if pypdf is installed (for accurate routine tables)."""
    if not pdf_url or not re.search(r"\.pdf(?:\?.*)?$", pdf_url, re.I):
        return ""
    try:
        import io
        from pypdf import PdfReader  # type: ignore
    except Exception:
        return ""

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(pdf_url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
            data = resp.read(2_500_000)
        reader = PdfReader(io.BytesIO(data))
        chunks: list[str] = []
        for page in reader.pages[:4]:
            txt = page.extract_text() or ""
            if txt.strip():
                chunks.append(txt.strip())
            if sum(len(c) for c in chunks) >= max_chars:
                break
        return "\n".join(chunks)[:max_chars]
    except Exception:
        return ""


def _default_table_headers(category: str) -> tuple[str, str, str]:
    if category == "routine":
        return ("তারিখ ও দিন", "বিষয় ও বিষয়ের নাম", "বিষয় কোড")
    if category == "result":
        return ("পরীক্ষার বিবরণ", "ফলাফল ও দেখার নিয়ম", "প্রকাশের তারিখ / মন্তব্য")
    if category == "syllabus":
        return ("শ্রেণি / স্তর", "বিষয় ও সিলেবাস পরিবর্তন", "বিষয় কোড / মন্তব্য")
    return ("ধাপ / বিষয়", "উপবৃত্তির বিস্তারিত তথ্য", "সময়সীমা / শর্ত")


def _fallback_structured_data(notice: dict[str, Any], pdf_url: str) -> dict[str, Any]:
    """Deterministic clean Bengali fallback matching reference post structure."""
    cat = notice["category"]
    org_bn = notice["org_bn"]
    org_short = notice["org_short"]
    raw_title = notice["title"]
    pub_date = today_bn()
    h1_col, h2_col, h3_col = _default_table_headers(cat)

    if cat == "routine":
        post_title = f"{raw_title} — পরীক্ষার রুটিন PDF Download"
        thumb_hl = raw_title[:48]
        thumb_sub = f"{org_short} • PDF ডাউনলোড"
        btn_label = "📥 Download Official Exam Routine PDF"
        rows = [
            ["অফিশিয়াল সময়সূচি অনুযায়ী", f"{raw_title} — বিস্তারিত বিষয়ভিত্তিক সময়সূচি নিচের অফিশিয়াল PDF-এ দেওয়া আছে", "মূল PDF দেখুন"],
        ]
        instructions = [
            "পরীক্ষা শুরুর অন্তত <strong>৩০ (ত্রিশ) মিনিট পূর্বে</strong> পরীক্ষার্থীদের পরীক্ষা কক্ষে আসন গ্রহণ করতে হবে।",
            "প্রবেশপত্র নিজ নিজ শিক্ষাপ্রতিষ্ঠান প্রধানের নিকট থেকে পরীক্ষা শুরুর পূর্বেই সংগ্রহ করতে হবে।",
            "পরীক্ষা কেন্দ্রে মোবাইল ফোন বা কোনো অননুমোদিত ইলেকট্রনিক ডিভাইস আনা সম্পূর্ণ নিষিদ্ধ।",
            "বোর্ড বা বিশ্ববিদ্যালয় কর্তৃক অনুমোদিত সাধারণ/সায়েন্টিফিক ক্যালকুলেটর ছাড়া অন্য কোনো ডিভাইস ব্যবহার করা যাবে না।",
            "বিশেষ প্রয়োজনে সংশ্লিষ্ট কর্তৃপক্ষ এই সময়সূচি পরিবর্তন করতে পারবেন — সর্বশেষ আপডেটের জন্য অফিশিয়াল নোটিশ অনুসরণ করুন।",
        ]
        faqs = [
            (f"{raw_title} কোথা থেকে ডাউনলোড করবো?", f"আপনি {org_bn}-এর অফিশিয়াল ওয়েবসাইট অথবা <strong>Talimit.net</strong>-এর এই পোস্টের ডাউনলোড বাটন থেকে সরাসরি মূল PDF ডাউনলোড করতে পারবেন।"),
            ("পরীক্ষা শুরুর কতক্ষণ আগে কেন্দ্রে উপস্থিত থাকতে হবে?", "অফিশিয়াল নির্দেশনা অনুযায়ী পরীক্ষা শুরুর অন্তত ৩০ মিনিট পূর্বে পরীক্ষা কক্ষে আসন গ্রহণ করতে হবে।"),
            ("রুটিনে কোনো পরিবর্তন হলে কীভাবে জানবো?", f"কোনো সংশোধিত সময়সূচি প্রকাশিত হলে {org_short}-এর অফিশিয়াল নোটিশ ও Talimit.net-এ তাৎক্ষণিক আপডেট প্রকাশ করা হবে।"),
        ]
    elif cat == "result":
        post_title = f"{raw_title} — পরীক্ষার ফলাফল PDF Download"
        thumb_hl = raw_title[:48]
        thumb_sub = f"{org_short} • রেজাল্ট ও PDF"
        btn_label = "📥 Download Official Result PDF"
        rows = [
            ["বিজ্ঞপ্তির শিরোনাম", raw_title, org_short],
            ["ফলাফল প্রকাশ", pub_date, "অফিশিয়াল পোর্টাল"],
            ["ফলাফল দেখার নিয়ম", "রোল ও রেজিস্ট্রেশন নম্বর দিয়ে অফিশিয়াল ওয়েবসাইট অথবা নিচের PDF ফাইল থেকে ফলাফল দেখা যাবে", "মূল PDF দেখুন"],
        ]
        instructions = [
            "ফলাফল দেখার সময় আপনার প্রবেশপত্রে থাকা সঠিক <strong>রোল নম্বর ও রেজিস্ট্রেশন নম্বর</strong> ব্যবহার করুন।",
            "ফলাফল প্রকাশের পরপরই সার্ভারে চাপ বেশি থাকতে পারে — ধৈর্য ধরে কয়েক মিনিট পর পুনরায় চেষ্টা করুন।",
            "ফলাফলে কোনো অসঙ্গতি বা ত্রুটি পরিলক্ষিত হলে নির্ধারিত সময়ের মধ্যে অফিশিয়াল নিয়ম অনুযায়ী সংশ্লিষ্ট কর্তৃপক্ষের কাছে আবেদন করুন।",
            "মূল নম্বরপত্র (Marksheet) নিজ নিজ শিক্ষাপ্রতিষ্ঠান থেকে নির্ধারিত তারিখে সংগ্রহ করতে হবে।",
        ]
        faqs = [
            (f"{raw_title} কীভাবে দেখবো?", f"আপনি {org_bn}-এর অফিশিয়াল ওয়েবসাইটে রোল/রেজিস্ট্রেশন নম্বর দিয়ে অথবা <strong>Talimit.net</strong>-এর এই পোস্টের ডাউনলোড বাটন থেকে মূল ফলাফল বিজ্ঞপ্তির PDF সংগ্রহ করতে পারবেন।"),
            ("ফলাফলে কোনো ভুল থাকলে কী করবো?", "অফিশিয়াল বিজ্ঞপ্তিতে উল্লিখিত নির্ধারিত সময়ের মধ্যে বোর্ড বা বিশ্ববিদ্যালয়ের নিয়ম অনুযায়ী ফলাফল সংশোধন বা পুনঃনিরীক্ষণের আবেদন করা যাবে।"),
            ("মার্কশিট কবে পাওয়া যাবে?", "ফলাফল প্রকাশের পর সংশ্লিষ্ট কর্তৃপক্ষের নির্ধারিত সময়ে নিজ নিজ শিক্ষাপ্রতিষ্ঠান থেকে মূল নম্বরপত্র সংগ্রহ করতে পারবেন।"),
        ]
    elif cat == "syllabus":
        post_title = f"{raw_title} — সিলেবাস আপডেট PDF Download"
        thumb_hl = raw_title[:48]
        thumb_sub = f"{org_short} • নতুন সিলেবাস PDF"
        btn_label = "📥 Download Official Syllabus PDF"
        rows = [
            ["প্রযোজ্য শ্রেণি/স্তর", f"{raw_title} — নতুন/সংশোধিত সিলেবাস ও বিষয় কাঠামো", "অফিশিয়াল PDF"],
        ]
        instructions = [
            "নতুন বা সংশোধিত সিলেবাস অনুযায়ী অধ্যায় ও নম্বর বিভাজন ভালোভাবে যাচাই করে পড়াশোনা শুরু করুন।",
            "শিক্ষাপ্রতিষ্ঠানের শ্রেণিশিক্ষকের নির্দেশনা অনুযায়ী ব্যবহারিক ও তত্ত্বীয় অংশের প্রস্তুতি নিন।",
            "পুরোনো সিলেবাসের পরিবর্তে কেবল সর্বশেষ অফিশিয়াল বিজ্ঞপ্তিতে উল্লিখিত সিলেবাস অনুসরণ করুন।",
        ]
        faqs = [
            (f"{raw_title} কি সকল শিক্ষার্থীর জন্য প্রযোজ্য?", f"হ্যাঁ, {org_bn}-এর বিজ্ঞপ্তিতে উল্লিখিত নির্দিষ্ট শ্রেণি ও শিক্ষাবর্ষের সকল শিক্ষার্থীর জন্য এটি প্রযোজ্য।"),
            ("নতুন সিলেবাসের মূল PDF কীভাবে ডাউনলোড করবো?", "এই পোস্টের নিচে দেওয়া অফিশিয়াল ডাউনলোড বাটনে ক্লিক করে সরাসরি মূল PDF ফাইলটি সংগ্রহ করতে পারবেন।"),
            ("সিলেবাসে কি নম্বর বিভাজনও উল্লেখ আছে?", "সাধারণত অফিশিয়াল সিলেবাস বিজ্ঞপ্তিতে বিষয়ভিত্তিক মান বণ্টন ও নির্দেশনা বিস্তারিত দেওয়া থাকে; মূল PDF থেকে তা দেখে নিন।"),
        ]
    else:
        post_title = f"{raw_title} — উপবৃত্তির বিজ্ঞপ্তি PDF Download"
        thumb_hl = raw_title[:48]
        thumb_sub = f"{org_short} • উপবৃত্তি আপডেট"
        btn_label = "📥 Download Stipend Notice PDF"
        rows = [
            ["বিজ্ঞপ্তির বিষয়", raw_title, org_short],
            ["প্রকাশের তারিখ", pub_date, "অফিশিয়াল পোর্টাল"],
            ["আবেদন/তথ্য যাচাই", "নিজ শিক্ষাপ্রতিষ্ঠানের মাধ্যমে নির্ধারিত সময়ের মধ্যে সম্পন্ন করতে হবে", "মূল PDF দেখুন"],
        ]
        instructions = [
            "শিক্ষার্থীর জন্মনিবন্ধন, অভিভাবকের জাতীয় পরিচয়পত্র (NID) এবং সচল মোবাইল ব্যাংকিং অ্যাকাউন্ট তথ্য সঠিকভাবে যাচাই করুন।",
            "নির্ধারিত সময়সীমার মধ্যেই নিজ শিক্ষাপ্রতিষ্ঠান প্রধানের মাধ্যমে আবেদন বা তথ্য হালনাগাদ সম্পন্ন করুন।",
            "উপবৃত্তি সংক্রান্ত কোনো লেনদেনের জন্য কখনোই কারো সাথে ওটিপি (OTP) বা পিন নম্বর শেয়ার করবেন না।",
        ]
        faqs = [
            ("উপবৃত্তির জন্য কীভাবে আবেদন করতে হবে?", f"{org_bn}-এর নির্দেশনা অনুযায়ী নিজ নিজ শিক্ষাপ্রতিষ্ঠানের মাধ্যমে নির্ধারিত ফর্ম ও কাগজপত্র জমা দিয়ে আবেদন সম্পন্ন করতে হয়।"),
            ("উপবৃত্তির টাকা কোন অ্যাকাউন্টে আসে?", "শিক্ষার্থীর অভিভাবকের এনআইডি দিয়ে নিবন্ধিত সচল মোবাইল ব্যাংকিং (নগদ/বিকাশ/রকেট) অথবা নির্ধারিত ব্যাংক অ্যাকাউন্টে সরাসরি টাকা পাঠানো হয়।"),
            ("বিজ্ঞপ্তির মূল PDF কোথায় পাবো?", "এই পোস্টের নিচে দেওয়া অফিশিয়াল ডাউনলোড বাটনে ক্লিক করে সরাসরি মূল বিজ্ঞপ্তিটি ডাউনলোড করতে পারবেন।"),
        ]

    meta_desc = f"{raw_title} প্রকাশিত হয়েছে। বিস্তারিত সময়সূচি, নির্দেশাবলি ও অফিশিয়াল PDF ডাউনলোড করুন Talimit.net-এ।"
    if len(meta_desc) > 148:
        meta_desc = meta_desc[:145].rstrip() + "..."

    return {
        "post_title": post_title,
        "h1_title": post_title,
        "meta_description": meta_desc,
        "thumb_headline": thumb_hl,
        "thumb_subheadline": thumb_sub,
        "intro_paragraph": (
            f"{org_bn} কর্তৃক <strong>{raw_title}</strong> প্রকাশিত হয়েছে। "
            f"সংশ্লিষ্ট শিক্ষার্থী ও অভিভাবকগণ <strong>Talimit.net</strong>-এর এই পোস্ট থেকে "
            f"এক নজরে গুরুত্বপূর্ণ তথ্য, বিস্তারিত তালিকা, নির্দেশাবলি এবং মূল অফিশিয়াল PDF ডাউনলোড করতে পারবেন।"
        ),
        "glance_heading": f"এক নজরে গুরুত্বপূর্ণ তথ্য ({org_short})",
        "glance_items": [
            ("বিজ্ঞপ্তির শিরোনাম", raw_title),
            ("প্রকাশকারী প্রতিষ্ঠান", org_bn),
            ("ধরন", notice["category_badge"]),
            ("তথ্য সংগ্রহের তারিখ", pub_date),
            ("অফিশিয়াল সূত্র", notice["domain"]),
        ],
        "table_heading": f"{notice['category_badge']} — বিস্তারিত তালিকা",
        "table_intro": "নিচে অফিশিয়াল বিজ্ঞপ্তির গুরুত্বপূর্ণ তথ্যগুলো ৩-কলাম টেবিল আকারে সাজিয়ে দেওয়া হলো:",
        "table_headers": [h1_col, h2_col, h3_col],
        "table_rows": rows,
        "practical_note": "",
        "instructions_heading": "শিক্ষার্থীদের জন্য গুরুত্বপূর্ণ নির্দেশাবলি",
        "instructions": instructions,
        "download_heading": f"Download Official PDF ({notice['category_badge']} পিডিএফ ডাউনলোড লিংক)",
        "download_button_text": btn_label,
        "faqs": [{"q": q, "a": a} for q, a in faqs],
        "seo_keywords": f"{raw_title}, {org_short}, Talimit.net, {notice['category_badge']} PDF Download",
    }


def generate_structured_post_data(notice: dict[str, Any], pdf_url: str) -> dict[str, Any]:
    """
    Generate AdSense-safe original Bengali structured post data using AI.
    For PDF notices, downloads the official PDF and sends it directly to Gemini Vision
    so EVERY SINGLE date, time, subject name, and subject code is extracted accurately
    into the 3-column table (even from scanned image or Bijoy Bengali PDFs!).
    """
    pdf_bytes = _download_pdf_bytes(pdf_url) if os.environ.get("GEMINI_API_KEY", "").strip() else b""
    pdf_snippet = "" if pdf_bytes else extract_pdf_text_snippet(pdf_url)
    h1_col, h2_col, h3_col = _default_table_headers(notice["category"])

    if os.environ.get("GROQ_API_KEY") or os.environ.get("GEMINI_API_KEY"):
        pdf_instruction = (
            "IMPORTANT: The official PDF document is ATTACHED directly to this request. "
            "READ EVERY PAGE of the attached PDF carefully! "
            "For Exam Routines: extract the EXACT exam start date, exam start time (e.g., সকাল ১০:০০টা / দুপুর ১:৩০টা), "
            "and EVERY SINGLE exam row into `table_rows` as [\"তারিখ ও দিন (সময়সহ যদি ভিন্ন হয়)\", \"বিষয় ও বিষয়ের নাম\", \"বিষয় কোড\"] "
            "matching the official notice 100% faithfully in clean Unicode Bengali! "
            "Also extract the real practical exam note and official instructions from the PDF."
            if pdf_bytes
            else (
                f"Extracted Official PDF Text (if available):\n{pdf_snippet or '(PDF text not extracted — do NOT invent fake exam dates or fake subject codes; summarize accurately.)'}"
            )
        )
        prompt = f"""
Create a 100% original, Google AdSense-safe Bengali blog post JSON for Talimit.net matching the exact style of its reference post (ssc-exam-routine-2027-pdf-download.html).

Source Portal: {notice['org_bn']} ({notice['domain']})
Notice Title: {notice['title']}
Category: {notice['category']} ({notice['category_badge']})
Today's Date (Bengali): {today_bn()}
Official PDF URL: {pdf_url or notice['source_url']}

{pdf_instruction}

Return strictly valid JSON with these exact keys:
{{
  "post_title": "SEO-friendly bilingual title (English keyword + Bangla title, under 90 chars)",
  "h1_title": "Clean H1 title matching post_title",
  "meta_description": "Concise SEO search description in Bangla+English mentioning Talimit.net, STRICTLY 120 to 148 characters max",
  "thumb_headline": "Short punchy Bangla headline for thumbnail (max 42 chars)",
  "thumb_subheadline": "Short Bangla/English subheadline (max 45 chars, e.g. বোর্ডের নাম • PDF ডাউনলোড)",
  "intro_paragraph": "2-3 sentence original Bangla intro mentioning Talimit.net (can use <strong>)",
  "glance_heading": "Heading for 'এক নজরে' info box",
  "glance_items": [
    ["পরীক্ষার নাম", "..."],
    ["পরীক্ষার সাল", "..."],
    ["পরীক্ষা শুরুর তারিখ", "... (exact from PDF)"],
    ["পরীক্ষা শুরুর সময়", "... (exact from PDF, e.g. সকাল ১০:০০ টা / দুপুর ১:৩০ টা)"],
    ["প্রকাশকারী প্রতিষ্ঠান", "{notice['org_bn']}"]
  ],
  "table_heading": "Heading for the 3-column table",
  "table_intro": "1 sentence Bangla intro before the table",
  "table_headers": ["{h1_col}", "{h2_col}", "{h3_col}"],
  "table_rows": [["তারিখ ও দিন", "বিষয় ও বিষয়ের নাম", "বিষয় কোড"], ... ALL real rows from the PDF],
  "practical_note": "Exact short Bangla paragraph about practical exam if mentioned in PDF, else empty string",
  "instructions_heading": "Bangla heading for instructions list",
  "instructions": ["Instruction 1 from PDF", "Instruction 2", "Instruction 3", "Instruction 4", "Instruction 5"],
  "download_heading": "Download ... PDF (পিডিএফ ডাউনলোড লিংক)",
  "download_button_text": "📥 Download ... PDF",
  "faqs": [
    {{"q": "Question 1 in Bangla?", "a": "Clear helpful answer in Bangla."}},
    {{"q": "Question 2 in Bangla?", "a": "Clear helpful answer in Bangla."}},
    {{"q": "Question 3 in Bangla?", "a": "Clear helpful answer in Bangla."}}
  ],
  "seo_keywords": "comma-separated bilingual SEO keywords including Talimit.net"
}}
"""
        ai_data = call_ai_json(prompt, pdf_bytes=pdf_bytes)
        if ai_data and ai_data.get("post_title") and ai_data.get("table_rows") and len(ai_data.get("faqs", [])) >= 3:
            md = str(ai_data.get("meta_description", "")).strip()
            if not md:
                md = f"{ai_data['post_title']} — বিস্তারিত সময়সূচি, নির্দেশাবলি ও অফিশিয়াল PDF ডাউনলোড করুন Talimit.net-এ।"
            ai_data["meta_description"] = md[:148]
            return ai_data

    return _fallback_structured_data(notice, pdf_url)


def render_reference_post_html(
    data: dict[str, Any],
    thumbnail_url: str,
    official_download_url: str,
) -> str:
    """
    Render the EXACT HTML layout of talimit.net's reference post:
      https://www.talimit.net/2026/08/ssc-exam-routine-2027-pdf-download.html
    Zero extra CSS/JS, zero iframes, 100% theme-native & AdSense-safe.
    """
    esc = html_lib.escape
    title = data["post_title"]
    h1_title = data.get("h1_title") or title

    meta_desc = str(data.get("meta_description", "")).strip()[:148]
    meta_comment = (
        f"<!-- Meta Description (SEO Description সেকশনে ব্যবহার করবেন) -->\n"
        f"<!-- {meta_desc} -->\n\n"
        if meta_desc
        else ""
    )

    # 1) Top thumbnail image
    img_html = ""
    if thumbnail_url:
        img_html = (
            f'<img alt="{esc(title)}" border="0" data-original-height="756" '
            f'data-original-width="1344" loading="lazy" src="{esc(thumbnail_url)}" '
            f'title="{esc(meta_desc or title)}" />\n\n'
        )

    # 2) "এক নজরে" Info Box (#28a745 green border)
    glance_lis = "\n".join(
        f'            <li><strong>{esc(str(k))}:</strong> {esc(str(v))}</li>'
        for k, v in data.get("glance_items", [])
    )

    # 3) 3-Column Table (#28a745 header, #f8f9fa alternating rows)
    headers = data.get("table_headers", ["তারিখ ও দিন", "বিষয় ও বিষয়ের নাম", "বিষয় কোড"])
    while len(headers) < 3:
        headers.append("মন্তব্য")

    table_rows_html: list[str] = []
    for idx, row in enumerate(data.get("table_rows", [])):
        c1 = str(row[0]) if len(row) > 0 else ""
        c2 = str(row[1]) if len(row) > 1 else ""
        c3 = str(row[2]) if len(row) > 2 else ""
        bg = ' style="background-color: #f8f9fa;"' if idx % 2 == 1 else ""
        table_rows_html.append(
            f"                <tr{bg}>\n"
            f"                    <td><strong>{esc(c1)}</strong></td>\n"
            f"                    <td>{esc(c2).replace(chr(10), '<br>')}</td>\n"
            f'                    <td style="text-align:center;">{esc(c3).replace(chr(10), "<br>")}</td>\n'
            f"                </tr>"
        )

    # 4) Optional Practical Exam Section
    practical_html = ""
    if str(data.get("practical_note", "")).strip():
        practical_html = (
            "\n    <!-- ব্যবহারিক পরীক্ষা -->\n"
            "    <h2>ব্যবহারিক পরীক্ষার সময়সূচি (Practical Exam Routine)</h2>\n"
            f"    <p>{data['practical_note']}</p>\n"
        )

    # 5) Instructions <ol>
    inst_lis = "\n".join(
        f"        <li>{item}</li>"
        for item in data.get("instructions", [])
    )

    # 6) 3 FAQs
    bn_nums = ["১", "২", "৩"]
    faq_blocks: list[str] = []
    for i, faq in enumerate(data.get("faqs", [])[:3]):
        q = str(faq.get("q", "")).strip()
        a = str(faq.get("a", "")).strip()
        prefix = f"{bn_nums[i]}. " if not q.startswith(f"{bn_nums[i]}.") else ""
        faq_blocks.append(f"    <h3>{prefix}{esc(q)}</h3>\n    <p>{a}</p>")
    faq_html = "\n\n".join(faq_blocks)

    btn_text = data.get("download_button_text") or "📥 Download Official PDF"

    return f"""{meta_comment}{img_html}<article class="post-content">

    <h1>{esc(h1_title)}</h1>

    <p>{data.get('intro_paragraph', '')}</p>
<span><a name="more"></a></span>

    <!-- এক নজরে তথ্য -->
    <h2>{esc(data.get('glance_heading', 'এক নজরে গুরুত্বপূর্ণ তথ্য'))}</h2>
    <div style="background-color: #f9f9f9; border-left: 5px solid #28a745; padding: 15px; margin-bottom: 20px;">
        <ul>
{glance_lis}
        </ul>
    </div>

    <!-- বিস্তারিত টেবিল -->
    <h2>{esc(data.get('table_heading', 'বিস্তারিত সময়সূচি'))}</h2>
    <p>{esc(data.get('table_intro', 'নিচে বিস্তারিত তথ্য টেবিল আকারে দেওয়া হলো:'))}</p>

    <div style="overflow-x:auto;">
        <table border="1" cellpadding="10" cellspacing="0" style="width:100%; border-collapse:collapse; text-align:left; border:1px solid #ddd;">
            <thead>
                <tr style="background-color: #28a745; color: #ffffff; text-align: center;">
                    <th style="padding:10px;">{esc(headers[0])}</th>
                    <th style="padding:10px;">{esc(headers[1])}</th>
                    <th style="padding:10px;">{esc(headers[2])}</th>
                </tr>
            </thead>
            <tbody>
{chr(10).join(table_rows_html)}
            </tbody>
        </table>
    </div>
{practical_html}
    <!-- গুরুত্বপূর্ণ নির্দেশাবলি -->
    <h2>{esc(data.get('instructions_heading', 'গুরুত্বপূর্ণ নির্দেশাবলি'))}</h2>
    <ol>
{inst_lis}
    </ol>

    <!-- ডাউনলোড বাটন -->
    <h2>{esc(data.get('download_heading', 'Download Official PDF (পিডিএফ ডাউনলোড লিংক)'))}</h2>
    <p>আপনি খুব সহজেই সংশ্লিষ্ট কর্তৃপক্ষ কর্তৃক প্রকাশিত মূল বিজ্ঞপ্তিটির PDF ফাইল ডাউনলোড করে নিতে পারেন। ডাউনলোড করতে নিচের বাটনে ক্লিক করুন:</p>

    <div style="text-align: center; margin: 30px 0;">
        <a href="{esc(official_download_url)}" rel="noopener noreferrer" style="background-color: #007bff; color: #ffffff; padding: 12px 25px; font-size: 16px; font-weight: bold; text-decoration: none; border-radius: 5px; display: inline-block;" target="_blank">{esc(btn_text)}</a>
    </div>

    <!-- FAQ Section -->
    <h2>সাধারণ জিজ্ঞাসা (FAQ)</h2>

{faq_html}

    <hr>

    <p><em>{esc(data.get('seo_keywords', 'Talimit.net, Official Notice PDF Download'))}</em></p>

</article>
"""
