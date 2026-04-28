from fastapi import APIRouter

from app.api.routes import (
    analytics,
    articles,
    auth_users,
    billing,
    health,
    news,
    niches,
    products,
    system,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(system.router, prefix="/system", tags=["system"])
api_router.include_router(auth_users.router, prefix="/auth", tags=["auth"])
api_router.include_router(billing.router, prefix="/billing", tags=["billing"])
api_router.include_router(niches.router, prefix="/niches", tags=["niches"])
api_router.include_router(articles.router, prefix="/articles", tags=["articles"])
api_router.include_router(products.router, prefix="/products", tags=["products"])
api_router.include_router(news.router, prefix="/news", tags=["news"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
