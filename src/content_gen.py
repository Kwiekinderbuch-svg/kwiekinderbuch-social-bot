# -*- coding: utf-8 -*-
"""
Erstellt Captions, Slide-Texte und Pinterest-SEO-Texte strikt aus brand_knowledge.json
und books.json (kein Erfinden neuer Fakten). Nutzt Google Gemini Free Tier mit
Abwechslung im persoenlichen Stil von Kevin & Jan und 100 % korrekter deutscher Grammatik.
"""
import base64
import json
import os
import random
import re
from typing import Any, Dict, List, Optional
import requests

from .knowledge import get_abc_sample, get_book_or_series, load_brand_knowledge
from .seasons import get_active_seasonal_event


def _strip_json_fences(raw: str) -> str:
    txt = (raw or "").strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt)
        txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def _call_gemini(prompt: str, image_path: Optional[str] = None, api_key: Optional[str] = None) -> Optional[str]:
    key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not key:
        print("[Gemini] Kein GEMINI_API_KEY gesetzt – nutze lokalen Vorlagen-Mix.")
        return None

    parts: List[Dict[str, Any]] = [{"text": prompt}]
    if image_path and os.path.exists(image_path):
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        ext = os.path.splitext(image_path)[1].lower()
        mime = "image/png" if ext == ".png" else "image/jpeg"
        parts.append({"inline_data": {"mime_type": mime, "data": b64}})

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"temperature": 0.55, "responseMimeType": "application/json"},
    }
    for model in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        try:
            r = requests.post(url, json=payload, timeout=35)
            if r.status_code == 200:
                data = r.json()
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                print(f"[Gemini] Erfolg mit Modell {model}.")
                return text
            print(f"[Gemini] {model} HTTP {r.status_code}: {r.text[:240]}")
        except Exception as e:
            print(f"[Gemini] {model} Fehler: {e}")
    return None


def _detect_visible_letter(image_path: Optional[str], user_note: str) -> Optional[str]:
    """Erkennt einen explizit im Hinweis oder auf dem Foto sichtbaren ABC-Buchstaben (A-Z)."""
    m = re.search(r"\b([A-ZÄÖÜ])\s+wie\b", user_note or "", flags=re.IGNORECASE)
    if m and m.group(1).upper() in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        return m.group(1).upper()
    if image_path and os.path.exists(image_path) and os.environ.get("GEMINI_API_KEY", "").strip():
        raw = _call_gemini(
            'Prüfe dieses Kinderbuch-Foto: Sieht man deutlich eine aufgeschlagene Buchseite wie "Q wie Qualle" oder "N wie Notarzt"? '
            'Antworte exakt als JSON: {"letter": "Q"} mit einem einzelnen Großbuchstaben A-Z, oder {"letter": ""} falls kein konkreter Buchstabe im Fokus steht.',
            image_path=image_path,
        )
        if raw:
            try:
                d = json.loads(_strip_json_fences(raw))
                if isinstance(d, list) and d:
                    d = d[0]
                lt = (d.get("letter") or "").strip().upper()
                if len(lt) == 1 and "A" <= lt <= "Z":
                    return lt
            except Exception:
                pass
    return None


def _book_label_grammatical(book_key: str, book: Optional[Dict[str, Any]] = None) -> str:
    if book_key == "tiere":
        return "Tier-ABC"
    if book_key == "berufe":
        return "Berufe-ABC"
    if book_key == "fahrzeuge":
        return "Fahrzeuge-ABC"
    if book and book.get("is_custom"):
        return f"Buch über {book.get('short_name', 'unser neues Thema')}"
    return "ABC-Kinderbuch"


def _pick_signoff(focus: str, kb: Dict[str, Any]) -> str:
    if focus == "story_kevin":
        return random.choice([
            "Euer Kevin ☺️",
            "Liebe Grüße, euer Kevin 💛",
            "Herzliche Grüße, Kevin 👋",
            "Bis bald, euer Kevin 📚",
        ])
    if focus == "story_jan":
        return random.choice([
            "Euer Jan ☺️",
            "Liebe Grüße, euer Jan 💛",
            "Herzliche Grüße, Jan 👋",
            "Bis bald, euer Jan 📚",
        ])
    opts = kb.get("voice_and_caption_rules", {}).get("signoff_options") or [
        "Euer Jan und Kevin ☺️",
        "Liebe Grüße, euer Jan & Kevin 💛",
        "Herzliche Grüße, Jan und Kevin 📚",
        "Alles Liebe, euer Jan & Kevin ✨",
    ]
    return random.choice(opts)


