"""
Official HSMLE Catalogue PDF Generator Service.

Renders print-ready A4 PDF catalogues matching the official HSMLE India Corporation
template (Brand Navy #0B2D56, Brand Gold #D99810, ISO 9001:2015 badge, official logo,
Page 1 product overview + hero machine image + description + features & applications,
Page 2+ Technical Specifications table + optional standard accessories/notes, and
official Ghaziabad Registered Office / Workshop / Contact footer on every page).

Uses Pillow + Windows TrueType fonts so it requires zero external PDF libraries and
supports full Unicode technical symbols (±, μm, °C, ×, •, ≥, ≤).
"""

from __future__ import annotations

import base64
import html as _html
import io
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

EDGE_EXE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

# ---------------------------------------------------------------------------
# Paths & Brand Constants
# ---------------------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parents[2]
STATIC_DIR = BACKEND_DIR / "static"
LOGO_PATH = STATIC_DIR / "images" / "branding" / "logo.png"

# A4 at 200 DPI -> 1654 x 2339 px
PAGE_W = 1654
PAGE_H = 2339
MARGIN_X = 96
CONTENT_W = PAGE_W - 2 * MARGIN_X

# Official HSMLE Brand Palette
NAVY = (11, 45, 86)          # #0B2D56
NAVY_DARK = (7, 30, 59)      # #071E3B
GOLD = (217, 152, 16)        # #D99810
GOLD_SOFT = (248, 241, 223)  # #F8F1DF
SLATE_900 = (15, 23, 42)     # #0F172A
SLATE_700 = (51, 65, 85)     # #334155
SLATE_500 = (100, 116, 139)  # #64748B
ROW_ALT = (241, 245, 249)    # #F1F5F9
BORDER = (203, 213, 225)     # #CBD5E1
WHITE = (255, 255, 255)

DEFAULT_TEMPLATE: Dict[str, Any] = {
    "company_name": "HSMLE INDIA",
    "iso_badge": "ISO 9001 : 2015",
    "model_number": "HSM-1000",
    "product_name": "COMPUTERISED UNIVERSAL TESTING MACHINE",
    "category_name": "Testing Machines",
    "subcategory_name": "Universal Testing Machines",
    "description": (
        "Precision-engineered industrial testing instrument designed for high-accuracy "
        "metallurgical, mechanical, and quality-control laboratories. Built with heavy-duty "
        "construction, intuitive digital/computerized controls, and compliance with international "
        "IS / ASTM / ISO testing standards."
    ),
    "features": [
        "High-precision load measurement and displacement readout with digital repeatability",
        "Rugged industrial frame engineered for continuous laboratory and shop-floor operation",
        "User-friendly control interface with automatic peak-hold and data export support",
        "Conforms to relevant IS / ASTM / ISO quality and calibration standards",
    ],
    "specifications": [
        {"name": "Model", "value": "HSM-1000"},
        {"name": "Capacity / Range", "value": "As per requirement"},
        {"name": "Accuracy", "value": "±1% of indicated load"},
        {"name": "Display / Control", "value": "Digital / Computerised Interface"},
        {"name": "Power Supply", "value": "230V AC / 415V AC, 50 Hz"},
        {"name": "Standard Compliance", "value": "IS / ASTM / ISO"},
    ],
    "accessories_notes": (
        "Standard accessories, calibration certificate, and operation manual are supplied with "
        "the equipment. Optional fixtures, grips, and software modules are available on request."
    ),
    "footer_office": (
        "Registered Office: UGF-12 Ansal Plaza-1 Chiranjeev Vihar Ghaziabad-201002 (U.P.) INDIA"
    ),
    "footer_workshop": (
        "Workshop: Khasra No - 63 Village Bayana, Near Wave City, NH 24, Ghaziabad -201015 (U.P.) INDIA"
    ),
    "footer_phone": "+91-8750305291",
    "footer_email": "info@hsmleindia.in / sales@hsmleindia.com",
    "footer_website": "www.hopesmluckyenterprises.in / www.hsmleindia.com",
    "apply_watermark": True,
}


# ---------------------------------------------------------------------------
# Font Helpers
# ---------------------------------------------------------------------------
_FONT_CACHE: Dict[Tuple[str, int], ImageFont.FreeTypeFont] = {}


def _get_font(style: str, size: int) -> ImageFont.FreeTypeFont:
    key = (style, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    candidates = {
        "regular": [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\calibri.ttf",
        ],
        "semibold": [
            r"C:\Windows\Fonts\seguisb.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
        ],
        "bold": [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
        ],
        "italic": [
            r"C:\Windows\Fonts\segoeuii.ttf",
            r"C:\Windows\Fonts\ariali.ttf",
        ],
    }.get(style, [r"C:\Windows\Fonts\segoeui.ttf"])

    for path in candidates:
        if os.path.exists(path):
            font = ImageFont.truetype(path, size=size)
            _FONT_CACHE[key] = font
            return font

    font = ImageFont.load_default()
    _FONT_CACHE[key] = font
    return font


def _text_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont) -> int:
    if not text:
        return 0
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
) -> List[str]:
    if not text:
        return []
    lines: List[str] = []
    for raw_para in str(text).replace("\r\n", "\n").split("\n"):
        para = raw_para.strip()
        if not para:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        words = para.split()
        cur = ""
        for word in words:
            candidate = f"{cur} {word}".strip() if cur else word
            if _text_width(draw, candidate, font) <= max_width:
                cur = candidate
            else:
                if cur:
                    lines.append(cur)
                # Handle extra-long unbroken token
                if _text_width(draw, word, font) <= max_width:
                    cur = word
                else:
                    chunk = ""
                    for ch in word:
                        if _text_width(draw, chunk + ch, font) <= max_width:
                            chunk += ch
                        else:
                            if chunk:
                                lines.append(chunk)
                            chunk = ch
                    cur = chunk
        if cur:
            lines.append(cur)
    return lines


