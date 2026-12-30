#!/usr/bin/env python3
"""
AllBook.bd — Automated Daily AdSense-Safe Post Publisher
- Generates branded Royal Blue 1344x756 WebP thumbnail (Pillow, 100% free)
- Generates 100% original, SEO-optimized Bengali article via Gemini API (free tier)
- Inserts SEO <img> + <span><!--more--></span> after intro paragraph
- Publishes directly to AllBook.bd via Blogger API v3 (OAuth Refresh Token)
- Optionally auto-shares published post to WhatsApp Group (Green-API) & Telegram Channel

Usage:
  python scripts/auto_post_bot.py --step thumb
  python scripts/auto_post_bot.py --step publish [--draft]
"""

import argparse
import json
import os
import re
import sys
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
QUEUE_FILE = ROOT / "data" / "topics_queue.json"
THUMBS_DIR = ROOT / "thumbs"
PENDING_FILE = ROOT / "data" / ".pending_topic.json"

BLOG_ID = os.environ.get("BLOGGER_BLOG_ID", "2310551399154438372")
GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "iqranbd6322/allbook-exams")
RAW_BASE = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main"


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


def find_font(size: int, bold: bool = True):
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def generate_thumbnail(topic: dict) -> Path:
    """Create a crisp 1344x756 Royal Blue branded WebP thumbnail."""
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = THUMBS_DIR / f"{topic['slug']}.webp"

    W, H = 1344, 756
    img = Image.new("RGB", (W, H), (30, 58, 138))
    draw = ImageDraw.Draw(img)

    # Smooth horizontal Royal Blue gradient (#1e3a8a -> #2563eb -> #0ea5e9)
    for x in range(W):
        ratio = x / W
        r = int(26 + (37 - 26) * ratio)
        g = int(54 + (115 - 54) * ratio)
        b = int(138 + (238 - 138) * ratio)
        draw.line([(x, 0), (x, H)], fill=(r, g, b))

    # Subtle decorative circles on the right
    draw.ellipse([880, -100, 1420, 440], outline=(96, 165, 250), width=4)
    draw.ellipse([960, 140, 1440, 620], outline=(59, 130, 246), width=3)
    draw.rounded_rectangle([940, 190, 1250, 560], radius=28, fill=(255, 255, 255), outline=(191, 219, 254), width=4)

    # Stylized study checklist lines inside right card
    for i, cy in enumerate([255, 330, 405, 480]):
        draw.ellipse([975, cy - 16, 1007, cy + 16], fill=(34, 197, 94) if i < 3 else (226, 232, 240))
        draw.rounded_rectangle([1025, cy - 9, 1210 - (i % 2) * 35, cy + 9], radius=6, fill=(203, 213, 225))

    # Top-left AllBook.bd pill badge
    draw.rounded_rectangle([76, 86, 360, 152], radius=33, fill=(15, 23, 42), outline=(250, 204, 21), width=3)
    f_badge = find_font(34, bold=True)
    draw.text((120, 99), "AllBook.bd", font=f_badge, fill=(255, 255, 255))

    # Main bold title (wrap cleanly)
    title_text = topic.get("thumbTitle", "GOVT JOB PREP").upper()
    words = title_text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if len(test) <= 15:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)

    f_main = find_font(78 if len(lines) <= 2 else 66, bold=True)
    y = 205
    for idx, line in enumerate(lines[:3]):
        color = (255, 255, 255) if idx % 2 == 0 else (250, 204, 21)
        draw.text((76, y), line, font=f_main, fill=color)
        y += 92 if len(lines) <= 2 else 80

    # Accent divider + subtitle pill
    draw.rounded_rectangle([76, y + 14, 240, y + 22], radius=4, fill=(250, 204, 21))
    sub_text = topic.get("thumbSub", "BCS, PRIMARY, BANK & NTRCA")
    f_sub = find_font(30, bold=True)
    draw.rounded_rectangle([76, y + 46, 860, y + 108], radius=12, fill=(15, 23, 42))
    draw.text((98, y + 59), sub_text[:36], font=f_sub, fill=(191, 219, 254))

    # Bottom footer tag
    f_small = find_font(24, bold=False)
    draw.text((76, H - 68), "Trusted Job Preparation Hub in Bangladesh", font=f_small, fill=(219, 234, 254))

    img.save(out_path, "WEBP", quality=88)
    print(f"[THUMB] Saved {out_path} ({out_path.stat().st_size // 1024} KB)")
    return out_path


