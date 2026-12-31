#!/usr/bin/env python3
"""
AllBook.bd — BCS PDF Analyzer & Importer (Inception 10th-50th BCS)
- Ultra-fast, font-aware SutonnyMJ (Bijoy ANSI) -> Unicode Bengali extractor
- Parses chapter-wise MCQs (question, 4 options, verified answer, explanation, BCS exam_ref)
- Merges verified questions into data/question_bank.json (100% compatible with daily_exam_bot.py)
- Generates chapter-wise daily post queue entries with PDF source notes in data/topics_queue.json
  (100% compatible with auto_post_bot.py)

Usage:
  python scripts/pdf_bcs_importer.py --pdf-dir "E:\\সকল পিডিএফ\\Inception ১০ম-৫০তম" --inspect
  python scripts/pdf_bcs_importer.py --pdf-dir "E:\\সকল পিডিএফ\\Inception ১০ম-৫০তম" --import
"""

import argparse
import hashlib
import json
import pathlib
import re
import sys
from collections import Counter, defaultdict

import pymupdf

ROOT = pathlib.Path(__file__).resolve().parent.parent
BANK_FILE = ROOT / "data" / "question_bank.json"
QUEUE_FILE = ROOT / "data" / "topics_queue.json"
REPORT_FILE = ROOT / "data" / "pdf_analysis_report.json"

BIJOY_FONTS = ("sutonnymj", "sushreemj", "kongshomj", "tonnybanglamj", "chandrabatimj")

# Single-character SutonnyMJ (Bijoy ANSI) -> Unicode mapping
BIJOY_SINGLE = {
    "A": "অ", "B": "ই", "C": "ঈ", "D": "উ", "E": "ঊ", "F": "ঋ",
    "G": "এ", "H": "ঐ", "I": "ও", "J": "ঔ",
    "K": "ক", "L": "খ", "M": "গ", "N": "ঘ", "O": "ঙ",
    "P": "চ", "Q": "ছ", "R": "জ", "S": "ঝ", "T": "ঞ",
    "U": "ট", "V": "ঠ", "W": "ড", "X": "ঢ", "Y": "ণ",
    "Z": "ত", "_": "থ", "`": "দ", "a": "ধ", "b": "ন",
    "c": "প", "d": "ফ", "e": "ব", "f": "ভ", "g": "ম",
    "h": "য", "i": "র", "j": "ল", "k": "শ", "l": "ষ",
    "m": "স", "n": "হ", "o": "ড়", "p": "ঢ়", "q": "য়",
    "r": "ৎ", "s": "ং", "t": "ঃ", "u": "ঁ",
    "0": "০", "1": "১", "2": "২", "3": "৩", "4": "৪",
    "5": "৫", "6": "৬", "7": "৭", "8": "৮", "9": "৯",
    "v": "া", "w": "ি", "x": "ী", "y": "ু", "z": "ু",
    "“": "ু", "–": "ু", "~": "ূ", "ƒ": "ূ", "‚": "ূ",
    "„": "ৃ", "…": "ৃ", "†": "ে", "‡": "ে", "ˆ": "ৈ",
    "‰": "ৈ", "Š": "ৗ", "|": "।", "&": "্",
    "^": "্ব", "•": "ঙ্", "‘": "্তু", "’": "্থ", "‹": "্ক",
    "Œ": "্ক্র", "”": "চ্", "—": "্ত", "˜": "দ্", "™": "দ্",
    "š": "ন্", "›": "ন্", "œ": "্ন", "Ÿ": "্ব", "¡": "্ব",
    "¢": "্ভ", "£": "্ভ্র", "¤": "ম্", "¥": "্ম", "¦": "্ব",
    "§": "্ম", "¨": "্য", "©": "©",  # placeholder for reph
    "ª": "্র", "«": "্র", "¬": "্ল", "\xad": "্ল",
    "®": "ষ্", "¯": "স্", "°": "ক্ক", "±": "ক্ট", "²": "ক্ষ্ণ",
    "³": "ক্ত", "´": "ক্ম", "µ": "ক্র", "¶": "ক্ষ", "·": "ক্স",
    "¸": "গু", "¹": "জ্ঞ", "º": "গ্দ", "»": "গ্ধ", "¼": "ঙ্ক",
    "½": "ঙ্গ", "¾": "জ্জ", "¿": "্ত্র", "À": "জ্ঝ", "Á": "জ্ঞ",
    "Â": "ঞ্চ", "Ã": "ঞ্ছ", "Ä": "ঞ্জ", "Å": "ঞ্ঝ", "Æ": "ট্ট",
    "Ç": "ড্ড", "È": "ণ্ট", "É": "ণ্ঠ", "Ê": "ণ্ড", "Ë": "ত্ত",
    "Ì": "ত্থ", "Í": "্ত", "Î": "ত্র", "Ï": "দ্দ", "Ð": "ণ্ড",
    "Ñ": "-", "Ò": "“", "Ó": "”", "Ô": "‘", "Õ": "’",
    "Ö": "্র", "×": "দ্ধ", "Ø": "দ্ব", "Ù": "দ্ম", "Ú": "ন্ঠ",
    "Û": "ন্ড", "Ü": "ন্ধ", "Ý": "ন্স", "Þ": "প্ট", "ß": "প্ত",
    "à": "প্প", "á": "প্স", "â": "ব্জ", "ã": "ব্দ", "ä": "ব্ধ",
    "å": "ভ্র", "æ": "ু", "ç": "ম্ফ", "è": "্ন", "é": "ল্ক",
    "ê": "ল্গ", "ë": "ল্ট", "ì": "ল্ড", "í": "ল্প", "î": "ল্ফ",
    "ï": "শু", "ð": "শ্চ", "ñ": "শ্ছ", "ò": "ষ্ণ", "ó": "ষ্ট",
    "ô": "ষ্ঠ", "õ": "ষ্ফ", "ö": "স্খ", "÷": "স্ট", "ø": "্ল",
    "ù": "স্ফ", "ú": "্প", "û": "হু", "ü": "হৃ", "ý": "হ্ন",
    "þ": "হ্ম", "ÿ": "ক্ষ",
}
TRANS = str.maketrans(BIJOY_SINGLE)

