# -*- coding: utf-8 -*-
"""
Erstellt config/brand_knowledge.json und optimierte Marken-Assets
rein lesend aus dem iCloud-Projektlaufwerk (dort wird nichts veraendert).
"""
import json
import os
from PIL import Image

ICLOUD_ROOT = r"D:\iCloudDrive\01_Projekt_Buch\01_KwieKinderbuch"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def save_resized(src: str, dst: str, max_px: int = 900, fmt: str = "JPEG", quality: int = 88) -> None:
    im = Image.open(src)
    im.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
    if fmt == "JPEG":
        im = im.convert("RGB")
        im.save(dst, fmt, quality=quality, optimize=True)
    else:
        im.save(dst, fmt, optimize=True)
    print(f"Saved {dst} ({os.path.getsize(dst)} bytes)")


def main() -> None:
    assets_dir = os.path.join(REPO_ROOT, "assets")
    os.makedirs(assets_dir, exist_ok=True)

    save_resized(
        os.path.join(ICLOUD_ROOT, r"03_Programm\bilder\Tiere\cover.png"),
        os.path.join(assets_dir, "cover_tiere.jpg"),
        900,
        "JPEG",
    )
    save_resized(
        os.path.join(ICLOUD_ROOT, r"03_Programm\bilder\Berufe_Buch1\cover.png"),
        os.path.join(assets_dir, "cover_berufe.jpg"),
        900,
        "JPEG",
    )
    save_resized(
        os.path.join(ICLOUD_ROOT, r"04_LOGO_QR-Code\KINDERBUCH LOGO transparent.png"),
        os.path.join(assets_dir, "logo_transparent.png"),
        600,
        "PNG",
    )
    save_resized(
        os.path.join(ICLOUD_ROOT, r"02_Marketing\Vorstellung\8d508603-fa18-4b92-94a0-21177bd612ae.png"),
        os.path.join(assets_dir, "founders_cutout.png"),
        900,
        "PNG",
    )

    with open(os.path.join(ICLOUD_ROOT, r"03_Programm\texte\Tiere__de.json"), "r", encoding="utf-8") as f:
        tiere = json.load(f)
    with open(os.path.join(ICLOUD_ROOT, r"03_Programm\texte\Berufe__de.json"), "r", encoding="utf-8") as f:
        berufe = json.load(f)

    knowledge = {
        "brand": {
            "name": "K wie Kinderbuch",
            "tagline": "Kinderbücher mit Herz",
            "authors": "Kevin und Jan",
            "authors_full": "Kevin Müllerschön & Jan Frenz",
            "instagram": "@k_wie_kinderbuch",
            "pinterest": "@kwiekinderbuch",
            "email": "kwiekinderbuch@gmx.de",
            "target_age": "ca. 3–7 Jahre (Kindergarten & Vorschule)",
            "origin_story": (
                "Kevin und Jan (beide Anfang 30, gelernte Kfz-Mechatroniker und Ingenieure in der "
                "Automobilindustrie) sind seit ihrer Ausbildung unzertrennliche Freunde. Mit ihren "
                "Hündinnen Lucie und Skadi sammeln sie auf Spaziergängen Geschichten. Als Jan Papa "
                "wurde, entstand im gemeinsamen Kroatien-Urlaub die Idee für eine eigene ABC-Kinderbuchreihe."
            ),
        },
        "pedagogy": {
            "core_pillars": [
                "Große farbige Buchstaben – gut erkennbar für kleine Kinderaugen",
                "Farbenfrohe, klare Illustrationen – Wort und Bild gehören immer zusammen",
                "Gleichbleibende 3-Satz-Struktur – gibt Kindern Sicherheit beim Lesen und Vorlesen",
                "Mitmach-Frage bzw. Zählaufgabe auf der Seite – Lesen, Denken und Sprechen verbinden",
                "Wiederkehrender Aufbau als Reihe – verschiedene Themen von A bis Z entdecken",
            ],
            "three_sentence_rule_tiere": [
                "Satz 1: Artikel (der/die/das) + Tier im Singular + einfache Beschreibung",
                "Satz 2: Pronomen (er/sie/es oder sein/ihr) + weitere Eigenschaft",
                "Satz 3: Tier im Plural + Besonderheit",
            ],
            "three_sentence_rule_berufe": [
                "Satz 1: Beruf im Plural + typische Tätigkeit",
                "Satz 2: Pronomen (Sie) + weitere Beschreibung",
                "Satz 3: Arbeitsort, an dem der Beruf ausgeübt wird",
            ],
            "goal": (
                "Kindern Sicherheit beim Entdecken geben und spielerisch erste Sprach- und "
                "Grammatikgrundlagen (Artikel, Pronomen, Singular/Plural) wecken – ohne dass es sich nach Schule anfühlt."
            ),
        },
        "visual_style": {
            "palette": {
                "flyer_mint": "#5DA89F",
                "flyer_mint_light": "#E9F4F2",
                "cream_bg": "#FAF3E3",
                "soft_yellow": "#FBE99D",
                "card_white": "#FFFFFF",
                "text_dark": "#1F3A37",
                "text_muted": "#55706D",
            },
            "layout_notes": [
                "Warme Creme- (#FAF3E3) und Flyer-Mint-Töne (#5DA89F) mit Sanftgelb-Akzenten (#FBE99D)",
                "Abgerundete weiße Karten für echte Fotos oder Buchseiten",
                "Große, gut lesbare Überschrift + Logo von K wie Kinderbuch",
                "Instagram Feed/Karussell in 4:5 (1080x1350 px), Pinterest Pin in 2:3 (1000x1500 px)",
            ],
        },
        "voice_and_caption_rules": {
            "greeting_options": ["Hi ihr Lieben,", "Hallo ihr Lieben,", "Hi ihr Lieben 💛📚"],
            "pronouns": "Wir-Perspektive (wir/uns, signiert mit 'Eure Kevin und Jan'), Leser mit 'ihr'/'euer' ansprechen",
            "tone": "Herzlich, nahbar, authentisch, bodenständig, eltern- und kita-freundlich – niemals reißerisch",
            "strict_rules": [
                "KEINE neuen Buchfakten, Preise oder Fantasie-Eigenschaften erfinden",
                "Preise immer exakt nennen (11,99 € Taschenbuch auf Amazon)",
                "Nur Live-Bücher bewerben (Band 1: Tiere, Band 2: Berufe)",
                "Genau 5 passende deutsche Hashtags am Ende",
            ],
            "hashtag_sets": {
                "general_books": ["#kinderbuch", "#abclernen", "#vorlesen", "#lesenmitkindern", "#vorschule"],
                "pedagogy_grammar": ["#kinderbuch", "#struktur", "#sprachförderung", "#grammatik", "#lernenmitspaß"],
                "tiere": ["#kinderbuch", "#tiereentdecken", "#abclernen", "#vorlesen", "#frühförderung"],
                "berufe": ["#kinderbuch", "#berufe", "#lernenmitspaß", "#vorlesen", "#elternundkinder"],
                "founders_story": ["#kinderbuch", "#kinderbuchautoren", "#vorlesen", "#papaalltag", "#herzensprojekt"],
                "pinterest_seo": [
                    "ABC Kinderbuch ab 3 Jahren",
                    "Kinderbuch Sprachförderung",
                    "Buchstaben lernen Vorschule",
                    "Vorlesebuch Kinder",
                ],
            },
            "proven_hooks": [
                "Kinder lieben Wiederholung – auch in ihren Büchern.",
                "Warum ist eine gleichbleibende Struktur beim Lesen mit Kindern so wertvoll?",
                "Was macht unsere ABC-Bücher eigentlich besonders?",
                "Wer steht eigentlich hinter K wie Kinderbuch?",
                "Heute möchten wir euch einen kleinen Einblick in unser ABC-Buch geben.",
                "Schaffst du diese ABC-Challenge mit deinem Kind?",
            ],
            "cta_templates": {
                "tiere": "👉 Kommentiere TIERE und wir schicken dir direkt den Amazon-Link per Nachricht (oder schau in unsere Bio 🔗).",
                "berufe": "👉 Kommentiere BERUFE und wir schicken dir direkt den Amazon-Link per Nachricht (oder schau in unsere Bio 🔗).",
                "both": "👉 Kommentiere TIERE oder BERUFE für den direkten Amazon-Link per Nachricht – alle Bände findest du auch über den Link in unserer Bio 🔗.",
            },
            "example_captions": [
                "Hi ihr Lieben 💛📚 heute möchten wir euch einen kleinen Einblick in unser ABC-Buch über Berufe geben. Dabei ist die Struktur der Sätze immer gleich aufgebaut und gibt Kindern Sicherheit beim Lesen und Entdecken. Zusätzlich gibt es auf jeder Seite eine Mitmach-Frage zum gemeinsamen Überlegen und Zählen. Was ist euer Lieblingsberuf oder der eurer Kinder? 💬",
                "Nicht jedes Kinderbuch muss möglichst viele unterschiedliche Dinge gleichzeitig machen. Manchmal ist gerade die Wiederholung das, was Kindern hilft, Sprache zu entdecken. Unsere ABC-Bücher folgen deshalb einer bewusst gleichbleibenden Struktur – mit großen Buchstaben, bunten Bildern und ersten spielerischen Grammatik-Impulsen.",
            ],
        },
        "books_content": {
            "tiere": tiere.get("abc", {}),
            "berufe": berufe.get("abc", {}),
        },
    }

    out_path = os.path.join(REPO_ROOT, "config", "brand_knowledge.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(knowledge, f, ensure_ascii=False, indent=2)
    print(f"Wrote {out_path} ({os.path.getsize(out_path)} bytes)")


if __name__ == "__main__":
    main()
