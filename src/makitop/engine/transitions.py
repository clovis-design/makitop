"""Transitions RGBA prémultipliées pour le lecteur, l'export et les vignettes."""

from fractions import Fraction
from functools import cache

import av
import cv2
import numpy as np

_TIME_BASE = Fraction(1, 1_000_000)
_TRANSLATIONS = {
    f"{motion}{direction}": (motion, direction)
    for motion in ("slide", "cover", "reveal", "wipe")
    for direction in ("left", "right", "up", "down")
}
_FADES = {"fade", "fadeblack", "fadewhite"}


@cache
def is_available(kind):
    if kind in _FADES or kind in _TRANSLATIONS:
        return True
    if "xfade" not in av.filter.filters_available:
        return False
    try:
        av.filter.Graph().add("xfade", f"transition={kind}")
    except av.FFmpegError:
        return False
    return True


def _translation(a, b, motion, direction, p):
    # Accélération et décélération douces ; les coupes s'effectuent sur des
    # pixels entiers, sans flouter les détails ni créer de joint noir.
    p = p * p * (3 - 2 * p)
    result = np.empty_like(a)
    axis = 1 if direction in ("left", "right") else 0
    stride = -1 if direction in ("right", "down") else 1
    src, dst, out = [im.swapaxes(0, axis)[::stride] for im in (a, b, result)]
    length = len(out)
    n = round(length * p)
    remaining = length - n
    out[:remaining] = src[n:] if motion in ("slide", "reveal") else src[:remaining]
    out[remaining:] = dst[:n] if motion in ("slide", "cover") else dst[remaining:]
    return result


def _dip(a, b, kind, p):
    # Le noir/blanc ne doit pas masquer les pistes du dessous dans les marges
    # transparentes. Au milieu, interpoler aussi la couverture des deux clips.
    alpha = cv2.addWeighted(cv2.extractChannel(a, 3), .5, cv2.extractChannel(b, 3), .5, 0)
    level = alpha if kind == "fadewhite" else np.zeros_like(alpha)
    middle = cv2.merge((level, level, level, alpha))
    start, end, t = (a, middle, 2 * p) if p < .5 else (middle, b, 2 * p - 1)
    t = t * t * (3 - 2 * t)
    return cv2.addWeighted(start, 1 - t, end, t, 0)


def blend(outgoing, incoming, kind, progress, *, stream=None):
    """Mélange deux calques RGBA prémultipliés de même taille."""
    if progress <= 0:
        return outgoing
    if progress >= 1:
        return incoming
    if kind == "fade" or not is_available(kind):
        return cv2.addWeighted(outgoing, 1 - progress, incoming, progress, 0)
    if kind in _TRANSLATIONS:
        return _translation(outgoing, incoming, *_TRANSLATIONS[kind], progress)
    if kind in _FADES:
        return _dip(outgoing, incoming, kind, progress)
    return (stream or XFadeStream()).render(outgoing, incoming, kind, progress)


def _rgba_planes(frame):
    g, b, r, a = frame.planes
    return [np.ndarray((frame.height, frame.width), np.uint8, buffer=p, strides=(p.line_size, 1))
            for p in (r, g, b, a)]


class XFadeStream:
    """Un graphe par moteur de rendu ; un seek arrière repart de la phase demandée."""

    def __init__(self):
        self.key = None
        self.last = -1

    def _start(self, width, height, kind, tick):
        args = (f"video_size={width}x{height}:pix_fmt=gbrap:time_base=1/1000000:"
                "frame_rate=30/1:pixel_aspect=1/1")
        graph = av.filter.Graph()
        if hasattr(graph, "threads"):
            graph.threads = min(4, max(1, height // 120))
        left, right = graph.add("buffer", args), graph.add("buffer", args)
        effect = graph.add("xfade", f"transition={kind}:duration=1:offset={-tick / 1e6:.6f}")
        sink = graph.add("buffersink")
        left.link_to(effect, 0, 0)
        right.link_to(effect, 0, 1)
        effect.link_to(sink)
        graph.configure()
        self.graph, self.inputs, self.sink = graph, (left, right), sink
        self.key, self.start = (width, height, kind), tick

    def render(self, outgoing, incoming, kind, progress):
        height, width = outgoing.shape[:2]
        tick = round(progress * 1_000_000)
        if self.key != (width, height, kind) or tick <= self.last:
            self._start(width, height, kind, tick)
        self.last = tick
        for node, pixels in zip(self.inputs, (outgoing, incoming), strict=True):
            frame = av.VideoFrame(width, height, "gbrap")
            cv2.split(pixels, _rgba_planes(frame))
            frame.pts, frame.time_base = tick - self.start, _TIME_BASE
            node.push(frame)
        return cv2.merge(_rgba_planes(self.sink.pull()))
