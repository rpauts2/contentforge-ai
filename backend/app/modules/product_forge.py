"""ProductForge — генерация цифровых продуктов.

Цепочка:
1. AI генерирует контент гайда / чек-листа в Markdown.
2. ``render_pdf`` превращает Markdown в HTML с CSS под нишу и рендерит PDF
   через WeasyPrint (если нативные либы доступны), иначе сохраняет HTML.
3. Обложка — заглушка, реальная генерация (SD/FLUX) подключается позже.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from pathlib import Path

import markdown as md_lib
from loguru import logger


@dataclass
class ProductDraft:
    type: str  # pdf | checklist | planner | infographic
    title: str
    description: str
    body_markdown: str
    cover_url: str = ""
    style_config: dict | None = None


def render_pdf(draft: ProductDraft, output_dir: Path) -> Path:
    """Render a Markdown body to a PDF file. Returns path to the PDF (or HTML fallback)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(c if c.isalnum() else "_" for c in draft.title)[:80] or "product"
    pdf_path = output_dir / f"{safe_name}.pdf"

    html = render_html(draft)
    try:
        from weasyprint import HTML

        HTML(string=html).write_pdf(str(pdf_path))
    except Exception as exc:  # noqa: BLE001 — keep degrade path so dev env w/o native libs still works
        logger.warning("WeasyPrint unavailable, writing raw HTML fallback: {}", exc)
        pdf_path = output_dir / f"{safe_name}.html"
        pdf_path.write_text(html, encoding="utf-8")
    return pdf_path


def render_html(draft: ProductDraft) -> str:
    body_html = md_lib.markdown(
        draft.body_markdown,
        extensions=["extra", "sane_lists", "tables"],
    )
    style = draft.style_config or {}
    palette = style.get("colors") or ["#0F2D52", "#FF8A3D", "#FFFFFF"]
    primary = palette[0]
    accent = palette[1] if len(palette) > 1 else "#FF8A3D"
    fonts = style.get("fonts") or ["Helvetica Neue", "Arial"]
    font_family = ", ".join(f"'{f}'" if " " in f else f for f in fonts) + ", sans-serif"
    title_html = escape(draft.title)
    cover_block = (
        f'<div class="cover"><img src="{escape(draft.cover_url)}" alt=""/></div>'
        if draft.cover_url
        else ""
    )
    return f"""<!doctype html>
<html lang="ru"><head>
  <meta charset="utf-8"/>
  <title>{title_html}</title>
  <style>
    @page {{ size: A4; margin: 24mm; }}
    body {{ font-family: {font_family}; line-height: 1.55; color: #111; }}
    h1 {{ color: {primary}; font-size: 28px; margin-bottom: 0.4em; border-bottom: 3px solid {accent}; padding-bottom: 6px; }}
    h2 {{ color: {primary}; font-size: 20px; margin-top: 1.4em; }}
    h3 {{ color: {primary}; font-size: 16px; }}
    p {{ margin: 0.6em 0; }}
    ul, ol {{ padding-left: 1.4em; }}
    li {{ margin: 0.25em 0; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ border: 1px solid #ddd; padding: 6px 8px; text-align: left; }}
    th {{ background: {accent}22; }}
    blockquote {{ border-left: 4px solid {accent}; margin: 1em 0; padding: 0.4em 1em; color: #555; }}
    .cover img {{ width: 100%; max-height: 320px; object-fit: cover; }}
  </style>
</head><body>
  {cover_block}
  <h1>{title_html}</h1>
  {body_html}
</body></html>"""


def generate_cover_url(*, title: str, niche_slug: str, style_config: dict) -> str:
    """Generate a cover via HF inference + Pillow text overlay, upload to storage.

    Returns "" if HUGGINGFACE_API_KEY is not configured (the caller already
    handles the no-cover case)."""
    from app.modules.cover_generator import CoverRequest, generate_and_upload_cover

    return generate_and_upload_cover(
        CoverRequest(title=title, niche_slug=niche_slug, style_config=style_config)
    )
