# -*- coding: utf-8 -*-
"""Laedt verifizierte Produktdaten und Markenwissen (ohne Erfindungen)."""
import json
import os
import random
import re
from typing import Any, Dict, List, Optional

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(REPO_ROOT, "config")


def load_books_config() -> Dict[str, Any]:
    path = os.path.join(CONFIG_DIR, "books.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_brand_knowledge() -> Dict[str, Any]:
    path = os.path.join(CONFIG_DIR, "brand_knowledge.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_live_books() -> Dict[str, Dict[str, Any]]:
    cfg = load_books_config()
    return {
        k: v
        for k, v in cfg.get("books", {}).items()
        if v.get("status") == "live"
    }


def get_book_or_series(book_key: str, custom_topic: str = "") -> Dict[str, Any]:
    cfg = load_books_config()
    books = cfg.get("books", {})
    clean_custom = (custom_topic or "").strip()
    if book_key == "custom" or (clean_custom and book_key not in books and book_key != "both"):
        topic = clean_custom or "Unser neues ABC-Thema"
        kw = re.sub(r"[^A-ZÄÖÜ0-9]", "", topic.upper())[:14] or "BUCH"
        title = topic if "kinderbuch" in topic.lower() else f"K wie Kinderbuch: {topic} – Mein erstes {topic}-ABC"
        return {
            "band": "Neu",
            "title": title,
            "short_name": topic,
            "status": "live",
            "is_custom": True,
            "amazon_url": cfg.get("author_store_url", "https://www.amazon.de/stores/author/B0HB59SM6R"),
            "price_eur": "11,99 €",
            "dm_keyword": kw,
            "pinterest_board_name": cfg["general_boards"]["main"]["name"],
            "pinterest_board_slug": cfg["general_boards"]["main"]["slug"],
        }
    if book_key in books and books[book_key].get("status") == "live":
        return books[book_key]
    return {
        "band": "1–3",
        "title": "K wie Kinderbuch – Mein erstes ABC (Tiere, Berufe & Fahrzeuge)",
        "short_name": "Tiere, Berufe & Fahrzeuge",
        "status": "live",
        "amazon_url": cfg.get("author_store_url", "https://www.amazon.de/stores/author/B0HB59SM6R"),
        "price_eur": "11,99 €",
        "dm_keyword": "TIERE, BERUFE oder FAHRZEUGE",
        "pinterest_board_name": cfg["general_boards"]["main"]["name"],
        "pinterest_board_slug": cfg["general_boards"]["main"]["slug"],
    }


def get_abc_sample(book_key: str, letter: Optional[str] = None, custom_topic: str = "") -> Dict[str, str]:
    clean_custom = (custom_topic or "").strip()
    if book_key == "custom" or (clean_custom and book_key not in ("tiere", "berufe", "fahrzeuge", "both")):
        topic = clean_custom or "Entdecker"
        ltr = next((ch.upper() for ch in topic if "A" <= ch.upper() <= "Z"), "K")
        return {
            "letter": ltr,
            "word": topic,
            "text": f"Große bunte Buchstaben, klare 3-Satz-Struktur und spannende Fakten rund um {topic}.",
            "task": f"Was möchtet ihr bei {topic} als Erstes entdecken?",
        }
    kb = load_brand_knowledge()
    books_content = kb.get("books_content", {})
    if book_key in books_content:
        key = book_key
    elif book_key == "both":
        avail = [k for k in ("tiere", "berufe", "fahrzeuge") if k in books_content]
        key = random.choice(avail or ["tiere"])
    else:
        key = "tiere"
    abc = books_content.get(key, {})
    if not abc:
        return {"letter": "A", "word": "Affe", "text": "", "task": ""}
    if letter and letter.upper() in abc:
        chosen_l = letter.upper()
    else:
        # Zufaellig aus allen 26 Buchstaben waehlen (bevorzugt Eintraege mit Aufgabe, aber nie immer derselbe!)
        with_task = [l for l, pair in abc.items() if len(pair) > 1 and "Aufgabe:" in pair[1]]
        pool = with_task if (with_task and random.random() < 0.7) else sorted(abc.keys())
        chosen_l = random.choice(pool)
    word, full_desc = abc[chosen_l]
    if "Aufgabe:" in full_desc:
        body, task = full_desc.split("Aufgabe:", 1)
    else:
        body, task = full_desc, ""
    return {
        "letter": chosen_l,
        "word": word.strip(),
        "text": body.strip(),
        "task": task.strip(),
    }


def get_verified_assets() -> List[str]:
    kb = load_brand_knowledge()
    return list(kb.get("pedagogy", {}).get("core_pillars", []))
