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
    """Renders a print-friendly A4 HTML with a branded cover page, TOC, and footer.

    The first page is a full-bleed cover (image + niche-coloured overlay + title),
    followed by an automatic table of contents built from H2/H3, then the body."""
    body_html = md_lib.markdown(
        draft.body_markdown,
        extensions=["extra", "sane_lists", "tables", "toc"],
    )
    style = draft.style_config or {}
    palette = style.get("colors") or ["#0F2D52", "#FF8A3D", "#FFFFFF"]
    primary = palette[0]
    accent = palette[1] if len(palette) > 1 else "#FF8A3D"
    bg = palette[2] if len(palette) > 2 else "#FFFFFF"
    fonts = style.get("fonts") or ["Helvetica Neue", "Arial"]
    font_family = ", ".join(f"'{f}'" if " " in f else f for f in fonts) + ", sans-serif"
    title_html = escape(draft.title)
    description_html = escape(draft.description) if draft.description else ""

    cover_inner = (
        f'<img class="cover-img" src="{escape(draft.cover_url)}" alt=""/>'
        if draft.cover_url
        else ""
    )
    toc_html = _build_toc(draft.body_markdown, accent=accent)

    return f"""<!doctype html>
<html lang="ru"><head>
  <meta charset="utf-8"/>
  <title>{title_html}</title>
  <style>
    @page {{
      size: A4;
      margin: 22mm 20mm 24mm 20mm;
      @bottom-center {{
        content: "ContentForge · {escape(draft.type)} · стр. " counter(page) " / " counter(pages);
        font-family: {font_family};
        font-size: 9pt;
        color: #999;
      }}
    }}
    @page :first {{ margin: 0; @bottom-center {{ content: ""; }} }}
    body {{ font-family: {font_family}; line-height: 1.55; color: #1a1a1a; background: {bg}; margin: 0; }}
    .cover {{
      position: relative; height: 297mm; width: 210mm; page-break-after: always;
      background: {primary}; color: #fff;
      display: flex; flex-direction: column; justify-content: flex-end;
      padding: 32mm 28mm; box-sizing: border-box;
    }}
    .cover-img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0.65; }}
    .cover .scrim {{ position: absolute; inset: 0; background: linear-gradient(180deg, transparent 30%, {primary} 95%); }}
    .cover .meta {{ position: relative; }}
    .cover .accent-bar {{ width: 80px; height: 6px; background: {accent}; margin-bottom: 16px; }}
    .cover h1 {{ font-size: 38px; line-height: 1.1; margin: 0 0 12px 0; max-width: 80%; }}
    .cover .lede {{ font-size: 14px; opacity: 0.85; max-width: 80%; }}
    main {{ padding: 0; }}
    h1 {{ color: {primary}; font-size: 24px; margin: 0 0 0.4em; border-bottom: 3px solid {accent}; padding-bottom: 6px; }}
    h2 {{ color: {primary}; font-size: 18px; margin-top: 1.4em; }}
    h3 {{ color: {primary}; font-size: 14px; }}
    p {{ margin: 0.6em 0; font-size: 11pt; }}
    ul, ol {{ padding-left: 1.4em; }}
    li {{ margin: 0.25em 0; font-size: 11pt; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 10.5pt; }}
    th, td {{ border: 1px solid #ddd; padding: 6px 8px; text-align: left; }}
    th {{ background: {accent}22; }}
    blockquote {{ border-left: 4px solid {accent}; margin: 1em 0; padding: 0.4em 1em; color: #444; background: {accent}0a; }}
    .toc {{ page-break-after: always; padding: 0; }}
    .toc h2 {{ color: {primary}; border-bottom: 2px solid {accent}; padding-bottom: 6px; }}
    .toc ol {{ list-style: decimal-leading-zero; padding-left: 1.6em; }}
    .toc ol li {{ margin: 4px 0; color: #333; }}
    .toc ol ol {{ list-style: lower-alpha; }}
    .toc a {{ color: #333; text-decoration: none; }}
  </style>
</head><body>
  <section class="cover">
    {cover_inner}
    <div class="scrim"></div>
    <div class="meta">
      <div class="accent-bar"></div>
      <h1>{title_html}</h1>
      <div class="lede">{description_html}</div>
    </div>
  </section>
  {toc_html}
  <main>
    {body_html}
  </main>
</body></html>"""


def _build_toc(markdown_body: str, *, accent: str) -> str:
    """Build a 2-level numbered TOC from H2/H3 headings in the markdown source."""
    import re

    headings: list[tuple[int, str]] = []
    for line in markdown_body.splitlines():
        m = re.match(r"^(#{2,3})\s+(.+?)\s*#*\s*$", line)
        if m:
            level = len(m.group(1))
            text = m.group(2).strip()
            if text:
                headings.append((level, text))
    if not headings:
        return ""
    parts: list[str] = ['<section class="toc"><h2>Содержание</h2><ol>']
    in_h3 = False
    for level, text in headings:
        if level == 2:
            if in_h3:
                parts.append("</ol></li>")
                in_h3 = False
            parts.append(f"<li>{escape(text)}")
        else:  # H3
            if not in_h3:
                parts.append("<ol>")
                in_h3 = True
            parts.append(f"<li>{escape(text)}</li>")
    if in_h3:
        parts.append("</ol></li>")
    parts.append("</ol></section>")
    # The accent arg is unused at runtime — TOC inherits via CSS — but kept in
    # the signature for symmetry with future per-niche styling.
    _ = accent
    return "".join(parts)


def generate_cover_url(*, title: str, niche_slug: str, style_config: dict) -> str:
    """Generate a cover via HF inference + Pillow text overlay, upload to storage.

    Returns "" if HUGGINGFACE_API_KEY is not configured (the caller already
    handles the no-cover case)."""
    from app.modules.cover_generator import CoverRequest, generate_and_upload_cover

    return generate_and_upload_cover(
        CoverRequest(title=title, niche_slug=niche_slug, style_config=style_config)
    )
