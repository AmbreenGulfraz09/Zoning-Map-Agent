import re
from pathlib import Path
from typing import Dict, Any, Optional
from app.core.logging import logger

try:
    import pypdf
except ImportError:
    pypdf = None


class PDFParserService:
    """Service to inspect PDF metadata and extract text for version dates."""

    def extract_pdf_info(self, pdf_path: str) -> Dict[str, Any]:
        """Extract creation metadata and date hints from a PDF file."""
        info = {
            "creation_date": None,
            "mod_date": None,
            "extracted_years": [],
            "first_page_snippet": ""
        }
        
        path = Path(pdf_path)
        if not path.exists() or not pypdf:
            return info

        try:
            reader = pypdf.PdfReader(str(path))
            meta = reader.metadata
            if meta:
                info["creation_date"] = str(meta.creation_date) if meta.creation_date else None
                info["mod_date"] = str(meta.modification_date) if meta.modification_date else None

            # Extract text from first page to find dates/years
            if len(reader.pages) > 0:
                first_page = reader.pages[0].extract_text() or ""
                info["first_page_snippet"] = first_page[:500]
                
                # Regex search for 4-digit years (e.g. 2018, 2020, 2023, 2024, 2025, 2026)
                years = re.findall(r'\b(20[0-2][0-9])\b', first_page)
                if years:
                    info["extracted_years"] = sorted(list(set(int(y) for y in years)), reverse=True)

        except Exception as e:
            logger.warning(f"Error parsing PDF metadata for {pdf_path}: {e}")

        return info
