from fastapi import FastAPI

from app.api.v1.routes import router as v1_router

app = FastAPI(
    title="BFI Competitor Price Analytics API",
    version="1.0.0",
    description="API analitik harga kompetitor (hanya membaca schema gold) dengan API Key RBAC.",
)

app.include_router(v1_router)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "bfi-price-api"}
