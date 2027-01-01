#!/usr/bin/env python3
"""
Talimit.net — Isolated Auto-Post Bot CLI (Zero Conflict with AllBook.bd)

Monitors 7 official Bangladesh education portals:
  bmeb.gov.bd, dme.gov.bd, iau.edu.bd, nu.ac.bd,
  dhakaeducationboard.gov.bd, dshe.gov.bd, nctb.gov.bd

Strict 3-Category Filter (Google AdSense Safety First):
  ONLY Exam Routines, Syllabus/Subject Changes, and Stipend Notices.

Usage:
  python -m talimit.bot --dry-run                 # Scan 7 portals & show strict matches (NO posting)
  python -m talimit.bot --preview                 # Generate local HTML + WebP preview for approval
  python -m talimit.bot --init                    # Mark existing notices as seen (no posting)
  python -m talimit.bot --step prep --max-posts 2 # Prepare WebP thumbnails & pending posts
  python -m talimit.bot --step publish --draft    # Publish as Blogger Draft only (no Telegram)
  python -m talimit.bot --step publish            # Publish live to talimit.net + smart Telegram routing
"""

from __future__ import annotations

import argparse
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from talimit.labels import select_talimit_labels
from talimit.portals import resolve_official_pdf_url, scan_all_portals
from talimit.telegram_router import (
    detect_class_groups,
    load_routing_config,
    notify_admin_draft_ready,
    route_to_telegram,
)
from talimit.template_builder import (
    ai_gatekeeper_verify,
    generate_structured_post_data,
    render_reference_post_html,
)
from talimit.thumbnail import generate_talimit_thumbnail

BD_TZ = timezone(timedelta(hours=6))
TALIMIT_ROOT = Path(__file__).resolve().parent
REPO_ROOT = TALIMIT_ROOT.parent
DATA_DIR = TALIMIT_ROOT / "data"
SEEN_FILE = DATA_DIR / "seen_notices.json"
PENDING_FILE = DATA_DIR / ".pending_posts.json"
PREVIEWS_DIR = TALIMIT_ROOT / "previews"

TALIMIT_BLOG_ID = os.environ.get("TALIMIT_BLOGGER_BLOG_ID", "4021563000932628611")
GITHUB_REPO = os.environ.get("GITHUB_REPOSITORY", "iqranbd6322/allbook-exams")
RAW_BASE = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main"


def load_seen() -> dict[str, Any]:
    if SEEN_FILE.exists():
        try:
            return json.loads(SEEN_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"seen_ids": [], "updated_at": ""}


