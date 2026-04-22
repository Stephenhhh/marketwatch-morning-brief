"""Gmail SMTP 邮件发送模块。"""

import logging
import smtplib
from email.message import EmailMessage
from pathlib import Path

logger = logging.getLogger(__name__)

CC_LIST_FILE = Path(__file__).resolve().parent.parent / "cc_list.txt"


def _load_cc_list() -> list[str]:
    """从 cc_list.txt 加载抄送邮箱列表。"""
    if not CC_LIST_FILE.exists():
        return []
    emails: list[str] = []
    for line in CC_LIST_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            emails.append(line)
    return emails


def send_email(
    subject: str,
    html_body: str,
    text_body: str,
    smtp_user: str,
    smtp_pass: str,
    mail_to: str,
    cc_list: list[str] | None = None,
) -> None:
    """通过 Gmail SMTP 发送邮件（HTML + 纯文本双版本）。"""
    if cc_list is None:
        cc_list = _load_cc_list()

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = mail_to
    if cc_list:
        msg["Cc"] = ", ".join(cc_list)

    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(smtp_user, smtp_pass)
        smtp.send_message(msg)

    recipients = [mail_to] + cc_list
    logger.info("Email sent to %s", ", ".join(recipients))
