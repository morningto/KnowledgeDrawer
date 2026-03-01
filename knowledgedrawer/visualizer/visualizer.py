"""Visualizer: generate self-contained dark-themed HTML pages via Claude API."""

from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path

import anthropic

from knowledgedrawer.config import get_api_key, get_claude_model
from knowledgedrawer.models import KnowledgeSummary

# Load base CSS once at import time
_CSS_PATH = Path(__file__).parent / "base_style.css"
_BASE_CSS = _CSS_PATH.read_text(encoding="utf-8") if _CSS_PATH.exists() else ""

_DARK_THEME = """
Background: #0d1117, Cards: #161b22, Border: #30363d
Text: #e6edf3, Muted: #8b949e
Blue accent: #58a6ff, Green accent: #3fb950, Purple: #bc8cff, Orange: #f0883e
"""

_NAV_LINKS = {
    "index.html": "总览",
    "principles.html": "核心原理",
    "comparison.html": "技术对比",
    "applications.html": "产业应用",
    "tips.html": "实用技巧",
    "concepts.html": "前置概念",
    "references.html": "参考文献",
}


def _nav_html(current: str, has_concepts: bool) -> str:
    links = []
    for href, label in _NAV_LINKS.items():
        if href == "concepts.html" and not has_concepts:
            continue
        active = 'class="active"' if href == current else ""
        links.append(f'<a href="{href}" {active}>{label}</a>')
    return (
        '<nav class="nav">'
        f'<a href="index.html" class="nav-brand">KnowledgeDrawer</a>'
        + "".join(links)
        + "</nav>"
    )


def _base_html(title: str, nav: str, body: str) -> str:
    return textwrap.dedent(f"""\
        <!DOCTYPE html>
        <html lang="zh">
        <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{title}</title>
        <style>
        {_BASE_CSS}
        </style>
        </head>
        <body>
        {nav}
        {body}
        <script>
        // Accordion toggle
        document.querySelectorAll('.accordion-header').forEach(h => {{
          h.addEventListener('click', () => {{
            const body = h.nextElementSibling;
            body.classList.toggle('open');
            h.querySelector('.chevron') && (
              h.querySelector('.chevron').textContent =
                body.classList.contains('open') ? '▲' : '▼'
            );
          }});
        }});
        </script>
        </body>
        </html>
    """)