def _cta_for_book(book_key: str, book: Dict[str, Any], kb: Dict[str, Any]) -> str:
    if book.get("is_custom"):
        return f"👉 Wie gefällt euch unser neues Thema „{book['short_name']}“? Schreibt es in die Kommentare oder schaut über den Link in unserer Bio 🔗."
    cta_map = kb["voice_and_caption_rules"]["cta_templates"]
    return cta_map.get(book_key, cta_map["both"])


def _build_varied_fallback(
    book_key: str,
    focus: str,
    book: Dict[str, Any],
    abc_sample: Dict[str, str],
    kb: Dict[str, Any],
) -> Dict[str, Any]:
    label = _book_label_grammatical(book_key, book)
    cta = _cta_for_book(book_key, book, kb)
    hash_sets = kb["voice_and_caption_rules"]["hashtag_sets"]
    hashtags = hash_sets.get(book_key, hash_sets["general_books"])[:5]

    if focus == "grammar":
        badge = "Sprachförderung · K wie Kinderbuch"
        headline = "Warum Kinder unsere 3-Satz-Struktur lieben"
        subline = "Spielerisch Artikel, Pronomen und Plural entdecken"
        hash_key = "pedagogy_grammar"
        bodies = [
            (
                "Kinder lieben Wiederholung – auch in ihren Büchern. 📖✨\n\n"
                f"In unserem {label} folgt jede Seite einer ruhigen, immer gleichen 3-Satz-Struktur: "
                "erst der Artikel im Singular, dann das passende Pronomen und zum Schluss der Plural bzw. "
                "der Arbeitsort. So wissen kleine Entdecker sofort, was sie erwartet, und bekommen ganz "
                "nebenbei ein Gefühl für Sprache."
            ),
            (
                "Hi ihr Lieben 💛\n\n"
                "oft werden wir gefragt, warum wir unsere Texte bewusst so klar aufbauen: "
                "Lesenlernen darf sich für kleine Weltentdecker nicht nach Schule anfühlen. "
                f"Durch feste Sätze und große Buchstaben in „{book['title']}“ gewinnen Kinder "
                "Sicherheit beim Mitsprechen und Entdecken."
            ),
        ]
    elif focus == "book_launch":
        badge = f"Neue Buchvorstellung · Band {book.get('band', '1')}"
        headline = f"Darf ich vorstellen: {book.get('short_name', 'Unser ABC')}-Buch"
        subline = f"Von A bis Z entdecken – ab sofort für {book.get('price_eur', '11,99 €')}"
        hash_key = book_key if book_key in hash_sets else "general_books"
        bodies = [
            (
                f"Vorhang auf für unser {label}! 🎉📖\n\n"
                f"Heute stellen wir euch „{book['title']}“ ganz genau vor: Auf 26 liebevoll gestalteten "
                "Buchstaben-Seiten verbinden wir große Buchstaben, farbenfrohe Bilder und unsere bewährte "
                f"3-Satz-Struktur mit kleinen Mitmach-Fragen. Perfekt für gemeinsame Vorlesemomente ({book.get('price_eur', '11,99 €')} bei Amazon)."
            ),
            (
                f"Ihr möchtet sehen, was in „{book['title']}“ steckt? ✨📚\n\n"
                "Links beginnt jeder Buchstabe ruhig mit drei klaren Sätzen und einer Frage zum Mitraten – "
                "rechts wartet das passende Bild dazu. So lernen kleine Weltentdecker spielerisch neue Wörter "
                f"und erste Grammatik kennen – ganz ohne Schulgefühl."
            ),
        ]
    elif focus == "wip":
        badge = "Work in Progress · Hinter den Kulissen"
        headline = "So entsteht unser Kinderbuch"
        subline = "Von der ersten Buchstaben-Idee bis zur fertigen Seite"
        hash_key = "founders_story"
        bodies = [
            (
                "Blick hinter die Kulissen bei K wie Kinderbuch! 🛠️📖\n\n"
                "Viele fragen uns, wie eine einzelne Seite eigentlich entsteht: Zuerst suchen wir passende "
                "Begriffe für A bis Z, prüfen dann die feste 3-Satz-Struktur (Artikel, Pronomen, Plural/Ort), "
                "bauen farbenfrohe Illustrationen ein und testen jede fertige Seite gemeinsam mit Kindern. "
                "Welchen Buchstaben oder welches Wort sollten wir als Nächstes zeigen?"
            ),
            (
                "Work in Progress bei uns am Schreibtisch ✨✏️\n\n"
                "Vom ersten Entwurf bis zum fertigen Taschenbuch steckt in jeder Doppelseite ganz viel "
                "Tüftelei: große Buchstaben für Kinderaugen, klare Bildsprache und eine Mitmach-Frage zum "
                "gemeinsamen Überlegen. Mögt ihr solche Einblicke in unsere Buch-Erstellung?"
            ),
        ]
    elif focus == "story_kevin":
        kev = kb.get("founders_individual", {}).get("kevin", {})
        badge = "Autoren-Vorstellung · Kevin"
        headline = "Hallo, ich bin Kevin!"
        subline = "Kfz-Mechatroniker, Ingenieur & Kopf hinter der Struktur"
        hash_key = "founders_story"
        bodies = [
            (
                "Hi ihr Lieben, heute stelle ich mich mal allein vor: Ich bin Kevin! 👋📚\n\n"
                f"{kev.get('bio', '')} Was Technik und Kinderbücher gemeinsam haben? Ich liebe es, Dinge "
                "verständlich zu strukturieren – und genau daraus entstand unsere klare 3-Satz-Regel."
            ),
            (
                "Wir sind keine typischen Kinderbuchautoren 😉🛠️\n\n"
                "Ich bin Kevin, gelernter Kfz-Mechatroniker und Ingenieur – und mit meinem Kumpel Jan "
                "mache ich Kinderbücher mit Herz. Beim Spazierengehen mit Lucie und Skadi sammeln wir "
                "neue Ideen für kleine Weltentdecker. Habt ihr schon unser Buch entdeckt?"
            ),
        ]
    elif focus == "story_jan":
        jan = kb.get("founders_individual", {}).get("jan", {})
        badge = "Autoren-Vorstellung · Jan"
        headline = "Hallo, ich bin Jan!"
        subline = "Frischgebackener Papa, Ingenieur & Ideenfinder"
        hash_key = "founders_story"
        bodies = [
            (
                "Hallo ihr Lieben, heute gibt es eine kleine Einzelvorstellung von mir: Ich bin Jan! 👋💛\n\n"
                f"{jan.get('bio', '')} Unser Ziel war ein Buch, bei dem Eltern und Kinder gemeinsam staunen, "
                "lachen und ganz nebenbei Buchstaben entdecken."
            ),
            (
                "Als Papa habe ich mich gefragt: Wie zeige ich meinem Kind die Welt? 🌍📖\n\n"
                "Ich bin Jan – Kfz-Mechatroniker, Ingenieur und frischgebackener Papa. Im Urlaub mit Kevin "
                "entstand aus genau dieser Frage die Idee zu K wie Kinderbuch. Heute halten wir unsere "
                "eigenen Bücher in den Händen!"
            ),
        ]
    elif focus == "story":
        badge = "Über die Autoren · Kevin & Jan"
        headline = "Zwei Freunde schreiben Kinderbücher"
        subline = "Wie im Urlaub die Idee zu K wie Kinderbuch entstand"
        hash_key = "founders_story"
        bodies = [
            (
                "Wer steht eigentlich hinter K wie Kinderbuch? 👋📚\n\n"
                "Wir sind Kevin und Jan – beide Anfang 30, gelernte Kfz-Mechatroniker und Ingenieure. "
                "Als Jan Papa wurde, entstand im gemeinsamen Urlaub die Idee zu einer eigenen ABC-Reihe: "
                "große Buchstaben, liebevolle Bilder, eine klare Struktur und kleine Mitmach-Fragen für "
                "kleine Weltentdecker."
            ),
            (
                "Hallo ihr Lieben 😊\n\n"
                "unsere Geschichten sammeln wir meistens draußen bei langen Spaziergängen mit unseren "
                "Hündinnen Lucie und Skadi. Unser Ziel war von Anfang an ein Buch, das beim Vorlesen "
                "richtig Spaß macht und Eltern wie Kindern gemeinsame Entdeckermomente schenkt."
            ),
        ]
    elif focus == "buy":
        badge = f"Band {book.get('band', '')} · {book.get('price_eur', '11,99 €')}"
        headline = f"Unser {label} spielerisch entdecken"
        subline = "Große Buchstaben, bunte Bilder und Mitmach-Fragen"
        hash_key = book_key if book_key in hash_sets else "general_books"
        bodies = [
            (
                "Hi ihr Lieben 💛📚\n\n"
                f"ihr sucht ein liebevolles Vorlesebuch für kleine Entdecker? "
                f"In „{book['title']}“ erwarten euch 26 bunte Seiten von A bis Z – mit klaren "
                "Wörtern, leicht verständlichen Sätzen und Fragen zum gemeinsamen Überlegen."
            ),
            (
                "A bis Z – so macht Vorlesen richtig Freude! 🌟\n\n"
                f"Mit „{book['title']}“ trainieren Kinder spielerisch Buchstaben, neue Begriffe und "
                "erste grammatische Grundlagen – ideal für gemütliche Vorlesestunden zu Hause oder im Kindergarten."
            ),
        ]
    else:  # peek
        badge = f"{label} · Blick ins Buch"
        headline = f"{abc_sample['letter']} wie {abc_sample['word']} entdecken"
        subline = "Mit bunten Illustrationen und eigener Mitmach-Frage"
        hash_key = book_key if book_key in hash_sets else "general_books"
        bodies = [
            (
                f"Hi ihr Lieben 💛📚 heute nehmen wir euch kurz mit in unser {label}!\n\n"
                f"Auf den Buchseiten verbinden wir große, gut erkennbare Buchstaben mit bunten "
                f"Illustrationen und kurzen Sätzen zum Mitsprechen – zum Beispiel bei „{abc_sample['letter']} wie {abc_sample['word']}“. "
                "Welcher Buchstabe oder welches Wort gefällt euren Kindern am besten?"
            ),
            (
                f"Hallo ihr Lieben, Lust auf einen kleinen Blick in „{book['title']}“? 📖✨\n\n"
                "Links findet ihr immer den großen Buchstaben mit drei klar aufgebauten Sätzen – rechts "
                "wartet die passende Illustration mit einer kleinen Frage zum Entdecken und Zählen. "
                "Was ist euch beim gemeinsamen Vorlesen besonders wichtig?"
            ),
        ]

    hashtags = hash_sets.get(hash_key, hash_sets["general_books"])[:5]
    season = get_active_seasonal_event()
    season_line = ""
    if season:
        season_line = f"\n\n🎁 {season['caption_hint']}"
        if season.get("hashtag") and season["hashtag"] not in hashtags:
            hashtags = hashtags[:4] + [season["hashtag"]]
        if focus == "buy":
            badge = season["badge_hint"]

    chosen_body = random.choice(bodies)
    signoff = _pick_signoff(focus, kb)
    ig_caption = f"{chosen_body}{season_line}\n\n{cta}\n{signoff}\n\n{' '.join(hashtags)}"

    return {
        "badge": badge,
        "headline": headline,
        "subline": subline,
        "ig_caption": ig_caption,
        "pin_title": f"{book['title']} | Spielerisch ABC lernen ({book.get('price_eur', '11,99 €')})",
        "pin_description": (
            f"Spielerisch das Alphabet, neue Wörter und erste Grammatik (Artikel, Pronomen, Singular & Plural) "
            f"entdecken – mit großen Buchstaben, bunten Illustrationen und Mitmach-Fragen. "
            f"Ideal für kleine Entdecker, Kindergarten und Vorschule. Jetzt bei Amazon ansehen!"
        ),
        "pin_bullets": [
            "Große Buchstaben & bunte Bilder",
            "Gleichbleibende 3-Satz-Grammatik",
            "Mitmach-Fragen zum Entdecken",
        ],
        "abc_sample": abc_sample,
        "source": "deterministic_knowledge",
    }