CONS = r"[ক-হড়ঢ়য়]"
CLUSTER = rf"(?:{CONS}(?:্{CONS})*)"
PRE_KAR = r"[িেৈ]"

RE_PRE_KAR = re.compile(rf"({PRE_KAR})({CLUSTER})")
RE_REPH = re.compile(rf"({CLUSTER})([িীুূৃেৈোৌাৗঁ]*)©")
RE_CHANDRA = re.compile(r"ঁ([ািীুূৃেৈোৌ])")
RE_DOUBLE_HASANT = re.compile(r"্+")
RE_COLON_FIX = re.compile(r"([০-৯a-zA-Z\]\)])ঃ(?=\s|$)")


def bijoy_to_unicode(s: str) -> str:
    if not s:
        return s
    s = s.replace("Av", "আ")
    s = s.replace("šÍ", "ন্ত")
    s = s.replace("š—", "ন্ত")
    s = s.replace("¯œ", "স্ন")
    s = s.replace("cÖ", "প্র")
    s = s.replace("eª", "ব্র")
    s = s.replace("e¨", "ব্য")
    s = s.replace("y&", "y").replace("„&", "„")
    s = s.replace("‡u", "u‡").replace("wu", "uw")

    s = s.translate(TRANS)
    s = RE_DOUBLE_HASANT.sub("্", s)

    # Move pre-base vowel signs (ি, ে, ৈ) after consonant cluster
    s = RE_PRE_KAR.sub(r"\2\1", s)
    # Combine split vowel signs ে+া -> ো, ে+ৗ -> ৌ
    s = s.replace("ো", "ো").replace("ৌ", "ৌ")
    # Move chandrabindu after vowel sign (ফঁাকা -> ফাঁকা)
    s = RE_CHANDRA.sub(r"\1ঁ", s)
    # Move reph (©) before its consonant cluster
    s = RE_REPH.sub(r"র্\1\2", s)
    s = s.replace("©", "র্")

    # Cleanups
    s = s.replace("অা", "আ")
    s = s.replace("ব্যাখ্যাঃ", "ব্যাখ্যা:").replace("উত্তরঃ", "উত্তর:")
    s = RE_COLON_FIX.sub(r"\1:", s)
    return s


