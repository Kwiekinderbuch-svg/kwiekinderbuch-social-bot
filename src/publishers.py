# -*- coding: utf-8 -*-
"""
Veroeffentlicht freigegebene Beitraege auf Instagram (Meta Graph API v21.0)
und Pinterest (Pinterest API v5).
"""
import json
import time
from typing import Any, Dict, List, Optional
import requests


GRAPH_BASE = "https://graph.facebook.com/v21.0"
PINTEREST_BASE = "https://api.pinterest.com/v5"


def _wait_public_urls(urls: List[str], timeout_s: int = 90) -> None:
    """Wartet kurz, bis GitHub Pages neu gepushte Medien mit HTTP 200 ausliefert."""
    deadline = time.time() + timeout_s
    pending = list(urls)
    while pending and time.time() < deadline:
        still_waiting = []
        for u in pending:
            try:
                r = requests.head(u, allow_redirects=True, timeout=10)
                if r.status_code != 200:
                    still_waiting.append(u)
            except Exception:
                still_waiting.append(u)
        pending = still_waiting
        if pending:
            time.sleep(5)
    if pending:
        raise TimeoutError(f"Medien-URL(s) noch nicht über GitHub Pages erreichbar: {pending}")


def _wait_ig_container(ig_user_id: str, container_id: str, access_token: str, timeout_s: int = 180) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        r = requests.get(
            f"{GRAPH_BASE}/{container_id}",
            params={"fields": "status_code,status", "access_token": access_token},
            timeout=20,
        )
        data = r.json()
        code = data.get("status_code")
        if code == "FINISHED":
            return
        if code == "ERROR":
            raise RuntimeError(f"Instagram Container Fehler: {data}")
        time.sleep(4)
    raise TimeoutError(f"Timeout beim Warten auf Instagram Container {container_id}")


def publish_instagram_single(
    ig_user_id: str,
    access_token: str,
    image_url: str,
    caption: str,
) -> Dict[str, Any]:
    _wait_public_urls([image_url])
    c = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={"image_url": image_url, "caption": caption, "access_token": access_token},
        timeout=30,
    ).json()
    if "id" not in c:
        raise RuntimeError(f"IG Single Container fehlgeschlagen: {c}")
    _wait_ig_container(ig_user_id, c["id"], access_token)
    pub = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": c["id"], "access_token": access_token},
        timeout=30,
    ).json()
    if "id" not in pub:
        raise RuntimeError(f"IG Single Publish fehlgeschlagen: {pub}")
    return pub


def publish_instagram_carousel(
    ig_user_id: str,
    access_token: str,
    image_urls: List[str],
    caption: str,
) -> Dict[str, Any]:
    _wait_public_urls(image_urls)
    child_ids: List[str] = []
    for url in image_urls:
        r = requests.post(
            f"{GRAPH_BASE}/{ig_user_id}/media",
            data={"image_url": url, "is_carousel_item": "true", "access_token": access_token},
            timeout=30,
        ).json()
        if "id" not in r:
            raise RuntimeError(f"IG Carousel Child fehlgeschlagen ({url}): {r}")
        _wait_ig_container(ig_user_id, r["id"], access_token)
        child_ids.append(r["id"])

    parent = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data={
            "media_type": "CAROUSEL",
            "children": ",".join(child_ids),
            "caption": caption,
            "access_token": access_token,
        },
        timeout=30,
    ).json()
    if "id" not in parent:
        raise RuntimeError(f"IG Carousel Parent fehlgeschlagen: {parent}")
    _wait_ig_container(ig_user_id, parent["id"], access_token)

    pub = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": parent["id"], "access_token": access_token},
        timeout=30,
    ).json()
    if "id" not in pub:
        raise RuntimeError(f"IG Carousel Publish fehlgeschlagen: {pub}")
    return pub