def save_seen(seen: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    seen["updated_at"] = datetime.now(BD_TZ).isoformat()
    # Keep last 2000 seen IDs to stay compact
    seen["seen_ids"] = seen["seen_ids"][-2000:]
    SEEN_FILE.write_text(json.dumps(seen, ensure_ascii=False, indent=2), encoding="utf-8")


def make_slug(notice: dict[str, Any]) -> str:
    date_tag = datetime.now(BD_TZ).strftime("%Y%m%d")
    return f"talimit-{notice['portal_key']}-{notice['category']}-{date_tag}-{notice['id'][:8]}"


def get_blogger_service():
    """
    Build Blogger v3 service for talimit.net.
    Priority:
      1) Dedicated TALIMIT_BLOGGER_* env vars (if user uses separate Google account)
      2) Dedicated talimit/token.json (local separate account)
      3) Shared BLOGGER_* env vars / root token.json (if user invited existing Gmail as Admin on talimit.net)
    """
    client_id = os.environ.get("TALIMIT_BLOGGER_CLIENT_ID") or os.environ.get("BLOGGER_CLIENT_ID")
    client_secret = os.environ.get("TALIMIT_BLOGGER_CLIENT_SECRET") or os.environ.get("BLOGGER_CLIENT_SECRET")
    refresh_token = os.environ.get("TALIMIT_BLOGGER_REFRESH_TOKEN") or os.environ.get("BLOGGER_REFRESH_TOKEN")

    creds = None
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
    else:
        for tok_path in (TALIMIT_ROOT / "token.json", REPO_ROOT / "token.json"):
            if tok_path.exists():
                creds = Credentials.from_authorized_user_file(str(tok_path))
                if creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                break

    if not creds:
        raise RuntimeError(
            "No Blogger OAuth credentials found for talimit.net. "
            "Either invite your existing Gmail as Admin on talimit.net or configure TALIMIT_BLOGGER_* secrets."
        )

    return build("blogger", "v3", credentials=creds)


def cmd_dry_run(portal_keys: list[str] | None = None) -> None:
    print("=== TALIMIT.NET DRY-RUN (7 Official Portals • Strict 3-Category Filter) ===")
    cfg = load_routing_config()
    seen = set(load_seen().get("seen_ids", []))
    candidates = scan_all_portals(portal_keys=portal_keys)
    print(f"\nTotal strict-filtered matches: {len(candidates)}\n")
    for idx, n in enumerate(candidates[:20], 1):
        matched_grps = detect_class_groups(n["title"], portal_key=n["portal_key"], config=cfg)
        cls_names = ", ".join(g["label_bn"] for g in matched_grps) or "সকল শিক্ষার্থী (Main Channel)"
        status = "SEEN" if n["id"] in seen else "NEW"
        print(f"{idx:2d}. [{status}] [{n['category_badge']}] [{n['org_short']}]")
        print(f"    Title : {n['title']}")
        print(f"    URL   : {n['source_url']}")
        print(f"    Route : @talimitnet + [{cls_names}]")


def cmd_init(portal_keys: list[str] | None = None) -> None:
    print("=== TALIMIT.NET INIT (Marking current notices as seen without posting) ===")
    seen_data = load_seen()
    seen_set = set(seen_data.get("seen_ids", []))
    candidates = scan_all_portals(portal_keys=portal_keys)
    added = 0
    for n in candidates:
        if n["id"] not in seen_set:
            seen_set.add(n["id"])
            seen_data["seen_ids"].append(n["id"])
            added += 1
    save_seen(seen_data)
    print(f"Marked {added} existing notice(s) as seen in {SEEN_FILE}.")


def cmd_preview(portal_keys: list[str] | None = None) -> None:
    """Generate a local HTML + WebP thumbnail preview for user review (NO live post)."""
    print("=== TALIMIT.NET LOCAL PREVIEW GENERATOR (NO LIVE POST) ===")
    candidates = scan_all_portals(portal_keys=portal_keys)
    if not candidates:
        print("No strict-filtered notices found right now across the 7 portals.")
        return

    # Prefer a routine notice for preview if available
    notice = next((c for c in candidates if c["category"] == "routine"), candidates[0])
    pdf_url = resolve_official_pdf_url(notice["source_url"], notice["domain"]) or notice["source_url"]
    structured = generate_structured_post_data(notice, pdf_url)

    PREVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    slug = make_slug(notice)
    thumb_path = PREVIEWS_DIR / f"{slug}.webp"
    generate_talimit_thumbnail(
        slug=slug,
        headline_bn=structured.get("thumb_headline") or notice["title"][:42],
        subheadline_bn=structured.get("thumb_subheadline") or f"{notice['org_short']} • PDF ডাউনলোড",
        category_badge=notice["category_badge"],
        out_override=thumb_path,
    )

    post_html = render_reference_post_html(
        data=structured,
        thumbnail_url=thumb_path.name,
        official_download_url=pdf_url,
    )
    preview_html_path = PREVIEWS_DIR / "preview_post.html"
    wrapped = (
        '<!DOCTYPE html><html lang="bn"><head><meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{structured["post_title"]}</title>'
        '<style>body{max-width:820px;margin:24px auto;padding:0 16px;font-family:sans-serif;line-height:1.65;color:#222;}'
        'img{max-width:100%;height:auto;border-radius:6px;margin-bottom:16px;}</style>'
        f'</head><body>{post_html}</body></html>'
    )
    preview_html_path.write_text(wrapped, encoding="utf-8")

    route_info = route_to_telegram(
        post_title=structured["post_title"],
        post_url="https://www.talimit.net/PREVIEW-ONLY.html",
        category_badge=notice["category_badge"],
        org_short=notice["org_short"],
        portal_key=notice["portal_key"],
        extra_text=notice["title"],
        dry_run=True,
    )
    print(f"\n[PREVIEW READY]")
    print(f"  Title     : {structured['post_title']}")
    print(f"  Category  : {notice['category_badge']} ({notice['org_short']})")
    print(f"  PDF Link  : {pdf_url}")
    print(f"  Thumbnail : {thumb_path}")
    print(f"  HTML File : {preview_html_path}")
    print(f"  TG Route  : {route_info}")


def cmd_prep(max_posts: int = 2, portal_keys: list[str] | None = None) -> None:
    print(f"=== TALIMIT.NET STEP 1: PREP (max_posts={max_posts}) ===")
    seen_data = load_seen()
    seen_set = set(seen_data.get("seen_ids", []))
    cfg = load_routing_config()

    candidates = scan_all_portals(portal_keys=portal_keys)
    pending: list[dict[str, Any]] = []

    for notice in candidates:
        if notice["id"] in seen_set:
            continue
        if len(pending) >= max_posts:
            break

        approved, reason = ai_gatekeeper_verify(notice)
        if not approved:
            print(f"  [REJECT-L2] {notice['title'][:70]} — {reason}")
            seen_data["seen_ids"].append(notice["id"])
            seen_set.add(notice["id"])
            continue

        pdf_url = resolve_official_pdf_url(notice["source_url"], notice["domain"]) or notice["source_url"]
        structured = generate_structured_post_data(notice, pdf_url)
        slug = make_slug(notice)
        thumb_path = generate_talimit_thumbnail(
            slug=slug,
            headline_bn=structured.get("thumb_headline") or notice["title"][:42],
            subheadline_bn=structured.get("thumb_subheadline") or f"{notice['org_short']} • PDF ডাউনলোড",
            category_badge=notice["category_badge"],
        )
        thumb_cdn_url = f"{RAW_BASE}/talimit/thumbs/{thumb_path.name}"

        post_html = render_reference_post_html(
            data=structured,
            thumbnail_url=thumb_cdn_url,
            official_download_url=pdf_url,
        )

        labels = select_talimit_labels(
            category=notice["category"],
            title=f"{structured['post_title']} {notice['title']}",
            body_text=post_html,
        )

        pending.append({
            "notice_id": notice["id"],
            "portal_key": notice["portal_key"],
            "org_short": notice["org_short"],
            "category": notice["category"],
            "category_badge": notice["category_badge"],
            "raw_title": notice["title"],
            "post_title": structured["post_title"],
            "meta_description": structured.get("meta_description", "")[:148],
            "labels": labels,
            "html": post_html,
            "official_pdf_url": pdf_url,
            "thumbnail_url": thumb_cdn_url,
        })
        print(f"  [PREP-OK] {structured['post_title']} | Labels ({len(labels)}): {labels}")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PENDING_FILE.write_text(json.dumps(pending, ensure_ascii=False, indent=2), encoding="utf-8")
    save_seen(seen_data)
    print(f"Prepared {len(pending)} post(s) in {PENDING_FILE}.")


def cmd_publish(draft: bool = False) -> None:
    print(f"=== TALIMIT.NET STEP 2: PUBLISH (draft={draft}, blog_id={TALIMIT_BLOG_ID}) ===")
    if not PENDING_FILE.exists():
        print("No pending posts file found. Nothing to publish.")
        return

    pending = json.loads(PENDING_FILE.read_text(encoding="utf-8"))
    if not pending:
        print("Pending queue is empty. Nothing to publish.")
        return

    service = get_blogger_service()
    seen_data = load_seen()
    seen_set = set(seen_data.get("seen_ids", []))

    for item in pending:
        body: dict[str, Any] = {
            "kind": "blogger#post",
            "title": item["post_title"],
            "content": item["html"],
            "labels": item["labels"],
        }
        if item.get("meta_description"):
            body["customMetaData"] = item["meta_description"][:148]
        res = service.posts().insert(
            blogId=TALIMIT_BLOG_ID,
            body=body,
            isDraft=draft,
        ).execute()
        post_id = res.get("id", "")
        post_url = res.get("url", "")
        print(f"  [PUBLISHED] {'(DRAFT) ' if draft else ''}{item['post_title']} -> {post_url or post_id}")

        if item["notice_id"] not in seen_set:
            seen_data["seen_ids"].append(item["notice_id"])
            seen_set.add(item["notice_id"])

        if draft and post_id:
            notify_admin_draft_ready(
                post_title=item["post_title"],
                blog_id=TALIMIT_BLOG_ID,
                post_id=post_id,
                category_badge=item["category_badge"],
                org_short=item["org_short"],
                official_pdf_url=item.get("official_pdf_url", ""),
                portal_key=item["portal_key"],
                extra_text=item.get("raw_title", ""),
            )
        elif not draft and post_url:
            route_to_telegram(
                post_title=item["post_title"],
                post_url=post_url,
                category_badge=item["category_badge"],
                org_short=item["org_short"],
                portal_key=item["portal_key"],
                extra_text=item.get("raw_title", ""),
                dry_run=False,
            )

    save_seen(seen_data)
    PENDING_FILE.write_text("[]", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Talimit.net AdSense-Safe Auto-Post Bot")
    parser.add_argument("--dry-run", action="store_true", help="Scan 7 portals and show strict matches without posting")
    parser.add_argument("--preview", action="store_true", help="Generate local HTML + WebP preview for user approval")
    parser.add_argument("--init", action="store_true", help="Mark current notices as seen without posting")
    parser.add_argument("--step", choices=["prep", "publish"], help="Two-step GitHub Actions execution")
    parser.add_argument("--max-posts", type=int, default=2, help="Max new posts per prep run")
    parser.add_argument("--draft", action="store_true", help="Save published Blogger posts as Draft only")
    parser.add_argument("--portals", nargs="*", help="Optional subset of portal keys (bmeb, dme, iau, nu, dhaka_board, dshe, nctb)")
    args = parser.parse_args()

    if args.dry_run:
        cmd_dry_run(portal_keys=args.portals)
    elif args.preview:
        cmd_preview(portal_keys=args.portals)
    elif args.init:
        cmd_init(portal_keys=args.portals)
    elif args.step == "prep":
        cmd_prep(max_posts=args.max_posts, portal_keys=args.portals)
    elif args.step == "publish":
        cmd_publish(draft=args.draft)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
