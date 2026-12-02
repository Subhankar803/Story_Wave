"""Sound generators. MossGenerator needs an NVIDIA GPU (16 GB+); FakeGenerator is for dev and tests."""
from __future__ import annotations

import gc
import hashlib
import os

import numpy as np

from .config import Settings


class GeneratorOutOfMemory(RuntimeError):
    pass


class MossGenerator:
    """Settings mirror the notebook variant that sounded best: 4 s latent, 30 steps, cfg 4.0.

    max_inference_seconds MUST match the clip length. Without it the pipeline denoises its full default
    latent and runs out of memory on a 16 GB GPU during the VAE decode."""

    sample_rate = 48000

    def __init__(self, settings: Settings):
        self.s = settings
        self.pipe = None
        self._torch = None

    def load(self) -> None:
        # Must be set before torch is imported.
        os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
        os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
        os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
        os.environ.setdefault("USE_TF", "0")
        os.environ.setdefault("USE_JAX", "0")
        os.environ.setdefault("USE_FLAX", "0")
        os.environ.setdefault("USE_TORCH", "1")

        import torch
        from moss_soundeffect_v2 import MossSoundEffectPipeline

        if not torch.cuda.is_available():
            raise RuntimeError("No CUDA GPU found. Run with --gpus all, or set DEV_FAKE=1 for local testing.")
        self._torch = torch
        self.pipe = MossSoundEffectPipeline.from_pretrained(
            self.s.model_id, torch_dtype=torch.bfloat16, device="cuda"
        )
        self.sample_rate = int(self.pipe.sample_rate)

    def generate(self, prompt: str, seed: int = 0) -> np.ndarray:
        """Returns mono float32 audio of clip_seconds length."""
        torch = self._torch
        gc.collect()
        torch.cuda.empty_cache()
        try:
            audio = self.pipe(
                prompt=prompt,
                seconds=self.s.clip_seconds,
                num_inference_steps=self.s.steps,
                cfg_scale=self.s.cfg_scale,
                seed=int(seed),
                max_inference_seconds=int(self.s.clip_seconds + 0.999),
            )
            wav = audio[0].float().cpu().numpy()  # (C, T) or (T,)
            del audio
        except torch.cuda.OutOfMemoryError as exc:
            gc.collect()
            torch.cuda.empty_cache()
            raise GeneratorOutOfMemory("GPU ran out of memory while generating") from exc
        finally:
            gc.collect()
            torch.cuda.empty_cache()
        if wav.ndim == 2:
            wav = wav.mean(axis=0)
        return wav.astype(np.float32)