def generate_article_html(topic: dict) -> str:
    """Generate a 100% original, SEO-rich Bengali article HTML via Groq (free) or Gemini API."""
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not groq_key and not gemini_key:
        raise RuntimeError("Missing GROQ_API_KEY or GEMINI_API_KEY environment variable!")

    prompt = f"""তুমি বাংলাদেশের সবচেয়ে নির্ভরযোগ্য চাকরি প্রস্তুতি ওয়েবসাইট AllBook.bd-এর একজন সিনিয়র সম্পাদক।
নিচের বিষয়ে ১০০% মৌলিক (অরিজিনাল), তথ্যনির্ভর, নির্ভুল এবং Google AdSense ও SEO-ফ্রেন্ডলি একটি সম্পূর্ণ বাংলা আর্টিকেল HTML ফরম্যাটে লিখে দাও।

শিরোনাম: {topic['title']}
মূল আলোচ্য বিষয়: {topic['focus']}

কঠোর নিয়মাবলি:
1. শুধুমাত্র পরিষ্কার HTML কোড আউটপুট দাও (কোনো ```html বা markdown ব্যাকটিক দেবে না, <html>/<head>/<body> ট্যাগ দেবে না)।
2. পুরো কনটেন্ট একটি `<div style="font-family:'Kohinoor Bangla',sans-serif;line-height:1.85;color:#0f172a;font-size:16px;">...</div>`-এর ভেতরে রাখো।
3. প্রথমে ২–৩ লাইনের আকর্ষণীয় ভূমিকা `<p>...</p>` লেখো এবং প্রথম `</p>`-এর ঠিক পরেই `<span><!--more--></span>` বসাও।
4. অন্তত ৩–৪টি `<h2 style="color:#2563eb;border-bottom:2px solid #e2e8f0;padding-bottom:6px;">` সেকশন রাখো।
5. অবশ্যই অন্তত ১টি পরিষ্কার রেসপন্সিভ HTML `<table>` (বর্ডার ও রয়্যাল ব্লু `#2563eb` হেডারসহ) রাখো।
6. বিগত সালের চাকরির পরীক্ষার উপযোগী ১০ থেকে ১৫টি নির্ভুল প্রশ্নোত্তর ও সংক্ষিপ্ত ব্যাখ্যা `<ol><li>...</li></ol>` আকারে দাও।
7. শেষে ২–৩টি সাধারণ জিজ্ঞাসা (FAQ) এবং শেষে একটি নীল বক্সে উপসংহার ও AllBook.bd-এর ফ্রি টুলসের ইন্টারনাল লিংক দাও:
   - `/p/teletalk-photo-signature-resizer.html` (টেলিটক ছবি রিসাইজার)
   - `/p/govt-job-age-calculator.html` (বয়স ক্যালকুলেটর)
   - `/2026/12/daily-free-job-mcq-model-test-01.html` (ফ্রি মডেল টেস্ট)
8. কোনো কাল্পনিক বা ভুয়া পরীক্ষার তারিখ দেবে না এবং কোনো কপিরাইটেড PDF ডাউনলোডের কথা বলবে না।
9. লেখার দৈর্ঘ্য অন্তত ৮০০–১০০০ শব্দ হতে হবে যাতে গুগলে র‍্যাঙ্ক করে।"""

    def clean_html(raw: str) -> str:
        raw = re.sub(r"^```(?:html)?\s*", "", raw.strip(), flags=re.I)
        raw = re.sub(r"\s*```$", "", raw)
        return raw.strip()

    # Try Groq first if configured (100% free tier, no card needed)
    if groq_key:
        groq_headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {groq_key}",
            "User-Agent": "AllBookAutoPublisher/1.0",
        }
        candidate_models = [
            "llama-3.3-70b-versatile",
            "meta-llama/llama-4-scout-17b-16e-instruct",
            "llama-3.1-8b-instant",
            "openai/gpt-oss-120b",
            "openai/gpt-oss-20b",
        ]
        # Also discover active chat models enabled for this Groq API key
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
            # Prefer our curated order if available, then any remaining discovered models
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
                    "temperature": 0.65,
                    "max_tokens": 5500,
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=groq_headers,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=60) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                print(f"[AI] Generated article via Groq ({model_id})")
                return clean_html(res["choices"][0]["message"]["content"])
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="replace")
                print(f"[GROQ WARN] ({model_id}) HTTP {e.code}: {err_body}")
                last_err = e
            except Exception as e:
                print(f"[GROQ WARN] ({model_id}) {e}")
                last_err = e

        if not gemini_key and last_err is not None:
            raise last_err

    # Gemini API
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 6000},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    print("[AI] Generated article via Gemini (gemini-2.5-flash)")
    return clean_html(res["candidates"][0]["content"]["parts"][0]["text"])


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

    # 1. WhatsApp Group via Green-API (if configured)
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

    # 2. Telegram Channel via Official Bot API (if configured)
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
            f'<div style="text-align:center;margin-bottom:16px;">'
            f'<img alt="{safe_title}" border="0" data-original-height="756" '
            f'data-original-width="1344" src="{thumb_url}" title="{safe_title}"/>'
            f"</div>\n"
        )

        body_html = generate_article_html(topic)
        if "<!--more-->" not in body_html:
            m_p = re.search(r"</p>", body_html, flags=re.I)
            if m_p:
                body_html = body_html[: m_p.end()] + "\n<span><!--more--></span>\n" + body_html[m_p.end() :]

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

        # Mark topic as published
        if topic["slug"] not in data["published"]:
            data["published"].append(topic["slug"])
        save_queue(data)
        if PENDING_FILE.exists():
            PENDING_FILE.unlink()

        if not args.draft and post_url.startswith("http"):
            share_to_channels(topic["title"], post_url)


if __name__ == "__main__":
    main()
