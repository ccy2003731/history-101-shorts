"""Headless YouTube Data API v3 uploader using OAuth2 Refresh Token."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from src.config import YOUTUBE_CATEGORY_ID, YOUTUBE_PRIVACY_STATUS

YOUTUBE_UPLOAD_SCOPE = ["https://www.googleapis.com/auth/youtube.upload"]


def has_youtube_credentials() -> bool:
    return all(
        os.getenv(k, "").strip()
        for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    )


def build_youtube_description(episode: dict[str, Any]) -> str:
    extra = episode.get("description_extra", "")
    series_name = episode.get("series_name", "世界史編年")
    series_ep = int(episode.get("series_episode", episode["episode"]))
    series_tagline = (
        "每天更新 4 集，帶你縱覽中華五千年文明興衰！"
        if "中華" in series_name
        else "每天更新 4 集，帶你從公元前(BC)一路學到公元後(AD)！"
    )
    lines = [
        f"📜 History 101 {series_name}｜第 {series_ep:02d} 集",
        f"⏳ 時間：{episode['year_label']} ({episode['year_short']})",
        f"🌍 文明／地區：{episode['era']} · {episode['region']}",
        "",
        extra,
        "",
        series_tagline,
        "歡迎訂閱頻道並在留言區留下你最想了解的歷史事件 👇",
        "",
        " ".join(f"#{tag.lstrip('#')}" for tag in episode.get("tags", ["世界歷史", "Shorts"])),
    ]
    return "\n".join(lines).strip()


def upload_short_to_youtube(
    video_path: Path,
    episode: dict[str, Any],
    privacy_status: str = YOUTUBE_PRIVACY_STATUS,
) -> str:
    """Upload rendered MP4 to YouTube and return the new video ID."""
    if not has_youtube_credentials():
        raise RuntimeError(
            "Missing YouTube OAuth env vars (YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN). "
            "Run 'python scripts/setup_youtube_oauth.py' once to generate them."
        )

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"].strip(),
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
        scopes=YOUTUBE_UPLOAD_SCOPE,
    )
    creds.refresh(Request())

    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": episode["title"][:100],
            "description": build_youtube_description(episode),
            "tags": episode.get("tags", ["世界歷史", "歷史科普", "Shorts"]),
            "categoryId": YOUTUBE_CATEGORY_ID,
            "defaultLanguage": "zh-Hant",
            "defaultAudioLanguage": "zh",
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response["id"]
    print(f"[YouTube] Uploaded successfully: https://youtube.com/shorts/{video_id} (privacy={privacy_status})")
    return video_id
