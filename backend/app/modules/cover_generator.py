"""Cover image generation.

Pipeline:
1. Build a stylized prompt from niche style_config (palette, design hints).
2. Call Hugging Face Inference API with ``IMAGE_MODEL`` (default
   ``stabilityai/stable-diffusion-xl-base-1.0``). Returns raw PNG bytes.
3. Overlay title with Pillow, using niche fonts/colors.
4. Upload to ``Storage`` (S3 / local) and return the public URL.

If ``HUGGINGFACE_API_KEY`` is not set the function short-circuits and returns
``""`` so the caller can degrade gracefully.
"""

from __future__ import annotations

import io
import time
from dataclasses import dataclass

import httpx
from loguru import logger
from PIL import Image, ImageDraw, ImageFont

from app.core.config import settings
from app.modules.storage import get_storage


@dataclass
class CoverRequest:
    title: str
    niche_slug: str
    style_config: dict
    product_type: str = "guide"


def generate_and_upload_cover(req: CoverRequest) -> str:
    """Returns public URL of the generated cover, or "" if disabled."""
    if not settings.huggingface_api_key:
        logger.info("HUGGINGFACE_API_KEY not set, skipping cover generation")
        return ""
    try:
        raw = _call_hf_inference(_build_image_prompt(req))
    except Exception as exc:  # noqa: BLE001
        logger.warning("HF inference failed, returning no cover: {}", exc)
        return ""
    try:
        composed = _overlay_title(raw, req)
    except Exception as exc:  # noqa: BLE001
        logger.warning("text overlay failed, uploading raw image: {}", exc)
        composed = raw

    storage = get_storage()
    key = f"covers/{req.niche_slug}/{int(time.time())}_{_safe_name(req.title)}.png"
    return storage.put_bytes(key, composed, "image/png")


def _build_image_prompt(req: CoverRequest) -> str:
    palette = req.style_config.get("colors") or []
    palette_hint = ", ".join(palette[:3]) if palette else "balanced palette"
    design_hint = req.style_config.get("design") or "clean, modern, minimal"
    return (
        f"Professional cover design for a {req.product_type} on {req.niche_slug}, "
        f"theme: {design_hint}, color palette: {palette_hint}, "
        "clean composition with negative space for a title at the top, "
        "high quality, 300 dpi, editorial style, no text"
    )


def _call_hf_inference(prompt: str) -> bytes:
    # Старый endpoint api-inference.huggingface.co задеприкейчен для большинства
    # моделей в конце 2024 — новый путь через provider router:
    # https://router.huggingface.co/hf-inference/models/<model>
    url = f"https://router.huggingface.co/hf-inference/models/{settings.image_model}"
    headers = {
        "Authorization": f"Bearer {settings.huggingface_api_key}",
        "Accept": "image/png",
    }
    payload = {"inputs": prompt, "options": {"wait_for_model": True}}
    with httpx.Client(timeout=120.0) as client:
        response = client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        return response.content


def _overlay_title(image_bytes: bytes, req: CoverRequest) -> bytes:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    width, height = img.size

    # Translucent gradient bar at top so the title is always readable.
    overlay_h = int(height * 0.28)
    draw.rectangle([(0, 0), (width, overlay_h)], fill=(0, 0, 0, 140))

    palette = req.style_config.get("colors") or ["#FFFFFF"]
    text_color = palette[1] if len(palette) > 1 else "#FFFFFF"
    title = req.title
    font_size = max(int(height * 0.06), 14)
    font = _load_font(font_size)

    # Naive line-wrap by character count.
    max_chars = max(int(width / (font_size * 0.55)), 16)
    lines = _wrap(title, max_chars)
    y = int(overlay_h * 0.18)
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        line_w = bbox[2] - bbox[0]
        x = (width - line_w) // 2
        draw.text((x, y), line, font=font, fill=text_color)
        y += int(font_size * 1.2)

    out = io.BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()


def _wrap(text: str, max_chars: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines[:3]  # never more than 3 lines


def _load_font(size: int):  # type: ignore[no-untyped-def]
    """Returns a Pillow font (TrueType when available, default otherwise).
    Pillow's ImageFont/FreeTypeFont union is not strictly typed, so we keep
    this loose to avoid mypy noise — call sites only use ``draw.text`` which
    accepts both."""
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/Library/Fonts/Arial Bold.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _safe_name(value: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in value)[:60] or "cover"
