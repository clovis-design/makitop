"""Mise à l'échelle de l'interface selon le réglage d'affichage de Windows (125 %, 150 %...).

Le processus est déclaré « DPI aware » dès l'import de ce module (voir
win32_window.enable_dpi_awareness) : Windows n'étire plus l'image de la fenêtre, le texte
reste net. En échange, l'interface dessine elle-même à la bonne taille : toute dimension en
pixels (largeur, marge, coordonnée de dessin, taille de police...) passe par `px`.

MAKITOP_UI_SCALE force l'échelle (les tests la fixent à 1).
"""

import os

from makitop.ui import win32_window

win32_window.enable_dpi_awareness()


def _scale() -> float:
    forced = os.environ.get("MAKITOP_UI_SCALE")
    if forced:
        try:
            return max(0.5, float(forced))
        except ValueError:
            pass
    return win32_window.dpi_scale()


SCALE = _scale()


def px(value: float) -> int:
    """Dimension en pixels réels pour `value` pixels « à 100 % »."""
    return round(value * SCALE)


def pxf(value: float) -> float:
    """Comme `px`, sans arrondi (coordonnées de dessin, épaisseurs)."""
    return value * SCALE


def apply_base_style() -> None:
    """Agrandit les marges et espacements par défaut de Dear PyGui (thème global).

    Les thèmes posés sur un élément gardent la priorité sur celui-ci.
    """
    if SCALE == 1:
        return
    import dearpygui.dearpygui as dpg

    pairs = {
        dpg.mvStyleVar_WindowPadding: (8, 8),
        dpg.mvStyleVar_WindowMinSize: (32, 32),
        dpg.mvStyleVar_FramePadding: (4, 3),
        dpg.mvStyleVar_ItemSpacing: (8, 4),
        dpg.mvStyleVar_ItemInnerSpacing: (4, 4),
        dpg.mvStyleVar_CellPadding: (4, 2),
    }
    singles = {
        dpg.mvStyleVar_IndentSpacing: 21,
        dpg.mvStyleVar_ScrollbarSize: 14,
        dpg.mvStyleVar_ScrollbarRounding: 9,
        dpg.mvStyleVar_GrabMinSize: 12,
        dpg.mvStyleVar_TabRounding: 4,
    }
    with dpg.theme() as theme, dpg.theme_component(dpg.mvAll):
        for var, (x, y) in pairs.items():
            dpg.add_theme_style(var, px(x), px(y))
        for var, value in singles.items():
            dpg.add_theme_style(var, px(value))
    dpg.bind_theme(theme)
