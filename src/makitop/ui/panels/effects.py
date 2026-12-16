"""Section « Effets » du panneau médias : catalogue de vignettes à appliquer au clip choisi."""

from collections.abc import Callable

import cv2
import dearpygui.dearpygui as dpg
import numpy as np

from makitop.engine.effects import video
from makitop.model.effects import AUDIO_CATALOG, AUDIO_CATEGORIES, CATALOG, CATEGORIES, Effect
from makitop.ui.panels import catalog_grid
from makitop.ui.panels.catalog_grid import THUMB_H, THUMB_W

REGISTRY = "effects_texture_registry"
HINT = "Sélectionnez un clip dans la timeline, puis cliquez sur un effet."
_HINT_COLOR = (150, 155, 175)
_TILE_BG = np.array([24, 28, 58], dtype=np.float32)
# Instant montré sur la vignette (clip de 2 s) pour que l'effet animé soit visible.
_PREVIEW_TIMES = {"fade_in": 0.4, "fade_out": 1.6, "zoom": 2.0}
_PREVIEW_SCALE = 4

_on_apply: Callable[[str], None] | None = None
_VIDEO_GROUP = "effects_video_group"
_AUDIO_GROUP = "effects_audio_group"


def button_tag(kind: str) -> str:
    return f"effect_button_{kind}"


def texture_tag(kind: str) -> str:
    return f"effect_texture_{kind}"


def bind(on_apply: Callable[[str], None]) -> None:
    global _on_apply
    _on_apply = on_apply


def _sample(width: int, height: int) -> np.ndarray:
    """Paysage synthétique : ciel, soleil, collines."""
    y = np.linspace(0, 1, height, dtype=np.float32)[:, None, None]
    x = np.linspace(0, 1, width, dtype=np.float32)[None, :, None]
    top, bottom = np.float32([70, 130, 220]), np.float32([250, 180, 120])
    image = np.broadcast_to(top * (1 - y) + bottom * y, (height, width, 3)).copy()
    sun = (x - 0.7) ** 2 * (width / height) ** 2 + (y - 0.42) ** 2 < 0.18 ** 2
    image[sun[..., 0]] = (255, 230, 120)
    hills = y > 0.72 + 0.06 * np.sin(x * 9)
    image[hills[..., 0]] = (40, 110, 70)
    return image.astype(np.uint8)


def thumbnail(kind: str) -> np.ndarray:
    """Vignette RGBA flottante (aplatie) montrant l'effet sur l'image d'exemple.

    L'effet est calculé à une taille proche de la preview, puis réduit, pour que
    la vignette ressemble au résultat réel (flou, pixels…)."""
    effect = Effect(kind, CATALOG[kind].default)
    large = _sample(THUMB_W * _PREVIEW_SCALE, THUMB_H * _PREVIEW_SCALE)
    image = video.apply(large, (effect,), _PREVIEW_TIMES.get(kind, 1.0), 2.0, 7)
    image = cv2.resize(image, (THUMB_W, THUMB_H), interpolation=cv2.INTER_AREA)
    rgb = image[..., :3].astype(np.float32)
    if image.shape[2] == 4:
        alpha = image[..., 3:4].astype(np.float32) / 255
        rgb = rgb * alpha + _TILE_BG * (1 - alpha)
    rgba = np.dstack((rgb / 255, np.ones(rgb.shape[:2], dtype=np.float32)))
    return rgba.astype(np.float32).ravel()


def _audio_thumbnail(kind: str) -> np.ndarray:
    """Vignette waveform pour un effet audio."""
    img = np.full((THUMB_H, THUMB_W, 3), [24, 28, 58], dtype=np.float32)
    x = np.linspace(0, 2 * np.pi, THUMB_W)
    spec = AUDIO_CATALOG[kind]
    # Visualisation spécifique par effet
    if kind == "audio_highpass":
        wave = np.sin(x * 6) * 0.5
        fade = np.linspace(0, 1, THUMB_W)
        wave = wave * fade
    elif kind == "audio_lowpass":
        wave = np.sin(x) * 0.7
        fade = np.linspace(1, 0, THUMB_W) ** 2
        wave = wave * fade + np.sin(x * 6) * (1 - fade) * 0.1
    elif kind == "audio_reverb":
        wave = np.sin(x) * np.exp(-x * 0.4)
        wave = wave + np.roll(wave, THUMB_W // 4) * 0.4
    else:  # audio_noise
        rng = np.random.default_rng(42)
        wave = rng.uniform(-0.7, 0.7, THUMB_W)
    cy = THUMB_H // 2
    amp = int(THUMB_H * 0.38)
    color = np.array([140, 200, 255], dtype=np.float32)
    for px in range(THUMB_W):
        y = int(cy - wave[px] * amp)
        y = max(1, min(THUMB_H - 2, y))
        img[y - 1:y + 2, px] = color
    rgba = np.dstack((img / 255, np.ones((THUMB_H, THUMB_W), dtype=np.float32)))
    return rgba.astype(np.float32).ravel()


def _load_textures() -> None:
    if dpg.does_alias_exist(REGISTRY):
        return
    with dpg.texture_registry(tag=REGISTRY):
        for kind in CATALOG:
            if kind in AUDIO_CATALOG:
                dpg.add_static_texture(width=THUMB_W, height=THUMB_H,
                                       default_value=_audio_thumbnail(kind),
                                       tag=texture_tag(kind))
            else:
                dpg.add_static_texture(width=THUMB_W, height=THUMB_H,
                                       default_value=thumbnail(kind), tag=texture_tag(kind))


def build() -> None:
    """Construit le contenu de la section, dans le conteneur courant."""
    _load_textures()
    dpg.add_text(HINT, wrap=0, color=_HINT_COLOR)
    with dpg.group(tag=_VIDEO_GROUP):
        for category in CATEGORIES:
            kinds = [kind for kind, spec in CATALOG.items() if spec.category == category]
            catalog_grid.section(category, kinds, _tile)
    with dpg.group(tag=_AUDIO_GROUP, show=False):
        for category in AUDIO_CATEGORIES:
            kinds = [kind for kind, spec in AUDIO_CATALOG.items() if spec.category == category]
            catalog_grid.section(category, kinds, _tile)


def set_clip_mode(video: bool = True, audio: bool = False) -> None:
    if dpg.does_item_exist(_VIDEO_GROUP):
        dpg.configure_item(_VIDEO_GROUP, show=video)
    if dpg.does_item_exist(_AUDIO_GROUP):
        dpg.configure_item(_AUDIO_GROUP, show=audio)


def _tile(kind: str) -> None:
    spec = CATALOG[kind]
    catalog_grid.tile(button_tag(kind), texture_tag(kind), spec.label, spec.description,
                      _clicked, kind)


def _clicked(sender, app_data, kind: str) -> None:
    if _on_apply is not None:
        _on_apply(kind)
