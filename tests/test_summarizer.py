"""Tests for the summarizer module (Claude API mocked)."""

from __future__ import annotations

import json
import pytest
from unittest.mock import MagicMock, patch, call

from knowledgedrawer.models import TechConcept, KnowledgeSummary
from knowledgedrawer.summarizer import Summarizer


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_claude_response(text: str):
    content_block = MagicMock()
    content_block.text = text
    response = MagicMock()
    response.content = [content_block]
    return response


MOCK_CONCEPTS_JSON = json.dumps([
    {"id": 1, "name": "Self-Attention", "one_line": "关注序列中不同位置的机制"},
    {"id": 2, "name": "Positional Encoding", "one_line": "为Token注入位置信息"},
])

# Phase 2 response: no concept_explanations (always empty from Phase 2)
MOCK_SUMMARY_JSON = json.dumps({
    "topic": "Transformer 架构",
    "core_principles": [
        {"name": "自注意力", "summary": "关注序列关系", "details": "详细解释"}
    ],
    "improvements": [
        {"previous_tech": "RNN", "aspect": "并行化", "description": "支持并行"}
    ],
    "limitations": ["内存开销大", "需要大量数据"],
    "industry_applications": [
        {"industry": "NLP", "use_case": "翻译", "example": "Google Translate"}
    ],
    "tips": [
        {"title": "学习率", "content": "使用 warmup"},
        {"title": "批次大小", "content": "尽量大"},
        {"title": "注意力头", "content": "8或16头"},
    ],
    "references": [
        {"title": "Attention Is All You Need", "citation": "Vaswani 2017", "url": None}
    ],
    "concept_explanations": [],
})

# Phase 3 response: one concept explanation
MOCK_EXPLAIN_JSON = json.dumps([
    {
        "name": "Self-Attention",
        "brief": "加权聚合机制",
        "how_it_works": "Q/K/V计算",
        "analogy": "阅读时关注上下文",
        "relation_to_topic": "核心组件",
    }
])


