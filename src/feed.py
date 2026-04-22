"""MarketWatch Top Stories RSS 数据抓取模块。"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import feedparser
import requests
from dateutil import parser as dateutil_parser

logger = logging.getLogger(__name__)

FEED_URL = "https://feeds.marketwatch.com/marketwatch/topstories"
MAX_ATTEMPTS = 3
BACKOFF_BASE = 2  # 指数退避：2s → 6s → 18s


@dataclass
class FeedItem:
    id: str
    title: str
    link: str
    published: datetime
    summary_html: str
    author: Optional[str] = None
    categories: list[str] = field(default_factory=list)


def _parse_datetime(raw: str) -> datetime:
    """解析 RSS 日期字符串，统一转为 tz-aware UTC。"""
    dt = dateutil_parser.parse(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _fetch_rss(url: str) -> str:
    """带重试的 RSS 内容抓取，返回原始 XML 文本。"""
    backoff = BACKOFF_BASE
    last_exc: Exception | None = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = requests.get(
                url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (compatible; InvestBrief/1.0; "
                        "+https://github.com/marketwatch-morning-brief)"
                    ),
                    "Accept": "application/rss+xml, application/xml, */*;q=0.8",
                },
                timeout=30,
            )
            resp.raise_for_status()
            return resp.text
        except Exception as exc:
            last_exc = exc
            logger.warning(
                "RSS fetch attempt %d/%d failed: %s", attempt, MAX_ATTEMPTS, exc
            )
            if attempt < MAX_ATTEMPTS:
                time.sleep(backoff)
                backoff *= 3

    raise RuntimeError(f"RSS fetch failed after {MAX_ATTEMPTS} attempts: {last_exc}")


def get_latest_items(limit: int = 20) -> list[FeedItem]:
    """抓取并返回最新的 N 条内容，按发布时间倒序。"""
    raw_xml = _fetch_rss(FEED_URL)
    feed = feedparser.parse(raw_xml)

    if feed.bozo and not feed.entries:
        logger.error("RSS parse error: %s", feed.bozo_exception)
        return []

    items: list[FeedItem] = []
    for entry in feed.entries[:limit]:
        try:
            item_id = entry.get("id") or entry.get("link", "")
            title = entry.get("title", "").strip()
            link = entry.get("link", "").strip()

            # 解析发布时间
            pub_raw = entry.get("published") or entry.get("updated", "")
            published = _parse_datetime(pub_raw) if pub_raw else datetime.now(timezone.utc)

            # 摘要：优先 summary，其次 content
            summary_html = ""
            if entry.get("summary"):
                summary_html = entry.summary
            elif entry.get("content"):
                summary_html = entry.content[0].get("value", "")

            author = entry.get("author")
            categories = [tag.get("term", "") for tag in entry.get("tags", []) if tag.get("term")]

            items.append(
                FeedItem(
                    id=item_id,
                    title=title,
                    link=link,
                    published=published,
                    summary_html=summary_html,
                    author=author,
                    categories=categories,
                )
            )
        except Exception as exc:
            logger.warning("Skipping entry due to parse error: %s", exc)
            continue

    # 按发布时间倒序
    items.sort(key=lambda it: it.published, reverse=True)
    logger.info("Fetched %d items from MarketWatch RSS", len(items))
    return items
