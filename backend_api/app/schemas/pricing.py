from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class ProductOut(BaseModel):
    master_product_id: str
    canonical_name: str
    category: str
    brand: str
    pack_size_label: str
    is_bundle: bool
    platform_count: int
    observation_count: int


class PaginatedProducts(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[ProductOut]


class PriceOut(BaseModel):
    record_id: str
    master_product_id: str
    canonical_name: str
    platform_name: str
    category: str
    brand: str
    crawl_date: date
    price: Decimal
    original_price: Decimal
    discount_pct: Decimal
    crawled_at: datetime


class PaginatedPrices(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[PriceOut]


class RecommendationOut(BaseModel):
    recommendation_id: str
    master_product_id: str
    canonical_name: str
    category: str
    recommendation_date: date
    competitor_min_price: Decimal
    competitor_median_price: Decimal
    competitor_max_price: Decimal
    recommended_price: Decimal
    model_version: str
    generated_at: datetime


class PaginatedRecommendations(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[RecommendationOut]


class RecommendationRunRequest(BaseModel):
    discount_below_median_pct: float = Field(default=3.0, ge=0.0, le=30.0)
    margin_floor_pct: float = Field(default=95.0, ge=80.0, le=100.0)
    model_version: str = Field(default="api_batch_v1.0", min_length=3, max_length=64)


class RecommendationRunResponse(BaseModel):
    status: str
    model_version: str
    recommendation_date: date
    products_processed: int
    triggered_by_role: str
    generated_at: datetime
