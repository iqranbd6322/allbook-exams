#!/usr/bin/env python3
"""
Talimit.net — Exact Existing Blogger Label Matcher (200-Char Safe)
Maps every notice to talimit.net's REAL existing Blogger labels so posts
appear in the exact category/department menus already built on talimit.net,
while staying safely within Blogger's 200-character total label limit per post.
"""

from __future__ import annotations

import re
from typing import Any

# Blogger enforces a strict 200-character total length across all labels on a post.
MAX_TOTAL_LABEL_CHARS = 192

# Exact existing category labels on talimit.net
CATEGORY_TO_LABEL: dict[str, str] = {
    "routine": "Exam Routine",
    "result": "News & Notice",
    "syllabus": "Syllabus",
    "stipend": "News & Notice",
}

# Exact existing class/level & department labels on talimit.net paired with detection keywords
EXACT_LABEL_RULES: list[tuple[str, tuple[str, ...]]] = [
    # Major Exam / Class Levels
    ("SSC Class 9 -10", ("এসএসসি", "এস.এস.সি", "ssc", "৯ম শ্রেণি", "১০ম শ্রেণি", "নবম", "দশম")),
    ("Class 9 - 10 (Dakhil)", ("দাখিল", "dakhil")),
    ("Dakhil", ("দাখিল", "dakhil")),
    ("HSC", ("এইচএসসি", "এইচ.এস.সি", "hsc", "একাদশ", "দ্বাদশ")),
    ("Alim", ("আলিম", "alim")),
    ("Honors", ("অনার্স", "স্নাতক (সম্মান)", "honours", "honors", "hons")),
    ("Degree Pass", ("ডিগ্রি", "ডিগ্রী", "স্নাতক (পাস)", "degree", "pass course")),
    ("Fazil (Pass) 1st Year", ("ফাজিল ১ম বর্ষ", "ফাজিল প্রথম বর্ষ", "fazil 1st")),
    ("Fazil (Pass) 2nd Year", ("ফাজিল ২য় বর্ষ", "ফাজিল দ্বিতীয় বর্ষ", "fazil 2nd")),
    ("Fazil (Pass) 3rd Year", ("ফাজিল ৩য় বর্ষ", "ফাজিল তৃতীয় বর্ষ", "fazil 3rd")),
    ("Kamil (MA)", ("কামিল", "kamil")),
    ("Class 8", ("৮ম শ্রেণি", "অষ্টম শ্রেণি", "class 8", "জেএসসি")),
    ("Dakhil Class 8", ("দাখিল ৮ম", "জেডিসি", "jdc")),
    ("Class 7", ("৭ম শ্রেণি", "সপ্তম শ্রেণি", "class 7")),
    ("Class 6", ("৬ষ্ঠ শ্রেণি", "ষষ্ঠ শ্রেণি", "class 6")),
    ("Class 5", ("৫ম শ্রেণি", "পঞ্চম শ্রেণি", "class 5")),
    ("Ebtedaye", ("ইবতেদায়ী", "ইবতেদায়ি", "এবতেদায়ী", "ebtedaye", "ibtedayee")),
    # Exact Honours Department Labels on talimit.net
    ("Hons (Bangla department)", ("বাংলা", "bangla")),
    ("Hons (English department)", ("ইংরেজি", "english")),
    ("Hons (Arabic Department)", ("আরবি", "arabic")),
    ("Hons (Sanskrit Department)", ("সংস্কৃত", "sanskrit")),
    ("Hons (History Department)", ("ইতিহাস", "history")),
    ("Hons (Islamic History and Culture department)", ("ইসলামের ইতিহাস", "islamic history")),
    ("Hons (Philosophy Department)", ("দর্শন", "philosophy")),
    ("Hons (Islamic Studies Department)", ("ইসলামী শিক্ষা", "ইসলামিক স্টাডিজ", "islamic studies")),
    ("Hons (Library and Information Science Department)", ("গ্রন্থাগার", "library")),
    ("Hons (Political Science Department)", ("রাষ্ট্রবিজ্ঞান", "political science")),
    ("Hons (Department of Social Work)", ("সমাজকর্ম", "social work")),
    ("Hons (Sociology of Social Work)", ("সমাজবিজ্ঞান", "sociology")),
    ("Hons (Economics Department)", ("অর্থনীতি", "economics")),
    ("Hons (Physics Department)", ("পদার্থ", "physics")),
    ("Hons (Chemistry Department)", ("রসায়ন", "chemistry")),
    ("Hons (Botany Department)", ("উদ্ভিদবিজ্ঞান", "botany")),
    ("Hons (Mathematics Department)", ("গণিত", "mathematics")),
    ("Hons (Statistics Department)", ("পরিসংখ্যান", "statistics")),
    ("Hons (Home Economics Department)", ("গার্হস্থ্য অর্থনীতি", "home economics")),
    ("Hons (Anthropology Department)", ("নৃ-বিজ্ঞান", "anthropology")),
    # Exact Fazil (Hons) Department Labels on talimit.net
    ("Fazil (Hons) Al Quran and Islamic Studies", ("আল কুরআন", "al quran")),
    ("Fazil (Hons) Al Hadith and Islamic Studies", ("আল হাদিস", "al hadith")),
    ("Fazil (Hons) Arabic Language and Literature Department", ("আরবি ভাষা", "arabic language")),
    ("Fazil (Hons) Dawa and Islamic Studies", ("দাওয়াহ", "dawa")),
    ("Fazil (Hons) History and culture of Islam Department", ("ইসলামের ইতিহাস ও সংস্কৃতি",)),
    ("Fazil (Hons) Department of Al Fiqh and Islamic Studies", ("আল ফিকহ", "al fiqh")),
    ("Mark Distributions", ("মান বণ্টন", "মানবণ্টন", "নম্বর বিভাজন", "marks distribution")),
]


