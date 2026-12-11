# -*- coding: utf-8 -*-
"""
GitHub Actions Runner:
- `render`: Laedt Telegram-Upload (oder Archiv-Asset), prueft Qualitaet, rendert IG + Pinterest,
            speichert Entwurf unter docs/media/<draft_id>/ & drafts/<draft_id>.json, sendet Vorschau in Telegram.
- `publish`: Veroeffentlicht einen genehmigten Entwurf auf Instagram und/oder Pinterest.
"""
import argparse
import html
import json
import os
import random
import shutil
import sys
from typing import Any, Dict, List
import requests

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from src.auditor import audit_generated_post, audit_input_image
from src.content_gen import build_post_copy
from src.knowledge import get_book_or_series, get_verified_assets
from src.publishers import (
    publish_instagram_carousel,
    publish_instagram_reel,
    publish_instagram_single,
    publish_pinterest_image_pin,
    resolve_pinterest_board_id,
)
from src.renderer import render_ig_carousel, render_ig_single, render_pinterest_pin
from src.video_proc import convert_to_reel_mp4, extract_preview_frame

PAGES_BASE_URL = "https://kwiekinderbuch-svg.github.io/kwiekinderbuch-social-bot"


def _tg_call(token: str, method: str, data: Dict[str, Any] = None, files: Any = None) -> Dict[str, Any]:
    url = f"https://api.telegram.org/bot{token}/{method}"
    r = requests.post(url, data=data, files=files, timeout=60)
    return r.json()


def _download_telegram_file(token: str, file_id: str, dst_dir: str) -> str:
    info = requests.get(f"https://api.telegram.org/bot{token}/getFile", params={"file_id": file_id}, timeout=20).json()
    if not info.get("ok"):
        raise RuntimeError(f"Telegram getFile Fehler: {info}")
    rel_path = info["result"]["file_path"]
    ext = os.path.splitext(rel_path)[1] or ".bin"
    os.makedirs(dst_dir, exist_ok=True)
    local_path = os.path.join(dst_dir, f"input{ext}")
    dl_url = f"https://api.telegram.org/file/bot{token}/{rel_path}"
    with requests.get(dl_url, stream=True, timeout=60) as resp:
        resp.raise_for_status()
        with open(local_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=65536):
                f.write(chunk)
    return local_path


