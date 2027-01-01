#!/usr/bin/env python3
"""
Talimit.net — Signature WebP Thumbnail Generator (1344x756)
Matches talimit.net's exact visual branding:
  - Cream-yellow sunburst ray background
  - Bold crimson/reddish Bengali headline with crisp white stroke
  - Deep dark green sub-headline
  - 3 academic book icons (vector SVG)
  - Bottom dark green banner with golden border displaying "talimit.net"
Rendered via Headless Chrome + Hind Siliguri font for flawless Bengali conjuncts.
"""

from __future__ import annotations

import html as html_lib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

TALIMIT_ROOT = Path(__file__).resolve().parent
THUMBS_DIR = TALIMIT_ROOT / "thumbs"


def find_browser_executable() -> str | None:
    candidates = [
        os.environ.get("CHROME_BIN", ""),
        shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return str(path)
    return None


def _build_books_svg() -> str:
    """Three crisp, colorful academic books vector illustration."""
    return """
    <svg width="260" height="106" viewBox="0 0 260 106" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <!-- Left Book (Emerald Green, tilted slightly) -->
      <g transform="translate(18, 12) rotate(-7 36 42)">
        <rect x="6" y="8" width="60" height="76" rx="7" fill="#0B6E4F" stroke="#064E3B" stroke-width="3"/>
        <rect x="6" y="8" width="13" height="76" rx="4" fill="#064E3B"/>
        <rect x="24" y="20" width="34" height="8" rx="3" fill="#FDE047"/>
        <rect x="24" y="34" width="28" height="5" rx="2.5" fill="#D1FAE5"/>
        <rect x="24" y="44" width="22" height="5" rx="2.5" fill="#A7F3D0"/>
        <path d="M16 84H62C64 84 66 82 66 80V76H16V84Z" fill="#FFFBEB"/>
      </g>
      <!-- Center Book (Deep Crimson, front & upright) -->
      <g transform="translate(94, 4)">
        <rect x="6" y="6" width="64" height="84" rx="8" fill="#B91C1C" stroke="#7F1D1D" stroke-width="3"/>
        <rect x="6" y="6" width="14" height="84" rx="4" fill="#7F1D1D"/>
        <rect x="26" y="20" width="36" height="9" rx="3" fill="#FACC15"/>
        <rect x="26" y="36" width="30" height="5.5" rx="2.5" fill="#FEE2E2"/>
        <rect x="26" y="47" width="24" height="5.5" rx="2.5" fill="#FECACA"/>
        <circle cx="44" cy="66" r="7" fill="#FDE047"/>
        <path d="M17 90H66C68 90 70 88 70 86V81H17V90Z" fill="#FFFBEB"/>
      </g>
      <!-- Right Book (Royal Navy, tilted slightly) -->
      <g transform="translate(174, 12) rotate(7 36 42)">
        <rect x="6" y="8" width="60" height="76" rx="7" fill="#1D4ED8" stroke="#1E3A8A" stroke-width="3"/>
        <rect x="6" y="8" width="13" height="76" rx="4" fill="#1E3A8A"/>
        <rect x="24" y="20" width="34" height="8" rx="3" fill="#FDE047"/>
        <rect x="24" y="34" width="28" height="5" rx="2.5" fill="#DBEAFE"/>
        <rect x="24" y="44" width="22" height="5" rx="2.5" fill="#BFDBFE"/>
        <path d="M16 84H62C64 84 66 82 66 80V76H16V84Z" fill="#FFFBEB"/>
      </g>
    </svg>
    """


def build_thumbnail_html(
    headline_bn: str,
    subheadline_bn: str,
    category_badge: str = "অফিশিয়াল বিজ্ঞপ্তি",
) -> str:
    esc = html_lib.escape
    # Keep headline crisp & well-sized
    hl = headline_bn.strip()
    if len(hl) > 62:
        hl_size = "62px"
    elif len(hl) > 42:
        hl_size = "72px"
    else:
        hl_size = "82px"

    sub = subheadline_bn.strip()
    if len(sub) > 58:
        sub_size = "34px"
    else:
        sub_size = "40px"

    books_svg = _build_books_svg()

    return f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@600;700&family=Poppins:wght@700;800&display=swap" rel="stylesheet">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1344px;
    height: 756px;
    overflow: hidden;
    font-family: 'Hind Siliguri', 'Noto Sans Bengali', sans-serif;
  }}
  .canvas {{
    position: relative;
    width: 1344px;
    height: 756px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    padding: 34px 56px 32px;
    /* Cream-yellow sunburst ray background */
    background:
      radial-gradient(circle at 50% 42%, rgba(255, 253, 240, 0.92) 0%, rgba(255, 248, 210, 0.45) 48%, rgba(252, 232, 152, 0.72) 100%),
      repeating-conic-gradient(
        from 0deg at 50% 42%,
        #FFFBEA 0deg 10deg,
        #FDE68A 10deg 20deg
      );
    border: 10px solid #0B5E38;
  }}
  /* Inner subtle golden frame */
  .canvas::before {{
    content: "";
    position: absolute;
    inset: 10px;
    border: 3px solid rgba(212, 175, 55, 0.85);
    border-radius: 8px;
    pointer-events: none;
  }}
  .top-pill {{
    position: relative;
    z-index: 2;
    background: linear-gradient(135deg, #0B5E38 0%, #064E3B 100%);
    color: #FEF08A;
    border: 2.5px solid #D4AF37;
    padding: 8px 30px;
    border-radius: 999px;
    font-size: 26px;
    font-weight: 700;
    letter-spacing: 0.4px;
    box-shadow: 0 6px 18px rgba(6, 78, 59, 0.22);
  }}
  .center-stack {{
    position: relative;
    z-index: 2;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    gap: 14px;
    max-width: 1180px;
    flex: 1;
  }}
  .headline {{
    font-size: {hl_size};
    font-weight: 700;
    line-height: 1.18;
    color: #C81E1E;
    /* Crisp white stroke + soft dark drop shadow */
    -webkit-text-stroke: 4px #FFFFFF;
    paint-order: stroke fill;
    text-shadow:
      -3px -3px 0 #FFFFFF,
       3px -3px 0 #FFFFFF,
      -3px  3px 0 #FFFFFF,
       3px  3px 0 #FFFFFF,
       0px -4px 0 #FFFFFF,
       0px  4px 0 #FFFFFF,
      -4px  0px 0 #FFFFFF,
       4px  0px 0 #FFFFFF,
       0px  8px 18px rgba(127, 29, 29, 0.28);
  }}
  .subheadline {{
    font-size: {sub_size};
    font-weight: 700;
    line-height: 1.28;
    color: #064E3B;
    background: rgba(255, 255, 255, 0.72);
    padding: 8px 28px;
    border-radius: 14px;
    border: 2px solid rgba(11, 94, 56, 0.22);
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.06);
  }}
  .books-wrap {{
    margin-top: 6px;
    filter: drop-shadow(0 8px 12px rgba(6, 78, 59, 0.20));
  }}
  .bottom-banner {{
    position: relative;
    z-index: 2;
    width: 100%;
    max-width: 760px;
    background: linear-gradient(90deg, #064E3B 0%, #0B6E4F 50%, #064E3B 100%);
    border: 4px solid #EAB308;
    border-radius: 16px;
    padding: 12px 36px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 14px;
    box-shadow: 0 8px 24px rgba(6, 78, 59, 0.30);
  }}
  .domain-text {{
    font-family: 'Poppins', 'Hind Siliguri', sans-serif;
    font-size: 40px;
    font-weight: 800;
    color: #FFFFFF;
    letter-spacing: 1.2px;
    text-shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
  }}
  .domain-dot {{
    color: #FDE047;
  }}
  .banner-tag {{
    font-size: 22px;
    font-weight: 700;
    color: #FEF08A;
    border-left: 2px solid rgba(254, 240, 138, 0.45);
    padding-left: 16px;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="top-pill">{esc(category_badge)}</div>

    <div class="center-stack">
      <div class="headline">{esc(hl)}</div>
      <div class="subheadline">{esc(sub)}</div>
      <div class="books-wrap">{books_svg}</div>
    </div>

    <div class="bottom-banner">
      <div class="domain-text">talimit<span class="domain-dot">.</span>net</div>
      <div class="banner-tag">শিক্ষা বোর্ড ও অফিশিয়াল আপডেট</div>
    </div>
  </div>
</body>
</html>
"""


def generate_talimit_thumbnail(
    slug: str,
    headline_bn: str,
    subheadline_bn: str,
    category_badge: str = "অফিশিয়াল বিজ্ঞপ্তি",
    out_override: Path | None = None,
) -> Path:
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = out_override or (THUMBS_DIR / f"{slug}.webp")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    browser = find_browser_executable()
    if browser:
        with tempfile.TemporaryDirectory() as tmpdir:
            html_file = Path(tmpdir) / "thumb.html"
            png_file = Path(tmpdir) / "thumb.png"
            html_file.write_text(
                build_thumbnail_html(headline_bn, subheadline_bn, category_badge),
                encoding="utf-8",
            )
            cmd = [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                "--virtual-time-budget=5000",
                "--window-size=1344,756",
                f"--screenshot={png_file}",
                html_file.as_uri(),
            ]
            subprocess.run(
                cmd,
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=45,
            )
            if png_file.exists():
                with Image.open(png_file) as im:
                    im = im.convert("RGB").resize((1344, 756), Image.Resampling.LANCZOS)
                    im.save(out_path, "WEBP", quality=90)
                print(f"  [THUMB] Generated {out_path} ({out_path.stat().st_size // 1024} KB)")
                return out_path

    # Safe fallback if no headless browser exists
    img = Image.new("RGB", (1344, 756), (255, 251, 234))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 640, 1344, 756], fill=(6, 78, 59), outline=(234, 179, 8), width=6)
    draw.text((520, 675), "talimit.net", font=ImageFont.load_default(), fill=(255, 255, 255))
    img.save(out_path, "WEBP", quality=88)
    print(f"  [THUMB] Generated fallback {out_path}")
    return out_path
