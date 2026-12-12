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
from PIL import Image, ImageDraw

from .knowledge import load_brand_knowledge
from .renderer import (
    CREAM,
    MINT,
    MINT_DARK,
    REPO_ROOT,
    TEXT_DARK,
    WHITE,
    YELLOW,
    _brand_band_pill,
    _cover_path_for_book,
    _draw_pill,
    _load_font,
    _paste_logo,
    _paste_photo_rounded,
    _wrap_text,
    render_reel_scene_cards,
)

MUSIC_DIR = os.path.join(REPO_ROOT, "assets", "music")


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
        take = min(dur, max(5.0, 26.0 / max(1, len(video_paths))))
        start = 0.3 if dur > take + 0.8 else 0.0
        fallback_segments.append({
            "clip_index": idx,
            "start_sec": round(start, 2),
            "end_sec": round(min(dur, start + take), 2),
            "reason": "Standard-Ausschnitt",
        })

    hook_defaults = {
        "book_launch": f"Neu: {book.get('short_name', 'ABC')}-Buch entdecken!",
        "wip": "So entsteht unser Kinderbuch",
        "story_kevin": "Hallo, ich bin Kevin!",
        "story_jan": "Hallo, ich bin Jan!",
    }
    fallback = {
        "approved": True,
        "has_speech": False,
        "hook_text": hook_defaults.get(focus, f"Einblick in {book.get('short_name', 'unser ABC-Buch')}"),
        "segments": fallback_segments,
        "subtitles": [],
        "summary": "Standard-Schnitt ohne KI-Videoanalyse",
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

    prompt = f"""Du bist Video-Cutter für das Kinderbuch-Projekt 'K wie Kinderbuch' (Buch: {book['title']}).
{focus_hint}
Hinweis von Kevin: {user_note or 'keiner'}.
{f"Bekannte ABC-Seiten in diesem Buch: [{abc_list_str}]" if abc_list_str else ""}

Analysiere ALLE Clips (Bild + gesprochener Ton!) und erstelle einen professionellen, dynamischen Reel-Schnitt (Gesamtziel 12–30 Sekunden).
Regeln:
1. Schneide verwackelte Anfänge/Enden, lange Denkpausen, Versprecher oder leere Stellen konsequent weg.
2. Behalte klare Buch-Einblicke, aufgeschlagene Seiten, Vorlese-Stellen, Entwurfs-Einblicke oder authentische Aussagen von Kevin/Jan.
3. BUCHSEITEN-TREUE (EXTREM WICHTIG!): Achte genau darauf, welche aufgeschlagene Buchseite (z. B. "L wie Lastkraftwagen") bzw. welches Motiv wirklich im Video gezeigt oder vorgelesen wird (auch falls die Seite im Video gedreht oder auf dem Kopf steht!). Trage exakt diesen Buchstaben in "visible_letters" ein (z. B. ["L"]) oder [] falls keine konkrete ABC-Seite sichtbar ist. Rate niemals!
4. UNTERTITEL BEI SPRACHE: Wenn in den gewählten Segmenten verständlich Deutsch gesprochen wird, setze "has_speech": true und transkribiere JEDE gesprochene Aussage exakt in kurzen, mobiltauglichen Untertitel-Blöcken (max. 4–6 Wörter pro Block, 100 % korrekte deutsche Rechtschreibung!) mit genauen Zeitstempeln relativ zum jeweiligen Original-Clip ("clip_index", "start_sec", "end_sec"). Wenn NICHT gesprochen wird (nur Musik/Umgebungsgeräusch), setze "has_speech": false und "subtitles": [].
5. Falls KEIN Clip für Kinderbuch-Werbung taugt (z. B. komplett unbrauchbar/schwarz), setze "approved": false.

Antworte exakt als JSON:
{{
  "approved": true,
  "reject_reason": "",
  "has_speech": true,
  "visible_letters": ["L"],
  "hook_text": "neugieriger Hook-Titel max 6 Wörter (fehlerfreies Deutsch)",
  "segments": [
    {{"clip_index": 0, "start_sec": 1.2, "end_sec": 7.5, "reason": "L wie Lastkraftwagen wird gezeigt"}}
  ],
  "subtitles": [
    {{"clip_index": 0, "start_sec": 1.3, "end_sec": 3.2, "text": "Wir sind Kevin und Jan."}}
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


def _render_hook_overlay_png(hook_text: str, out_png: str, focus: str = "peek") -> str:
    W, H = 1080, 1920
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    kicker_map = {
        "book_launch": "NEUE BUCHVORSTELLUNG",
        "wip": "WORK IN PROGRESS",
        "story_kevin": "AUTOREN · KEVIN",
        "story_jan": "AUTOREN · JAN",
    }
    kicker = kicker_map.get(focus, "K WIE KINDERBUCH")
    _draw_pill(canvas, W // 2, 118, kicker, fill=YELLOW, text_color=TEXT_DARK, font_size=24, pad_x=24, pad_y=8)

    f_hook = _load_font("display", 50, "Bold")
    lines = _wrap_text(d, hook_text, f_hook, W - 180)[:2]
    box_top = 178
    box_h = 64 + len(lines) * 62
    d.rounded_rectangle((72, box_top, W - 72, box_top + box_h), radius=32, fill=MINT + (240,))
    d.rounded_rectangle((72, box_top, W - 72, box_top + box_h), radius=32, outline=YELLOW + (255,), width=5)
    y = box_top + 28
    for ln in lines:
        tb = d.textbbox((0, 0), ln, font=f_hook)
        d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_hook, fill=WHITE + (255,))
        y += 62
    canvas.save(out_png, "PNG")
    return out_png


def _render_subtitle_png(text: str, out_png: str) -> str:
    """Erzeugt gestochen scharfen deutschen Instagram-Untertitel in sicherer unterer Zone."""
    W, H = 1080, 1920
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    f_sub = _load_font("display", 42, "Bold")
    lines = _wrap_text(d, text, f_sub, W - 210)[:2]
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


def _render_endcard_png(book: Dict[str, Any], out_png: str) -> str:
    W, H = 1080, 1920
    canvas = Image.new("RGBA", (W, H), CREAM + (255,))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, W, 520), fill=MINT + (255,))
    d.ellipse((-160, 400, W + 160, 650), fill=CREAM + (255,))

    y = _draw_pill(canvas, W // 2, 150, _brand_band_pill(book), fill=YELLOW, text_color=TEXT_DARK, font_size=30) + 34
    f_h = _load_font("display", 58, "Bold")
    for ln in _wrap_text(d, book.get("title", "K wie Kinderbuch"), f_h, W - 140)[:2]:
        tb = d.textbbox((0, 0), ln, font=f_h)
        d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_h, fill=WHITE + (255,))
        y += 72

    cov = _cover_path_for_book(book)
    if os.path.exists(cov):
        d.rounded_rectangle((220, 560, W - 220, 1200), radius=34, fill=WHITE + (255,))
        _paste_photo_rounded(canvas, cov, (240, 580, W - 240, 1180), radius=24)

    kw = book.get("dm_keyword", "TIERE")
    _draw_pill(canvas, W // 2, 1275, f"Kommentiere \"{kw}\" für den Link", fill=MINT, text_color=WHITE, font_size=34, pad_x=38, pad_y=18)
    _paste_logo(canvas, W // 2, 1460, max_h=170)
    canvas.convert("RGB").save(out_png, "PNG")
    return out_png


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
) -> Optional[str]:
    total_dur = probe_video_info(merged_mp4)["duration"] or 15.0
    overlay_items: List[Tuple[str, float, float]] = []
    if include_hook:
        hook_png = _render_hook_overlay_png(hook_text or "K wie Kinderbuch", os.path.join(work_dir, "hook.png"), focus=focus)
        overlay_items.append((hook_png, 0.0, min(3.2, max(1.0, total_dur - 1.5))))
    for idx, cue in enumerate(subtitle_cues[:18]):
        txt = (cue.get("text") or "").strip()
        if not txt:
            continue
        sub_png = _render_subtitle_png(txt, os.path.join(work_dir, f"sub_{idx}.png"))
        overlay_items.append((sub_png, float(cue["out_start"]), float(cue["out_end"])))

    inputs = ["-i", merged_mp4]
    fc_parts: List[str] = []
    cur_v = "0:v"
    for idx, (png_path, st, en) in enumerate(overlay_items):
        in_idx = idx + 1
        inputs.extend(["-i", png_path])
        src_v = f"[{cur_v}]" if not cur_v.startswith("[") else cur_v
        nxt = f"[ov{idx}]"
        fc_parts.append(f"{src_v}[{in_idx}:v]overlay=0:0:enable='between(t,{st:.2f},{en:.2f})'{nxt}")
        cur_v = nxt

    music_path = _music_path_for_focus(focus) if with_music else None
    if not overlay_items and not music_path:
        res = subprocess.run(["ffmpeg", "-y", "-i", merged_mp4, "-c", "copy", "-movflags", "+faststart", out_mp4], capture_output=True, text=True)
        return out_mp4 if (res.returncode == 0 and os.path.exists(out_mp4)) else None
    if music_path:
        m_idx = len(overlay_items) + 1
        inputs.extend(["-stream_loop", "-1", "-i", music_path])
        fade_out_st = max(0.2, total_dur - 1.2)
        if music_only:
            fc_parts.append(
                f"[{m_idx}:a]atrim=0:{total_dur:.2f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_st:.2f}:d=1.2,volume=0.82[aout]"
            )
        else:
            bg_vol = 0.14 if has_speech else 0.72
            fg_vol = 1.0 if has_speech else 0.18
            fc_parts.append(
                f"[0:a]volume={fg_vol:.2f}[fg];"
                f"[{m_idx}:a]atrim=0:{total_dur:.2f},asetpts=PTS-STARTPTS,"
                f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_st:.2f}:d=1.2,volume={bg_vol:.2f}[bg];"
                f"[fg][bg]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]"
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
) -> Optional[str]:
    """
    Schneidet alle geplanten Segmente per FFmpeg mit weichen Uebergaengen,
    fuegt Hook-Banner, gesprochene deutsche Untertitel, Hintergrundmusik (mit Ducking)
    und 2.0s Produkt-Endcard zusammen.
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

    seg_start_idx = 0
    if focus == "book_launch":
        # Hingucker-Intro (2.8s animierte Buch-Buehne) vor die Videoclips schalten
        intro_frame = extract_preview_frame(seg_files[0], os.path.join(work_dir, "intro_src.jpg"), timestamp="00:00:01")
        if intro_frame:
            intro_copy = {
                "badge": f"NEU! Band {book.get('band', '1')} · Endlich da" if book.get("band") else "NEU! Endlich da",
                "headline": plan.get("hook_text") or f"Endlich da: {book.get('short_name', 'Unser Buch')}!",
                "subline": "26 Seiten A–Z · Mitmach-Buch für Kinder",
            }
            scene_intro = render_reel_scene_cards([intro_frame], os.path.join(work_dir, "intro_cards"), book, intro_copy, "book_launch")[0]
            intro_mp4 = os.path.join(work_dir, "seg_intro.mp4")
            cmd_in = [
                "ffmpeg", "-y", "-i", scene_intro,
                "-f", "lavfi", "-t", "2.8", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", "scale=2160:3840:flags=lanczos,zoompan=z='min(zoom+0.0009,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=84:s=1080x1920:fps=30,format=yuv420p",
                "-t", "2.8", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                "-c:a", "aac", "-b:a", "128k", "-shortest", intro_mp4,
            ]
            if subprocess.run(cmd_in, capture_output=True, text=True).returncode == 0 and os.path.exists(intro_mp4):
                seg_files.insert(0, intro_mp4)
                seg_start_idx = 1

    end_png = _render_endcard_png(book, os.path.join(work_dir, "endcard.png"))
    end_mp4 = os.path.join(work_dir, "seg_endcard.mp4")
    cmd_end = [
        "ffmpeg", "-y", "-loop", "1", "-t", "2.8", "-i", end_png,
        "-f", "lavfi", "-t", "2.8", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-vf", "fps=30,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        end_mp4,
    ]
    if subprocess.run(cmd_end, capture_output=True, text=True).returncode == 0:
        seg_files.append(end_mp4)

    merged_mp4 = os.path.join(work_dir, "merged.mp4")
    ok_cat, seg_starts = _concat_with_xfade(seg_files, merged_mp4, fade_dur=0.30, transition=("wipeleft" if focus == "book_launch" else "fade"))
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
                out_st = seg_starts[idx + seg_start_idx] + rel_st
                out_en = seg_starts[idx + seg_start_idx] + rel_en
                mapped_subs.append({"text": txt, "out_start": out_st, "out_end": out_en})
                break

    has_speech = bool(plan.get("has_speech") and any(infos[m["clip_index"]]["has_audio"] for m in seg_meta))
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
        include_hook=(seg_start_idx == 0),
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
    Erzeugt aus 1 oder mehreren Fotos / Archiv-Bildern ein professionelles animiertes 9:16 Reel
    (Ken-Burns Zoom + Themen-Design + xfade-Uebergaenge + Musik + Endcard).
    """
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    os.makedirs(work_dir, exist_ok=True)

    scene_dir = os.path.join(work_dir, "scenes")
    scene_pngs = render_reel_scene_cards(photo_paths, scene_dir, book, copy, focus)
    end_png = _render_endcard_png(book, os.path.join(work_dir, "endcard.png"))
    # Genug ruhige Lesezeit pro Karte (Titelkarte 3.8s, Detail-/Textkarten 5.5s-5.8s, Endcard 3.2s)
    all_cards = [
        (p, (3.8 if i == 0 else (5.8 if i == 1 else 5.5)), i % 2 == 0)
        for i, p in enumerate(scene_pngs)
    ] + [(end_png, 3.2, False)]

    seg_files: List[str] = []
    for idx, (card_png, dur, zoom_in) in enumerate(all_cards):
        seg_out = os.path.join(work_dir, f"pseg_{idx}.mp4")
        frames = int(dur * 30)
        z_expr = f"min(zoom+0.0005,1.08)" if zoom_in else f"if(eq(on,1),1.06,max(1.00,zoom-0.0004))"
        # Vorher auf 2160x3840 skalieren fuer butterweiches Subpixel-Zoompan ohne Zittern
        vf = (
            f"scale=2160:3840:flags=lanczos,"
            f"zoompan=z='{z_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,"
            f"format=yuv420p"
        )
        cmd = [
            "ffmpeg", "-y",
            "-i", card_png,
            "-f", "lavfi", "-t", str(dur), "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-vf", vf,
            "-t", str(dur),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            seg_out,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(seg_out):
            seg_files.append(seg_out)

    if not seg_files:
        return None

    merged_mp4 = os.path.join(work_dir, "merged_photo.mp4")
    ok_cat, _ = _concat_with_xfade(seg_files, merged_mp4, fade_dur=0.32, transition=("wipeleft" if focus == "book_launch" else "fade"))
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
    )
