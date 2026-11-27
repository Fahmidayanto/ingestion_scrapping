from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.core.auth import require_role
from app.schemas.pricing import (
    PaginatedPrices,
    PaginatedProducts,
    PaginatedRecommendations,
    RecommendationRunRequest,
    RecommendationRunResponse,
)
from app.services import gold_service

router = APIRouter(prefix="/api/v1", tags=["Gold Pricing API"])


@router.get("/products", response_model=PaginatedProducts)
def get_products(
    category: str | None = Query(default=None, description="Food, Body Care, Home Care"),
    brand: str | None = Query(default=None),
    search: str | None = Query(default=None, min_length=2),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _role: str = require_role("analyst", "admin"),
):
    return gold_service.list_products(category, brand, search, limit, offset)


@router.get("/prices", response_model=PaginatedPrices)
def get_prices(
    product_id: str | None = Query(default=None),
    platform: str | None = Query(default=None, description="klikindomaret atau tokopedia"),
    category: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _role: str = require_role("analyst", "admin"),
):
    return gold_service.list_prices(product_id, platform, category, start_date, end_date, limit, offset)


@router.get("/recommendations", response_model=PaginatedRecommendations)
def get_recommendations(
    product_id: str | None = Query(default=None),
    recommendation_date: date | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _role: str = require_role("analyst", "admin"),
):
    return gold_service.list_recommendations(product_id, recommendation_date, limit, offset)


@router.post("/recommendations/run", response_model=RecommendationRunResponse)
def run_recommendations(
    payload: RecommendationRunRequest,
    role: str = require_role("admin"),
):
    try:
        result = gold_service.trigger_recommendation_batch(
            discount_below_median_pct=payload.discount_below_median_pct,
            margin_floor_pct=payload.margin_floor_pct,
            model_version=payload.model_version,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {**result, "triggered_by_role": role}
