from fastapi import APIRouter
from app.api.endpoints import health, zoning

api_router = APIRouter()

# Include endpoint routers
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(zoning.router, prefix="/zoning-map", tags=["Zoning Map Agent"])
