# -*- coding: utf-8 -*-
"""
2-Stufen Qualitaets- & Relevanz-Audit:
1) Rohmaterial-Pruefung (Aufloesung, Helligkeit, Schaerfe + optional Gemini Vision-Check)
2) Fertig-Post-Audit (Masse, keine Halluzinations-Preise/Draft-Buecher, CTA & Hashtag-Check)
"""
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image, ImageFilter, ImageOps, ImageStat

from .content_gen import _call_gemini


def audit_input_image(image_path: str, use_vision: bool = True) -> Tuple[bool, str]:
    if not os.path.exists(image_path):
        return False, "Bilddatei existiert nicht."
    try:
        im = Image.open(image_path)
        im = ImageOps.exif_transpose(im).convert("RGB")
    except Exception as e:
        return False, f"Bild konnte nicht geöffnet werden: {e}"

    w, h = im.size
    if min(w, h) < 400:
        return False, f"Auflösung zu gering ({w}x{h} px, min. 400 px erforderlich)."

    gray = im.convert("L")
    mean_luma = ImageStat.Stat(gray).mean[0]
    if mean_luma < 28:
        return False, f"Bild ist viel zu dunkel (Helligkeit {mean_luma:.0f}/255)."
    if mean_luma > 245:
        return False, f"Bild ist komplett überbelichtet (Helligkeit {mean_luma:.0f}/255)."

    # Einfacher Schaerfe-Indikator ueber Kanten-Standardabweichung
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_std = ImageStat.Stat(edges).stddev[0]
    if edge_std < 8.0:
        return False, f"Bild wirkt extrem unscharf oder einfarbig (Kantenwert {edge_std:.1f})."

    if use_vision and os.environ.get("GEMINI_API_KEY", "").strip():
        vprompt = (
            "Prüfe dieses Bild für Instagram/Pinterest-Werbung der Kinderbuchreihe 'K wie Kinderbuch' "
            "(ABC-Kinderbücher Tiere/Berufe für Kindergarten & Vorschule). "
            "Antworte als JSON: {\"approved\": true/false, \"reason\": \"kurze deutsche Begründung\", "
            "\"detected_book\": \"tiere\"|\"berufe\"|\"unknown\"}. "
            "Setze approved=false nur, wenn das Bild offensichtlich unpassend ist (z. B. internes Meeting, "
            "Rechnung, privates Chaos ohne Buch-/Kinder-/Autorenbezug, unleserlicher Screenshot)."
        )
        raw = _call_gemini(vprompt, image_path=image_path)
        if raw:
            try:
                res = json.loads(raw)
                if res.get("approved") is False:
                    return False, f"Vision-Filter: {res.get('reason', 'Nicht geeignet für Kinderbuch-Werbung.')}"
            except Exception:
                pass

    return True, f"OK ({w}x{h}, Helligkeit {mean_luma:.0f}, Schärfe {edge_std:.1f})"


def audit_generated_post(
    post_copy: Dict[str, Any],
    book: Dict[str, Any],
    ig_files: List[str],
    pin_file: Optional[str] = None,
    story_file: Optional[str] = None,
) -> Tuple[bool, List[str]]:
    issues: List[str] = []
    caption = (post_copy.get("ig_caption") or "").strip()
    pin_desc = (post_copy.get("pin_description") or "").strip()
    combined = f"{caption}\n{post_copy.get('pin_title', '')}\n{pin_desc}".lower()

    # 1. Keine unveroeffentlichten Bestseller/Falschinfos; Fahrzeuge ist jetzt aktiv!
    # 2. Keine alten falschen Preise
    if any(bad in combined for bad in ["12,99", "12.99", "13 €", "13€", "13,00"]):
        issues.append("Veralteter Preis (12,99 € / 13 €) gefunden – aktueller Amazon-Preis ist 11,99 €.")

    # 2b. Typische deutsche Grammatik- oder Umlautfehler abfangen
    full_text = f"{post_copy.get('headline', '')}\n{post_copy.get('subline', '')}\n{caption}".lower()
    if re.search(r"\bmit\s+tiere\b|\bmit\s+berufe\b|\bmit\s+fahrzeuge\b", full_text):
        issues.append("Deutscher Dativ-Fehler ('mit Tiere'/'mit Berufe'/'mit Fahrzeuge').")
    if re.search(r"\beure\s+(kevin\s+und\s+jan|jan\s+und\s+kevin)\b", full_text):
        issues.append("Grammatikfehler in Grußformel ('Eure ...' statt 'Euer Jan und Kevin').")
    if re.search(r"\b(fuer|ueber|koennen|moechte)\b", full_text):
        issues.append("Fehlende Umlaute (ae/oe/ue) im deutschen Text.")
    if re.search(r"ab\s+\d+\s+jahr|\d+\s*[–-]\s*\d+\s+jahr", full_text):
        issues.append("Ungewünschte Altersempfehlung im Text gefunden.")

    # 3. Hashtags pruefen (genau 5 empfohlen, mind. 3)
    tags = re.findall(r"#\w+", caption)
    if len(tags) < 3 or len(tags) > 7:
        issues.append(f"Unerwartete Hashtag-Anzahl ({len(tags)} gefunden, Ziel: 5).")

    # 4. DM-Keyword im CTA pruefen
    kw = (book.get("dm_keyword") or "").lower()
    if not book.get("is_custom"):
        if kw and "tiere" in kw and "tiere" not in caption.lower():
            issues.append("Instagram-Caption enthält kein TIERE-Keyword im CTA.")
        if kw and "berufe" in kw and "berufe" not in caption.lower():
            issues.append("Instagram-Caption enthält kein BERUFE-Keyword im CTA.")
        if kw and "fahrzeuge" in kw and "fahrzeuge" not in caption.lower():
            issues.append("Instagram-Caption enthält kein FAHRZEUGE-Keyword im CTA.")

    # 5. Gerenderte Dateien pruefen
    for fp in ig_files:
        if not os.path.exists(fp) or os.path.getsize(fp) < 10_000:
            issues.append(f"Instagram-Datei fehlt oder zu klein: {fp}")
        elif fp.lower().endswith((".jpg", ".jpeg", ".png")):
            with Image.open(fp) as im:
                if im.size != (1080, 1350):
                    issues.append(f"Falsches Instagram-Format {im.size} bei {fp} (erwartet 1080x1350).")

    if pin_file:
        if not os.path.exists(pin_file) or os.path.getsize(pin_file) < 10_000:
            issues.append(f"Pinterest-Datei fehlt oder zu klein: {pin_file}")
        elif pin_file.lower().endswith((".jpg", ".jpeg", ".png")):
            with Image.open(pin_file) as im:
                if im.size != (1000, 1500):
                    issues.append(f"Falsches Pinterest-Format {im.size} bei {pin_file} (erwartet 1000x1500).")

    if story_file:
        if not os.path.exists(story_file) or os.path.getsize(story_file) < 10_000:
            issues.append(f"Story-Datei fehlt oder zu klein: {story_file}")
        elif story_file.lower().endswith((".jpg", ".jpeg", ".png")):
            with Image.open(story_file) as im:
                if im.size != (1080, 1920):
                    issues.append(f"Falsches Story-Format {im.size} bei {story_file} (erwartet 1080x1920).")

    return (len(issues) == 0), issues
