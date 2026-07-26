import os
import re
import httpx
from pathlib import Path
from typing import Optional, Tuple
from app.core.config import settings
from app.core.logging import logger


class PDFDownloaderService:
    """Service for downloading and saving PDF zoning map files."""

    def __init__(self, download_dir: Optional[Path] = None):
        self.download_dir = download_dir or settings.DOWNLOAD_DIR
        self.download_dir.mkdir(parents=True, exist_ok=True)

    def sanitize_filename(self, name: str) -> str:
        """Sanitize title or URL string into safe filename."""
        clean = re.sub(r'[^a-zA-Z0-9_\-]', '_', name)
        clean = re.sub(r'_+', '_', clean).strip('_')
        return clean[:80] or "zoning_map"

    def download_pdf(self, url: str, title_hint: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Attempts to download a PDF file from the given URL.
        
        Returns:
            Tuple[is_success, download_path, error_or_notes]
        """
        if not url.startswith("http"):
            return False, None, "Invalid URL format"

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

        try:
            filename_base = self.sanitize_filename(title_hint)
            filename = f"{filename_base}.pdf"
            target_path = self.download_dir / filename

            logger.info(f"Attempting PDF download from: {url}")
            with httpx.Client(timeout=30.0, follow_redirects=True, headers=headers) as client:
                res = client.get(url)
                res.raise_for_status()

                content_type = res.headers.get("content-type", "").lower()
                is_pdf = "pdf" in content_type or res.content.startswith(b"%PDF")

                if not is_pdf:
                    logger.warning(f"URL content is not PDF (content-type: {content_type}): {url}")
                    return False, None, f"Non-PDF format (Content-Type: {content_type})"

                # Write content to file
                with open(target_path, "wb") as f:
                    f.write(res.content)

                logger.info(f"Successfully saved PDF to {target_path} ({len(res.content)} bytes)")
                return True, str(target_path), f"Saved successfully ({len(res.content)} bytes)"

        except Exception as e:
            logger.error(f"Failed to download PDF from {url}: {e}")
            return False, None, str(e)
