"""投资早报主流程编排。"""

import argparse
import logging
import os
import sys
from datetime import datetime, timezone

from src import feed, dedup, summarizer, email_render, mailer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="MarketWatch 投资早报")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅测试，不发邮件、不更新状态",
    )
    parser.add_argument(
        "--force-send",
        action="store_true",
        help="忽略去重，强制发送最新 N 条",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="RSS 抓取上限（默认 20）",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=5,
        help="选稿数量（默认 5）",
    )
    return parser.parse_args()


def run(args: argparse.Namespace) -> int:
    run_time = datetime.now(timezone.utc)

    # ── 1. 抓取 RSS ──
    logger.info("Step 1: Fetching MarketWatch RSS (limit=%d)...", args.limit)
    items = feed.get_latest_items(limit=args.limit)
    if not items:
        logger.warning("No items fetched from RSS, exiting.")
        return 0

    # ── 2. 去重 ──
    logger.info("Step 2: Deduplication...")
    state = dedup.load_state()
    if args.force_send:
        new_items = items
        logger.info("Force-send mode: skipping dedup, using all %d items", len(items))
    else:
        new_items = dedup.filter_new(items, state)

    if not new_items:
        logger.info("No new items after dedup, exiting.")
        return 0

    # ── 3. AI 智能选稿 ──
    logger.info("Step 3: AI article selection (top %d from %d)...", args.top_n, len(new_items))
    selected_indices = summarizer.select_top_articles(new_items, n=args.top_n)
    selected_items = [new_items[i] for i in selected_indices]
    logger.info("Selected %d articles", len(selected_items))

    # ── 4. 翻译润色一体化 ──
    logger.info("Step 4: Translate and polish...")
    translated = summarizer.translate_and_polish(selected_items)
    if not translated:
        logger.error("Translation failed, no articles to send. Exiting.")
        return 1

    # ── 5. 渲染邮件 ──
    logger.info("Step 5: Rendering email (%d articles)...", len(translated))
    subject = email_render.make_subject(translated, run_time)
    html_body = email_render.render_html(translated, run_time)
    text_body = email_render.render_text(translated, run_time)

    # ── 6. 发送 ──
    if args.dry_run:
        logger.info("[DRY RUN] Would send email: %s", subject)
        logger.info("[DRY RUN] HTML length: %d, Text length: %d", len(html_body), len(text_body))
    else:
        logger.info("Step 6: Sending email...")
        smtp_user = os.environ["SMTP_USER"]
        smtp_pass = os.environ["SMTP_PASS"]
        mail_to = os.environ["MAIL_TO"]
        mailer.send_email(
            subject=subject,
            html_body=html_body,
            text_body=text_body,
            smtp_user=smtp_user,
            smtp_pass=smtp_pass,
            mail_to=mail_to,
        )
        logger.info("Email sent successfully: %s", subject)

    # ── 7. 更新去重状态 ──
    if not args.dry_run:
        logger.info("Step 7: Updating dedup state...")
        dedup.update_state(state, selected_items)
        dedup.save_state(state)

    logger.info("All done!")
    return 0


def main():
    args = parse_args()
    sys.exit(run(args))


if __name__ == "__main__":
    main()
