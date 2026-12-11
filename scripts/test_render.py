# -*- coding: utf-8 -*-
"""Testet das Rendering (4-Slide IG-Karussell + 2:3 Pinterest-Pin) + 2-Stufen-Audit."""
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from src.auditor import audit_generated_post, audit_input_image
from src.content_gen import build_post_copy
from src.knowledge import get_book_or_series, get_verified_assets
from src.renderer import render_ig_carousel, render_pinterest_pin


def main() -> None:
    sample_photo = sys.argv[1] if len(sys.argv) > 1 else r"D:\iCloudDrive\01_Projekt_Buch\01_KwieKinderbuch\02_Marketing\Flyer\Bilder\056b2e1b-7010-46fe-b7a0-2edd6d8d433c.JPG"
    out_dir = os.path.join(REPO_ROOT, "tmp_preview")
    os.makedirs(out_dir, exist_ok=True)

    ok_in, msg_in = audit_input_image(sample_photo, use_vision=False)
    print("Stage 1 Input Audit:", ok_in, msg_in)
    if not ok_in:
        sys.exit(1)

    book_key = "tiere"
    book = get_book_or_series(book_key)
    copy = build_post_copy(book_key=book_key, focus="peek", image_path=None, letter_hint="Q")
    pillars = get_verified_assets()

    ig_slides, chosen_layout = render_ig_carousel(
        photo_path=sample_photo,
        out_dir=out_dir,
        prefix="demo_tiere",
        book=book,
        badge=copy["badge"],
        headline=copy["headline"],
        subline=copy["subline"],
        pillars=pillars,
        abc_sample=copy["abc_sample"],
        focus="peek",
    )
    print("Chosen layout:", chosen_layout)
    pin_path = render_pinterest_pin(
        photo_path=sample_photo,
        out_path=os.path.join(out_dir, "demo_tiere_pin.jpg"),
        book=book,
        headline=copy["headline"],
        bullet_points=copy["pin_bullets"],
    )

    ok_out, issues = audit_generated_post(copy, book, ig_slides, pin_path)
    print("Stage 2 Post Audit:", ok_out, issues)
    print("\n--- IG CAPTION ---\n" + copy["ig_caption"])
    print("\n--- PIN TITLE ---\n" + copy["pin_title"])
    print("\n--- PIN DESC ---\n" + copy["pin_description"])
    print("\nGenerated files:", ig_slides + [pin_path])


if __name__ == "__main__":
    main()
