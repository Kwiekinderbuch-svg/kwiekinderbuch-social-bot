# -*- coding: utf-8 -*-
"""
Professionelle Reel-Engine fuer Instagram (9:16 = 1080x1920):
- Video-Analyse (Bild + Audio) mit Gemini 3.8 Flash inkl. deutschem Untertitel-Timing
- Multi-Clip Schnitt + weiche xfade-Uebergaenge + Untertitel-Overlays (Pillow PNG)
- Photo-to-Motion Reels (Ken-Burns Zoom + Szenenwechsel) fuer alle Themen auch ohne Video
- Integrierte lizenzfreie Hintergrundmusik mit automatischem Sprach-Ducking
"""
import json
import os
import re
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple
import requests
from PIL import Image, ImageDraw, ImageFilter

from .knowledge import get_abc_sample, get_pdf_sample_images, load_brand_knowledge
from .renderer import (
    CREAM,
    LETTER_RGB,
    MINT,
    MINT_DARK,
    REPO_ROOT,
    TEXT_DARK,
    WHITE,
    YELLOW,
    _brand_band_pill,
    _cover_path_for_book,
    _draw_pill,
    _draw_rounded_card,
    _infer_book_key,
    _load_font,
    _paste_3d_book_mockup,
    _paste_logo,
    _paste_pdf_sample_grid,
    _paste_photo_rounded,
    _paste_tilted_card_image,
    _resolve_pdf_page,
    _split_three_sentences,
    _theme_palette,
    _three_sentence_labels,
    _wrap_text,
    render_reel_scene_cards,
)

MUSIC_DIR = os.path.join(REPO_ROOT, "assets", "music")
SFX_DIR = os.path.join(REPO_ROOT, "assets", "sfx")


def _sfx_path(name: str) -> Optional[str]:
    p = os.path.join(SFX_DIR, f"{name}.wav")
    return p if os.path.exists(p) else None


def _music_path_for_focus(focus: str) -> Optional[str]:
    fname = "storybook_warm.m4a" if focus in ("story_kevin", "story_jan", "story", "wip", "grammar") else "playful_kalimba.m4a"
    p = os.path.join(MUSIC_DIR, fname)
    return p if os.path.exists(p) else None


def probe_video_info(video_path: str) -> Dict[str, Any]:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration:stream=codec_type,width,height",
        "-of", "json",
        video_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        return {"duration": 0.0, "has_audio": False, "width": 1080, "height": 1920}
    data = json.loads(res.stdout or "{}")
    dur = float(data.get("format", {}).get("duration") or 0.0)
    streams = data.get("streams", [])
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    vstream = next((s for s in streams if s.get("codec_type") == "video"), {})
    return {
        "duration": dur,
        "has_audio": has_audio,
        "width": int(vstream.get("width") or 1080),
        "height": int(vstream.get("height") or 1920),
    }


def extract_preview_frame(src_video: str, out_jpg: str, timestamp: str = "00:00:01") -> Optional[str]:
    os.makedirs(os.path.dirname(out_jpg), exist_ok=True)
    cmd = ["ffmpeg", "-y", "-ss", timestamp, "-i", src_video, "-frames:v", "1", "-q:v", "2", out_jpg]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(out_jpg):
        return out_jpg
    cmd2 = ["ffmpeg", "-y", "-i", src_video, "-frames:v", "1", "-q:v", "2", out_jpg]
    res2 = subprocess.run(cmd2, capture_output=True, text=True)
    return out_jpg if (res2.returncode == 0 and os.path.exists(out_jpg)) else None


def _upload_video_to_gemini(video_path: str, api_key: str) -> Optional[Tuple[str, str]]:
    size = os.path.getsize(video_path)
    ext = os.path.splitext(video_path)[1].lower()
    mime = "video/quicktime" if ext == ".mov" else "video/mp4"
    start_url = f"https://generativelanguage.googleapis.com/upload/v1beta/files?key={api_key}"
    headers = {
        "X-Goog-Upload-Protocol": "resumable",
        "X-Goog-Upload-Command": "start",
        "X-Goog-Upload-Header-Content-Length": str(size),
        "X-Goog-Upload-Header-Content-Type": mime,
        "Content-Type": "application/json",
    }
    r = requests.post(start_url, headers=headers, json={"file": {"display_name": os.path.basename(video_path)}}, timeout=30)
    if r.status_code != 200:
        print(f"[Gemini Video] Upload start failed {r.status_code}: {r.text[:200]}")
        return None
    upload_url = r.headers.get("X-Goog-Upload-URL")
    if not upload_url:
        return None
    with open(video_path, "rb") as f:
        up = requests.post(
            upload_url,
            headers={
                "Content-Length": str(size),
                "X-Goog-Upload-Offset": "0",
                "X-Goog-Upload-Command": "upload, finalize",
            },
            data=f,
            timeout=120,
        )
    if up.status_code != 200:
        print(f"[Gemini Video] Upload finalize failed {up.status_code}: {up.text[:200]}")
        return None
    file_obj = up.json().get("file", {})
    file_uri = file_obj.get("uri")
    file_name = file_obj.get("name")
    if not file_uri or not file_name:
        return None

    deadline = time.time() + 90
    while time.time() < deadline:
        st = requests.get(f"https://generativelanguage.googleapis.com/v1beta/{file_name}?key={api_key}", timeout=20).json()
        state = st.get("state")
        if state == "ACTIVE":
            return file_uri, mime
        if state == "FAILED":
            return None
        time.sleep(3)
    return None


