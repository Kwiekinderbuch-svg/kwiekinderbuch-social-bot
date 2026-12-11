# -*- coding: utf-8 -*-
"""Laedt verifizierte Produktdaten und Markenwissen (ohne Erfindungen)."""
import json
import os
import random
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


def get_book_or_series(book_key: str) -> Dict[str, Any]:
    cfg = load_books_config()
    books = cfg.get("books", {})
    if book_key in books and books[book_key].get("status") == "live":
        return books[book_key]
    return {
        "band": "1 & 2",
        "title": "K wie Kinderbuch – Mein erstes ABC (Tiere & Berufe)",
        "short_name": "Tiere & Berufe",
        "status": "live",
        "amazon_url": cfg.get("author_store_url", "https://www.amazon.de/stores/author/B0HB59SM6R"),
        "price_eur": "11,99 €",
        "dm_keyword": "TIERE oder BERUFE",
        "pinterest_board_name": cfg["general_boards"]["main"]["name"],
        "pinterest_board_slug": cfg["general_boards"]["main"]["slug"],
    }


def get_abc_sample(book_key: str, letter: Optional[str] = None) -> Dict[str, str]:
    kb = load_brand_knowledge()
    books_content = kb.get("books_content", {})
    key = book_key if book_key in books_content else "tiere"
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
