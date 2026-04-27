from __future__ import annotations

import io
from pathlib import Path

import pytest
from PIL import Image

from app.modules import cover_generator
from app.modules.cover_generator import (
    CoverRequest,
    _build_image_prompt,
    _wrap,
    generate_and_upload_cover,
)


def test_wrap_short_title() -> None:
    assert _wrap("Hello", 100) == ["Hello"]


def test_wrap_long_title_breaks_lines() -> None:
    title = "This is a relatively long product title that should wrap at least once"
    lines = _wrap(title, 20)
    assert len(lines) >= 2
    assert all(len(line) <= 25 for line in lines)


def test_wrap_caps_at_three_lines() -> None:
    title = "word " * 30
    lines = _wrap(title.strip(), 5)
    assert len(lines) == 3


def test_build_prompt_includes_palette_and_design() -> None:
    req = CoverRequest(
        title="X",
        niche_slug="crypto",
        style_config={"colors": ["#0B0F19", "#F7B500"], "design": "dark, charts"},
    )
    prompt = _build_image_prompt(req)
    assert "crypto" in prompt
    assert "#0B0F19" in prompt
    assert "dark, charts" in prompt


def _make_png(size: tuple[int, int] = (1024, 768)) -> bytes:
    img = Image.new("RGB", size, color=(20, 30, 50))
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def test_generate_and_upload_returns_empty_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cover_generator.settings, "huggingface_api_key", "")
    url = generate_and_upload_cover(
        CoverRequest(title="x", niche_slug="crypto", style_config={})
    )
    assert url == ""


def test_generate_and_upload_uses_storage(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(cover_generator.settings, "huggingface_api_key", "fake-key")
    monkeypatch.setattr(cover_generator, "_call_hf_inference", lambda prompt: _make_png())
    from app.modules.storage import LocalStorage

    monkeypatch.setattr(
        cover_generator,
        "get_storage",
        lambda: LocalStorage(root=tmp_path, public_base_url="/static"),
    )
    url = generate_and_upload_cover(
        CoverRequest(
            title="Bitcoin halving 2028",
            niche_slug="crypto",
            style_config={"colors": ["#0B0F19", "#F7B500"]},
        )
    )
    assert url.startswith("/static/covers/crypto/")
    files = list(tmp_path.glob("covers/crypto/*.png"))
    assert len(files) == 1
    # File is a valid PNG and our overlay rendered it (at least same dimensions).
    img = Image.open(files[0])
    assert img.size == (1024, 768)
