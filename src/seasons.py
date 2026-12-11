# -*- coding: utf-8 -*-
"""
Saison- & Feiertags-Kalender (Deutschland, Europe/Berlin).
Aktiviert automatisch 1-2 Wochen vor wichtigen Familien- und Geschenkanlaessen
einen dezenten Bezug (z. B. Weihnachten, Nikolaus, Ostern, Kita-/Schulstart).
"""
import datetime
from typing import Dict, Optional


def _easter_sunday(year: int) -> datetime.date:
    """Berechnet das exakte Ostersonntags-Datum (Meeus/Jones/Butcher)."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(year, month, day)


def get_active_seasonal_event(today: Optional[datetime.date] = None) -> Optional[Dict[str, str]]:
    if today is None:
        today = datetime.date.today()

    year = today.year
    easter = _easter_sunday(year)

    # (start_inclusive, end_inclusive, event_dict)
    windows = [
        (
            datetime.date(year, 11, 22),
            datetime.date(year, 12, 6),
            {
                "id": "nikolaus",
                "name": "Nikolaus",
                "badge_hint": "Nikolaus-Idee · K wie Kinderbuch",
                "caption_hint": "Perfekt als liebevolle Kleinigkeit für den Nikolausstiefel (11,99 € auf Amazon).",
                "hashtag": "#nikolausgeschenk",
            },
        ),
        (
            datetime.date(year, 12, 7),
            datetime.date(year, 12, 24),
            {
                "id": "weihnachten",
                "name": "Weihnachten",
                "badge_hint": "Weihnachtstipp · K wie Kinderbuch",
                "caption_hint": "Eine liebevolle Geschenkidee für unter den Weihnachtsbaum – und für gemütliche Vorlesestunden im Advent.",
                "hashtag": "#weihnachtsgeschenk",
            },
        ),
        (
            easter - datetime.timedelta(days=14),
            easter,
            {
                "id": "ostern",
                "name": "Ostern",
                "badge_hint": "Oster-Tipp · K wie Kinderbuch",
                "caption_hint": "Eine sinnvolle Überraschung fürs Osterkörbchen statt nur Süßigkeiten – ideal zum gemeinsamen Entdecken.",
                "hashtag": "#ostergeschenk",
            },
        ),
        (
            datetime.date(year, 4, 9),
            datetime.date(year, 4, 23),
            {
                "id": "welttag_des_buches",
                "name": "Welttag des Buches",
                "badge_hint": "Lesefreude · K wie Kinderbuch",
                "caption_hint": "Passend rund um den Welttag des Buches: gemeinsam Vorlesen macht Kinder stark für Sprache und Welt.",
                "hashtag": "#welttagdesbuches",
            },
        ),
        (
            datetime.date(year, 8, 10),
            datetime.date(year, 9, 5),
            {
                "id": "kita_vorschulstart",
                "name": "Kita- & Vorschulstart",
                "badge_hint": "Vorschulstart · K wie Kinderbuch",
                "caption_hint": "Ideal zum Start in die neue Kita- oder Vorschulzeit – spielerisch Buchstaben und erste Wörter entdecken.",
                "hashtag": "#vorschulstart",
            },
        ),
        (
            datetime.date(year, 9, 6),
            datetime.date(year, 9, 20),
            {
                "id": "weltkindertag",
                "name": "Weltkindertag",
                "badge_hint": "Weltkindertag · K wie Kinderbuch",
                "caption_hint": "Zum Weltkindertag: Zeit zum gemeinsamen Vorlesen, Lachen und Entdecken schenken.",
                "hashtag": "#weltkindertag",
            },
        ),
    ]

    for start, end, info in windows:
        if start <= today <= end:
            return info
    return None
