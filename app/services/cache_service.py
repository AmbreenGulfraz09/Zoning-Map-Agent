from typing import Optional
from app.schemas.zoning import ZoningAgentResponse


class ZoningResultCache:
    """In-memory singleton store for caching agent search results."""
    
    _instance: Optional["ZoningResultCache"] = None
    _last_result: Optional[ZoningAgentResponse] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ZoningResultCache, cls).__new__(cls)
        return cls._instance

    def set_result(self, result: ZoningAgentResponse) -> None:
        """Stores the latest zoning agent response."""
        self._last_result = result

    def get_result(self) -> Optional[ZoningAgentResponse]:
        """Retrieves the cached zoning agent response, if available."""
        return self._last_result

    def clear(self) -> None:
        """Clears the cached result."""
        self._last_result = None


# Global cache instance
result_cache = ZoningResultCache()