def analyze_clips_with_gemini(
    video_paths: List[str],
    book: Dict[str, Any],
    user_note: str = "",
    focus: str = "peek",
    book_key: str = "",
) -> Dict[str, Any]:
    """
    Analysiert alle gesendeten Clips komplett (Video + Audio) mit Gemini 3.8 Flash,
    waehlt die besten Schnitt-Segmente und liefert zeitgestempelte deutsche Untertitel,
    sofern gesprochen wird.
    """
    infos = [probe_video_info(p) for p in video_paths]
    fallback_segments = []
    for idx, info in enumerate(infos):
        dur = info["duration"] or 10.0
        take = min(dur, max(5.0, 16.0 / max(1, len(video_paths))))
        start = 1.8 if dur > take + 2.2 else (0.9 if dur > take + 1.0 else 0.0)
        fallback_segments.append({
            "clip_index": idx,
            "start_sec": round(start, 2),
            "end_sec": round(min(dur, start + take), 2),
            "reason": "Sofort-Aktion ohne geschlossenes Start-Cover",
        })

    short_n = (book.get("short_name") or "Kinderbuch").lower()
    hook_defaults = {
        "book_launch": (
            f"Neues {book.get('short_name', 'ABC')}-Buch: Warum genau 3 Sätze?"
            if short_n in ("tiere", "berufe", "fahrzeuge")
            else "Neues Kinderbuch mit 3-Satz-Prinzip!"
        ),
        "wip": "So entsteht ein Kinderbuch wirklich",
        "story_kevin": "Warum wir als Ingenieure Kinderbücher machen",
        "story_jan": "Als Papa wollte ich genau dieses Buch",
    }
    fallback = {
        "approved": True,
        "has_speech": False,
        "hook_text": hook_defaults.get(focus, "Warum genau 3 Sätze Kindern so helfen"),
        "segments": fallback_segments,
        "subtitles": [],
        "summary": "Standard-Schnitt ohne geschlossenes Vorspann-Cover",
    }

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return fallback

    parts: List[Dict[str, Any]] = []
    for idx, vp in enumerate(video_paths):
        res = _upload_video_to_gemini(vp, key)
        if not res:
            return fallback
        uri, mime = res
        parts.append({"text": f"Clip {idx} (Länge {infos[idx]['duration']:.1f}s, Audio={infos[idx]['has_audio']}):"})
        parts.append({"file_data": {"mime_type": mime, "file_uri": uri}})

    focus_hint = {
        "book_launch": "Thema: Neue Buchvorstellung – betone Cover, aufgeschlagene Seiten & Begeisterung.",
        "wip": "Thema: Work in Progress – betone Entstehung, Skizzen, Layout, Ideenfindung.",
        "story_kevin": "Thema: Einzelvorstellung Kevin – Kevin stellt sich oder das Projekt persönlich vor.",
        "story_jan": "Thema: Einzelvorstellung Jan – Jan (Papa & Mitgründer) stellt sich/das Projekt vor.",
    }.get(focus, f"Thema: {focus}")

    kb = load_brand_knowledge()
    abc_map = kb.get("books_content", {}).get(book_key) or {}
    abc_list_str = ", ".join(f"{l}={p[0]}" for l, p in sorted(abc_map.items()) if p) if abc_map else ""

    launch_rule = (
        " BEI NEUER BUCHVORSTELLUNG (book_launch) PFLICHT: Der `hook_text` MUSS sofort Neugier + den Neuerscheinungs-Hinweis verbinden – z. B. „Neues Fahrzeuge-Buch: Warum genau 3 Sätze?“, „Neu erschienen: So lernen Zug-Fans Artikel!“ oder „Endlich da: Mein erstes Fahrzeuge-ABC!“."
        if focus == "book_launch"
        else ""
    )

    prompt = f"""Du bist Video-Cutter für das Kinderbuch-Projekt 'K wie Kinderbuch' (Buch: {book['title']}).
{focus_hint}
Hinweis von Kevin: {user_note or 'keiner'}.
{f"Bekannte ABC-Seiten in diesem Buch: [{abc_list_str}]" if abc_list_str else ""}

Analysiere ALLE Clips (Bild + gesprochener Ton!) und erstelle einen packenden, dynamischen Reel-Schnitt für maximale Watchtime (Gesamtziel 7–15 Sekunden ohne Sprache bzw. 11–24 Sekunden mit Sprache).
STRENGE REGELN:
1. SEKUNDE 0–1 MUSS SOFORT DIE OFFENE INNENSEITE ZEIGEN (EXTREM WICHTIG!): Überspringe das geschlossene Buchcover UND das erste halb zugeklappte Anheben des Deckels komplett! Setze `start_sec` EXAKT dann, wenn linke Textseite und rechte Bildseite bereits vollständig aufgeklappt und lesbar im Bild liegen – NIEMALS auf Sekunden mit geschlossenem Cover oder grauem Streifen „Nicht zum Wiederverkauf bestimmt“. Selbst wenn ein kurzer Clip erst bei 1.5s–2.0s ganz offen liegt, setze `start_sec` dorthin (wir ergänzen automatisch passende 3-Satz- & PDF-Szenen)!
2. SCROLL-STOPPER-HOOK (`hook_text`, max. 7 Wörter, OHNE Emojis!): Schreibe KEINEN trockenen Seitennamen wie „I wie ICE im Fahrzeuge-ABC!“ und KEIN flaches Eigenlob wie „Dieses Buch liebt jedes Kind!“ oder „Das beste Buch!“ (keine Emojis!). Formuliere stattdessen einen psychologischen Eltern-Hook mit Neugier-/Aha-Effekt, z. B.: „Warum stehen hier genau 3 Sätze?“, „So lernt dein Kind Artikel ganz ohne Druck“, „Neues Fahrzeuge-Buch: Warum genau 3 Sätze?“ oder „Darum sprechen Zug-Fans hier sofort mit“.{launch_rule}
3. Schneide verwackelte Enden, lange Denkpausen oder Versprecher komplett weg.
4. BUCHSEITEN-TREUE (EXTREM WICHTIG!): Achte genau darauf, welche aufgeschlagene Buchseite (z. B. "L wie Lastkraftwagen") bzw. welches Motiv wirklich im Video gezeigt oder vorgelesen wird (auch falls die Seite im Video gedreht oder auf dem Kopf steht!). Trage exakt diesen Buchstaben in "visible_letters" ein (z. B. ["L"]) oder [] falls keine konkrete ABC-Seite sichtbar ist. Rate niemals!
5. UNTERTITEL BEI SPRACHE: Wenn in den gewählten Segmenten verständlich Deutsch gesprochen wird, setze "has_speech": true und transkribiere JEDE gesprochene Aussage exakt in kurzen, mobiltauglichen Untertitel-Blöcken (max. 4–6 Wörter pro Block, 100 % korrekte deutsche Rechtschreibung!) mit genauen Zeitstempeln relativ zum jeweiligen Original-Clip ("clip_index", "start_sec", "end_sec"). Wenn NICHT gesprochen wird (nur Musik/Umgebungsgeräusch), setze "has_speech": false und "subtitles": [].
6. Falls KEIN Clip für Kinderbuch-Werbung taugt (z. B. komplett unbrauchbar/schwarz), setze "approved": false.

Antworte exakt als JSON:
{{
  "approved": true,
  "reject_reason": "",
  "has_speech": true,
  "visible_letters": ["L"],
  "hook_text": "psychologischer Eltern-Hook max 7 Wörter (KEIN Buchtitel!)",
  "segments": [
    {{"clip_index": 0, "start_sec": 2.1, "end_sec": 8.0, "reason": "Buch ist bereits aufgeschlagen bei L wie Lastkraftwagen"}}
  ],
  "subtitles": [
    {{"clip_index": 0, "start_sec": 2.2, "end_sec": 4.0, "text": "Wir sind Kevin und Jan."}}
  ],
  "summary": "kurze Beschreibung der gewählten Szenen"
}}"""
    parts.append({"text": prompt})

    for model in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        try:
            r = requests.post(
                url,
                json={"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json"}},
                timeout=90,
            )
            if r.status_code == 200:
                raw = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
                parsed = json.loads(raw)
                if isinstance(parsed, list) and parsed:
                    parsed = parsed[0]
                if isinstance(parsed, dict):
                    if parsed.get("approved") is False:
                        return parsed
                    segs = []
                    for s in parsed.get("segments", []):
                        ci = int(s.get("clip_index", 0))
                        if 0 <= ci < len(infos):
                            max_d = infos[ci]["duration"] or 60.0
                            st = max(0.0, min(float(s.get("start_sec", 0.0)), max_d - 0.8))
                            en = max(st + 0.8, min(float(s.get("end_sec", max_d)), max_d))
                            # Schutz gegen geschlossenen Deckel / Aufblättern bei Sekunde 0 in kurzen Buch-Clips
                            sum_low = (f"{parsed.get('summary', '')} {s.get('reason', '')}").lower()
                            if (
                                len(parsed.get("segments", [])) == 1
                                and focus in ("book_launch", "peek", "grammar")
                                and not bool(parsed.get("has_speech"))
                                and st < 0.7
                                and max_d >= 3.4
                                and any(k in sum_low for k in ("aufschlag", "aufblätt", "cover", "geöffnet"))
                            ):
                                st = min(max(st, 1.35), max_d - 2.1)
                                en = max(st + 1.8, en)
                            segs.append({"clip_index": ci, "start_sec": round(st, 2), "end_sec": round(en, 2), "reason": s.get("reason", "")})
                    if segs:
                        parsed["segments"] = segs
                        parsed["has_speech"] = bool(parsed.get("has_speech", False) and len(parsed.get("subtitles") or []) > 0)
                        print(f"[Gemini Video] Schnitt OK ({len(segs)} Segmente, speech={parsed['has_speech']}, subs={len(parsed.get('subtitles') or [])} via {model}).")
                        return parsed
            else:
                print(f"[Gemini Video] {model} HTTP {r.status_code}: {r.text[:220]}")
        except Exception as e:
            print(f"[Gemini Video] {model} Fehler: {e}")

    return fallback


