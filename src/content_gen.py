# -*- coding: utf-8 -*-
"""
Erstellt Captions, Slide-Texte und Pinterest-SEO-Texte strikt aus brand_knowledge.json
und books.json (kein Erfinden neuer Fakten). Nutzt optional Google Gemini Free Tier.
"""
import base64
import json
import os
import random
from typing import Any, Dict, List, Optional
import requests

from .knowledge import get_abc_sample, get_book_or_series, load_brand_knowledge


def _call_gemini(prompt: str, image_path: Optional[str] = None, api_key: Optional[str] = None) -> Optional[str]:
    key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not key:
        return None
    parts: List[Dict[str, Any]] = [{"text": prompt}]
    if image_path and os.path.exists(image_path):
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        ext = os.path.splitext(image_path)[1].lower()
        mime = "image/png" if ext == ".png" else "image/jpeg"
        parts.append({"inline_data": {"mime_type": mime, "data": b64}})

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"temperature": 0.35, "responseMimeType": "application/json"},
    }
    try:
        r = requests.post(url, json=payload, timeout=30)
        if r.status_code != 200:
            return None
        data = r.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None


def build_post_copy(
    book_key: str,
    focus: str,
    user_note: str = "",
    image_path: Optional[str] = None,
    letter_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Erzeugt Slide-Headlines, Instagram-Caption und Pinterest-Titel/Beschreibung
    ausschliesslich aus der verifizierten Wissensbasis.
    """
    kb = load_brand_knowledge()
    book = get_book_or_series(book_key)
    abc_sample = get_abc_sample(book_key, letter_hint)

    # Fallback / deterministische Basis-Auswahl (funktioniert immer auch ohne API-Key)
    hooks = kb["voice_and_caption_rules"]["proven_hooks"]
    if focus == "grammar":
        badge = "Sprachförderung · Ab 3 Jahren"
        headline = "Warum Kinder unsere 3-Satz-Struktur lieben"
        subline = "Spielerisch Artikel, Pronomen und Plural entdecken"
        ig_hook = "Kinder lieben Wiederholung – auch in ihren Büchern. 📖✨"
        hash_key = "pedagogy_grammar"
    elif focus == "story":
        badge = "Über die Autoren · Kevin & Jan"
        headline = "Zwei Kfz-Mechatroniker machen Kinderbücher"
        subline = "Wie im Urlaub die Idee zu K wie Kinderbuch entstand"
        ig_hook = "Wer steht eigentlich hinter K wie Kinderbuch? 👋📚"
        hash_key = "founders_story"
    elif focus == "buy":
        badge = f"Band {book.get('band', '')} · {book.get('price_eur', '11,99 €')}"
        headline = f"Das ABC entdecken mit {book.get('short_name', 'K wie Kinderbuch')}"
        subline = "Große Buchstaben, bunte Bilder und Mitmach-Fragen"
        ig_hook = f"Hi ihr Lieben 💛📚 sucht ihr noch ein liebevolles Buch für kleine Entdecker?"
        hash_key = book_key if book_key in kb["voice_and_caption_rules"]["hashtag_sets"] else "general_books"
    else:  # "peek" / Blick ins Buch
        badge = f"{book.get('short_name', 'ABC-Buch')} · Blick ins Buch"
        headline = f"{abc_sample['letter']} wie {abc_sample['word']} entdecken"
        subline = "Mit bunten Illustrationen und eigener Mitmach-Frage"
        ig_hook = f"Hi ihr Lieben 💛📚 heute nehmen wir euch mit in unser {book.get('short_name', '')}-ABC!"
        hash_key = book_key if book_key in kb["voice_and_caption_rules"]["hashtag_sets"] else "general_books"

    hashtags = kb["voice_and_caption_rules"]["hashtag_sets"].get(
        hash_key, kb["voice_and_caption_rules"]["hashtag_sets"]["general_books"]
    )[:5]

    cta_map = kb["voice_and_caption_rules"]["cta_templates"]
    cta = cta_map.get(book_key, cta_map["both"])

    default_caption = (
        f"{ig_hook}\n\n"
        f"In „{book['title']}“ entdecken Kinder ab 3 Jahren spielerisch das ABC, "
        f"neue Wörter und erste Grammatik-Impulse:\n"
        f"🔤 Große farbige Buchstaben\n"
        f"📖 Gleichbleibende 3-Satz-Struktur (gibt Sicherheit beim Lesen & Vorlesen)\n"
        f"🙋 Mitmach-Fragen auf den Seiten zum gemeinsamen Entdecken\n\n"
        f"{cta}\n"
        f"Eure Kevin und Jan ☺️\n\n"
        f"{' '.join(hashtags)}"
    )

    result: Dict[str, Any] = {
        "badge": badge,
        "headline": headline,
        "subline": subline,
        "ig_caption": default_caption,
        "pin_title": f"{book['title']} | ABC lernen ab 3 Jahren ({book.get('price_eur', '11,99 €')})",
        "pin_description": (
            f"Spielerisch das Alphabet, neue Wörter und erste Grammatik (Artikel, Pronomen, Singular & Plural) "
            f"entdecken – mit großen Buchstaben, bunten Illustrationen und Mitmach-Fragen. "
            f"Ideal für Kinder von 3–7 Jahren, Kindergarten und Vorschule. Jetzt bei Amazon ansehen!"
        ),
        "pin_bullets": [
            "Große Buchstaben & bunte Bilder",
            "Gleichbleibende 3-Satz-Grammatik",
            "Mitmach-Fragen zum Entdecken",
        ],
        "abc_sample": abc_sample,
        "source": "deterministic_knowledge",
    }

    # Optional: Gemini Free Tier verfeinert nur durch Neukombination aus brand_knowledge.json
    gemini_prompt = f"""Du schreibst einen Social-Media-Beitrag für das Kinderbuch-Projekt 'K wie Kinderbuch' (Autoren: Kevin & Jan).
STRENGE REGELN (NIEMALS VERLETZEN):
1. Erfinde KEINE neuen Fakten, keine anderen Preise als {book.get('price_eur', '11,99 €')}, keine Rabatte und erwähne KEINE unveröffentlichten Bücher (wie Fahrzeuge).
2. Nutze ausschließlich Informationen aus diesen verifizierten Bausteinen:
   - Buch: {book['title']} | Preis: {book.get('price_eur', '11,99 €')} | DM-Keyword: {book.get('dm_keyword', 'TIERE')}
   - Story: {kb['brand']['origin_story']}
   - Pädagogik: {json.dumps(kb['pedagogy'], ensure_ascii=False)}
   - Beispiel-Seite aus dem Buch: {json.dumps(abc_sample, ensure_ascii=False)}
   - Nutzer-Fokus: {focus}
   - Optionaler Hinweis von Kevin: {user_note or 'keiner'}
3. Tonalität für Instagram: Herzlich, per 'wir/uns' (Eure Kevin und Jan) und 'ihr/euer', mit 'Hi ihr Lieben' oder passendem Hook, kurzer Listenstruktur und genau 5 deutschen Hashtags aus diesem Stil: {json.dumps(hashtags, ensure_ascii=False)}.
4. CTA am Ende der Instagram-Caption muss zwingend das Kommentar-Stichwort enthalten: {cta}
5. Wenn ein Bild mitgeschickt wurde, beziehe das sichtbare Buchmotiv kurz ein, ohne etwas dazuzudichten.

Gib exakt dieses JSON zurück:
{{
  "badge": "kurzes 3-5 Wörter Badge für die Bildkarte",
  "headline": "knackige Headline max 7 Wörter für Slide 1 / Pin",
  "subline": "kurzer Untertitel max 11 Wörter für Slide 1",
  "ig_caption": "komplette Instagram Caption inkl. CTA und genau 5 Hashtags am Ende",
  "pin_title": "SEO-starker Pinterest-Titel max 95 Zeichen",
  "pin_description": "Pinterest-Beschreibung max 320 Zeichen für Eltern/Kitas",
  "pin_bullets": ["Punkt 1 (max 5 Wörter)", "Punkt 2 (max 5 Wörter)", "Punkt 3 (max 5 Wörter)"]
}}"""

    raw = _call_gemini(gemini_prompt, image_path=image_path)
    if raw:
        try:
            parsed = json.loads(raw)
            for k in ["badge", "headline", "subline", "ig_caption", "pin_title", "pin_description", "pin_bullets"]:
                if parsed.get(k):
                    result[k] = parsed[k]
            # Sicherstellen, dass das DM-Keyword-CTA nie verloren geht
            dm_kw = (book.get("dm_keyword") or "").lower()
            cap_low = (result.get("ig_caption") or "").lower()
            if ("tiere" in dm_kw and "tiere" not in cap_low) or ("berufe" in dm_kw and "berufe" not in cap_low):
                result["ig_caption"] = f"{result['ig_caption'].rstrip()}\n\n{cta}"
            result["source"] = "gemini_knowledge_remix"
        except Exception:
            pass

    return result
