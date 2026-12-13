# -*- coding: utf-8 -*-
"""
GitHub Actions Runner:
- `render`: Laedt 1 oder mehrere Telegram-Medien (oder Archiv-Asset), analysiert Video/Bild mit Gemini,
            schneidet Multi-Clip Reels intelligent bzw. rendert wechselnde Flyer-Layouts (IG + Pinterest),
            speichert Entwurf unter docs/media/<draft_id>/ & drafts/<draft_id>.json, sendet Vorschau in Telegram.
- `publish`: Veroeffentlicht einen genehmigten Entwurf auf Instagram und/oder Pinterest.
"""
import argparse
import glob
import html
import json
import os
import random
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from urllib.parse import urlencode
try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None  # type: ignore
import requests

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from src.auditor import audit_generated_post, audit_input_image
from src.content_gen import build_post_copy
from src.knowledge import get_abc_sample, get_book_or_series, get_verified_assets, load_brand_knowledge
from src.publishers import (
    fetch_instagram_recent_media,
    publish_facebook_carousel,
    publish_facebook_reel,
    publish_facebook_single,
    publish_facebook_story,
    publish_instagram_carousel,
    publish_instagram_reel,
    publish_instagram_single,
    publish_instagram_story,
    publish_pinterest_image_pin,
    resolve_pinterest_board_id,
)
from src.renderer import pick_story_layout, render_ig_carousel, render_ig_single, render_ig_story, render_pinterest_pin, render_reel_cover
from src.seasons import get_active_seasonal_event
from src.video_proc import (
    analyze_clips_with_gemini,
    build_photo_motion_reel_mp4,
    build_smart_reel_mp4,
    extract_preview_frame,
)

PAGES_BASE_URL = "https://kwiekinderbuch-svg.github.io/kwiekinderbuch-social-bot"


def _build_pinterest_create_url(pin_image_url: str, amazon_url: str, title: str = "", description: str = "") -> str:
    """Erzeugt Pinterests Create/Save-URL mit vorbelegtem Bild, Ziel-Link und Beschreibung."""
    clean_title = (title or "").strip()
    clean_desc = (description or "").strip()
    if clean_title and clean_desc and not clean_desc.lower().startswith(clean_title[:24].lower()):
        combined_desc = f"{clean_title} – {clean_desc}"
    else:
        combined_desc = clean_desc or clean_title
    if len(combined_desc) > 360:
        combined_desc = combined_desc[:357].rstrip() + "..."
    query = urlencode({
        "url": (amazon_url or "").strip(),
        "media": (pin_image_url or "").strip(),
        "description": combined_desc,
    })
    return f"https://www.pinterest.com/pin/create/button/?{query}"


def _format_pinterest_copy_block(book: Dict[str, Any], copy: Dict[str, Any]) -> str:
    """Formatiert Pinterest-Felder als 1-Tipp-Kopierbloecke (<code>) fuer Telegram."""
    board = html.escape(str(book.get("pinterest_board_name") or "K wie Kinderbuch"))
    title = html.escape(str(copy.get("pin_title") or "")[:140])
    desc = html.escape(str(copy.get("pin_description") or "")[:500])
    url = html.escape(str(book.get("amazon_url") or ""))
    return (
        f"📌 <b>Pinterest (Button unten oder per 1-Tipp kopieren):</b>\n"
        f"• <b>Pinnwand:</b> <code>{board}</code>\n"
        f"• <b>Titel:</b> <code>{title}</code>\n"
        f"• <b>Beschreibung:</b> <code>{desc}</code>\n"
        f"• <b>Link:</b> <code>{url}</code>"
    )


def _build_facebook_caption(ig_caption: str, book: Dict[str, Any]) -> str:
    """Passt die Instagram-Caption fuer Facebook an (direkt klickbarer Amazon-Link vor den Hashtags)."""
    cap = (ig_caption or "").strip()
    fb_link = (book.get("short_url") or book.get("amazon_url") or "https://www.amazon.de/stores/author/B0HB59SM6R").strip()
    if fb_link and fb_link in cap:
        return cap

    cap_clean = re.sub(
        r"(?:über\s+den\s+)?Link(?:\s+zum\s+Buch)?(?:\s+direkt)?\s+in\s+(?:unserer|der)\s+Bio(?:\s*🔗)?",
        "direkt über den Amazon-Link im Beitrag",
        cap,
        flags=re.IGNORECASE,
    )
    cap_clean = re.sub(r"in\s+unserer\s+Bio(?:\s*🔗)?", "über den Link hier im Beitrag", cap_clean, flags=re.IGNORECASE)

    # Anhaengenden Hashtag-Block sauber abtrennen, damit der Link direkt davor steht
    m = re.search(r"(\n+#\S+(?:\s+#\S+)*)\s*$", cap_clean)
    link_line = f"📖 Direkt zum Buch auf Amazon:\n{fb_link}"
    if m:
        body = cap_clean[: m.start()].rstrip()
        tags = m.group(1).strip()
        return f"{body}\n\n{link_line}\n\n{tags}"
    return f"{cap_clean}\n\n{link_line}" if cap_clean else link_line


def _tg_call(token: str, method: str, data: Dict[str, Any] = None, files: Any = None) -> Dict[str, Any]:
    url = f"https://api.telegram.org/bot{token}/{method}"
    r = requests.post(url, data=data, files=files, timeout=60)
    return r.json()


