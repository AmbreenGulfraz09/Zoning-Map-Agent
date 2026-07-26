from typing import Literal, Optional
from pydantic import BaseModel, Field


MapFileType = Literal["pdf", "web_interactive", "image", "other"]


class MapVersionInfo(BaseModel):
    """Details about a discovered zoning map version."""
    title: str = Field(description="Name or title of the zoning map version")
    url: str = Field(description="Direct URL to the map document or interactive page")
    file_type: MapFileType = Field(description="Type of map resource (pdf, web_interactive, image, other)")
    is_downloadable: bool = Field(default=False, description="Whether the file can be downloaded locally (PDFs)")
    download_path: Optional[str] = Field(default=None, description="Local file path if downloaded")
    publication_date: Optional[str] = Field(default=None, description="Date/Year string of the map version (e.g. 2024, May 2023)")
    publication_year: Optional[int] = Field(default=None, description="Numerical year extracted for sorting (e.g. 2024)")
    version_notes: Optional[str] = Field(default=None, description="Additional context or notes regarding this version")
    is_official_princeton_tx: bool = Field(default=True, description="Confirms this is for Princeton, TX municipal zoning")


class ExtractedMapList(BaseModel):
    """Structured response from LLM candidate extraction."""
    detected_maps: list[MapVersionInfo] = Field(
        default_factory=list, 
        description="List of Princeton TX zoning maps extracted from web search data"
    )


class LatestMapDecision(BaseModel):
    """Structured decision from LLM comparing candidate maps."""
    latest_map_index: int = Field(description="Zero-based index of the map identified as the latest version")
    reasoning: str = Field(description="Detailed explanation of why this map was determined to be the latest version")


class ZoningAgentResponse(BaseModel):
    """Final output response schema for the Zoning Map Agent."""
    target_location: str = "Princeton, TX"
    total_maps_found: int
    downloaded_pdf_count: int
    non_pdf_count: int
    maps: list[MapVersionInfo]
    latest_map: Optional[MapVersionInfo] = None
    latest_map_reasoning: str
    llm_calls_made: int = Field(description="Total LLM calls executed during the search pipeline")
    execution_time_seconds: float = Field(description="Time taken to run agent in seconds")
