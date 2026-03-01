"""Three-phase Claude API summarizer with interactive concept selection."""

from __future__ import annotations

import json
import re
from typing import Optional

import anthropic

from knowledgedrawer.config import get_api_key, get_claude_model
from knowledgedrawer.models import (
    ConceptExplanation,
    RawContent,
    TechConcept,
    KnowledgeSummary,
)
from .prompts import (
    CONCEPT_SCAN_SYSTEM,
    CONCEPT_SCAN_USER,
    SUMMARY_SYSTEM,
    SUMMARY_USER,
    CONCEPT_EXPLAIN_SYSTEM,
    CONCEPT_EXPLAIN_USER,
)

_MAX_TEXT_PHASE1 = 8_000
_MAX_TEXT_PHASE2 = 12_000
_CONCEPTS_PER_BATCH = 3  # max concepts per Phase 3 API call


def _repair_json(text: str) -> str:
    """Best-effort repair of common Claude JSON mistakes.

    Specifically handles unescaped ASCII double-quotes inside string values,
    e.g.  "key": "he said "hello" to me"  → "key": "he said 'hello' to me"
    """
    # Replace lone " inside string values with a right single-quote.
    # Strategy: scan character by character tracking whether we're inside a string.
    result = []
    in_string = False
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and in_string:
            # escaped char – pass both through unchanged
            result.append(ch)
            i += 1
            if i < len(text):
                result.append(text[i])
            i += 1
            continue
        if ch == '"':
            if not in_string:
                in_string = True
                result.append(ch)
            else:
                # Could be closing quote or an inner unescaped quote.
                # Peek: if next non-space char is :, ,, }, ], or end → closing quote
                rest = text[i + 1:].lstrip()
                if rest == "" or rest[0] in (':', ',', '}', ']', '\n'):
                    in_string = False
                    result.append(ch)
                else:
                    # Likely an inner quote — replace with apostrophe
                    result.append("'")
        else:
            result.append(ch)
        i += 1
    return "".join(result)


def _extract_json(text: str, expect: str = "any") -> str:
    """Strip markdown code fences and extract a JSON value from Claude's response.

    expect: "object" → extract {...}, "array" → extract [...], "any" → try both.
    Uses raw_decode to find the first complete, self-contained JSON value.
    Falls back to _repair_json if the first parse fails.
    """
    text = text.strip()
    text = re.sub(r"^```\w*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()

    decoder = json.JSONDecoder()

    def _try_at(src: str, idx: int):
        if idx == -1:
            return None
        try:
            obj, _ = decoder.raw_decode(src, idx)
            return obj
        except json.JSONDecodeError:
            return None

    brace = text.find("{")
    bracket = text.find("[")

    if expect == "object":
        order = [brace, bracket]
    elif expect == "array":
        order = [bracket, brace]
    else:
        if bracket != -1 and (brace == -1 or bracket < brace):
            order = [bracket, brace]
        else:
            order = [brace, bracket]

    # First pass: try on original text
    for idx in order:
        obj = _try_at(text, idx)
        if obj is not None:
            return json.dumps(obj, ensure_ascii=False)

    # Second pass: try after repairing unescaped inner quotes
    repaired = _repair_json(text)
    for idx in order:
        obj = _try_at(repaired, idx)
        if obj is not None:
            return json.dumps(obj, ensure_ascii=False)

    return text


def _parse_with_retry(client, model: str, system: str, messages: list,
                      expect: str, max_tokens: int):
    """Call Claude, parse JSON, retry once with feedback on parse error."""
    for attempt in range(2):
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=messages,
        )
        raw_text = response.content[0].text
        raw_json = _extract_json(raw_text, expect=expect)
        try:
            return json.loads(raw_json)
        except json.JSONDecodeError as exc:
            if attempt == 0:
                messages = messages + [
                    {"role": "assistant", "content": raw_text},
                    {
                        "role": "user",
                        "content": (
                            f"你的输出无法解析为 JSON（错误：{exc}）。"
                            "请只输出合法的 JSON，不含任何说明文字或代码围栏。"
                        ),
                    },
                ]
            else:
                raise json.JSONDecodeError(
                    f"Claude returned invalid JSON after retry: {exc.msg}",
                    exc.doc, exc.pos
                )


