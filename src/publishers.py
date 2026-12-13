# -*- coding: utf-8 -*-
"""
Veroeffentlicht freigegebene Beitraege auf Instagram (Meta Graph API v21.0),
Facebook-Seiten (Meta Graph API v21.0) und Pinterest (Pinterest API v5).
"""
import json
import os
import time
from typing import Any, Dict, List, Optional, Tuple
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


def _resolve_fb_page_auth(page_id: str, access_token: str) -> Tuple[str, str]:
    """Ermittelt (page_id, page_access_token) aus Systembenutzer-/User- oder Seiten-Token."""
    pid = (page_id or "").strip()
    tok = (access_token or "").strip()
    if not tok:
        raise ValueError("Facebook Access Token fehlt (META_FB_PAGE_TOKEN / META_ACCESS_TOKEN).")

    if not pid:
        r = requests.get(
            f"{GRAPH_BASE}/me/accounts",
            params={"fields": "id,name,access_token", "access_token": tok},
            timeout=20,
        )
        data = r.json() if r.content else {}
        pages = data.get("data") or []
        if not pages:
            raise RuntimeError(f"Keine Facebook-Seite unter /me/accounts gefunden: {data}")
        pid = str(pages[0]["id"])
        ptok = str(pages[0].get("access_token") or tok)
        return pid, ptok

    # Wenn tok ein Systembenutzer-/User-Token ist, liefert /{page_id}?fields=access_token den Page-Token.
    try:
        r = requests.get(
            f"{GRAPH_BASE}/{pid}",
            params={"fields": "access_token,name", "access_token": tok},
            timeout=20,
        )
        if r.status_code == 200:
            ptok = (r.json() or {}).get("access_token")
            if ptok:
                return pid, str(ptok)
    except Exception:
        pass
    return pid, tok


def publish_facebook_single(
    page_id: str,
    access_token: str,
    image_url: str,
    caption: str,
) -> Dict[str, Any]:
    """Veroeffentlicht ein einzelnes Foto mit Text auf der Facebook-Seite."""
    _wait_public_urls([image_url])
    pid, ptok = _resolve_fb_page_auth(page_id, access_token)
    r = requests.post(
        f"{GRAPH_BASE}/{pid}/photos",
        data={
            "url": image_url,
            "message": caption,
            "published": "true",
            "access_token": ptok,
        },
        timeout=30,
    )
    res = r.json() if r.content else {}
    if "id" not in res:
        raise RuntimeError(f"FB Single Publish fehlgeschlagen ({r.status_code}): {res}")
    return res


def publish_facebook_carousel(
    page_id: str,
    access_token: str,
    image_urls: List[str],
    caption: str,
) -> Dict[str, Any]:
    """Veroeffentlicht einen Multi-Bild-Beitrag auf der Facebook-Seite."""
    _wait_public_urls(image_urls)
    pid, ptok = _resolve_fb_page_auth(page_id, access_token)
    photo_ids: List[str] = []
    for url in image_urls:
        r = requests.post(
            f"{GRAPH_BASE}/{pid}/photos",
            data={"url": url, "published": "false", "access_token": ptok},
            timeout=30,
        )
        res = r.json() if r.content else {}
        if "id" not in res:
            raise RuntimeError(f"FB Photo Upload fehlgeschlagen ({url}): {res}")
        photo_ids.append(str(res["id"]))

    payload = {
        "message": caption,
        "attached_media": [{"media_fbid": mid} for mid in photo_ids],
        "access_token": ptok,
    }
    pub_r = requests.post(f"{GRAPH_BASE}/{pid}/feed", json=payload, timeout=30)
    pub = pub_r.json() if pub_r.content else {}
    if "id" not in pub:
        raise RuntimeError(f"FB Multi-Photo Publish fehlgeschlagen ({pub_r.status_code}): {pub}")
    return pub


def publish_facebook_reel(
    page_id: str,
    access_token: str,
    video_url: str,
    caption: str,
    local_video_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Veroeffentlicht ein Reel auf der Facebook-Seite (3-Phasen video_reels Upload)."""
    pid, ptok = _resolve_fb_page_auth(page_id, access_token)
    if local_video_path and os.path.exists(local_video_path):
        with open(local_video_path, "rb") as vf:
            vid_bytes = vf.read()
    else:
        _wait_public_urls([video_url])
        dl = requests.get(video_url, timeout=90)
        dl.raise_for_status()
        vid_bytes = dl.content

    start_r = requests.post(
        f"{GRAPH_BASE}/{pid}/video_reels",
        data={"upload_phase": "start", "access_token": ptok},
        timeout=30,
    )
    start_res = start_r.json() if start_r.content else {}
    video_id = start_res.get("video_id")
    upload_url = start_res.get("upload_url") or f"https://rupload.facebook.com/video-upload/v21.0/{video_id}"
    if not video_id:
        raise RuntimeError(f"FB Reel Start fehlgeschlagen ({start_r.status_code}): {start_res}")

    up_r = requests.post(
        upload_url,
        headers={
            "Authorization": f"OAuth {ptok}",
            "offset": "0",
            "file_size": str(len(vid_bytes)),
        },
        data=vid_bytes,
        timeout=180,
    )
    up_res = up_r.json() if up_r.content else {}
    if up_r.status_code not in (200, 201) or up_res.get("success") is False:
        raise RuntimeError(f"FB Reel Binary-Upload fehlgeschlagen ({up_r.status_code}): {up_res}")

    fin_r = requests.post(
        f"{GRAPH_BASE}/{pid}/video_reels",
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
            "access_token": ptok,
        },
        timeout=60,
    )
    fin_res = fin_r.json() if fin_r.content else {}
    if fin_r.status_code != 200 or not (fin_res.get("success") or fin_res.get("id") or fin_res.get("post_id")):
        raise RuntimeError(f"FB Reel Finish fehlgeschlagen ({fin_r.status_code}): {fin_res}")
    return {"id": str(fin_res.get("post_id") or fin_res.get("id") or video_id), "video_id": str(video_id)}


def publish_facebook_story(
    page_id: str,
    access_token: str,
    image_url: str,
) -> Dict[str, Any]:
    """Veroeffentlicht eine 9:16 Foto-Story auf der Facebook-Seite."""
    _wait_public_urls([image_url])
    pid, ptok = _resolve_fb_page_auth(page_id, access_token)
    up_r = requests.post(
        f"{GRAPH_BASE}/{pid}/photos",
        data={"url": image_url, "published": "false", "access_token": ptok},
        timeout=30,
    )
    up_res = up_r.json() if up_r.content else {}
    photo_id = up_res.get("id")
    if not photo_id:
        raise RuntimeError(f"FB Story Photo-Upload fehlgeschlagen ({up_r.status_code}): {up_res}")

    st_r = requests.post(
        f"{GRAPH_BASE}/{pid}/photo_stories",
        data={"photo_id": photo_id, "access_token": ptok},
        timeout=30,
    )
    st_res = st_r.json() if st_r.content else {}
    if not (st_res.get("success") or st_res.get("post_id")):
        raise RuntimeError(f"FB Story Publish fehlgeschlagen ({st_r.status_code}): {st_res}")
    return {"id": str(st_res.get("post_id") or photo_id)}
