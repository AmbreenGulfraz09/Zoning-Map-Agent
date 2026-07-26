from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.api.router import api_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Agentic API to search, extract, download, and evaluate zoning maps for Princeton, TX with minimal LLM calls.",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Router
app.include_router(api_router, prefix=settings.API_V1_STR)

# Serve downloads directory as static files
app.mount("/downloads", StaticFiles(directory=str(settings.DOWNLOAD_DIR)), name="downloads")


@app.get("/", tags=["Root"])
def read_root():
    return {
        "message": f"Welcome to {settings.PROJECT_NAME}",
        # "docs": "/docs",
        # "health": f"{settings.API_V1_STR}/health",
        # "search_endpoint": f"{settings.API_V1_STR}/zoning-map/search"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
