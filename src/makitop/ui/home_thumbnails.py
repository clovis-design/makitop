"""Vignettes des projets de la page d'accueil, calculées en arrière-plan.

Lire un projet et décoder une image de vidéo prend du temps : on le fait dans l'executor de
l'application, puis `tick()` (thread principal) crée les textures Dear PyGui. Le cache est
indexé par (chemin, date de modification) : un projet réenregistré est recalculé, et revenir
sur l'accueil ne relance rien.
"""

import logging
import threading
from concurrent.futures import Executor
from dataclasses import dataclass
from pathlib import Path

import dearpygui.dearpygui as dpg

from makitop.media import thumbnails
from makitop.storage import project_preview
from makitop.storage.project_preview import ProjectPreview

log = logging.getLogger(__name__)

WIDTH, HEIGHT = thumbnails.THUMB_W, thumbnails.THUMB_H
REGISTRY = "home_thumbnail_registry"


@dataclass(frozen=True)
class Thumbnail:
    preview: ProjectPreview | None
    texture: str | None  # None : pas de visuel dans le projet (ou projet illisible)


_cache: dict[Path, tuple[float, Thumbnail]] = {}
_pending: set[tuple[Path, float]] = set()
_ready: list[tuple[Path, float, ProjectPreview | None, list[float] | None]] = []
_lock = threading.Lock()
_counter = 0


def reset() -> None:
    """Oublie tout (à appeler quand le contexte Dear PyGui est recréé, dans les tests)."""
    global _counter
    with _lock:
        _cache.clear()
        _pending.clear()
        _ready.clear()
    _counter = 0


def get(path: Path) -> Thumbnail | None:
    """Vignette à jour du projet, ou None si elle n'est pas (encore) calculée."""
    entry = _cache.get(path)
    if entry is None or entry[0] != _mtime(path):
        return None
    return entry[1]


def request(path: Path, executor: Executor | None) -> None:
    """Lance le calcul si la vignette manque ou n'est plus à jour."""
    if executor is None or get(path) is not None:
        return
    key = (path, _mtime(path))
    with _lock:
        if key in _pending:
            return
        _pending.add(key)
    executor.submit(_compute, *key)


def tick() -> tuple[bool, list[str]]:
    """Crée les textures prêtes. Renvoie (du nouveau ?, textures remplacées) : l'appelant
    supprime ces dernières une fois que plus rien ne les affiche."""
    global _counter
    with _lock:
        ready, _ready[:] = list(_ready), []
    stale = []
    for path, mtime, preview, pixels in ready:
        texture = None
        if pixels is not None:
            if not dpg.does_item_exist(REGISTRY):
                dpg.add_texture_registry(tag=REGISTRY)
            _counter += 1
            texture = f"home_thumbnail_{_counter}"
            dpg.add_static_texture(width=WIDTH, height=HEIGHT, default_value=pixels,
                                   tag=texture, parent=REGISTRY)
        old = _cache.get(path)
        if old is not None and old[1].texture is not None:
            stale.append(old[1].texture)
        _cache[path] = (mtime, Thumbnail(preview, texture))
        with _lock:
            _pending.discard((path, mtime))
    return bool(ready), stale


def _compute(path: Path, mtime: float) -> None:
    preview, pixels = None, None
    try:
        preview = project_preview.read(path)
        if preview is not None and preview.cover is not None:
            pixels = thumbnails.generate(preview.cover, preview.cover_time)
    except Exception:
        log.exception("Vignette impossible pour %s", path)
    with _lock:
        _ready.append((path, mtime, preview, pixels))


def _mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0
