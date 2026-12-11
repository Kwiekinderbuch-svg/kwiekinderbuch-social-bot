# -*- coding: utf-8 -*-
"""
Flyer-Design-Engine fuer Instagram (4:5 = 1080x1350) und Pinterest (2:3 = 1000x1500).
Bleibt den Flyer-Farben (#5DA89F, #FAF3E3, #FBE99D, #FFFFFF) treu, variiert aber
bewusst zwischen 5 Layout-Familien, damit jeder Beitrag frisch wirkt.
"""
import os
import random
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(REPO_ROOT, "assets")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")

# Farbpalette exakt aus Flyer, Visitenkarte & Instagram
MINT = (93, 168, 159)       # #5DA89F
MINT_DARK = (60, 125, 118)  # #3C7D76
MINT_LIGHT = (232, 244, 242)
CREAM = (250, 243, 227)     # #FAF3E3
YELLOW = (251, 233, 157)    # #FBE99D
WHITE = (255, 255, 255)
TEXT_DARK = (31, 58, 55)    # #1F3A37
TEXT_MUTED = (85, 112, 109)

LAYOUT_VARIANTS = ("arc", "editorial", "polaroid", "split", "cover_badge", "magazine", "collage_dual")

LETTER_RGB = {
    "A": (254, 0, 0), "B": (0, 117, 254), "C": (212, 175, 0), "D": (55, 117, 28),
    "E": (235, 170, 0), "F": (153, 0, 254), "G": (0, 190, 0), "H": (254, 118, 0),
    "J": (0, 193, 180), "K": (130, 130, 130), "L": (70, 150, 230), "M": (254, 153, 0),
    "N": (151, 0, 0), "O": (16, 85, 203), "Q": (165, 120, 185), "R": (0, 0, 254),
    "S": (0, 185, 170), "T": (220, 0, 220), "U": (150, 120, 240), "W": (110, 170, 90),
    "Z": (74, 134, 232),
}


def pick_layout(layout: Optional[str] = None, exclude: Optional[List[str]] = None) -> str:
    if layout in LAYOUT_VARIANTS:
        return layout
    pool = [l for l in LAYOUT_VARIANTS if l not in (exclude or [])]
    if not pool:
        pool = list(LAYOUT_VARIANTS)
    return random.choice(pool)


def _cover_path_for_book(book: Optional[Dict]) -> str:
    short = ((book or {}).get("short_name") or "").lower()
    fname = "cover_berufe.jpg" if "berufe" in short else "cover_tiere.jpg"
    return os.path.join(ASSETS_DIR, fname)


