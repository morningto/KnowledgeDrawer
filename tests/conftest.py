"""Shared pytest fixtures."""

from __future__ import annotations

import pytest
from datetime import datetime
from knowledgedrawer.models import (
    RawContent,
    TechConcept,
    ConceptExplanation,
    Principle,
    Improvement,
    Application,
    Tip,
    Reference,
    KnowledgeSummary,
)


@pytest.fixture
def sample_raw_content(tmp_path):
    return RawContent(
        source="tests/fixtures/sample.txt",
        source_type="txt",
        title="Transformer Architecture",
        text=(
            "The Transformer architecture uses self-attention mechanisms. "
            "It was introduced in 'Attention Is All You Need' (2017). "
            "Key components include Multi-Head Attention, Positional Encoding, "
            "and Layer Normalization."
        ),
        metadata={"file_size": 1024},
    )


@pytest.fixture
def sample_concepts():
    return [
        TechConcept(id=1, name="Self-Attention", one_line="让模型关注序列中不同位置关系的机制"),
        TechConcept(id=2, name="Positional Encoding", one_line="为Token注入位置信息的方法"),
        TechConcept(id=3, name="Layer Normalization", one_line="稳定深层网络训练的归一化技巧"),
    ]


@pytest.fixture
def sample_summary():
    return KnowledgeSummary(
        topic="Transformer 架构",
        core_principles=[
            Principle(
                name="自注意力机制",
                summary="让模型动态关注序列中的相关位置",
                details="自注意力通过计算查询、键、值的点积来衡量词间相关性。",
            ),
            Principle(
                name="并行计算",
                summary="不同于 RNN 的顺序处理，Transformer 可并行处理整个序列",
                details="并行化大幅提升了 GPU 利用率和训练速度。",
            ),
            Principle(
                name="位置编码",
                summary="通过正弦函数为无序 Token 注入位置信息",
                details="位置编码与词嵌入相加，使模型感知序列顺序。",
            ),
        ],
        improvements=[
            Improvement(
                previous_tech="RNN/LSTM",
                aspect="并行化",
                description="Transformer 完全并行，RNN 必须顺序处理。",
            )
        ],
        limitations=["二次方注意力复杂度", "需要大量训练数据"],
        industry_applications=[
            Application(
                industry="自然语言处理",
                use_case="机器翻译",
                example="Google Translate 采用 Transformer 架构",
            ),
            Application(
                industry="代码生成",
                use_case="AI 辅助编程",
                example="GitHub Copilot 基于 Codex（GPT 变体）",
            ),
        ],
        tips=[
            Tip(title="调整学习率", content="使用 warmup 学习率调度可稳定训练。"),
            Tip(title="注意力头数", content="通常 8 或 16 个头效果较好。"),
            Tip(title="序列长度", content="过长序列会导致内存爆炸，可用稀疏注意力缓解。"),
        ],
        references=[
            Reference(
                title="Attention Is All You Need",
                citation="Vaswani et al., NeurIPS 2017",
                url="https://arxiv.org/abs/1706.03762",
            )
        ],
        concept_explanations=[
            ConceptExplanation(
                name="Self-Attention",
                brief="一种让模型对序列中不同位置赋予不同权重的机制。",
                how_it_works="通过 Q/K/V 矩阵计算注意力分数，然后加权求和值向量。",
                analogy="就像阅读时我们会关注上下文中与当前词最相关的其他词。",
                relation_to_topic="Self-Attention 是 Transformer 的核心，替代了 RNN 的顺序依赖。",
            )
        ],
        generated_at=datetime(2026, 3, 1, 12, 0, 0),
    )
