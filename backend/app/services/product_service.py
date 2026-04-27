from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.niche import Niche
from app.models.product import Product
from app.modules.product_forge import ProductDraft, generate_cover_url, render_pdf
from app.modules.storage import get_storage
from app.services.ai_engine import get_ai_engine


@dataclass
class GenerateProductRequest:
    niche_id: int
    type: str  # pdf | checklist | planner
    title: str
    target_audience: str = "общая аудитория"
    extra_instructions: str = ""
    mode_override: str | None = None


_PRODUCT_SYSTEM_PROMPT = """\
Ты — продакт-дизайнер цифровых продуктов. Делаешь чек-листы, гайды и планеры,
которые продаются на Etsy и Creative Market. Пишешь чётко, по делу, без воды.
Структура: короткое введение → блоки с задачами → финальный чек-листинг.
Возвращай готовый Markdown с H1/H2 и списками."""


def generate_product(
    db: Session, req: GenerateProductRequest, *, output_dir: Path | None = None
) -> Product:
    niche = db.get(Niche, req.niche_id)
    if niche is None:
        raise ValueError(f"Niche {req.niche_id} not found")

    user_prompt = (
        f"Сделай цифровой продукт типа «{req.type}» в нише «{niche.name}».\n"
        f"Заголовок: {req.title}\n"
        f"Аудитория: {req.target_audience}\n"
    )
    if req.extra_instructions:
        user_prompt += f"Дополнительно: {req.extra_instructions}\n"

    engine = get_ai_engine()
    result = engine.complete(
        system=_PRODUCT_SYSTEM_PROMPT,
        user=user_prompt,
        max_tokens=4000,
        temperature=0.7,
        mode_override=req.mode_override,
    )

    draft = ProductDraft(
        type=req.type,
        title=req.title,
        description=user_prompt,
        body_markdown=result.text,
        style_config=niche.style_config or {},
    )
    pdf_dir = output_dir or Path(settings.storage_local_dir) / "products"
    pdf_path = render_pdf(draft, pdf_dir)

    storage = get_storage()
    pdf_bytes = pdf_path.read_bytes()
    content_type = "application/pdf" if pdf_path.suffix == ".pdf" else "text/html"
    pdf_key = f"products/{niche.slug}/{pdf_path.name}"
    pdf_url = storage.put_bytes(pdf_key, pdf_bytes, content_type)

    cover_url = generate_cover_url(
        title=req.title, niche_slug=niche.slug, style_config=niche.style_config or {}
    )

    product = Product(
        niche_id=niche.id,
        type=req.type,
        title=req.title,
        description=result.text,
        files=[pdf_url],
        cover_url=cover_url,
        status="draft",
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product
