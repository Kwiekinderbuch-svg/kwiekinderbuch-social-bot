# -*- coding: utf-8 -*-
"""
Flyer-Design-Engine fuer Instagram (4:5 = 1080x1350) und Pinterest (2:3 = 1000x1500).
Bleibt den Flyer-Farben (#5DA89F, #FAF3E3, #FBE99D, #FFFFFF) treu, variiert aber
bewusst zwischen 5 Layout-Familien, damit jeder Beitrag frisch wirkt.
"""
import math
import os
import random
import re
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from .knowledge import get_pdf_page_image, get_pdf_sample_images

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(REPO_ROOT, "assets")
MOCKUPS_DIR = os.path.join(ASSETS_DIR, "mockups")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")

LIFESTYLE_MOCKUPS = {
    "wood_desk": {
        "file": "wood_desk.jpg",
        "corners": [(114, 479), (734, 314), (985, 876), (303, 1074)],
        "dark_text": True,
        "head_top": 72,
    },
    "cozy_sofa": {
        "file": "cozy_sofa.jpg",
        "corners": [(226, 488), (750, 464), (832, 1009), (299, 1096)],
        "dark_text": True,
        "head_top": 64,
    },
    "kids_shelf": {
        "file": "kids_shelf.jpg",
        "corners": [(330, 461), (753, 458), (721, 938), (296, 906)],
        "dark_text": True,
        "head_top": 95,
    },
    "gift_flatlay": {
        "file": "gift_flatlay.jpg",
        "corners": [(199, 332), (882, 332), (883, 1021), (199, 1021)],
        "dark_text": True,
        "head_top": 64,
    },
}

# Farbpalette exakt aus Flyer, Visitenkarte & Instagram
MINT = (93, 168, 159)       # #5DA89F
MINT_DARK = (60, 125, 118)  # #3C7D76
MINT_LIGHT = (232, 244, 242)
CREAM = (250, 243, 227)     # #FAF3E3
YELLOW = (251, 233, 157)    # #FBE99D
WHITE = (255, 255, 255)
TEXT_DARK = (31, 58, 55)    # #1F3A37
TEXT_MUTED = (85, 112, 109)

LAYOUT_VARIANTS = (
    "raw_photo", "spread_open", "peek_quiz", "bento_grid", "typo_poster", "dialog_card",
    "grammar_editorial", "grammar_split", "steckbrief_card", "night_read", "clean_photo",
    "buy_gift", "warm_sun", "story_duo", "lifestyle_scene",
    "editorial", "polaroid", "magazine", "arc",
)

FOCUS_LAYOUT_POOLS = {
    "book_launch": (
        "launch_lifestyle", "launch_spotlight", "launch_split", "launch_editorial",
        "launch_night", "launch_bento", "launch_poster",
    ),
    "peek": (
        "spread_open", "peek_quiz", "raw_photo", "lifestyle_scene",
        "bento_grid", "typo_poster", "dialog_card",
    ),
    "grammar": (
        "grammar_editorial", "grammar_split", "dialog_card",
        "typo_poster", "steckbrief_card", "night_read", "lifestyle_scene",
    ),
    "buy": (
        "lifestyle_scene", "buy_gift", "warm_sun", "night_read",
        "bento_grid", "steckbrief_card", "raw_photo",
    ),
    "story": (
        "story_duo", "night_read", "bento_grid",
        "steckbrief_card", "clean_photo",
    ),
    "wip": (
        "wip_studio", "wip_strip", "wip_checklist",
        "wip_bento", "wip_night",
    ),
    "story_kevin": (
        "portrait_card", "portrait_split", "portrait_night",
        "portrait_desk", "portrait_bento",
    ),
    "story_jan": (
        "portrait_card", "portrait_split", "portrait_night",
        "portrait_desk", "portrait_bento",
    ),
}

LAYOUT_FAMILIES = {
    "raw_photo": "pure_photo",
    "clean_photo": "photo_native",
    "lifestyle_scene": "lifestyle",
    "launch_lifestyle": "lifestyle",
    "editorial": "photo_native",
    "magazine": "photo_native",
    "spread_open": "book_spread",
    "peek_quiz": "quiz_visual",
    "bento_grid": "bento",
    "typo_poster": "typo_poster",
    "dialog_card": "dialog",
    "grammar_editorial": "typo_card",
    "grammar_split": "split_horizontal",
    "steckbrief_card": "steckbrief",
    "night_read": "night",
    "buy_gift": "gift_3d",
    "warm_sun": "warm_sun",
    "story_duo": "editorial_story",
    "polaroid": "flyer_card",
    "arc": "flyer_card",
    "launch_spotlight": "launch_spotlight",
    "launch_split": "launch_split",
    "launch_editorial": "launch_editorial",
    "launch_night": "night",
    "launch_bento": "bento",
    "launch_poster": "typo_poster",
    "wip_studio": "wip_studio",
    "wip_strip": "wip_strip",
    "wip_checklist": "steckbrief",
    "wip_bento": "bento",
    "wip_night": "night",
    "portrait_card": "portrait_card",
    "portrait_split": "portrait_split",
    "portrait_night": "night",
    "portrait_desk": "steckbrief",
    "portrait_bento": "bento",
}

# Helligkeits-/Farbton-Gruppe fuer sichtbaren Rhythmus im Instagram-Profilgrid
LAYOUT_TONES = {
    "raw_photo": "photo",
    "clean_photo": "photo",
    "lifestyle_scene": "photo",
    "launch_lifestyle": "photo",
    "launch_spotlight": "accent",
    "launch_split": "accent",
    "launch_editorial": "light",
    "launch_night": "dark",
    "launch_bento": "grid",
    "launch_poster": "light",
    "spread_open": "light",
    "peek_quiz": "light",
    "bento_grid": "grid",
    "typo_poster": "light",
    "dialog_card": "accent",
    "grammar_editorial": "light",
    "grammar_split": "photo",
    "steckbrief_card": "light",
    "night_read": "dark",
    "buy_gift": "light",
    "warm_sun": "light",
    "story_duo": "accent",
    "wip_studio": "light",
    "wip_strip": "grid",
    "wip_checklist": "light",
    "wip_bento": "grid",
    "wip_night": "dark",
    "portrait_card": "accent",
    "portrait_split": "photo",
    "portrait_night": "dark",
    "portrait_desk": "light",
    "portrait_bento": "grid",
}

STORY_MODE_LAYOUT_POOLS = {
    "erklären": (
        "story_3satz_example", "story_3satz_infographic", "story_dialog_bubble",
        "story_night_read", "story_typo_poster", "story_lifestyle", "story_quote_note",
    ),
    "vorstellen": (
        "story_quote_note", "story_night_read", "story_bento",
        "story_steckbrief", "polaroid", "clean_photo",
    ),
    "einblick": (
        "story_lifestyle", "spread_open", "story_bento", "story_typo_poster",
        "story_night_read", "warm_sun", "clean_photo",
    ),
    "mitmachen": (
        "story_quiz_full", "story_dialog_bubble", "story_bento",
        "story_typo_poster", "story_night_read", "spread_open",
    ),
    "anwerben": (
        "story_lifestyle", "story_steckbrief", "story_night_read", "story_bento",
        "warm_sun", "mint", "arc", "clean_photo",
    ),
}

STORY_LAYOUT_TONES = {
    "story_lifestyle": "photo",
    "story_3satz_example": "light",
    "story_3satz_infographic": "accent",
    "story_dialog_bubble": "light",
    "story_night_read": "dark",
    "story_bento": "grid",
    "story_typo_poster": "light",
    "story_steckbrief": "light",
    "story_quiz_full": "light",
    "story_quote_note": "light",
    "clean_photo": "photo",
    "warm_sun": "light",
    "spread_open": "light",
    "arc": "accent",
    "polaroid": "light",
    "mint": "accent",
    "clean": "light",
}

BOOK_PALETTES = {
    "tiere": {
        "accent": (88, 146, 108),       # Warmes Salbei-Waldgruen
        "accent_dark": (50, 92, 65),
        "accent_light": (232, 243, 234),
        "soft_bg": (248, 243, 229),     # Natur-Sand
        "highlight": (249, 226, 145),
    },
    "berufe": {
        "accent": (206, 109, 76),       # Warmes Terrakotta-Apricot
        "accent_dark": (142, 66, 42),
        "accent_light": (251, 236, 230),
        "soft_bg": (251, 244, 236),     # Helles Papier-Creme
        "highlight": (252, 230, 152),
    },
    "fahrzeuge": {
        "accent": (72, 134, 194),       # Klares Baustellen-/Himmelblau
        "accent_dark": (40, 84, 132),
        "accent_light": (231, 241, 252),
        "soft_bg": (246, 244, 237),     # Warmes Hellgrau-Creme
        "highlight": (252, 224, 118),
    },
    "default": {
        "accent": MINT,
        "accent_dark": MINT_DARK,
        "accent_light": MINT_LIGHT,
        "soft_bg": CREAM,
        "highlight": YELLOW,
    },
}


def _theme_palette(book: Optional[Dict], abc_sample: Optional[Dict] = None) -> Dict[str, Tuple[int, int, int]]:
    bk = _infer_book_key(book, abc_sample)
    if bk in BOOK_PALETTES:
        return BOOK_PALETTES[bk]
    return BOOK_PALETTES["default"]

LETTER_RGB = {
    "A": (254, 0, 0), "B": (0, 117, 254), "C": (212, 175, 0), "D": (55, 117, 28),
    "E": (235, 170, 0), "F": (153, 0, 254), "G": (0, 190, 0), "H": (254, 118, 0),
    "J": (0, 193, 180), "K": (130, 130, 130), "L": (70, 150, 230), "M": (254, 153, 0),
    "N": (151, 0, 0), "O": (16, 85, 203), "Q": (165, 120, 185), "R": (0, 0, 254),
    "S": (0, 185, 170), "T": (220, 0, 220), "U": (150, 120, 240), "W": (110, 170, 90),
    "Z": (74, 134, 232),
}


def _normalize_layout_name(name: str) -> str:
    n = (name or "").strip()
    for suf in ("_kevin", "_jan"):
        if n.endswith(suf):
            return n[: -len(suf)]
    return n


def pick_layout_for_focus(
    focus: str,
    layout: Optional[str] = None,
    exclude: Optional[List[str]] = None,
) -> str:
    """Waehlt eine zum Fokus passende Design-Variante mit erzwungenem Struktur- & Helligkeitswechsel."""
    pool = list(FOCUS_LAYOUT_POOLS.get(focus) or LAYOUT_VARIANTS)
    if layout and (layout in pool or layout in LAYOUT_VARIANTS):
        return layout
    excl = [_normalize_layout_name(x) for x in (exclude or []) if x]
    fresh = [l for l in pool if l not in excl]
    candidates = fresh or pool
    if excl:
        last = excl[-1]
        last_fam = LAYOUT_FAMILIES.get(last)
        last_tone = LAYOUT_TONES.get(last)
        best = [
            l for l in candidates
            if LAYOUT_FAMILIES.get(l) != last_fam and LAYOUT_TONES.get(l) != last_tone
        ]
        if best:
            return random.choice(best)
        diff_fam = [l for l in candidates if LAYOUT_FAMILIES.get(l) != last_fam]
        if diff_fam:
            return random.choice(diff_fam)
        diff_tone = [l for l in candidates if LAYOUT_TONES.get(l) != last_tone]
        if diff_tone:
            return random.choice(diff_tone)
    return random.choice(candidates)


def pick_story_layout(
    story_mode: str = "",
    layout: Optional[str] = None,
    exclude: Optional[List[str]] = None,
) -> str:
    """Waehlt ein Story-Layout passend zum Story-Modus mit Abwechslung bei Helligkeit & Stil."""
    all_story = tuple(STORY_LAYOUT_TONES.keys())
    pool = list(STORY_MODE_LAYOUT_POOLS.get(story_mode) or all_story)
    if layout and layout in all_story:
        return layout
    excl = [x for x in (exclude or []) if x]
    fresh = [l for l in pool if l not in excl] or pool
    if excl:
        last = excl[-1]
        last_tone = STORY_LAYOUT_TONES.get(last)
        diff_tone = [l for l in fresh if STORY_LAYOUT_TONES.get(l) != last_tone]
        if diff_tone:
            return random.choice(diff_tone)
    return random.choice(fresh)


def pick_layout(layout: Optional[str] = None, exclude: Optional[List[str]] = None) -> str:
    return pick_layout_for_focus("default", layout=layout, exclude=exclude)


def _cover_path_for_book(book: Optional[Dict]) -> str:
    if (book or {}).get("is_custom"):
        return ""
    short = ((book or {}).get("short_name") or "").lower()
    if "fahrzeuge" in short:
        return os.path.join(ASSETS_DIR, "cover_fahrzeuge.jpg")
    if "berufe" in short:
        return os.path.join(ASSETS_DIR, "cover_berufe.jpg")
    return os.path.join(ASSETS_DIR, "cover_tiere.jpg")