def _load_font(family: str, size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont:
    fname = "Fredoka-Bold.ttf" if family == "display" else "Nunito-Bold.ttf"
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
) -> int:
    d = ImageDraw.Draw(canvas)
    font = _load_font("body", font_size, "ExtraBold")
    tb = d.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    pw, ph = tw + pad_x * 2, th + pad_y * 2
    x1, y1 = center_x - pw // 2, top_y
    d.rounded_rectangle((x1, y1, x1 + pw, y1 + ph), radius=ph // 2, fill=fill + (255,))
    d.text((x1 + pad_x, y1 + pad_y - tb[1]), text, font=font, fill=text_color + (255,))
    return y1 + ph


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


def _render_hero_slide(
    photo_path: str,
    layout: str,
    badge: str,
    headline: str,
    subline: str,
    book: Optional[Dict] = None,
    page_label: str = "",
    cta_pill: Optional[str] = None,
) -> Image.Image:
    W, H = 1080, 1350

    if layout == "editorial":
        # Vollbild-Foto mit kompakter schwebender Headline-Box oben & CTA/Handle unten
        canvas = Image.new("RGBA", (W, H), CREAM + (255,))
        _paste_photo_rounded(canvas, photo_path, (0, 0, W, H), radius=0)
        # Sanfter Verlauf oben und unten fuer perfekte Lesbarkeit
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for i in range(360):
            alpha = int(175 * (1 - i / 360))
            gd.line([(0, i), (W, i)], fill=(31, 58, 55, alpha))
        for i in range(250):
            alpha = int(185 * (i / 250))
            gd.line([(0, H - 250 + i), (W, H - 250 + i)], fill=(31, 58, 55, alpha))
        canvas.alpha_composite(grad)

        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 52, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=25) + 20
        f_head = _load_font("display", 54, "Bold")
        for ln in _wrap_text(d, headline, f_head, W - 110)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_head)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_head, fill=WHITE + (255,))
            y += (tb[3] - tb[1]) + 10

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
) -> Tuple[str, str]:
    chosen = pick_layout(layout, exclude=exclude_layouts)
    canvas = _render_hero_slide(
        photo_path=photo_path,
        layout=chosen,
        badge=badge,
        headline=headline,
        subline=subline,
        book=book,
        page_label="",
        cta_pill=cta_pill,
    )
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
) -> str:
    """
    Erzeugt eine 9:16 Instagram-Story (1080x1920) in 4 wechselnden Flyer-Layouts
    mit optionalem Erklaer-/Mitmach-Text, Buchcover & DM-Hinweis.
    """
    W, H = 1080, 1920
    chosen = layout if layout in ("arc", "polaroid", "mint", "clean") else random.choice(("arc", "polaroid", "mint", "clean"))
    cov_path = _cover_path_for_book(book)
    kw = book.get("dm_keyword", "TIERE")
    cta = cta_text or f"Schreib uns \"{kw}\" per DM für den Link!"

    if chosen == "clean":
        canvas = Image.new("RGBA", (W, H), WHITE + (255,))
        d = ImageDraw.Draw(canvas)
        d.rectangle((64, 120, 82, 370), fill=MINT + (255,))
        f_b = _load_font("body", 28, "ExtraBold")
        d.text((108, 128), badge.upper(), font=f_b, fill=MINT_DARK + (255,))
        f_h = _load_font("display", 56, "Bold")
        hy = 185
        for ln in _wrap_text(d, headline, f_h, W - 180)[:2]:
            d.text((108, hy), ln, font=f_h, fill=TEXT_DARK + (255,))
            hy += 70
        _draw_rounded_card(canvas, (64, 415, W - 64, 1290), radius=34, fill=CREAM)
        _paste_photo_rounded(canvas, photo_path, (82, 433, W - 82, 1272), radius=24)
        if os.path.exists(cov_path):
            _paste_tilted_card_image(canvas, cov_path, center=(W - 195, 1215), img_size=(240, 240), angle=5.0, border=12, bottom_extra=0, radius=16)
        _draw_rounded_card(canvas, (64, 1365, W - 64, 1605), radius=30, fill=MINT_LIGHT, shadow=False)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1392
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1490, cta, fill=MINT, text_color=WHITE, font_size=28, pad_x=28, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1445
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=MINT_DARK + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)
    elif chosen == "mint":
        canvas = _draw_flyer_bg(W, H, mode="mint_full")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 115, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
            y += 70
        card_top = max(y + 30, 360)
        card_bot = 1300
        _draw_rounded_card(canvas, (64, card_top, W - 64, card_bot), radius=38, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (84, card_top + 20, W - 84, card_bot - 20), radius=28)
        if os.path.exists(cov_path):
            _paste_tilted_card_image(canvas, cov_path, center=(W - 195, card_bot - 95), img_size=(250, 250), angle=5.0, border=12, bottom_extra=0, radius=16)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=CREAM)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=MINT, text_color=WHITE, font_size=27, pad_x=26, pad_y=12)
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
        y = _draw_pill(canvas, W // 2, 115, badge, fill=MINT, text_color=WHITE, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += 70
        _paste_tilted_card_image(canvas, photo_path, center=(W // 2, 835), img_size=(800, 820), angle=-2.2, border=28, bottom_extra=40, radius=22)
        if os.path.exists(cov_path):
            _paste_tilted_card_image(canvas, cov_path, center=(825, 1185), img_size=(260, 260), angle=5.5, border=12, bottom_extra=0, radius=16)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=WHITE)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=YELLOW, text_color=TEXT_DARK, font_size=27, pad_x=26, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1442
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=MINT_DARK + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)
    else:
        # Standard "arc" Flyer-Story
        canvas = _draw_flyer_bg(W, H, mode="mint_arc")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 115, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
            y += 70
        card_top = max(y + 30, 380)
        card_bot = 1300
        _draw_rounded_card(canvas, (64, card_top, W - 64, card_bot), radius=38, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (84, card_top + 20, W - 84, card_bot - 20), radius=28)
        if os.path.exists(cov_path):
            _paste_tilted_card_image(canvas, cov_path, center=(W - 195, card_bot - 95), img_size=(250, 250), angle=5.0, border=12, bottom_extra=0, radius=16)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=WHITE)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=MINT, text_color=WHITE, font_size=27, pad_x=26, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1442
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=MINT_DARK + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)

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
    chosen = pick_layout(layout, exclude=exclude_layouts)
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

    L = abc_sample.get("letter", "E")
    word = abc_sample.get("word", "Erzieher")
    l_col = LETTER_RGB.get(L, MINT_DARK)
    _draw_rounded_card(c2, (64, y2, W - 64, y2 + 490), radius=34, fill=WHITE)
    f_bigL = _load_font("display", 145, "Bold")
    d2.text((112, y2 + 24), L, font=f_bigL, fill=l_col + (255,))
    f_wie = _load_font("display", 48, "Bold")
    d2.text((230, y2 + 88), f"wie {word}", font=f_wie, fill=TEXT_DARK + (255,))

    f_body = _load_font("body", 30, "SemiBold")
    by = y2 + 205
    for ln in _wrap_text(d2, abc_sample.get("text", ""), f_body, W - 210)[:4]:
        d2.text((112, by), ln, font=f_body, fill=TEXT_DARK + (255,))
        by += 44
    if abc_sample.get("task"):
        f_task = _load_font("body", 28, "Bold")
        for ln in _wrap_text(d2, f"Mitmach-Frage: {abc_sample['task']}", f_task, W - 210)[:2]:
            d2.text((112, by + 16), ln, font=f_task, fill=l_col + (255,))
            by += 38

    box3_y = y2 + 525
    _draw_rounded_card(
        c2, (64, box3_y, W - 64, H - 125), radius=30,
        fill=CREAM if mint_bg_s2 else MINT_LIGHT, shadow=False,
    )
    f_btitle = _load_font("body", 30, "ExtraBold")
    d2.text((104, box3_y + 34), "Immer gleicher 3-Satz-Aufbau:", font=f_btitle, fill=MINT_DARK + (255,))
    f_bullet = _load_font("body", 27, "SemiBold")
    bullets = [
        "1. Artikel (der/die/das) + Wort im Singular",
        "2. Pronomen (er/sie/es) + einfache Info",
        "3. Plural bzw. Arbeitsort + Mitmach-Frage",
    ]
    b_y = box3_y + 92
    for b in bullets:
        d2.text((104, b_y), b, font=f_bullet, fill=TEXT_DARK + (255,))
        b_y += 50
    f_note = _load_font("body", 25, "Bold")
    d2.text((104, b_y + 22), "So entsteht Sprachgefühl – ohne Schulgefühl.", font=f_note, fill=MINT_DARK + (255,))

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
        c4, W // 2, 48, f"K wie Kinderbuch · {book.get('price_eur', '11,99 €')} bei Amazon",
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
    if "tiere" in short and "berufe" in short and os.path.exists(c_tiere) and os.path.exists(c_berufe):
        _draw_rounded_card(c4, (74, cov_top, 514, cov_top + 440), radius=24, fill=WHITE)
        _paste_photo_rounded(c4, c_tiere, (88, cov_top + 14, 500, cov_top + 426), radius=18)
        _draw_rounded_card(c4, (566, cov_top, 1006, cov_top + 440), radius=24, fill=WHITE)
        _paste_photo_rounded(c4, c_berufe, (580, cov_top + 14, 992, cov_top + 426), radius=18)
        cov_bot = cov_top + 440
    else:
        cov = c_berufe if "berufe" in short else c_tiere
        _draw_rounded_card(c4, (270, cov_top, W - 270, cov_top + 540), radius=28, fill=WHITE)
        if os.path.exists(cov):
            _paste_photo_rounded(c4, cov, (286, cov_top + 16, W - 286, cov_top + 524), radius=20)
        cov_bot = cov_top + 540

    cta_y = cov_bot + 30
    _draw_rounded_card(c4, (68, cta_y, W - 68, cta_y + 188), radius=30, fill=WHITE)
    kw = book.get("dm_keyword", "TIERE")
    f_cta1 = _load_font("display", 40, "Bold")
    f_cta2 = _load_font("body", 27, "SemiBold")
    t_cta1 = f"Kommentiere \"{kw}\""
    tb_c1 = d4.textbbox((0, 0), t_cta1, font=f_cta1)
    d4.text(((W - (tb_c1[2] - tb_c1[0])) // 2, cta_y + 28), t_cta1, font=f_cta1, fill=MINT_DARK + (255,))
    t_cta2 = "und wir senden dir den direkten Amazon-Link per Nachricht!"
    cy = cta_y + 88
    for ln in _wrap_text(d4, t_cta2, f_cta2, W - 200):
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
        y = _draw_pill(canvas, W // 2, 892, f"K wie Kinderbuch · {book.get('price_eur', '11,99 €')}", fill=YELLOW, text_color=TEXT_DARK, font_size=23) + 18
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
        y = _draw_pill(canvas, W // 2, 48, f"K wie Kinderbuch · {book.get('price_eur', '11,99 €')} bei Amazon", fill=MINT, text_color=WHITE, font_size=24) + 22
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
        y = _draw_pill(canvas, W // 2, 46, f"K wie Kinderbuch · {book.get('price_eur', '11,99 €')} bei Amazon", fill=YELLOW, text_color=TEXT_DARK, font_size=24) + 22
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
) -> str:
    """
    Erzeugt eine 9:16 Instagram-Story (1080x1920) in 4 wechselnden Flyer-Layouts
    mit optionalem Erklaer-/Mitmach-Text, Buchcover & DM-Hinweis.
    """
    W, H = 1080, 1920
    chosen = layout if layout in ("arc", "polaroid", "mint", "clean") else random.choice(("arc", "polaroid", "mint", "clean"))
    cov_path = _cover_path_for_book(book)
    kw = book.get("dm_keyword", "TIERE")
    cta = cta_text or f"Schreib uns \"{kw}\" per DM für den Link!"

    if chosen == "clean":
        canvas = Image.new("RGBA", (W, H), WHITE + (255,))
        d = ImageDraw.Draw(canvas)
        d.rectangle((64, 120, 82, 370), fill=MINT + (255,))
        f_b = _load_font("body", 28, "ExtraBold")
        d.text((108, 128), badge.upper(), font=f_b, fill=MINT_DARK + (255,))
        f_h = _load_font("display", 56, "Bold")
        hy = 185
        for ln in _wrap_text(d, headline, f_h, W - 180)[:2]:
            d.text((108, hy), ln, font=f_h, fill=TEXT_DARK + (255,))
            hy += 70
        _draw_rounded_card(canvas, (64, 415, W - 64, 1290), radius=34, fill=CREAM)
        _paste_photo_rounded(canvas, photo_path, (82, 433, W - 82, 1272), radius=24)
        if os.path.exists(cov_path):
            _paste_tilted_card_image(canvas, cov_path, center=(W - 195, 1215), img_size=(240, 240), angle=5.0, border=12, bottom_extra=0, radius=16)
        _draw_rounded_card(canvas, (64, 1365, W - 64, 1605), radius=30, fill=MINT_LIGHT, shadow=False)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1392
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1490, cta, fill=MINT, text_color=WHITE, font_size=28, pad_x=28, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1445
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=MINT_DARK + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)
    elif chosen == "mint":
        canvas = _draw_flyer_bg(W, H, mode="mint_full")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 115, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
            y += 70
        card_top = max(y + 30, 360)
        card_bot = 1300
        _draw_rounded_card(canvas, (64, card_top, W - 64, card_bot), radius=38, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (84, card_top + 20, W - 84, card_bot - 20), radius=28)
        if os.path.exists(cov_path):
            _paste_tilted_card_image(canvas, cov_path, center=(W - 195, card_bot - 95), img_size=(250, 250), angle=5.0, border=12, bottom_extra=0, radius=16)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=CREAM)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=MINT, text_color=WHITE, font_size=27, pad_x=26, pad_y=12)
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
        y = _draw_pill(canvas, W // 2, 115, badge, fill=MINT, text_color=WHITE, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=TEXT_DARK + (255,))
            y += 70
        _paste_tilted_card_image(canvas, photo_path, center=(W // 2, 835), img_size=(800, 820), angle=-2.2, border=28, bottom_extra=40, radius=22)
        if os.path.exists(cov_path):
            _paste_tilted_card_image(canvas, cov_path, center=(825, 1185), img_size=(260, 260), angle=5.5, border=12, bottom_extra=0, radius=16)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=WHITE)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=YELLOW, text_color=TEXT_DARK, font_size=27, pad_x=26, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1442
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=MINT_DARK + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)
    else:
        # Standard "arc" Flyer-Story
        canvas = _draw_flyer_bg(W, H, mode="mint_arc")
        d = ImageDraw.Draw(canvas)
        y = _draw_pill(canvas, W // 2, 115, badge, fill=YELLOW, text_color=TEXT_DARK, font_size=28) + 28
        f_h = _load_font("display", 56, "Bold")
        for ln in _wrap_text(d, headline, f_h, W - 120)[:2]:
            tb = d.textbbox((0, 0), ln, font=f_h)
            d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
            y += 70
        card_top = max(y + 30, 380)
        card_bot = 1300
        _draw_rounded_card(canvas, (64, card_top, W - 64, card_bot), radius=38, fill=WHITE)
        _paste_photo_rounded(canvas, photo_path, (84, card_top + 20, W - 84, card_bot - 20), radius=28)
        if os.path.exists(cov_path):
            _paste_tilted_card_image(canvas, cov_path, center=(W - 195, card_bot - 95), img_size=(250, 250), angle=5.0, border=12, bottom_extra=0, radius=16)
        _draw_rounded_card(canvas, (64, 1375, W - 64, 1605), radius=32, fill=WHITE)
        if subtext:
            f_s = _load_font("body", 27, "SemiBold")
            sy = 1400
            for ln in _wrap_text(d, subtext, f_s, W - 190)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_s)
                d.text(((W - (tb[2] - tb[0])) // 2, sy), ln, font=f_s, fill=TEXT_DARK + (255,))
                sy += 36
            _draw_pill(canvas, W // 2, 1495, cta, fill=MINT, text_color=WHITE, font_size=27, pad_x=26, pad_y=12)
        else:
            f_c = _load_font("body", 32, "ExtraBold")
            cy = 1442
            for ln in _wrap_text(d, cta, f_c, W - 200)[:2]:
                tb = d.textbbox((0, 0), ln, font=f_c)
                d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_c, fill=MINT_DARK + (255,))
                cy += 44
        _paste_logo(canvas, W // 2, 1650, max_h=140)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    canvas.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
    return out_path
