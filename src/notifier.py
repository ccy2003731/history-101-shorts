"""Optional email notification via Gmail SMTP when a series hits HOLD_AFTER_EPISODE."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage


def send_hold_notification_email(episode_num: int, title: str, video_id: str | None) -> bool:
    """Send completion email to NOTIFY_EMAIL when EP36 finishes (requires Gmail App Password in secrets)."""
    to_email = os.getenv("NOTIFY_EMAIL", "ccy4687@gmail.com").strip()
    smtp_user = os.getenv("NOTIFY_SMTP_USER", "").strip()
    smtp_pass = "".join(os.getenv("NOTIFY_SMTP_APP_PASSWORD", "").split())

    if not (to_email and smtp_user and smtp_pass):
        print("  [Notify] SMTP credentials not configured; skipped completion email.")
        return False

    video_link = f"https://youtube.com/shorts/{video_id}" if video_id else "(saved as GitHub Artifact)"
    msg = EmailMessage()
    msg["Subject"] = f"History 101 完成通知：中華上下五千年已播畢至 EP{episode_num:02d}（已暫停等待新指令）"
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg.set_content(
        f"您好，\n\n"
        f"《中華上下五千年》已順利完成第 {episode_num:02d} 集上傳！\n\n"
        f"- 最後一集標題：{title}\n"
        f"- 影片連結：{video_link}\n"
        f"- 目前狀態：系統已自動暫停於 EP{episode_num:02d}（不會自動發布 EP{episode_num + 1:02d}），等待您下達下一季新指令。\n\n"
        f"YouTube Studio：https://studio.youtube.com/?authuser=ccy2003731@gmail.com\n"
        f"GitHub Actions：https://github.com/ccy2003731/history-101-shorts/actions\n"
    )

    try:
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        except Exception:
            with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        print(f"  [Notify] Sent EP{episode_num:02d} completion email to {to_email}")
        return True
    except Exception as exc:
        print(f"  [Notify] Failed to send email: {exc}")
        return False