class Visualizer:
    def __init__(self) -> None:
        self._client = anthropic.Anthropic(api_key=get_api_key())
        self._model = get_claude_model()

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def generate(self, summary: KnowledgeSummary, output_dir: Path) -> Path:
        """
        Generate all HTML pages into output_dir/{topic_slug}/.
        Returns the path to the created directory.
        """
        slug = _slugify(summary.topic)
        dest = output_dir / slug
        dest.mkdir(parents=True, exist_ok=True)

        has_concepts = bool(summary.concept_explanations)
        summary_json = summary.model_dump_json(indent=2, exclude={"generated_at"})

        pages = {
            "index.html": self._gen_index,
            "principles.html": self._gen_principles,
            "comparison.html": self._gen_comparison,
            "applications.html": self._gen_applications,
            "tips.html": self._gen_tips,
            "references.html": self._gen_references,
        }
        if has_concepts:
            pages["concepts.html"] = self._gen_concepts

        for filename, gen_fn in pages.items():
            nav = _nav_html(filename, has_concepts)
            html = gen_fn(summary, summary_json, nav)
            (dest / filename).write_text(html, encoding="utf-8")

        return dest

    # ------------------------------------------------------------------
    # Per-page generators (Claude-powered)
    # ------------------------------------------------------------------

    def _call_claude(self, system: str, user: str) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=8192,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return response.content[0].text

    def _gen_index(
        self, summary: KnowledgeSummary, summary_json: str, nav: str
    ) -> str:
        system = textwrap.dedent(f"""\
            你是一名前端工程师，专门生成暗色主题的技术知识卡片页面。
            颜色规范：{_DARK_THEME}
            要求：
            - 只输出 <div class="container"> ... </div> 内部的 HTML（不含 <html>/<head>/<body>/<style>/<script> 标签）
            - 生成一个"总览仪表盘"：Hero 区（标题+副标题+生成时间）+ 导航卡片区（链接到各子页面）
            - 导航卡片使用 .card-grid + .card，每张卡片有图标、标题、简短描述
            - 语言：中文
            - 不要添加任何 markdown 格式\
        """)
        user = f"知识摘要 JSON：\n{summary_json}\n\n导航链接（已有）：\n{nav}\n\n请生成总览仪表盘的主体内容 HTML。"
        body_html = self._call_claude(system, user)
        body_html = _strip_code_fences(body_html)
        body = f'{nav}\n<div class="container">\n{body_html}\n</div>'
        return _base_html(f"{summary.topic} — 总览", "", body)

    def _gen_principles(
        self, summary: KnowledgeSummary, summary_json: str, nav: str
    ) -> str:
        data = json.dumps(
            [p.model_dump() for p in summary.core_principles],
            ensure_ascii=False,
            indent=2,
        )
        system = textwrap.dedent(f"""\
            你是一名前端工程师，专门生成暗色主题的技术知识卡片页面。
            颜色规范：{_DARK_THEME}
            要求：
            - 只输出 <div class="container"> ... </div> 内部的 HTML
            - 生成"核心原理"页面：标题区 + 动画卡片网格（.card-grid + .card）
            - 每张卡片展示：原理名称（蓝色标题）、一句话概括（绿色小标签）、详细解释
            - 卡片内可用 <details>/<summary> 展示更多细节
            - 语言：中文，不要 markdown\
        """)
        user = f"主题：{summary.topic}\n\n核心原理数据：\n{data}\n\n请生成核心原理页面主体 HTML。"
        body_html = _strip_code_fences(self._call_claude(system, user))
        body = f'{nav}\n<div class="container">\n{body_html}\n</div>'
        return _base_html(f"{summary.topic} — 核心原理", "", body)

    def _gen_comparison(
        self, summary: KnowledgeSummary, summary_json: str, nav: str
    ) -> str:
        data = json.dumps(
            {
                "improvements": [i.model_dump() for i in summary.improvements],
                "limitations": summary.limitations,
            },
            ensure_ascii=False,
            indent=2,
        )
        system = textwrap.dedent(f"""\
            你是一名前端工程师，专门生成暗色主题的技术对比页面。
            颜色规范：{_DARK_THEME}
            要求：
            - 只输出 <div class="container"> ... </div> 内部的 HTML
            - 生成"技术对比"页面：
              * 若有 improvements：用时间线（.timeline + .timeline-item）展示技术演进
              * 用卡片展示局限性（红色/橙色边框）
            - 语言：中文，不要 markdown\
        """)
        user = f"主题：{summary.topic}\n\n对比数据：\n{data}\n\n请生成技术对比页面主体 HTML。"
        body_html = _strip_code_fences(self._call_claude(system, user))
        body = f'{nav}\n<div class="container">\n{body_html}\n</div>'
        return _base_html(f"{summary.topic} — 技术对比", "", body)

    def _gen_applications(
        self, summary: KnowledgeSummary, summary_json: str, nav: str
    ) -> str:
        data = json.dumps(
            [a.model_dump() for a in summary.industry_applications],
            ensure_ascii=False,
            indent=2,
        )
        system = textwrap.dedent(f"""\
            你是一名前端工程师，专门生成暗色主题的产业应用展示页面。
            颜色规范：{_DARK_THEME}
            要求：
            - 只输出 <div class="container"> ... </div> 内部的 HTML
            - 生成"产业应用"页面：按行业分组的卡片（每个行业一张卡片，含用例和具体例子）
            - 使用不同颜色的 tag 标注行业
            - 语言：中文，不要 markdown\
        """)
        user = f"主题：{summary.topic}\n\n产业应用数据：\n{data}\n\n请生成产业应用页面主体 HTML。"
        body_html = _strip_code_fences(self._call_claude(system, user))
        body = f'{nav}\n<div class="container">\n{body_html}\n</div>'
        return _base_html(f"{summary.topic} — 产业应用", "", body)

    def _gen_tips(
        self, summary: KnowledgeSummary, summary_json: str, nav: str
    ) -> str:
        data = json.dumps(
            [t.model_dump() for t in summary.tips],
            ensure_ascii=False,
            indent=2,
        )
        system = textwrap.dedent(f"""\
            你是一名前端工程师，专门生成暗色主题的实用技巧页面。
            颜色规范：{_DARK_THEME}
            要求：
            - 只输出 <div class="container"> ... </div> 内部的 HTML
            - 生成"实用技巧"页面：手风琴折叠列表（.accordion-item + .accordion-header + .accordion-body）
            - 每个手风琴项：标题显示在 header，内容在 body（初始折叠，点击展开）
            - header 右侧有 ▼/▲ 切换图标（class="chevron"）
            - 语言：中文，不要 markdown\
        """)
        user = f"主题：{summary.topic}\n\n实用技巧数据：\n{data}\n\n请生成实用技巧页面主体 HTML。"
        body_html = _strip_code_fences(self._call_claude(system, user))
        body = f'{nav}\n<div class="container">\n{body_html}\n</div>'
        return _base_html(f"{summary.topic} — 实用技巧", "", body)

    def _gen_concepts(
        self, summary: KnowledgeSummary, summary_json: str, nav: str
    ) -> str:
        data = json.dumps(
            [c.model_dump() for c in summary.concept_explanations],
            ensure_ascii=False,
            indent=2,
        )
        n = len(summary.concept_explanations)
        system = textwrap.dedent(f"""\
            你是一名前端工程师，专门生成暗色主题的概念解释页面。
            颜色规范：{_DARK_THEME}
            要求：
            - 只输出 <div class="container"> ... </div> 内部的 HTML
            - 顶部横幅：「读懂本文你需要了解的 {n} 个概念」
            - 每个概念一张大卡片（.card），包含：
              * 概念名称（大标题，蓝色）
              * 简短定义（绿色高亮块）
              * 工作原理（正文段落）
              * 类比/直觉解释（橙色引用块，前缀 💡 类比：）
              * 与主题关联（紫色小字）
            - 语言：中文，不要 markdown\
        """)
        user = f"主题：{summary.topic}\n\n概念解释数据：\n{data}\n\n请生成前置概念页面主体 HTML。"
        body_html = _strip_code_fences(self._call_claude(system, user))
        body = f'{nav}\n<div class="container">\n{body_html}\n</div>'
        return _base_html(f"{summary.topic} — 前置概念", "", body)

    def _gen_references(
        self, summary: KnowledgeSummary, summary_json: str, nav: str
    ) -> str:
        data = json.dumps(
            [r.model_dump() for r in summary.references],
            ensure_ascii=False,
            indent=2,
        )
        system = textwrap.dedent(f"""\
            你是一名前端工程师，专门生成暗色主题的参考文献列表页面。
            颜色规范：{_DARK_THEME}
            要求：
            - 只输出 <div class="container"> ... </div> 内部的 HTML
            - 生成"参考文献"页面：有序列表，每条文献包含标题（若有URL则为链接）+ 来源信息
            - 使用 .list-item 样式，标题蓝色，来源灰色
            - 语言：中文，不要 markdown\
        """)
        user = f"主题：{summary.topic}\n\n参考文献数据：\n{data}\n\n请生成参考文献页面主体 HTML。"
        body_html = _strip_code_fences(self._call_claude(system, user))
        body = f'{nav}\n<div class="container">\n{body_html}\n</div>'
        return _base_html(f"{summary.topic} — 参考文献", "", body)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _slugify(text: str) -> str:
    """Convert topic name to a safe directory name."""
    text = text.lower().strip()
    text = re.sub(r"[\s/\\:*?\"<>|]+", "_", text)
    text = re.sub(r"_+", "_", text)
    return text.strip("_") or "topic"


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```\w*\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()
