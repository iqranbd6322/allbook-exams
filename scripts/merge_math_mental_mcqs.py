#!/usr/bin/env python3
"""
Merge Vision-extracted Math & Mental Ability BCS MCQs into AllBook.bd's
data/question_bank.json and chapter-wise posts into data/topics_queue.json.
"""

import hashlib
import json
import pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
BANK_FILE = ROOT / "data" / "question_bank.json"
QUEUE_FILE = ROOT / "data" / "topics_queue.json"
EXTRACTED_DIR = pathlib.Path(
    r"C:\Users\SK\.gemini\antigravity\brain\f6cb35b2-340f-48a6-8543-827543aacfa5\scratch\math_extracted"
)


def main():
    files = sorted(EXTRACTED_DIR.glob("*.json"))
    print(f"Found {len(files)} extracted JSON files in {EXTRACTED_DIR}")

    raw_items = []
    for f in files:
        data = json.loads(f.read_text(encoding="utf-8"))
        print(f"  - {f.name}: {len(data)} MCQs")
        raw_items.extend(data)

    bank = json.loads(BANK_FILE.read_text(encoding="utf-8"))
    existing = bank.get("questions", [])
    seen_q = {str(q["q"]).strip() for q in existing}
    seen_id = {str(q["id"]).strip() for q in existing}

    chapters_by_subj = defaultdict(lambda: defaultdict(list))
    added = 0
    skipped = 0

    for idx, item in enumerate(raw_items, 1):
        q_txt = str(item.get("q", "")).strip()
        opts = [str(o).strip() for o in item.get("options", [])]
        ans = item.get("answer")
        exp = str(item.get("explain", "")).strip()
        ref = str(item.get("exam_ref", "")).strip() or "বিসিএস প্রিলিমিনারি (১০ম–৫০তম)"
        src = str(item.get("source_platform", "")).strip() or "BPSC Official Question Paper (Inception ১০ম–৫০তম)"
        subj = str(item.get("subject", "গণিত")).strip()
        topic = str(item.get("topic", subj)).strip()

        if (
            not q_txt
            or q_txt in seen_q
            or len(opts) != 4
            or any(not o for o in opts)
            or len(set(opts)) != 4
            or not isinstance(ans, int)
            or not (0 <= ans <= 3)
            or not exp
        ):
            skipped += 1
            continue

        prefix = "bcs-mental" if "মানসিক" in subj else "bcs-math"
        h = hashlib.md5(q_txt.encode("utf-8")).hexdigest()[:6]
        qid = f"{prefix}-{idx:04d}-{h}"
        if qid in seen_id:
            skipped += 1
            continue

        cats = item.get("categories") or ["bcs", "primary", "math", "mega"]
        if "math" not in cats:
            cats = list(cats) + ["math"]

        entry = {
            "id": qid,
            "subject": subj,
            "topic": topic,
            "q": q_txt,
            "options": opts,
            "answer": ans,
            "explain": exp,
            "exam_ref": ref,
            "source_platform": src,
            "categories": cats,
        }
        seen_q.add(q_txt)
        seen_id.add(qid)
        existing.append(entry)
        chapters_by_subj[subj][topic].append(entry)
        added += 1

    bank["questions"] = existing
    BANK_FILE.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n[QUESTION BANK] Added {added} Math/Mental Ability MCQs (skipped {skipped} dupes/invalid) -> Total: {len(existing)}")

    # Build chapter-wise posts for Math & Mental Ability chapters (>= 5 MCQs)
    new_topics = []
    for subj, chaps in chapters_by_subj.items():
        is_mental = "মানসিক" in subj
        en_tag = "BCS MENTAL ABILITY" if is_mental else "BCS MATH"
        prefix = "bcs-mental" if is_mental else "bcs-math"
        labels = ["Job Preparation", "BCS", "Mental Ability"] if is_mental else ["Job Preparation", "BCS", "Math"]

        good_chaps = sorted(((ch, qs) for ch, qs in chaps.items() if len(qs) >= 5), key=lambda x: len(x[1]), reverse=True)
        for ch_idx, (chap_name, qs) in enumerate(good_chaps, 1):
            slug_hash = hashlib.md5(f"{subj}:{chap_name}".encode("utf-8")).hexdigest()[:6]
            slug = f"{prefix}-ch{ch_idx:02d}-{slug_hash}"

            note_lines = [
                f"উৎস: ১০ম–৫০তম বিসিএস প্রশ্ন ব্যাংক | বিষয়: {subj} | অধ্যায়: {chap_name} (মোট {len(qs)}টি যাচাইকৃত প্রশ্ন বিশ্লেষিত)"
            ]
            for q_item in qs[:12]:
                ans_text = q_item["options"][q_item["answer"]]
                note_lines.append(
                    f"- প্রশ্ন: {q_item['q']} [{q_item['exam_ref']}] | উত্তর: {ans_text} | সমাধান: {q_item['explain'][:200]}"
                )

            new_topics.append(
                {
                    "slug": slug,
                    "thumbTitle": f"{en_tag} — CHAPTER {ch_idx:02d}",
                    "thumbSub": "10TH–50TH BCS QUESTION BANK NOTES",
                    "title": f"{subj} ({chap_name}): ১০ম–৫০তম বিসিএস অধ্যায়ভিত্তিক শর্টকাট ও গুরুত্বপূর্ণ সমাধান",
                    "labels": labels,
                    "focus": (
                        f"বিসিএস প্রিলিমিনারি (১০ম–৫০তম) ও সরকারি চাকরির পরীক্ষার জন্য {subj} বিষয়ের "
                        f"‘{chap_name}’ অধ্যায়ের গুরুত্বপূর্ণ সূত্র, শর্টকাট টেকনিক, তুলনামূলক চার্ট এবং "
                        f"বিগত সালের বাছাইকৃত প্রশ্নোত্তর ও সহজ সমাধান।"
                    ),
                    "source_notes": "\n".join(note_lines),
                }
            )

    q_data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    published_slugs = set(q_data.get("published", []))
    old_queue = q_data.get("queue", [])
    existing_slugs = {t["slug"] for t in old_queue}

    # Filter out any already-present math/mental slugs
    to_add = [t for t in new_topics if t["slug"] not in existing_slugs]

    # Interleave new Math/Mental chapters gently into the unpublished PDF queue (every 3rd slot)
    pub_items = [t for t in old_queue if t["slug"] in published_slugs]
    unpub_items = [t for t in old_queue if t["slug"] not in published_slugs]

    merged_unpub = []
    m_idx = 0
    for i, item in enumerate(unpub_items):
        merged_unpub.append(item)
        if (i + 1) % 3 == 0 and m_idx < len(to_add):
            merged_unpub.append(to_add[m_idx])
            m_idx += 1
    while m_idx < len(to_add):
        merged_unpub.append(to_add[m_idx])
        m_idx += 1

    q_data["queue"] = pub_items + merged_unpub
    QUEUE_FILE.write_text(json.dumps(q_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[TOPICS QUEUE] Added {len(to_add)} Math & Mental Ability chapter posts -> Total queue: {len(q_data['queue'])}")


if __name__ == "__main__":
    main()