def publish_instagram_reel(
    ig_user_id: str,
    access_token: str,
    video_url: str,
    caption: str,
    cover_url: Optional[str] = None,
    trial_strategy: Optional[str] = None,
) -> Dict[str, Any]:
    wait_list = [video_url] + ([cover_url] if cover_url else [])
    _wait_public_urls(wait_list)
    payload: Dict[str, Any] = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "access_token": access_token,
    }
    if trial_strategy in ("SS_PERFORMANCE", "MANUAL"):
        payload["trial_params"] = json.dumps({"graduation_strategy": trial_strategy})
    else:
        payload["share_to_feed"] = "true"
    if cover_url:
        payload["cover_url"] = cover_url
    c = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        data=payload,
        timeout=30,
    ).json()
    if "id" not in c:
        raise RuntimeError(f"IG Reel Container fehlgeschlagen: {c}")
    _wait_ig_container(ig_user_id, c["id"], access_token, timeout_s=300)
    pub = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": c["id"], "access_token": access_token},
        timeout=30,
    ).json()
    if "id" not in pub:
        raise RuntimeError(f"IG Reel Publish fehlgeschlagen: {pub}")
    return pub


def publish_instagram_story(
    ig_user_id: str,
    access_token: str,
    image_url: Optional[str] = None,
    video_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Veroeffentlicht eine 9:16 Instagram-Story (Bild oder Video)."""
    if video_url:
        _wait_public_urls([video_url])
        payload = {"media_type": "STORIES", "video_url": video_url, "access_token": access_token}
    elif image_url:
        _wait_public_urls([image_url])
        payload = {"media_type": "STORIES", "image_url": image_url, "access_token": access_token}
    else:
        raise ValueError("image_url oder video_url erforderlich.")

    c = requests.post(f"{GRAPH_BASE}/{ig_user_id}/media", data=payload, timeout=30).json()
    if "id" not in c:
        raise RuntimeError(f"IG Story Container fehlgeschlagen: {c}")
    _wait_ig_container(ig_user_id, c["id"], access_token, timeout_s=240 if video_url else 120)
    pub = requests.post(
        f"{GRAPH_BASE}/{ig_user_id}/media_publish",
        data={"creation_id": c["id"], "access_token": access_token},
        timeout=30,
    ).json()
    if "id" not in pub:
        raise RuntimeError(f"IG Story Publish fehlgeschlagen: {pub}")
    return pub


def fetch_instagram_recent_media(
    ig_user_id: str,
    access_token: str,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Liest vorhandene Beitraege von @k_wie_kinderbuch ueber die offizielle Graph API."""
    r = requests.get(
        f"{GRAPH_BASE}/{ig_user_id}/media",
        params={
            "fields": "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp",
            "limit": limit,
            "access_token": access_token,
        },
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"IG Media Abruf fehlgeschlagen ({r.status_code}): {r.text[:250]}")
    return r.json().get("data", [])


def resolve_pinterest_board_id(access_token: str, board_name: str) -> str:
    r = requests.get(
        f"{PINTEREST_BASE}/boards",
        headers={"Authorization": f"Bearer {access_token}"},
        params={"page_size": 50},
        timeout=20,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Pinterest Boards Fehler ({r.status_code}): {r.text}")
    items = r.json().get("items", [])
    target = board_name.strip().lower()
    for b in items:
        if (b.get("name") or "").strip().lower() == target:
            return b["id"]
    for b in items:
        if target.split("–")[0].strip() in (b.get("name") or "").lower():
            return b["id"]
    if items:
        return items[0]["id"]
    raise RuntimeError("Keine Pinterest-Pinnwand im Account gefunden.")


def publish_pinterest_image_pin(
    access_token: str,
    board_id: str,
    title: str,
    description: str,
    link: str,
    image_url: str,
) -> Dict[str, Any]:
    payload = {
        "board_id": board_id,
        "title": title[:100],
        "description": description[:500],
        "link": link,
        "media_source": {
            "source_type": "image_url",
            "url": image_url,
        },
    }
    r = requests.post(
        f"{PINTEREST_BASE}/pins",
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
        json=payload,
        timeout=30,
    )
    if r.status_code not in (200, 201):
        raise RuntimeError(f"Pinterest Pin fehlgeschlagen ({r.status_code}): {r.text}")
    return r.json()