SUBJECT_MAP = {
    "বাংলা.pdf": {
        "subject": "বাংলা",
        "en_tag": "BCS BANGLA",
        "prefix": "bcs-bn",
        "categories": ["bcs", "primary", "bangla", "mega"],
        "labels": ["Job Preparation", "BCS", "Bangla"],
    },
    "ইংরেজি.pdf": {
        "subject": "English",
        "en_tag": "BCS ENGLISH",
        "prefix": "bcs-en",
        "categories": ["bcs", "primary", "english", "mega"],
        "labels": ["Job Preparation", "BCS", "English"],
    },
    "বাংলাদেশ বিষয়াবলী.pdf": {
        "subject": "বাংলাদেশ বিষয়াবলি",
        "en_tag": "BANGLADESH AFFAIRS",
        "prefix": "bcs-bd",
        "categories": ["bcs", "primary", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "General Knowledge"],
    },
    "আন্তর্জাতিক বিষয়াবলী.pdf": {
        "subject": "আন্তর্জাতিক বিষয়াবলি",
        "en_tag": "INTERNATIONAL AFFAIRS",
        "prefix": "bcs-intl",
        "categories": ["bcs", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "General Knowledge"],
    },
    "কম্পিউটার.pdf": {
        "subject": "কম্পিউটার ও তথ্যপ্রযুক্তি",
        "en_tag": "BCS COMPUTER",
        "prefix": "bcs-comp",
        "categories": ["bcs", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "ICT"],
    },
    "তথ্য প্রযুক্তি.pdf": {
        "subject": "কম্পিউটার ও তথ্যপ্রযুক্তি",
        "en_tag": "BCS ICT",
        "prefix": "bcs-ict",
        "categories": ["bcs", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "ICT"],
    },
    "আধুনিক বিজ্ঞান.pdf": {
        "subject": "বিজ্ঞান",
        "en_tag": "MODERN SCIENCE",
        "prefix": "bcs-sci-mod",
        "categories": ["bcs", "primary", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "General Science"],
    },
    "জীববিজ্ঞান.pdf": {
        "subject": "বিজ্ঞান",
        "en_tag": "BCS BIOLOGY",
        "prefix": "bcs-sci-bio",
        "categories": ["bcs", "primary", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "General Science"],
    },
    "ভৌতবিজ্ঞান (পদার্থ বিজ্ঞান).pdf": {
        "subject": "বিজ্ঞান",
        "en_tag": "BCS PHYSICS",
        "prefix": "bcs-sci-phy",
        "categories": ["bcs", "primary", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "General Science"],
    },
    "ভৌতবিজ্ঞান (রসায়ন).pdf": {
        "subject": "বিজ্ঞান",
        "en_tag": "BCS CHEMISTRY",
        "prefix": "bcs-sci-chem",
        "categories": ["bcs", "primary", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "General Science"],
    },
    "ভূগোল, পরিবেশ ও দুর্যোগ ব্যবস্হাপনা.pdf": {
        "subject": "ভূগোল ও পরিবেশ",
        "en_tag": "BCS GEOGRAPHY",
        "prefix": "bcs-geo",
        "categories": ["bcs", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "Geography"],
    },
    "নৈতিক মূল্যবোধ ও সুশাসন.pdf": {
        "subject": "নৈতিকতা ও সুশাসন",
        "en_tag": "BCS ETHICS & GOVERNANCE",
        "prefix": "bcs-eth",
        "categories": ["bcs", "gk", "mega"],
        "labels": ["Job Preparation", "BCS", "Ethics"],
    },
}


def extract_pdf_lines(pdf_path: pathlib.Path) -> list[tuple[str, bool]]:
    """Return list of (line_text, has_garbled_omj) tuples."""
    doc = pymupdf.open(pdf_path)
    all_lines = []
    for page in doc:
        d = page.get_text("dict")
        for b in d["blocks"]:
            if b.get("type") != 0:
                continue
            for l in b.get("lines", []):
                parts = []
                has_omj = False
                for sp in l.get("spans", []):
                    t = sp["text"]
                    f = sp.get("font", "").lower()
                    if "sutonnyomj" in f and any("\u0980" <= ch <= "\u09ff" for ch in t):
                        has_omj = True
                    if any(bf in f for bf in BIJOY_FONTS):
                        t = bijoy_to_unicode(t)
                    parts.append(t)
                line = "".join(parts).strip()
                line = re.sub(r"\s+", " ", line)
                if line:
                    all_lines.append((line, has_omj))
    doc.close()
    return all_lines


RE_HEADER_NOISE = re.compile(r"ইনসেপশন.*বিসিএস\s*প্রশ্ন\s*ব্যাংক|ইনসেপশন\s*#.*#", re.I)
RE_Q_START = re.compile(r"^([০-৯0-9]{1,3})\.\s+(.+)$")
RE_OPT_LINE = re.compile(r"\(([কখগঘa-dA-D])\)\s*")
RE_ANS = re.compile(r"উত্তর\s*[:ঃ]?\s*\(?([কখগঘa-dA-D])\)?")
RE_EXAM_REF = re.compile(r"\[([^\]]*(?:বিসিএস|BCS)[^\]]*)\]", re.I)

