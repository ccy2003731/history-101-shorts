"""Configuration loader for History 101 Mandarin YouTube Shorts generator."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
ASSETS_DIR = PROJECT_ROOT / "assets"
MUSIC_DIR = ASSETS_DIR / "music"
CACHE_DIR = PROJECT_ROOT / "cache"
OUTPUT_DIR = PROJECT_ROOT / "output"

CURRICULUM_FILE = DATA_DIR / "curriculum.json"
STATE_FILE = DATA_DIR / "state.json"

# Video format (YouTube Shorts 9:16 Full HD)
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30

# Free Mandarin neural voices via edge-tts:
#   Odd episodes (1, 3, 5...): Female voice
#   Even episodes (2, 4, 6...): Male voice
TTS_VOICE_FEMALE = os.getenv("TTS_VOICE_FEMALE", "zh-CN-XiaoxiaoNeural")
TTS_VOICE_MALE = os.getenv("TTS_VOICE_MALE", "zh-CN-YunjianNeural")
TTS_VOICE = os.getenv("TTS_VOICE", "")  # Optional manual override; empty = alternate odd/even
TTS_RATE = os.getenv("TTS_RATE", "+5%")
TTS_PITCH = os.getenv("TTS_PITCH", "+0Hz")

# Optional free-tier LLM API keys for infinite episode generation
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

# Optional free Pexels API key for extra stock visuals
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "").strip()

# Background music (war drums / historical classical tracks in assets/music/)
ENABLE_AMBIENT_PAD = os.getenv("ENABLE_AMBIENT_PAD", "true").lower() == "true"
MUSIC_VOLUME = float(os.getenv("MUSIC_VOLUME", "0.24"))

# YouTube upload defaults
YOUTUBE_PRIVACY_STATUS = os.getenv("YOUTUBE_PRIVACY_STATUS", "public")  # public | unlisted | private
YOUTUBE_CATEGORY_ID = os.getenv("YOUTUBE_CATEGORY_ID", "27")  # 27 = Education

# Pause automation after reaching this episode number (0 = no limit / infinite AI mode)
HOLD_AFTER_EPISODE = int(os.getenv("HOLD_AFTER_EPISODE", "36"))


def get_voice_for_episode(episode_number: int, override_voice: str | None = None) -> tuple[str, str]:
    """Return (voice_name, label). Odd episodes = Female, Even episodes = Male."""
    if override_voice and override_voice.strip():
        return override_voice.strip(), "Custom"
    if TTS_VOICE.strip():
        return TTS_VOICE.strip(), "Custom"
    if int(episode_number) % 2 == 1:
        return TTS_VOICE_FEMALE, "Female (Odd EP)"
    return TTS_VOICE_MALE, "Male (Even EP)"


def find_cjk_font(bold: bool = True) -> tuple[str, int]:
    """Locate a Traditional Chinese-capable font and TTC face index on Windows, macOS, or Linux.

    On Linux Noto CJK TTC collections: index 3 = TC (Traditional Chinese).
    """
    env_font = os.getenv("CJK_FONT_PATH", "").strip()
    if env_font and Path(env_font).exists():
        return env_font, int(os.getenv("CJK_FONT_INDEX", "0"))

    if bold:
        candidates: list[tuple[str, int]] = [
            # Linux Noto CJK TC (Ubuntu / GitHub Actions) — index 3 is TC!
            ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 3),
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 3),
            ("/usr/share/fonts/noto-cjk/NotoSerifCJK-Bold.ttc", 3),
            ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
            # Windows Traditional Chinese (Microsoft JhengHei Bold -> YaHei Bold fallback)
            (r"C:\Windows\Fonts\msjhbd.ttc", 0),
            (r"C:\Windows\Fonts\msjh.ttc", 0),
            (r"C:\Windows\Fonts\msyhbd.ttc", 0),
            (r"C:\Windows\Fonts\simhei.ttf", 0),
            # macOS Traditional Chinese
            ("/System/Library/Fonts/PingFang.ttc", 1),
            ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
        ]
    else:
        candidates = [
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 3),
            ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc", 3),
            ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", 3),
            ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
            (r"C:\Windows\Fonts\msjh.ttc", 0),
            (r"C:\Windows\Fonts\mingliu.ttc", 0),
            (r"C:\Windows\Fonts\msyh.ttc", 0),
            ("/System/Library/Fonts/PingFang.ttc", 1),
        ]

    for path, face_idx in candidates:
        if Path(path).exists():
            return path, face_idx

    raise FileNotFoundError(
        "No Traditional Chinese font found. On Linux install 'fonts-noto-cjk'; "
        "on Windows ensure Microsoft JhengHei (msjhbd.ttc) exists or set CJK_FONT_PATH."
    )


def ensure_directories() -> None:
    """Create runtime directories if missing."""
    for d in (DATA_DIR, ASSETS_DIR, MUSIC_DIR, CACHE_DIR, OUTPUT_DIR):
        d.mkdir(parents=True, exist_ok=True)