def _pick_archive_asset(tmp_dir: str) -> str:
    archive_dir = os.path.join(REPO_ROOT, "archive_pool")
    if not os.path.exists(archive_dir):
        raise RuntimeError("Kein Archiv-Pool vorhanden. Bitte sende direkt ein Foto oder Video an den Bot.")
    candidates = [
        os.path.join(archive_dir, f)
        for f in os.listdir(archive_dir)
        if f.lower().endswith((".jpg", ".jpeg", ".png", ".heic", ".mp4", ".mov"))
    ]
    if not candidates:
        raise RuntimeError("Archiv-Pool ist leer. Bitte sende direkt ein Foto oder Video an den Bot.")
    chosen = random.choice(candidates)
    os.makedirs(tmp_dir, exist_ok=True)
    dst = os.path.join(tmp_dir, os.path.basename(chosen))
    shutil.copy2(chosen, dst)
    return dst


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

    # 1. Input beschaffen
    if args.file_id and args.file_id != "ARCHIVE":
        src_path = _download_telegram_file(tg_token, args.file_id, work_dir)
    else:
        src_path = _pick_archive_asset(work_dir)

    is_video = src_path.lower().endswith((".mp4", ".mov", ".m4v"))
    preview_img_for_audit = src_path
    if is_video:
        frame = extract_preview_frame(src_path, os.path.join(work_dir, "frame.jpg"))
        if not frame:
            _tg_call(tg_token, "sendMessage", {"chat_id": chat_id, "text": "❌ Video konnte nicht gelesen werden. Bitte als MP4/MOV neu senden."})
            sys.exit(1)
        preview_img_for_audit = frame

    # 2. Stufe 1 Audit (Relevanz & Bildqualitaet)
    ok_in, msg_in = audit_input_image(preview_img_for_audit, use_vision=True)
    if not ok_in:
        _tg_call(
            tg_token,
            "sendMessage",
            {"chat_id": chat_id, "text": f"⚠️ Qualitäts-Check abgelehnt:\n{msg_in}\n\nBitte sende ein anderes Foto/Video."},
        )
        sys.exit(0)

    book = get_book_or_series(args.book_key)
    copy = build_post_copy(
        book_key=args.book_key,
        focus=args.focus,
        user_note=args.user_note or "",
        image_path=preview_img_for_audit,
    )
    pillars = get_verified_assets()

    ig_files: List[str] = []
    ig_urls: List[str] = []
    pin_file: str = ""
    pin_url: str = ""

    # 3. Rendering im Flyer-Design
    if args.format == "reel" and is_video:
        mp4_path = os.path.join(media_out_dir, "reel.mp4")
        if not convert_to_reel_mp4(src_path, mp4_path):
            _tg_call(tg_token, "sendMessage", {"chat_id": chat_id, "text": "❌ Video-Konvertierung fehlgeschlagen."})
            sys.exit(1)
        ig_files = [mp4_path]
        ig_urls = [f"{PAGES_BASE_URL}/media/{draft_id}/reel.mp4"]
        # Pinterest bekommt aus dem Video-Frame trotzdem einen sauberen 2:3 Pin
        pin_file = render_pinterest_pin(
            photo_path=preview_img_for_audit,
            out_path=os.path.join(media_out_dir, "pinterest_pin.jpg"),
            book=book,
            headline=copy["headline"],
            bullet_points=copy["pin_bullets"],
        )
        pin_url = f"{PAGES_BASE_URL}/media/{draft_id}/pinterest_pin.jpg"
    elif args.format == "single":
        cta_pill = f"Kommentiere {book.get('dm_keyword', 'TIERE')} für den Link"
        single_path = render_ig_single(
            photo_path=preview_img_for_audit,
            out_path=os.path.join(media_out_dir, "ig_single.jpg"),
            badge=copy["badge"],
            headline=copy["headline"],
            subline=copy["subline"],
            cta_pill=cta_pill,
            book=book,
        )
        ig_files = [single_path]
        ig_urls = [f"{PAGES_BASE_URL}/media/{draft_id}/ig_single.jpg"]
        pin_file = render_pinterest_pin(
            photo_path=preview_img_for_audit,
            out_path=os.path.join(media_out_dir, "pinterest_pin.jpg"),
            book=book,
            headline=copy["headline"],
            bullet_points=copy["pin_bullets"],
        )
        pin_url = f"{PAGES_BASE_URL}/media/{draft_id}/pinterest_pin.jpg"
    else:
        # Standard: 4-Slide-Karussell (auch aus 1 Foto!) + 2:3 Pinterest Pin
        ig_files = render_ig_carousel(
            photo_path=preview_img_for_audit,
            out_dir=media_out_dir,
            prefix="ig",
            book=book,
            badge=copy["badge"],
            headline=copy["headline"],
            subline=copy["subline"],
            pillars=pillars,
            abc_sample=copy["abc_sample"],
            focus=args.focus,
        )
        ig_urls = [f"{PAGES_BASE_URL}/media/{draft_id}/{os.path.basename(p)}" for p in ig_files]
        pin_file = render_pinterest_pin(
            photo_path=preview_img_for_audit,
            out_path=os.path.join(media_out_dir, "pinterest_pin.jpg"),
            book=book,
            headline=copy["headline"],
            bullet_points=copy["pin_bullets"],
        )
        pin_url = f"{PAGES_BASE_URL}/media/{draft_id}/pinterest_pin.jpg"

    # 4. Stufe 2 Audit (Fakten & Masse)
    ok_out, issues = audit_generated_post(copy, book, ig_files, pin_file)
    if not ok_out:
        _tg_call(
            tg_token,
            "sendMessage",
            {"chat_id": chat_id, "text": "⚠️ Beitrags-Audit fehlgeschlagen:\n- " + "\n- ".join(issues)},
        )
        sys.exit(1)

    # 5. Draft-Metadaten speichern
    draft_meta = {
        "draft_id": draft_id,
        "chat_id": chat_id,
        "format": "reel" if (args.format == "reel" and is_video) else ("single" if args.format == "single" else "carousel"),
        "book_key": args.book_key,
        "focus": args.focus,
        "file_id": args.file_id,
        "user_note": args.user_note or "",
        "book": book,
        "copy": copy,
        "ig_urls": ig_urls,
        "pin_url": pin_url,
        "status": "pending_approval",
    }
    with open(os.path.join(drafts_dir, f"{draft_id}.json"), "w", encoding="utf-8") as f:
        json.dump(draft_meta, f, ensure_ascii=False, indent=2)

    # 6. Vorschau in Telegram senden
    if ig_files[0].endswith(".mp4"):
        with open(ig_files[0], "rb") as vf:
            _tg_call(tg_token, "sendVideo", data={"chat_id": chat_id, "caption": "🎬 Instagram Reel Vorschau"}, files={"video": vf})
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
                    item["caption"] = f"📷 Instagram Vorschau ({len(ig_files)} Slide{'s' if len(ig_files) > 1 else ''})"
                media_group.append((attach_name, fh, item))
            pfh = open(pin_file, "rb")
            opened.append(pfh)
            media_group.append(("pin0", pfh, {"type": "photo", "media": "attach://pin0"}))

            files_payload = {name: fh for name, fh, _ in media_group}
            media_json = json.dumps([item for _, _, item in media_group])
            _tg_call(tg_token, "sendMediaGroup", data={"chat_id": chat_id, "media": media_json}, files=files_payload)
        finally:
            for fh in opened:
                fh.close()

    summary_text = (
        f"✨ <b>Entwurf bereit (<code>{html.escape(draft_id)}</code>)</b>\n"
        f"📚 <b>Buch:</b> {html.escape(book['title'])} ({html.escape(book['price_eur'])})\n"
        f"📌 <b>Pinterest Board:</b> {html.escape(book['pinterest_board_name'])}\n\n"
        f"📝 <b>Instagram Caption:</b>\n{html.escape(copy['ig_caption'])}\n\n"
        f"📌 <b>Pinterest Titel:</b> {html.escape(copy['pin_title'])}\n"
        f"🔗 <b>Amazon Ziel-Link:</b> {html.escape(book['amazon_url'])}"
    )
    keyboard = {
        "inline_keyboard": [
            [{"text": "✅ Jetzt auf IG + Pinterest posten", "callback_data": f"pub_now:{draft_id}:both"}],
            [{"text": "📅 Für nächsten Abend-Slot einplanen", "callback_data": f"pub_slot:{draft_id}"}],
            [
                {"text": "📷 Nur Instagram", "callback_data": f"pub_now:{draft_id}:ig"},
                {"text": "📌 Nur Pinterest", "callback_data": f"pub_now:{draft_id}:pin"},
            ],
            [
                {"text": "🔄 Neu kombinieren", "callback_data": f"regen:{draft_id}"},
                {"text": "❌ Verwerfen", "callback_data": f"reject:{draft_id}"},
            ],
        ]
    }
    resp = _tg_call(
        tg_token,
        "sendMessage",
        {
            "chat_id": chat_id,
            "text": summary_text[:4000],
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

    if platforms in ("both", "ig"):
        ig_token = os.environ["META_ACCESS_TOKEN"].strip()
        ig_user_id = os.environ["META_IG_USER_ID"].strip()
        if draft["format"] == "reel":
            res = publish_instagram_reel(ig_user_id, ig_token, draft["ig_urls"][0], copy["ig_caption"])
        elif len(draft["ig_urls"]) == 1:
            res = publish_instagram_single(ig_user_id, ig_token, draft["ig_urls"][0], copy["ig_caption"])
        else:
            res = publish_instagram_carousel(ig_user_id, ig_token, draft["ig_urls"], copy["ig_caption"])
        results.append(f"✅ Instagram veröffentlicht (Media-ID: `{res.get('id')}`)")

    if platforms in ("both", "pin"):
        pin_token = os.environ["PINTEREST_ACCESS_TOKEN"].strip()
        board_id = resolve_pinterest_board_id(pin_token, book["pinterest_board_name"])
        res_pin = publish_pinterest_image_pin(
            access_token=pin_token,
            board_id=board_id,
            title=copy["pin_title"],
            description=copy["pin_description"],
            link=book["amazon_url"],
            image_url=draft["pin_url"],
        )
        results.append(f"✅ Pinterest Pin veröffentlicht (Pin-ID: `{res_pin.get('id')}`)")

    draft["status"] = "published"
    with open(draft_path, "w", encoding="utf-8") as f:
        json.dump(draft, f, ensure_ascii=False, indent=2)

    _tg_call(
        tg_token,
        "sendMessage",
        {"chat_id": chat_id, "text": "\n".join(results), "parse_mode": "Markdown"},
    )


def main() -> None:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("render")
    r.add_argument("--draft-id", required=True)
    r.add_argument("--chat-id", required=True)
    r.add_argument("--file-id", default="ARCHIVE")
    r.add_argument("--format", default="carousel", choices=["carousel", "single", "reel"])
    r.add_argument("--book-key", default="tiere")
    r.add_argument("--focus", default="peek")
    r.add_argument("--user-note", default="")

    pub = sub.add_parser("publish")
    pub.add_argument("--draft-id", required=True)
    pub.add_argument("--platforms", default="both", choices=["both", "ig", "pin"])

    args = p.parse_args()
    if args.cmd == "render":
        cmd_render(args)
    elif args.cmd == "publish":
        cmd_publish(args)


if __name__ == "__main__":
    main()
