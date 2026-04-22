"""投资早报邮件渲染模块 —— HTML + 纯文本双版本。"""

import re
from datetime import datetime, timezone, timedelta

from src.summarizer import TranslatedArticle

# 品牌色
BRAND_COLOR = "#1A73E8"
# 北京时间
CST = timezone(timedelta(hours=8))

WEEKDAY_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _sanitize_body(text: str) -> str:
    """清理正文内容，适配邮件 HTML 展示。"""
    # 去除 HTML 标签（如果有残留）
    text = re.sub(r"<[^>]+>", "", text)
    # 将 \n\n 转为段落
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    html_parts = []
    for p in paragraphs:
        # 段内换行转 <br>
        p = p.replace("\n", "<br>")
        html_parts.append(
            f'<p style="margin:0 0 12px 0;line-height:1.7;color:#424245;">{p}</p>'
        )
    return "".join(html_parts)


def render_html(articles: list[TranslatedArticle], run_time: datetime | None = None) -> str:
    """渲染 HTML 版投资早报邮件。"""
    now = run_time or datetime.now(timezone.utc)
    now_cst = now.astimezone(CST)
    date_str = now_cst.strftime("%Y-%m-%d")
    weekday = WEEKDAY_CN[now_cst.weekday()]

    # ── 速览区 ──
    highlights_html = ""
    for i, art in enumerate(articles, 1):
        highlights_html += (
            f'<tr><td style="padding:4px 0;color:#424245;font-size:15px;line-height:1.6;">'
            f'<span style="display:inline-block;width:22px;height:22px;'
            f"background:{BRAND_COLOR};color:#fff;border-radius:50%;"
            f'text-align:center;line-height:22px;font-size:12px;font-weight:700;'
            f'margin-right:8px;vertical-align:middle;">{i}</span>'
            f"{art.highlight}</td></tr>"
        )

    # ── 文章区 ──
    articles_html = ""
    for i, art in enumerate(articles, 1):
        body_html = _sanitize_body(art.polished_body)
        articles_html += f"""
        <tr><td style="padding:28px 0 0 0;">
          <!-- 分隔线 -->
          <table width="100%" cellpadding="0" cellspacing="0" border="0">
            <tr><td style="border-top:1px solid #E5E5EA;padding-top:24px;"></td></tr>
          </table>
          <!-- 编号 + 标题 -->
          <table cellpadding="0" cellspacing="0" border="0">
            <tr>
              <td style="vertical-align:top;padding-right:10px;">
                <span style="display:inline-block;width:28px;height:28px;
                background:{BRAND_COLOR};color:#fff;border-radius:50%;
                text-align:center;line-height:28px;font-size:14px;font-weight:700;">{i}</span>
              </td>
              <td>
                <a href="{art.original.link}" style="color:#1D1D1F;font-size:18px;
                font-weight:700;text-decoration:none;line-height:1.4;">{art.polished_title}</a>
              </td>
            </tr>
          </table>
          <!-- 正文 -->
          <div style="margin-top:12px;font-size:15px;">
            {body_html}
          </div>
          <!-- 阅读原文 -->
          <div style="margin-top:8px;">
            <a href="{art.original.link}" style="color:{BRAND_COLOR};
            font-size:13px;text-decoration:none;font-weight:600;">阅读原文 →</a>
          </div>
        </td></tr>
        """

    gen_time = now_cst.strftime("%Y-%m-%d %H:%M CST")

    html = f"""\
<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"></head>
<body style="margin:0;padding:0;background:#F5F5F7;font-family:-apple-system,BlinkMacSystemFont,
'Segoe UI','PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#F5F5F7;">
<tr><td align="center" style="padding:24px 16px;">
<table width="100%" cellpadding="0" cellspacing="0" border="0"
  style="max-width:680px;background:#FFFFFF;border-radius:12px;overflow:hidden;">
  <!-- 头部 -->
  <tr><td style="background:{BRAND_COLOR};padding:32px 32px 28px 32px;">
    <h1 style="margin:0;color:#FFFFFF;font-size:26px;font-weight:800;letter-spacing:1px;">
      投资早报</h1>
    <p style="margin:6px 0 0 0;color:rgba(255,255,255,0.85);font-size:14px;">
      {date_str} {weekday} · {len(articles)} 条精选</p>
  </td></tr>
  <!-- 速览区 -->
  <tr><td style="padding:24px 32px 0 32px;">
    <h2 style="margin:0 0 12px 0;font-size:16px;color:#1D1D1F;font-weight:700;">
      📋 今日速览</h2>
    <table width="100%" cellpadding="0" cellspacing="0" border="0"
      style="background:#F9F9FB;border-radius:8px;padding:16px;">
      {highlights_html}
    </table>
  </td></tr>
  <!-- 文章区 -->
  <tr><td style="padding:0 32px 32px 32px;">
    <table width="100%" cellpadding="0" cellspacing="0" border="0">
      {articles_html}
    </table>
  </td></tr>
  <!-- 页脚 -->
  <tr><td style="padding:20px 32px;border-top:1px solid #E5E5EA;
    background:#FAFAFA;text-align:center;">
    <p style="margin:0;color:#AEAEB2;font-size:12px;line-height:1.6;">
      信源：MarketWatch Top Stories · AI 翻译润色：Gemini<br>
      生成时间：{gen_time}</p>
  </td></tr>
</table>
</td></tr></table>
</body></html>"""

    return html


def render_text(articles: list[TranslatedArticle], run_time: datetime | None = None) -> str:
    """渲染纯文本版投资早报邮件。"""
    now = run_time or datetime.now(timezone.utc)
    now_cst = now.astimezone(CST)
    date_str = now_cst.strftime("%Y-%m-%d")
    weekday = WEEKDAY_CN[now_cst.weekday()]

    lines = [
        f"投资早报 | {date_str} {weekday} · {len(articles)} 条精选",
        "=" * 50,
        "",
        "📋 今日速览",
        "-" * 30,
    ]

    for i, art in enumerate(articles, 1):
        lines.append(f"  {i}. {art.highlight}")

    lines.extend(["", "=" * 50, ""])

    for i, art in enumerate(articles, 1):
        lines.extend(
            [
                f"【{i}】{art.polished_title}",
                "",
                art.polished_body,
                "",
                f"阅读原文：{art.original.link}",
                "",
                "-" * 50,
                "",
            ]
        )

    lines.extend(
        [
            f"信源：MarketWatch Top Stories",
            f"生成时间：{now_cst.strftime('%Y-%m-%d %H:%M CST')}",
        ]
    )

    return "\n".join(lines)


def make_subject(articles: list[TranslatedArticle], run_time: datetime | None = None) -> str:
    """生成邮件标题。"""
    now = run_time or datetime.now(timezone.utc)
    now_cst = now.astimezone(CST)
    date_str = now_cst.strftime("%Y-%m-%d")
    weekday = WEEKDAY_CN[now_cst.weekday()]
    return f"投资早报 | {date_str} {weekday}"
