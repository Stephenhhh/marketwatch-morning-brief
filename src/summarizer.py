"""AI 两步处理模块：智能选稿 + 翻译润色一体化。"""

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Optional

from google import genai
from google.genai import types

from src.feed import FeedItem

logger = logging.getLogger(__name__)

# Gemini 客户端（延迟初始化）
_client: Optional[genai.Client] = None

MODEL = "gemini-2.5-flash"
GEN_CONFIG = types.GenerateContentConfig(
    temperature=0.3,
    max_output_tokens=8192,
    thinking_config=types.ThinkingConfig(thinking_budget=0),
    response_mime_type="application/json",
)

# 正文截断长度（字符数），防止 token 超限
MAX_BODY_CHARS = 2000


@dataclass
class TranslatedArticle:
    original: FeedItem
    polished_title: str
    polished_body: str
    highlight: str


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY environment variable not set")
        _client = genai.Client(api_key=api_key)
    return _client


def _strip_html(html: str) -> str:
    """简单去除 HTML 标签，提取纯文本。"""
    text = re.sub(r"<[^>]+>", "", html)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _truncate(text: str, max_chars: int = MAX_BODY_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "..."


# ── Step 1: AI 智能选稿 ──────────────────────────────────────────

SELECT_PROMPT = """\
你是一位资深投资资讯编辑，负责从当天的新闻池中精选出最重要的投资新闻。

以下是今日 {n} 条来自 MarketWatch 的新闻，每条包含编号、标题和摘要：

{articles}

请从中选出最重要的 {top_n} 条新闻。

选择标准（按权重）：
1. 市场影响力（40%）：对股市、债市、汇市、大宗商品的潜在影响程度
2. 覆盖面广度（30%）：涉及的投资者群体大小（机构 vs 散户，跨市场影响）
3. 投资者关注度（30%）：话题热度、时效性、是否为突发事件

附加约束：
- {top_n} 条须尽量覆盖不同主题/板块，避免同质化
- 优先选择有明确数据点或市场影响的硬新闻

JSON 输出格式：
{{
  "selected_indices": [3, 7, 1, 12, 5],
  "reasons": ["选择原因一", "选择原因二", "选择原因三", "选择原因四", "选择原因五"]
}}

其中 selected_indices 为文章编号（1-based），按重要性从高到低排序。
"""


def select_top_articles(items: list[FeedItem], n: int = 5) -> list[int]:
    """AI 智能选稿，返回 Top N 文章的索引列表（0-based）。失败时降级为最新 N 条。"""
    if len(items) <= n:
        return list(range(len(items)))

    articles_text = ""
    for i, item in enumerate(items, 1):
        body = _truncate(_strip_html(item.summary_html), 300)
        articles_text += f"[{i}] {item.title}\n摘要：{body}\n\n"

    prompt = SELECT_PROMPT.format(n=len(items), top_n=n, articles=articles_text)

    try:
        client = _get_client()
        resp = client.models.generate_content(
            model=MODEL, contents=prompt, config=GEN_CONFIG
        )
        result = json.loads(resp.text)
        indices_1based = result["selected_indices"][:n]
        # 转为 0-based，校验范围
        indices = [i - 1 for i in indices_1based if 1 <= i <= len(items)]
        if len(indices) < n:
            logger.warning("AI returned %d valid indices, expected %d", len(indices), n)
        logger.info("AI selected articles: %s", [items[i].title[:30] for i in indices])
        return indices

    except Exception as exc:
        logger.warning("AI article selection failed, falling back to latest %d: %s", n, exc)
        return list(range(min(n, len(items))))


# ── Step 2: 翻译润色一体化 ──────────────────────────────────────

TRANSLATE_POLISH_PROMPT = """\
你是一位资深中文金融资讯媒体编辑，拥有财新、华尔街见闻等顶级财经媒体的写作功底。

现在需要你将以下 {n} 篇英文投资新闻翻译并润色为高质量的中文早报内容。

请严格按照以下两步执行：

**第一步（内部直译，不输出）**：
- 将英文原文忠实翻译为中文
- 保留所有数据点、人名、公司名、数字
- 中英文之间加半角空格（如 "Apple 发布"、"AI 模型"）
- 数字与中文之间加空格（如 "3 个月"）
- 不遗漏任何关键信息

**第二步（润色重写，作为最终输出）**：
基于第一步的直译结果，以资深中文金融资讯媒体编辑的身份重写：
- 标题：精炼有力，突出核心信息，符合中文财经媒体标题风格
- 正文：重组段落结构，突出核心信息在前；语言地道自然，避免翻译腔；保留所有关键数据和事实
- 为每篇生成一句话 highlight 速览（10-20 字，直击要点）

以下是 {n} 篇英文原文：

{articles}

JSON 输出格式：
{{
  "articles": [
    {{
      "index": 1,
      "polished_title": "润色后的中文标题",
      "polished_body": "润色后的中文正文（纯文本，段落间用\\n\\n分隔）",
      "highlight": "一句话速览要点"
    }}
  ]
}}
"""


def translate_and_polish(
    items: list[FeedItem],
) -> list[TranslatedArticle]:
    """翻译润色一体化：单次 Gemini 调用完成直译 + 润色重写。"""
    if not items:
        return []

    articles_text = ""
    for i, item in enumerate(items, 1):
        body = _truncate(_strip_html(item.summary_html))
        articles_text += (
            f"--- Article {i} ---\n"
            f"Title: {item.title}\n"
            f"Body:\n{body}\n\n"
        )

    prompt = TRANSLATE_POLISH_PROMPT.format(n=len(items), articles=articles_text)

    try:
        client = _get_client()
        resp = client.models.generate_content(
            model=MODEL, contents=prompt, config=GEN_CONFIG
        )
        result = json.loads(resp.text)
        ai_articles = result.get("articles", [])

        translated: list[TranslatedArticle] = []
        for i, item in enumerate(items):
            # 匹配 AI 输出（按 index 或按顺序）
            ai_art = None
            for a in ai_articles:
                if a.get("index") == i + 1:
                    ai_art = a
                    break
            if ai_art is None and i < len(ai_articles):
                ai_art = ai_articles[i]

            if ai_art:
                translated.append(
                    TranslatedArticle(
                        original=item,
                        polished_title=ai_art.get("polished_title", item.title),
                        polished_body=ai_art.get("polished_body", ""),
                        highlight=ai_art.get("highlight", ""),
                    )
                )
            else:
                logger.warning("No AI output for article %d, skipping", i + 1)

        logger.info("Translated and polished %d/%d articles", len(translated), len(items))
        return translated

    except Exception as exc:
        logger.error("Translate and polish failed: %s", exc)
        return []