def _download_telegram_file(token: str, file_id: str, dst_dir: str, idx: int = 0) -> str:
    info = requests.get(f"https://api.telegram.org/bot{token}/getFile", params={"file_id": file_id}, timeout=20).json()
    if not info.get("ok"):
        raise RuntimeError(f"Telegram getFile Fehler: {info}")
    rel_path = info["result"]["file_path"]
    ext = os.path.splitext(rel_path)[1] or ".bin"
    os.makedirs(dst_dir, exist_ok=True)
    local_path = os.path.join(dst_dir, f"input_{idx}{ext}")
    dl_url = f"https://api.telegram.org/file/bot{token}/{rel_path}"
    with requests.get(dl_url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        with open(local_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=65536):
                f.write(chunk)
    return local_path


FORMAT_LABELS = {
    "carousel": "Mehrere Bilder zum Wischen (Karussell)",
    "single": "Einzelnes Beitrags-Bild",
    "reel": "Geschnittenes Video-Reel",
}
BOOK_LABELS = {
    "tiere": "Band 1: Tiere (11,99 €)",
    "berufe": "Band 2: Berufe (11,99 €)",
    "fahrzeuge": "Band 3: Fahrzeuge (11,99 €)",
    "both": "Alle Bücher (Tiere, Berufe & Fahrzeuge)",
    "custom": "Neues Wunsch-Thema",
}
FOCUS_LABELS = {
    "book_launch": "Neue Buchvorstellung",
    "wip": "Work in Progress (Buch-Entstehung)",
    "story_kevin": "Einzelvorstellung: Kevin",
    "story_jan": "Einzelvorstellung: Jan",
    "peek": "Blick ins Buch & Rätselfrage",
    "grammar": "3-Satz-Prinzip & Grammatik",
    "story": "Über Kevin & Jan (Geschichte)",
    "buy": "Geschenk-Idee & Kaufen",
}
STATUS_LABELS = {
    "published": "Veröffentlicht",
    "scheduled": "Eingeplant (19:45 Uhr)",
    "pending_approval": "Wartet auf deine Freigabe",
}
STORY_MODE_LABELS = {
    "erklären": "Erklären (3-Satz-Prinzip)",
    "vorstellen": "Über die Autoren (Kevin & Jan)",
    "einblick": "Blick ins Buch",
    "mitmachen": "Mitmach-Rätsel",
    "anwerben": "Geschenk- & Kauftipp",
}
STORY_LAYOUT_LABELS = {
    "story_lifestyle": "Lifestyle-Buchszene (Studio)",
    "story_3satz_example": "3-Satz-Prinzip (konkretes Buch-Beispiel)",
    "story_3satz_infographic": "3-Satz-Prinzip (Regel-Infografik)",
    "story_night_read": "Abend-Vorlesestimmung (Dunkel)",
    "story_bento": "Bento-Collage (4 Kacheln)",
    "story_typo_poster": "Typo-Poster (Großer Buchstabe)",
    "story_dialog_bubble": "Vorlese-Dialog (Sprechblasen)",
    "story_steckbrief": "Fakten-Steckbrief (Checkliste)",
    "story_quiz_full": "Mitmach-Rätsel (ohne Box)",
    "story_quote_note": "Notiz-Zettel (Editorial)",
    "clean_photo": "Vollbild-Foto (Pur)",
    "warm_sun": "Sonnengelb-Design",
    "spread_open": "Aufgeschlagene Buchseite",
    "arc": "Bogen-Design",
    "polaroid": "Polaroid-Look",
    "mint": "Mint-Karte",
    "clean": "Klassisches Design",
}


def _pick_archive_asset(tmp_dir: str, book_key: str = "", focus: str = "") -> str:
    archive_dir = os.path.join(REPO_ROOT, "archive_pool")
    if not os.path.exists(archive_dir):
        raise RuntimeError("Kein Archiv-Pool vorhanden. Bitte sende direkt ein Foto oder Video an den Bot.")
    all_candidates = [
        os.path.join(archive_dir, f)
        for f in os.listdir(archive_dir)
        if f.lower().endswith((".jpg", ".jpeg", ".png", ".mp4", ".mov"))
    ]
    if not all_candidates:
        raise RuntimeError("Archiv-Pool ist leer. Bitte sende direkt ein Foto oder Video an den Bot.")

    matched: List[str] = []
    if focus == "story_kevin":
        matched = [p for p in all_candidates if "kevin_einzel" in os.path.basename(p).lower()]
    elif focus == "story_jan":
        matched = [p for p in all_candidates if "jan_einzel" in os.path.basename(p).lower()]
    elif focus == "wip":
        matched = [p for p in all_candidates if os.path.basename(p).lower().startswith("wip_")]
    else:
        bk = (book_key or "").lower()
        non_special = [
            p for p in all_candidates
            if not any(x in os.path.basename(p).lower() for x in ("kevin_einzel", "jan_einzel", "wip_"))
        ]
        if bk in ("tiere", "berufe", "fahrzeuge"):
            matched = [p for p in (non_special or all_candidates) if bk in os.path.basename(p).lower()]
        if not matched:
            matched = non_special or all_candidates

    chosen = random.choice(matched or all_candidates)
    os.makedirs(tmp_dir, exist_ok=True)
    dst = os.path.join(tmp_dir, os.path.basename(chosen))
    shutil.copy2(chosen, dst)
    return dst


def _recent_layouts(drafts_dir: str, limit: int = 4) -> List[str]:
    files = sorted(glob.glob(os.path.join(drafts_dir, "*.json")), key=os.path.getmtime)
    used: List[str] = []
    for fp in files:
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
            if data.get("type") == "daily_story":
                continue
            lay = data.get("layout")
            if lay:
                used.append(lay)
        except Exception:
            pass
    return used[-limit:]


def cmd_render(args: argparse.Namespace) -> None:
    tg_token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    chat_id = args.chat_id
    draft_id = args.draft_id

    work_dir = os.path.join(REPO_ROOT, "tmp", draft_id)
    media_out_dir = os.path.join(REPO_ROOT, "docs", "media", draft_id)
    drafts_dir = os.path.join(REPO_ROOT, "drafts")
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(media_out_dir, exist_ok=True)
    os.makedirs(drafts_dir, exist_ok=True)

    # 1. Input-Dateien (1 oder mehrere) laden
    file_ids: List[str] = []
    if args.file_ids_json:
        try:
            parsed_ids = json.loads(args.file_ids_json)
            if isinstance(parsed_ids, list):
                file_ids = [str(x) for x in parsed_ids if x]
        except Exception:
            pass
    if not file_ids and args.file_id:
        file_ids = [args.file_id]

    src_paths: List[str] = []
    for idx, fid in enumerate(file_ids):
        if fid == "ARCHIVE":
            src_paths.append(_pick_archive_asset(work_dir, book_key=args.book_key, focus=args.focus))
        else:
            src_paths.append(_download_telegram_file(tg_token, fid, work_dir, idx=idx))

    if not src_paths:
        raise RuntimeError("Keine Eingangsdateien gefunden.")

    video_exts = (".mp4", ".mov", ".m4v")
    video_paths = [p for p in src_paths if p.lower().endswith(video_exts)]
    photo_paths = [p for p in src_paths if not p.lower().endswith(video_exts)]

    # Fuer Videos Preview-Frames ziehen, fuer Fotos auditieren
    for idx, vp in enumerate(video_paths):
        fr = extract_preview_frame(vp, os.path.join(work_dir, f"frame_{idx}.jpg"))
        if fr:
            photo_paths.append(fr)

    if not photo_paths:
        _tg_call(tg_token, "sendMessage", {"chat_id": chat_id, "text": "❌ Konnte kein verwertbares Bild/Video-Frame lesen."})
        sys.exit(1)

    primary_photo = photo_paths[0]
    ok_in, msg_in = audit_input_image(primary_photo, use_vision=(len(video_paths) == 0))
    if not ok_in:
        _tg_call(
            tg_token,
            "sendMessage",
            {"chat_id": chat_id, "text": f"⚠️ Qualitäts-Check abgelehnt:\n{msg_in}\n\nBitte sende ein anderes Foto/Video."},
        )
        sys.exit(0)

    custom_book = getattr(args, "custom_book", "") or ""
    book = get_book_or_series(args.book_key, custom_topic=custom_book)
    exclude_layouts = _recent_layouts(drafts_dir, limit=3)

    ig_files: List[str] = []
    ig_urls: List[str] = []
    pin_file: str = ""
    pin_url: str = ""
    reel_cover_url: str = ""
    chosen_layout = "reel_smart"
    cut_summary = ""

    with_music = getattr(args, "music", "on") != "off"
    cut_plan: Dict[str, Any] = {}

    # 2. Wenn Reel gewuenscht: Video Smart-Cut (mit Untertiteln + Musik) ODER animiertes Foto-Reel!
    if args.format == "reel" and video_paths:
        cut_plan = analyze_clips_with_gemini(
            video_paths, book, args.user_note or "", focus=args.focus, book_key=args.book_key
        )
        if cut_plan.get("approved") is False:
            reason = cut_plan.get("reject_reason") or "Clip passt inhaltlich nicht zur Kinderbuch-Werbung."
            _tg_call(tg_token, "sendMessage", {"chat_id": chat_id, "text": f"⚠️ Video-Prüfung abgelehnt:\n{reason}"})
            sys.exit(0)

        cut_summary = cut_plan.get("summary", "")
        mp4_path = os.path.join(media_out_dir, "reel.mp4")
        built = build_smart_reel_mp4(
            video_paths=video_paths,
            plan=cut_plan,
            book=book,
            out_mp4=mp4_path,
            work_dir=os.path.join(work_dir, "reel_cuts"),
            focus=args.focus,
            with_music=with_music,
            book_key=args.book_key,
        )
        if not built:
            _tg_call(tg_token, "sendMessage", {"chat_id": chat_id, "text": "❌ Video-Schnitt fehlgeschlagen."})
            sys.exit(1)

        clean_frames: List[str] = []
        for s_idx, seg in enumerate((cut_plan.get("segments") or [])[:3]):
            ci = int(seg.get("clip_index", 0))
            if 0 <= ci < len(video_paths):
                mid_t = (float(seg.get("start_sec", 0.0)) + float(seg.get("end_sec", 2.0))) / 2.0
                mm, ss = divmod(mid_t, 60.0)
                ts_str = f"00:{int(mm):02d}:{ss:05.2f}"
                cf = extract_preview_frame(video_paths[ci], os.path.join(work_dir, f"clean_seg_{s_idx}.jpg"), timestamp=ts_str)
                if cf:
                    clean_frames.append(cf)
        best_frame = clean_frames[0] if clean_frames else (extract_preview_frame(mp4_path, os.path.join(work_dir, "reel_best.jpg"), timestamp="00:00:02") or primary_photo)
        vis_letters = [str(x).strip().upper() for x in (cut_plan.get("visible_letters") or []) if str(x).strip()]
        letter_hint = vis_letters[0] if (vis_letters and len(vis_letters[0]) == 1 and "A" <= vis_letters[0] <= "Z") else None
        copy = build_post_copy(
            book_key=args.book_key,
            focus=args.focus,
            user_note=f"{args.user_note or ''} | Video-Inhalt: {cut_summary}".strip(" |"),
            image_path=best_frame,
            letter_hint=letter_hint,
            custom_topic=custom_book,
            extra_images=clean_frames[1:],
        )
        ig_files = [mp4_path]
        ig_urls = [f"{PAGES_BASE_URL}/media/{draft_id}/reel.mp4"]
        _, chosen_layout = render_reel_cover(
            photo_path=best_frame,
            out_path=os.path.join(media_out_dir, "reel_cover.jpg"),
            book=book,
            badge=copy["badge"],
            headline=cut_plan.get("hook_text") or copy["headline"],
            subline=copy["subline"],
            focus=args.focus,
            abc_sample=copy.get("abc_sample"),
            exclude_layouts=exclude_layouts,
        )
        reel_cover_url = f"{PAGES_BASE_URL}/media/{draft_id}/reel_cover.jpg"
        pin_file = render_pinterest_pin(
            photo_path=best_frame,
            out_path=os.path.join(media_out_dir, "pinterest_pin.jpg"),
            book=book,
            headline=cut_plan.get("hook_text") or copy["headline"],
            bullet_points=copy["pin_bullets"],
        )
        pin_url = f"{PAGES_BASE_URL}/media/{draft_id}/pinterest_pin.jpg"
        story_file = render_ig_story(
            photo_path=best_frame,
            out_path=os.path.join(media_out_dir, "ig_story.jpg"),
            book=book,
            headline=cut_plan.get("hook_text") or copy["headline"],
            badge=(copy["badge"] if args.focus == "book_launch" else "Neues Reel · Jetzt ansehen"),
            subtext=copy.get("subline", ""),
            focus=args.focus,
            abc_sample=copy.get("abc_sample"),
        )
        story_url = f"{PAGES_BASE_URL}/media/{draft_id}/ig_story.jpg"
    elif args.format == "reel":
        # Animiertes Reel aus Fotos / Archiv-Bildern (+ Musik + Themen-Design!)
        chosen_layout = f"reel_photo_{args.focus}"
        copy = build_post_copy(
            book_key=args.book_key,
            focus=args.focus,
            user_note=args.user_note or "",
            image_path=primary_photo,
            custom_topic=custom_book,
            extra_images=photo_paths[1:],
        )
        mp4_path = os.path.join(media_out_dir, "reel.mp4")
        built = build_photo_motion_reel_mp4(
            photo_paths=photo_paths,
            book=book,
            copy=copy,
            focus=args.focus,
            out_mp4=mp4_path,
            work_dir=os.path.join(work_dir, "photo_reel"),
            with_music=with_music,
        )
        if not built:
            _tg_call(tg_token, "sendMessage", {"chat_id": chat_id, "text": "❌ Foto-Reel-Erstellung fehlgeschlagen."})
            sys.exit(1)

        cut_summary = f"Animiertes Themen-Reel ({'mit Musik' if with_music else 'ohne Musik'})"
        ig_files = [mp4_path]
        ig_urls = [f"{PAGES_BASE_URL}/media/{draft_id}/reel.mp4"]
        _, chosen_layout = render_reel_cover(
            photo_path=primary_photo,
            out_path=os.path.join(media_out_dir, "reel_cover.jpg"),
            book=book,
            badge=copy["badge"],
            headline=copy["headline"],
            subline=copy["subline"],
            focus=args.focus,
            abc_sample=copy.get("abc_sample"),
            exclude_layouts=exclude_layouts,
        )
        reel_cover_url = f"{PAGES_BASE_URL}/media/{draft_id}/reel_cover.jpg"
        pin_file = render_pinterest_pin(
            photo_path=primary_photo,
            out_path=os.path.join(media_out_dir, "pinterest_pin.jpg"),
            book=book,
            headline=copy["headline"],
            bullet_points=copy["pin_bullets"],
        )
        pin_url = f"{PAGES_BASE_URL}/media/{draft_id}/pinterest_pin.jpg"
        story_file = render_ig_story(
            photo_path=primary_photo,
            out_path=os.path.join(media_out_dir, "ig_story.jpg"),
            book=book,
            headline=copy["headline"],
            badge=(copy["badge"] if args.focus == "book_launch" else "Neues Reel · Jetzt ansehen"),
            subtext=copy.get("subline", ""),
            focus=args.focus,
            abc_sample=copy.get("abc_sample"),
        )
        story_url = f"{PAGES_BASE_URL}/media/{draft_id}/ig_story.jpg"
    else:
        copy = build_post_copy(
            book_key=args.book_key,
            focus=args.focus,
            user_note=args.user_note or "",
            image_path=primary_photo,
            custom_topic=custom_book,
            extra_images=photo_paths[1:],
        )
        pillars = get_verified_assets()

        if args.format == "single":
            cta_pill = "Link zum Buch direkt in unserer Bio"
            single_path, chosen_layout = render_ig_single(
                photo_path=primary_photo,
                out_path=os.path.join(media_out_dir, "ig_single.jpg"),
                badge=copy["badge"],
                headline=copy["headline"],
                subline=copy["subline"],
                cta_pill=cta_pill,
                book=book,
                exclude_layouts=exclude_layouts,
                focus=args.focus,
                abc_sample=copy["abc_sample"],
            )
            ig_files = [single_path]
            ig_urls = [f"{PAGES_BASE_URL}/media/{draft_id}/ig_single.jpg"]
        else:
            ig_files, chosen_layout = render_ig_carousel(
                photo_path=primary_photo,
                out_dir=media_out_dir,
                prefix="ig",
                book=book,
                badge=copy["badge"],
                headline=copy["headline"],
                subline=copy["subline"],
                pillars=pillars,
                abc_sample=copy["abc_sample"],
                focus=args.focus,
                exclude_layouts=exclude_layouts,
                extra_photos=photo_paths,
            )
            ig_urls = [f"{PAGES_BASE_URL}/media/{draft_id}/{os.path.basename(p)}" for p in ig_files]

        pin_file = render_pinterest_pin(
            photo_path=primary_photo,
            out_path=os.path.join(media_out_dir, "pinterest_pin.jpg"),
            book=book,
            headline=copy["headline"],
            bullet_points=copy["pin_bullets"],
        )
        pin_url = f"{PAGES_BASE_URL}/media/{draft_id}/pinterest_pin.jpg"
        story_file = render_ig_story(
            photo_path=primary_photo,
            out_path=os.path.join(media_out_dir, "ig_story.jpg"),
            book=book,
            headline=copy["headline"],
            badge=(copy["badge"] if args.focus == "book_launch" else "Neuer Beitrag · K wie Kinderbuch"),
            subtext=copy.get("subline", ""),
            focus=args.focus,
            abc_sample=copy.get("abc_sample"),
        )
        story_url = f"{PAGES_BASE_URL}/media/{draft_id}/ig_story.jpg"

    # 3. Stufe 2 Audit (Fakten & Masse)
    ok_out, issues = audit_generated_post(copy, book, ig_files, pin_file, story_file=story_file)
    if not ok_out:
        _tg_call(
            tg_token,
            "sendMessage",
            {"chat_id": chat_id, "text": "⚠️ Beitrags-Audit fehlgeschlagen:\n- " + "\n- ".join(issues)},
        )
        sys.exit(1)

    # 4. Draft-Metadaten speichern
    draft_meta = {
        "draft_id": draft_id,
        "chat_id": chat_id,
        "format": "reel" if args.format == "reel" else ("single" if args.format == "single" else "carousel"),
        "layout": chosen_layout,
        "book_key": args.book_key,
        "custom_book": custom_book,
        "focus": args.focus,
        "music": getattr(args, "music", "on"),
        "file_ids": file_ids,
        "file_id": file_ids[0],
        "user_note": args.user_note or "",
        "cut_summary": cut_summary,
        "book": book,
        "copy": copy,
        "ig_urls": ig_urls,
        "reel_cover_url": reel_cover_url,
        "pin_url": pin_url,
        "story_url": story_url,
        "status": "pending_approval",
    }
    with open(os.path.join(drafts_dir, f"{draft_id}.json"), "w", encoding="utf-8") as f:
        json.dump(draft_meta, f, ensure_ascii=False, indent=2)

    # 5. Vorschau in Telegram senden
    if ig_files[0].endswith(".mp4"):
        reel_cap = (
            f"🎬 Smart-Cut Reel Vorschau ({len(video_paths)} Clip(s)"
            f"{', mit Untertiteln' if cut_plan.get('has_speech') else ''}"
            f"{', mit Musik' if with_music else ', ohne Musik'})"
            if video_paths
            else f"🎬 Animiertes Reel Vorschau ({'mit Musik' if with_music else 'ohne Musik'})"
        )
        with open(ig_files[0], "rb") as vf:
            _tg_call(tg_token, "sendVideo", data={"chat_id": chat_id, "caption": reel_cap}, files={"video": vf})
        with open(pin_file, "rb") as pf:
            _tg_call(tg_token, "sendPhoto", data={"chat_id": chat_id, "caption": "📌 Pinterest 2:3 Pin Vorschau"}, files={"photo": pf})
    else:
        media_group = []
        opened = []
        try:
            for idx, fp in enumerate(ig_files):
                fh = open(fp, "rb")
                opened.append(fh)
                attach_name = f"ig{idx}"
                item = {"type": "photo", "media": f"attach://{attach_name}"}
                if idx == 0:
                    item["caption"] = f"📷 Instagram Vorschau ({len(ig_files)} Slide{'s' if len(ig_files) > 1 else ''} · Layout: {chosen_layout})"
                media_group.append((attach_name, fh, item))
            pfh = open(pin_file, "rb")
            opened.append(pfh)
            media_group.append(("pin0", pfh, {"type": "photo", "media": "attach://pin0"}))
            if os.path.exists(os.path.join(media_out_dir, "ig_story.jpg")):
                sfh = open(os.path.join(media_out_dir, "ig_story.jpg"), "rb")
                opened.append(sfh)
                media_group.append(("st0", sfh, {"type": "photo", "media": "attach://st0"}))

            files_payload = {name: fh for name, fh, _ in media_group}
            media_json = json.dumps([item for _, _, item in media_group])
            _tg_call(tg_token, "sendMediaGroup", data={"chat_id": chat_id, "media": media_json}, files=files_payload)
        finally:
            for fh in opened:
                fh.close()

    cut_line = f"✂️ <b>Video-Schnitt:</b> {html.escape(cut_summary)}\n" if cut_summary else ""
    ig_caption_safe = html.escape((copy.get("ig_caption") or "")[:1600])
    pinterest_create_url = _build_pinterest_create_url(
        pin_url,
        book.get("amazon_url", ""),
        copy.get("pin_title", ""),
        copy.get("pin_description", ""),
    )
    has_pin_api = bool(os.environ.get("PINTEREST_ACCESS_TOKEN", "").strip())
    has_fb = bool(os.environ.get("META_FB_PAGE_ID", "").strip() or os.environ.get("META_FB_PAGE_TOKEN", "").strip())
    summary_text = (
        f"✨ <b>Dein Entwurf ist fertig – schau mal drüber!</b>\n\n"
        f"📚 <b>Buch:</b> {html.escape(book['title'])} ({html.escape(book['price_eur'])})\n"
        f"{cut_line}\n"
        f"📝 <b>Text für Instagram:</b>\n{ig_caption_safe}\n\n"
        f"{_format_pinterest_copy_block(book, copy)}\n\n"
        f"👇 <b>Was möchtest du jetzt tun?</b>"
    )
    if has_pin_api:
        action_rows = [
            [{"text": "📅 Für heute Abend (19:45 Uhr) einplanen", "callback_data": f"pub_slot:{draft_id}"}],
        ]
        if has_fb:
            action_rows.append([{"text": "🚀 Jetzt auf IG + Facebook + Pinterest", "callback_data": f"pub_now:{draft_id}:all"}])
            action_rows.append([{"text": "📲 Jetzt sofort (Instagram + Facebook)", "callback_data": f"pub_now:{draft_id}:ig_fb"}])
            action_rows.append([
                {"text": "📷 Nur Instagram", "callback_data": f"pub_now:{draft_id}:ig"},
                {"text": "📘 Nur Facebook", "callback_data": f"pub_now:{draft_id}:fb"},
            ])
            action_rows.append([{"text": "📌 Nur Pinterest (API)", "callback_data": f"pub_now:{draft_id}:pin"}])
        else:
            action_rows.append([{"text": "🚀 Jetzt sofort posten (IG + Pinterest)", "callback_data": f"pub_now:{draft_id}:both"}])
            action_rows.append([
                {"text": "📷 Nur sofort auf Instagram", "callback_data": f"pub_now:{draft_id}:ig"},
                {"text": "📌 Nur Pinterest (API)", "callback_data": f"pub_now:{draft_id}:pin"},
            ])
        if args.format == "reel":
            action_rows.append([{"text": "🧪 Als Test-Reel posten (erst nur Nicht-Follower)", "callback_data": f"pub_now:{draft_id}:ig_trial"}])
        action_rows.append([{"text": "📌 Pinterest-Pin öffnen (vorausgefüllt)", "url": pinterest_create_url}])
    else:
        if has_fb:
            if args.format == "reel":
                action_rows = [
                    [{"text": "📅 IG + FB für heute Abend (19:45 Uhr) einplanen", "callback_data": f"pub_slot:{draft_id}"}],
                    [{"text": "🎬 Jetzt auf Instagram + Facebook posten", "callback_data": f"pub_now:{draft_id}:ig_fb"}],
                    [
                        {"text": "📷 Nur IG-Reel", "callback_data": f"pub_now:{draft_id}:ig"},
                        {"text": "📘 Nur FB-Reel", "callback_data": f"pub_now:{draft_id}:fb"},
                    ],
                    [{"text": "🧪 Als IG Test-Reel posten (erst nur Nicht-Follower)", "callback_data": f"pub_now:{draft_id}:ig_trial"}],
                    [{"text": "📌 Pinterest-Pin öffnen (vorausgefüllt)", "url": pinterest_create_url}],
                ]
            else:
                action_rows = [
                    [{"text": "📅 IG + FB für heute Abend (19:45 Uhr) einplanen", "callback_data": f"pub_slot:{draft_id}"}],
                    [{"text": "🚀 Jetzt sofort auf Instagram + Facebook", "callback_data": f"pub_now:{draft_id}:ig_fb"}],
                    [
                        {"text": "📷 Nur Instagram", "callback_data": f"pub_now:{draft_id}:ig"},
                        {"text": "📘 Nur Facebook", "callback_data": f"pub_now:{draft_id}:fb"},
                    ],
                    [{"text": "📌 Pinterest-Pin öffnen (vorausgefüllt)", "url": pinterest_create_url}],
                ]
        elif args.format == "reel":
            action_rows = [
                [{"text": "📅 Reel für heute Abend (19:45 Uhr) einplanen", "callback_data": f"pub_slot:{draft_id}"}],
                [{"text": "📷 Als normales Reel posten", "callback_data": f"pub_now:{draft_id}:ig"}],
                [{"text": "🧪 Als Test-Reel posten (erst nur Nicht-Follower)", "callback_data": f"pub_now:{draft_id}:ig_trial"}],
                [{"text": "📌 Pinterest-Pin öffnen (vorausgefüllt)", "url": pinterest_create_url}],
            ]
        else:
            action_rows = [
                [{"text": "📅 Instagram für heute Abend (19:45 Uhr) einplanen", "callback_data": f"pub_slot:{draft_id}"}],
                [{"text": "📷 Jetzt sofort auf Instagram posten", "callback_data": f"pub_now:{draft_id}:ig"}],
                [{"text": "📌 Pinterest-Pin öffnen (vorausgefüllt)", "url": pinterest_create_url}],
            ]
    keyboard = {
        "inline_keyboard": action_rows + [
            [
                {"text": "🔄 Anderes Design testen", "callback_data": f"regen:{draft_id}"},
                {"text": "❌ Verwerfen", "callback_data": f"reject:{draft_id}"},
            ],
        ]
    }
    resp = _tg_call(
        tg_token,
        "sendMessage",
        {
            "chat_id": chat_id,
            "text": summary_text,
            "parse_mode": "HTML",
            "reply_markup": json.dumps(keyboard),
        },
    )
    if not resp.get("ok"):
        raise RuntimeError(f"Telegram Vorschau-Sendung fehlgeschlagen: {resp}")


def cmd_publish(args: argparse.Namespace) -> None:
    tg_token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    draft_path = os.path.join(REPO_ROOT, "drafts", f"{args.draft_id}.json")
    if not os.path.exists(draft_path):
        raise FileNotFoundError(f"Draft nicht gefunden: {draft_path}")

    with open(draft_path, "r", encoding="utf-8") as f:
        draft = json.load(f)

    chat_id = draft["chat_id"]
    book = draft["book"]
    copy = draft["copy"]
    platforms = args.platforms
    results: List[str] = []

    is_trial = (platforms == "ig_trial")
    do_ig = platforms in ("both", "all", "ig_fb", "ig", "ig_trial")
    do_fb = platforms in ("all", "ig_fb", "fb")
    do_pin = platforms in ("both", "all", "pin")

    if do_ig:
        ig_token = os.environ["META_ACCESS_TOKEN"].strip()
        ig_user_id = os.environ["META_IG_USER_ID"].strip()
        if draft["format"] == "reel":
            res = publish_instagram_reel(
                ig_user_id, ig_token, draft["ig_urls"][0], copy["ig_caption"],
                cover_url=draft.get("reel_cover_url") or None,
                trial_strategy="SS_PERFORMANCE" if is_trial else None,
            )
        elif len(draft["ig_urls"]) == 1:
            res = publish_instagram_single(ig_user_id, ig_token, draft["ig_urls"][0], copy["ig_caption"])
        else:
            res = publish_instagram_carousel(ig_user_id, ig_token, draft["ig_urls"], copy["ig_caption"])

        if is_trial and draft["format"] == "reel":
            results.append(
                f"🧪 Instagram Test-Reel veröffentlicht (erst nur Nicht-Follower · Auto-Freigabe bei guter Performance | "
                f"Media-ID: <code>{html.escape(str(res.get('id', '')))}</code>)"
            )
            if draft.get("story_url"):
                results.append("ℹ️ Begleit-Story übersprungen (damit das Test-Reel erst nur Nicht-Follower sehen).")
        else:
            results.append(f"✅ Instagram veröffentlicht (Media-ID: <code>{html.escape(str(res.get('id', '')))}</code>)")
            if draft.get("story_url"):
                try:
                    res_st = publish_instagram_story(ig_user_id, ig_token, image_url=draft["story_url"])
                    results.append(f"✅ Instagram Story mitveröffentlicht (Story-ID: <code>{html.escape(str(res_st.get('id', '')))}</code>)")
                except Exception as e:
                    results.append(f"⚠️ Begleit-Story fehlgeschlagen: {html.escape(str(e))}")

    if do_fb:
        fb_page_id = os.environ.get("META_FB_PAGE_ID", "").strip()
        fb_token = (os.environ.get("META_FB_PAGE_TOKEN") or os.environ.get("META_ACCESS_TOKEN") or "").strip()
        fb_caption = _build_facebook_caption(copy.get("ig_caption", ""), book)
        try:
            if not fb_token:
                raise RuntimeError("META_FB_PAGE_TOKEN / META_ACCESS_TOKEN fehlt.")
            if draft["format"] == "reel":
                local_reel = os.path.join(REPO_ROOT, "docs", "media", args.draft_id, "reel.mp4")
                res_fb = publish_facebook_reel(
                    fb_page_id, fb_token, draft["ig_urls"][0], fb_caption,
                    local_video_path=local_reel if os.path.exists(local_reel) else None,
                )
            elif len(draft["ig_urls"]) == 1:
                res_fb = publish_facebook_single(fb_page_id, fb_token, draft["ig_urls"][0], fb_caption)
            else:
                res_fb = publish_facebook_carousel(fb_page_id, fb_token, draft["ig_urls"], fb_caption)
            results.append(f"✅ Facebook-Seite veröffentlicht inkl. Amazon-Link (Post-ID: <code>{html.escape(str(res_fb.get('id', '')))}</code>)")

            if draft.get("story_url"):
                try:
                    res_fb_st = publish_facebook_story(fb_page_id, fb_token, image_url=draft["story_url"])
                    results.append(f"✅ Facebook Story mitveröffentlicht (Story-ID: <code>{html.escape(str(res_fb_st.get('id', '')))}</code>)")
                except Exception as e:
                    results.append(f"⚠️ Facebook Story fehlgeschlagen: {html.escape(str(e))}")
        except Exception as e:
            if platforms == "fb":
                raise
            results.append(f"⚠️ Facebook-Veröffentlichung fehlgeschlagen: {html.escape(str(e))}")

    pin_token = os.environ.get("PINTEREST_ACCESS_TOKEN", "").strip()
    if do_pin:
        if not pin_token:
            results.append("ℹ️ Pinterest-API ist nicht freigeschaltet – nutze einfach den vorausgefüllten Pinterest-Button unten.")
        else:
            board_id = resolve_pinterest_board_id(pin_token, book["pinterest_board_name"])
            res_pin = publish_pinterest_image_pin(
                access_token=pin_token,
                board_id=board_id,
                title=copy["pin_title"],
                description=copy["pin_description"],
                link=book["amazon_url"],
                image_url=draft["pin_url"],
            )
            results.append(f"✅ Pinterest Pin veröffentlicht (Pin-ID: <code>{html.escape(str(res_pin.get('id', '')))}</code>)")

    draft["status"] = "published"
    with open(draft_path, "w", encoding="utf-8") as f:
        json.dump(draft, f, ensure_ascii=False, indent=2)

    msg_payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": "\n".join(results),
        "parse_mode": "HTML",
    }
    if not pin_token and draft.get("pin_url"):
        pinterest_create_url = _build_pinterest_create_url(
            draft["pin_url"],
            book.get("amazon_url", ""),
            copy.get("pin_title", ""),
            copy.get("pin_description", ""),
        )
        msg_payload["text"] = "\n".join(results) + "\n\n" + _format_pinterest_copy_block(book, copy)
        msg_payload["reply_markup"] = json.dumps({
            "inline_keyboard": [[{"text": "📌 Pinterest-Pin öffnen (vorausgefüllt)", "url": pinterest_create_url}]]
        })

    _tg_call(
        tg_token,
        "sendMessage",
        msg_payload,
    )