def _kw_in_text(kw: str, text: str) -> bool:
    kw_l = kw.lower()
    if kw_l.isascii():
        return bool(re.search(rf"\b{re.escape(kw_l)}\b", text))
    return kw_l in text


def select_talimit_labels(
    category: str,
    title: str,
    body_text: str = "",
    max_total_chars: int = MAX_TOTAL_LABEL_CHARS,
) -> list[str]:
    """
    Pick exact existing talimit.net Blogger labels matching the notice while
    strictly respecting Blogger's 200-character total label budget.
    """
    clean_body = re.sub(r"<[^>]+>", " ", body_text)
    haystack = f"{title} {clean_body}".lower()
    is_honours = any(_kw_in_text(k, haystack) for k in ("অনার্স", "honours", "honors", "hons"))
    is_fazil = any(_kw_in_text(k, haystack) for k in ("ফাজিল", "ফাযিল", "fazil"))

    candidates: list[str] = []
    primary = CATEGORY_TO_LABEL.get(category, "News & Notice")
    candidates.append(primary)

    for label, keywords in EXACT_LABEL_RULES:
        # Only attach Hons (...) department labels if notice is actually about Honours
        if label.startswith("Hons (") and not is_honours:
            continue
        # Only attach Fazil (Hons) labels if notice is actually about Fazil
        if label.startswith("Fazil (Hons)") and not is_fazil:
            continue
        if any(_kw_in_text(kw, haystack) for kw in keywords):
            if label not in candidates:
                candidates.append(label)

    # Always include News & Notice if room remains and not already included
    if "News & Notice" not in candidates:
        candidates.append("News & Notice")

    # Enforce Blogger's 200-char total label length limit safely
    selected: list[str] = []
    used_chars = 0
    for lbl in candidates:
        extra = len(lbl) + (2 if selected else 0)  # ", " separator
        if used_chars + extra <= max_total_chars:
            selected.append(lbl)
            used_chars += extra

    return selected
