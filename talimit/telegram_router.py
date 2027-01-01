#!/usr/bin/env python3
"""
Talimit.net — Class-Based Smart Telegram Router
Reads talimit/config/telegram_groups.json so new study groups can be added anytime
by simply editing the JSON file (no code changes required).

Routing rules:
  1) Every published post goes to main channel @talimitnet (t.me/talimitnet).
  2) Automatically detects matching class/level group(s) from notice title,
     portal, and content, and routes the post to those specific study group(s).
  3) Includes official WhatsApp Channel CTA link if enabled in config.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

TALIMIT_ROOT = Path(__file__).resolve().parent
CONFIG_FILE = TALIMIT_ROOT / "config" / "telegram_groups.json"


def load_routing_config(config_path: Path = CONFIG_FILE) -> dict[str, Any]:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _kw_match(kw: str, haystack: str) -> bool:
    k = kw.lower()
    if k.isascii():
        return bool(re.search(rf"\b{re.escape(k)}\b", haystack))
    return k in haystack


def detect_class_groups(
    title: str,
    portal_key: str = "",
    extra_text: str = "",
    config: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return matching class group config entries for a notice."""
    cfg = config or load_routing_config()
    haystack = f"{title} {extra_text}".lower()
    matched: list[dict[str, Any]] = []
    matched_ids: set[str] = set()

    for grp in cfg.get("class_groups", []):
        if not grp.get("enabled", True):
            continue
        for kw in grp.get("keywords", []):
            if _kw_match(kw, haystack):
                if grp["id"] not in matched_ids:
                    matched.append(grp)
                    matched_ids.add(grp["id"])
                break

    # Smart portal-based fallback if no explicit class keyword appeared
    if not matched:
        if portal_key == "iau":
            for grp in cfg.get("class_groups", []):
                if grp["id"] == "fazil" and grp.get("enabled", True):
                    matched.append(grp)
                    break
        elif portal_key == "nu":
            for grp in cfg.get("class_groups", []):
                if grp["id"] in ("honours", "degree") and grp.get("enabled", True):
                    matched.append(grp)

    return matched


def format_telegram_message(
    post_title: str,
    post_url: str,
    category_badge: str,
    org_short: str,
    class_labels: list[str],
    whatsapp_url: str = "",
) -> str:
    cls_line = f"🎓 <b>শ্রেণি/স্তর:</b> {', '.join(class_labels)}\n" if class_labels else ""
    wa_line = (
        f"\n💬 <b>WhatsApp চ্যানেল:</b> <a href=\"{whatsapp_url}\">Join Talimit.net</a>"
        if whatsapp_url
        else ""
    )
    return (
        f"📢 <b>{category_badge} — Talimit.net</b>\n\n"
        f"📌 <b>{post_title}</b>\n"
        f"🏛️ <b>প্রতিষ্ঠান:</b> {org_short}\n"
        f"{cls_line}\n"
        f"📄 বিস্তারিত সময়সূচি, নির্দেশাবলি ও অফিশিয়াল PDF ডাউনলোড করতে নিচের লিংকে ভিজিট করুন:\n"
        f"🔗 {post_url}"
        f"{wa_line}\n\n"
        f"👉 @talimitnet"
    )


def _send_telegram_text(bot_token: str, chat_id: str, text_html: str) -> bool:
    api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text_html,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status == 200
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:200]
        print(f"  [TG-ERR] chat_id={chat_id} status={exc.code}: {err_body}")
        return False
    except Exception as exc:
        print(f"  [TG-ERR] chat_id={chat_id}: {exc}")
        return False