def _detect_book_from_caption(caption: str) -> str:
    low = (caption or "").lower()
    if any(w in low for w in ("fahrzeug", "bagger", "traktor", "polizeiauto", "flugzeug", "dampflok", "rennwagen")):
        return "fahrzeuge"
    if any(w in low for w in ("beruf", "notarzt", "hebamme", "erzieher", "feuerwehr", "apotheker")):
        return "berufe"
    if any(w in low for w in ("tier", "affe", "bär", "löwe", "qualle", "xenopus", "zebra", "otter")):
        return "tiere"
    return random.choice(["tiere", "berufe", "fahrzeuge", "both"])


def _now_berlin_str() -> str:
    try:
        tz = ZoneInfo("Europe/Berlin") if ZoneInfo else timezone(timedelta(hours=1))
    except Exception:
        tz = timezone(timedelta(hours=1))
    return datetime.now(tz).strftime("%d.%m.%Y · %H:%M Uhr")


def _pick_fresh_story_abc(
    book_key: str,
    used_letters: List[str],
    prefer_task: bool = False,
) -> Dict[str, Any]:
    """Waehlt ein ABC-Motiv aus den verifizierten Buechern und sperrt kuerzlich genutzte Buchstaben (14 Eintraege)."""
    kb = load_brand_knowledge()
    books_content = kb.get("books_content", {})
    real_key = book_key if book_key in books_content else random.choice(list(books_content.keys()) or ["tiere"])
    abc_map = books_content.get(real_key, {})
    if not abc_map:
        return get_abc_sample(book_key)

    recent_locked = {x.upper() for x in (used_letters or [])[-14:]}
    avail = [l for l in sorted(abc_map.keys()) if f"{real_key}:{l}".upper() not in recent_locked]
    if not avail:
        avail = sorted(abc_map.keys())
    if prefer_task:
        with_task = [l for l in avail if len(abc_map[l]) > 1 and "Aufgabe:" in abc_map[l][1]]
        if with_task:
            avail = with_task
    chosen_letter = random.choice(avail)
    sample = get_abc_sample(real_key, letter=chosen_letter)
    sample["is_page_matched"] = True
    return sample


