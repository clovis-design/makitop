"""Résumé d'un fichier de projet pour la page d'accueil : durée, format et image de couverture."""

from dataclasses import dataclass
from pathlib import Path

from makitop.model.media import Media, MediaKind
from makitop.model.timeline import ImageClip, MediaClip
from makitop.storage import project_file


@dataclass(frozen=True)
class ProjectPreview:
    duration: float
    canvas_format: str
    # Média dont on tire la vignette, et l'instant de ce média à montrer (0 pour une image).
    cover: Media | None = None
    cover_time: float = 0.0


def read(path: Path) -> ProjectPreview | None:
    """Lit le projet ; None s'il est introuvable ou illisible."""
    try:
        project = project_file.load(path)
    except project_file.ProjectFileError:
        return None
    cover, cover_time = _cover(project)
    return ProjectPreview(
        duration=project.timeline.duration,
        canvas_format=project.canvas_format,
        cover=cover,
        cover_time=cover_time,
    )


def _cover(project) -> tuple[Media | None, float]:
    """Première image visible du montage ; à défaut, premier visuel importé."""
    visuals = [
        clip for clip in project.timeline.clips
        if isinstance(clip, ImageClip)
        or (isinstance(clip, MediaClip) and clip.media.kind is MediaKind.VIDEO)
    ]
    if visuals:
        first = min(visuals, key=lambda clip: (clip.timeline_start, clip.track))
        return first.media, first.source_start if isinstance(first, MediaClip) else 0.0
    media = next((m for m in project.media if m.kind in (MediaKind.VIDEO, MediaKind.IMAGE)), None)
    return media, 0.0