def _paste_book_or_custom_mockup(
    canvas: Image.Image,
    book: Dict,
    photo_path: str,
    center: Tuple[int, int],
    img_size: Tuple[int, int],
    angle: float,
    border: int = 18,
    radius: int = 24,
) -> None:
    cov = _cover_path_for_book(book)
    if cov and os.path.exists(cov):
        _paste_tilted_card_image(canvas, cov, center=center, img_size=img_size, angle=angle, border=border, bottom_extra=0, radius=radius)
        return
    # Dynamisches Mockup-Cover fuer ein neu eingetragenes Thema (z. B. Dinosaurier)
    iw, ih = img_size
    mock = Image.new("RGBA", (iw, ih), CREAM + (255,))
    _paste_photo_rounded(mock, photo_path, (0, 0, iw, ih), radius=12)
    md = ImageDraw.Draw(mock)
    md.rounded_rectangle((36, 22, iw - 36, 92), radius=18, fill=CREAM + (225,), outline=TEXT_DARK + (255,), width=4)
    f_top = _load_font("display", 34, "Bold")
    t1 = "K wie Kinderbuch"
    tb1 = md.textbbox((0, 0), t1, font=f_top)
    md.text(((iw - (tb1[2] - tb1[0])) // 2, 36), t1, font=f_top, fill=TEXT_DARK + (255,))
    topic = (book.get("short_name") or "Neues Thema")[:22]
    md.rounded_rectangle((56, ih - 94, iw - 56, ih - 24), radius=18, fill=CREAM + (230,), outline=TEXT_DARK + (255,), width=4)
    f_bot = _load_font("display", 34, "Bold")
    tb2 = md.textbbox((0, 0), topic, font=f_bot)
    md.text(((iw - (tb2[2] - tb2[0])) // 2, ih - 80), topic, font=f_bot, fill=TEXT_DARK + (255,))
    cw, ch = iw + border * 2, ih + border * 2
    card = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((24, 28, 24 + cw, 28 + ch), radius=radius, fill=(31, 58, 55, 55))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    card.alpha_composite(sh)
    ImageDraw.Draw(card).rounded_rectangle((20, 20, 20 + cw, 20 + ch), radius=radius, fill=WHITE + (255,))
    card.paste(mock, (20 + border, 20 + border))
    rotated = card.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(rotated, (center[0] - rotated.width // 2, center[1] - rotated.height // 2))


def _load_font(family: str, size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont:
    font_map = {
        "display": "Fredoka-Bold.ttf",
        "body": "Nunito-Bold.ttf",
        "serif": "Fraunces-Bold.ttf",
        "hand": "Caveat-Bold.ttf",
    }
    fname = font_map.get(family, "Nunito-Bold.ttf")
    fpath = os.path.join(FONTS_DIR, fname)
    if os.path.exists(fpath):
        f = ImageFont.truetype(fpath, size)
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
        return f
    for fallback in ["arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(fallback, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_w: int) -> List[str]:
    words = (text or "").split()
    lines: List[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), cand, font=font)
        if bbox[2] - bbox[0] <= max_w:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _draw_rounded_card(
    canvas: Image.Image,
    box: Tuple[int, int, int, int],
    radius: int = 34,
    fill: Tuple[int, int, int] = WHITE,
    outline: Optional[Tuple[int, int, int]] = None,
    outline_w: int = 0,
    shadow: bool = True,
) -> None:
    x1, y1, x2, y2 = box
    if shadow:
        sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.rounded_rectangle((x1 + 4, y1 + 10, x2 + 4, y2 + 12), radius=radius, fill=(31, 58, 55, 42))
        sh = sh.filter(ImageFilter.GaussianBlur(10))
        canvas.alpha_composite(sh)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle(
        box,
        radius=radius,
        fill=fill + (255,),
        outline=(outline + (255,)) if outline else None,
        width=outline_w,
    )


def _paste_photo_rounded(
    canvas: Image.Image,
    img_path: str,
    box: Tuple[int, int, int, int],
    radius: int = 28,
) -> None:
    x1, y1, x2, y2 = box
    tw, th = x2 - x1, y2 - y1
    im = Image.open(img_path)
    im = ImageOps.exif_transpose(im).convert("RGBA")
    fitted = ImageOps.fit(im, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, tw, th), radius=radius, fill=255)
    canvas.paste(fitted, (x1, y1), mask)


def _paste_tilted_card_image(
    canvas: Image.Image,
    img_path: str,
    center: Tuple[int, int],
    img_size: Tuple[int, int],
    angle: float,
    border: int = 22,
    bottom_extra: int = 22,
    radius: int = 18,
) -> None:
    iw, ih = img_size
    cw, ch = iw + border * 2, ih + border * 2 + bottom_extra
    card = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
    # Schatten
    sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((24, 28, 24 + cw, 28 + ch), radius=radius, fill=(31, 58, 55, 55))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    card.alpha_composite(sh)
    # Weisser Polaroid-/Rahmen-Koerper
    ImageDraw.Draw(card).rounded_rectangle((20, 20, 20 + cw, 20 + ch), radius=radius, fill=WHITE + (255,))
    _paste_photo_rounded(card, img_path, (20 + border, 20 + border, 20 + border + iw, 20 + border + ih), radius=max(8, radius - 8))
    rotated = card.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(rotated, (center[0] - rotated.width // 2, center[1] - rotated.height // 2))


def _paste_logo(canvas: Image.Image, center_x: int, top_y: int, max_h: int = 92) -> int:
    logo_p = os.path.join(ASSETS_DIR, "logo_transparent.png")
    if not os.path.exists(logo_p):
        return top_y
    logo = Image.open(logo_p).convert("RGBA")
    bbox = logo.getbbox()
    if bbox:
        logo = logo.crop(bbox)
    ratio = max_h / logo.height
    lw, lh = int(logo.width * ratio), int(logo.height * ratio)
    logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
    canvas.alpha_composite(logo, (center_x - lw // 2, top_y))
    return top_y + lh


def _draw_pill(
    canvas: Image.Image,
    center_x: int,
    top_y: int,
    text: str,
    fill: Tuple[int, int, int] = YELLOW,
    text_color: Tuple[int, int, int] = TEXT_DARK,
    font_size: int = 26,
    pad_x: int = 28,
    pad_y: int = 12,
    left_x: Optional[int] = None,
) -> int:
    d = ImageDraw.Draw(canvas)
    font = _load_font("body", font_size, "ExtraBold")
    tb = d.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    pw, ph = tw + pad_x * 2, th + pad_y * 2
    x1 = left_x if left_x is not None else (center_x - pw // 2)
    y1 = top_y
    d.rounded_rectangle((x1, y1, x1 + pw, y1 + ph), radius=ph // 2, fill=fill + (255,))
    d.text((x1 + pad_x, y1 + pad_y - tb[1]), text, font=font, fill=text_color + (255,))
    return y1 + ph


def _launch_eyebrow(badge: str) -> str:
    txt = (badge or "").strip().upper()
    if any(k in txt for k in ("NEUERSCHEINUNG", "NEUVERÖFFENTLICHUNG", "NEUES BUCH", "NEU ERSCHIENEN", "NEUVORSTELLUNG")):
        return txt
    return f"NEUERSCHEINUNG · {txt}" if txt else "NEUERSCHEINUNG · NEUES BUCH"


def _draw_flyer_bg(W: int, H: int, mode: str = "cream_dots") -> Image.Image:
    if mode == "mint_full":
        canvas = Image.new("RGBA", (W, H), MINT + (255,))
        d = ImageDraw.Draw(canvas)
        d.ellipse((-160, -160, 260, 260), fill=(115, 186, 177, 255))
        d.ellipse((W - 220, H - 240, W + 140, H + 120), fill=MINT_DARK + (90,))
        return canvas

    canvas = Image.new("RGBA", (W, H), CREAM + (255,))
    d = ImageDraw.Draw(canvas)
    if mode == "mint_arc":
        arc_h = int(H * 0.34)
        d.rectangle((0, 0, W, arc_h), fill=MINT + (255,))
        d.ellipse((-int(W * 0.15), arc_h - 90, int(W * 1.15), arc_h + 110), fill=CREAM + (255,))
    elif mode == "visitenkarte":
        # Spielerische Kreise in Gelb & Mint-Hell wie Visitenkarte
        d.ellipse((-110, -110, 260, 260), fill=YELLOW + (210,))
        d.ellipse((W - 220, 120, W + 100, 440), fill=MINT_LIGHT + (255,))
        d.ellipse((-80, H - 300, 200, H - 20), fill=MINT_LIGHT + (255,))
        d.ellipse((W - 180, H - 220, W + 90, H + 50), fill=YELLOW + (190,))
    else:
        d.ellipse((-120, -140, 260, 240), fill=YELLOW + (180,))
        d.ellipse((W - 220, H - 220, W + 120, H + 120), fill=MINT_LIGHT + (255,))
    return canvas


def _draw_footer_brand(canvas: Image.Image, W: int, H: int, page_label: str = "", light_text: bool = False) -> None:
    d = ImageDraw.Draw(canvas)
    f_handle = _load_font("body", 24, "Bold")
    col_l = WHITE if light_text else MINT_DARK
    col_r = YELLOW if light_text else TEXT_MUTED
    d.text((64, H - 68), "@k_wie_kinderbuch", font=f_handle, fill=col_l + (255,))
    if page_label:
        tb = d.textbbox((0, 0), page_label, font=f_handle)
        d.text((W - 64 - (tb[2] - tb[0]), H - 68), page_label, font=f_handle, fill=col_r + (255,))


def _split_three_sentences(text: str) -> List[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", clean) if p.strip()]
    return parts[:3]


def _three_sentence_labels(book_key: str) -> List[str]:
    if (book_key or "").lower() == "berufe":
        return ["1. BERUF IM PLURAL", "2. PRONOMEN", "3. ARBEITSORT"]
    return ["1. ARTIKEL + SINGULAR", "2. PRONOMEN", "3. PLURAL / BESONDERHEIT"]


def _draw_night_bg(W: int, H: int) -> Image.Image:
    """Dunkler Abend-/Vorlese-Hintergrund (Tiefes Wald-Nachtblau mit Mondsichel & Sternen)."""
    night_top = (20, 40, 52)
    night_bot = (29, 58, 68)
    canvas = Image.new("RGBA", (W, H), night_top + (255,))
    d = ImageDraw.Draw(canvas)
    for y in range(0, H, 6):
        t = y / float(H)
        col = tuple(int(night_top[i] * (1 - t) + night_bot[i] * t) for i in range(3)) + (255,)
        d.rectangle((0, y, W, y + 6), fill=col)
    # Dezente Mondsichel oben rechts (genug Abstand zur Headline links)
    mx, my = W - 114, 102
    d.ellipse((mx - 44, my - 44, mx + 44, my + 44), fill=(250, 224, 132, 235))
    d.ellipse((mx - 20, my - 56, mx + 60, my + 24), fill=night_top + (255,))
    # Feine Abendsterne
    for sx, sy, sr in [(110, 140, 5), (240, 92, 4), (W - 290, 95, 4), (92, H - 220, 5), (W - 110, H - 240, 4)]:
        d.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=(250, 224, 132, 165))
    return canvas


def _render_night_canvas(
    photo_path: str,
    badge: str,
    headline: str,
    subline: str,
    book: Optional[Dict],
    page_label: str = "",
    cta_pill: Optional[str] = None,
    abc_sample: Optional[Dict[str, str]] = None,
    show_3d_book: bool = False,
    hand_note: str = "",
    eyebrow_pill: bool = False,
) -> Image.Image:
    """Dunkle Abend-Vorlese-Buehne (4:5 = 1080x1350)."""
    W, H = 1080, 1350
    pal = _theme_palette(book, abc_sample)
    acc, hi = pal["accent"], pal["highlight"]
    canvas = _draw_night_bg(W, H)
    d = ImageDraw.Draw(canvas)

    eye_txt = (badge or "ABEND-VORLESEZEIT").upper()
    if eyebrow_pill:
        y = _draw_pill(canvas, 0, 54, eye_txt, fill=hi, text_color=TEXT_DARK, font_size=21, pad_x=22, pad_y=7, left_x=68) + 14
    else:
        f_eye = _load_font("body", 23, "ExtraBold")
        d.text((68, 66), eye_txt, font=f_eye, fill=hi + (255,))
        y = 114
    f_ser = _load_font("serif", 52, "Bold")
    for ln in _wrap_text(d, headline, f_ser, W - 310)[:2]:
        d.text((68, y), ln, font=f_ser, fill=WHITE + (255,))
        y += 64

    if show_3d_book:
        _paste_3d_book_mockup(canvas, book or {}, photo_path, center=(W // 2, 610), img_size=(500, 500), angle=-3.0)
        if os.path.exists(photo_path):
            _paste_circle_photo(canvas, photo_path, center=(835, 760), diameter=270, border_color=WHITE, border_w=10)
        b1, b2 = _band_badge_lines(book)
        _draw_starburst_badge(canvas, 225, 375, 72, b1, b2)
    else:
        frame_top = max(y + 32, 275)
        frame_bot = 955
        _draw_rounded_card(canvas, (72, frame_top, W - 72, frame_bot), radius=34, fill=(38, 72, 82), outline=hi, outline_w=5)
        _paste_photo_rounded(canvas, photo_path, (90, frame_top + 18, W - 90, frame_bot - 18), radius=24)
        _paste_3d_book_mockup(canvas, book or {}, photo_path, center=(W - 195, frame_bot - 85), img_size=(220, 220), angle=5.0)

    if hand_note:
        d.text((76, 985), hand_note, font=_load_font("hand", 46, "Bold"), fill=hi + (255,))
        sy = 1052
    else:
        sy = 995
    f_sub = _load_font("body", 28, "SemiBold")
    for ln in _wrap_text(d, subline, f_sub, W - 150)[:2]:
        d.text((76, sy), ln, font=f_sub, fill=(228, 240, 236, 255))
        sy += 38
    if cta_pill:
        _draw_pill(canvas, W // 2, 1175, cta_pill, fill=hi, text_color=TEXT_DARK, font_size=24, pad_x=28, pad_y=12)
    _draw_footer_brand(canvas, W, H, page_label, light_text=True)
    return canvas


def _render_bento_canvas(
    photo_path: str,
    badge: str,
    headline: str,
    subline: str,
    book: Optional[Dict],
    page_label: str = "",
    cta_pill: Optional[str] = None,
    abc_sample: Optional[Dict[str, str]] = None,
    stat_big: str = "52",
    stat_small: str = "ABC-Seiten",
    hand_note: str = "",
    eyebrow_pill: bool = False,
) -> Image.Image:
    """Modernes 4-Kachel-Bento-Raster (4:5 = 1080x1350)."""
    W, H = 1080, 1350
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]
    canvas = Image.new("RGBA", (W, H), (244, 242, 236, 255))
    d = ImageDraw.Draw(canvas)

    if eyebrow_pill:
        y = _draw_pill(canvas, 0, 42, badge.upper(), fill=acc, text_color=WHITE, font_size=20, pad_x=20, pad_y=6, left_x=60) + 12
    else:
        f_eye = _load_font("body", 22, "ExtraBold")
        d.text((60, 48), badge.upper(), font=f_eye, fill=acc_d + (255,))
        y = 84
    f_h = _load_font("display", 48, "Bold")
    for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
        d.text((60, y), ln, font=f_h, fill=TEXT_DARK + (255,))
        y += 56

    grid_top = max(y + 22, 224)
    # Kachel 1 (links gross): Foto / Cutout
    t1 = (58, grid_top, 596, 895)
    _draw_rounded_card(canvas, t1, radius=30, fill=WHITE)
    _paste_photo_rounded(canvas, photo_path, (t1[0] + 12, t1[1] + 12, t1[2] - 12, t1[3] - 12), radius=22)

    # Kachel 2 (oben rechts): Farb-Fakt-Box
    t2 = (618, grid_top, W - 58, grid_top + 280)
    _draw_rounded_card(canvas, t2, radius=30, fill=acc)
    d = ImageDraw.Draw(canvas)
    f_num = _load_font("display", 96, "Bold")
    tb_n = d.textbbox((0, 0), stat_big, font=f_num)
    cx_r = (t2[0] + t2[2]) // 2
    d.text((cx_r - (tb_n[2] - tb_n[0]) // 2, t2[1] + 38), stat_big, font=f_num, fill=hi + (255,))
    f_sm = _load_font("body", 26, "ExtraBold")
    for idx, ln in enumerate(_wrap_text(d, stat_small, f_sm, t2[2] - t2[0] - 44)[:2]):
        tb_s = d.textbbox((0, 0), ln, font=f_sm)
        d.text((cx_r - (tb_s[2] - tb_s[0]) // 2, t2[1] + 165 + idx * 32), ln, font=f_sm, fill=WHITE + (255,))

    # Kachel 3 (Mitte rechts): PDF-Mini-Galerie oder 3D-Buch
    t3 = (618, grid_top + 302, W - 58, 895)
    _draw_rounded_card(canvas, t3, radius=30, fill=WHITE)
    bkey = _infer_book_key(book, abc_sample)
    gal = get_pdf_sample_images(bkey, count=4) if bkey else []
    if gal and stat_big not in ("BAND 1", "BAND 2", "BAND 3", "NEU!"):
        _paste_pdf_sample_grid(canvas, gal, (t3[0] + 18, t3[1] + 18, t3[2] - 18, t3[3] - 18), gap=12, radius=16)
    else:
        _paste_3d_book_mockup(canvas, book or {}, photo_path, center=(cx_r, (t3[1] + t3[3]) // 2), img_size=(310, 310), angle=3.5)

    # Kachel 4 (unten breit): Fazit / Handschrift + CTA
    t4 = (58, 918, W - 58, 1218)
    _draw_rounded_card(canvas, t4, radius=30, fill=sbg, outline=acc_l, outline_w=3)
    d = ImageDraw.Draw(canvas)
    if hand_note:
        d.text((92, 944), hand_note, font=_load_font("hand", 42, "Bold"), fill=acc_d + (255,))
        sy = 1002
    else:
        sy = 955
    f_sub = _load_font("body", 28, "Bold")
    for ln in _wrap_text(d, subline, f_sub, W - 200)[:2]:
        d.text((92, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
        sy += 38
    if cta_pill:
        _draw_pill(canvas, W // 2, 1142, cta_pill, fill=acc, text_color=WHITE, font_size=24, pad_x=28, pad_y=12)

    _draw_footer_brand(canvas, W, H, page_label)
    return canvas


def _render_typo_poster_canvas(
    photo_path: str,
    badge: str,
    headline: str,
    subline: str,
    book: Optional[Dict],
    page_label: str = "",
    cta_pill: Optional[str] = None,
    abc_sample: Optional[Dict[str, str]] = None,
    big_glyph: Optional[str] = None,
    show_3d_book: bool = False,
    eyebrow_pill: bool = False,
) -> Image.Image:
    """Plakatives Typo-Poster mit riesigem Wasserzeichen-Buchstaben (4:5 = 1080x1350)."""
    W, H = 1080, 1350
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]
    canvas = Image.new("RGBA", (W, H), (251, 248, 240, 255))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, W, 20), fill=acc + (255,))
    d.rectangle((0, 0, 24, H), fill=acc_d + (255,))

    glyph = (big_glyph or (abc_sample or {}).get("letter") or "K").upper()[:1]
    l_rgb = LETTER_RGB.get(glyph, acc)
    if show_3d_book:
        f_gig = _load_font("display", 620, "Bold")
        over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(over).text((680, 175), glyph, font=f_gig, fill=l_rgb + (18,))
    else:
        f_gig = _load_font("display", 780, "Bold")
        over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(over).text((515, 220), glyph, font=f_gig, fill=l_rgb + (34,))
    canvas.alpha_composite(over)
    d = ImageDraw.Draw(canvas)

    if eyebrow_pill:
        y = _draw_pill(canvas, 0, 62, badge.upper(), fill=acc, text_color=WHITE, font_size=22, pad_x=24, pad_y=8, left_x=76) + 16
    else:
        f_eye = _load_font("body", 24, "ExtraBold")
        d.text((76, 74), badge.upper(), font=f_eye, fill=acc_d + (255,))
        y = 128
    f_ser = _load_font("serif", 64, "Bold")
    for ln in _wrap_text(d, headline, f_ser, W - 160)[:3]:
        d.text((76, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
        y += 76
    d.line([(76, y + 20), (360, y + 20)], fill=acc + (255,), width=7)

    # Linker Typo-Block + rechtes schraeges Buch/Foto
    text_top = max(y + 68, 495)
    f_hand = _load_font("hand", 46, "Bold")
    abc_w = (abc_sample or {}).get("word")
    abc_l = (abc_sample or {}).get("letter")
    if abc_w and abc_l and (big_glyph is None or abc_l.upper() == glyph):
        lbl_hint = f"{abc_l.upper()} wie {abc_w}"
    elif glyph == "K":
        lbl_hint = "K wie Kinderbuch"
    else:
        lbl_hint = "Von A bis Z gedacht"
    d.text((76, text_top), lbl_hint, font=f_hand, fill=acc_d + (255,))
    f_sub = _load_font("body", 30, "SemiBold")
    sy = text_top + 68
    for ln in _wrap_text(d, subline, f_sub, 470)[:4]:
        d.text((76, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
        sy += 42
    if cta_pill:
        _draw_pill(canvas, 255, min(sy + 72, 1140), cta_pill, fill=acc, text_color=WHITE, font_size=24, pad_x=28, pad_y=12)

    if show_3d_book:
        _paste_3d_book_mockup(canvas, book or {}, photo_path, center=(755, 840), img_size=(430, 430), angle=-4.0)
        b1, b2 = _band_badge_lines(book)
        _draw_starburst_badge(canvas, 962, 608, 64, b1, b2)
    else:
        pdf_m = _resolve_pdf_page(book, abc_sample) if (abc_sample or {}).get("is_page_matched") else None
        img_p = pdf_m if (pdf_m and os.path.exists(pdf_m)) else photo_path
        _paste_tilted_card_image(canvas, img_p, center=(785, 825), img_size=(430, 500), angle=3.0, border=20, bottom_extra=28, radius=22)

    _draw_footer_brand(canvas, W, H, page_label)
    return canvas


def _render_dialog_canvas(
    photo_path: str,
    badge: str,
    headline: str,
    subline: str,
    book: Optional[Dict],
    page_label: str = "",
    abc_sample: Optional[Dict[str, str]] = None,
) -> Image.Image:
    """Dialog- & Sprechblasen-Karte (4:5 = 1080x1350)."""
    W, H = 1080, 1350
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]
    canvas = Image.new("RGBA", (W, H), acc + (255,))
    d = ImageDraw.Draw(canvas)

    f_eye = _load_font("body", 23, "ExtraBold")
    tb_e = d.textbbox((0, 0), badge.upper(), font=f_eye)
    d.text(((W - (tb_e[2] - tb_e[0])) // 2, 54), badge.upper(), font=f_eye, fill=hi + (255,))
    f_h = _load_font("display", 52, "Bold")
    y = 100
    for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_h)
        d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
        y += 62

    abc = abc_sample or {}
    word = abc.get("word") or "Kinderbuch"
    ltr = abc.get("letter") or "A"
    sents = _split_three_sentences(abc.get("text", ""))
    q_bubble = (abc.get("task") or f"Schau mal: Was entdeckst du bei {ltr} wie {word}?").strip()
    a_bubble = sents[0] if sents else (subline or "Ruhige 3-Satz-Struktur + bunte Bilder zum Mitsprechen.")

    # Blase 1 (links weiss)
    b1_box = (72, 275, W - 180, 520)
    _draw_rounded_card(canvas, b1_box, radius=32, fill=WHITE)
    d = ImageDraw.Draw(canvas)
    d.polygon([(130, 520), (175, 520), (120, 560)], fill=WHITE + (255,))
    d.text((106, 304), "MITMACH-IMPULS:", font=_load_font("body", 21, "ExtraBold"), fill=acc_d + (255,))
    f_b = _load_font("body", 32, "Bold")
    by = 344
    for ln in _wrap_text(d, f"„{q_bubble}“", f_b, b1_box[2] - b1_box[0] - 68)[:3]:
        d.text((106, by), ln, font=f_b, fill=TEXT_DARK + (255,))
        by += 42

    # Blase 2 (rechts buttergelb)
    b2_box = (180, 575, W - 72, 820)
    _draw_rounded_card(canvas, b2_box, radius=32, fill=hi)
    d = ImageDraw.Draw(canvas)
    d.polygon([(W - 175, 820), (W - 130, 820), (W - 120, 860)], fill=hi + (255,))
    d.text((214, 604), f"BUCHSEITE {ltr} WIE {word.upper()}:", font=_load_font("body", 21, "ExtraBold"), fill=acc_d + (255,))
    by2 = 644
    for ln in _wrap_text(d, f"„{a_bubble}“", f_b, b2_box[2] - b2_box[0] - 68)[:3]:
        d.text((214, by2), ln, font=f_b, fill=TEXT_DARK + (255,))
        by2 += 42

    # Unten links PDF/Foto-Kreis + 3D-Buch + Merksatz
    pdf_m = _resolve_pdf_page(book, abc)
    circle_img = pdf_m if (pdf_m and os.path.exists(pdf_m)) else photo_path
    _paste_circle_photo(canvas, circle_img, center=(225, 1045), diameter=265, border_color=WHITE, border_w=10)
    _paste_3d_book_mockup(canvas, book or {}, photo_path, center=(870, 1055), img_size=(255, 255), angle=4.5)
    f_hand = _load_font("hand", 37, "Bold")
    d.text((380, 972), "Sprechen & entdecken!", font=f_hand, fill=hi + (255,))
    f_sub = _load_font("body", 26, "SemiBold")
    sy = 1028
    for ln in _wrap_text(d, subline or "52 ABC-Seiten für gemeinsame Vorlesemomente.", f_sub, 335)[:3]:
        d.text((380, sy), ln, font=f_sub, fill=WHITE + (255,))
        sy += 34

    _draw_footer_brand(canvas, W, H, page_label, light_text=True)
    return canvas


def _render_steckbrief_canvas(
    photo_path: str,
    badge: str,
    headline: str,
    subline: str,
    bullets: List[str],
    book: Optional[Dict],
    page_label: str = "",
    hand_note: str = "",
) -> Image.Image:
    """Klarer Editorial-Steckbrief / Checkliste mit linker Farbsaeule (4:5 = 1080x1350)."""
    W, H = 1080, 1350
    pal = _theme_palette(book)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]
    canvas = Image.new("RGBA", (W, H), (253, 251, 247, 255))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, 32, H), fill=acc + (255,))
    d.rectangle((32, 0, 40, H), fill=hi + (255,))

    f_eye = _load_font("body", 24, "ExtraBold")
    d.text((88, 68), badge.upper(), font=f_eye, fill=acc_d + (255,))
    f_ser = _load_font("serif", 54, "Bold")
    y = 114
    for ln in _wrap_text(d, headline, f_ser, W - 160)[:2]:
        d.text((88, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
        y += 66
    d.line([(88, y + 18), (W - 88, y + 18)], fill=acc_l + (255,), width=4)

    cy = max(y + 52, 310)
    for item in bullets[:4]:
        _draw_rounded_card(canvas, (88, cy, W - 88, cy + 114), radius=24, fill=sbg, shadow=False, outline=acc_l, outline_w=3)
        d = ImageDraw.Draw(canvas)
        d.ellipse((116, cy + 34, 162, cy + 80), fill=acc + (255,))
        d.line([(128, cy + 58), (137, cy + 68), (151, cy + 48)], fill=WHITE + (255,), width=5)
        f_it = _load_font("body", 27, "Bold")
        lns = _wrap_text(d, item, f_it, W - 300)[:2]
        ty = cy + (39 if len(lns) == 1 else 23)
        for ln in lns:
            d.text((184, ty), ln, font=f_it, fill=TEXT_DARK + (255,))
            ty += 34
        cy += 136

    # Unten links Fazit + Handschrift, rechts Mini-Foto + 3D-Buch
    _paste_photo_rounded(canvas, photo_path, (88, 905, 420, 1210), radius=24)
    _paste_3d_book_mockup(canvas, book or {}, photo_path, center=(400, 1145), img_size=(190, 190), angle=5.0)
    if hand_note:
        d.text((515, 935), hand_note, font=_load_font("hand", 46, "Bold"), fill=acc_d + (255,))
    f_sub = _load_font("body", 27, "SemiBold")
    sy = 1008 if hand_note else 945
    for ln in _wrap_text(d, subline, f_sub, W - 575)[:4]:
        d.text((515, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
        sy += 38

    _draw_footer_brand(canvas, W, H, page_label)
    return canvas


def _render_hero_slide(
    photo_path: str,
    layout: str,
    badge: str,
    headline: str,
    subline: str,
    book: Optional[Dict] = None,
    page_label: str = "",
    cta_pill: Optional[str] = None,
    abc_sample: Optional[Dict[str, str]] = None,
) -> Image.Image:
    W, H = 1080, 1350
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]

    if layout == "lifestyle_scene":
        return _render_lifestyle_hero(
            book=book, photo_path=photo_path, badge=badge, headline=headline,
            subline=subline, page_label=page_label, cta_pill=cta_pill,
        )

    if layout == "night_read":
        return _render_night_canvas(
            photo_path=photo_path, badge=badge, headline=headline, subline=subline,
            book=book, page_label=page_label, cta_pill=cta_pill, abc_sample=abc_sample,
            show_3d_book=False, hand_note="Abend-Tipp fürs Vorlesen:",
        )

    if layout == "bento_grid":
        bkey = _infer_book_key(book, abc_sample)
        stat_b = f"BAND {(book or {}).get('band', '1')}" if bkey else "52"
        stat_s = "52 ABC-Seiten" if bkey else "Seiten mit Herz"
        return _render_bento_canvas(
            photo_path=photo_path, badge=badge, headline=headline, subline=subline,
            book=book, page_label=page_label, cta_pill=cta_pill, abc_sample=abc_sample,
            stat_big=stat_b if not bkey else "52", stat_small="ABC-Seiten (26+26)", hand_note="Auf einen Blick:",
        )

    if layout == "typo_poster":
        return _render_typo_poster_canvas(
            photo_path=photo_path, badge=badge, headline=headline, subline=subline,
            book=book, page_label=page_label, cta_pill=cta_pill, abc_sample=abc_sample,
            show_3d_book=False,
        )

    if layout == "dialog_card":
        return _render_dialog_canvas(
            photo_path=photo_path, badge=badge, headline=headline, subline=subline,
            book=book, page_label=page_label, abc_sample=abc_sample,
        )

    if layout == "steckbrief_card":
        bkey = _infer_book_key(book, abc_sample)
        s_labels = _three_sentence_labels(bkey)
        bullets = [
            f"Struktur: {s_labels[0].title()} · {s_labels[1].title()} · {s_labels[2].title()}",
            "52 ABC-Seiten: 26 Buchstaben- + 26 bunte Bildseiten",
            "Immer eine Mitmach-Frage zum gemeinsamen Sprechen",
            "Ideal für Kindergarten, Vorschule & als Geschenk",
        ]
        return _render_steckbrief_canvas(
            photo_path=photo_path, badge=badge, headline=headline, subline=subline,
            bullets=bullets, book=book, page_label=page_label, hand_note="Kurz & klar:",
        )

    if layout == "raw_photo":
        # 100% pures, unbearbeitetes Real-Foto – maximal organisch (nur winziges "1 / 4 >" bei Karussells)
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        _paste_photo_rounded(canvas, photo_path, (0, 0, W, H), radius=0)
        if page_label:
            d = ImageDraw.Draw(canvas)
            _draw_pill(canvas, W - 92, H - 56, page_label, fill=(24, 48, 44), text_color=WHITE, font_size=21, pad_x=18, pad_y=8)
        return canvas

    if layout == "peek_quiz":
        # Fokus "Blick ins Buch & Raetsel": Grosses Motiv/PDF im Mittelpunkt + Fragezeichen-Stopper
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        d = ImageDraw.Draw(canvas)
        d.ellipse((-120, -120, 340, 340), fill=hi + (185,))
        abc = abc_sample or {}
        pdf_m = _resolve_pdf_page(book, abc) if (abc.get("is_page_matched") or (book or {}).get("is_custom")) else None
        gal = get_pdf_sample_images(_infer_book_key(book, abc), count=4) if _infer_book_key(book, abc) else []

        f_eye = _load_font("hand", 40, "Bold")
        eye_t = "Schau mal genau hin:" if abc.get("is_page_matched") else "Mitmach-Blick ins Buch:"
        tb_e = d.textbbox((0, 0), eye_t, font=f_eye)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 48), eye_t, font=f_eye, fill=acc_d + (255,))

        f_head = _load_font("display", 52, "Bold")
        y = 104
        for ln in _wrap_text(d, headline, f_head, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_head, fill=TEXT_DARK + (255,))
            y += 62

        frame = (90, 265, W - 90, 1085)
        _draw_rounded_card(canvas, frame, radius=34, fill=WHITE)
        if pdf_m:
            _paste_photo_rounded(canvas, pdf_m, (112, 287, W - 112, 1063), radius=24)
        elif gal:
            _paste_pdf_sample_grid(canvas, gal, (118, 293, W - 118, 1057), gap=16, radius=20)
        else:
            _paste_photo_rounded(canvas, photo_path, (112, 287, W - 112, 1063), radius=24)

        # Grosses Raetsel-Fragezeichen oben rechts
        d.ellipse((W - 185, 225, W - 55, 355), fill=acc + (255,), outline=WHITE + (255,), width=6)
        f_q = _load_font("display", 78, "Bold")
        tb_q = d.textbbox((0, 0), "?", font=f_q)
        d.text((W - 120 - (tb_q[0] + tb_q[2]) // 2, 290 - (tb_q[1] + tb_q[3]) // 2), "?", font=f_q, fill=WHITE + (255,))

        q_txt = (abc.get("task") or subline or "Was entdeckt ihr hier zusammen?").strip()
        f_sub = _load_font("body", 29, "Bold")
        sy = 1128
        for ln in _wrap_text(d, q_txt, f_sub, W - 150)[:2]:
            tb_s = d.textbbox((0, 0), ln, font=f_sub)
            d.text(((W - (tb_s[2] - tb_s[0])) // 2, sy), ln, font=f_sub, fill=acc_d + (255,))
            sy += 38
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "grammar_editorial":
        # Fokus "3-Satz-Prinzip & Grammatik": Ruhige Magazin-/Wissenskarte in Fraunces Serif (Save-Magnet!)
        canvas = Image.new("RGBA", (W, H), (252, 248, 240, 255))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, W, 18), fill=acc + (255,))
        f_eye = _load_font("body", 23, "ExtraBold")
        d.text((84, 64), badge.upper(), font=f_eye, fill=acc_d + (255,))
        d.line([(84, 102), (310, 102)], fill=acc + (255,), width=5)

        f_ser = _load_font("serif", 58, "Bold")
        y = 132
        for ln in _wrap_text(d, headline, f_ser, W - 168)[:3]:
            d.text((84, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
            y += 72

        card_y = max(y + 38, 390)
        rules = [
            ("01", "Artikel + Wort im Singular", "Klarer Einstieg – jedes Wort mit passendem Begleiter."),
            ("02", "Pronomen & Beschreibung", "Er, sie oder es – kindgerecht verknüpft ohne Pause."),
            ("03", "Plural / Ort + Mitmach-Frage", "Verbindet Sprachgefühl direkt mit dem Bild rechts."),
        ]
        for num, ttl, desc in rules:
            _draw_rounded_card(canvas, (84, card_y, W - 84, card_y + 205), radius=24, fill=WHITE)
            d.rounded_rectangle((114, card_y + 34, 198, card_y + 118), radius=20, fill=acc_l + (255,))
            d.text((134, card_y + 52), num, font=_load_font("display", 40, "Bold"), fill=acc_d + (255,))
            d.text((226, card_y + 38), ttl, font=_load_font("serif", 32, "Bold"), fill=TEXT_DARK + (255,))
            dy = card_y + 92
            for ln in _wrap_text(d, desc, _load_font("body", 25, "SemiBold"), W - 340)[:2]:
                d.text((226, dy), ln, font=_load_font("body", 25, "SemiBold"), fill=TEXT_MUTED + (255,))
                dy += 34
            card_y += 230

        f_note = _load_font("hand", 42, "Bold")
        d.text((84, card_y + 18), "Spielerisch lesen – ganz ohne Schulgefühl.", font=f_note, fill=acc_d + (255,))
        _paste_3d_book_mockup(canvas, book, photo_path, center=(W - 175, H - 155), img_size=(195, 195), angle=5.0)
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "grammar_split":
        # Horizontale Zweiteilung: oben Vorlese-Foto, unten Themen-Typo in Fraunces Serif
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        _paste_photo_rounded(canvas, photo_path, (0, 0, W, 620), radius=0)
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 620, W, 632), fill=acc + (255,))
        _draw_pill(canvas, W // 2, 632, badge.upper(), fill=acc, text_color=WHITE, font_size=22, pad_x=24, pad_y=9)

        f_ser = _load_font("serif", 52, "Bold")
        y = 690
        for ln in _wrap_text(d, headline, f_ser, W - 140)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_ser)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
            y += 64

        chips = ["1. Artikel", "2. Pronomen", "3. Plural & Frage"]
        cx_list = [215, 540, 865]
        for cx, ch_t in zip(cx_list, chips):
            _draw_pill(canvas, cx, 885, ch_t, fill=WHITE, text_color=acc_d, font_size=24, pad_x=24, pad_y=12)

        f_sub = _load_font("body", 29, "Bold")
        sy = 985
        for ln in _wrap_text(d, subline, f_sub, W - 160)[:2]:
            tb_s = d.textbbox((0, 0), ln, font=f_sub)
            d.text(((W - (tb_s[2] - tb_s[0])) // 2, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
            sy += 40
        f_hand = _load_font("hand", 40, "Bold")
        ht = "Ruhige Struktur für kleine Entdecker"
        tb_h = d.textbbox((0, 0), ht, font=f_hand)
        d.text(((W - (tb_h[2] - tb_h[0])) // 2, 1110), ht, font=f_hand, fill=acc_d + (255,))
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "buy_gift":
        # Fokus "Geschenk-Idee & Kaufen": Warme Geschenk-Buehne mit schwebendem 3D-Buch & Anlaessen
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        d = ImageDraw.Draw(canvas)
        d.ellipse((140, 290, W - 140, 1070), fill=hi + (115,))
        f_eye = _load_font("body", 24, "ExtraBold")
        eye_t = "GESCHENK-IDEE FÜR KLEINE ENTDECKER"
        tb_e = d.textbbox((0, 0), eye_t, font=f_eye)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 64), eye_t, font=f_eye, fill=acc_d + (255,))

        f_ser = _load_font("serif", 54, "Bold")
        y = 116
        for ln in _wrap_text(d, headline, f_ser, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_ser)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
            y += 66

        _paste_3d_book_mockup(canvas, book, photo_path, center=(W // 2, 625), img_size=(500, 500), angle=-3.5)
        b1, b2 = _band_badge_lines(book)
        _draw_starburst_badge(canvas, 835, 385, 76, b1, b2)

        # 3 kleine Geschenk-Anlaesse unten sauber auf einer weissen Karte
        _draw_rounded_card(canvas, (76, 975, W - 76, 1215), radius=28, fill=WHITE)
        f_at = _load_font("hand", 40, "Bold")
        at = "Perfekt als liebevolles Mitbringsel:"
        tb_at = d.textbbox((0, 0), at, font=f_at)
        d.text(((W - (tb_at[2] - tb_at[0])) // 2, 998), at, font=f_at, fill=acc_d + (255,))
        for ox, ot in [(245, "Vorlesen abends"), (540, "Kindergeburtstag"), (835, "Für unterwegs")]:
            _draw_pill(canvas, ox, 1078, ot, fill=acc_l, text_color=acc_d, font_size=23, pad_x=22, pad_y=11)
        f_bio = _load_font("body", 24, "Bold")
        bt = "Alle Bände findest du direkt über den Link in unserer Bio"
        tb_bt = d.textbbox((0, 0), bt, font=f_bio)
        d.text(((W - (tb_bt[2] - tb_bt[0])) // 2, 1152), bt, font=f_bio, fill=TEXT_MUTED + (255,))
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "story_duo":
        # Fokus "Ueber Kevin & Jan": Persoenliche Autoren-Editorial-Kachel
        canvas = Image.new("RGBA", (W, H), (252, 249, 242, 255))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, W, 250), fill=acc + (255,))
        f_eye = _load_font("body", 23, "ExtraBold")
        tb_e = d.textbbox((0, 0), badge.upper(), font=f_eye)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 54), badge.upper(), font=f_eye, fill=hi + (255,))
        f_ser = _load_font("serif", 50, "Bold")
        y = 104
        for ln in _wrap_text(d, headline, f_ser, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_ser)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_ser, fill=WHITE + (255,))
            y += 62
        cutout = os.path.join(ASSETS_DIR, "founders_cutout.png")
        use_p = cutout if (os.path.exists(cutout) and "autoren" not in os.path.basename(photo_path).lower()) else photo_path
        _draw_rounded_card(canvas, (110, 290, W - 110, 945), radius=34, fill=WHITE)
        _paste_photo_rounded(canvas, use_p, (126, 306, W - 126, 929), radius=24)

        f_q = _load_font("serif", 34, "Bold")
        qt = "„Wie zeige ich meinem Kind die Welt – ohne Schulgefühl?“"
        qy = 985
        for ln in _wrap_text(d, qt, f_q, W - 160)[:2]:
            tb_q = d.textbbox((0, 0), ln, font=f_q)
            d.text(((W - (tb_q[2] - tb_q[0])) // 2, qy), ln, font=f_q, fill=TEXT_DARK + (255,))
            qy += 46
        f_sig = _load_font("hand", 46, "Bold")
        sg = "Euer Jan & Kevin"
        tb_sg = d.textbbox((0, 0), sg, font=f_sig)
        d.text(((W - (tb_sg[2] - tb_sg[0])) // 2, qy + 18), sg, font=f_sig, fill=acc_d + (255,))
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "clean_photo":
        # Natives Vollformat-Foto ohne Flyer-Kasten/Pillen/Logo-Stempel + 1 emotionale Eltern-Hook-Zeile
        canvas = Image.new("RGBA", (W, H), CREAM + (255,))
        _paste_photo_rounded(canvas, photo_path, (0, 0, W, H), radius=0)
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        grad_h = 460
        for i in range(grad_h):
            alpha = int(200 * ((i / grad_h) ** 1.25))
            gd.line([(0, H - grad_h + i), (W, H - grad_h + i)], fill=(20, 44, 40, alpha))
        canvas.alpha_composite(grad)

        d = ImageDraw.Draw(canvas)
        f_head = _load_font("display", 56, "Bold")
        h_lines = _wrap_text(d, headline, f_head, W - 130)[:2]
        f_sub = _load_font("body", 27, "SemiBold")
        s_lines = _wrap_text(d, subline, f_sub, W - 150)[:1] if subline else []
        block_h = len(h_lines) * 66 + (42 if s_lines else 0)
        y = H - block_h - 92
        for ln in h_lines:
            tb = d.textbbox((0, 0), ln, font=f_head)
            lx = (W - (tb[2] - tb[0])) // 2
            d.text((lx + 2, y + 3), ln, font=f_head, fill=(14, 30, 27, 170))
            d.text((lx, y), ln, font=f_head, fill=WHITE + (255,))
            y += 66
        if s_lines:
            tb_s = d.textbbox((0, 0), s_lines[0], font=f_sub)
            d.text(((W - (tb_s[2] - tb_s[0])) // 2, y + 10), s_lines[0], font=f_sub, fill=YELLOW + (255,))
        if page_label:
            f_pl = _load_font("body", 22, "Bold")
            tb_pl = d.textbbox((0, 0), page_label, font=f_pl)
            d.text((W - 54 - (tb_pl[2] - tb_pl[0]), H - 56), page_label, font=f_pl, fill=WHITE + (220,))
        return canvas

    if layout == "warm_sun":
        # Sonniger Warmgelb/Buttercreme-Kontrast mit Themenfarbe (ohne Pillen-Baukasten)
        canvas = Image.new("RGBA", (W, H), (253, 244, 212, 255))
        d = ImageDraw.Draw(canvas)
        d.ellipse((680, -160, 1240, 400), fill=hi + (185,))
        d.ellipse((-180, 940, 320, 1440), fill=acc_l + (185,))

        f_eye = _load_font("body", 23, "ExtraBold")
        eye_txt = badge.upper()
        tb_e = d.textbbox((0, 0), eye_txt, font=f_eye)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 54), eye_txt, font=f_eye, fill=acc_d + (255,))

        f_head = _load_font("display", 52, "Bold")
        y = 100
        for ln in _wrap_text(d, headline, f_head, W - 130)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_head, fill=TEXT_DARK + (255,))
            y += 62

        card_top = max(y + 28, 255)
        card_bot = H - 205
        _draw_rounded_card(canvas, (64, card_top, W - 64, card_bot), radius=30, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (78, card_top + 14, W - 78, card_bot - 14), radius=22)

        f_sub = _load_font("body", 27, "Bold")
        sub_lns = _wrap_text(d, subline, f_sub, W - 140)[:1]
        if sub_lns:
            tb_s = d.textbbox((0, 0), sub_lns[0], font=f_sub)
            d.text(((W - (tb_s[2] - tb_s[0])) // 2, card_bot + 36), sub_lns[0], font=f_sub, fill=TEXT_DARK + (255,))
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "spread_open":
        # Helle warme Tischbuehne mit direkt aufgeschlagenem Buch (PDF + Anschauung)
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        d = ImageDraw.Draw(canvas)
        f_eye = _load_font("body", 23, "ExtraBold")
        eye_txt = badge.upper()
        tb_e = d.textbbox((0, 0), eye_txt, font=f_eye)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 52), eye_txt, font=f_eye, fill=acc_d + (255,))

        f_head = _load_font("display", 50, "Bold")
        y = 96
        for ln in _wrap_text(d, headline, f_head, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_head, fill=TEXT_DARK + (255,))
            y += 60

        _draw_open_book_spread(
            canvas,
            box=(46, max(y + 28, 250), W - 46, 1110),
            book=book or {},
            abc_sample=abc_sample or {},
            photo_path=photo_path,
        )

        f_sub = _load_font("body", 27, "Bold")
        sub_lns = _wrap_text(d, subline, f_sub, W - 140)[:1]
        if sub_lns:
            tb_s = d.textbbox((0, 0), sub_lns[0], font=f_sub)
            d.text(((W - (tb_s[2] - tb_s[0])) // 2, 1152), sub_lns[0], font=f_sub, fill=TEXT_DARK + (255,))
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "editorial":
        # Vollbild-Foto mit kompakter schwebender Headline-Box oben & CTA/Handle unten
        canvas = Image.new("RGBA", (W, H), CREAM + (255,))
        _paste_photo_rounded(canvas, photo_path, (0, 0, W, H), radius=0)
        # Kraeftiger Verlauf oben & unten fuer kristallklare Lesbarkeit auch ueber hellen Buchseiten
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for i in range(410):
            alpha = int(232 * ((1 - i / 410.0) ** 0.85))
            gd.line([(0, i), (W, i)], fill=(20, 40, 38, alpha))
        for i in range(280):
            alpha = int(215 * ((i / 280.0) ** 0.9))
            gd.line([(0, H - 280 + i), (W, H - 280 + i)], fill=(20, 40, 38, alpha))
        canvas.alpha_composite(grad)

        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 52, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=25) + 20
        f_head = _load_font("display", 54, "Bold")
        for ln in _wrap_text(d, headline, f_head, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            lx = (W - (tb[2] - tb[0])) // 2
            d.text((lx + 2, y + 3), ln, font=f_head, fill=(10, 22, 20, 210), stroke_width=3, stroke_fill=(10, 22, 20, 210))
            d.text((lx, y), ln, font=f_head, fill=WHITE + (255,))
            y += (tb[3] - tb[1]) + 12

        f_sub = _load_font("body", 28, "Bold")
        sy = H - (210 if cta_pill else 160)
        for ln in _wrap_text(d, subline, f_sub, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_sub)
            d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_sub, fill=WHITE + (255,))
            sy += (tb[3] - tb[1]) + 8
        if cta_pill:
            _draw_pill(canvas, W // 2, sy + 12, cta_pill, fill=MINT, text_color=WHITE, font_size=24)
        _draw_footer_brand(canvas, W, H, page_label, light_text=True)
        return canvas

    if layout == "polaroid":
        # Creme + Visitenkarte-Kreise + gekippter Polaroid-Rahmen
        canvas = _draw_flyer_bg(W, H, mode="visitenkarte")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 48, badge, fill=MINT, text_color=WHITE, font_size=25) + 22
        f_head = _load_font("display", 50, "Bold")
        for ln in _wrap_text(d, headline, f_head, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_head, fill=TEXT_DARK + (255,))
            y += (tb[3] - tb[1]) + 10

        _paste_tilted_card_image(
            canvas,
            photo_path,
            center=(W // 2, 680),
            img_size=(780, 690),
            angle=-2.5,
            border=26,
            bottom_extra=36,
            radius=20,
        )
        f_sub = _load_font("body", 28, "Bold")
        sy = 1135
        for ln in _wrap_text(d, subline, f_sub, W - 140)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_sub)
            d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
            sy += (tb[3] - tb[1]) + 8
        if cta_pill:
            _draw_pill(canvas, W // 2, sy + 10, cta_pill, fill=YELLOW, text_color=TEXT_DARK, font_size=24)
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "split":
        # Kraeftiger Mint-Hintergrund oben + bündiges Creme-Unterteil
        canvas = _draw_flyer_bg(W, H, mode="mint_full")
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, int(H * 0.56), W, H), fill=CREAM + (255,))
        y = _draw_pill(canvas, W // 2, 54, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=25) + 24
        f_head = _load_font("display", 54, "Bold")
        for ln in _wrap_text(d, headline, f_head, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_head, fill=WHITE + (255,))
            y += (tb[3] - tb[1]) + 12

        ctop = max(y + 26, 300)
        cbot = H - (225 if cta_pill else 190)
        _draw_rounded_card(canvas, (70, ctop, W - 70, cbot), radius=34, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (88, ctop + 18, W - 88, cbot - 18), radius=24)

        f_sub = _load_font("body", 28, "Bold")
        sy = cbot + 26
        for ln in _wrap_text(d, subline, f_sub, W - 140)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_sub)
            d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
            sy += (tb[3] - tb[1]) + 8
        if cta_pill:
            _draw_pill(canvas, W // 2, sy + 10, cta_pill, fill=MINT, text_color=WHITE, font_size=24)
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "cover_badge":
        # Grosses Foto + gedrehtes Original-Buchcover in der unteren Ecke
        canvas = _draw_flyer_bg(W, H, mode="cream_dots")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 46, badge, fill=MINT, text_color=WHITE, font_size=25) + 18
        f_head = _load_font("display", 52, "Bold")
        for ln in _wrap_text(d, headline, f_head, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_head, fill=TEXT_DARK + (255,))
            y += (tb[3] - tb[1]) + 10

        ctop = max(y + 20, 260)
        cbot = H - 230
        _draw_rounded_card(canvas, (56, ctop, W - 56, cbot), radius=36, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (72, ctop + 16, W - 72, cbot - 16), radius=26)

        cov_p = _cover_path_for_book(book)
        if os.path.exists(cov_p):
            _paste_tilted_card_image(
                canvas,
                cov_p,
                center=(W - 210, cbot - 70),
                img_size=(250, 250),
                angle=5.5,
                border=12,
                bottom_extra=0,
                radius=16,
            )

        f_sub = _load_font("body", 27, "Bold")
        sy = cbot + 30
        for ln in _wrap_text(d, subline, f_sub, W - 360)[:2]:
            d.text((68, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
            sy += 36
        if cta_pill:
            _draw_pill(canvas, 290, sy + 14, cta_pill, fill=YELLOW, text_color=TEXT_DARK, font_size=23, pad_x=22, pad_y=10)
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "magazine":
        # Redaktioneller Weiss/Creme-Header mit linker Mint-Akzentlinie + randbetontes Grossfoto
        canvas = Image.new("RGBA", (W, H), WHITE + (255,))
        d = ImageDraw.Draw(canvas)
        d.rectangle((56, 56, 74, 295), fill=MINT + (255,))
        f_badge = _load_font("body", 25, "ExtraBold")
        d.text((100, 62), badge.upper(), font=f_badge, fill=MINT_DARK + (255,))
        f_head = _load_font("display", 52, "Bold")
        y = 112
        for ln in _wrap_text(d, headline, f_head, W - 160)[:2]:
            d.text((100, y), ln, font=f_head, fill=TEXT_DARK + (255,))
            y += 62
        f_sub = _load_font("body", 26, "SemiBold")
        d.text((100, y + 8), subline[:52], font=f_sub, fill=TEXT_MUTED + (255,))
        _paste_photo_rounded(canvas, photo_path, (56, 330, W - 56, H - 155), radius=26)
        if cta_pill:
            _draw_pill(canvas, W // 2, H - 135, cta_pill, fill=YELLOW, text_color=TEXT_DARK, font_size=24)
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    if layout == "collage_dual":
        # Mint-Vollflaeche + Foto links gekippt + Original-Cover rechts gekippt
        canvas = _draw_flyer_bg(W, H, mode="mint_full")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 46, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=25) + 18
        f_head = _load_font("display", 50, "Bold")
        for ln in _wrap_text(d, headline, f_head, W - 110)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_head, fill=WHITE + (255,))
            y += 60
        _paste_tilted_card_image(
            canvas, photo_path, center=(430, 690), img_size=(590, 630),
            angle=-3.2, border=20, bottom_extra=24, radius=20,
        )
        cov_p = _cover_path_for_book(book)
        if os.path.exists(cov_p):
            _paste_tilted_card_image(
                canvas, cov_p, center=(795, 810), img_size=(340, 340),
                angle=4.5, border=16, bottom_extra=0, radius=18,
            )
        f_sub = _load_font("body", 27, "Bold")
        sy = 1135
        for ln in _wrap_text(d, subline, f_sub, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_sub)
            d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_sub, fill=WHITE + (255,))
            sy += 36
        if cta_pill:
            _draw_pill(canvas, W // 2, sy + 8, cta_pill, fill=YELLOW, text_color=TEXT_DARK, font_size=24)
        _draw_footer_brand(canvas, W, H, page_label, light_text=True)
        return canvas

    # Standard / "arc" (Flyer-Bogen)
    canvas = _draw_flyer_bg(W, H, mode="mint_arc")
    d = ImageDraw.Draw(canvas)
    y = _draw_pill(canvas, W // 2, 46, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=26) + 22
    f_h1 = _load_font("display", 54, "Bold")
    for ln in _wrap_text(d, headline, f_h1, W - 120)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_h1)
        d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h1, fill=WHITE + (255,))
        y += (tb[3] - tb[1]) + 12

    ctop = max(y + 24, 285)
    cbot = H - (230 if cta_pill else 205)
    _draw_rounded_card(canvas, (58, ctop, W - 58, cbot), radius=38, fill=WHITE)
    _paste_photo_rounded(canvas, photo_path, (78, ctop + 20, W - 78, cbot - 20), radius=28)

    f_sub = _load_font("body", 29, "Bold")
    sy = cbot + 26
    for ln in _wrap_text(d, subline, f_sub, W - 140)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_sub)
        d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
        sy += (tb[3] - tb[1]) + 8
    if cta_pill:
        _draw_pill(canvas, W // 2, sy + 12, cta_pill, fill=MINT, text_color=WHITE, font_size=25)
    _draw_footer_brand(canvas, W, H, page_label)
    return canvas


def _band_badge_lines(book: Optional[Dict]) -> Tuple[str, str]:
    """Liefert ein kompaktes Band-Badge fuer den Starburst-Sticker (nur Band, sonst nichts)."""
    b = book or {}
    if b.get("is_custom"):
        return "NEU!", ""
    if b.get("band"):
        return f"BAND {b['band']}", ""
    return "ABC", ""


def _brand_band_pill(book: Optional[Dict], prefix: str = "K wie Kinderbuch") -> str:
    """Liefert eine einheitliche Dachzeile mit Band-Hinweis (ohne Preis)."""
    b = book or {}
    if b.get("is_custom"):
        return f"{prefix} · Neues Thema"
    if b.get("band"):
        return f"{prefix} · Band {b['band']}"
    return f"{prefix} · ABC-Reihe"


def _infer_book_key(book: Optional[Dict], abc_sample: Optional[Dict] = None) -> str:
    if abc_sample and abc_sample.get("book_key"):
        return str(abc_sample["book_key"]).lower()
    b = book or {}
    kw = (b.get("dm_keyword") or "").strip().lower()
    if kw in ("tiere", "berufe", "fahrzeuge"):
        return kw
    if "tiere" in kw and "berufe" in kw:
        return "both"
    sn = (b.get("short_name") or b.get("title") or "").lower()
    for k in ("tiere", "berufe", "fahrzeuge"):
        if k in sn:
            return k
    return ""


def _resolve_pdf_page(book: Optional[Dict], abc_sample: Optional[Dict] = None) -> Optional[str]:
    if abc_sample:
        p = abc_sample.get("pdf_image")
        if p and os.path.exists(p):
            return p
        bk = _infer_book_key(book, abc_sample)
        ltr = abc_sample.get("letter", "")
        if bk and ltr:
            return get_pdf_page_image(bk, ltr)
    return None


def _paste_pdf_sample_grid(
    canvas: Image.Image,
    img_paths: List[str],
    box: Tuple[int, int, int, int],
    gap: int = 12,
    radius: int = 16,
) -> None:
    """Zeichnet bis zu 4 originale PDF-Bildseiten als saubere 2x2-Galerie."""
    valid = [p for p in img_paths if p and os.path.exists(p)][:4]
    if not valid:
        return
    if len(valid) == 1:
        _paste_photo_rounded(canvas, valid[0], box, radius=radius)
        return
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    cw = (w - gap) // 2
    ch = (h - gap) // 2
    coords = [
        (x0, y0, x0 + cw, y0 + ch),
        (x0 + cw + gap, y0, x0 + cw * 2 + gap, y0 + ch),
        (x0, y0 + ch + gap, x0 + cw, y0 + ch * 2 + gap),
        (x0 + cw + gap, y0 + ch + gap, x0 + cw * 2 + gap, y0 + ch * 2 + gap),
    ]
    for path, cbox in zip(valid, coords):
        _draw_rounded_card(canvas, (cbox[0] - 4, cbox[1] - 4, cbox[2] + 4, cbox[3] + 4), radius=radius + 3, fill=WHITE, shadow=False)
        _paste_photo_rounded(canvas, path, cbox, radius=radius)


def _solve_perspective_coeffs(
    dst_pts: List[Tuple[float, float]],
    src_pts: List[Tuple[float, float]],
) -> Tuple[float, ...]:
    """Loest die 8 Perspektiv-Koeffizienten fuer PIL Image.transform(PERSPECTIVE) exakt."""
    matrix = []
    for p_d, p_s in zip(dst_pts, src_pts):
        matrix.append([p_d[0], p_d[1], 1.0, 0.0, 0.0, 0.0, -p_s[0] * p_d[0], -p_s[0] * p_d[1]])
        matrix.append([0.0, 0.0, 0.0, p_d[0], p_d[1], 1.0, -p_s[1] * p_d[0], -p_s[1] * p_d[1]])
    rhs = [float(c) for p_s in src_pts for c in p_s]
    n = 8
    aug = [matrix[i] + [rhs[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
        aug[col], aug[piv] = aug[piv], aug[col]
        div = aug[col][col] or 1e-9
        aug[col] = [x / div for x in aug[col]]
        for r in range(n):
            if r != col:
                f = aug[r][col]
                aug[r] = [aug[r][k] - f * aug[col][k] for k in range(n + 1)]
    return tuple(aug[i][n] for i in range(n))


def _render_lifestyle_mockup_image(
    book: Optional[Dict],
    photo_path: str,
    scene_key: Optional[str] = None,
) -> Optional[Tuple[Image.Image, Dict]]:
    """Projiziert das echte Buchcover perspektivisch & lichtecht in eine Raum-Szene (1080x1350)."""
    avail = [k for k, v in LIFESTYLE_MOCKUPS.items() if os.path.exists(os.path.join(MOCKUPS_DIR, v["file"]))]
    if not avail:
        return None
    chosen_k = scene_key if scene_key in avail else random.choice(avail)
    meta = LIFESTYLE_MOCKUPS[chosen_k]
    base = Image.open(os.path.join(MOCKUPS_DIR, meta["file"])).convert("RGB")

    cov_path = _cover_path_for_book(book)
    if cov_path and os.path.exists(cov_path) and not (book or {}).get("is_custom"):
        cov = ImageOps.exif_transpose(Image.open(cov_path)).convert("RGB")
    elif photo_path and os.path.exists(photo_path):
        cov = ImageOps.fit(ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB"), (900, 900), method=Image.Resampling.LANCZOS)
    else:
        return None

    w, h = cov.size
    # 2px Inset verhindert jeden dunklen Rand-Artefakt bei Bikubik-Transformation
    src_pts = [(2.0, 2.0), (w - 2.0, 2.0), (w - 2.0, h - 2.0), (2.0, h - 2.0)]
    coeffs = _solve_perspective_coeffs(meta["corners"], src_pts)
    warped = cov.transform(base.size, Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).polygon(meta["corners"], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.8))

    lifted = base.point(lambda p: min(255, int(p * 1.07 + 10)))
    mult = ImageChops.multiply(lifted, warped)
    out = Image.composite(mult, base, mask).convert("RGBA")
    return out, {**meta, "scene_key": chosen_k}


def _render_lifestyle_hero(
    book: Optional[Dict],
    photo_path: str,
    badge: str,
    headline: str,
    subline: str,
    page_label: str = "",
    cta_pill: Optional[str] = None,
    scene_key: Optional[str] = None,
    eyebrow_pill: bool = False,
) -> Image.Image:
    """Native Raum-Inszenierung ohne Flyer-Kaesten: echtes Szenen-Mockup + dezente Typografie."""
    W, H = 1080, 1350
    pal = _theme_palette(book)
    acc, acc_d, hi = pal["accent"], pal["accent_dark"], pal["highlight"]
    res = _render_lifestyle_mockup_image(book, photo_path, scene_key=scene_key)
    if not res:
        return _render_hero_slide(photo_path, "clean_photo", badge, headline, subline, book=book, page_label=page_label, cta_pill=cta_pill)

    canvas, meta = res
    # Dezenter heller Verlauf oben + unten fuer sichere Typo-Lesbarkeit auf Holz/Leinen/Sofa
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for i in range(340):
        a = int(215 * (1.0 - i / 340.0) ** 1.25)
        gd.line([(0, i), (W, i)], fill=(252, 249, 242, a))
    for i in range(300):
        a = int(205 * (i / 300.0) ** 1.25)
        gd.line([(0, H - 300 + i), (W, H - 300 + i)], fill=(252, 249, 242, a))
    canvas.alpha_composite(grad)

    d = ImageDraw.Draw(canvas)
    y0 = meta.get("head_top", 68)
    eye = badge.upper()
    if eyebrow_pill:
        y = _draw_pill(canvas, W // 2, max(44, y0 - 8), eye, fill=acc, text_color=WHITE, font_size=21, pad_x=24, pad_y=8) + 14
    else:
        f_eye = _load_font("body", 23, "ExtraBold")
        tb_e = d.textbbox((0, 0), eye, font=f_eye)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, y0), eye, font=f_eye, fill=acc_d + (255,))
        y = y0 + 42
    f_ser = _load_font("serif", 52, "Bold")
    for ln in _wrap_text(d, headline, f_ser, W - 120)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_ser)
        d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
        y += 62

    f_sub = _load_font("body", 26, "Bold")
    sub_lns = _wrap_text(d, subline, f_sub, W - 140)[:2]
    sy = (H - 220) if len(sub_lns) > 1 else (H - 188)
    for ln in sub_lns:
        tb_s = d.textbbox((0, 0), ln, font=f_sub)
        d.text(((W - (tb_s[2] - tb_s[0])) // 2, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
        sy += 34
    if cta_pill:
        _draw_pill(canvas, W // 2, H - 120, cta_pill, fill=acc, text_color=WHITE, font_size=22, pad_x=24, pad_y=10)
    _draw_footer_brand(canvas, W, H, page_label)
    return canvas


def _paste_3d_book_mockup(
    canvas: Image.Image,
    book: Optional[Dict],
    photo_path: str,
    center: Tuple[int, int],
    img_size: Tuple[int, int] = (460, 460),
    angle: float = -3.5,
) -> None:
    """
    Rendert ein realistisches Softcover-Taschenbuch mit spitzen Ecken, duennem Buchruecken,
    echter perspektivischer Verjuengung (3D-Trapez) und natuerlichem Papierlicht + Bodenschatten.
    """
    cov = _cover_path_for_book(book)
    src_path = cov if (cov and os.path.exists(cov) and not (book or {}).get("is_custom")) else photo_path
    if not src_path or not os.path.exists(src_path):
        return
    w, h = img_size
    pad = 54
    cw, ch = w + pad * 2, h + pad * 2

    # Perspektiv-Eckpunkte eines schlanken, leicht im Raum gekippten Softcover-Buchs (vorne spitz, rechts verjuengt)
    taper_y = int(h * 0.036)
    shift_x = int(w * 0.04)
    tl = (pad + 4, pad)
    tr = (pad + w - shift_x, pad + taper_y)
    br = (pad + w - shift_x + 4, pad + h - taper_y)
    bl = (pad, pad + h)

    # 1. Weicher Schlagschatten leicht nach links/unten versetzt (auf einem unsichtbaren Boden/Wand)
    sh = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    sh_pts = [(p[0] + 14, p[1] + 22) for p in (tl, tr, br, bl)]
    ImageDraw.Draw(sh).polygon(sh_pts, fill=(18, 34, 32, 92))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    layer.alpha_composite(sh)

    # 2. Duenner 52-Seiten-Blattblock rechts (ca. 6-8px statt dicker Pappe!)
    edge_off = max(5, w // 70)
    ld = ImageDraw.Draw(layer)
    page_poly = [
        tr,
        (tr[0] + edge_off, tr[1] + 3),
        (br[0] + edge_off, br[1] - 2),
        br,
    ]
    ld.polygon(page_poly, fill=(238, 233, 222, 255), outline=(212, 206, 194, 255))
    bot_poly = [
        bl,
        br,
        (br[0] + edge_off, br[1] + 2),
        (bl[0] + 4, bl[1] + 4),
    ]
    ld.polygon(bot_poly, fill=(224, 218, 206, 255))

    # 3. Cover vorbereiten + feinen Licht-Glanz ueber die Papierflaeche legen + Falzrille links
    im = ImageOps.exif_transpose(Image.open(src_path)).convert("RGBA")
    cov_fit = ImageOps.fit(im, (w, h), method=Image.Resampling.LANCZOS)
    sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    for x in range(w):
        # Weicher Diagonal-Glanz und leichter Randabfall rechts fuer echte Papierwoelbung
        if x < max(12, w // 32):
            a = int(38 * (1.0 - x / float(max(12, w // 32))))
            sd.line([(x, 0), (x, h)], fill=(255, 255, 255, a))
        elif x > w - 18:
            a = int(26 * ((x - (w - 18)) / 18.0))
            sd.line([(x, 0), (x, h)], fill=(0, 0, 0, a))
    # Subtile Softcover-Falznut links bei ~3.5% der Breite
    fx = max(10, int(w * 0.036))
    sd.line([(fx, 0), (fx, h)], fill=(0, 0, 0, 52), width=2)
    sd.line([(fx + 2, 0), (fx + 2, h)], fill=(255, 255, 255, 72), width=2)
    cov_lit = Image.alpha_composite(cov_fit, sheen)

    coeffs = _solve_perspective_coeffs(
        [tl, tr, br, bl],
        [(2.0, 2.0), (w - 2.0, 2.0), (w - 2.0, h - 2.0), (2.0, h - 2.0)],
    )
    warped = cov_lit.transform((cw, ch), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).polygon([tl, tr, br, bl], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(0.6))
    layer.paste(warped, (0, 0), mask)

    rot = layer.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(rot, (center[0] - rot.width // 2, center[1] - rot.height // 2))


def _draw_open_book_spread(
    canvas: Image.Image,
    box: Tuple[int, int, int, int],
    book: Dict,
    abc_sample: Dict[str, str],
    photo_path: str,
    extra_photos: Optional[List[str]] = None,
) -> None:
    """Zeichnet eine aufgeschlagene Doppelseite (links Text/Prinzip, rechts PDF-Bild oder Galerie)."""
    x0, y0, x1, y1 = box
    mid_x = (x0 + x1) // 2
    d = ImageDraw.Draw(canvas)
    _draw_rounded_card(canvas, (x0 - 10, y0 - 10, x1 + 10, y1 + 12), radius=26, fill=YELLOW)
    _draw_rounded_card(canvas, box, radius=20, fill=CREAM)
    for dx in range(-18, 19):
        alpha = int(42 * (1 - abs(dx) / 19))
        d.line([(mid_x + dx, y0 - 10), (mid_x + dx, y1 + 12)], fill=(31, 58, 55, alpha))

    bkey = _infer_book_key(book, abc_sample)
    pdf_matched = _resolve_pdf_page(book, abc_sample) if (abc_sample.get("is_page_matched") or book.get("is_custom")) else None
    pdf_gallery = get_pdf_sample_images(bkey, count=4) if bkey else []

    if abc_sample.get("is_page_matched") or book.get("is_custom"):
        L = abc_sample.get("letter", "L")
        word = abc_sample.get("word", "Lastkraftwagen")
        lcol = LETTER_RGB.get(L, MINT_DARK)
        d.text((x0 + 42, y0 + 28), L, font=_load_font("display", 165, "Bold"), fill=lcol + (255,))
        d.text((x0 + 42, y0 + 215), f"wie {word}", font=_load_font("display", 42, "Bold"), fill=TEXT_DARK + (255,))
        f_b = _load_font("body", 26, "SemiBold")
        by = y0 + 298
        for ln in _wrap_text(d, abc_sample.get("text", ""), f_b, mid_x - x0 - 84)[:7]:
            d.text((x0 + 42, by), ln, font=f_b, fill=TEXT_DARK + (255,))
            by += 37
        if abc_sample.get("task"):
            d.rounded_rectangle((x0 + 32, y1 - 215, mid_x - 28, y1 - 35), radius=18, fill=MINT_LIGHT + (255,))
            ty = y1 - 195
            for ln in _wrap_text(d, f"Frage: {abc_sample['task']}", _load_font("body", 23, "Bold"), mid_x - x0 - 92)[:4]:
                d.text((x0 + 48, ty), ln, font=_load_font("body", 23, "Bold"), fill=MINT_DARK + (255,))
                ty += 33
    else:
        d.text((x0 + 38, y0 + 42), "A–Z", font=_load_font("display", 122, "Bold"), fill=MINT_DARK + (255,))
        d.text((x0 + 38, y0 + 195), "Das 3-Satz-Prinzip", font=_load_font("display", 38, "Bold"), fill=TEXT_DARK + (255,))
        f_b = _load_font("body", 25, "Bold")
        steps_gen = [
            "1. Satz: Klarer Einstieg im Singular bzw. mit Artikel",
            "2. Satz: Passendes Pronomen & kurze Erklärung",
            "3. Satz: Plural oder Ort plus Mitmach-Frage",
        ]
        by = y0 + 280
        for st_txt in steps_gen:
            for ln in _wrap_text(d, st_txt, f_b, mid_x - x0 - 80)[:3]:
                d.text((x0 + 38, by), ln, font=f_b, fill=TEXT_DARK + (255,))
                by += 36
            by += 16
        d.rounded_rectangle((x0 + 32, y1 - 198, mid_x - 28, y1 - 35), radius=18, fill=MINT_LIGHT + (255,))
        d.text((x0 + 50, y1 - 168), "52 ABC-Seiten", font=_load_font("display", 33, "Bold"), fill=MINT_DARK + (255,))
        d.text((x0 + 50, y1 - 118), "26 Buchstaben- & 26 Bildseiten", font=_load_font("body", 22, "Bold"), fill=TEXT_DARK + (255,))

    sq_size = (x1 - 24) - (mid_x + 22)
    sq_top = y0 + max(30, ((y1 - y0) - sq_size) // 2 - 24)
    right_box = (mid_x + 22, sq_top, x1 - 24, sq_top + sq_size)
    if pdf_matched:
        _draw_rounded_card(canvas, (right_box[0] - 8, right_box[1] - 8, right_box[2] + 8, right_box[3] + 8), radius=20, fill=WHITE, shadow=False)
        _paste_photo_rounded(canvas, pdf_matched, right_box, radius=16)
        _draw_pill(canvas, (right_box[0] + right_box[2]) // 2, right_box[3] + 34, "Originale Buch-Illustration", fill=YELLOW, text_color=TEXT_DARK, font_size=22, pad_x=22, pad_y=8)
    elif pdf_gallery:
        _paste_pdf_sample_grid(canvas, pdf_gallery, right_box, gap=12, radius=14)
        _draw_pill(canvas, (right_box[0] + right_box[2]) // 2, right_box[3] + 34, "Originale Buch-Bildseiten", fill=YELLOW, text_color=TEXT_DARK, font_size=22, pad_x=22, pad_y=8)
    else:
        right_img = extra_photos[1] if (extra_photos and len(extra_photos) > 1 and os.path.exists(extra_photos[1])) else photo_path
        _paste_photo_rounded(canvas, right_img, (mid_x + 22, y0 + 24, x1 - 24, y1 - 24), radius=16)


def _paste_circular_photo(
    canvas: Image.Image,
    photo_path: str,
    box: Tuple[int, int, int, int],
    outline_w: int = 8,
    outline_color: Tuple[int, int, int] = YELLOW,
) -> None:
    """Fuegt ein Foto rund maskiert ein (z. B. reales Buch-Anschauungsfoto oder PDF-Motiv)."""
    if not photo_path or not os.path.exists(photo_path):
        return
    x0, y0, x1, y1 = box
    size = min(x1 - x0, y1 - y0)
    _draw_rounded_card(canvas, (x0 - 12, y0 - 12, x0 + size + 12, y0 + size + 12), radius=(size + 24) // 2, fill=WHITE, outline=outline_color, outline_w=outline_w)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
    im = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGBA")
    fitted = ImageOps.fit(im, (size, size), method=Image.Resampling.LANCZOS)
    canvas.paste(fitted, (x0, y0), mask)


def _paste_circle_photo(
    canvas: Image.Image,
    photo_path: str,
    center: Tuple[int, int],
    diameter: int,
    border_color: Tuple[int, int, int] = WHITE,
    border_w: int = 8,
) -> None:
    r = diameter // 2
    cx, cy = center
    _paste_circular_photo(canvas, photo_path, (cx - r, cy - r, cx + r, cy + r), outline_w=border_w, outline_color=border_color)


def render_ig_single(
    photo_path: str,
    out_path: str,
    badge: str,
    headline: str,
    subline: str,
    cta_pill: str,
    book: Optional[Dict] = None,
    layout: Optional[str] = None,
    exclude_layouts: Optional[List[str]] = None,
    focus: str = "peek",
    abc_sample: Optional[Dict[str, str]] = None,
) -> Tuple[str, str]:
    if focus == "book_launch":
        chosen = pick_layout_for_focus("book_launch", layout=layout, exclude=exclude_layouts)
        canvas = _render_book_launch_hero(
            photo_path=photo_path,
            badge=badge,
            headline=headline,
            subline=subline,
            book=book or {},
            page_label="",
            cta_pill=cta_pill,
            abc_sample=abc_sample,
            variant=chosen,
        )
    elif focus == "wip":
        chosen = pick_layout_for_focus("wip", layout=layout, exclude=exclude_layouts)
        canvas = _render_wip_hero(
            photo_path=photo_path,
            badge=badge,
            headline=headline,
            subline=subline,
            book=book or {},
            page_label="",
            cta_pill=cta_pill,
            variant=chosen,
        )
    elif focus in ("story_kevin", "story_jan"):
        person = "kevin" if focus == "story_kevin" else "jan"
        v_pick = pick_layout_for_focus(focus, layout=layout, exclude=exclude_layouts)
        canvas = _render_founder_hero(
            photo_path=photo_path,
            person=person,
            badge=badge,
            headline=headline,
            subline=subline,
            book=book or {},
            page_label="",
            cta_pill=cta_pill,
            variant=v_pick,
        )
        chosen = f"{v_pick}_{person}"
    else:
        chosen = pick_layout_for_focus(focus, layout=layout, exclude=exclude_layouts)
        canvas = _render_hero_slide(
            photo_path=photo_path,
            layout=chosen,
            badge=badge,
            headline=headline,
            subline=subline,
            book=book,
            page_label="",
            cta_pill=cta_pill,
            abc_sample=abc_sample,
        )
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
    return out_path, chosen


def render_ig_carousel(
    photo_path: str,
    out_dir: str,
    prefix: str,
    book: Dict,
    badge: str,
    headline: str,
    subline: str,
    pillars: List[str],
    abc_sample: Dict[str, str],
    focus: str = "grammar",
    layout: Optional[str] = None,
    exclude_layouts: Optional[List[str]] = None,
    extra_photos: Optional[List[str]] = None,
) -> Tuple[List[str], str]:
    """
    Erzeugt aus 1 oder mehreren Eingangs-Fotos ein vollwertiges 4-Slide-Karussell (1080x1350)
    mit konsequent wechselnden Layouts auf allen Slides.
    """
    W, H = 1080, 1350
    os.makedirs(out_dir, exist_ok=True)
    if focus == "book_launch":
        v_bl = pick_layout_for_focus("book_launch", layout=layout, exclude=exclude_layouts)
        return _render_book_launch_carousel(
            photo_path=photo_path, out_dir=out_dir, prefix=prefix, book=book,
            badge=badge, headline=headline, subline=subline, pillars=pillars,
            abc_sample=abc_sample, extra_photos=extra_photos, variant=v_bl,
        )
    if focus == "wip":
        v_wp = pick_layout_for_focus("wip", layout=layout, exclude=exclude_layouts)
        return _render_wip_carousel(
            photo_path=photo_path, out_dir=out_dir, prefix=prefix, book=book,
            badge=badge, headline=headline, subline=subline, abc_sample=abc_sample,
            extra_photos=extra_photos, variant=v_wp,
        )
    if focus in ("story_kevin", "story_jan"):
        v_fd = pick_layout_for_focus(focus, layout=layout, exclude=exclude_layouts)
        return _render_founder_carousel(
            photo_path=photo_path, out_dir=out_dir, prefix=prefix, book=book,
            person=("kevin" if focus == "story_kevin" else "jan"),
            badge=badge, headline=headline, subline=subline, abc_sample=abc_sample,
            extra_photos=extra_photos, variant=v_fd,
        )

    chosen = pick_layout_for_focus(focus, layout=layout, exclude=exclude_layouts)
    paths: List[str] = []

    # --- SLIDE 1: Hero Slide in gewaehltem Layout ---
    c1 = _render_hero_slide(
        photo_path=photo_path,
        layout=chosen,
        badge=badge,
        headline=headline,
        subline=subline,
        book=book,
        page_label="1 / 4  >",
        abc_sample=abc_sample,
    )
    p1 = os.path.join(out_dir, f"{prefix}_slide1.jpg")
    c1.convert("RGB").save(p1, "JPEG", quality=92, optimize=True)
    paths.append(p1)

    # --- SLIDE 2: Das 3-Satz-Konzept / ABC-Einblick (Hintergrund variiert passend) ---
    mint_bg_s2 = chosen in ("split", "editorial")
    c2 = _draw_flyer_bg(W, H, mode="mint_full" if mint_bg_s2 else "cream_dots")
    d2 = ImageDraw.Draw(c2)
    y2 = _draw_pill(
        c2, W // 2, 54, "Das K-wie-Kinderbuch Prinzip",
        fill=YELLOW if mint_bg_s2 else MINT,
        text_color=TEXT_DARK if mint_bg_s2 else WHITE,
        font_size=26,
    ) + 28
    f_h2 = _load_font("display", 48, "Bold")
    title2 = "So bleibt das Lernen spielerisch"
    tb2 = d2.textbbox((0, 0), title2, font=f_h2)
    d2.text(((W - (tb2[2] - tb2[0])) // 2, y2), title2, font=f_h2, fill=(WHITE if mint_bg_s2 else TEXT_DARK) + (255,))
    y2 += 84

    bkey = _infer_book_key(book, abc_sample)
    pdf_matched = _resolve_pdf_page(book, abc_sample) if (abc_sample.get("is_page_matched") or book.get("is_custom")) else None
    pdf_gallery = get_pdf_sample_images(bkey, count=4) if bkey else []

    if abc_sample.get("is_page_matched", True) or book.get("is_custom"):
        L = abc_sample.get("letter", "E")
        word = abc_sample.get("word", "Erzieher")
        l_col = LETTER_RGB.get(L, MINT_DARK)
        _draw_rounded_card(c2, (64, y2, W - 64, y2 + 465), radius=34, fill=WHITE)
        f_bigL = _load_font("display", 140, "Bold")
        d2.text((108, y2 + 20), L, font=f_bigL, fill=l_col + (255,))
        f_wie = _load_font("display", 46, "Bold")
        d2.text((224, y2 + 80), f"wie {word}", font=f_wie, fill=TEXT_DARK + (255,))
        has_thumb = bool(pdf_matched)
        text_right_pad = 360 if has_thumb else 140
        if has_thumb:
            tbox = (W - 322, y2 + 24, W - 92, y2 + 254)
            _draw_rounded_card(c2, (tbox[0] - 6, tbox[1] - 6, tbox[2] + 6, tbox[3] + 6), radius=20, fill=CREAM, outline=MINT_LIGHT, outline_w=4, shadow=False)
            _paste_photo_rounded(c2, pdf_matched, tbox, radius=16)

        f_body = _load_font("body", 28, "SemiBold")
        by = y2 + 196
        for ln in _wrap_text(d2, abc_sample.get("text", ""), f_body, W - 110 - text_right_pad)[:4]:
            d2.text((108, by), ln, font=f_body, fill=TEXT_DARK + (255,))
            by += 39
        if abc_sample.get("task"):
            f_task = _load_font("body", 26, "Bold")
            for ln in _wrap_text(d2, f"Mitmach-Frage: {abc_sample['task']}", f_task, W - 210)[:2]:
                d2.text((108, max(by + 12, y2 + 372)), ln, font=f_task, fill=l_col + (255,))
                by += 34
    else:
        _draw_rounded_card(c2, (64, y2, W - 64, y2 + 465), radius=34, fill=WHITE)
        d2.text((104, y2 + 30), "52 ABC", font=_load_font("display", 104, "Bold"), fill=MINT_DARK + (255,))
        d2.text((104, y2 + 144), "26 Buchstaben & 26 Bilder", font=_load_font("display", 34, "Bold"), fill=TEXT_DARK + (255,))
        if pdf_gallery:
            _paste_pdf_sample_grid(c2, pdf_gallery, (W - 318, y2 + 24, W - 94, y2 + 248), gap=8, radius=12)
        f_body = _load_font("body", 28, "SemiBold")
        gen_desc = f"Auf 52 ABC-Seiten (26 Buchstaben- & 26 Bildseiten) entdecken Kinder „{book.get('title', 'K wie Kinderbuch')}“ – mit großen Buchstaben, bunten Bildern und Mitmach-Fragen."
        by = y2 + 258
        for ln in _wrap_text(d2, gen_desc, f_body, W - 200)[:4]:
            d2.text((104, by), ln, font=f_body, fill=TEXT_DARK + (255,))
            by += 40

    box3_y = y2 + 492
    _draw_rounded_card(
        c2, (64, box3_y, W - 64, H - 118), radius=30,
        fill=CREAM if mint_bg_s2 else MINT_LIGHT, shadow=False,
    )
    f_btitle = _load_font("body", 29, "ExtraBold")
    d2.text((104, box3_y + 28), "Immer gleicher 3-Satz-Aufbau:", font=f_btitle, fill=MINT_DARK + (255,))
    f_bullet = _load_font("body", 27, "Bold")
    f_num_s2 = _load_font("display", 26, "Bold")
    bullets = [
        ("1", "Artikel (der/die/das) + Wort im Singular"),
        ("2", "Pronomen (er/sie/es) + einfache Info"),
        ("3", "Plural bzw. Arbeitsort + Mitmach-Frage"),
    ]
    b_y = box3_y + 84
    for num_s, b_txt in bullets:
        _draw_rounded_card(c2, (96, b_y, W - 96, b_y + 68), radius=18, fill=WHITE, shadow=False)
        d2.ellipse((114, b_y + 13, 156, b_y + 55), fill=MINT + (255,))
        nb2 = d2.textbbox((0, 0), num_s, font=f_num_s2)
        d2.text((135 - (nb2[2] - nb2[0]) // 2, b_y + 19), num_s, font=f_num_s2, fill=WHITE + (255,))
        d2.text((176, b_y + 18), b_txt, font=f_bullet, fill=TEXT_DARK + (255,))
        b_y += 82
    f_note = _load_font("body", 25, "Bold")
    d2.text((104, b_y + 12), "Sprachgefühl ohne Schulgefühl · Tipp: Fürs Vorlesen speichern!", font=f_note, fill=MINT_DARK + (255,))

    _draw_footer_brand(c2, W, H, "2 / 4  >", light_text=mint_bg_s2)
    p2 = os.path.join(out_dir, f"{prefix}_slide2.jpg")
    c2.convert("RGB").save(p2, "JPEG", quality=92, optimize=True)
    paths.append(p2)

    # --- SLIDE 3: Mehrwert (als vertikale Liste ODER 2x2-Raster) oder Kevin & Jan Story ---
    s3_mode = "visitenkarte" if chosen in ("polaroid", "cover_badge") else ("mint_full" if chosen == "magazine" else "cream_dots")
    mint_s3 = s3_mode == "mint_full"
    c3 = _draw_flyer_bg(W, H, mode=s3_mode)
    d3 = ImageDraw.Draw(c3)
    y3 = _draw_pill(c3, W // 2, 54, "Warum Eltern & Kitas es lieben", fill=YELLOW, text_color=TEXT_DARK, font_size=26) + 28

    if focus == "story" and os.path.exists(os.path.join(ASSETS_DIR, "founders_cutout.png")):
        title3 = "Hallo, wir sind Kevin & Jan!"
        tb3 = d3.textbbox((0, 0), title3, font=f_h2)
        d3.text(((W - (tb3[2] - tb3[0])) // 2, y3), title3, font=f_h2, fill=(WHITE if mint_s3 else TEXT_DARK) + (255,))
        y3 += 85
        _draw_rounded_card(c3, (64, y3, W - 64, y3 + 600), radius=34, fill=WHITE)
        fc = Image.open(os.path.join(ASSETS_DIR, "founders_cutout.png")).convert("RGBA")
        bbox_fc = fc.getbbox()
        if bbox_fc:
            fc = fc.crop(bbox_fc)
        fc.thumbnail((880, 565), Image.Resampling.LANCZOS)
        c3.alpha_composite(fc, ((W - fc.width) // 2, y3 + 600 - fc.height))
        _draw_rounded_card(c3, (64, y3 + 630, W - 64, H - 125), radius=30, fill=CREAM if mint_s3 else MINT_LIGHT, shadow=False)
        f_st_b = _load_font("body", 27, "ExtraBold")
        f_st = _load_font("body", 25, "SemiBold")
        d3.text((100, y3 + 658), "Warum wir K wie Kinderbuch machen:", font=f_st_b, fill=MINT_DARK + (255,))
        story_lines = [
            "• Zwei Freunde, gelernte Kfz-Mechatroniker & Ingenieure",
            "• Papas & Hundebesitzer – Idee im Urlaub entstanden",
            "• Bücher mit Herz, Struktur & Spaß für kleine Entdecker",
        ]
        sy3 = y3 + 706
        for sln in story_lines:
            for ln in _wrap_text(d3, sln, f_st, W - 200):
                d3.text((100, sy3), ln, font=f_st, fill=TEXT_DARK + (255,))
                sy3 += 35
            sy3 += 8
    elif extra_photos and len(extra_photos) > 1 and os.path.exists(extra_photos[1]):
        # Zweites eingesandtes Foto gross in Slide 3 einbauen!
        title3 = "Noch mehr Einblicke ins Buch"
        tb3 = d3.textbbox((0, 0), title3, font=f_h2)
        d3.text(((W - (tb3[2] - tb3[0])) // 2, y3), title3, font=f_h2, fill=(WHITE if mint_s3 else TEXT_DARK) + (255,))
        y3 += 82
        _draw_rounded_card(c3, (64, y3, W - 64, y3 + 700), radius=34, fill=WHITE)
        _paste_photo_rounded(c3, extra_photos[1], (84, y3 + 20, W - 84, y3 + 680), radius=24)
        _draw_rounded_card(c3, (64, y3 + 725, W - 64, H - 125), radius=28, fill=CREAM if mint_s3 else MINT_LIGHT, shadow=False)
        f_pt = _load_font("body", 27, "Bold")
        pt = pillars[0] if pillars else "Spielerisch das ABC & erste Grammatik entdecken"
        d3.text((100, y3 + 762), pt[:58], font=f_pt, fill=TEXT_DARK + (255,))
    elif chosen in ("editorial", "magazine", "collage_dual"):
        # 2x2 Karten-Raster statt vertikaler Balken
        title3 = "Was unsere ABC-Bücher besonders macht"
        for ln in _wrap_text(d3, title3, f_h2, W - 120):
            tb3 = d3.textbbox((0, 0), ln, font=f_h2)
            d3.text(((W - (tb3[2] - tb3[0])) // 2, y3), ln, font=f_h2, fill=(WHITE if mint_s3 else TEXT_DARK) + (255,))
            y3 += 58
        y3 += 32
        f_num = _load_font("display", 38, "Bold")
        f_pt = _load_font("body", 26, "Bold")
        cell_w, cell_h, gap = 456, 365, 32
        positions = [
            (68, y3), (68 + cell_w + gap, y3),
            (68, y3 + cell_h + gap), (68 + cell_w + gap, y3 + cell_h + gap),
        ]
        for idx, pt in enumerate(pillars[:4], 1):
            cx, cy = positions[idx - 1]
            _draw_rounded_card(c3, (cx, cy, cx + cell_w, cy + cell_h), radius=30, fill=WHITE)
            badge_col = MINT if idx in (1, 4) else YELLOW
            num_col = WHITE if idx in (1, 4) else TEXT_DARK
            d3.ellipse((cx + 32, cy + 32, cx + 104, cy + 104), fill=badge_col + (255,))
            nb = d3.textbbox((0, 0), str(idx), font=f_num)
            d3.text((cx + 68 - (nb[2] - nb[0]) // 2, cy + 45), str(idx), font=f_num, fill=num_col + (255,))
            py = cy + 128
            for ln in _wrap_text(d3, pt, f_pt, cell_w - 64)[:5]:
                d3.text((cx + 32, py), ln, font=f_pt, fill=TEXT_DARK + (255,))
                py += 38
    else:
        title3 = "Was unsere ABC-Bücher besonders macht"
        for ln in _wrap_text(d3, title3, f_h2, W - 120):
            tb3 = d3.textbbox((0, 0), ln, font=f_h2)
            d3.text(((W - (tb3[2] - tb3[0])) // 2, y3), ln, font=f_h2, fill=(WHITE if mint_s3 else TEXT_DARK) + (255,))
            y3 += 58
        y3 += 26
        f_num = _load_font("display", 34, "Bold")
        f_pt = _load_font("body", 28, "Bold")
        for idx, pt in enumerate(pillars[:4], 1):
            card_h = 175
            _draw_rounded_card(c3, (68, y3, W - 68, y3 + card_h), radius=28, fill=WHITE)
            badge_col = MINT if idx % 2 == 1 else YELLOW
            num_col = WHITE if idx % 2 == 1 else TEXT_DARK
            d3.ellipse((98, y3 + 48, 174, y3 + 124), fill=badge_col + (255,))
            nb = d3.textbbox((0, 0), str(idx), font=f_num)
            d3.text((136 - (nb[2] - nb[0]) // 2, y3 + 65), str(idx), font=f_num, fill=num_col + (255,))
            pt_lines = _wrap_text(d3, pt, f_pt, W - 300)[:3]
            py = y3 + (card_h - len(pt_lines) * 38) // 2
            for ln in pt_lines:
                d3.text((204, py), ln, font=f_pt, fill=TEXT_DARK + (255,))
                py += 38
            y3 += card_h + 24

    _draw_footer_brand(c3, W, H, "3 / 4  >", light_text=mint_s3)
    p3 = os.path.join(out_dir, f"{prefix}_slide3.jpg")
    c3.convert("RGB").save(p3, "JPEG", quality=92, optimize=True)
    paths.append(p3)

    # --- SLIDE 4: Produkt-Showcase & Amazon-CTA (Hintergrund variiert zwischen mint_arc und visitenkarte) ---
    s4_visit = chosen in ("polaroid", "magazine")
    c4 = _draw_flyer_bg(W, H, mode="visitenkarte" if s4_visit else "mint_arc")
    d4 = ImageDraw.Draw(c4)
    y4 = _draw_pill(
        c4, W // 2, 48, _brand_band_pill(book),
        fill=MINT if s4_visit else YELLOW,
        text_color=WHITE if s4_visit else TEXT_DARK,
        font_size=26,
    ) + 24
    f_h4 = _load_font("display", 48, "Bold")
    for ln in _wrap_text(d4, book.get("title", "K wie Kinderbuch"), f_h4, W - 120)[:2]:
        tb4 = d4.textbbox((0, 0), ln, font=f_h4)
        d4.text(((W - (tb4[2] - tb4[0])) // 2, y4), ln, font=f_h4, fill=(TEXT_DARK if s4_visit else WHITE) + (255,))
        y4 += (tb4[3] - tb4[1]) + 10

    c_tiere = os.path.join(ASSETS_DIR, "cover_tiere.jpg")
    c_berufe = os.path.join(ASSETS_DIR, "cover_berufe.jpg")
    short = (book.get("short_name") or "").lower()
    cov_top = max(y4 + 24, 275)
    cov = _cover_path_for_book(book)
    if book.get("is_custom"):
        _draw_rounded_card(c4, (270, cov_top, W - 270, cov_top + 540), radius=28, fill=WHITE)
        _paste_photo_rounded(c4, photo_path, (286, cov_top + 16, W - 286, cov_top + 524), radius=20)
        cov_bot = cov_top + 540
    elif "tiere" in short and "berufe" in short and os.path.exists(c_tiere) and os.path.exists(c_berufe):
        c_fahr = os.path.join(ASSETS_DIR, "cover_fahrzeuge.jpg")
        if os.path.exists(c_fahr):
            for idx_b, cp_b in enumerate((c_tiere, c_berufe, c_fahr)):
                bx = 64 + idx_b * 326
                _draw_rounded_card(c4, (bx, cov_top + 40, bx + 300, cov_top + 340), radius=22, fill=WHITE)
                _paste_photo_rounded(c4, cp_b, (bx + 12, cov_top + 52, bx + 288, cov_top + 328), radius=16)
            cov_bot = cov_top + 370
        else:
            _draw_rounded_card(c4, (74, cov_top, 514, cov_top + 440), radius=24, fill=WHITE)
            _paste_photo_rounded(c4, c_tiere, (88, cov_top + 14, 500, cov_top + 426), radius=18)
            _draw_rounded_card(c4, (566, cov_top, 1006, cov_top + 440), radius=24, fill=WHITE)
            _paste_photo_rounded(c4, c_berufe, (580, cov_top + 14, 992, cov_top + 426), radius=18)
            cov_bot = cov_top + 440
    else:
        _draw_rounded_card(c4, (270, cov_top, W - 270, cov_top + 540), radius=28, fill=WHITE)
        if cov and os.path.exists(cov):
            _paste_photo_rounded(c4, cov, (286, cov_top + 16, W - 286, cov_top + 524), radius=20)
        cov_bot = cov_top + 540

    cta_y = cov_bot + 30
    _draw_rounded_card(c4, (68, cta_y, W - 68, cta_y + 188), radius=30, fill=WHITE)
    f_cta1 = _load_font("display", 38, "Bold")
    f_cta2 = _load_font("body", 26, "SemiBold")
    t_cta1 = f"Entdecke unser {book.get('short_name', 'ABC')}-Buch!"
    tb_c1 = d4.textbbox((0, 0), t_cta1, font=f_cta1)
    d4.text(((W - (tb_c1[2] - tb_c1[0])) // 2, cta_y + 28), t_cta1, font=f_cta1, fill=MINT_DARK + (255,))
    t_cta2 = "Schreib uns dein Lieblingsmotiv in die Kommentare · Link in der Bio!"
    cy = cta_y + 88
    for ln in _wrap_text(d4, t_cta2, f_cta2, W - 180):
        tb_c2 = d4.textbbox((0, 0), ln, font=f_cta2)
        d4.text(((W - (tb_c2[2] - tb_c2[0])) // 2, cy), ln, font=f_cta2, fill=TEXT_DARK + (255,))
        cy += 36

    _paste_logo(c4, W // 2, H - 220, max_h=120)
    _draw_footer_brand(c4, W, H, "4 / 4")
    p4 = os.path.join(out_dir, f"{prefix}_slide4.jpg")
    c4.convert("RGB").save(p4, "JPEG", quality=92, optimize=True)
    paths.append(p4)
    return paths, chosen


def render_pinterest_pin(
    photo_path: str,
    out_path: str,
    book: Dict,
    headline: str,
    bullet_points: List[str],
    layout: Optional[str] = None,
) -> str:
    """Erzeugt einen 2:3 Pinterest Standard-Pin (1000x1500) in wechselnden Layouts."""
    W, H = 1000, 1500
    chosen = layout if layout in ("arc", "editorial", "polaroid") else random.choice(("arc", "editorial", "polaroid"))
    cov_path = _cover_path_for_book(book)

    if chosen == "editorial":
        # Foto fuellt oben 64% vollflaechig, unten abgerundete Mint/Creme-Karte
        canvas = _draw_flyer_bg(W, H, mode="mint_full")
        _paste_photo_rounded(canvas, photo_path, (0, 0, W, 940), radius=0)
        d = ImageDraw.Draw(canvas)
        _draw_rounded_card(canvas, (44, 860, W - 44, H - 44), radius=38, fill=CREAM)
        y = _draw_pill(canvas, W // 2, 892, _brand_band_pill(book), fill=YELLOW, text_color=TEXT_DARK, font_size=23) + 18
        f_h = _load_font("display", 44, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 150)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += (tb[3] - tb[1]) + 8
        if os.path.exists(cov_path):
            _paste_photo_rounded(canvas, cov_path, (82, y + 20, 312, y + 250), radius=16)
        f_b = _load_font("body", 24, "Bold")
        bx, by = 342, y + 28
        for pt in bullet_points[:3]:
            d.ellipse((bx, by + 5, bx + 20, by + 25), fill=MINT + (255,))
            d.line([(bx + 4, by + 15), (bx + 9, by + 20), (bx + 16, by + 10)], fill=WHITE + (255,), width=3)
            for ln in _wrap_text(d, pt, f_b, W - bx - 90)[:2]:
                d.text((bx + 30, by), ln, font=f_b, fill=TEXT_DARK + (255,))
                by += 30
            by += 10
        _draw_pill(canvas, (342 + W - 82) // 2, y + 205, "Jetzt auf Amazon entdecken", fill=MINT, text_color=WHITE, font_size=22, pad_x=24, pad_y=10)
        _paste_logo(canvas, W // 2, H - 158, max_h=92)
    elif chosen == "polaroid":
        canvas = _draw_flyer_bg(W, H, mode="visitenkarte")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 48, _brand_band_pill(book), fill=MINT, text_color=WHITE, font_size=24) + 22
        f_h = _load_font("display", 48, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 110)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += (tb[3] - tb[1]) + 10
        _paste_tilted_card_image(canvas, photo_path, center=(W // 2, 650), img_size=(730, 650), angle=2.2, border=24, bottom_extra=32, radius=18)
        info_top = 1045
        _draw_rounded_card(canvas, (56, info_top, W - 56, H - 135), radius=30, fill=WHITE)
        if os.path.exists(cov_path):
            _paste_photo_rounded(canvas, cov_path, (84, info_top + 24, 324, info_top + 264), radius=16)
        f_b = _load_font("body", 25, "Bold")
        bx, by = 354, info_top + 28
        for pt in bullet_points[:3]:
            d.ellipse((bx, by + 6, bx + 22, by + 28), fill=MINT + (255,))
            d.line([(bx + 5, by + 17), (bx + 10, by + 22), (bx + 17, by + 11)], fill=WHITE + (255,), width=3)
            for ln in _wrap_text(d, pt, f_b, W - bx - 115)[:2]:
                d.text((bx + 34, by), ln, font=f_b, fill=TEXT_DARK + (255,))
                by += 32
            by += 12
        _draw_pill(canvas, (354 + W - 84) // 2, info_top + 216, "Jetzt auf Amazon entdecken", fill=YELLOW, text_color=TEXT_DARK, font_size=22, pad_x=24, pad_y=10)
        _paste_logo(canvas, W // 2, H - 118, max_h=88)
    else:
        # Standard "arc" Flyer-Bogen Pin
        canvas = _draw_flyer_bg(W, H, mode="mint_arc")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 46, _brand_band_pill(book), fill=YELLOW, text_color=TEXT_DARK, font_size=24) + 22
        f_h = _load_font("display", 50, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 110)[:3]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
            y += (tb[3] - tb[1]) + 10

        card_top = max(y + 22, 290)
        card_bot = 1020
        _draw_rounded_card(canvas, (56, card_top, W - 56, card_bot), radius=34, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (74, card_top + 18, W - 74, card_bot - 18), radius=24)

        info_top = card_bot + 28
        _draw_rounded_card(canvas, (56, info_top, W - 56, H - 135), radius=30, fill=WHITE)
        if os.path.exists(cov_path):
            _paste_photo_rounded(canvas, cov_path, (84, info_top + 24, 324, info_top + 264), radius=16)

        f_b = _load_font("body", 25, "Bold")
        bx, by = 354, info_top + 28
        for pt in bullet_points[:3]:
            d.ellipse((bx, by + 6, bx + 22, by + 28), fill=MINT + (255,))
            d.line([(bx + 5, by + 17), (bx + 10, by + 22), (bx + 17, by + 11)], fill=WHITE + (255,), width=3)
            for ln in _wrap_text(d, pt, f_b, W - bx - 115)[:2]:
                d.text((bx + 34, by), ln, font=f_b, fill=TEXT_DARK + (255,))
                by += 32
            by += 12

        _draw_pill(canvas, (354 + W - 84) // 2, info_top + 216, "Jetzt auf Amazon entdecken", fill=MINT, text_color=WHITE, font_size=22, pad_x=24, pad_y=10)
        _paste_logo(canvas, W // 2, H - 118, max_h=88)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
    return out_path


def render_ig_story(
    photo_path: str,
    out_path: str,
    book: Dict,
    headline: str,
    badge: str = "K wie Kinderbuch",
    cta_text: Optional[str] = None,
    subtext: str = "",
    layout: Optional[str] = None,
    focus: str = "",
    abc_sample: Optional[Dict[str, str]] = None,
) -> str:
    """
    Erzeugt eine 9:16 Instagram-Story (1080x1920) passend zu den Feed-Stilen
    (inkl. 3D-Launch-Buehne, clean_photo, warm_sun, spread_open, arc, polaroid, mint, clean)
    mit ehrlichem Bio-Link / Story-CTA (ohne Preis & ohne pausierte DM-Versprechen).
    """
    W, H = 1080, 1920
    story_layouts = tuple(STORY_LAYOUT_TONES.keys())
    chosen = layout if layout in story_layouts else pick_story_layout(story_mode=focus)
    cta = cta_text or "Alle Bücher & Infos in unserer Bio!"
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]

    if focus == "book_launch" and layout is None:
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        v_st = pick_layout_for_focus("book_launch")
        hero = _render_book_launch_hero(
            photo_path=photo_path, badge=badge, headline=headline,
            subline=subtext or "52 ABC-Seiten · 26 Buchstaben & 26 Bildseiten",
            book=book, page_label="", cta_pill=cta, abc_sample=abc_sample, variant=v_st,
        )
        bg_top = hero.getpixel((W // 2, 10))
        bg_bot = hero.getpixel((W // 2, 1340))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, W, 285), fill=bg_top)
        d.rectangle((0, 1590, W, H), fill=bg_bot)
        canvas.alpha_composite(hero, (0, 260))
        _paste_logo(canvas, W // 2, 1735, max_h=145)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_lifestyle":
        # 9:16 Fotorealistische Lifestyle-Buchszene
        res = _render_lifestyle_mockup_image(book, photo_path)
        if res:
            hero_scene, meta = res
            canvas = Image.new("RGBA", (W, H), sbg + (255,))
            top_strip = ImageOps.flip(hero_scene.crop((0, 0, W, 290))).filter(ImageFilter.GaussianBlur(28))
            bot_strip = ImageOps.flip(hero_scene.crop((0, 1060, W, 1350))).filter(ImageFilter.GaussianBlur(28))
            canvas.paste(top_strip, (0, 0))
            canvas.paste(bot_strip, (0, 1630))
            canvas.alpha_composite(hero_scene, (0, 285))
            d = ImageDraw.Draw(canvas)
            grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(grad)
            for i in range(520):
                a = int(235 * (1.0 - i / 520.0) ** 1.15)
                gd.line([(0, i), (W, i)], fill=(252, 249, 242, a))
            for i in range(440):
                a = int(235 * (i / 440.0) ** 1.15)
                gd.line([(0, H - 440 + i), (W, H - 440 + i)], fill=(252, 249, 242, a))
            canvas.alpha_composite(grad)
            d = ImageDraw.Draw(canvas)
            if focus == "book_launch":
                y = _draw_pill(canvas, W // 2, 144, _launch_eyebrow(badge), fill=acc, text_color=WHITE, font_size=23, pad_x=28, pad_y=9) + 16
            else:
                f_e = _load_font("body", 25, "ExtraBold")
                tb_e = d.textbbox((0, 0), badge.upper(), font=f_e)
                d.text(((W - (tb_e[2] - tb_e[0])) // 2, 155), badge.upper(), font=f_e, fill=acc_d + (255,))
                y = 205
            f_ser = _load_font("serif", 58, "Bold")
            for ln in _wrap_text(d, headline, f_ser, W - 120)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_ser)
                d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
                y += 70
            f_sub = _load_font("body", 29, "Bold")
            for ln in _wrap_text(d, subtext or "52 ABC-Seiten voller Struktur & Mitmach-Spaß", f_sub, W - 140)[:2]:
                tb_s = d.textbbox((0, 0), ln, font=f_sub)
                d.text(((W - (tb_s[2] - tb_s[0])) // 2, 1580), ln, font=f_sub, fill=TEXT_DARK + (255,))
            _draw_pill(canvas, W // 2, 1710, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=30, pad_y=13)
            os.makedirs(os.path.dirname(out_path), exist_ok=True)
            canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
            return out_path

    if chosen == "story_3satz_example":
        # Konkrete 3-Satz-Beispiel-Story: echtes Buchmotiv + aufgeschluesselte 3 Saetze + Lern-Erklaerung
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, W, 22), fill=acc + (255,))
        f_hand = _load_font("hand", 48, "Bold")
        d.text((76, 145), "So funktioniert unser 3-Satz-Prinzip:", font=f_hand, fill=acc_d + (255,))
        f_h = _load_font("serif", 52, "Bold")
        y = 212
        for ln in _wrap_text(d, headline, f_h, W - 150)[:2]:
            d.text((76, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += 62

        abc = abc_sample or {}
        bkey = _infer_book_key(book, abc)
        ltr = abc.get("letter", "C")
        word = abc.get("word", "Chamäleon")
        sents = _split_three_sentences(abc.get("text", ""))
        while len(sents) < 3:
            sents = [
                f"Der {word} wird mit Artikel im Singular vorgestellt.",
                "Ein klares Pronomen knüpft direkt daran an.",
                "Der 3. Satz zeigt Plural oder den Lebensraum.",
            ]
        labels = _three_sentence_labels(bkey)
        pdf_m = _resolve_pdf_page(book, abc)
        img_use = pdf_m if (pdf_m and os.path.exists(pdf_m)) else photo_path

        # Beispiel-Header mit rundem Motiv + "C wie Chamaeleon"
        box_top = max(y + 24, 365)
        _draw_rounded_card(canvas, (64, box_top, W - 64, 1435), radius=36, fill=WHITE)
        _paste_circle_photo(canvas, img_use, center=(215, box_top + 135), diameter=210, border_color=acc_l, border_w=8)
        d = ImageDraw.Draw(canvas)
        d.text((345, box_top + 52), "BEISPIEL AUS DEM BUCH", font=_load_font("body", 22, "ExtraBold"), fill=acc_d + (255,))
        d.text((345, box_top + 90), f"{ltr} wie {word}", font=_load_font("display", 54, "Bold"), fill=TEXT_DARK + (255,))
        pill_tag = "Immer gleicher Aufbau"
        f_ptag = _load_font("body", 22, "ExtraBold")
        tb_pt = d.textbbox((0, 0), pill_tag, font=f_ptag)
        cx_pt = 345 + (tb_pt[2] - tb_pt[0]) // 2 + 22
        _draw_pill(canvas, cx_pt, box_top + 185, pill_tag, fill=hi, text_color=TEXT_DARK, font_size=22, pad_x=22, pad_y=8)

        # Die 3 aufgeschluesselten Saetze (sauber linksbuendige Pills bei x=126)
        sy = box_top + 265
        f_lbl = _load_font("body", 21, "ExtraBold")
        for idx in range(3):
            row_col = acc_l if idx % 2 == 0 else sbg
            _draw_rounded_card(canvas, (94, sy, W - 94, sy + 225), radius=24, fill=row_col, shadow=False)
            tb_lbl = d.textbbox((0, 0), labels[idx], font=f_lbl)
            cx_lbl = 126 + (tb_lbl[2] - tb_lbl[0]) // 2 + 20
            _draw_pill(canvas, cx_lbl, sy + 36, labels[idx], fill=acc, text_color=WHITE, font_size=21, pad_x=20, pad_y=7)
            d = ImageDraw.Draw(canvas)
            f_st = _load_font("serif", 32, "Bold")
            ty = sy + 90
            for ln in _wrap_text(d, f"„{sents[idx]}“", f_st, W - 245)[:3]:
                d.text((126, ty), ln, font=f_st, fill=TEXT_DARK + (255,))
                ty += 42
            sy += 245

        # Merksatz-Box unten
        _draw_rounded_card(canvas, (64, 1465, W - 64, 1650), radius=28, fill=acc)
        d = ImageDraw.Draw(canvas)
        f_mer = _load_font("body", 28, "Bold")
        mer_txt = "Immer gleicher Rhythmus – fördert Artikel (der/die/das), Singular & Plural ganz ohne Druck."
        mer_lines = _wrap_text(d, mer_txt, f_mer, W - 180)[:3]
        my = 1465 + (185 - len(mer_lines) * 40) // 2 + 4
        for ln in mer_lines:
            tb_m = d.textbbox((0, 0), ln, font=f_mer)
            d.text(((W - (tb_m[2] - tb_m[0])) // 2, my), ln, font=f_mer, fill=WHITE + (255,))
            my += 40
        _draw_pill(canvas, W // 2, 1730, cta, fill=hi, text_color=TEXT_DARK, font_size=26, pad_x=28, pad_y=12)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_3satz_infographic":
        # Reine 3-Satz-Infografik auf Themenfarbe: Warum 3 gleiche Saetze Kindern helfen
        canvas = Image.new("RGBA", (W, H), acc + (255,))
        d = ImageDraw.Draw(canvas)
        d.ellipse((-120, -100, 380, 400), fill=acc_d + (140,))
        f_eye = _load_font("body", 24, "ExtraBold")
        tb_e = d.textbbox((0, 0), badge.upper(), font=f_eye)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 155), badge.upper(), font=f_eye, fill=hi + (255,))
        f_h = _load_font("serif", 58, "Bold")
        y = 205
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
            y += 70

        steps = [
            ("01", "Immer gleicher Satzaufbau", "Jede Seite folgt derselben Struktur – Kinder erkennen den Rhythmus sofort und fühlen sich sicher."),
            ("02", "Artikel & Pronomen verankern", "Ob der, die, das oder er, sie, es: Kinder hören die richtigen Begleiter beim Vorlesen ganz natürlich."),
            ("03", "Vom Singular zum Plural + Frage", "Erst das einzelne Wort, dann die Mehrzahl (oder der Ort) – und am Ende lädt eine Frage zum Mitsprechen ein."),
        ]
        cy = max(y + 42, 390)
        for num, ttl, desc in steps:
            _draw_rounded_card(canvas, (64, cy, W - 64, cy + 280), radius=34, fill=WHITE)
            d = ImageDraw.Draw(canvas)
            _draw_rounded_card(canvas, (98, cy + 36, 198, cy + 136), radius=24, fill=acc_l, shadow=False)
            f_n = _load_font("display", 46, "Bold")
            tb_n = d.textbbox((0, 0), num, font=f_n)
            d.text((148 - (tb_n[2] - tb_n[0]) // 2, cy + 56), num, font=f_n, fill=acc_d + (255,))
            d.text((226, cy + 38), ttl, font=_load_font("serif", 36, "Bold"), fill=TEXT_DARK + (255,))
            dy = cy + 92
            for ln in _wrap_text(d, desc, _load_font("body", 27, "SemiBold"), W - 320)[:4]:
                d.text((226, dy), ln, font=_load_font("body", 27, "SemiBold"), fill=TEXT_MUTED + (255,))
                dy += 38
            cy += 312

        _paste_3d_book_mockup(canvas, book, photo_path, center=(W - 220, 1525), img_size=(280, 280), angle=4.5)
        d = ImageDraw.Draw(canvas)
        d.text((76, 1410), "Ohne Schulgefühl,", font=_load_font("hand", 54, "Bold"), fill=hi + (255,))
        d.text((76, 1475), "mit ganz viel Vorlesespaß!", font=_load_font("hand", 54, "Bold"), fill=WHITE + (255,))
        _draw_pill(canvas, 330, 1640, cta, fill=hi, text_color=TEXT_DARK, font_size=24, pad_x=28, pad_y=12)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_night_read":
        # Dunkle 9:16 Abend-Vorlesestimmung mit Mond & Goldakzenten
        canvas = _draw_night_bg(W, H)
        d = ImageDraw.Draw(canvas)
        d.text((74, 155), badge.upper(), font=_load_font("body", 25, "ExtraBold"), fill=hi + (255,))
        y = 205
        for ln in _wrap_text(d, headline, _load_font("serif", 60, "Bold"), W - 180)[:3]:
            d.text((74, y), ln, font=_load_font("serif", 60, "Bold"), fill=WHITE + (255,))
            y += 72
        frame_top = max(y + 42, 435)
        frame_bot = 1320
        _draw_rounded_card(canvas, (74, frame_top, W - 74, frame_bot), radius=36, fill=(38, 72, 82), outline=hi, outline_w=5)
        _paste_photo_rounded(canvas, photo_path, (94, frame_top + 20, W - 94, frame_bot - 20), radius=26)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(W - 210, frame_bot - 85), img_size=(260, 260), angle=4.5)
        d = ImageDraw.Draw(canvas)
        d.text((78, 1365), "Für gemütliche Vorlesemomente:", font=_load_font("hand", 52, "Bold"), fill=hi + (255,))
        sy = 1440
        for ln in _wrap_text(d, subtext or "52 ABC-Seiten voll ruhiger Struktur & Mitmach-Fragen.", _load_font("body", 30, "SemiBold"), W - 160)[:3]:
            d.text((78, sy), ln, font=_load_font("body", 30, "SemiBold"), fill=(230, 240, 236, 255))
            sy += 42
        _draw_pill(canvas, W // 2, 1665, cta, fill=hi, text_color=TEXT_DARK, font_size=26, pad_x=30, pad_y=13)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_bento":
        # 9:16 Bento-Kachel-Story
        canvas = Image.new("RGBA", (W, H), (244, 242, 236, 255))
        d = ImageDraw.Draw(canvas)
        d.text((64, 145), badge.upper(), font=_load_font("body", 24, "ExtraBold"), fill=acc_d + (255,))
        y = 188
        for ln in _wrap_text(d, headline, _load_font("display", 54, "Bold"), W - 128)[:2]:
            d.text((64, y), ln, font=_load_font("display", 54, "Bold"), fill=TEXT_DARK + (255,))
            y += 64
        gtop = max(y + 28, 350)
        # Grosse Foto-Kachel oben links + Farb-Stat rechts + 3D/PDF Kachel + Textkachel
        _draw_rounded_card(canvas, (64, gtop, 600, gtop + 690), radius=32, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (78, gtop + 14, 586, gtop + 676), radius=24)
        _draw_rounded_card(canvas, (622, gtop, W - 64, gtop + 320), radius=32, fill=acc)
        d = ImageDraw.Draw(canvas)
        cx_r = (622 + W - 64) // 2
        f_big = _load_font("display", 104, "Bold")
        tb_b = d.textbbox((0, 0), "52", font=f_big)
        d.text((cx_r - (tb_b[2] - tb_b[0]) // 2, gtop + 48), "52", font=f_big, fill=hi + (255,))
        for idx, sl in enumerate(["ABC-Seiten", "26 Buchstaben + 26 Bilder"]):
            tb_s = d.textbbox((0, 0), sl, font=_load_font("body", 24, "Bold"))
            d.text((cx_r - (tb_s[2] - tb_s[0]) // 2, gtop + 185 + idx * 34), sl, font=_load_font("body", 24, "Bold"), fill=WHITE + (255,))
        _draw_rounded_card(canvas, (622, gtop + 344, W - 64, gtop + 690), radius=32, fill=WHITE)
        bkey = _infer_book_key(book, abc_sample)
        gal = get_pdf_sample_images(bkey, count=4) if bkey else []
        if gal:
            _paste_pdf_sample_grid(canvas, gal, (640, gtop + 362, W - 82, gtop + 672), gap=12, radius=16)
        else:
            _paste_3d_book_mockup(canvas, book, photo_path, center=(cx_r, gtop + 515), img_size=(300, 300), angle=3.0)
        _draw_rounded_card(canvas, (64, gtop + 716, W - 64, 1575), radius=32, fill=sbg, outline=acc_l, outline_w=3)
        d = ImageDraw.Draw(canvas)
        d.text((100, gtop + 748), "Darum lieben es Kinder:", font=_load_font("hand", 48, "Bold"), fill=acc_d + (255,))
        sy = gtop + 818
        for ln in _wrap_text(d, subtext or "Klare Struktur, bunte Bilder und Mitmach-Fragen.", _load_font("body", 29, "Bold"), W - 200)[:3]:
            d.text((100, sy), ln, font=_load_font("body", 29, "Bold"), fill=TEXT_DARK + (255,))
            sy += 40
        _draw_pill(canvas, W // 2, 1665, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=30, pad_y=13)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_typo_poster":
        # 9:16 Typo-Poster mit gigantischem Hintergrund-Buchstaben
        canvas = Image.new("RGBA", (W, H), (251, 248, 240, 255))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, W, 24), fill=acc + (255,))
        d.rectangle((0, 0, 26, H), fill=acc_d + (255,))
        glyph = ((abc_sample or {}).get("letter") or "K").upper()[:1]
        l_rgb = LETTER_RGB.get(glyph, acc)
        over_st = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(over_st).text((460, 420), glyph, font=_load_font("display", 940, "Bold"), fill=l_rgb + (34,))
        canvas.alpha_composite(over_st)
        d = ImageDraw.Draw(canvas)
        d.text((84, 165), badge.upper(), font=_load_font("body", 26, "ExtraBold"), fill=acc_d + (255,))
        y = 220
        for ln in _wrap_text(d, headline, _load_font("serif", 66, "Bold"), W - 160)[:3]:
            d.text((84, y), ln, font=_load_font("serif", 66, "Bold"), fill=TEXT_DARK + (255,))
            y += 80
        d.line([(84, y + 22), (380, y + 22)], fill=acc + (255,), width=8)
        pdf_m = _resolve_pdf_page(book, abc_sample)
        img_p = pdf_m if (pdf_m and os.path.exists(pdf_m)) else photo_path
        _paste_tilted_card_image(canvas, img_p, center=(W // 2, 955), img_size=(640, 680), angle=-2.5, border=24, bottom_extra=36, radius=24)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(825, 1280), img_size=(260, 260), angle=5.5)
        d = ImageDraw.Draw(canvas)
        sy = 1410
        for ln in _wrap_text(d, subtext or "Entdeckt unsere ABC-Reihe von A bis Z.", _load_font("body", 30, "SemiBold"), W - 170)[:2]:
            d.text((84, sy), ln, font=_load_font("body", 30, "SemiBold"), fill=TEXT_DARK + (255,))
            sy += 42
        _draw_pill(canvas, W // 2, 1645, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=30, pad_y=13)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_dialog_bubble":
        # 9:16 Dialog- & Sprechblasen-Story
        canvas = Image.new("RGBA", (W, H), acc + (255,))
        d = ImageDraw.Draw(canvas)
        tb_e = d.textbbox((0, 0), badge.upper(), font=_load_font("body", 24, "ExtraBold"))
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 155), badge.upper(), font=_load_font("body", 24, "ExtraBold"), fill=hi + (255,))
        y = 205
        for ln in _wrap_text(d, headline, _load_font("display", 56, "Bold"), W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=_load_font("display", 56, "Bold"))
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=_load_font("display", 56, "Bold"), fill=WHITE + (255,))
            y += 68

        abc = abc_sample or {}
        word = abc.get("word") or "Kinderbuch"
        ltr = abc.get("letter") or "A"
        sents = _split_three_sentences(abc.get("text", ""))
        q_t = (abc.get("task") or subtext or f"Was entdeckst du bei {ltr} wie {word}?").strip()
        a_t = " · ".join(sents[:2]) if sents else "Gleicher Satzaufbau fördert spielend Artikel, Pronomen, Singular & Plural!"

        _draw_rounded_card(canvas, (72, 415, W - 170, 685), radius=34, fill=WHITE)
        d = ImageDraw.Draw(canvas)
        d.polygon([(130, 685), (185, 685), (120, 735)], fill=WHITE + (255,))
        d.text((108, 446), "VORLESE-MOMENT:", font=_load_font("body", 22, "ExtraBold"), fill=acc_d + (255,))
        by = 490
        for ln in _wrap_text(d, f"„{q_t}“", _load_font("body", 33, "Bold"), W - 320)[:3]:
            d.text((108, by), ln, font=_load_font("body", 33, "Bold"), fill=TEXT_DARK + (255,))
            by += 44

        _draw_rounded_card(canvas, (170, 760, W - 72, 1085), radius=34, fill=hi)
        d = ImageDraw.Draw(canvas)
        d.polygon([(W - 185, 1085), (W - 130, 1085), (W - 120, 1135)], fill=hi + (255,))
        d.text((208, 792), f"SO ANTWORTET {ltr} WIE {word.upper()}:", font=_load_font("body", 22, "ExtraBold"), fill=acc_d + (255,))
        by2 = 836
        for ln in _wrap_text(d, f"„{a_t}“", _load_font("body", 31, "Bold"), W - 320)[:4]:
            d.text((208, by2), ln, font=_load_font("body", 31, "Bold"), fill=TEXT_DARK + (255,))
            by2 += 42

        pdf_m = _resolve_pdf_page(book, abc)
        c_img = pdf_m if (pdf_m and os.path.exists(pdf_m)) else photo_path
        _paste_circle_photo(canvas, c_img, center=(265, 1345), diameter=330, border_color=WHITE, border_w=12)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(765, 1355), img_size=(340, 340), angle=4.5)
        _draw_pill(canvas, W // 2, 1655, cta, fill=WHITE, text_color=acc_d, font_size=26, pad_x=30, pad_y=13)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_steckbrief":
        # 9:16 Steckbrief- / Checklisten-Story mit linker Farbsaeule
        canvas = Image.new("RGBA", (W, H), (253, 251, 247, 255))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, 34, H), fill=acc + (255,))
        d.rectangle((34, 0, 42, H), fill=hi + (255,))
        d.text((92, 160), badge.upper(), font=_load_font("body", 25, "ExtraBold"), fill=acc_d + (255,))
        y = 212
        for ln in _wrap_text(d, headline, _load_font("serif", 58, "Bold"), W - 165)[:2]:
            d.text((92, y), ln, font=_load_font("serif", 58, "Bold"), fill=TEXT_DARK + (255,))
            y += 72
        d.line([(92, y + 18), (W - 92, y + 18)], fill=acc_l + (255,), width=4)

        bkey = _infer_book_key(book, abc_sample)
        s_labels = _three_sentence_labels(bkey)
        bullets = [
            f"3-Satz-Prinzip: {s_labels[0].title()} · {s_labels[1].title()} · {s_labels[2].title()}",
            "52 ABC-Seiten (26 Buchstaben + 26 bunte Bildseiten)",
            subtext or "Mitmach-Frage auf jeder Seite – für gemeinsames Sprechen",
        ]
        cy = max(y + 52, 415)
        for pt in bullets:
            _draw_rounded_card(canvas, (92, cy, W - 92, cy + 150), radius=26, fill=sbg, shadow=False, outline=acc_l, outline_w=3)
            d = ImageDraw.Draw(canvas)
            d.ellipse((124, cy + 50, 174, cy + 100), fill=acc + (255,))
            d.line([(137, cy + 75), (147, cy + 86), (162, cy + 64)], fill=WHITE + (255,), width=5)
            ty = cy + 36
            for ln in _wrap_text(d, pt, _load_font("body", 28, "Bold"), W - 320)[:2]:
                d.text((198, ty), ln, font=_load_font("body", 28, "Bold"), fill=TEXT_DARK + (255,))
                ty += 40
            cy += 178

        _paste_photo_rounded(canvas, photo_path, (92, 990, 560, 1465), radius=28)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(790, 1235), img_size=(390, 390), angle=4.5)
        d = ImageDraw.Draw(canvas)
        d.text((96, 1510), "Liebevoll gedacht – für Eltern & Kinder.", font=_load_font("hand", 46, "Bold"), fill=acc_d + (255,))
        _draw_pill(canvas, W // 2, 1660, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=30, pad_y=13)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_quiz_full":
        # Kastenfreie Quiz-Story (ohne weissen Textkasten & ohne Logo-Stempel unten – Platz fuer IG Umfrage/Quiz!)
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        d = ImageDraw.Draw(canvas)
        d.ellipse((-120, -140, 420, 400), fill=hi + (185,))
        d.ellipse((W - 260, H - 360, W + 140, H + 40), fill=acc_l + (185,))
        f_hand = _load_font("hand", 52, "Bold")
        h_eye = "Mitmach-Rätsel für euch:"
        tb_h = d.textbbox((0, 0), h_eye, font=f_hand)
        d.text(((W - (tb_h[2] - tb_h[0])) // 2, 145), h_eye, font=f_hand, fill=acc_d + (255,))
        f_q = _load_font("display", 58, "Bold")
        y = 220
        for ln in _wrap_text(d, headline, f_q, W - 120)[:3]:
            tb = d.textbbox((0, 0), ln, font=f_q)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_q, fill=TEXT_DARK + (255,))
            y += 72
        pdf_m = _resolve_pdf_page(book, abc_sample)
        img_use = pdf_m if (pdf_m and os.path.exists(pdf_m)) else photo_path
        f_top = max(y + 42, 465)
        f_bot = f_top + (W - 156)
        _draw_rounded_card(canvas, (78, f_top, W - 78, f_bot), radius=36, fill=WHITE)
        _paste_photo_rounded(canvas, img_use, (96, f_top + 18, W - 96, f_bot - 18), radius=24)
        # Fragezeichen-Badge
        d.ellipse((W - 195, f_top - 48, W - 55, f_top + 92), fill=acc + (255,), outline=WHITE + (255,), width=7)
        f_qq = _load_font("display", 82, "Bold")
        tb_qq = d.textbbox((0, 0), "?", font=f_qq)
        d.text((W - 125 - (tb_qq[0] + tb_qq[2]) // 2, f_top + 22 - (tb_qq[1] + tb_qq[3]) // 2), "?", font=f_qq, fill=WHITE + (255,))
        _draw_pill(canvas, W // 2, f_bot + 110, cta, fill=acc, text_color=WHITE, font_size=28, pad_x=32, pad_y=14)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "story_quote_note":
        # Kastenfreie Minimal-Notizbuch-Story (Fraunces Serif + Caveat Handschrift + kleines 3D-Cover)
        canvas = Image.new("RGBA", (W, H), (252, 248, 240, 255))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, W, 24), fill=acc + (255,))
        f_eye = _load_font("body", 24, "ExtraBold")
        d.text((96, 175), badge.upper(), font=f_eye, fill=acc_d + (255,))
        d.line([(96, 218), (340, 218)], fill=acc + (255,), width=6)

        f_ser = _load_font("serif", 64, "Bold")
        y = 285
        for ln in _wrap_text(d, headline, f_ser, W - 192)[:4]:
            d.text((96, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
            y += 84

        if subtext:
            f_sub = _load_font("body", 32, "SemiBold")
            sy = max(y + 40, 680)
            for ln in _wrap_text(d, subtext, f_sub, W - 192)[:3]:
                d.text((96, sy), ln, font=f_sub, fill=TEXT_MUTED + (255,))
                sy += 46
            y = sy
        else:
            y = max(y + 40, 720)

        f_sig = _load_font("hand", 54, "Bold")
        d.text((96, y + 36), "– Euer Jan & Kevin", font=f_sig, fill=acc_d + (255,))
        _paste_3d_book_mockup(canvas, book, photo_path, center=(W // 2, 1265), img_size=(400, 400), angle=-3.0)
        _draw_pill(canvas, W // 2, 1615, cta, fill=acc_l, text_color=acc_d, font_size=26, pad_x=28, pad_y=12)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "clean_photo":
        canvas = Image.new("RGBA", (W, H), CREAM + (255,))
        _paste_photo_rounded(canvas, photo_path, (0, 0, W, H), radius=0)
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        grad_h = 780
        for i in range(grad_h):
            alpha = int(225 * ((i / grad_h) ** 1.1))
            gd.line([(0, H - grad_h + i), (W, H - grad_h + i)], fill=(18, 40, 36, alpha))
        canvas.alpha_composite(grad)
        d = ImageDraw.Draw(canvas)
        f_h = _load_font("display", 58, "Bold")
        y = 1415
        for ln in _wrap_text(d, headline, f_h, W - 130)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            lx = (W - (tb[2] - tb[0])) // 2
            d.text((lx + 2, y + 3), ln, font=f_h, fill=(10, 22, 20, 185))
            d.text((lx, y), ln, font=f_h, fill=WHITE + (255,))
            y += 70
        if subtext:
            f_s = _load_font("body", 28, "SemiBold")
            for ln in _wrap_text(d, subtext, f_s, W - 150)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, y + 12), ln, font=f_s, fill=YELLOW + (255,))
                y += 38
        _draw_pill(canvas, W // 2, max(y + 32, 1690), cta, fill=hi, text_color=TEXT_DARK, font_size=26, pad_x=28, pad_y=12)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "warm_sun":
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        d = ImageDraw.Draw(canvas)
        d.ellipse((650, -140, 1250, 460), fill=hi + (155,))
        d.ellipse((-160, 1340, 380, 1880), fill=acc_l + (150,))
        f_e = _load_font("body", 26, "ExtraBold")
        tb_e = d.textbbox((0, 0), badge.upper(), font=f_e)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 120), badge.upper(), font=f_e, fill=acc_d + (255,))
        f_h = _load_font("display", 56, "Bold")
        y = 175
        for ln in _wrap_text(d, headline, f_h, W - 130)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += 68
        card_top = max(y + 34, 360)
        card_bot = 1310
        _draw_rounded_card(canvas, (64, card_top, W - 64, card_bot), radius=34, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (82, card_top + 18, W - 82, card_bot - 18), radius=24)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(W - 210, card_bot - 85), img_size=(250, 250), angle=5.0)
        _draw_rounded_card(canvas, (64, 1385, W - 64, 1595), radius=30, fill=WHITE)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1412
            for ln in _wrap_text(d, subtext, f_s, W - 180)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1502, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=26, pad_y=11)
        else:
            _draw_pill(canvas, W // 2, 1460, cta, fill=acc, text_color=WHITE, font_size=28, pad_x=28, pad_y=14)
        _paste_logo(canvas, W // 2, 1690, max_h=140)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "spread_open":
        canvas = Image.new("RGBA", (W, H), sbg + (255,))
        d = ImageDraw.Draw(canvas)
        f_e = _load_font("body", 26, "ExtraBold")
        tb_e = d.textbbox((0, 0), badge.upper(), font=f_e)
        d.text(((W - (tb_e[2] - tb_e[0])) // 2, 120), badge.upper(), font=f_e, fill=acc_d + (255,))
        f_h = _load_font("display", 54, "Bold")
        y = 175
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += 66
        _draw_open_book_spread(
            canvas, box=(46, max(y + 40, 390), W - 46, 1265),
            book=book, abc_sample=abc_sample or {}, photo_path=photo_path,
        )
        _draw_rounded_card(canvas, (64, 1345, W - 64, 1575), radius=30, fill=WHITE)
        f_s = _load_font("body", 27, "Bold")
        s_txt = subtext or "52 ABC-Seiten · 26 Buchstaben- & 26 Bildseiten"
        sy = 1375
        for ln in _wrap_text(d, s_txt, f_s, W - 180)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_s)
            d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
            sy += 36
        _draw_pill(canvas, W // 2, 1475, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=26, pad_y=12)
        _paste_logo(canvas, W // 2, 1685, max_h=140)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
        return out_path

    if chosen == "clean":
        canvas = Image.new("RGBA", (W, H), WHITE + (255,))
        d = ImageDraw.Draw(canvas)
        d.rectangle((64, 120, 82, 370), fill=acc + (255,))
        f_b = _load_font("body", 28, "ExtraBold")
        d.text((108, 128), badge.upper(), font=f_b, fill=acc_d + (255,))
        f_h = _load_font("display", 56, "Bold")
        hy = 185
        for ln in _wrap_text(d, headline, f_h, W - 180)[:2]:
            d.text((108, hy), ln, font=f_h, fill=TEXT_DARK + (255,))
            hy += 70
        _draw_rounded_card(canvas, (64, 415, W - 64, 1290), radius=34, fill=sbg)
        _paste_photo_rounded(canvas, photo_path, (82, 433, W - 82, 1272), radius=24)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(W - 205, 1215), img_size=(240, 240), angle=5.0)
        _draw_rounded_card(canvas, (64, 1365, W - 64, 1605), radius=30, fill=acc_l, shadow=False)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1392
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1490, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=28, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1445
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=acc_d + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)
    elif chosen == "mint":
        canvas = _draw_flyer_bg(W, H, mode="mint_full")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 115, badge, fill=hi, text_color=TEXT_DARK, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
            y += 70
        card_top = max(y + 30, 360)
        card_bot = 1300
        _draw_rounded_card(canvas, (64, card_top, W - 64, card_bot), radius=38, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (84, card_top + 20, W - 84, card_bot - 20), radius=28)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(W - 205, card_bot - 95), img_size=(250, 250), angle=5.0)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=sbg)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=26, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1442
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=TEXT_DARK + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)
    elif chosen == "polaroid":
        canvas = _draw_flyer_bg(W, H, mode="visitenkarte")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 115, badge, fill=acc, text_color=WHITE, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += 70
        _paste_tilted_card_image(canvas, photo_path, center=(W // 2, 835), img_size=(800, 820), angle=-2.2, border=28, bottom_extra=40, radius=22)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(825, 1185), img_size=(250, 250), angle=5.5)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=WHITE)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=hi, text_color=TEXT_DARK, font_size=26, pad_x=26, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1442
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=acc_d + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)
    else:
        # Standard "arc" Flyer-Story
        canvas = _draw_flyer_bg(W, H, mode="mint_arc")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 115, badge, fill=hi, text_color=TEXT_DARK, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
            y += 70
        card_top = max(y + 30, 380)
        card_bot = 1300
        _draw_rounded_card(canvas, (64, card_top, W - 64, card_bot), radius=38, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (84, card_top + 20, W - 84, card_bot - 20), radius=28)
        _paste_3d_book_mockup(canvas, book, photo_path, center=(W - 205, card_bot - 95), img_size=(250, 250), angle=5.0)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=WHITE)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=acc, text_color=WHITE, font_size=26, pad_x=26, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1442
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=acc_d + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
    return out_path


# =====================================================================
# NEUE DESIGN-WELTEN: BUCHVORSTELLUNG, WORK IN PROGRESS, EINZEL-AUTOREN
# =====================================================================

def _draw_grid_paper_bg(W: int, H: int) -> Image.Image:
    """Atelier-/Notizbuch-Hintergrund auf warmem Creme mit feinem Mint-Raster."""
    canvas = Image.new("RGBA", (W, H), CREAM + (255,))
    d = ImageDraw.Draw(canvas)
    step = 48
    for x in range(0, W, step):
        d.line([(x, 0), (x, H)], fill=(214, 232, 229, 255), width=2)
    for y in range(0, H, step):
        d.line([(0, y), (W, y)], fill=(214, 232, 229, 255), width=2)
    # Dezente Atelier-Kleckse in Sanftgelb
    d.ellipse((-90, H - 240, 210, H + 60), fill=YELLOW + (150,))
    d.ellipse((W - 180, -90, W + 90, 180), fill=MINT_LIGHT + (220,))
    return canvas


def _draw_masking_tape(canvas: Image.Image, cx: int, cy: int, angle: float = -8.0, w: int = 160, h: int = 44) -> None:
    tape = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    td = ImageDraw.Draw(tape)
    td.rounded_rectangle((10, 10, 10 + w, 10 + h), radius=6, fill=YELLOW + (220,), outline=(228, 206, 120, 220), width=2)
    rot = tape.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    canvas.alpha_composite(rot, (cx - rot.width // 2, cy - rot.height // 2))


def _draw_starburst_badge(canvas: Image.Image, cx: int, cy: int, radius: int, line1: str, line2: str = "") -> None:
    d = ImageDraw.Draw(canvas)
    pts = []
    spikes = 20
    for i in range(spikes * 2):
        ang = (math.pi * 2 * i) / (spikes * 2)
        r = radius if i % 2 == 0 else int(radius * 0.84)
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    d.polygon(pts, fill=YELLOW + (255,), outline=WHITE + (255,))
    f1 = _load_font("display", (30 if len(line1) <= 8 else 24) if not line2 else 22, "Bold")
    f2 = _load_font("display", 32, "Bold")
    if line2:
        tb1 = d.textbbox((0, 0), line1, font=f1)
        tb2 = d.textbbox((0, 0), line2, font=f2)
        d.text((cx - (tb1[2] - tb1[0]) // 2, cy - 30), line1, font=f1, fill=TEXT_DARK + (255,))
        d.text((cx - (tb2[2] - tb2[0]) // 2, cy - 2), line2, font=f2, fill=MINT_DARK + (255,))
    else:
        tb1 = d.textbbox((0, 0), line1, font=f1)
        d.text((cx - (tb1[0] + tb1[2]) // 2, cy - (tb1[1] + tb1[3]) // 2), line1, font=f1, fill=TEXT_DARK + (255,))


def _draw_highlight_title(canvas: Image.Image, center_x: int, top_y: int, text: str, max_w: int, font_size: int = 56, text_col: Tuple[int, int, int] = TEXT_DARK, bar_col: Tuple[int, int, int] = YELLOW) -> int:
    d = ImageDraw.Draw(canvas)
    f = _load_font("display", font_size, "Bold")
    y = top_y
    for idx, ln in enumerate(_wrap_text(d, text, f, max_w)[:2]):
        tb = d.textbbox((0, 0), ln, font=f)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        lx = center_x - tw // 2
        if idx == 1 or len(ln) <= 22:
            d.rounded_rectangle((lx - 14, y + th // 2 - 4, lx + tw + 14, y + th + 10), radius=10, fill=bar_col + (245,))
        d.text((lx, y), ln, font=f, fill=text_col + (255,))
        y += th + 18
    return y


# ---------------- 1. NEUE BUCHVORSTELLUNG ----------------

def _draw_spotlight_rays(canvas: Image.Image, center: Tuple[int, int], count: int = 24, radius: int = 1500) -> None:
    """Zeichnet radiale Lichtstrahlen fuer ein echtes Hingucker-Launch-Spotlight."""
    d = ImageDraw.Draw(canvas)
    cx, cy = center
    for i in range(count):
        if i % 2 == 1:
            continue
        a1 = (math.pi * 2 * i) / count
        a2 = (math.pi * 2 * (i + 0.55)) / count
        p1 = (cx + math.cos(a1) * radius, cy + math.sin(a1) * radius)
        p2 = (cx + math.cos(a2) * radius, cy + math.sin(a2) * radius)
        d.polygon([(cx, cy), p1, p2], fill=(108, 184, 174, 125))


def _render_book_launch_hero(
    photo_path: str,
    badge: str,
    headline: str,
    subline: str,
    book: Dict,
    page_label: str = "",
    cta_pill: Optional[str] = None,
    abc_sample: Optional[Dict[str, str]] = None,
    variant: str = "launch_spotlight",
) -> Image.Image:
    W, H = 1080, 1350
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]
    launch_badge = _launch_eyebrow(badge)

    if variant == "launch_lifestyle":
        return _render_lifestyle_hero(
            book=book, photo_path=photo_path, badge=launch_badge, headline=headline,
            subline=subline, page_label=page_label, cta_pill=cta_pill, eyebrow_pill=True,
        )

    if variant == "launch_night":
        return _render_night_canvas(
            photo_path=photo_path, badge=launch_badge, headline=headline, subline=subline,
            book=book, page_label=page_label, cta_pill=cta_pill or "Link in unserer Bio!",
            abc_sample=abc_sample, show_3d_book=True, hand_note="Neu erschienen von uns:", eyebrow_pill=True,
        )

    if variant == "launch_bento":
        b_band = f"BAND {(book or {}).get('band', '1')}" if (book or {}).get("band") else "NEU!"
        return _render_bento_canvas(
            photo_path=photo_path, badge=launch_badge, headline=headline, subline=subline,
            book=book, page_label=page_label, cta_pill=cta_pill or "Alle Bände in der Bio",
            abc_sample=abc_sample, stat_big=b_band, stat_small="Neues Buch · 52 S.", hand_note="Neu erschienen:", eyebrow_pill=True,
        )

    if variant == "launch_poster":
        matched_ltr = (abc_sample or {}).get("letter") if (abc_sample or {}).get("is_page_matched") else "K"
        return _render_typo_poster_canvas(
            photo_path=photo_path, badge=launch_badge, headline=headline, subline=subline,
            book=book, page_label=page_label, cta_pill=cta_pill or "Link in der Bio",
            abc_sample=abc_sample, big_glyph=matched_ltr, show_3d_book=True, eyebrow_pill=True,
        )

    if variant == "launch_split":
        # 50/50 Vertikale Buehnen-Teilung: links Real-Foto vollhoch, rechts Themenfarbe + 3D-Buch
        canvas = Image.new("RGBA", (W, H), acc + (255,))
        _paste_photo_rounded(canvas, photo_path, (0, 0, 500, H), radius=0)
        d = ImageDraw.Draw(canvas)
        d.rectangle((500, 0, 512, H), fill=hi + (255,))

        y = _draw_pill(canvas, 0, 62, launch_badge, fill=hi, text_color=TEXT_DARK, font_size=19, pad_x=18, pad_y=7, left_x=552) + 14
        f_ser = _load_font("serif", 46, "Bold")
        for ln in _wrap_text(d, headline, f_ser, W - 590)[:3]:
            d.text((552, y), ln, font=f_ser, fill=WHITE + (255,))
            y += 58

        _paste_3d_book_mockup(canvas, book, photo_path, center=(795, 725), img_size=(410, 410), angle=3.0)
        b1, b2 = _band_badge_lines(book)
        _draw_starburst_badge(canvas, 965, 480, 70, b1, b2)

        f_sub = _load_font("body", 25, "Bold")
        sy = 1035
        for ln in _wrap_text(d, subline, f_sub, W - 590)[:2]:
            d.text((552, sy), ln, font=f_sub, fill=hi + (255,))
            sy += 34
        cta_t = cta_pill or ("Wischen & entdecken >>" if page_label else "Link in der Bio")
        _draw_pill(canvas, 785, 1175, cta_t, fill=WHITE, text_color=acc_d, font_size=22, pad_x=24, pad_y=11)
        _draw_footer_brand(canvas, W, H, page_label, light_text=True)
        return canvas

    if variant == "launch_editorial":
        # Klare Verlags-/Magazin-Enthuellungsbuehne auf Warm-Weiss mit zentriertem 3D-Buch
        canvas = Image.new("RGBA", (W, H), (253, 251, 246, 255))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, W, 16), fill=acc + (255,))
        y = _draw_pill(canvas, W // 2, 50, launch_badge, fill=acc, text_color=WHITE, font_size=22, pad_x=26, pad_y=8) + 16

        f_ser = _load_font("serif", 58, "Bold")
        for ln in _wrap_text(d, headline, f_ser, W - 140)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_ser)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_ser, fill=TEXT_DARK + (255,))
            y += 70
        d.line([(W // 2 - 120, y + 14), (W // 2 + 120, y + 14)], fill=acc + (255,), width=5)

        _paste_3d_book_mockup(canvas, book, photo_path, center=(W // 2, 665), img_size=(540, 540), angle=-2.5)
        b1, b2 = _band_badge_lines(book)
        _draw_starburst_badge(canvas, 865, 420, 76, b1, b2)

        f_sub = _load_font("body", 27, "Bold")
        sub_lns = _wrap_text(d, subline, f_sub, W - 160)[:2]
        sy = 1022 if len(sub_lns) > 1 else 1048
        for ln in sub_lns:
            tb_s = d.textbbox((0, 0), ln, font=f_sub)
            d.text(((W - (tb_s[2] - tb_s[0])) // 2, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
            sy += 35
        cta_t = cta_pill or ("Jetzt reinblättern >>" if page_label else "Mehr dazu in unserer Bio")
        _draw_pill(canvas, W // 2, max(1142, sy + 14), cta_t, fill=acc, text_color=WHITE, font_size=24)
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    # Variante 1: "launch_spotlight" (3D-Taschenbuch + Anschauungsfoto auf Themen-Buehne)
    canvas = Image.new("RGBA", (W, H), sbg + (255,))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, W, 620), fill=acc + (255,))
    for step in range(180):
        t = step / 180.0
        col = tuple(int(acc[i] * (1 - t) + sbg[i] * t) for i in range(3)) + (255,)
        d.line([(0, 520 + step), (W, 520 + step)], fill=col)

    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((80, 320, 980, 1080), fill=hi + (95,))
    halo = halo.filter(ImageFilter.GaussianBlur(45))
    canvas.alpha_composite(halo)
    d = ImageDraw.Draw(canvas)

    y = _draw_pill(canvas, W // 2, 46, launch_badge, fill=hi, text_color=TEXT_DARK, font_size=22, pad_x=26, pad_y=8) + 14

    f_h = _load_font("display", 58, "Bold")
    for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_h)
        lx = (W - (tb[2] - tb[0])) // 2
        d.text((lx + 2, y + 3), ln, font=f_h, fill=(24, 54, 49, 130))
        d.text((lx, y), ln, font=f_h, fill=WHITE + (255,))
        y += 68

    _paste_3d_book_mockup(canvas, book, photo_path, center=(365, 680), img_size=(480, 480), angle=-4.0)

    fbox = (595, 535, 1005, 945)
    _draw_rounded_card(canvas, (fbox[0] - 10, fbox[1] - 10, fbox[2] + 10, fbox[3] + 10), radius=215, fill=WHITE)
    mask = Image.new("L", (410, 410), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 410, 410), fill=255)
    im = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGBA")
    fitted = ImageOps.fit(im, (410, 410), method=Image.Resampling.LANCZOS)
    canvas.paste(fitted, (fbox[0], fbox[1]), mask)

    b1, b2 = _band_badge_lines(book)
    _draw_starburst_badge(canvas, 895, 455, 78, b1, b2)

    _draw_rounded_card(canvas, (76, 1028, W - 76, 1236), radius=30, fill=WHITE)
    f_sub = _load_font("body", 26, "Bold")
    sub_lns = _wrap_text(d, subline, f_sub, W - 190)[:2]
    sy = 1048 if len(sub_lns) > 1 else 1068
    for ln in sub_lns:
        tb = d.textbbox((0, 0), ln, font=f_sub)
        d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
        sy += 34
    cta_txt = cta_pill or ("Jetzt entdecken & nach rechts wischen >>" if page_label else "Alle Infos über den Link in unserer Bio")
    _draw_pill(canvas, W // 2, max(1146, sy + 14), cta_txt, fill=acc, text_color=WHITE, font_size=24)

    _draw_footer_brand(canvas, W, H, page_label)
    return canvas


def _render_book_launch_carousel(
    photo_path: str,
    out_dir: str,
    prefix: str,
    book: Dict,
    badge: str,
    headline: str,
    subline: str,
    pillars: List[str],
    abc_sample: Dict[str, str],
    extra_photos: Optional[List[str]] = None,
    variant: str = "launch_spotlight",
) -> Tuple[List[str], str]:
    W, H = 1080, 1350
    paths: List[str] = []

    c1 = _render_book_launch_hero(
        photo_path, badge, headline, subline, book,
        page_label="1 / 4  >", abc_sample=abc_sample, variant=variant,
    )
    p1 = os.path.join(out_dir, f"{prefix}_slide1.jpg")
    c1.convert("RGB").save(p1, "JPEG", quality=92, optimize=True)
    paths.append(p1)

    # Slide 2: Aufgeschlagene Doppelseite ("Wie im echten Buch")
    c2 = _draw_flyer_bg(W, H, mode="mint_full")
    d2 = ImageDraw.Draw(c2)
    y2 = _draw_pill(c2, W // 2, 48, "Blick ins aufgeschlagene Buch", fill=YELLOW, text_color=TEXT_DARK, font_size=25) + 20
    f_h2 = _load_font("display", 48, "Bold")
    t2 = "Links klare Sätze · Rechts bunt entdecken"
    tb2 = d2.textbbox((0, 0), t2, font=f_h2)
    d2.text(((W - (tb2[2] - tb2[0])) // 2, y2), t2, font=f_h2, fill=WHITE + (255,))

    _draw_open_book_spread(
        c2,
        box=(46, 225, W - 46, 1085),
        book=book,
        abc_sample=abc_sample,
        photo_path=photo_path,
        extra_photos=extra_photos,
    )

    _draw_rounded_card(c2, (46, 1135, W - 46, 1255), radius=24, fill=WHITE, shadow=False)
    f_n2 = _load_font("body", 28, "Bold")
    note2 = "Jeder Buchstabe folgt derselben ruhigen Struktur – ohne Schulgefühl."
    tb_n2 = d2.textbbox((0, 0), note2, font=f_n2)
    d2.text(((W - (tb_n2[2] - tb_n2[0])) // 2, 1178), note2, font=f_n2, fill=TEXT_DARK + (255,))
    _draw_footer_brand(c2, W, H, "2 / 4  >", light_text=True)
    p2 = os.path.join(out_dir, f"{prefix}_slide2.jpg")
    c2.convert("RGB").save(p2, "JPEG", quality=92, optimize=True)
    paths.append(p2)

    # Slide 3: Buntes Alphabet-Band + Highlight-Streifen
    c3 = _draw_flyer_bg(W, H, mode="cream_dots")
    d3 = ImageDraw.Draw(c3)
    # Buntes A-Z Buchstabenband oben
    alpha_letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    ax = 48
    f_az = _load_font("display", 34, "Bold")
    for ch in alpha_letters:
        col = LETTER_RGB.get(ch, MINT_DARK)
        d3.text((ax, 54), ch, font=f_az, fill=col + (255,))
        ax += 38

    y3 = _draw_highlight_title(c3, W // 2, 130, f"Das macht „{book.get('short_name', 'K wie Kinderbuch')}“ besonders", W - 120, font_size=48)
    y3 += 18
    for idx, pt in enumerate(pillars[:4], 1):
        _draw_rounded_card(c3, (64, y3, W - 64, y3 + 170), radius=26, fill=WHITE)
        d3.rounded_rectangle((88, y3 + 42, 174, y3 + 128), radius=22, fill=(YELLOW if idx % 2 else MINT) + (255,))
        f_num = _load_font("display", 42, "Bold")
        d3.text((117, y3 + 58), f"0{idx}" if idx < 10 else str(idx), font=f_num, fill=(TEXT_DARK if idx % 2 else WHITE) + (255,))
        f_pt = _load_font("body", 28, "Bold")
        lines = _wrap_text(d3, pt, f_pt, W - 290)[:3]
        py = y3 + (170 - len(lines) * 38) // 2
        for ln in lines:
            d3.text((202, py), ln, font=f_pt, fill=TEXT_DARK + (255,))
            py += 38
        y3 += 192

    _draw_pill(c3, W // 2, y3 + 22, "52 ABC-Seiten · 26 Buchstaben- & 26 Bildseiten", fill=MINT, text_color=WHITE, font_size=26)
    _draw_footer_brand(c3, W, H, "3 / 4  >")
    p3 = os.path.join(out_dir, f"{prefix}_slide3.jpg")
    c3.convert("RGB").save(p3, "JPEG", quality=92, optimize=True)
    paths.append(p3)

    # Slide 4: Duo / Einzel Showcase & Amazon-CTA
    c4 = _draw_flyer_bg(W, H, mode="mint_arc")
    d4 = ImageDraw.Draw(c4)
    y4 = _draw_pill(c4, W // 2, 48, _brand_band_pill(book, prefix="Taschenbuch") if not book.get("is_custom") else "Neues Kinderbuch-Thema", fill=YELLOW, text_color=TEXT_DARK, font_size=26) + 22
    f_h4 = _load_font("display", 50, "Bold")
    for ln in _wrap_text(d4, book.get("title", "K wie Kinderbuch"), f_h4, W - 120)[:2]:
        tb4 = d4.textbbox((0, 0), ln, font=f_h4)
        d4.text(((W - (tb4[2] - tb4[0])) // 2, y4), ln, font=f_h4, fill=WHITE + (255,))
        y4 += 64

    _paste_3d_book_mockup(c4, book, photo_path, center=(W // 2, 575), img_size=(500, 500), angle=2.5)
    sb1, sb2 = _band_badge_lines(book)
    _draw_starburst_badge(c4, 835, 395, 80, sb1, sb2)

    _draw_rounded_card(c4, (64, 900, W - 64, 1110), radius=30, fill=WHITE)
    f_c1 = _load_font("display", 40, "Bold")
    t_c1 = f"Thema: {book.get('short_name', 'Neu')}" if book.get("is_custom") else "Schreib’s in die Kommentare!"
    tb_c1 = d4.textbbox((0, 0), t_c1, font=f_c1)
    d4.text(((W - (tb_c1[2] - tb_c1[0])) // 2, 935), t_c1, font=f_c1, fill=MINT_DARK + (255,))
    f_c2 = _load_font("body", 27, "Bold")
    t_c2 = (
        "Verrate uns in den Kommentaren, wie dir unser neues Thema gefällt!"
        if book.get("is_custom")
        else "Welches Motiv ist euer Favorit? Den Link zum Buch findest du in unserer Bio!"
    )
    cy = 1005
    for ln in _wrap_text(d4, t_c2, f_c2, W - 200):
        tb_c2 = d4.textbbox((0, 0), ln, font=f_c2)
        d4.text(((W - (tb_c2[2] - tb_c2[0])) // 2, cy), ln, font=f_c2, fill=TEXT_DARK + (255,))
        cy += 38
    _paste_logo(c4, W // 2, 1135, max_h=125)
    _draw_footer_brand(c4, W, H, "4 / 4")
    p4 = os.path.join(out_dir, f"{prefix}_slide4.jpg")
    c4.convert("RGB").save(p4, "JPEG", quality=92, optimize=True)
    paths.append(p4)
    return paths, variant


# ---------------- 2. WORK IN PROGRESS ----------------

def _render_wip_hero(
    photo_path: str,
    badge: str,
    headline: str,
    subline: str,
    book: Dict,
    page_label: str = "",
    cta_pill: Optional[str] = None,
    variant: str = "wip_studio",
) -> Image.Image:
    W, H = 1080, 1350
    canvas = _draw_grid_paper_bg(W, H)
    d = ImageDraw.Draw(canvas)

    if variant == "wip_checklist":
        return _render_steckbrief_canvas(
            photo_path=photo_path, badge=badge or "WORK IN PROGRESS", headline=headline, subline=subline,
            bullets=[
                "01. Idee & Wortwahl passend zu A–Z",
                "02. 3-Satz-Planung + Mitmach-Frage prüfen",
                "03. Illustration & Seitenlayout gestalten",
                "04. Probedruck & echter Kinder-Check",
            ],
            book=book, page_label=page_label, hand_note="So entsteht's!",
        )

    if variant == "wip_bento":
        return _render_bento_canvas(
            photo_path=photo_path, badge=badge or "WERKSTATT-EINBLICK", headline=headline, subline=subline,
            book=book, page_label=page_label, cta_pill=cta_pill or "Hinter den Kulissen",
            stat_big="4", stat_small="Schritte bis zum Buch", hand_note="Vom Entwurf zum Buch:",
        )

    if variant == "wip_night":
        return _render_night_canvas(
            photo_path=photo_path, badge=badge or "ABEND-WERKSTATT", headline=headline, subline=subline,
            book=book, page_label=page_label, cta_pill=cta_pill or "Was meint ihr dazu?",
            show_3d_book=False, hand_note="Feinschliff am Abend:",
        )

    if variant == "wip_strip":
        # Atelier-Filmstreifen: Handschrift-Spalte links + 2 Prozess-Schritte + fertiges Buch rechts
        f_hand_big = _load_font("hand", 54, "Bold")
        d.text((64, 58), "Aus unserer Werkstatt:", font=f_hand_big, fill=MINT_DARK + (255,))
        f_h = _load_font("display", 48, "Bold")
        y = 128
        for ln in _wrap_text(d, headline, f_h, W - 128)[:2]:
            d.text((64, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += 58

        # 2 grosse Prozess-Karten + 3D-Buch unten rechts
        _paste_tilted_card_image(canvas, photo_path, center=(360, 625), img_size=(540, 440), angle=-2.5, border=20, bottom_extra=48, radius=18)
        _draw_masking_tape(canvas, 170, 390, angle=-20.0, w=135, h=36)
        d.text((140, 815), "1. Erster Entwurf", font=_load_font("hand", 40, "Bold"), fill=TEXT_DARK + (255,))

        _paste_3d_book_mockup(canvas, book, photo_path, center=(775, 815), img_size=(380, 380), angle=3.5)
        d.text((665, 540), "2. Fertiges Buch!", font=_load_font("hand", 42, "Bold"), fill=MINT_DARK + (255,))

        _draw_rounded_card(canvas, (64, 1080, W - 64, 1228), radius=24, fill=WHITE)
        f_s = _load_font("body", 27, "Bold")
        for ln in _wrap_text(d, subline, f_s, W - 160)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_s)
            d.text(((W - (tb[2] - tb[0])) // 2, 1110), ln, font=f_s, fill=TEXT_DARK + (255,))
            break
        _draw_footer_brand(canvas, W, H, page_label)
        return canvas

    # Standard Atelier-Variante: "wip_studio" mit Handschrift-Notiz
    d.rectangle((0, 0, W, 132), fill=MINT + (255,))
    _draw_pill(canvas, W // 2, 34, badge.upper(), fill=YELLOW, text_color=TEXT_DARK, font_size=24)

    y = _draw_highlight_title(canvas, W // 2, 165, headline, W - 120, font_size=50)
    sy_dots = max(y + 42, 290)
    d.line([(210, sy_dots), (W - 210, sy_dots)], fill=MINT + (255,), width=6)
    for idx, x in enumerate((210, 430, 650, 870), 1):
        fill_c = MINT if idx == 1 else WHITE
        txt_c = WHITE if idx == 1 else MINT_DARK
        d.ellipse((x - 26, sy_dots - 26, x + 26, sy_dots + 26), fill=fill_c + (255,), outline=MINT + (255,), width=4)
        d.text((x - 14, sy_dots - 17), f"0{idx}", font=_load_font("body", 22, "ExtraBold"), fill=txt_c + (255,))

    _paste_tilted_card_image(canvas, photo_path, center=(W // 2, 710), img_size=(760, 500), angle=-1.8, border=24, bottom_extra=52, radius=18)
    _draw_masking_tape(canvas, 300, 445, angle=-22.0, w=150, h=40)
    _draw_masking_tape(canvas, 785, 455, angle=19.0, w=150, h=40)
    f_hand = _load_font("hand", 40, "Bold")
    ht = "Idee -> Entwurf -> Probedruck"
    tb_h = d.textbbox((0, 0), ht, font=f_hand)
    d.text(((W - (tb_h[2] - tb_h[0])) // 2, 955), ht, font=f_hand, fill=MINT_DARK + (255,))

    _draw_rounded_card(canvas, (64, 1065, W - 64, 1235), radius=26, fill=WHITE)
    f_sub = _load_font("body", 28, "Bold")
    sy = 1090
    for ln in _wrap_text(d, subline, f_sub, W - 180)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_sub)
        d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_sub, fill=TEXT_DARK + (255,))
        sy += 38
    _draw_pill(canvas, W // 2, 1168, cta_pill or "Einblick in unsere Buch-Entstehung", fill=MINT, text_color=WHITE, font_size=23)
    _draw_footer_brand(canvas, W, H, page_label)
    return canvas


def _render_wip_carousel(
    photo_path: str,
    out_dir: str,
    prefix: str,
    book: Dict,
    badge: str,
    headline: str,
    subline: str,
    abc_sample: Dict[str, str],
    extra_photos: Optional[List[str]] = None,
    variant: str = "wip_studio",
) -> Tuple[List[str], str]:
    W, H = 1080, 1350
    paths: List[str] = []

    c1 = _render_wip_hero(photo_path, badge, headline, subline, book, page_label="1 / 4  >", variant=variant)
    p1 = os.path.join(out_dir, f"{prefix}_slide1.jpg")
    c1.convert("RGB").save(p1, "JPEG", quality=92, optimize=True)
    paths.append(p1)

    # Slide 2: Schritt 1 & 2 (Idee + 3-Satz-Struktur)
    c2 = _draw_grid_paper_bg(W, H)
    d2 = ImageDraw.Draw(c2)
    y2 = _draw_pill(c2, W // 2, 48, "Schritt 1 & 2 · Idee & Struktur", fill=MINT, text_color=WHITE, font_size=25) + 22
    y2 = _draw_highlight_title(c2, W // 2, y2, "So entsteht Text & Konzept", W - 120, font_size=48) + 18

    steps_12 = [
        ("01", "Wort & Buchstabe wählen", f"Wir suchen Begriffe von A bis Z, die Kinder aus dem Alltag kennen – z. B. {abc_sample.get('letter', 'A')} wie {abc_sample.get('word', 'Affe')}."),
        ("02", "Feste 3-Satz-Struktur bauen", "Satz 1: Artikel + Singular · Satz 2: Pronomen · Satz 3: Plural oder Arbeitsort – plus eine Mitmach-Frage."),
    ]
    for num, stitle, stext in steps_12:
        _draw_rounded_card(c2, (64, y2, W - 64, y2 + 390), radius=30, fill=WHITE)
        d2.ellipse((96, y2 + 38, 186, y2 + 128), fill=YELLOW + (255,), outline=MINT + (255,), width=5)
        d2.text((116, y2 + 56), num, font=_load_font("display", 42, "Bold"), fill=TEXT_DARK + (255,))
        d2.text((216, y2 + 58), stitle, font=_load_font("display", 38, "Bold"), fill=MINT_DARK + (255,))
        ty = y2 + 155
        f_bt = _load_font("body", 29, "SemiBold")
        for ln in _wrap_text(d2, stext, f_bt, W - 210)[:4]:
            d2.text((96, ty), ln, font=f_bt, fill=TEXT_DARK + (255,))
            ty += 42
        y2 += 435

    _draw_footer_brand(c2, W, H, "2 / 4  >")
    p2 = os.path.join(out_dir, f"{prefix}_slide2.jpg")
    c2.convert("RGB").save(p2, "JPEG", quality=92, optimize=True)
    paths.append(p2)

    # Slide 3: Schritt 3 & 4 (Illustration & Kinder-Check)
    c3 = _draw_grid_paper_bg(W, H)
    d3 = ImageDraw.Draw(c3)
    y3 = _draw_pill(c3, W // 2, 48, "Schritt 3 & 4 · Illustration & Drucktest", fill=MINT, text_color=WHITE, font_size=25) + 22
    y3 = _draw_highlight_title(c3, W // 2, y3, "Aus der Skizze wird eine Buchseite", W - 120, font_size=46) + 18

    img3 = extra_photos[1] if (extra_photos and len(extra_photos) > 1 and os.path.exists(extra_photos[1])) else photo_path
    _draw_rounded_card(c3, (64, y3, W - 64, y3 + 600), radius=30, fill=WHITE)
    _paste_photo_rounded(c3, img3, (84, y3 + 20, W - 84, y3 + 580), radius=22)
    _draw_masking_tape(c3, 210, y3 + 10, angle=-14.0, w=140, h=38)
    _draw_masking_tape(c3, W - 210, y3 + 10, angle=14.0, w=140, h=38)

    box_y3 = y3 + 632
    _draw_rounded_card(c3, (64, box_y3, W - 64, H - 115), radius=28, fill=WHITE)
    d3.text((98, box_y3 + 28), "03 & 04 · Farbe, Layout & Kinder-Check", font=_load_font("display", 34, "Bold"), fill=MINT_DARK + (255,))
    f_t3 = _load_font("body", 27, "SemiBold")
    ty3 = box_y3 + 88
    for ln in _wrap_text(d3, "Erst wenn Illustration, Schriftgröße und Farben im Probedruck stimmen und Kinder direkt mitraten wollen, geht das Buch online.", f_t3, W - 200)[:3]:
        d3.text((98, ty3), ln, font=f_t3, fill=TEXT_DARK + (255,))
        ty3 += 38
    _draw_footer_brand(c3, W, H, "3 / 4  >")
    p3 = os.path.join(out_dir, f"{prefix}_slide3.jpg")
    c3.convert("RGB").save(p3, "JPEG", quality=92, optimize=True)
    paths.append(p3)

    # Slide 4: Vom Entwurf zum fertigen Buch + Community Frage
    c4 = _draw_flyer_bg(W, H, mode="mint_arc")
    d4 = ImageDraw.Draw(c4)
    y4 = _draw_pill(c4, W // 2, 48, "Vom Schreibtisch ins Kinderzimmer", fill=YELLOW, text_color=TEXT_DARK, font_size=25) + 22
    t4 = "Welches Thema wünscht ihr euch?"
    tb4 = d4.textbbox((0, 0), t4, font=_load_font("display", 48, "Bold"))
    d4.text(((W - (tb4[2] - tb4[0])) // 2, y4), t4, font=_load_font("display", 48, "Bold"), fill=WHITE + (255,))

    # Vorher / Entwurf links -> Fertiges Buch rechts
    _draw_rounded_card(c4, (64, 295, 484, 735), radius=26, fill=WHITE)
    _paste_photo_rounded(c4, photo_path, (80, 311, 468, 719), radius=18)
    _draw_pill(c4, 274, 755, "ENTWURF", fill=YELLOW, text_color=TEXT_DARK, font_size=22, pad_x=20, pad_y=8)

    d4.text((496, 485), ">>", font=_load_font("display", 68, "Bold"), fill=MINT_DARK + (255,))

    cov = _cover_path_for_book(book)
    _draw_rounded_card(c4, (596, 295, W - 64, 735), radius=26, fill=WHITE)
    if os.path.exists(cov):
        _paste_photo_rounded(c4, cov, (612, 311, W - 80, 719), radius=18)
    _draw_pill(c4, 806, 755, "FERTIGES BUCH", fill=MINT, text_color=WHITE, font_size=22, pad_x=20, pad_y=8)

    _draw_rounded_card(c4, (64, 855, W - 64, 1085), radius=28, fill=WHITE)
    tb_k = d4.textbbox((0, 0), "Was sollen wir als Nächstes malen?", font=_load_font("display", 38, "Bold"))
    d4.text(((W - (tb_k[2] - tb_k[0])) // 2, 888), "Was sollen wir als Nächstes malen?", font=_load_font("display", 38, "Bold"), fill=MINT_DARK + (255,))
    msg4 = "Schreibt uns eure Wunsch-Idee in die Kommentare · Link zum Buch in der Bio!"
    cy4 = 955
    for ln in _wrap_text(d4, msg4, _load_font("body", 27, "Bold"), W - 180):
        tb_m4 = d4.textbbox((0, 0), ln, font=_load_font("body", 27, "Bold"))
        d4.text(((W - (tb_m4[2] - tb_m4[0])) // 2, cy4), ln, font=_load_font("body", 27, "Bold"), fill=TEXT_DARK + (255,))
        cy4 += 36
    _paste_logo(c4, W // 2, 1115, max_h=130)
    _draw_footer_brand(c4, W, H, "4 / 4")
    p4 = os.path.join(out_dir, f"{prefix}_slide4.jpg")
    c4.convert("RGB").save(p4, "JPEG", quality=92, optimize=True)
    paths.append(p4)
    return paths, variant


# ---------------- 3. EINZELVORSTELLUNG KEVIN / JAN ----------------

def _render_founder_hero(
    photo_path: str,
    person: str,
    badge: str,
    headline: str,
    subline: str,
    book: Dict,
    page_label: str = "",
    cta_pill: Optional[str] = None,
    variant: str = "portrait_card",
) -> Image.Image:
    W, H = 1080, 1350
    name = "KEVIN" if person == "kevin" else "JAN"
    name_nice = "Kevin" if person == "kevin" else "Jan"
    quote = (
        "„Ich liebe es, Dinge verständlich zu strukturieren.“"
        if person == "kevin"
        else "„Wie zeige ich meinem Kind die Welt am besten?“"
    )

    if variant == "portrait_night":
        return _render_night_canvas(
            photo_path=photo_path, badge=f"DAS IST {name}", headline=headline,
            subline=f"{quote} — {subline}", book=book, page_label=page_label,
            cta_pill=cta_pill, show_3d_book=False, hand_note=f"– Euer {name_nice}",
        )

    if variant == "portrait_desk":
        bullets = (
            [
                "Name: Kevin Müllerschön (Anfang 30)",
                "Beruf: Kfz-Mechatroniker & Ingenieur",
                "Fokus: Struktur, Logik & 3-Satz-Aufbau",
                "Inspiriert durch Spaziergänge mit Lucie & Skadi",
            ]
            if person == "kevin"
            else [
                "Name: Jan Frenz (Anfang 30 & Papa)",
                "Beruf: Kfz-Mechatroniker & Ingenieur",
                "Idee: Entstanden im Kroatien-Urlaub als Papa",
                "Liebt gemeinsame Vorlesezeit & Kinderblicke",
            ]
        )
        return _render_steckbrief_canvas(
            photo_path=photo_path, badge=f"STECKBRIEF · {name}", headline=headline,
            subline=quote, bullets=bullets, book=book, page_label=page_label,
            hand_note=f"– Euer {name_nice}",
        )

    if variant == "portrait_bento":
        return _render_bento_canvas(
            photo_path=photo_path, badge=f"AUTOR · {name}", headline=headline,
            subline=quote, book=book, page_label=page_label, cta_pill=cta_pill,
            stat_big=name[0], stat_small=f"Team {name_nice}", hand_note=f"– Euer {name_nice}",
        )

    if variant == "portrait_split":
        # 50/50 Editorial Portrait: links hohes Bild, rechts Steckbrief + Handschrift-Zitat
        canvas = Image.new("RGBA", (W, H), (252, 248, 240, 255))
        _paste_photo_rounded(canvas, photo_path, (0, 0, 520, H), radius=0)
        d = ImageDraw.Draw(canvas)
        d.rectangle((520, 0, 532, H), fill=MINT + (255,))
        d.text((572, 110), "AUTOREN-TEAM", font=_load_font("body", 23, "ExtraBold"), fill=MINT_DARK + (255,))
        d.text((572, 152), f"DAS IST {name}", font=_load_font("display", 58, "Bold"), fill=TEXT_DARK + (255,))
        d.line([(572, 232), (830, 232)], fill=YELLOW + (255,), width=7)

        f_sub = _load_font("body", 28, "Bold")
        sy = 278
        for ln in _wrap_text(d, subline, f_sub, W - 620)[:3]:
            d.text((572, sy), ln, font=f_sub, fill=TEXT_MUTED + (255,))
            sy += 38

        f_q = _load_font("serif", 38, "Bold")
        qy = 520
        for ln in _wrap_text(d, quote, f_q, W - 620)[:4]:
            d.text((572, qy), ln, font=f_q, fill=TEXT_DARK + (255,))
            qy += 50

        d.text((572, qy + 38), f"– Euer {name_nice}", font=_load_font("hand", 52, "Bold"), fill=MINT_DARK + (255,))
        _paste_3d_book_mockup(canvas, book, photo_path, center=(795, 1020), img_size=(250, 250), angle=4.0)
        d.text((572, H - 64), "@k_wie_kinderbuch", font=_load_font("body", 26, "Bold"), fill=MINT_DARK + (255,))
        if page_label:
            f_p = _load_font("body", 26, "ExtraBold")
            tb_p = d.textbbox((0, 0), page_label, font=f_p)
            d.text((W - 60 - (tb_p[2] - tb_p[0]), H - 64), page_label, font=f_p, fill=MINT_DARK + (255,))
        return canvas

    canvas = _draw_flyer_bg(W, H, mode="visitenkarte")
    d = ImageDraw.Draw(canvas)

    d.rectangle((0, 0, W, 240), fill=MINT + (255,))
    _draw_pill(canvas, W // 2, 38, badge.upper(), fill=YELLOW, text_color=TEXT_DARK, font_size=24)
    f_name = _load_font("display", 72, "Bold")
    t_name = f"DAS IST {name}"
    tb_n = d.textbbox((0, 0), t_name, font=f_name)
    d.text(((W - (tb_n[2] - tb_n[0])) // 2, 108), t_name, font=f_name, fill=WHITE + (255,))

    pbox = (170, 275, W - 170, 885)
    _draw_rounded_card(canvas, (pbox[0] - 16, pbox[1] - 16, pbox[2] + 16, pbox[3] + 16), radius=42, fill=WHITE, outline=MINT, outline_w=8)
    _paste_photo_rounded(canvas, photo_path, pbox, radius=30)

    _draw_rounded_card(canvas, (64, 920, W - 64, 1230), radius=30, fill=WHITE)
    _draw_pill(canvas, W // 2, 945, subline[:46], fill=MINT_LIGHT, text_color=MINT_DARK, font_size=24, pad_x=24, pad_y=10)
    f_q = _load_font("serif", 35, "Bold")
    qy = 1020
    for ln in _wrap_text(d, quote, f_q, W - 180)[:2]:
        tb_q = d.textbbox((0, 0), ln, font=f_q)
        d.text(((W - (tb_q[2] - tb_q[0])) // 2, qy), ln, font=f_q, fill=TEXT_DARK + (255,))
        qy += 48
    if cta_pill:
        _draw_pill(canvas, W // 2, 1142, cta_pill, fill=YELLOW, text_color=TEXT_DARK, font_size=23)
    else:
        d.text((W // 2 - 90, 1126), f"– Euer {name_nice}", font=_load_font("hand", 46, "Bold"), fill=MINT_DARK + (255,))

    _draw_footer_brand(canvas, W, H, page_label)
    return canvas


def _render_founder_carousel(
    photo_path: str,
    out_dir: str,
    prefix: str,
    book: Dict,
    person: str,
    badge: str,
    headline: str,
    subline: str,
    abc_sample: Dict[str, str],
    extra_photos: Optional[List[str]] = None,
    variant: str = "portrait_card",
) -> Tuple[List[str], str]:
    W, H = 1080, 1350
    paths: List[str] = []
    name = "Kevin" if person == "kevin" else "Jan"

    c1 = _render_founder_hero(photo_path, person, badge, headline, subline, book, page_label="1 / 4  >", variant=variant)
    p1 = os.path.join(out_dir, f"{prefix}_slide1.jpg")
    c1.convert("RGB").save(p1, "JPEG", quality=92, optimize=True)
    paths.append(p1)

    # Slide 2: Steckbrief-Fakten (Kevin vs Jan strikt verifiziert)
    c2 = _draw_flyer_bg(W, H, mode="mint_full")
    d2 = ImageDraw.Draw(c2)
    y2 = _draw_pill(c2, W // 2, 50, f"Steckbrief · {name}", fill=YELLOW, text_color=TEXT_DARK, font_size=26) + 22
    t2 = f"Wer steckt hinter {name}?"
    tb2 = d2.textbbox((0, 0), t2, font=_load_font("display", 52, "Bold"))
    d2.text(((W - (tb2[2] - tb2[0])) // 2, y2), t2, font=_load_font("display", 52, "Bold"), fill=WHITE + (255,))
    y2 += 95

    if person == "kevin":
        cards = [
            ("BERUF & ALLTAG", "Gelernter Kfz-Mechatroniker & Ingenieur in der Automobilindustrie."),
            ("MEINE STÄRKE IM BUCH", "Klare Struktur & verständliche Regeln – daraus entstand das 3-Satz-Prinzip."),
            ("ABSEITS DES SCHREIBTISCHS", "Mit Kumpel Jan und den Hündinnen Lucie & Skadi am liebsten draußen unterwegs."),
        ]
    else:
        cards = [
            ("DER AUSLÖSER", "Als frischgebackener Papa stellte ich mir die Frage: Wie zeige ich meinem Kind die Welt?"),
            ("BERUF & TEAMWORK", "Gelernter Kfz-Mechatroniker & Ingenieur – zusammen mit Kevin entstand die Idee im Urlaub."),
            ("ABSEITS DES SCHREIBTISCHS", "Mit Familie, Kevin und den Hündinnen Lucie & Skadi Ideen sammeln."),
        ]

    for tag, body in cards:
        _draw_rounded_card(c2, (64, y2, W - 64, y2 + 275), radius=30, fill=WHITE)
        _draw_pill(c2, 260, y2 + 26, tag, fill=MINT_LIGHT, text_color=MINT_DARK, font_size=22, pad_x=22, pad_y=8)
        f_cb = _load_font("body", 30, "Bold")
        cy = y2 + 95
        for ln in _wrap_text(d2, body, f_cb, W - 200)[:3]:
            d2.text((98, cy), ln, font=f_cb, fill=TEXT_DARK + (255,))
            cy += 44
        y2 += 310

    _draw_footer_brand(c2, W, H, "2 / 4  >", light_text=True)
    p2 = os.path.join(out_dir, f"{prefix}_slide2.jpg")
    c2.convert("RGB").save(p2, "JPEG", quality=92, optimize=True)
    paths.append(p2)

    # Slide 3: Was mir beim Buch am wichtigsten ist + Buchbeispiel / 2. Foto
    c3 = _draw_flyer_bg(W, H, mode="cream_dots")
    d3 = ImageDraw.Draw(c3)
    y3 = _draw_pill(c3, W // 2, 50, f"Darauf achtet {name} besonders", fill=MINT, text_color=WHITE, font_size=25) + 22
    t3 = f"{name}s Lieblings-Prinzip im Buch"
    y3 = _draw_highlight_title(c3, W // 2, y3, t3, W - 120, font_size=48) + 24

    if extra_photos and len(extra_photos) > 1 and os.path.exists(extra_photos[1]):
        _draw_rounded_card(c3, (64, y3, W - 64, y3 + 640), radius=32, fill=WHITE)
        _paste_photo_rounded(c3, extra_photos[1], (84, y3 + 20, W - 84, y3 + 620), radius=24)
        _draw_rounded_card(c3, (64, y3 + 670, W - 64, H - 120), radius=26, fill=WHITE)
        d3.text((100, y3 + 725), f"Große Buchstaben, klare Sätze & Mitmach-Fragen ({abc_sample.get('letter', 'A')} wie {abc_sample.get('word', 'Affe')}).", font=_load_font("body", 26, "Bold"), fill=TEXT_DARK + (255,))
    else:
        L = abc_sample.get("letter", "B")
        word = abc_sample.get("word", "Bär")
        lcol = LETTER_RGB.get(L, MINT_DARK)
        _draw_rounded_card(c3, (64, y3, W - 64, y3 + 520), radius=32, fill=WHITE)
        d3.text((112, y3 + 32), L, font=_load_font("display", 150, "Bold"), fill=lcol + (255,))
        d3.text((235, y3 + 96), f"wie {word}", font=_load_font("display", 50, "Bold"), fill=TEXT_DARK + (255,))
        by3 = y3 + 220
        for ln in _wrap_text(d3, abc_sample.get("text", ""), _load_font("body", 30, "SemiBold"), W - 210)[:4]:
            d3.text((112, by3), ln, font=_load_font("body", 30, "SemiBold"), fill=TEXT_DARK + (255,))
            by3 += 44
        _draw_rounded_card(c3, (64, y3 + 555, W - 64, H - 120), radius=28, fill=MINT_LIGHT, shadow=False)
        reason = (
            "Warum mir das wichtig ist: Klare Sätze geben Kindern Halt – ohne dass es sich nach Schule anfühlt."
            if person == "kevin"
            else "Warum mir das wichtig ist: Gemeinsames Staunen, Zählen und Erzählen am Vorlesetisch."
        )
        ry = y3 + 600
        for ln in _wrap_text(d3, reason, _load_font("body", 29, "Bold"), W - 200)[:3]:
            d3.text((100, ry), ln, font=_load_font("body", 29, "Bold"), fill=TEXT_DARK + (255,))
            ry += 42

    _draw_footer_brand(c3, W, H, "3 / 4  >")
    p3 = os.path.join(out_dir, f"{prefix}_slide3.jpg")
    c3.convert("RGB").save(p3, "JPEG", quality=92, optimize=True)
    paths.append(p3)

    # Slide 4: Empfehlung von Kevin / Jan + Buchcover & CTA
    c4 = _draw_flyer_bg(W, H, mode="mint_arc")
    d4 = ImageDraw.Draw(c4)
    y4 = _draw_pill(c4, W // 2, 48, _brand_band_pill(book, prefix=f"Buchtipp von {name}"), fill=YELLOW, text_color=TEXT_DARK, font_size=26) + 22
    t4 = f"Entdecke unsere ABC-Bücher!"
    tb4 = d4.textbbox((0, 0), t4, font=_load_font("display", 50, "Bold"))
    d4.text(((W - (tb4[2] - tb4[0])) // 2, y4), t4, font=_load_font("display", 50, "Bold"), fill=WHITE + (255,))

    cov = _cover_path_for_book(book)
    if os.path.exists(cov):
        _paste_tilted_card_image(c4, cov, center=(W // 2, 575), img_size=(510, 510), angle=-2.5, border=20, bottom_extra=0, radius=24)

    _draw_rounded_card(c4, (64, 900, W - 64, 1105), radius=30, fill=WHITE)
    tb_c = d4.textbbox((0, 0), f"Frage an euch von {name}:", font=_load_font("display", 38, "Bold"))
    d4.text(((W - (tb_c[2] - tb_c[0])) // 2, 930), f"Frage an euch von {name}:", font=_load_font("display", 38, "Bold"), fill=MINT_DARK + (255,))
    t4_sub = "Welcher Buchstabe gefällt euren Kindern am besten? Alle Bände in der Bio!"
    cy4 = 1000
    for ln in _wrap_text(d4, t4_sub, _load_font("body", 27, "Bold"), W - 180):
        tb_m = d4.textbbox((0, 0), ln, font=_load_font("body", 27, "Bold"))
        d4.text(((W - (tb_m[2] - tb_m[0])) // 2, cy4), ln, font=_load_font("body", 27, "Bold"), fill=TEXT_DARK + (255,))
        cy4 += 36
    _paste_logo(c4, W // 2, 1130, max_h=125)
    _draw_footer_brand(c4, W, H, "4 / 4")
    p4 = os.path.join(out_dir, f"{prefix}_slide4.jpg")
    c4.convert("RGB").save(p4, "JPEG", quality=92, optimize=True)
    paths.append(p4)
    return paths, f"{variant}_{person}"


# ---------------- 4. HOCHKANT-SZENEN (1080x1920) FUER FOTO-ZU-REEL ----------------

def render_reel_scene_cards(
    photo_paths: List[str],
    out_dir: str,
    book: Dict,
    copy: Dict,
    focus: str,
) -> List[str]:
    """
    Erzeugt dynamische Hochkant-Szenen (1080x1920 PNG) passend zum Buch-Farbschema
    (4–5 abwechslungsreiche Szenen fuer hohes Pacing und Watchtime in Foto-Reels).
    """
    os.makedirs(out_dir, exist_ok=True)
    W, H = 1080, 1920
    primary = photo_paths[0]
    secondary = photo_paths[1] if len(photo_paths) > 1 else photo_paths[0]
    abc = copy.get("abc_sample") or {"letter": "A", "word": "Affe", "text": "Spielerisch das Alphabet entdecken.", "task": ""}
    bkey = _infer_book_key(book, abc)
    pal = _theme_palette(book, abc)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]

    pdf_matched = _resolve_pdf_page(book, abc) if (abc.get("is_page_matched") or book.get("is_custom")) else None
    pdf_gallery = get_pdf_sample_images(bkey, count=4) if bkey else []
    alt_peek = pdf_matched or (pdf_gallery[0] if pdf_gallery else secondary)

    scenes: List[str] = []

    if focus == "book_launch":
        # Beat 0: Echte Lifestyle-Raum-Szene (wenn verfuegbar) oder Abend-Spotlight-Hook
        p0 = os.path.join(out_dir, "scene_0.png")
        ls_res = _render_lifestyle_mockup_image(book, primary)
        if ls_res:
            render_ig_story(
                photo_path=primary,
                out_path=p0,
                book=book,
                headline=copy.get("headline", book.get("title", "")),
                badge=_launch_eyebrow(copy.get("badge") or _brand_band_pill(book)),
                cta_text="Neu erschienen · Schau rein!",
                subtext=copy.get("subline", "Unser neues Buch · 52 ABC-Seiten"),
                layout="story_lifestyle",
                focus="book_launch",
                abc_sample=abc,
            )
        else:
            c0 = _draw_night_bg(W, H) if random.random() < 0.5 else Image.new("RGBA", (W, H), acc + (255,))
            d0 = ImageDraw.Draw(c0)
            if c0.getpixel((10, 500))[:3] == acc:
                d0.ellipse((-180, -140, 420, 460), fill=acc_d + (140,))
                d0.ellipse((W - 360, H - 520, W + 160, H), fill=acc_d + (120,))
            _draw_pill(c0, W // 2, 160, _launch_eyebrow(copy.get("badge") or _brand_band_pill(book)), fill=hi, text_color=TEXT_DARK, font_size=26, pad_x=28, pad_y=10)
            f0 = _load_font("serif", 62, "Bold")
            y0 = 232
            for ln in _wrap_text(d0, copy.get("headline", book.get("title", "")), f0, W - 130)[:2]:
                tb = d0.textbbox((0, 0), ln, font=f0)
                d0.text(((W - (tb[2] - tb[0])) // 2, y0), ln, font=f0, fill=WHITE + (255,))
                y0 += 76
            _paste_3d_book_mockup(c0, book, primary, center=(365, 865), img_size=(510, 510), angle=-3.5)
            circle_src = primary if os.path.abspath(primary) != os.path.abspath(_cover_path_for_book(book) or "__none__") else alt_peek
            _paste_circular_photo(c0, circle_src, (590, 745, 990, 1145), outline_w=10, outline_color=hi)
            rb1, rb2 = _band_badge_lines(book)
            _draw_starburst_badge(c0, 885, 610, 84, rb1, rb2)
            d0 = ImageDraw.Draw(c0)
            d0.text((92, 1295), "Unser neues Buch ist da:", font=_load_font("hand", 54, "Bold"), fill=hi + (255,))
            sub0 = copy.get("subline", "Unser neues Buch · 52 ABC-Seiten")
            for idx, ln in enumerate(_wrap_text(d0, sub0, _load_font("body", 32, "Bold"), W - 180)[:2]):
                d0.text((92, 1372 + idx * 44), ln, font=_load_font("body", 32, "Bold"), fill=WHITE + (255,))
            c0.convert("RGB").save(p0, "PNG")
        scenes.append(p0)

        # Beat 1: Echtes Anschauungsfoto in voller Groesse (beweist echtes gedrucktes Buch)
        c1 = Image.new("RGBA", (W, H), sbg + (255,))
        d1 = ImageDraw.Draw(c1)
        d1.rectangle((0, 0, W, 24), fill=acc + (255,))
        d1.text((80, 145), "NEUERSCHEINUNG · ECHTER EINBLICK", font=_load_font("body", 25, "ExtraBold"), fill=acc_d + (255,))
        y1 = 195
        for ln in _wrap_text(d1, f"So sieht „{book.get('short_name', 'unser ABC')}“ in echt aus", _load_font("serif", 54, "Bold"), W - 150)[:2]:
            d1.text((80, y1), ln, font=_load_font("serif", 54, "Bold"), fill=TEXT_DARK + (255,))
            y1 += 66
        _draw_rounded_card(c1, (68, 385, W - 68, 1410), radius=38, fill=WHITE)
        _paste_photo_rounded(c1, primary, (88, 405, W - 88, 1390), radius=26)
        _draw_pill(c1, W // 2, 1495, "26 Buchstabenseiten · 26 Bildseiten", fill=acc, text_color=WHITE, font_size=28, pad_x=30, pad_y=13)
        p1 = os.path.join(out_dir, "scene_1.png")
        c1.convert("RGB").save(p1, "PNG")
        scenes.append(p1)

        # Beat 2: Gestochen scharfe PDF-Illustration + Riesen-Buchstabe + 3-Satz-Text
        c2 = Image.new("RGBA", (W, H), (251, 248, 240, 255))
        d2 = ImageDraw.Draw(c2)
        ltr = (abc.get("letter") or "A").upper()[:1]
        l_col = LETTER_RGB.get(ltr, acc)
        over2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(over2).text((500, 140), ltr, font=_load_font("display", 780, "Bold"), fill=l_col + (34,))
        c2.alpha_composite(over2)
        _draw_pill(c2, W // 2, 155, f"{ltr} WIE {abc.get('word', 'ABC').upper()}" if abc.get("is_page_matched") else "ORIGINAL-ILLUSTRATION", fill=acc, text_color=WHITE, font_size=28, pad_x=30, pad_y=12)
        ill_img = pdf_matched or (pdf_gallery[0] if pdf_gallery else secondary)
        _paste_tilted_card_image(c2, ill_img, center=(W // 2, 745), img_size=(820, 820), angle=1.8, border=24, bottom_extra=32, radius=24)
        _draw_rounded_card(c2, (76, 1245, W - 76, 1615), radius=32, fill=WHITE, outline=acc_l, outline_w=3)
        d2 = ImageDraw.Draw(c2)
        txt2 = abc.get("text", "") if (abc.get("is_page_matched") or book.get("is_custom")) else "Große Buchstaben, liebevolle Bilder und klare Sätze zum Mitsprechen."
        ty2 = 1285
        for ln in _wrap_text(d2, txt2, _load_font("serif", 32, "Bold"), W - 210)[:4]:
            tb2 = d2.textbbox((0, 0), ln, font=_load_font("serif", 32, "Bold"))
            d2.text(((W - (tb2[2] - tb2[0])) // 2, ty2), ln, font=_load_font("serif", 32, "Bold"), fill=TEXT_DARK + (255,))
            ty2 += 44
        if abc.get("task"):
            f_q2 = _load_font("hand", 36, "Bold")
            q_line = (_wrap_text(d2, f"Frage: {abc['task']}", f_q2, W - 210) or [""])[0]
            d2.text((112, min(ty2 + 16, 1540)), q_line, font=f_q2, fill=acc_d + (255,))
        p2 = os.path.join(out_dir, "scene_2.png")
        c2.convert("RGB").save(p2, "PNG")
        scenes.append(p2)

        # Beat 3: Das 3-Satz-Prinzip in 3 knappen Karten
        c3 = Image.new("RGBA", (W, H), acc + (255,))
        d3 = ImageDraw.Draw(c3)
        _draw_pill(c3, W // 2, 160, "WARUM ES KINDERN HILFT", fill=hi, text_color=TEXT_DARK, font_size=26, pad_x=28, pad_y=11)
        f3h = _load_font("serif", 54, "Bold")
        y3h = 225
        for ln in _wrap_text(d3, f"Unser 3-Satz-Prinzip in {book.get('short_name', 'jedem Band')}", f3h, W - 120)[:2]:
            tb3 = d3.textbbox((0, 0), ln, font=f3h)
            d3.text(((W - (tb3[2] - tb3[0])) // 2, y3h), ln, font=f3h, fill=WHITE + (255,))
            y3h += 66
        s_labels = _three_sentence_labels(bkey)
        feats3 = [
            ("01", s_labels[0].title(), "Immer gleicher, verlässlicher Einstieg für Sicherheit"),
            ("02", s_labels[1].title(), "Pronomen & klare Satzmelodie beim Vorlesen"),
            ("03", s_labels[2].title(), "Singular/Plural + Mitmach-Frage zum Weiterreden"),
        ]
        y3b = 405
        for num, ttl, dsc in feats3:
            _draw_rounded_card(c3, (68, y3b, W - 68, y3b + 310), radius=32, fill=WHITE)
            d3 = ImageDraw.Draw(c3)
            d3.rounded_rectangle((100, y3b + 48, 200, y3b + 148), radius=24, fill=acc_l + (255,))
            d3.text((124, y3b + 70), num, font=_load_font("display", 48, "Bold"), fill=acc_d + (255,))
            d3.text((228, y3b + 54), ttl, font=_load_font("serif", 38, "Bold"), fill=TEXT_DARK + (255,))
            dy3 = y3b + 132
            for ln in _wrap_text(d3, dsc, _load_font("body", 30, "SemiBold"), W - 310)[:3]:
                d3.text((228, dy3), ln, font=_load_font("body", 30, "SemiBold"), fill=TEXT_MUTED + (255,))
                dy3 += 42
            y3b += 348
        p3 = os.path.join(out_dir, "scene_3.png")
        c3.convert("RGB").save(p3, "PNG")
        scenes.append(p3)

        # Beat 4: 4er-Bento-Entdeckergalerie / Neugier-Teaser vor der Endcard
        if pdf_gallery:
            c4 = Image.new("RGBA", (W, H), sbg + (255,))
            d4 = ImageDraw.Draw(c4)
            d4.text((76, 155), "VON A BIS Z ENTDECKEN", font=_load_font("body", 26, "ExtraBold"), fill=acc_d + (255,))
            y4 = 205
            for ln in _wrap_text(d4, "26 liebevoll illustrierte Themenwelten warten!", _load_font("serif", 54, "Bold"), W - 150)[:2]:
                d4.text((76, y4), ln, font=_load_font("serif", 54, "Bold"), fill=TEXT_DARK + (255,))
                y4 += 66
            _draw_rounded_card(c4, (74, 395, W - 74, 1345), radius=36, fill=WHITE)
            _paste_pdf_sample_grid(c4, pdf_gallery, (100, 421, W - 100, 1319), gap=18, radius=22)
            _draw_pill(c4, W // 2, 1465, "Welcher Buchstabe wäre euer Liebling?", fill=hi, text_color=TEXT_DARK, font_size=28, pad_x=32, pad_y=14)
            p4 = os.path.join(out_dir, "scene_4.png")
            c4.convert("RGB").save(p4, "PNG")
            scenes.append(p4)
        return scenes

    # Alle weiteren Themen (WIP, Kevin, Jan, Blick ins Buch, Grammatik, Geschenk): 3-4 dynamische Szenen im Themenfarbe-Mix
    if focus == "wip":
        c1 = _draw_grid_paper_bg(W, H)
        d1 = ImageDraw.Draw(c1)
        d1.rectangle((0, 0, W, 195), fill=acc + (255,))
        _draw_pill(c1, W // 2, 95, "WORK IN PROGRESS · BEHIND THE SCENES", fill=hi, text_color=TEXT_DARK, font_size=26)
        _draw_highlight_title(c1, W // 2, 240, copy.get("headline", "So entsteht unser Kinderbuch"), W - 120, font_size=56)
        _paste_tilted_card_image(c1, primary, center=(W // 2, 930), img_size=(820, 720), angle=-2.0, border=26, bottom_extra=40, radius=22)
        _draw_masking_tape(c1, 280, 545, angle=-20.0, w=170, h=46)
        _draw_masking_tape(c1, 800, 555, angle=18.0, w=170, h=46)
        _draw_pill(c1, W // 2, 1510, "Schritt für Schritt zur fertigen Buchseite", fill=acc, text_color=WHITE, font_size=28)
    elif focus in ("story_kevin", "story_jan"):
        person = "kevin" if focus == "story_kevin" else "jan"
        c1 = Image.new("RGBA", (W, H), sbg + (255,))
        d1 = ImageDraw.Draw(c1)
        d1.rectangle((0, 0, W, 330), fill=acc + (255,))
        _draw_pill(c1, W // 2, 100, "AUTOREN-VORSTELLUNG", fill=hi, text_color=TEXT_DARK, font_size=26)
        t_n = f"DAS IST {'KEVIN' if person == 'kevin' else 'JAN'}"
        tb_n = d1.textbbox((0, 0), t_n, font=_load_font("display", 76, "Bold"))
        d1.text(((W - (tb_n[2] - tb_n[0])) // 2, 185), t_n, font=_load_font("display", 76, "Bold"), fill=WHITE + (255,))
        _draw_rounded_card(c1, (140, 390, W - 140, 1220), radius=46, fill=WHITE, outline=acc, outline_w=8)
        _paste_photo_rounded(c1, primary, (158, 408, W - 158, 1202), radius=34)
        _draw_rounded_card(c1, (80, 1295, W - 80, 1570), radius=32, fill=WHITE)
        q = "„Ich liebe klare Strukturen & verständliche Erklärungen!“" if person == "kevin" else "„Wie zeige ich meinem Kind die Welt am besten?“"
        qy = 1355
        for ln in _wrap_text(d1, q, _load_font("serif", 40, "Bold"), W - 220)[:2]:
            tb_q = d1.textbbox((0, 0), ln, font=_load_font("serif", 40, "Bold"))
            d1.text(((W - (tb_q[2] - tb_q[0])) // 2, qy), ln, font=_load_font("serif", 40, "Bold"), fill=TEXT_DARK + (255,))
            qy += 54
        _draw_pill(c1, W // 2, 1485, copy.get("subline", "")[:46], fill=hi, text_color=TEXT_DARK, font_size=25)
    else:
        c1 = _draw_night_bg(W, H) if focus == "buy" else Image.new("RGBA", (W, H), acc + (255,))
        d1 = ImageDraw.Draw(c1)
        y1 = _draw_pill(c1, W // 2, 145, copy.get("badge", "K wie Kinderbuch"), fill=hi, text_color=TEXT_DARK, font_size=28) + 28
        f1 = _load_font("serif", 60, "Bold")
        for ln in _wrap_text(d1, copy.get("headline", "K wie Kinderbuch"), f1, W - 130)[:2]:
            tb = d1.textbbox((0, 0), ln, font=f1)
            d1.text(((W - (tb[2] - tb[0])) // 2, y1), ln, font=f1, fill=WHITE + (255,))
            y1 += 76
        _draw_rounded_card(c1, (70, 440, W - 70, 1370), radius=38, fill=WHITE)
        _paste_photo_rounded(c1, primary, (90, 460, W - 90, 1350), radius=28)
        _draw_pill(c1, W // 2, 1470, copy.get("subline", "")[:46], fill=hi, text_color=TEXT_DARK, font_size=27)

    p_s1 = os.path.join(out_dir, "scene_0.png")
    c1.convert("RGB").save(p_s1, "PNG")
    scenes.append(p_s1)

    # Szene 2: Doppelseite / Steckbrief / WIP-Prozess im Theme
    c2 = Image.new("RGBA", (W, H), acc + (255,))
    d2 = ImageDraw.Draw(c2)
    if focus == "wip":
        _draw_pill(c2, W // 2, 145, "SO ENTSTEHT JEDE SEITE", fill=hi, text_color=TEXT_DARK, font_size=28)
        items2 = [
            ("01", "Wortwahl von A–Z", "Passende Begriffe für kleine Entdecker"),
            ("02", "3-Satz-Struktur", "Artikel, Pronomen, Plural & Mitmach-Frage"),
            ("03", "Illustration & Kinder-Check", "Erst wenn Kinder strahlen, geht es in den Druck"),
        ]
        y2 = 290
        for num, ttl, desc in items2:
            _draw_rounded_card(c2, (64, y2, W - 64, y2 + 340), radius=32, fill=WHITE)
            d2.ellipse((96, y2 + 46, 196, y2 + 146), fill=hi + (255,), outline=acc + (255,), width=6)
            d2.text((120, y2 + 68), num, font=_load_font("display", 48, "Bold"), fill=TEXT_DARK + (255,))
            d2.text((226, y2 + 62), ttl, font=_load_font("serif", 42, "Bold"), fill=acc_d + (255,))
            ty = y2 + 172
            for ln in _wrap_text(d2, desc, _load_font("body", 32, "SemiBold"), W - 200)[:3]:
                d2.text((96, ty), ln, font=_load_font("body", 32, "SemiBold"), fill=TEXT_DARK + (255,))
                ty += 46
            y2 += 385
    elif focus in ("story_kevin", "story_jan"):
        person = "kevin" if focus == "story_kevin" else "jan"
        _draw_pill(c2, W // 2, 145, f"STECKBRIEF · {'KEVIN' if person == 'kevin' else 'JAN'}", fill=hi, text_color=TEXT_DARK, font_size=28)
        cards2 = (
            [("BERUF", "Kfz-Mechatroniker & Ingenieur"), ("MEINE MISSION", "Klare 3-Satz-Struktur ohne Schulgefühl"), ("PRIVAT", "Mit Hündinnen Lucie & Skadi unterwegs")]
            if person == "kevin"
            else [("ALS PAPA", "Idee im gemeinsamen Kroatien-Urlaub"), ("BERUF", "Kfz-Mechatroniker & Ingenieur"), ("PRIVAT", "Mit Familie & Lucie & Skadi draußen")]
        )
        y2 = 300
        for tag, txt in cards2:
            _draw_rounded_card(c2, (64, y2, W - 64, y2 + 330), radius=32, fill=WHITE)
            _draw_pill(c2, 260, y2 + 36, tag, fill=acc_l, text_color=acc_d, font_size=25)
            cy = y2 + 125
            for ln in _wrap_text(d2, txt, _load_font("display", 42, "Bold"), W - 180)[:2]:
                d2.text((96, cy), ln, font=_load_font("display", 42, "Bold"), fill=TEXT_DARK + (255,))
                cy += 58
            y2 += 375
    elif abc.get("is_page_matched") or book.get("is_custom"):
        _draw_pill(c2, W // 2, 145, "BLICK INS BUCH · 3-SATZ-PRINZIP", fill=hi, text_color=TEXT_DARK, font_size=28)
        L = abc.get("letter", "A")
        lcol = LETTER_RGB.get(L, acc_d)
        _draw_rounded_card(c2, (64, 270, W - 64, 960), radius=36, fill=WHITE)
        d2.text((116, 300), L, font=_load_font("display", 170, "Bold"), fill=lcol + (255,))
        d2.text((255, 375), f"wie {abc.get('word', 'Affe')}", font=_load_font("display", 54, "Bold"), fill=TEXT_DARK + (255,))
        by = 515
        for ln in _wrap_text(d2, abc.get("text", ""), _load_font("body", 34, "SemiBold"), W - 210)[:4]:
            d2.text((116, by), ln, font=_load_font("body", 34, "SemiBold"), fill=TEXT_DARK + (255,))
            by += 50
        if abc.get("task"):
            d2.text((116, by + 24), f"Frage: {abc['task']}", font=_load_font("body", 32, "Bold"), fill=lcol + (255,))
        _draw_rounded_card(c2, (64, 1005, W - 64, 1595), radius=36, fill=sbg)
        if pdf_matched:
            _paste_photo_rounded(c2, pdf_matched, (265, 1020, W - 265, 1570), radius=24)
        else:
            _paste_photo_rounded(c2, secondary, (84, 1025, W - 84, 1575), radius=26)
    else:
        _draw_pill(c2, W // 2, 145, "52 ABC-SEITEN · 3-SATZ-PRINZIP", fill=hi, text_color=TEXT_DARK, font_size=28)
        _draw_rounded_card(c2, (64, 270, W - 64, 940), radius=36, fill=WHITE)
        d2.text((112, 310), "26 Buchstaben & 26 Bilder:", font=_load_font("display", 44, "Bold"), fill=acc_d + (255,))
        by = 415
        for ln_g in ("1. Artikel / Beruf + Singular", "2. Pronomen + einfache Info", "3. Plural / Ort + Mitmach-Frage"):
            d2.text((112, by), ln_g, font=_load_font("body", 34, "Bold"), fill=TEXT_DARK + (255,))
            by += 78
        _draw_rounded_card(c2, (64, 995, W - 64, 1595), radius=36, fill=sbg)
        if pdf_gallery:
            _paste_pdf_sample_grid(c2, pdf_gallery, (94, 1015, W - 94, 1575), gap=14, radius=18)
        else:
            _paste_photo_rounded(c2, secondary, (84, 1015, W - 84, 1575), radius=26)

    p_s2 = os.path.join(out_dir, "scene_1.png")
    c2.convert("RGB").save(p_s2, "PNG")
    scenes.append(p_s2)

    # Szene 3: Offene Doppelseite oder 2x2-Galerie als zusaetzlicher Pattern-Interrupt
    if pdf_gallery:
        c3 = Image.new("RGBA", (W, H), sbg + (255,))
        d3 = ImageDraw.Draw(c3)
        _draw_pill(c3, W // 2, 155, "EIN BLICK VON A BIS Z", fill=acc, text_color=WHITE, font_size=28, pad_x=30, pad_y=12)
        _draw_open_book_spread(c3, box=(50, 325, W - 50, 1280), book=book, abc_sample=abc, photo_path=secondary)
        _draw_pill(c3, W // 2, 1445, "52 ABC-Seiten zum Staunen & Raten", fill=hi, text_color=TEXT_DARK, font_size=28, pad_x=30, pad_y=14)
        p_s3 = os.path.join(out_dir, "scene_2.png")
        c3.convert("RGB").save(p_s3, "PNG")
        scenes.append(p_s3)

    return scenes


def render_reel_cover(
    photo_path: str,
    out_path: str,
    book: Dict,
    badge: str,
    headline: str,
    subline: str,
    focus: str = "peek",
    abc_sample: Optional[Dict[str, str]] = None,
    exclude_layouts: Optional[List[str]] = None,
) -> Tuple[str, str]:
    """
    Rendert ein sauberes 9:16 Reel-Cover (1080x1920), dessen zentrale 4:5-Zone (1080x1350)
    mit dem Feed-Stil harmoniert – mit themenfarbenen 9:16 Rahmenbaendern oben/unten.
    """
    W, H = 1080, 1920
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, sbg, hi = pal["accent"], pal["accent_dark"], pal["soft_bg"], pal["highlight"]

    if focus == "book_launch":
        chosen = pick_layout_for_focus("book_launch", exclude=exclude_layouts)
        hero = _render_book_launch_hero(
            photo_path=photo_path, badge=badge, headline=headline, subline=subline,
            book=book, page_label="", cta_pill="Reel ansehen", abc_sample=abc_sample, variant=chosen,
        )
    elif focus == "wip":
        chosen = pick_layout_for_focus("wip", exclude=exclude_layouts)
        hero = _render_wip_hero(
            photo_path=photo_path, badge=badge, headline=headline, subline=subline,
            book=book, page_label="", cta_pill="Behind the Scenes", variant=chosen,
        )
    elif focus in ("story_kevin", "story_jan"):
        person = "kevin" if focus == "story_kevin" else "jan"
        v_fd = pick_layout_for_focus(focus, exclude=exclude_layouts)
        hero = _render_founder_hero(
            photo_path=photo_path, person=person, badge=badge, headline=headline, subline=subline,
            book=book, page_label="", cta_pill="Reel ansehen", variant=v_fd,
        )
        chosen = f"{v_fd}_{person}"
    else:
        chosen = pick_layout_for_focus(focus, exclude=exclude_layouts)
        hero = _render_hero_slide(
            photo_path=photo_path, layout=chosen, badge=badge, headline=headline,
            subline=subline, book=book, page_label="", cta_pill=None, abc_sample=abc_sample,
        )

    canvas = Image.new("RGBA", (W, H), sbg + (255,))
    top_pad = (H - 1350) // 2
    if chosen in ("clean_photo", "raw_photo"):
        _paste_photo_rounded(canvas, photo_path, (0, 0, W, H), radius=0)
    else:
        bg_top = hero.getpixel((W // 2, 26))
        bg_bot = hero.getpixel((W // 2, 1324))
        d = ImageDraw.Draw(canvas)
        d.rectangle((0, 0, W, top_pad), fill=bg_top)
        d.rectangle((0, top_pad + 1350, W, H), fill=bg_bot)
        # Sauberes Themen-Band oben & dezenter Reel-Hinweis unten im 9:16-Reels-Tab (ausserhalb 4:5-Raster!)
        d.rectangle((0, 0, W, 22), fill=acc + (255,))
        f_tab = _load_font("body", 24, "ExtraBold")
        tab_t = (
            "NEUERSCHEINUNG · K WIE KINDERBUCH"
            if focus == "book_launch"
            else f"K WIE KINDERBUCH · {book.get('short_name', 'ABC').upper()}"
        )
        tb_t = d.textbbox((0, 0), tab_t, font=f_tab)
        luma = 0.299 * bg_top[0] + 0.587 * bg_top[1] + 0.114 * bg_top[2]
        is_dark = luma < 165
        d.text(((W - (tb_t[2] - tb_t[0])) // 2, 145), tab_t, font=f_tab, fill=(hi if is_dark else acc_d) + (255,))
        d.rectangle((0, H - 22, W, H), fill=acc + (255,))
    canvas.alpha_composite(hero, (0, top_pad))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
    return out_path, chosen
