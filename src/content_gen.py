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


def _call_gemini(
    prompt: str,
    image_path: Optional[str] = None,
    api_key: Optional[str] = None,
    image_paths: Optional[List[str]] = None,
) -> Optional[str]:
    key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not key:
        print("[Gemini] Kein GEMINI_API_KEY gesetzt – nutze lokalen Vorlagen-Mix.")
        return None

    parts: List[Dict[str, Any]] = [{"text": prompt}]
    imgs = list(image_paths or [])
    if image_path and image_path not in imgs:
        imgs.insert(0, image_path)
    for ip in imgs[:3]:
        if ip and os.path.exists(ip):
            with open(ip, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            ext = os.path.splitext(ip)[1].lower()
            mime = "image/png" if ext == ".png" else "image/jpeg"
            parts.append({"inline_data": {"mime_type": mime, "data": b64}})

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"temperature": 0.45, "responseMimeType": "application/json"},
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


def _detect_visible_letter(
    image_path: Optional[str],
    user_note: str,
    book_key: str = "tiere",
    kb: Optional[Dict[str, Any]] = None,
    extra_images: Optional[List[str]] = None,
) -> Optional[str]:
    """
    Erkennt den wirklich im Bild/Video/Hinweis gezeigten Buchstaben (A-Z) per
    Hinweis-Text, Dateinamen-Abgleich UND geschlossener A-Z-Gemini-Analyse (auch gedreht/überkopf).
    """
    kb = kb or load_brand_knowledge()
    books_content = kb.get("books_content", {})
    abc_map = books_content.get(book_key) or {}
    # Bei 'both' alle Live-Buecher durchsuchen
    search_maps = [abc_map] if abc_map else [books_content.get(k, {}) for k in ("tiere", "berufe", "fahrzeuge")]

    # 1. Expliziter Hinweis wie "L wie Lastkraftwagen" oder exaktes Wort in user_note
    note_low = (user_note or "").lower()
    m = re.search(r"\b([A-ZÄÖÜ])\s+wie\b", user_note or "", flags=re.IGNORECASE)
    if m and m.group(1).upper() in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        return m.group(1).upper()
    for amap in search_maps:
        for ltr, pair in amap.items():
            w = (pair[0] if pair else "").lower()
            if w and len(w) >= 3 and re.search(rf"\b{re.escape(w)}\b", note_low):
                return ltr

    # 2. Alle Bilder pruefen (erst Dateinamen, dann Gemini Vision mit A-Z-Liste!)
    all_imgs = [p for p in ([image_path] + list(extra_images or [])) if p and os.path.exists(p)]
    for ip in all_imgs:
        bname = os.path.basename(ip).lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
        for amap in search_maps:
            for ltr, pair in amap.items():
                w = (pair[0] if pair else "").lower()
                w_ascii = w.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
                if w_ascii and len(w_ascii) >= 3 and (w_ascii in bname or w in bname):
                    return ltr
        # Zusatz-Kuerzel fuer kurzes Dateinamen-Matching
        if "polizei" in bname and "P" in abc_map:
            return "P"
        if "loewe" in bname and "L" in abc_map:
            return "L"

    if all_imgs and os.environ.get("GEMINI_API_KEY", "").strip():
        word_list_str = ", ".join(f"{l}={pair[0]}" for l, pair in sorted(abc_map.items()) if pair) if abc_map else "A-Z Kinderbuch-Motive"
        prompt = (
            "Prüfe diese Kinderbuch-Bilder/Video-Frames SEHR GENAU (auch falls Seiten auf dem Kopf stehen oder 90° gedreht sind!).\n"
            f"Welche konkrete aufgeschlagene Buchseite ('X wie ...') ODER welches eindeutige Einzel-Motiv aus diesem Buch ist sichtbar?\n"
            f"Bekannte Seiten dieses Buchs: [{word_list_str}]\n\n"
            "WICHTIG: Rate NICHT! Wenn eindeutig z. B. 'L wie Lastkraftwagen' oder 'B wie Bagger' sichtbar ist, gib exakt diesen Buchstaben zurück. "
            "Wenn NUR ein geschlossenes Buchcover mit mehreren Motiven oder nur Personen ohne einzelne Seite sichtbar sind, gib {\"letter\": \"\"} zurück.\n"
            "Antworte exakt als JSON: {\"letter\": \"L\", \"seen_text\": \"L wie Lastkraftwagen\"} oder {\"letter\": \"\", \"seen_text\": \"\"}."
        )
        raw = _call_gemini(prompt, image_paths=all_imgs[:3])
        if raw:
            try:
                d = json.loads(_strip_json_fences(raw))
                if isinstance(d, list) and d:
                    d = d[0]
                lt = (d.get("letter") or "").strip().upper()
                if len(lt) == 1 and "A" <= lt <= "Z":
                    print(f"[Vision Page-Match] Erkannt: {lt} ({d.get('seen_text', '')})")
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
        badge = "Vorlesetipp · K wie Kinderbuch"
        headline = random.choice([
            "Warum 3 kurze Sätze beim Vorlesen Wunder wirken",
            "Spielend sprechen lernen – ganz ohne Druck",
            "Warum Kinder ruhige Wiederholung lieben",
        ])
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
        band_raw = str(book.get("band") or "").strip()
        badge = f"NEUERSCHEINUNG · BAND {band_raw}" if band_raw.isdigit() else "NEUERSCHEINUNG · NEUES BUCH"
        launch_hooks = {
            "tiere": [
                "Neu erschienen: Unser Tiere-ABC!",
                "Endlich da: Das neue Tiere-Buch!",
            ],
            "berufe": [
                "Neu erschienen: Unser Berufe-ABC!",
                "Endlich da: Das neue Berufe-Buch!",
            ],
            "fahrzeuge": [
                "Neu erschienen: Unser Fahrzeuge-ABC!",
                "Endlich da: Das neue Fahrzeuge-Buch!",
            ],
        }
        headline = random.choice(
            launch_hooks.get(book_key)
            or [
                f"Neu erschienen: Unser {book.get('short_name', 'ABC')}-Buch!",
                f"Endlich da: Das neue {book.get('short_name', 'ABC')}-Buch!",
            ]
        )
        subline = "Unser neues Buch · 52 ABC-Seiten zum Entdecken"
        hash_key = book_key if book_key in hash_sets else "general_books"
        bodies = [
            (
                f"Vorhang auf für unser {label}! 🎉📖\n\n"
                f"Heute stellen wir euch „{book['title']}“ ganz genau vor: Auf 52 ABC-Seiten "
                "(26 Buchstabenseiten & 26 bunte Bildseiten) verbinden wir große Buchstaben, "
                f"klare Bilder und unsere bewährte 3-Satz-Struktur mit Mitmach-Fragen ({book.get('price_eur', '11,99 €')} bei Amazon)."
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
        badge = f"Band {book.get('band', '')} · Geschenk-Tipp" if book.get("band") else "Geschenk-Tipp"
        headline = random.choice([
            "Kleine Geschenkidee für echte Vorlesemomente",
            f"Das {label} als liebevolles Mitbringsel",
            "Ein Buch zum Mitraten, Zählen & Staunen",
        ])
        subline = "Große Buchstaben, bunte Bilder und Mitmach-Fragen"
        hash_key = book_key if book_key in hash_sets else "general_books"
        bodies = [
            (
                "Hi ihr Lieben 💛📚\n\n"
                f"ihr sucht ein liebevolles Vorlesebuch für kleine Entdecker? "
                f"In „{book['title']}“ erwarten euch 52 ABC-Seiten (26 Buchstabenseiten & 26 Bildseiten) – mit klaren "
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
        headline = (
            random.choice([
                f"Erkennt dein Kind {abc_sample['letter']} wie {abc_sample['word']} sofort?",
                f"Rätsel-Moment: {abc_sample['letter']} wie {abc_sample['word']}",
            ])
            if abc_sample.get("is_page_matched")
            else random.choice([
                "Welches Motiv entdeckt ihr als Erstes?",
                f"Ein Blick in unser {label}!",
            ])
        )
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
        "pin_title": f"{book['title']} | Spielerisch ABC lernen",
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
    extra_images: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Erzeugt Slide-Headlines, persoenliche Instagram-Caption und Pinterest-SEO-Text
    ausschliesslich aus der verifizierten Wissensbasis.
    """
    kb = load_brand_knowledge()
    book = get_book_or_series(book_key, custom_topic=custom_topic)
    detected_letter = letter_hint or _detect_visible_letter(
        image_path, user_note, book_key=book_key, kb=kb, extra_images=extra_images
    )
    abc_sample = get_abc_sample(book_key, detected_letter, custom_topic=custom_topic)
    abc_sample["is_page_matched"] = bool(detected_letter)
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
        "book_launch": "Fokus NEUE BUCHVORSTELLUNG (BUCH-NEUVERÖFFENTLICHUNG): Es MUSS auf den ersten Blick erkennbar sein, dass dieses Buch GANZ NEU erschienen ist! Schreibe in 'badge' zwingend 'NEUERSCHEINUNG' (z. B. 'NEUERSCHEINUNG · BAND 3') und mache auch in 'headline' sofort klar, dass ein neues Buch veröffentlicht wurde (z. B. 'Neu erschienen: Unser Fahrzeuge-ABC!' oder 'Endlich da: Unser neues Kinderbuch!'). Erkläre in der Caption herzlich das Konzept (52 ABC-Seiten, 3-Satz-Prinzip + Mitmach-Frage), den Preis 11,99 € (nur in der Caption!) und lade zum Kommentieren ein.",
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
   - Wichtig zur Seitenanzahl: Jedes Buch hat 52 ABC-Seiten (26 Buchstabenseiten A–Z + 26 passende Bildseiten) – schreibe NIEMALS „26 Seiten“.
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
- SEITEN-TREUE (EXTREM WICHTIG!): {"Auf dem Foto/Video ist GENAU die Seite '" + abc_sample['letter'] + " wie " + abc_sample['word'] + "' zu sehen! Wenn du eine Buchseite nennst, nenne AUSSCHLIESSLICH '" + abc_sample['letter'] + " wie " + abc_sample['word'] + "' – NIEMALS einen anderen Buchstaben!" if detected_letter else "Auf dem Bild ist keine einzelne spezifische Buchseite eindeutig im Fokus – nenne in der Caption daher KEINE zufällige Einzelseite (wie Q wie Quad oder L wie Löwe), sondern bleibe beim Gesamtkonzept (A bis Z)!"}
{season_prompt_block}
- Echte bisherige Instagram-Captions von euch (Stil-Vorbild): {json.dumps(chosen_examples, ensure_ascii=False)}
- Thema-Anweisung: {focus_guidance}
- Hinweis von Kevin: {user_note or 'keiner'}

4. REICHWEITEN-HOOKS FÜR ELTERN, GROSSELTERN & KITAS:
   - Die `headline` auf Bild 1 muss sofort neugierig machen, einen konkreten Alltagsnutzen zeigen oder zum Speichern/Swipen anregen (z. B. „Warum stehen hier 3 Sätze?“, „So lernen Zug-Fans Artikel!“, Vorlesen am Abend) – VERMEIDE flaches Eigenlob wie „Dieses Buch liebt jedes Kind!“ oder „Das beste Kinderbuch!“. Bei Fokus 'book_launch' MUSS zusätzlich sofort sichtbar sein, dass ein brandneues Buch erschienen ist (z. B. „Neu erschienen: Unser Fahrzeuge-ABC!“ oder „Endlich da: Das neue Tiere-Buch!“).
   - Verwende als `cta` eine echte Frage an Eltern/Großeltern + eine Einladung zum Speichern (z. B. für die nächste Geschenkidee) + Bio-Link-Hinweis (kein „Wir senden automatisch per DM“ versprechen!).

FORMATVORGABEN:
- CTA in der Instagram-Caption muss dieses Kommentar-Stichwort / CTA enthalten: {cta}
- Am Ende der Instagram-Caption genau 5 passende deutsche Hashtags (Vorschlag: {json.dumps(hashtags, ensure_ascii=False)}).
- WICHTIG FÜR DIE BILDTEXTE (`badge`, `headline`, `subline`, `pin_title`): Nenne darin KEINEN Preis / keinen €-Betrag (der Preis gehört nur bei Bedarf in die `ig_caption`, nie aufs Bild selbst).

Gib ausschließlich ein gültiges JSON-Objekt mit genau diesen Feldern zurück:
{{
  "badge": "kurzes 3-5 Wörter Badge für die Bildkarte (fehlerfreies Deutsch, ohne Preis)",
  "headline": "knackige Headline max 7 Wörter für Slide 1 / Pin (fehlerfreies Deutsch, ohne Preis)",
  "subline": "kurzer Untertitel max 11 Wörter für Slide 1 (fehlerfreies Deutsch, ohne Preis)",
  "ig_caption": "persönliche, abwechslungsreiche Instagram-Caption im Jan-&-Kevin-Stil inkl. CTA, variierter Grußformel ({chosen_signoff}) und genau 5 Hashtags",
  "pin_title": "SEO-starker Pinterest-Titel max 95 Zeichen (ohne Preis)",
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
