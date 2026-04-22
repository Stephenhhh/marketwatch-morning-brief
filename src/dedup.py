"""去重管理模块 —— 基于 state.json 管理已推送文章。"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.feed import FeedItem

logger = logging.getLogger(__name__)

STATE_FILE = Path(__file__).resolve().parent.parent / "state.json"
MAX_SEEN_IDS = 200


def load_state() -> dict[str, Any]:
    """加载 state.json，不存在则返回初始状态。"""
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("Failed to load state.json, using defaults: %s", exc)

    return {"seen_ids": [], "last_run_utc": None}


def filter_new(items: list[FeedItem], state: dict[str, Any]) -> list[FeedItem]:
    """过滤掉已推送的文章，返回新文章列表。"""
    seen = set(state.get("seen_ids", []))
    new_items = [it for it in items if it.id not in seen]
    logger.info("Dedup: %d total → %d new", len(items), len(new_items))
    return new_items


def update_state(state: dict[str, Any], items: list[FeedItem]) -> None:
    """将本次推送的文章 ID 加入 seen_ids，保留最新 MAX_SEEN_IDS 条。"""
    seen = state.get("seen_ids", [])
    new_ids = [it.id for it in items]
    seen = new_ids + seen  # 新的在前
    state["seen_ids"] = seen[:MAX_SEEN_IDS]
    state["last_run_utc"] = datetime.now(timezone.utc).isoformat()


def save_state(state: dict[str, Any]) -> None:
    """持久化 state.json。"""
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    logger.info("State saved: %d seen_ids", len(state.get("seen_ids", [])))