def route_to_telegram(
    post_title: str,
    post_url: str,
    category_badge: str,
    org_short: str,
    portal_key: str = "",
    extra_text: str = "",
    dry_run: bool = False,
) -> dict[str, Any]:
    """
    Send post notification to:
      1) Main channel (@talimitnet)
      2) All matched class-specific Telegram study groups with configured chat_id
    """
    cfg = load_routing_config()
    matched_groups = detect_class_groups(post_title, portal_key=portal_key, extra_text=extra_text, config=cfg)
    class_labels = [g["label_bn"] for g in matched_groups]

    wa_cfg = cfg.get("whatsapp_channel", {})
    wa_url = wa_cfg.get("url", "") if wa_cfg.get("include_in_telegram_cta", True) else ""

    msg_html = format_telegram_message(
        post_title=post_title,
        post_url=post_url,
        category_badge=category_badge,
        org_short=org_short,
        class_labels=class_labels,
        whatsapp_url=wa_url,
    )

    targets: list[tuple[str, str]] = []
    main_ch = cfg.get("main_channel", {})
    if main_ch.get("enabled", True) and main_ch.get("chat_id"):
        targets.append((main_ch.get("name", "Main Channel"), main_ch["chat_id"]))

    unconfigured_groups: list[str] = []
    for g in matched_groups:
        cid = str(g.get("chat_id", "")).strip()
        if cid:
            targets.append((g["label_bn"], cid))
        else:
            unconfigured_groups.append(g["label_bn"])

    result = {
        "matched_classes": class_labels,
        "targets": [t[1] for t in targets],
        "unconfigured_groups": unconfigured_groups,
        "sent": [],
    }

    if dry_run:
        print(f"  [TG-DRY] Would send to: {targets}")
        if unconfigured_groups:
            print(f"  [TG-INFO] Matched groups awaiting chat_id in JSON: {unconfigured_groups}")
        return result

    bot_token = (
        os.environ.get("TALIMIT_TELEGRAM_BOT_TOKEN", "").strip()
        or os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    )
    if not bot_token:
        print("  [TG-SKIP] No TALIMIT_TELEGRAM_BOT_TOKEN set.")
        return result

    for label, chat_id in targets:
        ok = _send_telegram_text(bot_token, chat_id, msg_html)
        if ok:
            print(f"  [TG-OK] Sent to {label} ({chat_id})")
            result["sent"].append(chat_id)

    return result


def notify_admin_draft_ready(
    post_title: str,
    blog_id: str,
    post_id: str,
    category_badge: str,
    org_short: str,
    official_pdf_url: str,
    portal_key: str = "",
    extra_text: str = "",
) -> bool:
    """
    Step-1 Draft-First Mode:
    Sends a private Telegram alert to the site owner when a new Blogger Draft
    is ready for 1-minute human review (NEVER posts to public channels/groups).
    """
    cfg = load_routing_config()
    admin_cfg = cfg.get("admin_notification", {})
    if not admin_cfg.get("enabled", True):
        return False

    admin_chat_id = (
        os.environ.get("TALIMIT_ADMIN_CHAT_ID", "").strip()
        or str(admin_cfg.get("admin_chat_id", "")).strip()
    )
    bot_token = (
        os.environ.get("TALIMIT_TELEGRAM_BOT_TOKEN", "").strip()
        or os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    )
    if not admin_chat_id or not bot_token:
        print("  [TG-ADMIN-SKIP] Set admin_chat_id in telegram_groups.json (or TALIMIT_ADMIN_CHAT_ID) to receive Draft alerts.")
        return False

    matched_groups = detect_class_groups(post_title, portal_key=portal_key, extra_text=extra_text, config=cfg)
    class_labels = ", ".join(g["label_bn"] for g in matched_groups) or "সকল শিক্ষার্থী"
    edit_url = f"https://www.blogger.com/blog/post/edit/{blog_id}/{post_id}"

    msg_html = (
        f"📝 <b>নতুন ড্রাফট রেডি — Talimit.net (Draft-First মোড)</b>\n\n"
        f"📌 <b>শিরোনাম:</b> {post_title}\n"
        f"🏷️ <b>ক্যাটাগরি:</b> {category_badge}\n"
        f"🏛️ <b>প্রতিষ্ঠান:</b> {org_short}\n"
        f"🎓 <b>টার্গেট শ্রেণি:</b> {class_labels}\n"
        f"📄 <b>অফিশিয়াল PDF:</b> {official_pdf_url}\n\n"
        f"✏️ <b>রিভিউ ও Publish করতে ক্লিক করুন:</b>\n"
        f"🔗 {edit_url}\n\n"
        f"🛡️ <i>AdSense সেফটির জন্য পোস্টটি শুধু Draft হিসেবে সেভ করা হয়েছে।</i>"
    )
    ok = _send_telegram_text(bot_token, admin_chat_id, msg_html)
    if ok:
        print(f"  [TG-ADMIN-OK] Draft review alert sent to admin ({admin_chat_id})")
    return ok

