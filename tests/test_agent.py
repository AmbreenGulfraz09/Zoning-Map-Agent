import pytest
from app.agent.zoning_agent import ZoningMapAgent
from app.services.pdf_downloader import PDFDownloaderService
from app.services.pdf_parser import PDFParserService


def test_pdf_downloader_sanitize():
    downloader = PDFDownloaderService()
    clean_name = downloader.sanitize_filename("Princeton TX Zoning Map 2024 (Official)")
    assert "Princeton_TX_Zoning_Map_2024" in clean_name


def test_pdf_parser_nonexistent():
    parser = PDFParserService()
    info = parser.extract_pdf_info("nonexistent_file.pdf")
    assert info["creation_date"] is None
    assert info["extracted_years"] == []


def test_agent_initialization():
    agent = ZoningMapAgent()
    assert agent.search_service is not None
    assert agent.downloader is not None
    assert agent.pdf_parser is not None