# ---------------------------------------------------------------------------
# Image Decoding & Standardization (1400x1400 + single centered HSMLE watermark)
# ---------------------------------------------------------------------------
def _apply_hsmle_watermark(img: Image.Image) -> Image.Image:
    """Apply a single subtle centered HSMLE golden diamond watermark (33% width, ~12% opacity)."""
    if not LOGO_PATH.exists():
        return img

    base = img.convert("RGBA")
    logo = Image.open(LOGO_PATH).convert("RGBA")

    # Trim transparent/near-white margins around logo
    bbox = logo.getbbox()
    if bbox:
        logo = logo.crop(bbox)

    target_w = max(120, int(base.width * 0.33))
    scale = target_w / max(1, logo.width)
    target_h = max(60, int(logo.height * scale))
    logo_resized = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Reduce opacity to ~12%
    r, g, b, a = logo_resized.split()
    a = a.point(lambda px: int(px * 0.12))
    logo_soft = Image.merge("RGBA", (r, g, b, a))

    pos_x = (base.width - target_w) // 2
    pos_y = (base.height - target_h) // 2
    base.alpha_composite(logo_soft, (pos_x, pos_y))
    return base.convert("RGB")


def standardize_product_image(
    src_img: Image.Image,
    apply_watermark: bool = True,
    canvas_size: int = 1400,
) -> Image.Image:
    """
    Place a product image neatly on a pure-white square canvas (1400x1400)
    with balanced padding and optional single centered HSMLE watermark.
    """
    if src_img.mode in ("RGBA", "LA") or (src_img.mode == "P" and "transparency" in src_img.info):
        rgba = src_img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        bg.alpha_composite(rgba)
        rgb = bg.convert("RGB")
    else:
        rgb = src_img.convert("RGB")

    pad = int(canvas_size * 0.06)
    max_dim = canvas_size - 2 * pad
    w, h = rgb.size
    scale = min(max_dim / max(1, w), max_dim / max(1, h))
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    resized = rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", (canvas_size, canvas_size), WHITE)
    canvas.paste(resized, ((canvas_size - new_w) // 2, (canvas_size - new_h) // 2))

    if apply_watermark:
        canvas = _apply_hsmle_watermark(canvas)

    return canvas


def decode_image_source(
    image_base64: Optional[str] = None,
    existing_image_url: Optional[str] = None,
) -> Tuple[Optional[Image.Image], bool]:
    """
    Resolve an image from either a base64 data URI (newly uploaded) or an existing
    local `/static/...` URL. Returns (PIL.Image or None, is_newly_uploaded).
    """
    if image_base64 and image_base64.strip():
        raw = image_base64.strip()
        if "," in raw and raw.lower().startswith("data:"):
            raw = raw.split(",", 1)[1]
        img_bytes = base64.b64decode(raw)
        im = Image.open(io.BytesIO(img_bytes))
        im.load()
        return im, True

    if existing_image_url and existing_image_url.strip():
        rel = existing_image_url.strip().split("?", 1)[0]
        if rel.startswith("/static/"):
            rel = rel[len("/static/"):]
        elif rel.startswith("static/"):
            rel = rel[len("static/"):]
        candidate = (STATIC_DIR / rel).resolve()
        if str(candidate).startswith(str(STATIC_DIR.resolve())) and candidate.is_file():
            im = Image.open(candidate)
            im.load()
            return im, False

    return None, False


# ---------------------------------------------------------------------------
# Header & Footer Drawing
# ---------------------------------------------------------------------------
HEADER_BOTTOM_Y = 232
FOOTER_TOP_Y = PAGE_H - 186


def _draw_page_watermark(page: Image.Image) -> None:
    wm_path = STATIC_DIR / "images" / "branding" / "watermark_logo.png"
    if not wm_path.exists():
        wm_path = LOGO_PATH
    if wm_path.exists():
        try:
            wm = Image.open(wm_path).convert("RGBA")
            w_bbox = wm.getbbox()
            if w_bbox:
                wm = wm.crop(w_bbox)
            wm_w = int(PAGE_W * 0.55)
            wm_h = max(1, int(wm.height * (wm_w / wm.width)))
            wm = wm.resize((wm_w, wm_h), Image.Resampling.LANCZOS)
            r, g, b, a = wm.split()
            a = a.point(lambda p: int(p * 0.14))
            wm = Image.merge("RGBA", (r, g, b, a))
            page.paste(wm, ((PAGE_W - wm.width) // 2, (PAGE_H - wm.height) // 2), wm)
        except Exception:
            pass


def _draw_header(page: Image.Image, draw: ImageDraw.ImageDraw, data: Dict[str, Any]) -> None:

    company_name = (data.get("company_name") or DEFAULT_TEMPLATE["company_name"]).strip()
    iso_badge = (data.get("iso_badge") or DEFAULT_TEMPLATE["iso_badge"]).strip()

    # Top Navy Accent Strip
    draw.rectangle([0, 0, PAGE_W, 18], fill=NAVY)
    draw.rectangle([0, 18, PAGE_W, 25], fill=GOLD)

    logo_right_x = MARGIN_X
    if LOGO_PATH.exists():
        try:
            logo = Image.open(LOGO_PATH).convert("RGBA")
            bbox = logo.getbbox()
            if bbox:
                logo = logo.crop(bbox)
            max_h = 112
            scale = max_h / max(1, logo.height)
            new_w = int(round(logo.width * scale))
            logo_res = logo.resize((new_w, max_h), Image.Resampling.LANCZOS)
            page.paste(logo_res, (MARGIN_X, 58), logo_res)
            logo_right_x = MARGIN_X + new_w + 26
        except Exception:
            pass

    f_company = _get_font("bold", 44)
    f_sub = _get_font("semibold", 21)
    draw.text((logo_right_x, 70), company_name, font=f_company, fill=NAVY)
    draw.text(
        (logo_right_x, 126),
        "PRECISION METALLURGICAL & MATERIAL TESTING EQUIPMENT",
        font=f_sub,
        fill=SLATE_500,
    )

    # ISO Badge on the right
    if iso_badge:
        f_iso_lbl = _get_font("semibold", 16)
        f_iso_val = _get_font("bold", 24)
        badge_w = max(230, _text_width(draw, iso_badge, f_iso_val) + 46)
        badge_h = 74
        bx2 = PAGE_W - MARGIN_X
        bx1 = bx2 - badge_w
        by1 = 76
        by2 = by1 + badge_h
        draw.rounded_rectangle(
            [bx1, by1, bx2, by2],
            radius=10,
            fill=GOLD_SOFT,
            outline=GOLD,
            width=3,
        )
        lbl = "CERTIFIED COMPANY"
        lw = _text_width(draw, lbl, f_iso_lbl)
        vw = _text_width(draw, iso_badge, f_iso_val)
        draw.text((bx1 + (badge_w - lw) // 2, by1 + 10), lbl, font=f_iso_lbl, fill=NAVY)
        draw.text((bx1 + (badge_w - vw) // 2, by1 + 34), iso_badge, font=f_iso_val, fill=NAVY_DARK)

    # Divider lines (Navy + Gold)
    draw.rectangle([MARGIN_X, 198, PAGE_W - MARGIN_X, 203], fill=NAVY)
    draw.rectangle([MARGIN_X, 203, MARGIN_X + 340, 209], fill=GOLD)


def _draw_footer(
    draw: ImageDraw.ImageDraw,
    data: Dict[str, Any],
    page_num: int,
    total_pages: int,
) -> None:
    y0 = FOOTER_TOP_Y
    draw.rectangle([MARGIN_X, y0, PAGE_W - MARGIN_X, y0 + 4], fill=NAVY)
    draw.rectangle([MARGIN_X, y0 + 4, MARGIN_X + 260, y0 + 8], fill=GOLD)

    f_bold = _get_font("semibold", 19)
    f_reg = _get_font("regular", 18)
    f_page = _get_font("bold", 19)

    office = (data.get("footer_office") or DEFAULT_TEMPLATE["footer_office"]).strip()
    workshop = (data.get("footer_workshop") or DEFAULT_TEMPLATE["footer_workshop"]).strip()
    phone = (data.get("footer_phone") or DEFAULT_TEMPLATE["footer_phone"]).strip()
    email = (data.get("footer_email") or DEFAULT_TEMPLATE["footer_email"]).strip()
    website = (data.get("footer_website") or DEFAULT_TEMPLATE["footer_website"]).strip()

    left_w = int(CONTENT_W * 0.62)
    cy = y0 + 20
    for line in _wrap_text(draw, office, f_reg, left_w)[:2]:
        draw.text((MARGIN_X, cy), line, font=f_reg, fill=SLATE_700)
        cy += 26
    cy += 4
    for line in _wrap_text(draw, workshop, f_reg, left_w)[:2]:
        draw.text((MARGIN_X, cy), line, font=f_reg, fill=SLATE_700)
        cy += 26

    # Right column
    rx_end = PAGE_W - MARGIN_X
    ry = y0 + 20
    for txt, fnt, col in [
        (phone, f_bold, NAVY),
        (email, f_reg, SLATE_700),
        (website, f_reg, SLATE_700),
    ]:
        if txt:
            tw = _text_width(draw, txt, fnt)
            draw.text((rx_end - tw, ry), txt, font=fnt, fill=col)
            ry += 27

    pg_txt = f"Page {page_num} of {total_pages}"
    pw = _text_width(draw, pg_txt, f_page)
    draw.text((rx_end - pw, PAGE_H - 54), pg_txt, font=f_page, fill=NAVY)

    # Bottom accent bar
    draw.rectangle([0, PAGE_H - 14, PAGE_W, PAGE_H], fill=NAVY)


def _draw_section_heading(
    draw: ImageDraw.ImageDraw,
    y: int,
    title: str,
) -> int:
    f_sec = _get_font("bold", 26)
    draw.rectangle([MARGIN_X, y, MARGIN_X + 9, y + 36], fill=GOLD)
    draw.text((MARGIN_X + 24, y + 1), title.upper(), font=f_sec, fill=NAVY)
    draw.line([(MARGIN_X, y + 44), (PAGE_W - MARGIN_X, y + 44)], fill=BORDER, width=2)
    return y + 58


# ---------------------------------------------------------------------------
# Main PDF Generator
# ---------------------------------------------------------------------------
def _render_signature_pdf_edge(
    data: Dict[str, Any],
    product_name: str,
    model_number: str,
    description: str,
    features: List[str],
    specs: List[Tuple[str, str]],
    accessories_notes: str,
    hero_im: Optional[Image.Image],
) -> Optional[Tuple[bytes, int]]:
    """Render the exact classic HSMLE Signature Navy + Yellow Ribbon PDF via headless Edge."""
    if not os.path.exists(EDGE_EXE):
        return None

    try:
        import pypdf
    except Exception:
        pypdf = None

    def esc(val: str) -> str:
        return _html.escape(val or "")

    logo_b64 = ""
    if LOGO_PATH.exists():
        logo_b64 = "data:image/png;base64," + base64.b64encode(LOGO_PATH.read_bytes()).decode("utf-8")

    img_b64 = ""
    if hero_im is not None:
        buf = io.BytesIO()
        hero_im.convert("RGB").save(buf, format="JPEG", quality=92)
        img_b64 = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")

    company_name = esc(data.get("company_name") or "HSMLE India")
    if company_name.upper() == "HSMLE INDIA CORPORATION":
        company_name = "HSMLE India"
    iso_badge = esc(data.get("iso_badge") or "ISO 9001 : 2015")
    office = esc(data.get("footer_office") or "UGF-12 Ansal Plaza-1 Chiranjeev Vihar Ghaziabad-201002 (U.P.) INDIA").replace("Registered Office:", "").strip()
    workshop = esc(data.get("footer_workshop") or "Khasra No. 1250, Near Morta Bijli Ghar, Pillar No. 663, Meerut Road, Ghaziabad-201003, UP").replace("Workshop:", "").strip()
    phone = esc(data.get("footer_phone") or "+91-8750305291")
    email = esc(data.get("footer_email") or "info@hsmleindia.in / sales@hsmleindia.com")
    website = esc(data.get("footer_website") or "www.hsmleindia.com")

    footer_html = f"""
    <div class="footer-container">
      <div class="footer-navy">
        <div class="footer-navy-line"><strong>Registered Office:</strong> {office}</div>
        <div class="footer-navy-line"><strong>Workshop:</strong> {workshop}</div>
      </div>
      <div class="footer-yellow">
        <div class="footer-yellow-item">
          <svg viewBox="0 0 24 24" fill="currentColor"><path d="M6.62 10.79a15.053 15.053 0 006.59 6.59l2.2-2.2a1 1 0 011.02-.24c1.12.37 2.33.57 3.57.57.55 0 1 .45 1 1V20a1 1 0 01-1 1A17 17 0 013 4a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.45.57 3.57.11.35.03.74-.25 1.02l-2.2 2.2z"/></svg>
          <span>{phone}</span>
        </div>
        <div class="footer-yellow-item">
          <svg viewBox="0 0 24 24" fill="currentColor"><path d="M20 4H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 4l-8 5-8-5V6l8 5 8-5v2z"/></svg>
          <span>{email}</span>
        </div>
        <div class="footer-yellow-item">
          <svg viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" stroke-width="2"/><path d="M2 12h20M12 2a15.3 15.3 0 014 10 15.3 15.3 0 01-4 10 15.3 15.3 0 01-4-10 15.3 15.3 0 014-10z"/></svg>
          <span>{website}</span>
        </div>
      </div>
    </div>
    """

    top_bar_html = f"""
    <div class="top-bar">
      <div class="top-left">
        {f'<img class="logo-img" src="{logo_b64}" alt="HSMLE">' if logo_b64 else ''}
        <div class="company-title">{company_name}</div>
      </div>
      <div class="iso-box">{iso_badge}</div>
    </div>
    """

    css = """
    @page { size: A4 portrait; margin: 0; }
    * { box-sizing: border-box; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
    html, body { margin: 0; padding: 0; font-family: Arial, Helvetica, sans-serif; color: #000; background: #fff; font-size: 8.8pt; line-height: 1.4; }
    .page { width: 210mm; height: 297mm; position: relative; page-break-after: always; overflow: hidden; background: #fff; display: flex; flex-direction: column; justify-content: space-between; padding: 7mm 12mm 0 12mm; box-sizing: border-box; }
    .page-watermark { position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%) rotate(-18deg); width: 65%; max-width: 140mm; opacity: 0.15; filter: saturate(1.2) contrast(1.1); pointer-events: none; z-index: 999; }
    .page:last-child { page-break-after: avoid; }
    .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 3.5mm; }
    .top-left { display: flex; align-items: center; gap: 10px; }
    .logo-img { height: 42px; width: auto; object-fit: contain; }
    .company-title { font-size: 15.5pt; font-weight: 800; color: #0b2d56; letter-spacing: 0.3px; }
    .iso-box { background: #0b2d56; color: #fff; font-size: 10.5pt; font-weight: 800; padding: 5px 18px; letter-spacing: 0.5px; white-space: nowrap; }
    .title-ribbon { position: relative; background: #0b2d56; color: #fff; text-align: center; padding: 7px 38px; margin-bottom: 4mm; }
    .title-ribbon h1 { margin: 0; font-size: 12pt; font-weight: 800; letter-spacing: 0.8px; text-transform: uppercase; color: #fff; }
    .ribbon-accent-left { position: absolute; left: 0; top: 0; bottom: 0; width: 24px; background: #f3cc22; clip-path: polygon(0 0, 100% 50%, 0 100%); }
    .ribbon-accent-right { position: absolute; right: 0; top: 0; bottom: 0; width: 24px; background: #f3cc22; clip-path: polygon(100% 0, 0 50%, 100% 100%); }
    .p1-grid { display: grid; grid-template-columns: 46% 52%; gap: 2%; align-items: start; flex: 1; }
    .photo-col { display: flex; flex-direction: column; align-items: center; justify-content: flex-start; gap: 4mm; }
    .photo-col img { max-width: 100%; max-height: 95mm; object-fit: contain; border-radius: 4px; }
    .model-stadium { background: #0b2d56; color: #fff; font-size: 10.5pt; font-weight: 800; padding: 5px 22px; border-radius: 20px; text-align: center; letter-spacing: 0.4px; width: 88%; box-shadow: 0 2px 4px rgba(0,0,0,0.15); }
    .p1-right { display: flex; flex-direction: column; gap: 3.5mm; }
    .section-bar { background: #f3cc22; color: #000; font-size: 9.5pt; font-weight: 800; padding: 4px 10px; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 2mm; }
    .section-card { background: #f4f8fb; border: 1px solid #d5e0ea; padding: 8px 12px; font-size: 8.5pt; line-height: 1.45; color: #222; text-align: justify; }
    .features-list { list-style: none; padding: 0; margin: 0; }
    .features-list li { position: relative; padding-left: 18px; margin-bottom: 5px; font-size: 8.5pt; line-height: 1.35; color: #222; }
    .features-list li::before { content: "•"; position: absolute; left: 4px; color: #0b2d56; font-size: 13pt; line-height: 0.8; }
    .spec-table { width: 100%; border-collapse: collapse; margin-top: 2mm; margin-bottom: 4mm; font-size: 8.2pt; }
    .spec-table th { background: #f3cc22; color: #000; font-weight: 800; padding: 5px 8px; text-align: left; border: 1px solid #d5e0ea; }
    .spec-table td { padding: 4px 8px; border: 1px solid #d5e0ea; }
    .spec-table tr:nth-child(even) { background: #f4f8fb; }
    .spec-table tr:nth-child(odd) { background: #ffffff; }
    .spec-param { font-weight: 700; color: #0b2d56; width: 38%; }
    .footer-container { width: calc(100% + 24mm); margin-left: -12mm; margin-right: -12mm; height: 16mm; display: flex; position: relative; overflow: hidden; margin-top: auto; }
    .footer-navy { width: 62%; background: #0f3868; color: #fff; padding: 2.5mm 6mm 2.5mm 12mm; display: flex; flex-direction: column; justify-content: center; gap: 2px; font-size: 6.8pt; line-height: 1.3; }
    .footer-navy-line strong { color: #f5c518; }
    .footer-yellow { width: 38%; background: #f5c518; color: #000; padding: 2.5mm 12mm 2.5mm 6mm; clip-path: polygon(14px 0, 100% 0, 100% 100%, 0 100%); margin-left: -14px; display: flex; flex-direction: column; justify-content: center; gap: 2px; font-size: 7.2pt; line-height: 1.35; font-weight: 700; }
    .footer-yellow-item { display: flex; align-items: center; gap: 5px; white-space: nowrap; }
    .footer-yellow-item svg { width: 11px; height: 11px; flex-shrink: 0; }
    """

    feat_items = "".join(f"<li>{esc(f)}</li>" for f in features[:12])
    title_up = esc(product_name).upper()
    model_up = esc(model_number or "STANDARD")

    page1 = f"""
    <div class="page">
      {f'<img src="{logo_b64}" class="page-watermark" alt="" />' if logo_b64 else ''}
      <div>
        {top_bar_html}
        <div class="title-ribbon">
          <div class="ribbon-accent-left"></div>
          <h1>{title_up}</h1>
          <div class="ribbon-accent-right"></div>
        </div>
        <div class="p1-grid">
          <div class="photo-col">
            {f'<img src="{img_b64}" alt="{title_up}">' if img_b64 else ''}
            <div class="model-stadium">{model_up}</div>
          </div>
          <div class="p1-right">
            <div>
              <div class="section-bar">PRODUCT DESCRIPTION</div>
              <div class="section-card">{esc(description)}</div>
            </div>
            {f'<div><div class="section-bar">FEATURES &amp; APPLICATIONS</div><div class="section-card"><ul class="features-list">{feat_items}</ul></div></div>' if feat_items else ''}
          </div>
        </div>
      </div>
      {footer_html}
    </div>
    """

    pages_html = [page1]
    if specs or accessories_notes:
        rows_html = "".join(
            f'<tr><td class="spec-param">{esc(k)}</td><td>{esc(v)}</td></tr>'
            for k, v in specs
        )
        acc_html = (
            f'<div style="margin-top:4mm;"><div class="section-bar">STANDARD ACCESSORIES &amp; NOTES</div>'
            f'<div class="section-card">{esc(accessories_notes)}</div></div>'
            if accessories_notes else ""
        )
        page2 = f"""
        <div class="page">
          {f'<img src="{logo_b64}" class="page-watermark" alt="" />' if logo_b64 else ''}
      {f'<img src="{logo_b64}" class="page-watermark" alt="" />' if logo_b64 else ''}
          <div>
            {top_bar_html}
            <div class="title-ribbon">
              <div class="ribbon-accent-left"></div>
              <h1>{title_up} - TECHNICAL SPECIFICATIONS</h1>
              <div class="ribbon-accent-right"></div>
            </div>
            <div class="section-bar">SPECIFICATIONS &amp; OPERATING PARAMETERS</div>
            <table class="spec-table">
              <thead><tr><th>Parameter</th><th>Specification</th></tr></thead>
              <tbody>{rows_html}</tbody>
            </table>
            {acc_html}
          </div>
          {footer_html}
        </div>
        """
        pages_html.append(page2)

    full_html = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(pages_html)}</body></html>"

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            html_file = os.path.join(tmpdir, "cat.html")
            pdf_file = os.path.join(tmpdir, "cat.pdf")
            with open(html_file, "w", encoding="utf-8") as f:
                f.write(full_html)
            cmd = [
                EDGE_EXE,
                "--headless",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_file}",
                f"file:///{html_file.replace(os.sep, '/')}",
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            pdf_bytes = Path(pdf_file).read_bytes()
            page_count = len(pages_html)
            if pypdf is not None:
                try:
                    page_count = len(pypdf.PdfReader(io.BytesIO(pdf_bytes)).pages)
                except Exception:
                    pass
            return pdf_bytes, page_count
    except Exception:
        return None


def generate_catalogue_pdf(
    payload: Dict[str, Any],
) -> Tuple[bytes, int, Optional[Image.Image]]:
    """
    Generate the official HSMLE multi-page A4 catalogue PDF.

    Returns:
        (pdf_bytes, page_count, standardized_product_image_or_None)
    """
    data = {**DEFAULT_TEMPLATE, **{k: v for k, v in payload.items() if v is not None}}

    product_name = (data.get("product_name") or "UNTITLED PRODUCT").strip()
    model_number = (data.get("model_number") or "").strip()
    category_name = (data.get("category_name") or "").strip()
    subcategory_name = (data.get("subcategory_name") or "").strip()
    description = (data.get("description") or "").strip()
    apply_watermark = bool(data.get("apply_watermark", True))

    raw_features = data.get("features") or []
    features: List[str] = [str(f).strip() for f in raw_features if str(f).strip()]

    raw_specs = data.get("specifications") or []
    specs: List[Tuple[str, str]] = []
    for item in raw_specs:
        if isinstance(item, dict):
            k = str(item.get("name") or item.get("parameter") or "").strip()
            v = str(item.get("value") or item.get("specification") or "").strip()
            if k or v:
                specs.append((k or "—", v or "—"))
        elif isinstance(item, (list, tuple)) and len(item) >= 2:
            k, v = str(item[0]).strip(), str(item[1]).strip()
            if k or v:
                specs.append((k or "—", v or "—"))

    accessories_notes = (data.get("accessories_notes") or "").strip()

    # Decode & prepare hero image
    src_im, is_new_upload = decode_image_source(
        image_base64=payload.get("image_base64"),
        existing_image_url=payload.get("existing_image_url"),
    )
    std_product_im: Optional[Image.Image] = None
    hero_im: Optional[Image.Image] = None
    if src_im is not None:
        if is_new_upload:
            std_product_im = standardize_product_image(src_im, apply_watermark=apply_watermark)
            hero_im = std_product_im
        else:
            # Existing product image in static/images/products/ is already standardized & watermarked
            hero_im = src_im.convert("RGB")

    # Try exact classic HSMLE Signature Navy + Yellow Ribbon layout via headless Edge
    sig_pdf = _render_signature_pdf_edge(
        data=data,
        product_name=product_name,
        model_number=model_number,
        description=description,
        features=features,
        specs=specs,
        accessories_notes=accessories_notes,
        hero_im=hero_im,
    )
    if sig_pdf is not None:
        pdf_bytes, total_pages = sig_pdf
        return pdf_bytes, total_pages, std_product_im

    pages: List[Image.Image] = []

    # =========================================================================
    # PAGE 1: Product Title, Model Badge, Hero Photo, Description & Features
    # =========================================================================
    p1 = Image.new("RGB", (PAGE_W, PAGE_H), WHITE)
    d1 = ImageDraw.Draw(p1)
    _draw_header(p1, d1, data)

    y = HEADER_BOTTOM_Y

    # Category breadcrumb + Model Badge row
    eyebrow_parts = [p for p in (category_name, subcategory_name) if p]
    eyebrow = "  ›  ".join(eyebrow_parts).upper()
    f_eyebrow = _get_font("semibold", 20)
    f_badge = _get_font("bold", 21)

    if eyebrow:
        d1.text((MARGIN_X, y + 6), eyebrow, font=f_eyebrow, fill=GOLD)

    if model_number:
        badge_text = f"MODEL: {model_number}"
        bw = _text_width(d1, badge_text, f_badge) + 38
        bx2 = PAGE_W - MARGIN_X
        bx1 = bx2 - bw
        d1.rounded_rectangle([bx1, y - 2, bx2, y + 40], radius=8, fill=NAVY)
        d1.text((bx1 + 19, y + 6), badge_text, font=f_badge, fill=WHITE)

    y += 54

    # Product Title (auto-wrapped, bold Navy)
    f_title = _get_font("bold", 46)
    title_lines = _wrap_text(d1, product_name.upper(), f_title, CONTENT_W)
    for tl in title_lines[:3]:
        d1.text((MARGIN_X, y), tl, font=f_title, fill=NAVY)
        y += 56
    y += 14

    # Hero Machine Image Frame
    # Allocate generous space while leaving room for Description + Features
    hero_box_h = 740 if (description or features) else 1080
    hero_x1 = MARGIN_X
    hero_x2 = PAGE_W - MARGIN_X
    hero_y1 = y
    hero_y2 = y + hero_box_h

    d1.rounded_rectangle(
        [hero_x1, hero_y1, hero_x2, hero_y2],
        radius=14,
        fill=WHITE,
        outline=BORDER,
        width=2,
    )

    if hero_im is not None:
        inner_pad = 24
        max_w = (hero_x2 - hero_x1) - 2 * inner_pad
        max_h = hero_box_h - 2 * inner_pad
        scale = min(max_w / max(1, hero_im.width), max_h / max(1, hero_im.height))
        rw = max(1, int(round(hero_im.width * scale)))
        rh = max(1, int(round(hero_im.height * scale)))
        fitted = hero_im.resize((rw, rh), Image.Resampling.LANCZOS)
        px = hero_x1 + ((hero_x2 - hero_x1) - rw) // 2
        py = hero_y1 + (hero_box_h - rh) // 2
        p1.paste(fitted, (px, py))
    else:
        f_ph = _get_font("semibold", 26)
        ph = "PRODUCT IMAGE PLACEHOLDER — UPLOAD PHOTO IN BUILDER"
        pw = _text_width(d1, ph, f_ph)
        d1.text(
            (hero_x1 + ((hero_x2 - hero_x1) - pw) // 2, hero_y1 + hero_box_h // 2 - 16),
            ph,
            font=f_ph,
            fill=SLATE_500,
        )

    y = hero_y2 + 34

    # Product Description
    f_body = _get_font("regular", 24)
    if description and y < FOOTER_TOP_Y - 120:
        y = _draw_section_heading(d1, y, "Product Description")
        desc_lines = _wrap_text(d1, description, f_body, CONTENT_W)
        for line in desc_lines:
            if y + 34 > FOOTER_TOP_Y - 30:
                break
            if line == "":
                y += 14
            else:
                d1.text((MARGIN_X, y), line, font=f_body, fill=SLATE_900)
                y += 34
        y += 22

    # Features & Applications (spillover tracked if many bullets)
    remaining_features: List[str] = []
    if features and y < FOOTER_TOP_Y - 110:
        y = _draw_section_heading(d1, y, "Features & Applications")
        for idx, feat in enumerate(features):
            wrapped = _wrap_text(d1, feat, f_body, CONTENT_W - 44)
            needed_h = max(1, len(wrapped)) * 33 + 10
            if y + needed_h > FOOTER_TOP_Y - 24:
                remaining_features = features[idx:]
                break
            # Gold bullet dot
            d1.ellipse([MARGIN_X + 8, y + 10, MARGIN_X + 20, y + 22], fill=GOLD)
            for wl in wrapped:
                d1.text((MARGIN_X + 38, y), wl, font=f_body, fill=SLATE_900)
                y += 33
            y += 10
    elif features:
        remaining_features = features

    pages.append(p1)

    # =========================================================================
    # PAGE 2+: Technical Specifications (+ Overflow Features & Accessories)
    # =========================================================================
    if specs or remaining_features or accessories_notes:
        def _new_spec_page(is_continuation: bool = False) -> Tuple[Image.Image, ImageDraw.ImageDraw, int]:
            pg = Image.new("RGB", (PAGE_W, PAGE_H), WHITE)
            dr = ImageDraw.Draw(pg)
            _draw_header(pg, dr, data)
            yy = HEADER_BOTTOM_Y
            f_sub_hdr = _get_font("bold", 30)
            hdr_text = f"{product_name.upper()} — TECHNICAL SPECIFICATIONS"
            if is_continuation:
                hdr_text += " (CONTD.)"
            for hl in _wrap_text(dr, hdr_text, f_sub_hdr, CONTENT_W)[:2]:
                dr.text((MARGIN_X, yy), hl, font=f_sub_hdr, fill=NAVY)
                yy += 38
            if model_number:
                f_m = _get_font("semibold", 21)
                dr.text((MARGIN_X, yy + 2), f"Model: {model_number}", font=f_m, fill=GOLD)
                yy += 34
            yy += 16
            return pg, dr, yy

        pg, dr, y = _new_spec_page(is_continuation=False)

        # Overflow features first (if any didn't fit on Page 1)
        if remaining_features:
            y = _draw_section_heading(dr, y, "Features & Applications (Continued)")
            for feat in remaining_features:
                wrapped = _wrap_text(dr, feat, f_body, CONTENT_W - 44)
                needed_h = max(1, len(wrapped)) * 33 + 10
                if y + needed_h > FOOTER_TOP_Y - 30:
                    pages.append(pg)
                    pg, dr, y = _new_spec_page(is_continuation=True)
                dr.ellipse([MARGIN_X + 8, y + 10, MARGIN_X + 20, y + 22], fill=GOLD)
                for wl in wrapped:
                    dr.text((MARGIN_X + 38, y), wl, font=f_body, fill=SLATE_900)
                    y += 33
                y += 10
            y += 20

        # Specifications Table
        if specs:
            y = _draw_section_heading(dr, y, "Specifications & Operating Parameters")
            col1_w = int(CONTENT_W * 0.38)
            col2_w = CONTENT_W - col1_w
            pad_x = 22
            pad_y = 14
            f_th = _get_font("bold", 23)
            f_td_k = _get_font("semibold", 22)
            f_td_v = _get_font("regular", 22)

            def _draw_table_header(cur_dr: ImageDraw.ImageDraw, cur_y: int) -> int:
                hdr_h = 56
                cur_dr.rectangle([MARGIN_X, cur_y, PAGE_W - MARGIN_X, cur_y + hdr_h], fill=NAVY)
                cur_dr.text((MARGIN_X + pad_x, cur_y + 14), "Parameter", font=f_th, fill=WHITE)
                cur_dr.text((MARGIN_X + col1_w + pad_x, cur_y + 14), "Specification", font=f_th, fill=WHITE)
                cur_dr.line(
                    [(MARGIN_X + col1_w, cur_y), (MARGIN_X + col1_w, cur_y + hdr_h)],
                    fill=(40, 74, 118),
                    width=2,
                )
                return cur_y + hdr_h

            y = _draw_table_header(dr, y)

            for idx, (param, val) in enumerate(specs):
                k_lines = _wrap_text(dr, param, f_td_k, col1_w - 2 * pad_x) or ["—"]
                v_lines = _wrap_text(dr, val, f_td_v, col2_w - 2 * pad_x) or ["—"]
                line_h = 31
                row_h = max(len(k_lines), len(v_lines)) * line_h + 2 * pad_y

                if y + row_h > FOOTER_TOP_Y - 30:
                    pages.append(pg)
                    pg, dr, y = _new_spec_page(is_continuation=True)
                    y = _draw_table_header(dr, y)

                row_bg = ROW_ALT if idx % 2 == 1 else WHITE
                dr.rectangle(
                    [MARGIN_X, y, PAGE_W - MARGIN_X, y + row_h],
                    fill=row_bg,
                    outline=BORDER,
                    width=1,
                )
                dr.line(
                    [(MARGIN_X + col1_w, y), (MARGIN_X + col1_w, y + row_h)],
                    fill=BORDER,
                    width=1,
                )

                ky = y + pad_y
                for kl in k_lines:
                    dr.text((MARGIN_X + pad_x, ky), kl, font=f_td_k, fill=NAVY_DARK)
                    ky += line_h

                vy = y + pad_y
                for vl in v_lines:
                    dr.text((MARGIN_X + col1_w + pad_x, vy), vl, font=f_td_v, fill=SLATE_900)
                    vy += line_h

                y += row_h

            y += 30

        # Standard Accessories & Notes box
        if accessories_notes:
            note_lines = _wrap_text(dr, accessories_notes, f_body, CONTENT_W - 56)
            box_h = 68 + max(1, len(note_lines)) * 33 + 22
            if y + box_h > FOOTER_TOP_Y - 24:
                pages.append(pg)
                pg, dr, y = _new_spec_page(is_continuation=True)

            dr.rounded_rectangle(
                [MARGIN_X, y, PAGE_W - MARGIN_X, y + box_h],
                radius=12,
                fill=GOLD_SOFT,
                outline=GOLD,
                width=2,
            )
            f_note_hdr = _get_font("bold", 22)
            dr.text((MARGIN_X + 26, y + 18), "STANDARD ACCESSORIES & NOTES", font=f_note_hdr, fill=NAVY)
            ny = y + 54
            for nl in note_lines:
                dr.text((MARGIN_X + 26, ny), nl, font=f_body, fill=SLATE_900)
                ny += 33

        pages.append(pg)

    # Stamp consistent footers with accurate "Page X of Y" on every page
    total_pages = len(pages)
    for idx, pg in enumerate(pages, start=1):
        _draw_page_watermark(pg)
        dr = ImageDraw.Draw(pg)
        _draw_footer(dr, data, idx, total_pages)

    # Serialize multi-page A4 PDF
    out_buf = io.BytesIO()
    pages[0].save(
        out_buf,
        format="PDF",
        resolution=200.0,
        save_all=True,
        append_images=pages[1:],
        title=f"{product_name} - HSMLE India",
        author=data.get("company_name") or "HSMLE India",
    )
    return out_buf.getvalue(), total_pages, std_product_im


def sanitize_catalogue_filename(name: str, model_number: str = "") -> str:
    """Convert product name / model into a clean uppercase PDF filename."""
    base = (name or model_number or "CUSTOM-CATALOGUE").strip().upper()
    slug = re.sub(r"[^A-Z0-9]+", "-", base).strip("-")
    if not slug:
        slug = "CUSTOM-CATALOGUE"
    return f"{slug[:90]}.pdf"
