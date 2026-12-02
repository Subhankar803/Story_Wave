"""Story Wave Soundscape integration service.
Coordinates emotional atmosphere generation via story-wave-soundscape service.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path
from typing import Any, Optional

from app.core.logging import logger

# Register story-wave-soundscape/app as 'soundscape_app' package alias to avoid namespace collision with backend/app
_soundscape_pkg_dir = Path(__file__).resolve().parent.parent.parent / "story-wave-soundscape" / "app"
if _soundscape_pkg_dir.exists() and "soundscape_app" not in sys.modules:
    _pkg = types.ModuleType("soundscape_app")
    _pkg.__path__ = [str(_soundscape_pkg_dir)]
    _pkg.__package__ = "soundscape_app"
    sys.modules["soundscape_app"] = _pkg

_service_instance = None


def get_soundscape_service():
    """Lazily initialize and return the singleton soundscape service instance."""
    global _service_instance
    if _service_instance is not None:
        return _service_instance

    try:
        from soundscape_app.config import Settings
        from soundscape_app.service import build_service

        # Detect GPU availability or default to dev_fake for instantaneous local generation
        has_cuda = False
        try:
            import torch
            has_cuda = torch.cuda.is_available()
        except Exception:
            has_cuda = False

        force_fake = os.environ.get("DEV_FAKE", "1" if not has_cuda else "0")
        os.environ.setdefault("DEV_FAKE", str(force_fake))
        is_dev_fake = str(force_fake).strip().lower() in {"1", "true", "yes", "on"}

        data_dir = os.path.join(tempfile.gettempdir(), "sw_soundscape_data")
        os.makedirs(os.path.join(data_dir, "out"), exist_ok=True)
        os.makedirs(os.path.join(data_dir, "cache"), exist_ok=True)

        settings = Settings(
            dev_fake=is_dev_fake,
            gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
            gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
            data_dir=data_dir,
            max_pending=20,
            job_ttl_seconds=3600,
        )

        _service_instance = build_service(settings)
        _service_instance.start()
        logger.info(f"Soundscape service started (dev_fake={is_dev_fake}, data_dir={data_dir})")
        return _service_instance
    except Exception as e:
        logger.warning(f"Could not initialize story-wave-soundscape service: {e}")
        return None


def infer_environment(
    context: str = "",
    situation: str = "",
    dialogue: str = "",
    emotion: str = "calm",
    intensity: int = 5,
) -> str:
    """Infer distinct scene environment and acoustic atmosphere from dialogue, situation, emotion, and context."""
    primary = f"{dialogue} {situation}".lower()
    fallback = (context or "").lower()
    emo = (emotion or "calm").lower()

    def _has(words: tuple[str, ...]) -> bool:
        return any(w in primary for w in words) or any(w in fallback for w in words)

    # Prioritize explicit physical cues in the dialogue itself, then situation/context
    if any(w in primary for w in ("rain", "storm", "thunder", "monsoon", "downpour", "wet", "umbrella")):
        base = "steady rain falling softly on stone and leaves"
    elif any(w in primary for w in ("river", "rapids", "ferry", "dock", "water", "ghat", "harbor", "ocean", "sea", "wave")):
        base = "gentle flowing river water along a misty shoreline"
    elif any(w in primary for w in ("fire", "flame", "torch", "campfire", "hearth", "burn", "ember", "ash")):
        base = "warm crackling campfire embers in open night air"
    elif any(w in primary for w in ("forest", "woods", "trees", "pines", "leaves", "shadow", "darkness", "night")):
        base = "deep night forest breeze rustling through tall leaves"
    elif any(w in primary for w in ("market", "crowd", "bazaar", "street", "vendor", "shop")):
        base = "busy outdoor marketplace with soft distant crowd murmur"
    elif any(w in primary for w in ("cafe", "café", "restaurant", "table", "tea", "coffee", "dosa")):
        base = "warm indoor cafe ambience with soft distant room murmur"
    elif any(w in primary for w in ("station", "train", "platform", "railway", "tracks")):
        base = "open railway platform with soft wind and distant rail motion"
    elif any(w in primary for w in ("sanctum", "citadel", "temple", "vault", "pillars", "hall", "castle", "gate")):
        base = "vast ancient stone hall with soft airy room ambience"
    elif any(w in primary for w in ("room", "apartment", "house", "bedroom", "study", "office", "door", "window")):
        base = "quiet dimly lit interior room with warm acoustic stillness"
    # Emotion-driven atmospheric soundscape when no explicit place is in the dialogue
    elif any(w in emo for w in ("fear", "anxi", "panic", "terror", "dread")):
        base = "tense night wind with dark rustling air currents"
    elif any(w in emo for w in ("defian", "anger", "angry", "rage", "fury", "courage")):
        base = "sweeping storm wind with deep crackling tension and rolling air"
    elif any(w in emo for w in ("sad", "grief", "sorrow", "mourn", "hurt", "restraint")):
        base = "soft melancholy rainfall on distant rooftops"
    elif any(w in emo for w in ("joy", "happy", "relief", "excite", "cheer", "delight", "love")):
        base = "warm sunlit open-air breeze through rustling meadow grass"
    elif any(w in emo for w in ("curio", "wonder", "inquisit", "mystery")):
        base = "quiet resonant stone corridor with subtle drifting air"
    elif _has(("river", "rapids", "ferry", "dock", "water", "ghat", "harbor")):
        base = "flowing river water along a misty embankment"
    elif _has(("rain", "storm", "thunder", "monsoon", "downpour")):
        base = "steady rain falling on damp stone"
    elif _has(("forest", "woods", "trees", "pines", "wraith")):
        base = "deep night forest with rustling leaves and gentle wind"
    elif _has(("cafe", "café", "restaurant", "market", "crowd", "street")):
        base = "soft indoor cafe and distant street murmur"
    else:
        base = "calm atmospheric breeze with warm cinematic room tone"

    return f"{base} ({emo} tone, level {max(1, min(10, int(intensity)))})"


def compute_soundscape_volume(emotion: str = "calm", intensity: int = 5) -> float:
    """Compute dynamic background sound volume: at least 50% (0.50), scaling with intensity & emotion."""
    e = (emotion or "").lower()
    if any(w in e for w in ("fear", "anxi", "panic", "ang", "rage", "defian", "fury", "fight", "joy", "danger", "urgent")):
        boost = 0.08
    elif any(w in e for w in ("sad", "grief", "sorrow", "alone", "quiet", "mourn")):
        boost = -0.02
    else:
        boost = 0.03

    k = max(1, min(10, int(intensity))) / 10.0
    vol = 0.50 + k * 0.25 + boost
    return round(min(0.85, max(0.50, vol)), 2)


def generate_soundscape_audio(
    environment: str | None = None,
    emotion: str = "calm",
    intensity: int = 5,
    dialogue: str = "",
    duration_seconds: float = 6.0,
    context: str = "",
    situation: str = "",
    timeout: float = 6.0,
) -> Optional[dict[str, Any]]:
    """Generate ambient background soundscape audio layer for dialogue.
    Returns dict with audio_url, volume, and plan, or None if unavailable (FR-9).
    """
    service = get_soundscape_service()
    if not service:
        return None

    env = (environment or "").strip() or infer_environment(
        context=context,
        situation=situation,
        dialogue=dialogue,
        emotion=emotion,
        intensity=intensity,
    )
    duration = max(2.0, min(60.0, float(duration_seconds)))

    try:
        import hashlib
        from soundscape_app.service import JobRequest

        seed_src = f"{env}|{emotion}|{intensity}|{dialogue[:120]}"
        seed_val = int(hashlib.sha256(seed_src.encode("utf-8")).hexdigest()[:8], 16)

        job_req = JobRequest(
            environment=env,
            emotion=emotion,
            intensity=max(1, min(10, int(intensity))),
            dialogue=dialogue[:400],
            duration_seconds=duration,
            seed=seed_val,
            fade=True,
        )

        job = service.submit(job_req)
        start_t = time.time()

        # Wait for generation to finish or timeout
        while job.status in ("planning", "queued", "running") and (time.time() - start_t) < timeout:
            time.sleep(0.05)

        if job.status == "done" and job.audio_path and os.path.exists(job.audio_path):
            filename = f"soundscape_{job.id[:12]}.wav"
            temp_dest = os.path.join(tempfile.gettempdir(), filename)
            try:
                shutil.copyfile(job.audio_path, temp_dest)
            except Exception:
                temp_dest = job.audio_path

            vol = compute_soundscape_volume(emotion=emotion, intensity=intensity)
            plan_dict = {}
            if job.plan:
                plan_dict = job.plan.model_dump() if hasattr(job.plan, "model_dump") else {}
                plan_dict["volume"] = vol

            return {
                "soundscape_url": f"/audio/{filename}",
                "soundscape_volume": vol,
                "soundscape_plan": plan_dict,
                "audio_path": temp_dest,
            }
        else:
            logger.info(f"Soundscape job ended with status '{job.status}' (timeout or failed)")
            return None
    except Exception as e:
        logger.warning(f"Soundscape generation bypassed due to error: {e}")
        return None