class Summarizer:
    def __init__(self) -> None:
        self._client = anthropic.Anthropic(api_key=get_api_key())
        self._model = get_claude_model()

    # ------------------------------------------------------------------
    # Phase 1: concept scanning
    # ------------------------------------------------------------------

    def extract_concepts(self, raw: RawContent) -> list[TechConcept]:
        """Ask Claude to list technical concepts found in the document."""
        text_snippet = raw.text[:_MAX_TEXT_PHASE1]
        prompt = CONCEPT_SCAN_USER.format(
            title=raw.title,
            source=raw.source,
            text=text_snippet,
        )
        data = _parse_with_retry(
            self._client, self._model,
            CONCEPT_SCAN_SYSTEM,
            [{"role": "user", "content": prompt}],
            expect="array",
            max_tokens=2048,
        )
        # Claude may wrap the list: {"concepts": [...]}
        if isinstance(data, dict):
            for v in data.values():
                if isinstance(v, list):
                    data = v
                    break
        return [TechConcept(**item) for item in data]

    # ------------------------------------------------------------------
    # Phase 2: main summary (no concept explanations)
    # ------------------------------------------------------------------

    def generate_summary(
        self,
        raw: RawContent,
        topic: str,
        selected_concepts: Optional[list[TechConcept]] = None,
    ) -> KnowledgeSummary:
        """Generate KnowledgeSummary.

        Main summary is generated first (Phase 2), then concept explanations
        are added in batches of up to 3 (Phase 3) to stay within token limits.
        """
        text_snippet = raw.text[:_MAX_TEXT_PHASE2]
        prompt = SUMMARY_USER.format(
            title=raw.title,
            topic=topic,
            source=raw.source,
            text=text_snippet,
        )
        data = _parse_with_retry(
            self._client, self._model,
            SUMMARY_SYSTEM,
            [{"role": "user", "content": prompt}],
            expect="object",
            max_tokens=4096,
        )
        data["topic"] = topic
        data["concept_explanations"] = []
        summary = KnowledgeSummary(**data)

        # Phase 3: explain selected concepts in small batches
        if selected_concepts:
            explanations = self._explain_concepts_in_batches(
                topic, selected_concepts
            )
            summary.concept_explanations = explanations

        return summary

    # ------------------------------------------------------------------
    # Phase 3: concept explanations in batches
    # ------------------------------------------------------------------

    def _explain_concepts_in_batches(
        self, topic: str, concepts: list[TechConcept]
    ) -> list[ConceptExplanation]:
        """Explain concepts in small batches to stay within token limits."""
        explanations: list[ConceptExplanation] = []

        for i in range(0, len(concepts), _CONCEPTS_PER_BATCH):
            batch = concepts[i: i + _CONCEPTS_PER_BATCH]
            concept_list = "\n".join(
                f"- {c.name}（{c.one_line}）" for c in batch
            )
            prompt = CONCEPT_EXPLAIN_USER.format(
                topic=topic,
                concept_list=concept_list,
            )
            data = _parse_with_retry(
                self._client, self._model,
                CONCEPT_EXPLAIN_SYSTEM,
                [{"role": "user", "content": prompt}],
                expect="array",
                max_tokens=3000,
            )
            if isinstance(data, dict):
                for v in data.values():
                    if isinstance(v, list):
                        data = v
                        break
            for item in data:
                explanations.append(ConceptExplanation(**item))

        return explanations

    # ------------------------------------------------------------------
    # Convenience: run all phases with non-interactive concept selection
    # ------------------------------------------------------------------

    def summarize(
        self,
        raw: RawContent,
        topic: str,
        concepts_mode: str = "interactive",
        concepts_indices: Optional[list[int]] = None,
    ) -> tuple[list[TechConcept], KnowledgeSummary]:
        """Run all phases.

        concepts_mode:
          "all"         – explain all detected concepts
          "none"        – skip concept explanations
          "interactive" – return concepts for caller to present interactively
          "indices"     – use concepts_indices list
        """
        concepts = self.extract_concepts(raw)

        if concepts_mode == "all":
            selected = concepts
        elif concepts_mode == "none":
            selected = []
        elif concepts_mode == "indices" and concepts_indices is not None:
            id_set = set(concepts_indices)
            selected = [c for c in concepts if c.id in id_set]
        else:
            selected = []  # interactive: caller overrides

        summary = self.generate_summary(raw, topic, selected)
        return concepts, summary
