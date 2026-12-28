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
    """Use free Gemini or Groq API to continue generating Traditional Chinese 中華五千年 episodes."""
    next_ep_num = len(existing_episodes) + 1
    china_count = sum(1 for e in existing_episodes if "中華" in e.get("series_name", ""))
    next_series_ep = china_count + 1
    covered = [f"EP{e['episode']}: {e['year_short']} - {e['title']}" for e in existing_episodes[-30:]]

    prompt = f"""你是一位頂級的繁體中文歷史科普老師，正在製作 YouTube Shorts 系列《History 101 · 中華五千年》——深入講述中國五千年歷史（從三皇五帝、夏商周、春秋戰國、秦漢、三國魏晉、隋唐、宋元明清到近現代的重大戰役、帝王、科技發明、文化奇蹟與制度變革）。

目前已製作過的最近劇集（請絕對不要重複相同事件）：
{chr(10).join(covered)}

請創作《中華五千年》第 {next_series_ep} 集（總第 {next_ep_num} 集），挑選一個尚未講過、極具故事張力的中國歷史事件或人物。

嚴格要求：
1. 所有中文字（標題、旁白、年代、地區、標籤）必須 100% 使用「繁體中文（正體中文）」，不可混入簡體字！
2. 返回純 JSON 物件，不要附加解釋文字。
3. 總旁白控制在 140~180 個中文字左右（朗讀約 35~48 秒），分成 5 個 scenes。
4. 第 1 句必須是 2 秒抓人眼球的懸念開場（Hook），第 5 句給出簡短總結和互動提問。
5. 每個 scene 必須包含：
   - narration: 22~38 個中文字的自然口語普通話旁白（繁體中文）
   - visual_query: 3~6 個英文關鍵詞，用於 Wikipedia / Wikimedia Commons 搜尋真實中國歷史文物、古畫、遺址或建築
   - key_label: 8~14 個中文字的螢幕重點標籤（繁體中文）

JSON 格式範例：
{{
  "episode": {next_ep_num},
  "series_name": "中華五千年",
  "series_episode": {next_series_ep},
  "year_label": "公元前 256 年",
  "year_short": "256 BC",
  "era": "戰國奇蹟 · 都江堰",
  "region": "中國 · 四川",
  "title": "【中華五千年{next_series_ep:02d}】公元前256年：李冰修都江堰，為何兩千年不倒？ #Shorts",
  "description_extra": "一句話歷史背景說明（繁體中文）。",
  "tags": ["中華五千年", "中國歷史", "歷史科普", "Shorts"],
  "scenes": [
    {{
      "narration": "...",
      "visual_query": "Dujiangyan irrigation system Sichuan China",
      "key_label": "..."
    }}
  ]
}}
"""

    if GEMINI_API_KEY:
        from google import genai

        client = genai.Client(api_key=GEMINI_API_KEY)
        candidates = list(dict.fromkeys([GEMINI_MODEL, "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash-lite"]))
        last_err: Exception | None = None
        for model_name in candidates:
            try:
                resp = client.models.generate_content(model=model_name, contents=prompt)
                episode = _extract_json_object(resp.text)
                episode["episode"] = next_ep_num
                episode.setdefault("series_name", "中華五千年")
                episode.setdefault("series_episode", next_series_ep)
                return episode
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"All Gemini models failed: {last_err}")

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
