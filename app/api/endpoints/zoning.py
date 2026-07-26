import os
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from app.schemas.zoning import ZoningAgentResponse
from app.agent.zoning_agent import ZoningMapAgent
from app.core.config import settings
from app.core.logging import logger
from app.services.cache_service import result_cache

router = APIRouter()


@router.post("/search", response_model=ZoningAgentResponse, summary="Search and Process Zoning Maps")
def search_zoning_maps():
    """
    Unified Primary Endpoint:
    1. Searches the web for Princeton TX zoning map resources.
    2. Identifies static PDFs and interactive web maps.
    3. Downloads PDF files locally into the downloads directory.
    4. Evaluates all discovered versions to identify the latest zoning map.
    5. Caches the result in memory for zero-cost instant lookup.
    """
    try:
        agent = ZoningMapAgent()
        result = agent.run()
        # Save to in-memory result cache
        result_cache.set_result(result)
        return result
    except Exception as e:
        logger.error(f"Error running Zoning Map Agent endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/latest", summary="Get Latest Princeton TX Zoning Map")
def get_latest_zoning_map():
    """
    Zero-Call Cache Lookup:
    Fetches the latest map recommendation from the cached search result.
    If search has already run, returns in 0ms without making duplicate LLM or Web Search calls.
    """
    try:
        cached = result_cache.get_result()
        if cached:
            logger.info("Serving /latest zoning map from in-memory cache (0 LLM/Tavily calls)")
            return {
                "target_location": cached.target_location,
                "latest_map": cached.latest_map,
                "reasoning": cached.latest_map_reasoning,
                "total_versions_evaluated": cached.total_maps_found,
                "llm_calls_made": 0,
                "from_cache": True
            }
        
        # If cache is empty, run search pipeline once and cache result
        logger.info("Cache empty. Executing agent search pipeline once for /latest endpoint...")
        agent = ZoningMapAgent()
        result = agent.run()
        result_cache.set_result(result)
        return {
            "target_location": result.target_location,
            "latest_map": result.latest_map,
            "reasoning": result.latest_map_reasoning,
            "total_versions_evaluated": result.total_maps_found,
            "llm_calls_made": result.llm_calls_made,
            "from_cache": False
        }
    except Exception as e:
        logger.error(f"Error fetching latest zoning map: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/download/{filename}", summary="Download Saved PDF Map")
def download_saved_map(filename: str):
    """Serves a downloaded PDF zoning map file from local storage."""
    file_path = settings.DOWNLOAD_DIR / filename
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail=f"Requested PDF map file '{filename}' was not found.")
    
    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=filename
    )
