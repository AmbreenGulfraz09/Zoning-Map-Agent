import time
import json
from typing import List, Optional
from app.core.config import settings
from app.core.logging import logger
from app.schemas.zoning import (
    MapVersionInfo,
    ExtractedMapList,
    LatestMapDecision,
    ZoningAgentResponse
)
from app.services.tavily_search import TavilySearchService
from app.services.pdf_downloader import PDFDownloaderService
from app.services.pdf_parser import PDFParserService
from app.agent.prompts import (
    MAP_EXTRACTION_SYSTEM_PROMPT,
    MAP_EXTRACTION_USER_PROMPT,
    LATEST_MAP_DECISION_PROMPT
)

try:
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain_core.messages import SystemMessage, HumanMessage
except ImportError:
    ChatGoogleGenerativeAI = None


class ZoningMapAgent:
    """Agent orchestrating web search, PDF downloading, metadata parsing, and LLM evaluation."""

    def __init__(self):
        self.search_service = TavilySearchService()
        self.downloader = PDFDownloaderService()
        self.pdf_parser = PDFParserService()
        
        # Initialize Gemini LLM if key is configured
        self.llm = None
        if ChatGoogleGenerativeAI and settings.GEMINI_API_KEY:
            try:
                self.llm = ChatGoogleGenerativeAI(
                    model=settings.GEMINI_MODEL,
                    google_api_key=settings.GEMINI_API_KEY,
                    # temperature=0.1
                )
                logger.info(f"Initialized Gemini LLM ({settings.GEMINI_MODEL})")
            except Exception as e:
                logger.warning(f"Failed to initialize ChatGoogleGenerativeAI: {e}")

    def run(self) -> ZoningAgentResponse:
        """Executes the full agent workflow with minimal LLM calls."""
        start_time = time.time()
        llm_calls_count = 0

        # Step 1: Web Search (0 LLM Calls)
        search_results = self.search_service.search_zoning_maps()
        logger.info(f"Retrieved {len(search_results)} search results for Princeton TX zoning map")

        # Step 2: Extraction (1 LLM Call)
        maps_list, extracted_by_llm = self._extract_candidate_maps(search_results)
        if extracted_by_llm:
            llm_calls_count += 1

        # Step 3: Process & Download Maps (0 LLM Calls)
        downloaded_count = 0
        non_pdf_count = 0

        filtered_maps_list = []
        for m in maps_list:
            # Check if URL is PDF (ends with .pdf, contains DocumentCenter/View, or marked as pdf)
            is_pdf_url = m.url.lower().endswith(".pdf") or "documentcenter/view" in m.url.lower() or m.file_type == "pdf"
            
            if is_pdf_url:
                m.file_type = "pdf"
                success, path, notes = self.downloader.download_pdf(m.url, m.title)
                if success:
                    # Parse PDF for content & metadata date hints
                    info = self.pdf_parser.extract_pdf_info(path)
                    snippet = (info.get("first_page_snippet") or "").upper()

                    # Validate that PDF is actually a map, NOT an ordinance or legal text document
                    if any(legal in snippet for legal in ["AN ORDINANCE OF THE CITY COUNCIL", "ORDINANCE NO", "BE IT ORDAINED", "NOTICE OF PUBLIC HEARINGS"]):
                        logger.warning(f"Discarding non-map PDF (ordinance/legal text): {path}")
                        if os.path.exists(path):
                            try:
                                os.remove(path)
                            except Exception:
                                pass
                        continue

                    m.is_downloadable = True
                    m.download_path = path
                    downloaded_count += 1
                    
                    if info.get("extracted_years") and not m.publication_year:
                        m.publication_year = info["extracted_years"][0]
                        m.publication_date = str(info["extracted_years"][0])
                    m.version_notes = f"Downloaded PDF. {notes}. PDF Metadata years: {info.get('extracted_years')}"
                    filtered_maps_list.append(m)
                else:
                    m.is_downloadable = False
                    m.version_notes = f"PDF download attempt failed: {notes}"
                    non_pdf_count += 1
                    filtered_maps_list.append(m)
            else:
                m.is_downloadable = False
                non_pdf_count += 1
                if not m.version_notes:
                    m.version_notes = "Non-PDF resource (e.g. interactive Web GIS or HTML web page). Cannot be downloaded as static PDF."
                filtered_maps_list.append(m)

        maps_list = filtered_maps_list

        # Step 4: Determine Latest Zoning Map (0 or 1 LLM Call)
        latest_map = None
        reasoning = ""

        if not maps_list:
            reasoning = "No zoning map versions could be found for Princeton, TX in the search results."
        elif len(maps_list) == 1:
            latest_map = maps_list[0]
            reasoning = (
                "Only one version of the Princeton, TX zoning map was discovered on the web. "
                f"Format: {latest_map.file_type.upper()}. "
                + (f"Downloaded and saved to '{latest_map.download_path}'." if latest_map.is_downloadable else "Note: This version is a non-downloadable web resource.")
            )
        else:
            # Multiple versions found: decide latest
            decision, decision_llm_used = self._determine_latest_map(maps_list)
            if decision_llm_used:
                llm_calls_count += 1

            if decision and 0 <= decision.latest_map_index < len(maps_list):
                latest_map = maps_list[decision.latest_map_index]
                reasoning = decision.reasoning
            else:
                # Fallback: Pick newest year or interactive map
                latest_map = max(maps_list, key=lambda x: x.publication_year or (2025 if x.file_type == "web_interactive" else 2000))
                reasoning = f"Selected '{latest_map.title}' as latest map based on publication date heuristic ({latest_map.publication_year or 'Live'})."

        execution_time = round(time.time() - start_time, 2)

        return ZoningAgentResponse(
            target_location="Princeton, TX",
            total_maps_found=len(maps_list),
            downloaded_pdf_count=downloaded_count,
            non_pdf_count=non_pdf_count,
            maps=maps_list,
            latest_map=latest_map,
            latest_map_reasoning=reasoning,
            llm_calls_made=llm_calls_count,
            execution_time_seconds=execution_time
        )

    def _extract_candidate_maps(self, search_results: list) -> tuple[List[MapVersionInfo], bool]:
        """Extract candidate map versions using LLM structured output or heuristic fallback."""
        if not search_results:
            return self._heuristic_fallback_extraction([]), False

        formatted_search = "\n\n".join([
            f"Title: {r.get('title')}\nURL: {r.get('url')}\nContent: {r.get('content')}"
            for r in search_results
        ])

        if self.llm:
            try:
                logger.info("Executing LLM Call #1: Candidate Map Extraction")
                structured_llm = self.llm.with_structured_output(ExtractedMapList)
                messages = [
                    SystemMessage(content=MAP_EXTRACTION_SYSTEM_PROMPT),
                    HumanMessage(content=MAP_EXTRACTION_USER_PROMPT.format(search_data=formatted_search))
                ]
                res: ExtractedMapList = structured_llm.invoke(messages)
                if res and res.detected_maps:
                    return res.detected_maps, True
            except Exception as e:
                logger.error(f"LLM extraction failed: {e}. Falling back to heuristic extraction.")

        # Fallback if LLM unavailable or fails
        return self._heuristic_fallback_extraction(search_results), False

    def _heuristic_fallback_extraction(self, search_results: list) -> List[MapVersionInfo]:
        """Deterministic heuristic parsing of search results when LLM is unavailable."""
        maps = []
        seen_urls = set()

        # Strict keywords that indicate non-zoning documents to exclude
        exclude_keywords = [
            "notice", "agenda", "public hearing", "board of adjustment", "subdivision", 
            "water", "wastewater", "site map", "ordinance", "ordinances", "future land use plan", 
            "land use plan", "thoroughfare", "roadway", "code of ordinances", "commission", "dashboard"
        ]

        for r in search_results:
            url = r.get("url", "")
            title = r.get("title", "Princeton TX Zoning Map")
            content = r.get("content", "")

            if not url or url in seen_urls:
                continue

            # Ensure Princeton TX context
            combined_text = (title + " " + url + " " + content).lower()
            if "princeton" not in combined_text:
                continue

            # Exclude non-map documents (agendas, notices, ordinances, board letters)
            if any(ex in combined_text for ex in exclude_keywords):
                continue

            # Require strict zoning map focus
            if not any(k in combined_text for k in ["zoning", "overlay"]):
                continue

            seen_urls.add(url)
            is_pdf = url.lower().endswith(".pdf") or "documentcenter/view" in url.lower() or "pdf" in content.lower()
            is_arcgis = "arcgis" in url.lower() or "web map" in title.lower()

            file_type = "pdf" if is_pdf else ("web_interactive" if is_arcgis else "other")
            
            # Extract year from title or content
            import re
            years = re.findall(r'\b(20[0-2][0-9])\b', title + " " + content)
            pub_year = int(years[0]) if years else None

            maps.append(MapVersionInfo(
                title=title,
                url=url,
                file_type=file_type,
                is_downloadable=is_pdf,
                publication_year=pub_year,
                publication_date=str(pub_year) if pub_year else ("Live" if is_arcgis else None),
                version_notes="Extracted via heuristic fallback",
                is_official_princeton_tx=True
            ))

        return maps

    def _determine_latest_map(self, maps: List[MapVersionInfo]) -> tuple[Optional[LatestMapDecision], bool]:
        """Uses LLM to evaluate and determine the latest zoning map among candidates."""
        if not maps:
            return None, False

        candidates_formatted = "\n\n".join([
            f"Index [{i}]:\nTitle: {m.title}\nURL: {m.url}\nType: {m.file_type}\nDownloadable PDF: {m.is_downloadable}\nPublication Date/Year: {m.publication_date or m.publication_year or 'Unknown'}\nNotes: {m.version_notes}"
            for i, m in enumerate(maps)
        ])

        if self.llm:
            try:
                logger.info("Executing LLM Call #2: Latest Map Version Evaluation")
                structured_llm = self.llm.with_structured_output(LatestMapDecision)
                prompt_text = LATEST_MAP_DECISION_PROMPT.format(candidates_text=candidates_formatted)
                res: LatestMapDecision = structured_llm.invoke(prompt_text)
                return res, True
            except Exception as e:
                logger.error(f"LLM decision evaluation failed: {e}")

        # Deterministic Fallback if LLM unavailable
        best_idx = 0
        max_year = -1
        for i, m in enumerate(maps):
            # Prefer interactive web map or latest year
            yr = m.publication_year or (2025 if m.file_type == "web_interactive" else 2000)
            if yr > max_year:
                max_year = yr
                best_idx = i

        fallback_decision = LatestMapDecision(
            latest_map_index=best_idx,
            reasoning=f"Selected candidate index [{best_idx}] ({maps[best_idx].title}) as the latest based on publication date heuristic ({max_year})."
        )
        return fallback_decision, False