class FakeGenerator:
    """Procedural multi-environment ambient sound generator using shaped organic noise.
    Zero electronic sine beeps or harsh tones — produces natural water, rain, wind, fire,
    cafe murmur, and warm acoustic room textures driven by scene, emotion, and intensity.
    """

    sample_rate = 48000

    def __init__(self, settings: Settings):
        self.s = settings

    def load(self) -> None:
        pass

    @staticmethod
    def _smooth(x: np.ndarray, win: int) -> np.ndarray:
        """Fast O(n) moving-average low-pass filter using cumulative sums."""
        if win <= 1:
            return x
        cs = np.cumsum(np.pad(x, (win, 0), mode="edge"), dtype=np.float64)
        out = ((cs[win:] - cs[:-win]) / float(win)).astype(np.float32)
        return out - float(np.mean(out))

    def _band(self, rng: np.random.Generator, n: int, low_win: int, high_win: int) -> np.ndarray:
        """Band-limited organic noise between two smoothing cutoffs (never beeps)."""
        raw = rng.standard_normal(n).astype(np.float32)
        lp = self._smooth(raw, high_win) if high_win > 1 else raw
        hp = self._smooth(raw, low_win) if low_win > 1 else np.zeros_like(raw)
        band = lp - hp
        peak = float(np.abs(band).max())
        return (band / peak) if peak > 1e-6 else band

    def generate(self, prompt: str, seed: int = 0) -> np.ndarray:
        prompt_lower = (prompt or "").lower()
        digest = hashlib.sha256(f"{prompt}|{seed}".encode()).digest()
        rng = np.random.default_rng(int.from_bytes(digest[:8], "little"))
        sr = self.sample_rate
        total_seconds = max(1, int(self.s.clip_seconds))
        n = sr * total_seconds
        t = np.linspace(0.0, total_seconds, n, endpoint=False, dtype=np.float32)

        # Intensity factor (0.3 to 1.0) tunes motion & richness
        import re as _re
        m_int = _re.search(r"(?:intensity|level)\s*(\d+)", prompt_lower)
        inten = max(1, min(10, int(m_int.group(1)))) / 10.0 if m_int else 0.6

        # Smooth organic LFO (controls swell only — sub-audible < 0.5 Hz, never audible beep)
        lfo_rate = 0.14 + 0.18 * inten
        swell1 = 0.55 + 0.45 * np.sin(2.0 * np.pi * lfo_rate * t + rng.uniform(0, 6.28))
        swell2 = 0.60 + 0.40 * np.sin(2.0 * np.pi * (lfo_rate * 0.57) * t + rng.uniform(0, 6.28))

        # 1. WATER / RIVER / OCEAN / HARBOR
        if any(w in prompt_lower for w in ("river", "rapids", "water", "dock", "ferry", "harbor", "stream", "flow", "lake", "ocean", "sea", "shore")):
            deep_current = self._band(rng, n, low_win=900, high_win=140) * (0.55 + 0.45 * swell1)
            mid_flow = self._band(rng, n, low_win=180, high_win=28) * (0.45 + 0.55 * swell2)
            foam_spray = self._band(rng, n, low_win=32, high_win=6) * (0.20 + 0.25 * inten * swell1)
            audio = 0.50 * deep_current + 0.36 * mid_flow + 0.18 * foam_spray

        # 2. RAIN / STORM / MONSOON / SADNESS
        elif any(w in prompt_lower for w in ("rain", "storm", "monsoon", "thunder", "patter", "downpour", "damp", "rooftop")):
            steady_rain = self._band(rng, n, low_win=120, high_win=12) * (0.65 + 0.35 * swell2)
            soft_patter = self._band(rng, n, low_win=24, high_win=4)
            # Soft filtered noise droplets (NO sine-wave pings!)
            drops = np.zeros(n, dtype=np.float32)
            num_drops = int(total_seconds * (18 + 20 * inten))
            for dt in rng.integers(0, max(1, n - 400), size=num_drops):
                dlen = min(320, n - dt)
                burst = self._smooth(rng.standard_normal(dlen).astype(np.float32), 6)
                burst *= np.exp(-np.linspace(0.0, 6.0, dlen, dtype=np.float32))
                drops[dt:dt + dlen] += burst * rng.uniform(0.15, 0.45)
            distant_thunder = self._band(rng, n, low_win=1400, high_win=260) * (0.30 * inten * swell1)
            audio = 0.48 * steady_rain + 0.26 * soft_patter + 0.18 * drops + 0.24 * distant_thunder

        # 3. FIRE / EMBER / DEFIANCE / ACTION
        elif any(w in prompt_lower for w in ("fire", "flame", "ember", "hearth", "campfire", "crackling", "defian", "anger", "rage", "fury")):
            warm_rumble = self._band(rng, n, low_win=700, high_win=110) * (0.55 + 0.45 * swell1)
            wind_rush = self._band(rng, n, low_win=220, high_win=34) * (0.35 + 0.50 * inten * swell2)
            crackles = np.zeros(n, dtype=np.float32)
            for ct in rng.integers(0, max(1, n - 250), size=int(total_seconds * 14)):
                clen = min(180, n - ct)
                pop = self._band(rng, clen, low_win=16, high_win=2)
                pop *= np.exp(-np.linspace(0.0, 8.0, clen, dtype=np.float32))
                crackles[ct:ct + clen] += pop * rng.uniform(0.20, 0.55)
            audio = 0.50 * warm_rumble + 0.34 * wind_rush + 0.22 * crackles

        # 4. WIND / FOREST / NIGHT / FEAR / TENSE
        elif any(w in prompt_lower for w in ("wind", "forest", "woods", "trees", "leaves", "night", "breeze", "eerie", "fear", "anxi", "tense", "panic", "meadow")):
            air_swell = self._band(rng, n, low_win=500, high_win=75) * (0.45 + 0.55 * swell1)
            leaf_rustle = self._band(rng, n, low_win=70, high_win=10) * (0.25 + 0.50 * swell2)
            deep_floor = self._band(rng, n, low_win=1300, high_win=280) * (0.30 + 0.25 * inten)
            audio = 0.52 * air_swell + 0.28 * leaf_rustle + 0.24 * deep_floor

        # 5. MARKET / STREET / CROWD / CAFE / MURMUR
        elif any(w in prompt_lower for w in ("market", "crowd", "street", "bazaar", "cafe", "murmur", "tavern", "station", "platform")):
            room_bed = self._band(rng, n, low_win=650, high_win=95)
            # Syllabic-rate speech-like envelope modulating filtered mid-band noise (zero sine tones!)
            syll_env = np.abs(self._smooth(rng.standard_normal(n).astype(np.float32), 2800))
            syll_env /= max(float(syll_env.max()), 1e-6)
            chatter = self._band(rng, n, low_win=190, high_win=26) * (0.35 + 0.65 * syll_env)
            soft_clink = self._band(rng, n, low_win=38, high_win=8) * 0.12 * swell2
            audio = 0.45 * room_bed + 0.45 * chatter + soft_clink

        # 6. WARM ROOM / STONE HALL / CORRIDOR / STUDY / CURIOSITY / DEFAULT
        else:
            warm_tone = self._band(rng, n, low_win=950, high_win=150) * (0.65 + 0.35 * swell1)
            soft_air = self._band(rng, n, low_win=240, high_win=42) * (0.35 + 0.30 * swell2)
            # Optional joyful/bright shimmer or deep mysterious resonance via filtered noise only
            brightness = 0.18 if any(w in prompt_lower for w in ("joy", "happy", "sunlit", "bright", "relief")) else 0.10
            shimmer = self._band(rng, n, low_win=60, high_win=14) * brightness * swell2
            audio = 0.58 * warm_tone + 0.30 * soft_air + shimmer

        # Remove DC offset and normalize smoothly (warm 0.58 peak avoids harsh clipping or loudness spikes)
        audio = audio - float(np.mean(audio))
        peak = float(np.abs(audio).max())
        if peak > 1e-6:
            audio = (audio / peak) * 0.58
        return audio.astype(np.float32)