def cmd_daily_story_draft(args: argparse.Namespace) -> None:
    ig_token = os.environ["META_ACCESS_TOKEN"].strip()
    ig_user_id = os.environ["META_IG_USER_ID"].strip()
    tg_token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    chat_id = (args.chat_id or os.environ.get("TELEGRAM_ALLOWED_USER_ID", "")).strip()
    if not chat_id:
        raise RuntimeError("TELEGRAM_ALLOWED_USER_ID fehlt fuer den Story-Entwurf in Telegram.")

    hist_path = os.path.join(REPO_ROOT, "config", "story_history.json")
    if os.path.exists(hist_path):
        with open(hist_path, "r", encoding="utf-8") as f:
            hist = json.load(f)
    else:
        hist = {"used_ids": []}
    used = list(hist.get("used_ids", []))
    used_letters = list(hist.get("used_letters", []))
    last_published = hist.get("last_published") or {}
    last_word = (last_published.get("word") or hist.get("last_word") or "").strip().lower()

    media_list = fetch_instagram_recent_media(ig_user_id, ig_token, limit=50)
    blocked_words = ("marktstand", "fest", "1.000", "1000", "österreich", "rifflsee")
    candidates = []
    for m in media_list:
        cap = (m.get("caption") or "").lower()
        img_url = m.get("media_url") if m.get("media_type") in ("IMAGE", "CAROUSEL_ALBUM") else m.get("thumbnail_url")
        if not img_url:
            continue
        if any(bw in cap for bw in blocked_words):
            continue
        candidates.append((m, img_url))

    if not candidates:
        raise RuntimeError("Keine passenden vorhandenen Instagram-Beiträge für den Story-Entwurf gefunden.")

    fresh = [c for c in candidates if c[0]["id"] not in used[-20:]]
    if last_word and fresh:
        no_repeat_word = [c for c in fresh if last_word not in (c[0].get("caption") or "").lower()]
        if no_repeat_word:
            fresh = no_repeat_word
    chosen_item, src_url = random.choice(fresh or candidates)

    story_id = f"st_{chosen_item['id'][-6:]}_{random.randint(100,999)}"
    work_dir = os.path.join(REPO_ROOT, "tmp", story_id)
    out_dir = os.path.join(REPO_ROOT, "docs", "media", "daily_story")
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    src_jpg = os.path.join(work_dir, "source.jpg")
    with requests.get(src_url, timeout=30) as r:
        r.raise_for_status()
        with open(src_jpg, "wb") as f:
            f.write(r.content)

    book_key = _detect_book_from_caption(chosen_item.get("caption", ""))
    book = get_book_or_series(book_key)
    season = get_active_seasonal_event()

    # 5 deutlich verschiedene Story-Modi (mal erklaeren, vorstellen, einblick, mitmachen, anwerben)
    all_modes = ["erklären", "vorstellen", "einblick", "mitmachen", "anwerben"]
    last_mode = hist.get("last_mode", "")
    mode_pool = [m for m in all_modes if m != last_mode]
    story_mode = random.choice(mode_pool)
    abc_sample = _pick_fresh_story_abc(book_key, used_letters, prefer_task=(story_mode == "mitmachen"))
    real_book_key = abc_sample.get("book_key", book_key)
    if book_key == "both":
        book = get_book_or_series(real_book_key)
    pdf_img = abc_sample.get("pdf_image") or ""

    subtext = ""
    cta_text = None
    story_photo = src_jpg
    last_layout = hist.get("last_layout", "")
    last_explain_style = hist.get("last_explain_style", "")
    forced_layout = None

    if story_mode == "erklären":
        badge = "So funktioniert's · 3-Satz-Prinzip"
        # Im Wechsel konkretes Beispiel mit 3 Saetzen vs. Regel-Infografik / andere Erklaer-Layouts
        if last_explain_style != "story_3satz_example":
            forced_layout = "story_3satz_example"
            headline = f"Das 3-Satz-Prinzip: {abc_sample['letter']} wie {abc_sample['word']}"
            subtext = "Immer gleicher Satzaufbau: fördert Artikel (der/die/das), Pronomen, Singular & Plural!"
        else:
            explain_alts = [
                "story_3satz_infographic", "story_dialog_bubble",
                "story_night_read", "story_typo_poster", "story_quote_note",
            ]
            forced_layout = pick_story_layout("erklären", exclude=[last_layout, "story_3satz_example"])
            if forced_layout not in explain_alts:
                forced_layout = "story_3satz_infographic"
            headline = "Warum 3 kurze Sätze beim Vorlesen helfen"
            subtext = "Immer gleicher Aufbau festigt Artikel (der/die/das), Singular, Pronomen & Plural spielerisch."
        cta_text = "Alle ABC-Bände findest du über den Link in unserer Bio!"
    elif story_mode == "vorstellen":
        badge = "Die Autoren · Kevin & Jan"
        headline = "Zwei Kfz-Mechatroniker machen Kinderbücher"
        subtext = "Entstanden aus Freundschaft, Spaziergängen & Papa-Alltag"
        cta_text = "Folgt uns für mehr echte Einblicke!"
        founders_p = os.path.join(REPO_ROOT, "assets", "founders_cutout.png")
        if os.path.exists(founders_p) and random.random() < 0.65:
            story_photo = founders_p
    elif story_mode == "einblick":
        badge = f"Blick ins {book['short_name']}-ABC"
        headline = f"{abc_sample['letter']} wie {abc_sample['word']} entdecken"
        subtext = "52 ABC-Seiten · ruhige 3-Satz-Struktur & Mitmach-Frage"
        cta_text = f"Band {book.get('band', '1')} entdecken · Link in unserer Bio!"
        if pdf_img and os.path.exists(pdf_img):
            story_photo = pdf_img
    elif story_mode == "mitmachen":
        badge = f"Mitmach-Rätsel · {abc_sample['letter']} wie {abc_sample['word']}"
        q = abc_sample.get("task") or f"Was entdeckt ihr bei {abc_sample['word']}?"
        headline = q if len(q) <= 44 else f"Rätsel zu {abc_sample['letter']} wie {abc_sample['word']}"
        subtext = q if len(q) > 44 else "Schaut gemeinsam aufs Bild und ratet mit!"
        cta_text = "Antwortet uns direkt hier in der Story!"
        if pdf_img and os.path.exists(pdf_img):
            story_photo = pdf_img
    else:  # anwerben
        if season:
            badge = season["badge_hint"]
            headline = f"{season['name']}-Geschenk mit Herz"
            subtext = season["caption_hint"][:92]
        else:
            badge = f"Band {book.get('band', '1')} · K wie Kinderbuch"
            headline = f"52 ABC-Seiten: Unser {book['short_name']}-Buch!"
            subtext = "26 Buchstabenseiten · 26 bunte Bildseiten & Mitmach-Fragen"
        cta_text = "Alle Bücher findest du direkt über den Link in unserer Bio!"

    chosen_story_layout = forced_layout or pick_story_layout(story_mode=story_mode, exclude=[last_layout])

    story_filename = f"{story_id}.jpg"
    story_out = os.path.join(out_dir, story_filename)
    render_ig_story(
        photo_path=story_photo,
        out_path=story_out,
        book=book,
        headline=headline,
        badge=badge,
        cta_text=cta_text,
        subtext=subtext,
        layout=chosen_story_layout,
        focus=story_mode,
        abc_sample=abc_sample,
    )

    used.append(chosen_item["id"])
    used_letters.append(f"{real_book_key}:{abc_sample['letter']}")
    hist["used_ids"] = used[-40:]
    hist["used_letters"] = used_letters[-28:]
    hist["last_mode"] = story_mode
    hist["last_layout"] = chosen_story_layout
    hist["last_word"] = abc_sample["word"]
    if story_mode == "erklären":
        hist["last_explain_style"] = chosen_story_layout
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)

    drafts_dir = os.path.join(REPO_ROOT, "drafts")
    os.makedirs(drafts_dir, exist_ok=True)
    meta = {
        "draft_id": story_id,
        "chat_id": chat_id,
        "type": "daily_story",
        "story_mode": story_mode,
        "story_layout": chosen_story_layout,
        "source_id": chosen_item["id"],
        "permalink": chosen_item.get("permalink", ""),
        "book_key": real_book_key,
        "book_short": book.get("short_name", real_book_key),
        "book_title": book["title"],
        "letter": abc_sample.get("letter", ""),
        "word": abc_sample.get("word", ""),
        "story_url": f"{PAGES_BASE_URL}/media/daily_story/{story_filename}",
        "status": "pending_approval",
    }
    with open(os.path.join(drafts_dir, f"{story_id}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    if last_published:
        lp_mode = STORY_MODE_LABELS.get(last_published.get("story_mode", ""), last_published.get("story_mode", "-"))
        lp_motif = (
            f"{last_published.get('letter')} wie {last_published.get('word')} ({last_published.get('book_short', '-')})"
            if last_published.get("word")
            else last_published.get("book_title", "-")
        )
        last_pub_line = (
            f"🕓 <b>Zuletzt gepostet ({html.escape(last_published.get('published_at', ''))}):</b> "
            f"{html.escape(lp_motif)} · {html.escape(lp_mode)}\n\n"
        )
    else:
        last_pub_line = "🕓 <b>Zuletzt gepostet:</b> Noch keine Story über den Bot veröffentlicht.\n\n"

    with open(story_out, "rb") as sf:
        _tg_call(
            tg_token,
            "sendPhoto",
            data={
                "chat_id": chat_id,
                "caption": (
                    f"{last_pub_line}"
                    f"📱 <b>Dein täglicher Story-Vorschlag</b>\n"
                    f"🎭 <b>Stil:</b> {html.escape(STORY_MODE_LABELS.get(story_mode, story_mode.capitalize()))}\n"
                    f"🎨 <b>Design:</b> {html.escape(STORY_LAYOUT_LABELS.get(chosen_story_layout, chosen_story_layout))}\n"
                    f"🔤 <b>Motiv heute:</b> {html.escape(abc_sample['letter'])} wie {html.escape(abc_sample['word'])}\n"
                    f"📚 <b>Buch:</b> {html.escape(book['title'])}\n\n"
                    f"👇 <b>Gefällt dir die Story?</b>"
                ),
                "parse_mode": "HTML",
                "reply_markup": json.dumps({
                    "inline_keyboard": [
                        [{"text": "✅ Story jetzt auf Instagram posten", "callback_data": f"story_pub:{story_id}"}],
                        [
                            {"text": "🔄 Anderen Vorschlag erstellen", "callback_data": "story_regen"},
                            {"text": "❌ Verwerfen", "callback_data": f"reject:{story_id}"},
                        ],
                    ]
                }),
            },
            files={"photo": sf},
        )
    print("Sent daily story draft to Telegram:", story_id)


def cmd_publish_story(args: argparse.Namespace) -> None:
    ig_token = os.environ["META_ACCESS_TOKEN"].strip()
    ig_user_id = os.environ["META_IG_USER_ID"].strip()
    tg_token = os.environ["TELEGRAM_BOT_TOKEN"].strip()

    draft_path = os.path.join(REPO_ROOT, "drafts", f"{args.story_id}.json")
    with open(draft_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    res = publish_instagram_story(ig_user_id, ig_token, image_url=meta["story_url"])
    fb_line = ""
    fb_page_id = os.environ.get("META_FB_PAGE_ID", "").strip()
    fb_token = (os.environ.get("META_FB_PAGE_TOKEN") or ig_token or "").strip()
    if fb_page_id and fb_token:
        try:
            res_fb_st = publish_facebook_story(fb_page_id, fb_token, image_url=meta["story_url"])
            fb_line = f"\n✅ Facebook Story mitveröffentlicht (ID: <code>{html.escape(str(res_fb_st.get('id', '')))}</code>)"
        except Exception as e:
            fb_line = f"\n⚠️ Facebook Story fehlgeschlagen: {html.escape(str(e))}"

    meta["status"] = "published"
    meta["published_at"] = _now_berlin_str()
    with open(draft_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    hist_path = os.path.join(REPO_ROOT, "config", "story_history.json")
    if os.path.exists(hist_path):
        with open(hist_path, "r", encoding="utf-8") as f:
            hist = json.load(f)
    else:
        hist = {}
    hist["last_published"] = {
        "story_id": args.story_id,
        "book_key": meta.get("book_key", ""),
        "book_short": meta.get("book_short", ""),
        "book_title": meta.get("book_title", ""),
        "letter": meta.get("letter", ""),
        "word": meta.get("word", ""),
        "story_mode": meta.get("story_mode", ""),
        "story_layout": meta.get("story_layout", ""),
        "published_at": meta["published_at"],
    }
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)

    _tg_call(
        tg_token,
        "sendMessage",
        {"chat_id": meta["chat_id"], "text": f"✅ Story veröffentlicht (ID: <code>{html.escape(str(res.get('id', '')))}</code>){fb_line}", "parse_mode": "HTML"},
    )


def cmd_post_reminder(args: argparse.Namespace) -> None:
    tg_token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    chat_id = (args.chat_id or os.environ.get("TELEGRAM_ALLOWED_USER_ID", "")).strip()
    if not chat_id:
        raise RuntimeError("TELEGRAM_ALLOWED_USER_ID fehlt fuer die Beitrags-Erinnerung.")

    drafts_dir = os.path.join(REPO_ROOT, "drafts")
    post_drafts = []
    if os.path.exists(drafts_dir):
        for fp in sorted(glob.glob(os.path.join(drafts_dir, "*.json"))):
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    d = json.load(f)
                if d.get("type") != "daily_story" and d.get("status") != "rejected":
                    post_drafts.append(d)
            except Exception:
                pass

    published = [d for d in post_drafts if d.get("status") == "published"]
    last = (published[-1] if published else (post_drafts[-1] if post_drafts else None))

    if last:
        last_fmt = last.get("format", "carousel")
        last_book = last.get("book_key", "tiere")
        last_focus = last.get("focus", "peek")
        last_head = (last.get("copy") or {}).get("headline", "-")
        last_status = last.get("status", "pending_approval")
        last_block = (
            f"📌 <b>Dein letzter Beitrag ({html.escape(STATUS_LABELS.get(last_status, last_status))}):</b>\n"
            f"• <b>Art:</b> {html.escape(FORMAT_LABELS.get(last_fmt, last_fmt))}\n"
            f"• <b>Buch:</b> {html.escape(BOOK_LABELS.get(last_book, last_book))}\n"
            f"• <b>Thema:</b> {html.escape(FOCUS_LABELS.get(last_focus, last_focus))}\n"
            f"• <b>Titel:</b> „{html.escape(last_head)}“"
        )
        alt_fmt = "Video-Reel schneiden" if last_fmt != "reel" else "Bilder-Karussell (4 Slides)"
        alt_book = {"tiere": "Band 2: Berufe", "berufe": "Band 3: Fahrzeuge", "fahrzeuge": "Band 1: Tiere"}.get(last_book, "Band 3: Fahrzeuge")
        alt_focus_map = {
            "book_launch": "Work in Progress (Buch-Entstehung)",
            "wip": "Einzelvorstellung: Kevin oder Jan",
            "story_kevin": "Neue Buchvorstellung",
            "story_jan": "Work in Progress (Buch-Entstehung)",
            "peek": "Neue Buchvorstellung",
            "grammar": "Einzelvorstellung: Jan",
            "story": "Work in Progress (Buch-Entstehung)",
            "buy": "Einzelvorstellung: Kevin",
        }
        alt_focus = alt_focus_map.get(last_focus, "3-Satz-Prinzip & Grammatik")
    else:
        last_block = "📌 <b>Dein letzter Beitrag:</b> Noch kein Beitrag über den Bot erstellt."
        alt_fmt = "Bilder-Karussell oder Video-Reel"
        alt_book = "Band 1: Tiere oder Band 2: Berufe"
        alt_focus = "Blick ins Buch oder 3-Satz-Prinzip"

    season = get_active_seasonal_event()
    season_txt = f"\n🎁 <b>Aktueller Anlass:</b> {html.escape(season['name'])} ({html.escape(season['caption_hint'])})\n" if season else "\n"

    msg = (
        f"⏰ <b>Erinnerung & Abwechslungs-Tipp</b>\n"
        f"<i>Beste Eltern-Postingzeit: dienstags & sonntags um 19:45 Uhr (alternativ mittags 12:30–14:30 Uhr)</i>\n\n"
        f"{last_block}\n{season_txt}"
        f"💡 <b>Empfehlung für heute:</b>\n"
        f"Damit dein Feed abwechslungsreich bleibt, wähle diesmal am besten: <b>{html.escape(alt_fmt)}</b> zu <b>{html.escape(alt_book)}</b> "
        f"(Thema: <b>{html.escape(alt_focus)}</b>).\n\n"
        f"👉 <b>So startest du:</b> Schicke mir einfach <b>Fotos oder Videos</b> direkt hier in den Chat – oder tippe unten auf einen Button:"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "🎲 Vorschlag aus Bild-Archiv starten", "callback_data": "reminder:vorschlag"}],
            [{"text": "📱 Lieber eine Instagram Story erstellen", "callback_data": "menu:story"}],
        ]
    }
    resp = _tg_call(
        tg_token,
        "sendMessage",
        {"chat_id": chat_id, "text": msg, "parse_mode": "HTML", "reply_markup": json.dumps(keyboard)},
    )
    if not resp.get("ok"):
        raise RuntimeError(f"Telegram Erinnerung fehlgeschlagen: {resp}")
    print("Sent post creation reminder to Telegram.")


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render")
    r.add_argument("--draft-id", required=True)
    r.add_argument("--chat-id", required=True)
    r.add_argument("--file-id", default="ARCHIVE")
    r.add_argument("--file-ids-json", default="")
    r.add_argument("--format", default="carousel", choices=["carousel", "single", "reel"])
    r.add_argument("--book-key", default="tiere")
    r.add_argument("--focus", default="peek")
    r.add_argument("--music", default="on", choices=["on", "off"])
    r.add_argument("--custom-book", default="")
    r.add_argument("--user-note", default="")

    pub = sub.add_parser("publish")
    pub.add_argument("--draft-id", required=True)
    pub.add_argument("--platforms", default="both", choices=["both", "all", "ig_fb", "ig", "ig_trial", "fb", "pin"])

    dsd = sub.add_parser("daily-story-draft")
    dsd.add_argument("--chat-id", default="")

    ps = sub.add_parser("publish-story")
    ps.add_argument("--story-id", required=True)

    rem = sub.add_parser("post-reminder")
    rem.add_argument("--chat-id", default="")

    args = p.parse_args()
    if args.cmd == "render":
        cmd_render(args)
    elif args.cmd == "publish":
        cmd_publish(args)
    elif args.cmd == "daily-story-draft":
        cmd_daily_story_draft(args)
    elif args.cmd == "publish-story":
        cmd_publish_story(args)
    elif args.cmd == "post-reminder":
        cmd_post_reminder(args)


if __name__ == "__main__":
    main()
