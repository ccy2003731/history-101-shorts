"""Main CLI entry point for generating (and optionally uploading) Mandarin History Shorts."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
from pathlib import Path

from src.config import (
    HOLD_AFTER_EPISODE,
    OUTPUT_DIR,
    YOUTUBE_PRIVACY_STATUS,
    ensure_directories,
    get_voice_for_episode,
)
from src.script_generator import get_episode_for_run, load_state, mark_episode_generated, save_state
from src.tts_engine import synthesize_scene_audio
from src.video_renderer import render_short_video
from src.visual_fetcher import get_scene_background
from src.youtube_uploader import build_youtube_description, has_youtube_credentials, upload_short_to_youtube

MYT_TZ = dt.timezone(dt.timedelta(hours=8))


def current_myt_slot_key() -> str:
    """Bucket current Malaysia time (UTC+8) into a 4-hour slot key (e.g. '2026-12-29_09')."""
    now_myt = dt.datetime.now(MYT_TZ)
    # 4 daily slots around 09:00, 13:00, 17:00, 21:00 MYT -> bucket by 4-hour block
    bucket_hour = ((now_myt.hour - 1) // 4) * 4 + 1
    return f"{now_myt.strftime('%Y-%m-%d')}_{bucket_hour:02d}"


def load_dotenv_if_present() -> None:
    """Load simple KEY=VALUE lines from .env in project root without extra dependencies."""
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


def produce_one_short(
    episode_number: int | None = None,
    force_ai: bool = False,
    upload: bool = False,
    privacy: str = YOUTUBE_PRIVACY_STATUS,
    voice: str | None = None,
    keep_temp: bool = False,
    slot_guard: bool = False,
) -> Path | None:
    ensure_directories()
    state = load_state()

    slot_key = current_myt_slot_key()
    if slot_guard and state.get("last_scheduled_slot") == slot_key:
        print(f"\n=== [SKIP] Slot {slot_key} already completed by primary cron run. No duplicate upload! ===\n")
        return None

    if episode_number is None and not force_ai and HOLD_AFTER_EPISODE > 0:
        next_idx = int(state.get("next_episode_index", 0))
        if next_idx >= HOLD_AFTER_EPISODE:
            print(
                f"\n=== [HOLD] Completed up to Episode {HOLD_AFTER_EPISODE:02d} (中華五千年 finale). "
                "Paused cleanly while waiting for your next series order! ===\n"
            )
            return None

    episode, curriculum_idx = get_episode_for_run(episode_number=episode_number, force_ai=force_ai)
    ep_num = int(episode["episode"])
    slug = episode["year_short"].replace(" ", "_")
    selected_voice, voice_label = get_voice_for_episode(ep_num, override_voice=voice)

    print(f"\n=== Generating Episode {ep_num:02d}: {episode['title']} ===")
    print(f"  [Voice] {selected_voice} ({voice_label})")
    work_dir = OUTPUT_DIR / f"_work_ep{ep_num:02d}"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    scene_assets = []
    for idx, scene in enumerate(episode["scenes"]):
        print(f"  [Scene {idx + 1}/{len(episode['scenes'])}] TTS + Visual: {scene['key_label']}")
        audio_path = work_dir / f"voice_{idx:02d}.mp3"
        duration = synthesize_scene_audio(scene["narration"], audio_path, voice=selected_voice)
        bg_path = get_scene_background(scene, episode, idx)
        scene_assets.append(
            {
                "scene": scene,
                "audio_path": audio_path,
                "duration": duration,
                "bg_path": bg_path,
            }
        )

    output_mp4 = OUTPUT_DIR / f"History101_EP{ep_num:02d}_{slug}.mp4"
    print(f"  [Render] Assembling 1080x1920 Short -> {output_mp4.name}")
    render_short_video(
        episode=episode,
        scene_assets=scene_assets,
        output_mp4=output_mp4,
        work_dir=work_dir,
    )

    # Write ready-to-paste YouTube metadata alongside the MP4
    meta_path = OUTPUT_DIR / f"History101_EP{ep_num:02d}_{slug}.metadata.json"
    meta_payload = {
        "episode": ep_num,
        "voice": selected_voice,
        "voice_type": voice_label,
        "title": episode["title"],
        "description": build_youtube_description(episode),
        "tags": episode.get("tags", []),
        "video_file": output_mp4.name,
    }
    meta_path.write_text(json.dumps(meta_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    video_id: str | None = None
    if upload:
        if has_youtube_credentials():
            video_id = upload_short_to_youtube(output_mp4, episode, privacy_status=privacy)
        else:
            print("  [YouTube] Skipped upload: YouTube credentials not set yet (MP4 saved locally).")

    mark_episode_generated(curriculum_idx, ep_num, str(output_mp4.name), video_id)
    if slot_guard:
        updated_state = load_state()
        updated_state["last_scheduled_slot"] = slot_key
        save_state(updated_state)

    if HOLD_AFTER_EPISODE > 0 and ep_num == HOLD_AFTER_EPISODE:
        from src.notifier import send_hold_notification_email

        print(f"  [Hold] Reached final episode EP{ep_num:02d}. Future scheduled runs will pause until next order.")
        send_hold_notification_email(ep_num, episode["title"], video_id)

    if not keep_temp and work_dir.exists():
        shutil.rmtree(work_dir, ignore_errors=True)

    print(f"=== Done! Saved: {output_mp4} ===\n")
    return output_mp4


def main() -> None:
    load_dotenv_if_present()

    parser = argparse.ArgumentParser(description="History 101 Mandarin YouTube Shorts Automation")
    parser.add_argument("--episode", type=int, default=None, help="Generate a specific episode number (e.g. 1)")
    parser.add_argument("--count", type=int, default=1, help="How many consecutive Shorts to generate (e.g. 4)")
    parser.add_argument("--use-ai", action="store_true", help="Force generating brand-new episode via Gemini/Groq")
    parser.add_argument("--upload", action="store_true", help="Upload generated Short(s) to YouTube")
    parser.add_argument("--privacy", default=YOUTUBE_PRIVACY_STATUS, choices=["private", "unlisted", "public"])
    parser.add_argument("--voice", default=None, help="Optional edge-tts voice override (default: odd=female, even=male)")
    parser.add_argument("--keep-temp", action="store_true", help="Keep intermediate render files")
    parser.add_argument("--slot-guard", action="store_true", help="Skip if current 4-hour MYT slot already ran")
    args = parser.parse_args()

    for i in range(args.count):
        ep = args.episode if (args.episode is not None and i == 0) else None
        produce_one_short(
            episode_number=ep,
            force_ai=args.use_ai,
            upload=args.upload,
            privacy=args.privacy,
            voice=args.voice,
            keep_temp=args.keep_temp,
            slot_guard=args.slot_guard,
        )


if __name__ == "__main__":
    main()