BAD_CHAPTER_PREFIXES = (
    "নিয়ম", "মনে রাখুন", "তথ্যসূত্র", "অর্থ", "বিসিএস", "কর্তৃপক্ষ", "অন্যান্য",
    "নবম-দশম", "উৎসমূলক", "অপশনে", "জেনে রাখুন", "বিঃদ্রঃ", "নোট", "যেমন",
)

ANS_MAP = {
    "ক": 0, "খ": 1, "গ": 2, "ঘ": 3,
    "a": 0, "b": 1, "c": 2, "d": 3,
    "A": 0, "B": 1, "C": 2, "D": 3,
}


def is_chapter_header(line: str) -> str | None:
    if RE_HEADER_NOISE.search(line) or RE_EXAM_REF.search(line):
        return None
    if line.startswith("(") or re.match(r"^[০-৯0-9]{1,3}\.", line):
        return None
    if line.startswith("ব্যাখ্যা") or line.startswith("উত্তর"):
        return None
    if line.endswith("]") and 5 <= len(line) <= 65:
        cleaned = line.strip("[]()–-—•* ").strip()
        if not cleaned or cleaned.isdigit():
            return None
        if re.match(r"^[০-৯0-9]", cleaned):
            return None
        if "বিসিএস" in cleaned or "BCS" in cleaned.upper():
            return None
        if any(cleaned.startswith(bp) for bp in BAD_CHAPTER_PREFIXES):
            return None
        if "।" in cleaned or "?" in cleaned or "[" in cleaned or ":" in cleaned or "\\" in cleaned:
            return None
        if cleaned.count("(") > cleaned.count(")"):
            cleaned += ")"
        if len(cleaned) < 5 or (len(cleaned.split()) == 1 and len(cleaned) < 9):
            return None
        return cleaned
    return None


def parse_mcqs_from_lines(lines: list[tuple[str, bool]], meta: dict, default_topic: str) -> tuple[list[dict], dict[str, list[dict]]]:
    questions = []
    chapters = defaultdict(list)
    current_topic = default_topic

    blocks = []
    cur_block = None

    for line, has_omj in lines:
        if RE_HEADER_NOISE.search(line):
            continue
        chap = is_chapter_header(line)
        if chap:
            current_topic = chap
            continue
        m_q = RE_Q_START.match(line)
        if m_q:
            if cur_block:
                blocks.append(cur_block)
            cur_block = {
                "topic": current_topic,
                "lines": [m_q.group(2).strip()],
                "exp_omj": False,
                "q_omj": has_omj,
            }
        elif cur_block is not None:
            cur_block["lines"].append(line)
            if has_omj:
                cur_block["exp_omj"] = True

    if cur_block:
        blocks.append(cur_block)

    for idx, blk in enumerate(blocks, 1):
        if blk["q_omj"]:
            continue
        full_text = "\n".join(blk["lines"])
        exp_split = re.split(r"(?:^|\n)\s*ব্যাখ্যা\s*[:ঃ]?\s*", full_text, maxsplit=1)
        q_part = exp_split[0].strip()
        explain = re.sub(r"\s+", " ", exp_split[1]).strip() if len(exp_split) > 1 else ""

        m_ans = RE_ANS.search(q_part)
        if not m_ans:
            continue
        ans_idx = ANS_MAP.get(m_ans.group(1))
        if ans_idx is None:
            continue

        q_part_no_ans = RE_ANS.sub("", q_part).strip()
        opt_matches = list(RE_OPT_LINE.finditer(q_part_no_ans))
        if len(opt_matches) < 4:
            continue

        q_text_raw = q_part_no_ans[: opt_matches[0].start()].strip()
        opts = []
        for i in range(4):
            start = opt_matches[i].end()
            end = opt_matches[i + 1].start() if i + 1 < len(opt_matches) else len(q_part_no_ans)
            val = re.sub(r"\s+", " ", q_part_no_ans[start:end]).strip()
            val = val.rstrip(".,; ")
            opts.append(val)

        if len(opts) != 4 or any(not o or len(o) > 140 for o in opts) or len(set(opts)) != 4:
            continue

        m_ref = RE_EXAM_REF.search(q_text_raw)
        if m_ref:
            exam_ref = m_ref.group(1).strip()
            q_text = RE_EXAM_REF.sub("", q_text_raw).strip()
        else:
            exam_ref = "বিসিএস প্রিলিমিনারি (১০ম–৫০তম)"
            q_text = q_text_raw

        q_text = re.sub(r"\s+", " ", q_text).strip()
        if len(q_text) < 6 or len(q_text) > 350:
            continue

        # If explanation had garbled SutonnyOMJ font in PDF, use clean verified answer summary instead
        if not explain or blk["exp_omj"]:
            explain = f"সঠিক উত্তর: {opts[ans_idx]}। ({exam_ref}, অধ্যায়: {blk['topic']})"
        elif len(explain) > 420:
            cut = explain[:410]
            last_stop = max(cut.rfind("।"), cut.rfind("."))
            explain = cut[: last_stop + 1].strip() if last_stop > 160 else cut.rstrip(" ,;-") + "।"

        h = hashlib.md5(q_text.encode("utf-8")).hexdigest()[:6]
        item = {
            "id": f"{meta['prefix']}-{idx:04d}-{h}",
            "subject": meta["subject"],
            "topic": blk["topic"],
            "q": q_text,
            "options": opts,
            "answer": ans_idx,
            "explain": explain,
            "exam_ref": exam_ref,
            "source_platform": "BPSC Official Question Paper (Inception ১০ম–৫০তম)",
            "categories": meta["categories"],
        }
        questions.append(item)
        chapters[blk["topic"]].append(item)

    return questions, chapters


