import httpx
from bs4 import BeautifulSoup
from typing import List, Dict, Any
from app.core.config import settings
from app.core.logging import logger

try:
    from tavily import TavilyClient
except ImportError:
    TavilyClient = None


class TavilySearchService:
    """Service to execute targeted web searches using Tavily API."""

    def __init__(self):
        self.api_key = settings.TAVILY_API_KEY
        self.client = TavilyClient(api_key=self.api_key) if (TavilyClient and self.api_key) else None

    def search_zoning_maps(self, query: str = "Princeton TX official zoning map pdf site:princetontx.gov OR arcgis.com") -> List[Dict[str, Any]]:
        """Perform search for zoning maps of Princeton, TX."""
        results = []
        
        # Primary search via Tavily
        if self.client:
            try:
                logger.info(f"Running Tavily search for query: '{query}'")
                response = self.client.search(
                    query=query,
                    search_depth="advanced",
                    include_domains=["princetontx.gov", "arcgis.com", "collin-county.net"],
                    max_results=10
                )
                raw_results = response.get("results", [])
                for item in raw_results:
                    results.append({
                        "title": item.get("title", ""),
                        "url": item.get("url", ""),
                        "content": item.get("content", ""),
                        "score": item.get("score", 0)
                    })
                logger.info(f"Tavily returned {len(results)} results")
            except Exception as e:
                logger.error(f"Error during Tavily search: {e}")
        
        # Secondary backup search / direct scraping if Tavily yields few results
        if len(results) < 3:
            logger.info("Executing direct search queries to ensure comprehensive coverage...")
            backup_queries = [
                "zoning map Princeton Texas pdf",
                "City of Princeton TX Planning Zoning Map arcgis"
            ]
            if self.client:
                for b_query in backup_queries:
                    try:
                        b_res = self.client.search(query=b_query, max_results=5)
                        for item in b_res.get("results", []):
                            if not any(r["url"] == item.get("url") for r in results):
                                results.append({
                                    "title": item.get("title", ""),
                                    "url": item.get("url", ""),
                                    "content": item.get("content", ""),
                                    "score": item.get("score", 0)
                                })
                    except Exception as err:
                        logger.warning(f"Backup search failed for '{b_query}': {err}")

        # Also attempt direct scrape of main princetontx.gov maps section if accessible
        direct_scraped = self._scrape_official_maps_page()
        for d in direct_scraped:
            if not any(r["url"] == d["url"] for r in results):
                results.append(d)

        return results

    def _scrape_official_maps_page(self) -> List[Dict[str, Any]]:
        """Directly fetch official princetontx.gov maps section links."""
        scraped = []
        target_urls = [
            "https://www.princetontx.gov/315/Maps-of-Princeton",
            "https://www.princetontx.gov/185/Planning-Zoning"
        ]
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=headers) as client:
            for target_url in target_urls:
                try:
                    res = client.get(target_url)
                    if res.status_code == 200:
                        soup = BeautifulSoup(res.text, "html.parser")
                        for link in soup.find_all("a", href=True):
                            href = link["href"].strip()
                            text = link.get_text(strip=True)
                            
                            # Strict filter: Include ONLY actual zoning maps, exclude ordinances, utility maps, and general land use plans
                            text_lower = text.lower()
                            href_lower = href.lower()
                            
                            is_excluded = any(ex in text_lower or ex in href_lower for ex in [
                                "ordinance", "water", "wastewater", "subdivision", "roadway", 
                                "thoroughfare", "site map", "agenda", "notice", "future land use plan", "land use plan"
                            ])
                            
                            is_zoning_map = (any(k in text_lower or k in href_lower for k in ["zoning", "overlay"]) or "zoning-map" in href_lower) and not is_excluded
                            
                            if is_zoning_map:
                                # Resolve full absolute URL
                                if href.startswith("http"):
                                    full_url = href
                                elif href.startswith("/"):
                                    full_url = f"https://www.princetontx.gov{href}"
                                else:
                                    full_url = f"https://www.princetontx.gov/{href}"

                                scraped.append({
                                    "title": text or "Princeton TX Official Zoning Map Link",
                                    "url": full_url,
                                    "content": f"Official map link from City of Princeton: {text} ({target_url})",
                                    "score": 1.0
                                })
                except Exception as e:
                    logger.debug(f"Direct scrape of {target_url} failed: {e}")

        return scraped
