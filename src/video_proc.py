# -*- coding: utf-8 -*-
"""
Intelligente Video-Analyse (Gemini File API) & Multi-Clip Reel-Schnitt (FFmpeg).
- Analysiert 1 oder mehrere Videos durchgaengig (Bild + Audio) mit Gemini 3.8 Flash
- Schneidet unruhige/unpassende Passagen heraus und behaelt nur die besten Szenen
- Fuegt Flyer-Hook-Banner (erste 3s) + saubere Produkt-Endcard (1.8s) hinzu
"""
import json
import os
import re
import subprocess
import time
from typing import Any, Dict, List, Optional, Tuple
import requests
from PIL import Image, ImageDraw

from .renderer import CREAM, MINT, MINT_DARK, TEXT_DARK, WHITE, YELLOW, _cover_path_for_book, _draw_pill, _load_font, _paste_logo, _paste_photo_rounded, _wrap_text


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
    cmd = [
        "ffmpeg", "-y",
        "-ss", timestamp,
        "-i", src_video,
        "-frames:v", "1",
        "-q:v", "2",
        out_jpg,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(out_jpg):
        return out_jpg
    # Fallback auf Frame 0 falls Video < 1s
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

    # Warten bis File ACTIVE ist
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
) -> Dict[str, Any]:
    """
    Laesst Gemini 3.8 Flash alle gesendeten Clips komplett (Video + Audio) analysieren
    und schlaegt die staerksten Schnitt-Segmente + Hook-Text vor.
    """
    infos = [probe_video_info(p) for p in video_paths]
    fallback_segments = []
    for idx, info in enumerate(infos):
        dur = info["duration"] or 10.0
        take = min(dur, max(6.0, 26.0 / max(1, len(video_paths))))
        start = 0.4 if dur > take + 1.0 else 0.0
        fallback_segments.append({"clip_index": idx, "start_sec": round(start, 2), "end_sec": round(min(dur, start + take), 2), "reason": "Standard-Ausschnitt"})

    fallback = {
        "approved": True,
        "hook_text": f"Einblick in {book.get('short_name', 'unser ABC-Buch')}",
        "segments": fallback_segments,
        "summary": "Standard-Schnitt ohne Video-Analyse",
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
        parts.append({"text": f"Clip {idx} (Länge {infos[idx]['duration']:.1f}s):"})
        parts.append({"file_data": {"mime_type": mime, "file_uri": uri}})

    prompt = f"""Du bist Video-Cutter für das Kinderbuch-Projekt 'K wie Kinderbuch' (Buch: {book['title']}).
Hinweis von Kevin: {user_note or 'keiner'}.

Analysiere ALLE Clips (Bild + gesprochener Ton!) und erstelle einen dynamischen, verkaufsstarken Reel-Schnitt (Gesamtziel 12–30 Sekunden).
Regeln:
- Schneide verwackelte Anfänge/Enden, lange Denkpausen, leere Stellen oder unbrauchbare Szenen konsequent weg.
- Behalte klare Buch-Einblicke, aufgeschlagene Seiten, Vorlese-Stellen, Kinderhände oder authentische Aussagen von Kevin/Jan.
- Falls mehrere Clips gesendet wurden, kombiniere die besten Szenen in sinnvoller Reihenfolge.
- Falls KEIN Clip für Kinderbuch-Werbung taugt (z. B. internes Gespräch, völlig unbrauchbar/schwarz), setze "approved": false.

Antworte exakt als JSON:
{{
  "approved": true,
  "reject_reason": "",
  "hook_text": "kurzer neugieriger Hook-Titel für die ersten 3 Sekunden (max 6 Wörter, fehlerfreies Deutsch)",
  "segments": [
    {{"clip_index": 0, "start_sec": 1.2, "end_sec": 7.5, "reason": "Buchcover wird gezeigt"}}
  ],
  "summary": "kurze Beschreibung, was in den gewählten Szenen zu sehen/hören ist"
}}"""
    parts.append({"text": prompt})

    for model in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        try:
            r = requests.post(
                url,
                json={"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"}},
                timeout=90,
            )
            if r.status_code == 200:
                raw = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
                parsed = json.loads(raw)
                if isinstance(parsed, list) and parsed:
                    parsed = parsed[0]
                if isinstance(parsed, dict):
                    segs = []
                    for s in parsed.get("segments", []):
                        ci = int(s.get("clip_index", 0))
                        if 0 <= ci < len(infos):
                            max_d = infos[ci]["duration"] or 60.0
                            st = max(0.0, min(float(s.get("start_sec", 0.0)), max_d - 0.8))
                            en = max(st + 0.8, min(float(s.get("end_sec", max_d)), max_d))
                            segs.append({"clip_index": ci, "start_sec": round(st, 2), "end_sec": round(en, 2), "reason": s.get("reason", "")})
                    if parsed.get("approved") is False:
                        return parsed
                    if segs:
                        parsed["segments"] = segs
                        print(f"[Gemini Video] Schnitt-Analyse OK ({len(segs)} Segmente via {model}).")
                        return parsed
            else:
                print(f"[Gemini Video] {model} HTTP {r.status_code}: {r.text[:220]}")
        except Exception as e:
            print(f"[Gemini Video] {model} Fehler: {e}")

    return fallback


