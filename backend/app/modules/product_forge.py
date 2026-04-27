"""ProductForge — генерация цифровых продуктов.

В MVP реализована минимальная цепочка:
1. AI генерирует контент гайда / чек-листа в Markdown.
2. ``render_pdf`` рендерит Markdown -> HTML -> PDF (WeasyPrint).
3. Обложка и автопубликация на Etsy — заглушки, см. README.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from loguru import logger


@dataclass
class ProductDraft:
    type: str  # pdf | checklist | planner | infographic
    title: str
    description: str
    body_markdown: str
    cover_url: str = ""


def render_pdf(draft: ProductDraft, output_dir: Path) -> Path:
    """Render a Markdown body to a PDF file. Returns path to the PDF."""
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "".join(c if c.isalnum() else "_" for c in draft.title)[:80] or "product"
    pdf_path = output_dir / f"{safe_name}.pdf"

    html = _markdown_to_html(draft.title, draft.body_markdown)
    try:
        from weasyprint import HTML

        HTML(string=html).write_pdf(str(pdf_path))
    except Exception as exc:  # noqa: BLE001 — keep degrade path so dev env w/o native libs still works
        logger.warning("WeasyPrint unavailable, writing raw HTML fallback: {}", exc)
        pdf_path = output_dir / f"{safe_name}.html"
        pdf_path.write_text(html, encoding="utf-8")
    return pdf_path


def _markdown_to_html(title: str, body: str) -> str:
    # Минимальный, без зависимости от python-markdown — для скелета достаточно.
    body_html = body.replace("\n\n", "</p><p>")
    return f"""<!doctype html>
<html lang="ru"><head>
  <meta charset="utf-8"/>
  <title>{title}</title>
  <style>
    body {{ font-family: 'Helvetica Neue', Arial, sans-serif; max-width: 720px; margin: 40px auto; line-height: 1.55; }}
    h1 {{ font-size: 28px; margin-bottom: 0.4em; }}
    p {{ margin: 0.6em 0; }}
  </style>
</head><body>
  <h1>{title}</h1>
  <p>{body_html}</p>
</body></html>"""


def generate_cover_url(*, title: str, niche_slug: str, style_config: dict) -> str:
    """Заглушка генерации обложки. В реальной реализации:
    - вызвать FLUX / Stable Diffusion API,
    - наложить заголовок через Pillow,
    - загрузить в S3 / R2 и вернуть URL."""
    logger.info("cover generation stubbed for niche={} title={}", niche_slug, title)
    return ""