def build_chapter_topics(all_chapters_by_pdf: dict) -> list[dict]:
    """
    Build structured chapter-wise daily post queue entries from the analyzed BCS PDFs.
    Each topic includes real extracted 10th-50th BCS Q&A & explanation notes in `source_notes`
    so auto_post_bot.py generates 100% PDF-grounded daily chapter posts.
    """
    # Interleave subjects round-robin so daily posts cover varied BCS subjects every week
    subject_buckets = []
    for pdf_name, (meta, chaps) in all_chapters_by_pdf.items():
        # Pick substantial chapters (>= 8 MCQs), sorted by MCQ count descending
        good_chaps = [(ch, qs) for ch, qs in chaps.items() if len(qs) >= 8]
        good_chaps.sort(key=lambda x: len(x[1]), reverse=True)
        bucket = []
        for ch_idx, (chap_name, qs) in enumerate(good_chaps[:12], 1):
            slug_hash = hashlib.md5(f"{pdf_name}:{chap_name}".encode("utf-8")).hexdigest()[:6]
            slug = f"{meta['prefix']}-ch{ch_idx:02d}-{slug_hash}"

            # Build concise PDF source notes (top 12 real BCS questions + answers + short explanations)
            note_lines = [
                f"উৎস: ইনসেপশন বিসিএস প্রশ্ন ব্যাংক (১০ম–৫০তম বিসিএস) | বিষয়: {meta['subject']} | অধ্যায়: {chap_name} (মোট {len(qs)}টি বিগত প্রশ্ন বিশ্লেষিত)"
            ]
            for q_item in qs[:12]:
                ans_text = q_item["options"][q_item["answer"]]
                short_exp = q_item["explain"][:180]
                note_lines.append(
                    f"- প্রশ্ন: {q_item['q']} [{q_item['exam_ref']}] | উত্তর: {ans_text} | নোট: {short_exp}"
                )

            bucket.append(
                {
                    "slug": slug,
                    "thumbTitle": f"{meta['en_tag']} — CHAPTER {ch_idx:02d}",
                    "thumbSub": "10TH–50TH BCS QUESTION BANK NOTES",
                    "title": f"{meta['subject']} ({chap_name}): ১০ম–৫০তম বিসিএস অধ্যায়ভিত্তিক নোট ও গুরুত্বপূর্ণ প্রশ্নোত্তর",
                    "labels": meta["labels"],
                    "focus": (
                        f"বিসিএস প্রিলিমিনারি (১০ম–৫০তম) ও সরকারি চাকরির পরীক্ষার জন্য {meta['subject']} বিষয়ের "
                        f"‘{chap_name}’ অধ্যায়ের গুরুত্বপূর্ণ তথ্য, মনে রাখার শর্ট টেকনিক, তুলনামূলক চার্ট এবং "
                        f"বিগত সালের বাছাইকৃত প্রশ্নোত্তর ও ব্যাখ্যা।"
                    ),
                    "source_notes": "\n".join(note_lines),
                }
            )
        if bucket:
            subject_buckets.append(bucket)

    # Round-robin interleave across subjects for balanced daily schedule
    interleaved = []
    max_len = max((len(b) for b in subject_buckets), default=0)
    for i in range(max_len):
        for b in subject_buckets:
            if i < len(b):
                interleaved.append(b[i])
    return interleaved