def _clean_video_text(text: str) -> str:
    """Entfernt Emojis/Sonderzeichen oberhalb von BMP, damit Fredoka/Nunito niemals []-Kaesten zeichnen."""
    cleaned = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", text or "")
    return re.sub(r"\s+", " ", cleaned).strip()


def _render_hook_overlay_png(hook_text: str, out_png: str, focus: str = "peek", book: Optional[Dict[str, Any]] = None) -> str:
    """Organischer Instagram-Native-Text-Hook im 9:16 + 4:5 Feed-Safe-Bereich."""
    W, H = 1080, 1920
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    f_hook = _load_font("display", 52, "Bold")
    lines = _wrap_text(d, _clean_video_text(hook_text), f_hook, W - 230)[:3]
    if not lines:
        canvas.save(out_png, "PNG")
        return out_png

    # 4:5-Feed-Crop von 1080x1920 beginnt bei y=285 -> Hook sitzt sicher bei y>=290, ohne Beschnitt!
    y_start = 305
    if focus == "book_launch":
        pal = _theme_palette(book)
        band = str((book or {}).get("band") or "").strip()
        pill_txt = f"NEUERSCHEINUNG · BAND {band}" if band.isdigit() else "NEUERSCHEINUNG · NEUES BUCH"
        pill_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        y_pill_bot = _draw_pill(
            pill_layer, W // 2, 290, pill_txt,
            fill=pal["highlight"], text_color=TEXT_DARK, font_size=21, pad_x=24, pad_y=8,
        )
        p_sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        p_sh.paste((10, 18, 20, 165), (0, 4), pill_layer.split()[3])
        p_sh = p_sh.filter(ImageFilter.GaussianBlur(8))
        canvas.alpha_composite(p_sh)
        canvas.alpha_composite(pill_layer)
        y_start = max(352, y_pill_bot + 16)

    # Weicher Kontrast-Schatten hinter der nativen weissen Instagram-Typo (kein Kasten!)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    y = y_start
    for ln in lines:
        tb = sd.textbbox((0, 0), ln, font=f_hook)
        lx = (W - (tb[2] - tb[0])) // 2
        sd.text((lx, y + 4), ln, font=f_hook, fill=(10, 18, 20, 225), stroke_width=8, stroke_fill=(10, 18, 20, 225))
        y += 64
    sh = sh.filter(ImageFilter.GaussianBlur(8))
    canvas.alpha_composite(sh)

    d = ImageDraw.Draw(canvas)
    y = y_start
    for ln in lines:
        tb = d.textbbox((0, 0), ln, font=f_hook)
        lx = (W - (tb[2] - tb[0])) // 2
        d.text(
            (lx, y), ln, font=f_hook, fill=WHITE + (255,),
            stroke_width=3, stroke_fill=(18, 30, 32, 235),
        )
        y += 64
    canvas.save(out_png, "PNG")
    return out_png


