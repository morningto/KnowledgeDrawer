"""Tests for the fetcher module."""

from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from knowledgedrawer.fetcher import get_fetcher, WebFetcher, PdfFetcher, DocxFetcher, TxtFetcher
from knowledgedrawer.models import RawContent

FIXTURES = Path(__file__).parent / "fixtures"


class TestGetFetcher:
    def test_url_returns_web_fetcher(self):
        assert isinstance(get_fetcher("https://example.com"), WebFetcher)

    def test_http_url_returns_web_fetcher(self):
        assert isinstance(get_fetcher("http://example.com"), WebFetcher)

    def test_pdf_returns_pdf_fetcher(self):
        assert isinstance(get_fetcher("/path/to/file.pdf"), PdfFetcher)

    def test_docx_returns_docx_fetcher(self):
        assert isinstance(get_fetcher("/path/to/file.docx"), DocxFetcher)

    def test_txt_returns_txt_fetcher(self):
        assert isinstance(get_fetcher("/path/to/file.txt"), TxtFetcher)

    def test_unknown_extension_returns_txt_fetcher(self):
        assert isinstance(get_fetcher("/path/to/file.md"), TxtFetcher)


class TestTxtFetcher:
    def test_fetch_existing_file(self):
        fetcher = TxtFetcher()
        result = fetcher.fetch(str(FIXTURES / "sample.txt"))

        assert isinstance(result, RawContent)
        assert result.source_type == "txt"
        assert result.title == "sample"
        assert "Transformer" in result.text
        assert result.metadata["file_size"] > 0

    def test_fetch_missing_file(self):
        fetcher = TxtFetcher()
        with pytest.raises(FileNotFoundError):
            fetcher.fetch("/nonexistent/path.txt")


class TestWebFetcher:
    def test_fetch_parses_html(self, tmp_path):
        html_file = FIXTURES / "sample.html"
        html_content = html_file.read_bytes()

        mock_response = MagicMock()
        mock_response.text = html_content.decode("utf-8")
        mock_response.raise_for_status = MagicMock()

        with patch("knowledgedrawer.fetcher.web.requests.get", return_value=mock_response):
            fetcher = WebFetcher()
            result = fetcher.fetch("https://example.com/transformer")

        assert result.source_type == "web"
        assert "Transformer" in result.text
        # Nav and footer should be removed
        assert "Navigation links here" not in result.text
        assert "Footer content" not in result.text

    def test_fetch_extracts_title(self):
        mock_response = MagicMock()
        mock_response.text = "<html><head><title>Test Page</title></head><body><p>Content</p></body></html>"
        mock_response.raise_for_status = MagicMock()

        with patch("knowledgedrawer.fetcher.web.requests.get", return_value=mock_response):
            fetcher = WebFetcher()
            result = fetcher.fetch("https://example.com")

        assert result.title == "Test Page"

    def test_fetch_raises_on_http_error(self):
        import requests as req
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = req.HTTPError("404")

        with patch("knowledgedrawer.fetcher.web.requests.get", return_value=mock_response):
            fetcher = WebFetcher()
            with pytest.raises(req.HTTPError):
                fetcher.fetch("https://example.com/404")


class TestPdfFetcher:
    def test_fetch_missing_file(self):
        fetcher = PdfFetcher()
        with pytest.raises(FileNotFoundError):
            fetcher.fetch("/nonexistent/file.pdf")

    def test_fetch_pdf(self, tmp_path):
        """Test with a mock pdfplumber PDF."""
        pdf_path = str(tmp_path / "test.pdf")
        Path(pdf_path).touch()  # create empty file so path check passes

        mock_page = MagicMock()
        mock_page.extract_text.return_value = "Page 1 content"

        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page]
        mock_pdf.metadata = {"Title": "Test PDF", "Author": "Test Author"}
        mock_pdf.__enter__ = lambda s: mock_pdf
        mock_pdf.__exit__ = MagicMock(return_value=False)

        with patch("knowledgedrawer.fetcher.pdf.pdfplumber.open", return_value=mock_pdf):
            fetcher = PdfFetcher()
            result = fetcher.fetch(pdf_path)

        assert result.source_type == "pdf"
        assert result.title == "Test PDF"
        assert "Page 1 content" in result.text
        assert result.metadata["page_count"] == 1


class TestDocxFetcher:
    def test_fetch_missing_file(self):
        fetcher = DocxFetcher()
        with pytest.raises(FileNotFoundError):
            fetcher.fetch("/nonexistent/file.docx")

    def test_fetch_docx(self, tmp_path):
        docx_path = str(tmp_path / "test.docx")
        Path(docx_path).touch()

        mock_para = MagicMock()
        mock_para.text = "This is a test paragraph."

        mock_props = MagicMock()
        mock_props.title = "Test Document"
        mock_props.author = "Test Author"
        mock_props.created = None

        mock_doc = MagicMock()
        mock_doc.paragraphs = [mock_para]
        mock_doc.tables = []
        mock_doc.core_properties = mock_props

        with patch("knowledgedrawer.fetcher.docx.docx.Document", return_value=mock_doc):
            fetcher = DocxFetcher()
            result = fetcher.fetch(docx_path)

        assert result.source_type == "docx"
        assert result.title == "Test Document"
        assert "test paragraph" in result.text