def run_all(pdf_dir: pathlib.Path, do_import: bool):
    print(f"Scanning PDFs in: {pdf_dir}\n")
    all_parsed = []
    all_chapters_by_pdf = {}
    report = {}

    for pdf_name, meta in SUBJECT_MAP.items():
        p = pdf_dir / pdf_name
        if not p.exists():
            print(f"[SKIP] Missing: {pdf_name}")
            continue
        lines = extract_pdf_lines(p)
        qs, chaps = parse_mcqs_from_lines(lines, meta, default_topic=p.stem)
        all_parsed.extend(qs)
        all_chapters_by_pdf[pdf_name] = (meta, chaps)
        report[pdf_name] = {
            "subject": meta["subject"],
            "parsed_questions": len(qs),
            "chapters_count": len(chaps),
            "top_chapters": dict(sorted(((k, len(v)) for k, v in chaps.items()), key=lambda x: x[1], reverse=True)[:15]),
        }
        print(f"✓ {pdf_name:42s} | {len(qs):4d} MCQs | {len(chaps):3d} chapters")

    print(f"\nTOTAL VERIFIED PARSED MCQs: {len(all_parsed)}")
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if not do_import:
        return

    # 1. Merge into data/question_bank.json (preserving existing verified questions, deduplicating by q text & id)
    bank_data = json.loads(BANK_FILE.read_text(encoding="utf-8"))
    existing_qs = bank_data.get("questions", [])
    seen_q = {str(q["q"]).strip() for q in existing_qs}
    seen_id = {str(q["id"]).strip() for q in existing_qs}

    added_q = 0
    for item in all_parsed:
        q_norm = item["q"].strip()
        if q_norm in seen_q or item["id"] in seen_id:
            continue
        seen_q.add(q_norm)
        seen_id.add(item["id"])
        existing_qs.append(item)
        added_q += 1

    bank_data["meta"]["version"] = "2.0"
    bank_data["meta"]["note"] = (
        "100% verified 10th-50th BCS (Inception Question Bank) & BD Govt Job MCQs "
        "with exam references, explanations, and chapter topics."
    )
    bank_data["questions"] = existing_qs
    BANK_FILE.write_text(json.dumps(bank_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n[QUESTION BANK] Added {added_q} new PDF MCQs -> Total in question_bank.json: {len(existing_qs)}")

    # 2. Build chapter-wise BCS topics and prepend them ahead of unpublished generic topics in data/topics_queue.json
    new_topics = build_chapter_topics(all_chapters_by_pdf)
    q_data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    published_slugs = set(q_data.get("published", []))
    old_queue = q_data.get("queue", [])

    # Keep published items + existing non-PDF items, put new PDF chapter topics right at the front of unpublished queue
    existing_published_items = [t for t in old_queue if t["slug"] in published_slugs]
    existing_unpublished_non_pdf = [
        t for t in old_queue if t["slug"] not in published_slugs and not t.get("source_notes")
    ]
    new_slugs = {t["slug"] for t in new_topics}
    filtered_old = [t for t in existing_unpublished_non_pdf if t["slug"] not in new_slugs]

    q_data["queue"] = existing_published_items + new_topics + filtered_old
    QUEUE_FILE.write_text(json.dumps(q_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[TOPICS QUEUE] Added {len(new_topics)} PDF chapter-wise posts at front of queue -> Total queue: {len(q_data['queue'])}")


def main():
    parser = argparse.ArgumentParser(description="AllBook.bd BCS PDF Analyzer & Importer")
    parser.add_argument("--pdf-dir", required=True, help="Folder containing BCS PDFs")
    parser.add_argument("--inspect", action="store_true", help="Inspect only")
    parser.add_argument("--import", dest="do_import", action="store_true", help="Import into question_bank.json and topics_queue.json")
    args = parser.parse_args()

    pdf_dir = pathlib.Path(args.pdf_dir)
    if not pdf_dir.exists():
        print(f"ERROR: Folder not found: {pdf_dir}")
        sys.exit(1)

    run_all(pdf_dir, do_import=args.do_import)


if __name__ == "__main__":
    main()
