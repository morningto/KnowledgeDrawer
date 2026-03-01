"""Tests for the visualizer module (Claude API mocked)."""

from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from knowledgedrawer.visualizer import Visualizer
from knowledgedrawer.visualizer.visualizer import _slugify, _strip_code_fences


# ---------------------------------------------------------------------------
# Unit tests for helpers
# ---------------------------------------------------------------------------

class TestSlugify:
    def test_lowercase_and_underscore(self):
        assert _slugify("Transformer 架构") == "transformer_架构"

    def test_replaces_slashes(self):
        assert _slugify("A/B Test") == "a_b_test"

    def test_collapses_repeated_underscores(self):
        assert _slugify("hello   world") == "hello_world"

    def test_empty_string_returns_topic(self):
        assert _slugify("") == "topic"


class TestStripCodeFences:
    def test_strips_json_fence(self):
        result = _strip_code_fences("```json\n{}\n```")
        assert result == "{}"

    def test_strips_html_fence(self):
        result = _strip_code_fences("```html\n<div></div>\n```")
        assert result == "<div></div>"

    def test_no_fence_passthrough(self):
        result = _strip_code_fences("<div>content</div>")
        assert result == "<div>content</div>"


# ---------------------------------------------------------------------------
# Integration-level tests (Claude mocked)
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_visualizer(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    with patch("knowledgedrawer.visualizer.visualizer.anthropic.Anthropic") as MockClient:
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        viz = Visualizer()
        viz._client = mock_client
        yield viz, mock_client


def _make_response(html: str):
    block = MagicMock()
    block.text = html
    resp = MagicMock()
    resp.content = [block]
    return resp


class TestVisualizerGenerate:
    def test_creates_output_directory(self, mock_visualizer, sample_summary, tmp_path):
        viz, mock_client = mock_visualizer
        mock_client.messages.create.return_value = _make_response("<p>content</p>")

        dest = viz.generate(sample_summary, tmp_path)

        assert dest.exists()
        assert dest.is_dir()

    def test_generates_all_standard_pages(self, mock_visualizer, sample_summary, tmp_path):
        viz, mock_client = mock_visualizer
        mock_client.messages.create.return_value = _make_response("<p>content</p>")

        dest = viz.generate(sample_summary, tmp_path)
        html_files = {f.name for f in dest.glob("*.html")}

        assert "index.html" in html_files
        assert "principles.html" in html_files
        assert "comparison.html" in html_files
        assert "applications.html" in html_files
        assert "tips.html" in html_files
        assert "references.html" in html_files

    def test_generates_concepts_page_when_present(self, mock_visualizer, sample_summary, tmp_path):
        viz, mock_client = mock_visualizer
        mock_client.messages.create.return_value = _make_response("<p>content</p>")

        # sample_summary has concept_explanations
        dest = viz.generate(sample_summary, tmp_path)
        html_files = {f.name for f in dest.glob("*.html")}

        assert "concepts.html" in html_files

    def test_skips_concepts_page_when_empty(self, mock_visualizer, sample_summary, tmp_path):
        viz, mock_client = mock_visualizer
        mock_client.messages.create.return_value = _make_response("<p>content</p>")

        sample_summary.concept_explanations = []
        dest = viz.generate(sample_summary, tmp_path)
        html_files = {f.name for f in dest.glob("*.html")}

        assert "concepts.html" not in html_files

    def test_html_files_are_self_contained(self, mock_visualizer, sample_summary, tmp_path):
        """Each HTML file should contain the base CSS (no external links)."""
        viz, mock_client = mock_visualizer
        mock_client.messages.create.return_value = _make_response("<p>Mocked content</p>")

        dest = viz.generate(sample_summary, tmp_path)

        for html_file in dest.glob("*.html"):
            content = html_file.read_text(encoding="utf-8")
            # Should have inline style
            assert "<style>" in content
            # Should not reference an external stylesheet
            assert 'rel="stylesheet"' not in content

    def test_slug_based_on_topic(self, mock_visualizer, sample_summary, tmp_path):
        viz, mock_client = mock_visualizer
        mock_client.messages.create.return_value = _make_response("<p>ok</p>")

        dest = viz.generate(sample_summary, tmp_path)
        assert "transformer" in dest.name

    def test_calls_claude_for_each_page(self, mock_visualizer, sample_summary, tmp_path):
        viz, mock_client = mock_visualizer
        mock_client.messages.create.return_value = _make_response("<p>ok</p>")

        viz.generate(sample_summary, tmp_path)

        # 7 pages: index, principles, comparison, applications, tips, references, concepts
        assert mock_client.messages.create.call_count == 7
