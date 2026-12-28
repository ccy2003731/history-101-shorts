"""Episode selection and optional free-LLM script generation (Gemini / Groq)."""

from __future__ import annotations

import json
import re
from typing import Any

from src.config import (
    CURRICULUM_FILE,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GROQ_API_KEY,
    GROQ_MODEL,
    STATE_FILE,
)


def load_curriculum() -> list[dict[str, Any]]:
    if not CURRICULUM_FILE.exists():
        return []
    return json.loads(CURRICULUM_FILE.read_text(encoding="utf-8"))


def save_curriculum(items: list[dict[str, Any]]) -> None:
    CURRICULUM_FILE.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        return {"next_episode_index": 0, "generated_episodes": []}
    return json.loads(STATE_FILE.read_text(encoding="utf-8"))


def save_state(state: dict[str, Any]) -> None:
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a JSON object from an LLM response that may include markdown fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def generate_next_episode_with_llm(existing_episodes: list[dict[str, Any]]) -> dict[str, Any]:
    """Use free Gemini or Groq API to generate the next chronological BC->AD Mandarin history episode."""
    next_ep_num = len(existing_episodes) + 1
    covered = [f"EP{e['episode']}: {e['year_short']} - {e['title']}" for e in existing_episodes[-25:]]

    prompt = f"""你是一位頂級的繁體中文世界史科普老師，正在製作一個從公元前(BC)到公元後(AD)的全球歷史教學 YouTube Shorts 頻道《History 101 世界史編年》。

目前已製作過的最近劇集（請絕對不要重複相同事件）：
{chr(10).join(covered)}

請創作第 {next_ep_num} 集，挑選一個尚未講過的重大世界歷史事件（橫跨美索不達米亞、古埃及、古印度、中國、古希臘、波斯、古羅馬、馬雅、阿拉伯、中世紀歐洲、文藝復興、奧斯曼、大航海、啟蒙運動、工業革命或近現代史，盡量按時間線推進或補全重要歷史節點）。

嚴格要求：
1. 所有中文字（標題、旁白、年代、地區、標籤）必須 100% 使用「繁體中文（正體中文）」，不可混入簡體字！
2. 返回純 JSON 物件，不要附加解釋文字。
3. 總旁白控制在 140~180 個中文字左右（朗讀約 35~48 秒），分成 5 個 scenes。
4. 第 1 句必須是 2 秒抓人眼球的懸念開場（Hook），第 5 句給出簡短總結和互動提問。
5. 每個 scene 必須包含：
   - narration: 22~38 個中文字的自然口語普通話旁白（繁體中文）
   - visual_query: 3~6 個英文關鍵詞，用於 Wikipedia / Wikimedia Commons 搜尋真實歷史文物、油畫、古建築或古地圖
   - key_label: 8~14 個中文字的螢幕重點標籤（繁體中文）

JSON 格式範例：
{{
  "episode": {next_ep_num},
  "year_label": "公元前 509 年",
  "year_short": "509 BC",
  "era": "古典時代 · 羅馬共和國",
  "region": "歐洲 · 義大利",
  "title": "【世界史{next_ep_num:02d}】公元前509年：... #Shorts",
  "description_extra": "一句話歷史背景說明（繁體中文）。",
  "tags": ["世界歷史", "歷史科普", "公元前", "Shorts"],
  "scenes": [
    {{
      "narration": "...",
      "visual_query": "Roman Senate ancient marble relief",
      "key_label": "..."
    }}
  ]
}}
"""

    if GEMINI_API_KEY:
        from google import genai

        client = genai.Client(api_key=GEMINI_API_KEY)
        resp = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
        episode = _extract_json_object(resp.text)
        episode["episode"] = next_ep_num
        return episode

    if GROQ_API_KEY:
        from groq import Groq

        client = Groq(api_key=GROQ_API_KEY)
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
        )
        episode = _extract_json_object(resp.choices[0].message.content)
        episode["episode"] = next_ep_num
        return episode

    raise RuntimeError(
        "All starter episodes in data/curriculum.json have been used! "
        "Add a free GEMINI_API_KEY (aistudio.google.com) or GROQ_API_KEY (console.groq.com) "
        "to automatically generate unlimited new episodes, or append more episodes to data/curriculum.json."
    )


def get_episode_for_run(episode_number: int | None = None, force_ai: bool = False) -> tuple[dict[str, Any], int]:
    """Return (episode_dict, curriculum_index)."""
    curriculum = load_curriculum()
    state = load_state()

    if force_ai:
        episode = generate_next_episode_with_llm(curriculum)
        curriculum.append(episode)
        save_curriculum(curriculum)
        return episode, len(curriculum) - 1

    if episode_number is not None:
        for idx, item in enumerate(curriculum):
            if int(item["episode"]) == int(episode_number):
                return item, idx
        raise ValueError(f"Episode {episode_number} not found in data/curriculum.json")

    idx = int(state.get("next_episode_index", 0))
    if idx < len(curriculum):
        return curriculum[idx], idx

    # Auto-expand using free Gemini/Groq API once starter episodes finish
    episode = generate_next_episode_with_llm(curriculum)
    curriculum.append(episode)
    save_curriculum(curriculum)
    return episode, len(curriculum) - 1


def mark_episode_generated(curriculum_index: int, episode_number: int, video_path: str, video_id: str | None = None) -> None:
    state = load_state()
    state["next_episode_index"] = max(int(state.get("next_episode_index", 0)), curriculum_index + 1)
    history = state.setdefault("generated_episodes", [])
    history.append(
        {
            "episode": episode_number,
            "video_path": video_path,
            "youtube_video_id": video_id,
        }
    )
    save_state(state)
