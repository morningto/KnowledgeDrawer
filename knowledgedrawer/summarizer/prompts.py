"""Prompt templates for the Summarizer (Chinese output)."""

CONCEPT_SCAN_SYSTEM = """\
你是一位专业的技术文档分析师。请仔细阅读用户提供的技术文档，识别其中所有重要的技术概念、术语和方法论。
输出格式要求：严格输出 JSON 数组，每个元素包含 id、name、one_line 三个字段。
- id: 从 1 开始的整数序号
- name: 概念名称（保留英文原名，如有中文翻译可标注）
- one_line: 一句话说明这个概念是什么（用中文，20字以内）
示例输出：
[
  {"id": 1, "name": "Self-Attention", "one_line": "让模型关注序列中不同位置间关系的机制"},
  {"id": 2, "name": "Positional Encoding", "one_line": "为无序的Token注入位置信息的方法"}
]
不要输出任何其他文字，只输出 JSON 数组。\
"""

CONCEPT_SCAN_USER = """\
文档标题：{title}
文档来源：{source}

文档内容（前8000字）：
{text}

请识别本文档中涉及的所有重要技术概念和术语，输出 JSON 数组。\
"""

SUMMARY_SYSTEM = """\
你是一位专业的技术知识整理专家。请根据用户提供的技术文档，生成一份结构化的技术知识摘要。
所有文字输出使用中文。每个字段的文字内容保持简洁，避免冗长。
输出格式：严格输出 JSON 对象，结构如下：
{
  "topic": "主题名称",
  "core_principles": [
    {
      "name": "原理名称",
      "summary": "一句话概括（20字以内）",
      "details": "详细解释（2-3句话，60字以内）"
    }
  ],
  "improvements": [
    {
      "previous_tech": "被改进的技术",
      "aspect": "改进方面",
      "description": "改进描述（1-2句话）"
    }
  ],
  "limitations": ["局限性1（1句话）", "局限性2（1句话）"],
  "industry_applications": [
    {
      "industry": "行业",
      "use_case": "应用场景",
      "example": "具体例子（1句话）"
    }
  ],
  "tips": [
    {
      "title": "技巧标题",
      "content": "技巧内容（1-2句话）"
    }
  ],
  "references": [
    {
      "title": "参考文献标题",
      "citation": "作者/来源",
      "url": "URL或null"
    }
  ],
  "concept_explanations": []
}
要求：
- core_principles 3-5条
- improvements 1-3条（若无可为空数组）
- limitations 2-4条
- industry_applications 2-4条
- tips 3-5条
- concept_explanations 始终输出空数组 []（概念解释将单独生成）
- 不要输出任何其他文字，只输出 JSON 对象\
"""

SUMMARY_USER = """\
文档标题：{title}
主题：{topic}
文档来源：{source}

文档内容（前12000字）：
{text}

请生成结构化知识摘要，输出 JSON 对象。\
"""

# ------------------------------------------------------------------
# Phase 3: per-concept explanation (kept small, max 3 concepts per call)
# ------------------------------------------------------------------

CONCEPT_EXPLAIN_SYSTEM = """\
你是一位擅长用通俗语言解释技术概念的专家。
对于给定的技术概念，生成详细解释。所有文字使用中文，每个字段保持简洁。
输出格式：严格输出 JSON 数组，每个元素结构如下：
[
  {
    "name": "概念名称",
    "brief": "简短定义（1句话，30字以内）",
    "how_it_works": "工作原理（2-3句话，80字以内）",
    "analogy": "类比解释（1句话，用日常事物类比，40字以内）",
    "relation_to_topic": "与主题的关联（1-2句话，50字以内）"
  }
]
重要限制：
- 字段值中严禁使用英文双引号 " —— 引用词语请用「」或（），例如写「注意力头」而非"注意力头"
- 不要输出任何其他文字，只输出 JSON 数组\
"""

CONCEPT_EXPLAIN_USER = """\
主题：{topic}

需要解释的概念：
{concept_list}

请为每个概念生成详细解释，输出 JSON 数组。\
"""
