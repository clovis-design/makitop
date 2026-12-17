"""Application des effets audio via audiomentations."""

import numpy as np

from makitop.model.effects import AUDIO_CATALOG

SAMPLE_RATE = 48000
_MIN_SAMPLES = 2048


def has_audio_effects(effects) -> bool:
    return any(e.kind in AUDIO_CATALOG for e in effects)


def apply(samples: np.ndarray, effects, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Applique les effets audio à un tableau (N, 2) stéréo float32."""
    audio_effects = [e for e in effects if e.kind in AUDIO_CATALOG]
    if not audio_effects:
        return samples
    # audiomentations attend (canaux, échantillons)
    audio = np.ascontiguousarray(samples.T, dtype=np.float32)
    for effect in audio_effects:
        audio = _apply_one(audio, effect, sample_rate)
    return audio.T


def _apply_one(audio: np.ndarray, effect, sample_rate: int) -> np.ndarray:
    import audiomentations as A

    # Les transforms nécessitent un minimum d'échantillons.
    n = audio.shape[1]
    if n < _MIN_SAMPLES:
        pad = np.zeros((audio.shape[0], _MIN_SAMPLES - n), dtype=np.float32)
        audio = np.concatenate([audio, pad], axis=1)
        result = _transform(effect, A, sample_rate)(audio, sample_rate=sample_rate)
        return result[:, :n]
    return _transform(effect, A, sample_rate)(audio, sample_rate=sample_rate)


def _transform(effect, A, sample_rate: int):
    kind, v = effect.kind, effect.amount
    if kind == "audio_highpass":
        return A.HighPassFilter(min_cutoff_freq=v, max_cutoff_freq=v, p=1.0)
    if kind == "audio_lowpass":
        return A.LowPassFilter(min_cutoff_freq=v, max_cutoff_freq=v, p=1.0)
    if kind == "audio_reverb":
        size = max(1.0, v * 20 + 1)
        return A.RoomSimulator(
            min_size_x=size, max_size_x=size,
            min_size_y=size, max_size_y=size,
            min_size_z=size, max_size_z=size,
            p=1.0,
        )
    if kind == "audio_noise":
        return A.AddGaussianNoise(min_amplitude=v * 0.02, max_amplitude=v * 0.02, p=1.0)
    raise ValueError(f"Effet audio inconnu : {kind!r}")