def _render_hook_overlay_png(hook_text: str, out_png: str) -> str:
    W, H = 1080, 1920
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    f_hook = _load_font("display", 52, "Bold")
    lines = _wrap_text(d, hook_text, f_hook, W - 180)[:2]
    box_h = 88 + len(lines) * 66
    d.rounded_rectangle((72, 130, W - 72, 130 + box_h), radius=34, fill=MINT + (238,))
    d.rounded_rectangle((72, 130, W - 72, 130 + box_h), radius=34, outline=YELLOW + (255,), width=5)
    y = 166
    for ln in lines:
        tb = d.textbbox((0, 0), ln, font=f_hook)
        d.text(((W - (tb[2] - tb[0])) // 2, y), ln, font=f_hook, fill=WHITE + (255,))
        y += 66
    canvas.save(out_png, "PNG")
    return out_png


def _render_endcard_png(book: Dict[str, Any], out_png: str) -> str:
    W, H = 1080, 1920
    canvas = Image.new("RGBA", (W, H), CREAM + (255,))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, 0, W, 520), fill=MINT + (255,))
    d.ellipse((-160, 400, W + 160, 650), fill=CREAM + (255,))

    y = _draw_pill(canvas, W // 2, 150, f"K wie Kinderbuch · {book.get('price_eur', '11,99 €')} bei Amazon", fill=YELLOW, text_color=TEXT_DARK, font_size=30) + 34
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


def build_smart_reel_mp4(
    video_paths: List[str],
    plan: Dict[str, Any],
    book: Dict[str, Any],
    out_mp4: str,
    work_dir: str,
) -> Optional[str]:
    """
    Schneidet alle geplanten Segmente per FFmpeg, fuegt Hook-Overlay + 1.8s Endcard an
    und gibt das fertige 1080x1920 H.264 MP4 zurueck.
    """
    os.makedirs(os.path.dirname(out_mp4), exist_ok=True)
    os.makedirs(work_dir, exist_ok=True)
    infos = [probe_video_info(p) for p in video_paths]
    segments = plan.get("segments", [])
    if not segments:
        return None

    seg_files: List[str] = []
    for i, seg in enumerate(segments):
        ci = seg["clip_index"]
        src = video_paths[ci]
        st = seg["start_sec"]
        dur = max(0.8, seg["end_sec"] - st)
        seg_out = os.path.join(work_dir, f"seg_{i}.mp4")

        # Fuer Hochkant-Videos leicht fuellend, Querformat sauber mit Flyer-Mint-Rahmen
        w, h = infos[ci]["width"], infos[ci]["height"]
        if h >= w:
            vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p"
        else:
            vf = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#5DA89F,fps=30,format=yuv420p"

        if infos[ci]["has_audio"]:
            cmd = [
                "ffmpeg", "-y", "-ss", str(st), "-t", str(dur), "-i", src,
                "-vf", vf,
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                seg_out,
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-ss", str(st), "-t", str(dur), "-i", src,
                "-f", "lavfi", "-t", str(dur), "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", vf,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k", "-shortest",
                seg_out,
            ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and os.path.exists(seg_out):
            seg_files.append(seg_out)

    if not seg_files:
        return None

    # Endcard (1.8s) als letztes Segment erzeugen
    end_png = _render_endcard_png(book, os.path.join(work_dir, "endcard.png"))
    end_mp4 = os.path.join(work_dir, "seg_endcard.mp4")
    cmd_end = [
        "ffmpeg", "-y", "-loop", "1", "-t", "1.8", "-i", end_png,
        "-f", "lavfi", "-t", "1.8", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-vf", "fps=30,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        end_mp4,
    ]
    if subprocess.run(cmd_end, capture_output=True, text=True).returncode == 0:
        seg_files.append(end_mp4)

    # Concat-Liste schreiben & zusammenfuegen + Hook-Overlay fuer erste 3 Sekunden
    concat_txt = os.path.join(work_dir, "concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for sf in seg_files:
            f.write(f"file '{sf.replace(chr(92), '/')}'\n")

    merged_mp4 = os.path.join(work_dir, "merged.mp4")
    cmd_cat = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c", "copy", merged_mp4,
    ]
    if subprocess.run(cmd_cat, capture_output=True, text=True).returncode != 0:
        return None

    hook_png = _render_hook_overlay_png(plan.get("hook_text", "K wie Kinderbuch"), os.path.join(work_dir, "hook.png"))
    cmd_final = [
        "ffmpeg", "-y", "-i", merged_mp4, "-i", hook_png,
        "-filter_complex", "[0:v][1:v]overlay=0:0:enable='between(t,0,3.2)'[v]",
        "-map", "[v]", "-map", "0:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "copy", "-movflags", "+faststart",
        out_mp4,
    ]
    res_fin = subprocess.run(cmd_final, capture_output=True, text=True)
    if res_fin.returncode != 0 or not os.path.exists(out_mp4):
        return None
    return out_mp4