def _render_callout_overlay_png(
    kicker: str,
    text: str,
    out_png: str,
    book: Optional[Dict[str, Any]] = None,
) -> str:
    """Schlanker nativer Instagram-Textsticker im sicheren unteren Reel-Bereich (kein Werbekasten)."""
    W, H = 1080, 1920
    pal = _theme_palette(book)
    acc_d = pal["accent_dark"]
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    f_sub = _load_font("body", 34, "Bold")
    f_kick = _load_font("body", 21, "ExtraBold")
    lines = _wrap_text(d, _clean_video_text(text), f_sub, W - 210)[:2]
    kicker = _clean_video_text(kicker)
    if not lines:
        canvas.save(out_png, "PNG")
        return out_png

    max_lw = max(
        d.textbbox((0, 0), kicker.upper(), font=f_kick)[2] - d.textbbox((0, 0), kicker.upper(), font=f_kick)[0],
        *(d.textbbox((0, 0), ln, font=f_sub)[2] - d.textbbox((0, 0), ln, font=f_sub)[0] for ln in lines),
    )
    box_w = min(W - 110, max_lw + 76)
    box_h = 64 + len(lines) * 44
    x1 = (W - box_w) // 2
    y2 = 1555
    y1 = y2 - box_h

    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x1, y1 + 5, x1 + box_w, y2 + 5), radius=24, fill=(0, 0, 0, 95))
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    canvas.alpha_composite(sh)

    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((x1, y1, x1 + box_w, y2), radius=24, fill=(255, 255, 255, 238))
    tb_k = d.textbbox((0, 0), kicker.upper(), font=f_kick)
    d.text(((W - (tb_k[2] - tb_k[0])) // 2, y1 + 16), kicker.upper(), font=f_kick, fill=acc_d + (255,))
    cy = y1 + 48
    for ln in lines:
        tb = d.textbbox((0, 0), ln, font=f_sub)
        d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_sub, fill=TEXT_DARK + (255,))
        cy += 44
    canvas.save(out_png, "PNG")
    return out_png


def _render_subtitle_png(text: str, out_png: str) -> str:
    """Erzeugt gestochen scharfen deutschen Instagram-Untertitel in sicherer unterer Zone."""
    W, H = 1080, 1920
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    f_sub = _load_font("display", 42, "Bold")
    lines = _wrap_text(d, _clean_video_text(text), f_sub, W - 210)[:2]
    if not lines:
        canvas.save(out_png, "PNG")
        return out_png
    line_h = 54
    pad_y = 22
    box_h = len(lines) * line_h + pad_y * 2
    max_lw = max((d.textbbox((0, 0), ln, font=f_sub)[2] - d.textbbox((0, 0), ln, font=f_sub)[0]) for ln in lines)
    box_w = min(W - 110, max_lw + 76)
    x1 = (W - box_w) // 2
    y2 = 1565
    y1 = y2 - box_h
    d.rounded_rectangle((x1, y1, x1 + box_w, y2), radius=26, fill=(24, 48, 45, 230), outline=YELLOW + (255,), width=4)
    cy = y1 + pad_y
    for ln in lines:
        tb = d.textbbox((0, 0), ln, font=f_sub)
        d.text(((W - (tb[2] - tb[0])) // 2, cy - tb[1] // 2), ln, font=f_sub, fill=WHITE + (255,))
        cy += line_h
    canvas.save(out_png, "PNG")
    return out_png


def _render_3satz_broll_png(
    book: Dict[str, Any],
    abc_sample: Optional[Dict[str, Any]],
    out_png: str,
) -> str:
    """Save-Magnet 9:16-Szene: Erklaert das konkrete 3-Satz-Prinzip in 3 klaren Karten."""
    W, H = 1080, 1920
    bkey = _infer_book_key(book, abc_sample)
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]

    canvas = Image.new("RGBA", (W, H), sbg + (255,))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, W, 24), fill=acc + (255,))

    sample = abc_sample or {}
    ltr = (sample.get("letter") or "A").upper()[:1]
    word = _clean_video_text(sample.get("word") or "")
    matched = bool(sample.get("is_page_matched") and word)
    pill_t = f"3-SATZ-PRINZIP · {ltr} WIE {word.upper()}" if matched else "WARUM ELTERN DIESES PRINZIP LIEBEN"
    y = _draw_pill(canvas, W // 2, 190, pill_t, fill=hi, text_color=TEXT_DARK, font_size=26, pad_x=28, pad_y=12) + 34

    f_h = _load_font("serif", 56, "Bold")
    for ln in _wrap_text(d, "Jede Seite folgt derselben Struktur:", f_h, W - 150)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_h)
        d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=TEXT_DARK + (255,))
        y += 68

    labels = _three_sentence_labels(bkey)
    sents = _split_three_sentences(sample.get("text", ""))
    defaults = [
        "Klare Vorstellung mit passendem Artikel (der/die/das).",
        "Kindgerechte Anknüpfung mit Pronomen (er/sie/es).",
        "Mehr-Zahl oder Alltag – direkt zum Nachsprechen.",
    ]

    cy = max(y + 42, 430)
    f_lbl = _load_font("body", 24, "ExtraBold")
    f_txt = _load_font("serif", 35, "Bold")
    f_num = _load_font("display", 40, "Bold")
    for idx in range(3):
        card_h = 240
        _draw_rounded_card(canvas, (76, cy, W - 76, cy + card_h), radius=28, fill=WHITE, outline=acc_l, outline_w=3)
        b_fill = acc if idx % 2 == 0 else hi
        b_txt = WHITE if idx % 2 == 0 else TEXT_DARK
        d.ellipse((108, cy + 32, 178, cy + 102), fill=b_fill + (255,))
        nb = d.textbbox((0, 0), str(idx + 1), font=f_num)
        d.text((143 - (nb[2] - nb[0]) // 2, cy + 44), str(idx + 1), font=f_num, fill=b_txt + (255,))
        d.text((204, cy + 40), f"SATZ {idx + 1} · {labels[idx].upper()}", font=f_lbl, fill=acc_d + (255,))
        raw_s = _clean_video_text(sents[idx] if idx < len(sents) else defaults[idx])
        ty = cy + 92
        for ln in _wrap_text(d, f"„{raw_s}“" if idx < len(sents) else raw_s, f_txt, W - 300)[:3]:
            d.text((204, ty), ln, font=f_txt, fill=TEXT_DARK + (255,))
            ty += 44
        cy += card_h + 30

    _draw_pill(canvas, W // 2, max(cy + 26, 1310), "Tipp: Beitrag direkt speichern!", fill=acc, text_color=WHITE, font_size=28, pad_x=32, pad_y=14)
    canvas.convert("RGB").save(out_png, "PNG")
    return out_png


def _render_pdf_broll_png(
    book: Dict[str, Any],
    abc_sample: Optional[Dict[str, Any]],
    out_png: str,
    focus: str = "peek",
) -> Optional[str]:
    """Erzeugt eine scharfe 9:16 B-Roll-Szene aus der Original-PDF-Illustration oder 2x2-Galerie."""
    W, H = 1080, 1920
    bkey = _infer_book_key(book, abc_sample)
    pdf_matched = _resolve_pdf_page(book, abc_sample) if (abc_sample or {}).get("is_page_matched") else None
    pdf_gallery = get_pdf_sample_images(bkey, count=4) if bkey else []
    if not pdf_matched and not pdf_gallery:
        return None
    pal = _theme_palette(book, abc_sample)
    acc, acc_d, acc_l, sbg, hi = pal["accent"], pal["accent_dark"], pal["accent_light"], pal["soft_bg"], pal["highlight"]

    canvas = Image.new("RGBA", (W, H), sbg + (255,))
    d = ImageDraw.Draw(canvas)
    ltr = ((abc_sample or {}).get("letter") or "A").upper()[:1]
    lcol = LETTER_RGB.get(ltr, acc)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(over).text((500, 150), ltr, font=_load_font("display", 780, "Bold"), fill=lcol + (34,))
    canvas.alpha_composite(over)

    if pdf_matched:
        w_up = (abc_sample or {}).get("word", "ABC").upper()
        title_pill = f"NEUES BUCH · {ltr} WIE {w_up}" if focus == "book_launch" else f"{ltr} WIE {w_up}"
    else:
        title_pill = "NEUES BUCH · 52 ABC-SEITEN" if focus == "book_launch" else "52 ABC-SEITEN · ORIGINAL-BILDER"
    _draw_pill(canvas, W // 2, 165, title_pill, fill=acc, text_color=WHITE, font_size=30, pad_x=34, pad_y=13)
    if pdf_matched:
        _paste_tilted_card_image(canvas, pdf_matched, center=(W // 2, 815), img_size=(840, 840), angle=-1.8, border=24, bottom_extra=32, radius=24)
    else:
        _draw_rounded_card(canvas, (78, 360, W - 78, 1300), radius=34, fill=WHITE)
        _paste_pdf_sample_grid(canvas, pdf_gallery, (104, 386, W - 104, 1274), gap=18, radius=20)

    _draw_rounded_card(canvas, (76, 1345, W - 76, 1590), radius=30, fill=WHITE, outline=acc_l, outline_w=3)
    d = ImageDraw.Draw(canvas)
    q = (abc_sample or {}).get("task") or "Klare 3-Satz-Struktur + Mitmach-Frage auf jeder Doppelseite!"
    f_b = _load_font("serif", 36, "Bold")
    lines = _wrap_text(d, q, f_b, W - 210)[:2]
    cy = 1390 if len(lines) == 2 else 1435
    for ln in lines:
        tb = d.textbbox((0, 0), ln, font=f_b)
        d.text(((W - (tb[2] - tb[0])) // 2, cy), ln, font=f_b, fill=TEXT_DARK + (255,))
        cy += 48
    canvas.convert("RGB").save(out_png, "PNG")
    return out_png


def _render_endcard_png(book: Dict[str, Any], out_png: str, focus: str = "peek") -> str:
    W, H = 1080, 1920
    pal = _theme_palette(book)
    acc, acc_d, sbg, hi = pal["accent"], pal["accent_dark"], pal["soft_bg"], pal["highlight"]
    canvas = Image.new("RGBA", (W, H), sbg + (255,))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, W, 520), fill=acc + (255,))
    d.ellipse((-160, 400, W + 160, 650), fill=sbg + (255,))

    if focus == "book_launch":
        band = str((book or {}).get("band") or "").strip()
        top_pill = f"NEUERSCHEINUNG · BAND {band}" if band.isdigit() else "NEUERSCHEINUNG · NEUES BUCH"
        cta_txt = "Jetzt neu · Idee speichern & Bio-Link!"
    else:
        top_pill = _brand_band_pill(book)
        cta_txt = "Speicher dir den Buch-Tipp · Bio-Link!"

    y = _draw_pill(canvas, W // 2, 165, top_pill, fill=hi, text_color=TEXT_DARK, font_size=30) + 34
    f_h = _load_font("serif", 58, "Bold")
    for ln in _wrap_text(d, book.get("title", "K wie Kinderbuch"), f_h, W - 140)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_h)
        d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
        y += 72

    cov = _cover_path_for_book(book)
    if cov and os.path.exists(cov):
        _paste_3d_book_mockup(canvas, book, cov, center=(W // 2, 875), img_size=(580, 580), angle=-2.5)

    _draw_pill(canvas, W // 2, 1280, cta_txt, fill=acc, text_color=WHITE, font_size=30, pad_x=34, pad_y=16)
    _paste_logo(canvas, W // 2, 1465, max_h=170)
    canvas.convert("RGB").save(out_png, "PNG")
    return out_png


def _animate_card_mp4(png_path: str, out_mp4: str, dur: float, zoom_in: bool = True) -> bool:
    """Animiert eine 9:16-PNG-Karte mit weichem Ken-Burns-Zoom (Subpixel-Skalierung)."""
    frames = max(24, int(round(dur * 30)))
    z_step = 0.08 / float(frames)
    z_expr = f"min(zoom+{z_step:.5f},1.08)" if zoom_in else f"if(eq(on,1),1.08,max(1.00,zoom-{z_step:.5f}))"
    vf = (
        f"scale=2160:3840:flags=lanczos,"
        f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,"
        f"format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y",
        "-i", png_path,
        "-f", "lavfi", "-t", f"{dur:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-vf", vf,
        "-t", f"{dur:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        out_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode == 0 and os.path.exists(out_mp4)


def _concat_with_xfade(seg_files: List[str], out_merged: str, fade_dur: float = 0.30, transition: str = "fade") -> Tuple[bool, List[float]]:
    """
    Fuegt Videosegmente mit weichen xfade/acrossfade-Uebergaengen zusammen
    und gibt (ok, segment_start_offsets_in_output) zurueck.
    """
    durs = [max(0.5, probe_video_info(sf)["duration"]) for sf in seg_files]
    starts: List[float] = [0.0]
    if len(seg_files) == 1:
        res = subprocess.run(["ffmpeg", "-y", "-i", seg_files[0], "-c", "copy", out_merged], capture_output=True, text=True)
        return (res.returncode == 0 and os.path.exists(out_merged)), starts

    inputs: List[str] = []
    for sf in seg_files:
        inputs.extend(["-i", sf])

    v_filters: List[str] = []
    a_filters: List[str] = []
    cur_v = "[0:v]"
    cur_a = "[0:a]"
    cur_len = durs[0]
    for i in range(1, len(seg_files)):
        fd = min(fade_dur, cur_len * 0.35, durs[i] * 0.35)
        offset = max(0.1, cur_len - fd)
        starts.append(offset)
        nv = f"[vx{i}]"
        na = f"[ax{i}]"
        v_filters.append(f"{cur_v}[{i}:v]xfade=transition={transition}:duration={fd:.3f}:offset={offset:.3f}{nv}")
        a_filters.append(f"{cur_a}[{i}:a]acrossfade=d={fd:.3f}:c1=tri:c2=tri{na}")
        cur_v, cur_a = nv, na
        cur_len = offset + durs[i]

    fc = ";".join(v_filters + a_filters)
    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", fc,
        "-map", cur_v, "-map", cur_a,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        out_merged,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(out_merged):
        return True, starts

    # Fallback auf harten Concat falls xfade scheitert
    concat_txt = out_merged + ".txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for sf in seg_files:
            f.write(f"file '{sf.replace(chr(92), '/')}'\n")
    res2 = subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c", "copy", out_merged], capture_output=True, text=True)
    acc = 0.0
    fallback_starts = []
    for d in durs:
        fallback_starts.append(acc)
        acc += d
    return (res2.returncode == 0 and os.path.exists(out_merged)), fallback_starts


def _finalize_reel_with_overlays_and_music(
    merged_mp4: str,
    out_mp4: str,
    work_dir: str,
    hook_text: str,
    focus: str,
    subtitle_cues: List[Dict[str, Any]],
    has_speech: bool,
    with_music: bool,
    music_only: bool = False,
    include_hook: bool = True,
    book: Optional[Dict[str, Any]] = None,
    callout_cues: Optional[List[Dict[str, Any]]] = None,
    transition_times: Optional[List[float]] = None,
) -> Optional[str]:
    total_dur = probe_video_info(merged_mp4)["duration"] or 15.0
    overlay_items: List[Tuple[str, float, float, bool]] = []
    if include_hook:
        hook_png = _render_hook_overlay_png(hook_text or "K wie Kinderbuch", os.path.join(work_dir, "hook.png"), focus=focus, book=book)
        overlay_items.append((hook_png, 0.0, min(2.7, max(1.0, total_dur - 1.5)), True))
    for idx, co in enumerate(callout_cues or []):
        co_png = _render_callout_overlay_png(co["kicker"], co["text"], os.path.join(work_dir, f"callout_{idx}.png"), book=book)
        overlay_items.append((co_png, float(co["start"]), float(co["end"]), True))
    for idx, cue in enumerate(subtitle_cues[:18]):
        txt = (cue.get("text") or "").strip()
        if not txt:
            continue
        sub_png = _render_subtitle_png(txt, os.path.join(work_dir, f"sub_{idx}.png"))
        overlay_items.append((sub_png, float(cue["out_start"]), float(cue["out_end"]), False))

    inputs = ["-i", merged_mp4]
    fc_parts: List[str] = []
    cur_v = "0:v"
    for idx, (png_path, st, en, smooth_fade) in enumerate(overlay_items):
        in_idx = idx + 1
        if smooth_fade and (en - st) >= 0.65:
            inputs.extend(["-loop", "1", "-framerate", "30", "-t", f"{en:.2f}", "-i", png_path])
            fade_out_t = max(st + 0.25, en - 0.22)
            ov_tag = f"[ovsrc{idx}]"
            fc_parts.append(
                f"[{in_idx}:v]format=rgba,"
                f"fade=t=in:st={st:.2f}:d=0.20:alpha=1,"
                f"fade=t=out:st={fade_out_t:.2f}:d=0.22:alpha=1{ov_tag}"
            )
            ov_ref = ov_tag
        else:
            inputs.extend(["-i", png_path])
            ov_ref = f"[{in_idx}:v]"
        src_v = f"[{cur_v}]" if not cur_v.startswith("[") else cur_v
        nxt = f"[ov{idx}]"
        fc_parts.append(f"{src_v}{ov_ref}overlay=0:0:enable='between(t,{st:.2f},{en:.2f})':eof_action=pass{nxt}")
        cur_v = nxt

    music_path = _music_path_for_focus(focus) if with_music else None
    if not overlay_items and not music_path:
        res = subprocess.run(["ffmpeg", "-y", "-i", merged_mp4, "-c", "copy", "-movflags", "+faststart", out_mp4], capture_output=True, text=True)
        return out_mp4 if (res.returncode == 0 and os.path.exists(out_mp4)) else None
    if music_path:
        m_idx = len(overlay_items) + 1
        inputs.extend(["-stream_loop", "-1", "-i", music_path])
        fade_out_st = max(0.2, total_dur - 1.2)

        # Subtile Sound-Effekte (Seitenwechsel / Whoosh / Callout-Plopp) abmischen
        sfx_events: List[Tuple[str, int, float]] = []
        if not has_speech:
            flip_p = _sfx_path("page_flip")
            whoosh_p = _sfx_path("whoosh_soft")
            pop_p = _sfx_path("pop_soft")
            for t_idx, ts in enumerate((transition_times or [])[1:]):
                if 0.3 <= ts <= total_dur - 0.5:
                    sp = (flip_p if (t_idx % 2 == 0 and flip_p) else whoosh_p) or flip_p
                    if sp:
                        sfx_events.append((sp, int(ts * 1000), 0.36))
            for co in (callout_cues or []):
                st_c = float(co.get("start", 0.0))
                if pop_p and 0.4 <= st_c <= total_dur - 0.6:
                    sfx_events.append((pop_p, int(st_c * 1000), 0.24))
        sfx_events = sfx_events[:6]

        mix_refs: List[str] = []
        if music_only:
            fc_parts.append(
                f"[{m_idx}:a]atrim=0:{total_dur:.2f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_st:.2f}:d=1.2,volume=0.80[bg]"
            )
            mix_refs.append("[bg]")
        else:
            bg_vol = 0.14 if has_speech else 0.70
            fg_vol = 1.0 if has_speech else 0.18
            fc_parts.append(f"[0:a]volume={fg_vol:.2f}[fg]")
            fc_parts.append(
                f"[{m_idx}:a]atrim=0:{total_dur:.2f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_st:.2f}:d=1.2,volume={bg_vol:.2f}[bg]"
            )
            mix_refs.extend(["[fg]", "[bg]"])

        for s_i, (sp_path, delay_ms, gain) in enumerate(sfx_events):
            in_sfx = m_idx + 1 + s_i
            inputs.extend(["-i", sp_path])
            s_ref = f"[sfx{s_i}]"
            fc_parts.append(f"[{in_sfx}:a]adelay={delay_ms}|{delay_ms},volume={gain:.2f}{s_ref}")
            mix_refs.append(s_ref)

        if len(mix_refs) == 1:
            fc_parts.append(f"{mix_refs[0]}loudnorm=I=-14:TP=-1.5:LRA=9[aout]")
        else:
            fc_parts.append(
                f"{''.join(mix_refs)}amix=inputs={len(mix_refs)}:duration=first:dropout_transition=2:normalize=0,"
                f"loudnorm=I=-14:TP=-1.5:LRA=9[aout]"
            )
        a_map = "[aout]"
        a_codec = ["-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2"]
    else:
        a_map = "0:a"
        a_codec = ["-c:a", "copy"]

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", cur_v, "-map", a_map,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        *a_codec,
        "-movflags", "+faststart",
        out_mp4,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not os.path.exists(out_mp4):
        print(f"[Reel Finalize Error] {res.stderr[-400:]}")
        return None
    return out_mp4


def build_smart_reel_mp4(
    video_paths: List[str],
    plan: Dict[str, Any],
    book: Dict[str, Any],
    out_mp4: str,
    work_dir: str,
    focus: str = "peek",
    with_music: bool = True,
    book_key: str = "",
) -> Optional[str]:
    """
    Schneidet alle geplanten Segmente sofort ab Sekunde 0 (echte Bewegung + Hook-Overlay),
    haengt bei Buch-Reels eine knackige animierte Original-PDF B-Roll-Szene + Themen-Endcard an
    und mischt Musik mit automatischem Sprach-Ducking darunter.
    """
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    os.makedirs(work_dir, exist_ok=True)
    infos = [probe_video_info(p) for p in video_paths]
    segments = plan.get("segments", [])
    if not segments:
        return None

    seg_files: List[str] = []
    seg_meta: List[Dict[str, Any]] = []
    for i, seg in enumerate(segments):
        ci = seg["clip_index"]
        src = video_paths[ci]
        st = seg["start_sec"]
        dur = max(1.0, seg["end_sec"] - st)
        seg_out = os.path.join(work_dir, f"seg_{i}.mp4")

        w, h = infos[ci]["width"], infos[ci]["height"]
        if h >= w:
            vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p"
        else:
            vf = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#5DA89F,fps=30,format=yuv420p"

        if infos[ci]["has_audio"]:
            cmd = [
                "ffmpeg", "-y", "-ss", str(st), "-t", str(dur), "-i", src,
                "-vf", vf,
                "-af", "loudnorm=I=-15:TP=-1.5:LRA=10",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                seg_out,
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-ss", str(st), "-t", str(dur), "-i", src,
                "-f", "lavfi", "-t", str(dur), "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", vf,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                "-c:a", "aac", "-b:a", "128k", "-shortest",
                seg_out,
            ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(seg_out):
            seg_files.append(seg_out)
            seg_meta.append({"clip_index": ci, "orig_start": st, "orig_end": st + dur})

    if not seg_files:
        return None

    has_speech = bool(plan.get("has_speech") and any(infos[m["clip_index"]]["has_audio"] for m in seg_meta))
    clip_total_dur = sum(max(0.5, probe_video_info(sf)["duration"]) for sf in seg_files)
    vis_letters = [str(x).strip().upper() for x in (plan.get("visible_letters") or []) if str(x).strip()]
    eff_bkey = book_key or _infer_book_key(book)
    abc_sample = get_abc_sample(eff_bkey or "tiere", letter=(vis_letters[0] if vis_letters else None))
    abc_sample["is_page_matched"] = bool(vis_letters)

    # Save-Magnet 3-Satz-Szene + PDF-Original-B-Roll fuer starke 8–11s Reels auch bei kurzen Clips
    if focus in ("book_launch", "peek", "grammar") and not has_speech and clip_total_dur >= 2.2:
        satz_png = _render_3satz_broll_png(book, abc_sample, os.path.join(work_dir, "broll_3satz.png"))
        satz_mp4 = os.path.join(work_dir, "seg_3satz.mp4")
        if _animate_card_mp4(satz_png, satz_mp4, dur=2.10, zoom_in=False):
            seg_files.append(satz_mp4)

        broll_png = _render_pdf_broll_png(book, abc_sample, os.path.join(work_dir, "broll_pdf.png"), focus=focus)
        if broll_png:
            broll_mp4 = os.path.join(work_dir, "seg_broll.mp4")
            if _animate_card_mp4(broll_png, broll_mp4, dur=1.65, zoom_in=True):
                seg_files.append(broll_mp4)

    # Animierte Themen-Endcard (1.45s fuer klares Speicher-/Bio-Signal)
    end_png = _render_endcard_png(book, os.path.join(work_dir, "endcard.png"), focus=focus)
    end_mp4 = os.path.join(work_dir, "seg_endcard.mp4")
    if _animate_card_mp4(end_png, end_mp4, dur=1.45, zoom_in=False):
        seg_files.append(end_mp4)

    merged_mp4 = os.path.join(work_dir, "merged.mp4")
    ok_cat, seg_starts = _concat_with_xfade(
        seg_files, merged_mp4, fade_dur=0.24, transition=("wipeleft" if focus == "book_launch" else "fade")
    )
    if not ok_cat:
        return None

    # Untertitel-Zeitstempel auf die finale Timeline mappen
    mapped_subs: List[Dict[str, Any]] = []
    for sub in plan.get("subtitles", []):
        sci = int(sub.get("clip_index", 0))
        sst = float(sub.get("start_sec", 0.0))
        sen = float(sub.get("end_sec", 0.0))
        txt = (sub.get("text") or "").strip()
        if not txt or sen <= sst:
            continue
        for idx, sm in enumerate(seg_meta):
            if sm["clip_index"] == sci and sen > sm["orig_start"] and sst < sm["orig_end"]:
                rel_st = max(0.0, sst - sm["orig_start"])
                rel_en = max(rel_st + 0.5, min(sm["orig_end"], sen) - sm["orig_start"])
                out_st = seg_starts[idx] + rel_st
                out_en = seg_starts[idx] + rel_en
                mapped_subs.append({"text": txt, "out_start": out_st, "out_end": out_en})
                break

    # In-Clip Callout nur bei laengeren Clips (>= 3.6s), weil das 3-Satz-Prinzip danach als volle Szene folgt
    clip_vis_end = (seg_starts[len(seg_meta)] - 0.15) if len(seg_starts) > len(seg_meta) else (clip_total_dur - 0.15)
    callout_cues: List[Dict[str, Any]] = []
    if not has_speech and clip_vis_end >= 3.6:
        t1_end = min(clip_vis_end, 5.1)
        if t1_end > 2.5:
            sents = _split_three_sentences(abc_sample.get("text", ""))
            if vis_letters and sents:
                s_short = sents[0][:62] + ("..." if len(sents[0]) > 62 else "")
                callout_cues.append({
                    "kicker": f"3-Satz-Prinzip · {abc_sample['letter']} wie {abc_sample['word']}",
                    "text": f"1. „{s_short}“",
                    "start": 2.1,
                    "end": t1_end,
                })
            else:
                callout_cues.append({
                    "kicker": "Unser 3-Satz-Prinzip",
                    "text": "Gleicher Aufbau festigt Artikel, Pronomen & Plural",
                    "start": 2.1,
                    "end": t1_end,
                })
        if clip_vis_end > 5.7:
            q_txt = (abc_sample.get("task") or "So sprechen Kinder beim Vorlesen automatisch mit!").strip()
            callout_cues.append({
                "kicker": "3. Mitmach-Frage direkt im Buch" if abc_sample.get("task") else "Spielerisch lernen",
                "text": q_txt,
                "start": 5.15,
                "end": min(clip_vis_end, 8.6),
            })

    return _finalize_reel_with_overlays_and_music(
        merged_mp4=merged_mp4,
        out_mp4=out_mp4,
        work_dir=work_dir,
        hook_text=plan.get("hook_text", book.get("title", "K wie Kinderbuch")),
        focus=focus,
        subtitle_cues=mapped_subs,
        has_speech=has_speech,
        with_music=with_music,
        music_only=False,
        include_hook=True,
        book=book,
        callout_cues=callout_cues,
        transition_times=seg_starts,
    )


def build_photo_motion_reel_mp4(
    photo_paths: List[str],
    book: Dict[str, Any],
    copy: Dict[str, Any],
    focus: str,
    out_mp4: str,
    work_dir: str,
    with_music: bool = True,
) -> Optional[str]:
    """
    Erzeugt aus 1 oder mehreren Fotos eine schnelle, abwechslungsreiche 9:16-Reel-Montage
    (knackiges 1.7–2.4s Pacing je Beat, Ken-Burns Zoom, Themenfarben & animierte Endcard).
    """
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    os.makedirs(work_dir, exist_ok=True)

    scene_dir = os.path.join(work_dir, "scenes")
    scene_pngs = render_reel_scene_cards(photo_paths, scene_dir, book, copy, focus)
    end_png = _render_endcard_png(book, os.path.join(work_dir, "endcard.png"), focus=focus)

    beat_durs = [1.7, 2.3, 2.4, 2.3, 2.1]
    all_cards = [
        (p, beat_durs[i] if i < len(beat_durs) else 2.2, i % 2 == 0)
        for i, p in enumerate(scene_pngs)
    ] + [(end_png, 1.2, False)]

    seg_files: List[str] = []
    for idx, (card_png, dur, zoom_in) in enumerate(all_cards):
        seg_out = os.path.join(work_dir, f"pseg_{idx}.mp4")
        if _animate_card_mp4(card_png, seg_out, dur=dur, zoom_in=zoom_in):
            seg_files.append(seg_out)

    if not seg_files:
        return None

    merged_mp4 = os.path.join(work_dir, "merged_photo.mp4")
    ok_cat, seg_starts = _concat_with_xfade(
        seg_files, merged_mp4, fade_dur=0.28, transition=("wipeleft" if focus == "book_launch" else "fade")
    )
    if not ok_cat:
        return None

    return _finalize_reel_with_overlays_and_music(
        merged_mp4=merged_mp4,
        out_mp4=out_mp4,
        work_dir=work_dir,
        hook_text=copy.get("headline", book.get("title", "K wie Kinderbuch")),
        focus=focus,
        subtitle_cues=[],
        has_speech=False,
        with_music=with_music,
        music_only=True,
        include_hook=False,
        book=book,
        transition_times=seg_starts,
    )