@pytest.fixture
def mock_summarizer(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    with patch("knowledgedrawer.summarizer.summarizer.anthropic.Anthropic") as MockClient:
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        summarizer = Summarizer()
        summarizer._client = mock_client
        yield summarizer, mock_client


class TestExtractConcepts:
    def test_returns_list_of_tech_concepts(self, mock_summarizer, sample_raw_content):
        summarizer, mock_client = mock_summarizer
        mock_client.messages.create.return_value = _make_claude_response(MOCK_CONCEPTS_JSON)

        concepts = summarizer.extract_concepts(sample_raw_content)

        assert len(concepts) == 2
        assert all(isinstance(c, TechConcept) for c in concepts)
        assert concepts[0].name == "Self-Attention"
        assert concepts[1].id == 2

    def test_strips_code_fences(self, mock_summarizer, sample_raw_content):
        summarizer, mock_client = mock_summarizer
        fenced = f"```json\n{MOCK_CONCEPTS_JSON}\n```"
        mock_client.messages.create.return_value = _make_claude_response(fenced)

        concepts = summarizer.extract_concepts(sample_raw_content)
        assert len(concepts) == 2

    def test_truncates_long_text(self, mock_summarizer, sample_raw_content):
        summarizer, mock_client = mock_summarizer
        mock_client.messages.create.return_value = _make_claude_response(MOCK_CONCEPTS_JSON)

        sample_raw_content.text = "x" * 100_000
        summarizer.extract_concepts(sample_raw_content)

        call_kwargs = mock_client.messages.create.call_args
        user_content = call_kwargs.kwargs["messages"][0]["content"]
        assert len(user_content) < 20_000


class TestGenerateSummary:
    def test_returns_knowledge_summary_without_concepts(
        self, mock_summarizer, sample_raw_content
    ):
        summarizer, mock_client = mock_summarizer
        mock_client.messages.create.return_value = _make_claude_response(MOCK_SUMMARY_JSON)

        summary = summarizer.generate_summary(sample_raw_content, "Transformer 架构")

        assert isinstance(summary, KnowledgeSummary)
        assert summary.topic == "Transformer 架构"
        assert len(summary.core_principles) == 1
        assert summary.concept_explanations == []
        # Only 1 API call (Phase 2 only, no concepts)
        assert mock_client.messages.create.call_count == 1

    def test_concept_explanations_generated_in_phase3(
        self, mock_summarizer, sample_raw_content, sample_concepts
    ):
        summarizer, mock_client = mock_summarizer
        mock_client.messages.create.side_effect = [
            _make_claude_response(MOCK_SUMMARY_JSON),   # Phase 2
            _make_claude_response(MOCK_EXPLAIN_JSON),   # Phase 3, batch 1
            _make_claude_response(MOCK_EXPLAIN_JSON),   # Phase 3, batch 2 (if needed)
        ]

        summary = summarizer.generate_summary(
            sample_raw_content, "Transformer 架构", sample_concepts[:1]
        )

        assert len(summary.concept_explanations) == 1
        assert summary.concept_explanations[0].name == "Self-Attention"

    def test_no_phase3_when_no_concepts_selected(
        self, mock_summarizer, sample_raw_content
    ):
        summarizer, mock_client = mock_summarizer
        mock_client.messages.create.return_value = _make_claude_response(MOCK_SUMMARY_JSON)

        summary = summarizer.generate_summary(sample_raw_content, "Transformer", [])

        assert summary.concept_explanations == []
        assert mock_client.messages.create.call_count == 1

    def test_topic_overridden_by_argument(self, mock_summarizer, sample_raw_content):
        summarizer, mock_client = mock_summarizer
        data = json.loads(MOCK_SUMMARY_JSON)
        data["topic"] = "Original Topic From Claude"
        mock_client.messages.create.return_value = _make_claude_response(json.dumps(data))

        summary = summarizer.generate_summary(sample_raw_content, "My Custom Topic")

        assert summary.topic == "My Custom Topic"

    def test_concepts_batched_by_3(
        self, mock_summarizer, sample_raw_content, sample_concepts
    ):
        """4 concepts → 2 Phase-3 calls (batch of 3 + batch of 1)."""
        summarizer, mock_client = mock_summarizer

        # Build 4 concepts
        four_concepts = sample_concepts + [
            TechConcept(id=4, name="Feed-Forward Network", one_line="位置前馈网络")
        ]
        mock_client.messages.create.side_effect = [
            _make_claude_response(MOCK_SUMMARY_JSON),  # Phase 2
            _make_claude_response(MOCK_EXPLAIN_JSON),  # Phase 3 batch 1 (3 concepts)
            _make_claude_response(MOCK_EXPLAIN_JSON),  # Phase 3 batch 2 (1 concept)
        ]

        summary = summarizer.generate_summary(
            sample_raw_content, "T", four_concepts
        )

        assert mock_client.messages.create.call_count == 3  # 1 + 2 batches


class TestSummarize:
    def test_all_mode_calls_phase3(self, mock_summarizer, sample_raw_content):
        summarizer, mock_client = mock_summarizer
        mock_client.messages.create.side_effect = [
            _make_claude_response(MOCK_CONCEPTS_JSON),  # Phase 1 (2 concepts)
            _make_claude_response(MOCK_SUMMARY_JSON),   # Phase 2
            _make_claude_response(MOCK_EXPLAIN_JSON),   # Phase 3 batch (2 concepts fit in 1 batch)
        ]

        concepts, summary = summarizer.summarize(sample_raw_content, "T", concepts_mode="all")
        assert len(concepts) == 2
        # Phase 1 + Phase 2 + 1 Phase 3 batch = 3 calls
        assert mock_client.messages.create.call_count == 3

    def test_none_mode_skips_phase3(self, mock_summarizer, sample_raw_content):
        summarizer, mock_client = mock_summarizer
        mock_client.messages.create.side_effect = [
            _make_claude_response(MOCK_CONCEPTS_JSON),  # Phase 1
            _make_claude_response(MOCK_SUMMARY_JSON),   # Phase 2
        ]

        concepts, summary = summarizer.summarize(sample_raw_content, "T", concepts_mode="none")
        assert summary.concept_explanations == []
        assert mock_client.messages.create.call_count == 2  # no Phase 3

    def test_indices_mode_passes_correct_concepts_to_phase3(
        self, mock_summarizer, sample_raw_content
    ):
        summarizer, mock_client = mock_summarizer
        mock_client.messages.create.side_effect = [
            _make_claude_response(MOCK_CONCEPTS_JSON),  # Phase 1 (ids 1, 2)
            _make_claude_response(MOCK_SUMMARY_JSON),   # Phase 2
            _make_claude_response(MOCK_EXPLAIN_JSON),   # Phase 3 (id=1 only)
        ]

        concepts, summary = summarizer.summarize(
            sample_raw_content, "T", concepts_mode="indices", concepts_indices=[1]
        )

        # Phase 3 call should mention Self-Attention (id=1) not Positional Encoding (id=2)
        phase3_call = mock_client.messages.create.call_args_list[2]
        user_msg = phase3_call.kwargs["messages"][0]["content"]
        assert "Self-Attention" in user_msg