def build_post_copy(
    book_key: str,
    focus: str,
    user_note: str = "",
    image_path: Optional[str] = None,
    letter_hint: Optional[str] = None,
    custom_topic: str = "",
) -> Dict[str, Any]:
    """
    Erzeugt Slide-Headlines, persoenliche Instagram-Caption und Pinterest-SEO-Text
    ausschliesslich aus der verifizierten Wissensbasis.
    """
    kb = load_brand_knowledge()
    book = get_book_or_series(book_key, custom_topic=custom_topic)
    detected_letter = letter_hint or _detect_visible_letter(image_path, user_note)
    abc_sample = get_abc_sample(book_key, detected_letter, custom_topic=custom_topic)
    season = get_active_seasonal_event()

    result = _build_varied_fallback(book_key, focus, book, abc_sample, kb)
    cta = _cta_for_book(book_key, book, kb)
    chosen_signoff = _pick_signoff(focus, kb)
    hash_sets = kb["voice_and_caption_rules"]["hashtag_sets"]
    hashtags = hash_sets.get(book_key, hash_sets["general_books"])[:5]
    if season and season.get("hashtag") and season["hashtag"] not in hashtags:
        hashtags = hashtags[:4] + [season["hashtag"]]
    sample_captions = kb["voice_and_caption_rules"].get("example_captions", [])
    chosen_examples = random.sample(sample_captions, min(3, len(sample_captions))) if sample_captions else []
    season_prompt_block = (
        f"- Aktueller Saison-/Feiertags-Anlass (ca. 1–2 Wochen vorher): {season['name']} -> {season['caption_hint']} (baue das dezent & warm als Geschenk-/Vorlese-Impuls ein, ohne werblich zu klingen)."
        if season
        else "- Aktueller Saison-Anlass: keiner"
    )

    focus_guidance = {
        "book_launch": "Fokus NEUE BUCHVORSTELLUNG: Stelle genau dieses Buch begeisternd, herzlich und greifbar vor (Aufbau: Titel/Thema, Doppelseiten-Prinzip links 3 Sätze + rechts Bild + Mitmach-Frage, Preis 11,99 €, klare Einladung zum Kommentieren).",
        "wip": "Fokus WORK IN PROGRESS: Nimm die Follower authentisch mit hinter die Kulissen (1. Idee & Wortwahl -> 2. 3-Satz-Struktur & Mitmach-Frage -> 3. Illustration & Seitenlayout -> 4. Probedruck & Kinder-Check). Stelle am Ende eine Frage zur Entstehung.",
        "story_kevin": f"Fokus EINZELVORSTELLUNG KEVIN: Schreibe in der Ich-Perspektive als Kevin Müllerschön (und erwähne kurz Kumpel Jan): {json.dumps(kb.get('founders_individual', {}).get('kevin', {}), ensure_ascii=False)}",
        "story_jan": f"Fokus EINZELVORSTELLUNG JAN: Schreibe in der Ich-Perspektive als Jan Frenz (und erwähne kurz Kumpel Kevin): {json.dumps(kb.get('founders_individual', {}).get('jan', {}), ensure_ascii=False)}",
    }.get(focus, f"Gewählter Fokus: {focus}")

    gemini_prompt = f"""Du bist Jan und Kevin vom Kinderbuch-Projekt „K wie Kinderbuch“ und schreibst einen neuen Instagram- & Pinterest-Beitrag.

STRENGE REGELN:
1. DEUTSCHE RECHTSCHREIBUNG & GRAMMATIK ZU 100 % KORREKT:
   - Prüfe jeden Satz penibel auf Kasus (z. B. "mit Tieren", "mit Berufen", "mit Fahrzeugen", "unser Tier-ABC", "unser Fahrzeuge-ABC" – NIEMALS "mit Tiere" oder "mit Fahrzeuge"), Groß-/Kleinschreibung, Kommasetzung und flüssige Sätze.
   - Verwende bei der Grußformel am Ende NIEMALS „Eure Jan und Kevin“ oder „Eure Kevin und Jan“, sondern z. B. genau diese variierende Grußformel: „{chosen_signoff}“.
2. NICHTS NEUES ERFINDEN & KEINE ALTERSEMPFEHLUNG:
   - Erfinde keine neuen Buchfakten, keine anderen Preise als {book.get('price_eur', '11,99 €')} und keine Rabatte.
   - Nenne KEINE Altersangaben (kein „ab 3 Jahren“, kein „3–7 Jahre“); schreibe stattdessen z. B. „kleine Weltentdecker“ oder „Kindergarten & Vorschule“.
3. PERSÖNLICHER STIL AUS VORHANDENEN BESCHREIBUNGEN:
   - Nimm dir echte Formulierungen, Tonfall und Satzbausteine aus euren bisherigen Instagram-Captions als Vorbild, aber formuliere daraus eine eigenständige, abwechslungsreiche, warme Caption (nicht einfach die immer gleiche Standard-Aufzählung kopieren!).
   - Schreibe bei Einzelvorstellung (story_kevin / story_jan) authentisch in der Ich-Form des jeweiligen Autors (z. B. signiert mit „{chosen_signoff}“), sonst herzlich in der Wir-Perspektive („{chosen_signoff}“).
   - Wenn ein Foto mitgesendet wurde, geh kurz natürlich auf das sichtbare Motiv (z. B. Buchseite, Entwurf, Autoren-Foto, Kinderhände) ein – ohne etwas hinzuzudichten.

VERIFIZIERTE WISSENSBASIS:
- Beworbenes Buch / Thema: {book['title']} | Preis: {book.get('price_eur', '11,99 €')} | DM-Keyword: {book.get('dm_keyword', 'TIERE')}
- Autoren-Story: {kb['brand']['origin_story']}
- Autoren einzeln: {json.dumps(kb.get('founders_individual', {}), ensure_ascii=False)}
- Buch-Erstellung (WIP): {json.dumps(kb.get('wip_process', {}), ensure_ascii=False)}
- Pädagogik: {json.dumps(kb['pedagogy'], ensure_ascii=False)}
- Buchseiten-Beispiel: {json.dumps(abc_sample, ensure_ascii=False)}
{season_prompt_block}
- Echte bisherige Instagram-Captions von euch (Stil-Vorbild): {json.dumps(chosen_examples, ensure_ascii=False)}
- Thema-Anweisung: {focus_guidance}
- Hinweis von Kevin: {user_note or 'keiner'}

FORMATVORGABEN:
- CTA in der Instagram-Caption muss dieses Kommentar-Stichwort / CTA enthalten: {cta}
- Am Ende der Instagram-Caption genau 5 passende deutsche Hashtags (Vorschlag: {json.dumps(hashtags, ensure_ascii=False)}).

Gib ausschließlich ein gültiges JSON-Objekt mit genau diesen Feldern zurück:
{{
  "badge": "kurzes 3-5 Wörter Badge für die Bildkarte (fehlerfreies Deutsch)",
  "headline": "knackige Headline max 7 Wörter für Slide 1 / Pin (fehlerfreies Deutsch)",
  "subline": "kurzer Untertitel max 11 Wörter für Slide 1 (fehlerfreies Deutsch)",
  "ig_caption": "persönliche, abwechslungsreiche Instagram-Caption im Jan-&-Kevin-Stil inkl. CTA, variierter Grußformel ({chosen_signoff}) und genau 5 Hashtags",
  "pin_title": "SEO-starker Pinterest-Titel max 95 Zeichen",
  "pin_description": "Pinterest-Beschreibung max 320 Zeichen für Eltern/Kitas",
  "pin_bullets": ["Punkt 1 (max 5 Wörter)", "Punkt 2 (max 5 Wörter)", "Punkt 3 (max 5 Wörter)"]
}}"""

    raw = _call_gemini(gemini_prompt, image_path=image_path)
    if raw:
        try:
            cleaned = _strip_json_fences(raw)
            parsed = json.loads(cleaned)
            if isinstance(parsed, list) and parsed:
                parsed = parsed[0]
            if isinstance(parsed, dict):
                for k in ["badge", "headline", "subline", "ig_caption", "pin_title", "pin_description", "pin_bullets"]:
                    if parsed.get(k):
                        result[k] = parsed[k]
                # Sicherheitskorrektur fuer "Eure" -> "Euer"
                result["ig_caption"] = re.sub(
                    r"\bEure\s+(Kevin\s+und\s+Jan|Jan\s+und\s+Kevin)\b",
                    "Euer Jan und Kevin",
                    result.get("ig_caption", ""),
                    flags=re.IGNORECASE,
                )
                dm_kw = (book.get("dm_keyword") or "").lower()
                cap_low = (result.get("ig_caption") or "").lower()
                if not book.get("is_custom") and (
                    ("tiere" in dm_kw and "tiere" not in cap_low)
                    or ("berufe" in dm_kw and "berufe" not in cap_low)
                    or ("fahrzeuge" in dm_kw and "fahrzeuge" not in cap_low)
                ):
                    result["ig_caption"] = f"{result['ig_caption'].rstrip()}\n\n{cta}"
                result["source"] = "gemini_knowledge_remix"
        except Exception as e:
            print(f"[Gemini] JSON-Parsing fehlgeschlagen: {e} | raw={raw[:200]}")

    return result
