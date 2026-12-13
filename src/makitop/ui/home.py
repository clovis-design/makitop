"""Page d'accueil : affichée au lancement à la place de l'éditeur.

Inspirée des écrans d'accueil des logiciels de montage (CapCut, Premiere, DaVinci Resolve) :
une barre latérale pour créer ou ouvrir un projet, et à droite les projets connus, du plus
récemment utilisé au plus ancien, en grille de vignettes ou en liste, avec une recherche.
"""

import logging
import os
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import Executor
from datetime import datetime
from pathlib import Path

import dearpygui.dearpygui as dpg
import numpy as np

from makitop.storage.recent import RecentProject
from makitop.ui import home_thumbnails
from makitop.ui.assets.style import COLORS, FONT_INTER, LOGO_TITLE
from makitop.ui.layout import TITLE_BAR_HEIGHT
from makitop.ui.panels import transport_icons
from makitop.ui.scale import px, pxf

log = logging.getLogger(__name__)

TAG = "home_window"
BODY_TAG = "home_body"
SIDEBAR_TAG = "home_sidebar"
MAIN_TAG = "home_main"
SCROLL_TAG = "home_projects_area"
LIST_TAG = "home_project_list"
TITLE_TAG = "home_title"
LOGO_TAG = "home_logo"
LOGO_TEXTURE = "home_logo_texture"
NEW_BUTTON = "home_new_project"
OPEN_BUTTON = "home_open_project"
EMPTY_NEW_BUTTON = "home_empty_new_project"
HEADING_TAG = "home_heading"
COUNT_TAG = "home_project_count"
SEARCH_TAG = "home_search"
GRID_BUTTON = "home_view_grid"
LIST_BUTTON = "home_view_list"
REMOVE_ITEM = "home_remove_project"  # suivi de « _<rang du projet affiché> »

GRID, LIST = "grid", "list"

# Dimensions en pixels réels, mises à l'échelle de l'écran (voir ui/scale.py).
SIDEBAR_WIDTH = px(240)
_SIDEBAR_PADDING = px(16)
_MAIN_PADDING = (px(28), px(22))
_SCROLLBAR = px(14)
CARD_W, CARD_H = px(224), px(126)  # vignette 16:9
_CARD_INFO_H = px(64)
_CARD_GAP = px(18)
_LIST_THUMB = (px(64), px(36))
_SEARCH_WIDTH = px(260)
_TOGGLE_ICON = px(16)

_MUTED = COLORS["label_muted"]
_LOGO_HEIGHT = px(44)
_LOGO_MAX_WIDTH = SIDEBAR_WIDTH - 2 * _SIDEBAR_PADDING
_TITLE_FONT_SIZE = 32
_HEADING_FONT_SIZE = 22
_HEADING_FONT = "home_heading_font"
_TITLE_FONT = "home_title_font"
_SMALL_FONT = "small_text_font"  # chargée par main_window.setup_fonts

_REGISTRY = "home_texture_registry"
_PLACEHOLDER = "home_placeholder_texture"
_HOME_THEME = "home_theme"
_SIDEBAR_THEME = "home_sidebar_theme"
_PRIMARY_THEME = "home_primary_button_theme"
_TOGGLE_THEME = "home_toggle_theme"
_TOGGLE_ACTIVE_THEME = "home_toggle_active_theme"
_CARD_THEME = "home_card_theme"
_OVERLAY_THEME = "home_card_overlay_theme"
_NAV_THEME = "home_nav_theme"
_POPUP_THEME = "home_popup_theme"

def _ignore(*_) -> None:
    pass


_projects: list[RecentProject] = []
_on_new: Callable[[], None] = _ignore
_on_select: Callable[[Path], None] = _ignore
_on_remove: Callable[[Path], None] | None = None
_executor: Executor | None = None
_view = GRID
_size = (1280, 720)
_layout_key = None
_popups: list[int | str] = []
_highlights: list[tuple[int, int]] = []  # (zone cliquable, cadre de survol) de chaque carte


# --- Construction ----------------------------------------------------------------------

def create(
    on_new: Callable[[], None],
    on_open: Callable[[], None],
    on_remove: Callable[[Path], None] | None = None,
    executor: Executor | None = None,
) -> None:
    """Crée la page (cachée). `set_projects` remplit la liste, ui/screens.py l'affiche.

    `on_remove` retire un projet de la liste (menu clic droit) ; `executor` calcule les
    vignettes en arrière-plan (sans lui, les cartes gardent leur visuel de remplacement).
    """
    global _on_new, _on_remove, _executor, _view, _projects, _layout_key, _popups
    _on_new, _on_remove, _executor = on_new, on_remove, executor
    _view, _projects, _layout_key, _popups = GRID, [], None, []
    home_thumbnails.reset()
    _load_textures()
    _load_fonts()
    _themes()
    # Le corps commence sous la barre de titre, posée par-dessus cette fenêtre.
    with (
        dpg.window(tag=TAG, show=False, no_title_bar=True, no_move=True, no_resize=True,
                   no_scrollbar=True, no_scroll_with_mouse=True),
        dpg.group(tag=BODY_TAG, horizontal=True, horizontal_spacing=0,
                  pos=(0, TITLE_BAR_HEIGHT)),
    ):
        with dpg.child_window(tag=SIDEBAR_TAG, width=SIDEBAR_WIDTH, height=px(600),
                              border=False, no_scrollbar=True, always_use_window_padding=True):
            _create_sidebar(on_new, on_open)
        with dpg.child_window(tag=MAIN_TAG, width=px(800), height=px(600), border=False,
                              no_scrollbar=True, always_use_window_padding=True):
            _create_header()
            with dpg.child_window(tag=SCROLL_TAG, width=-1, height=-1, border=False):
                dpg.add_group(tag=LIST_TAG)
    dpg.bind_item_theme(TAG, _HOME_THEME)
    dpg.bind_item_theme(SIDEBAR_TAG, _SIDEBAR_THEME)
    _update_toggles()
    set_projects([], lambda path: None)


def _create_sidebar(on_new, on_open) -> None:
    dpg.add_spacer(height=px(18))
    _add_logo()
    dpg.add_text("Logiciel de montage vidéo", color=_MUTED)
    dpg.add_spacer(height=px(22))
    dpg.add_button(tag=NEW_BUTTON, label="+   Nouveau projet", width=-1, height=px(42),
                   callback=lambda *_: on_new())
    dpg.bind_item_theme(NEW_BUTTON, _PRIMARY_THEME)
    dpg.add_spacer(height=px(2))
    dpg.add_button(tag=OPEN_BUTTON, label="Ouvrir un projet...", width=-1, height=px(38),
                   callback=lambda *_: on_open())
    dpg.add_spacer(height=px(18))
    dpg.add_separator()
    dpg.add_spacer(height=px(10))
    dpg.add_text("BIBLIOTHÈQUE", color=_MUTED)
    nav = dpg.add_selectable(label="   Projets récents", default_value=True, height=px(30),
                             callback=lambda sender, *_: dpg.set_value(sender, True))
    dpg.bind_item_theme(nav, _NAV_THEME)


def _create_header() -> None:
    with dpg.table(header_row=False, policy=dpg.mvTable_SizingStretchProp,
                   borders_innerV=False, borders_outerV=False, pad_outerX=False):
        dpg.add_table_column(width_stretch=True)
        dpg.add_table_column(width_fixed=True,
                             init_width_or_weight=(_SEARCH_WIDTH + 2 * (_TOGGLE_ICON + px(20))
                                                   + px(16)))
        with dpg.table_row():
            with dpg.group(horizontal=True):
                dpg.add_text("Projets récents", tag=HEADING_TAG)
                dpg.add_text("", tag=COUNT_TAG, color=_MUTED)
            with dpg.group(horizontal=True, horizontal_spacing=px(6)):
                dpg.add_input_text(tag=SEARCH_TAG, hint="Rechercher un projet",
                                   width=_SEARCH_WIDTH, callback=lambda *_: _render())
                dpg.add_image_button(transport_icons.texture_tag("home_grid"), tag=GRID_BUTTON,
                                     width=_TOGGLE_ICON, height=_TOGGLE_ICON,
                                     callback=lambda *_: set_view(GRID))
                with dpg.tooltip(GRID_BUTTON):
                    dpg.add_text("Affichage en grille")
                dpg.add_image_button(transport_icons.texture_tag("home_list"), tag=LIST_BUTTON,
                                     width=_TOGGLE_ICON, height=_TOGGLE_ICON,
                                     callback=lambda *_: set_view(LIST))
                with dpg.tooltip(LIST_BUTTON):
                    dpg.add_text("Affichage en liste")
    if dpg.does_item_exist(_HEADING_FONT):
        dpg.bind_item_font(HEADING_TAG, _HEADING_FONT)
    dpg.add_spacer(height=px(10))


# --- Liste des projets -----------------------------------------------------------------

def set_projects(projects: list[RecentProject], on_select: Callable[[Path], None]) -> None:
    """Remplace la liste ; `projects` est déjà trié du plus récent au plus ancien."""
    global _projects, _on_select
    _projects, _on_select = list(projects), on_select
    count = len(_projects)
    dpg.set_value(COUNT_TAG, f"  {count} projet{'s' if count > 1 else ''}" if count else "")
    _render()


def set_view(view: str) -> None:
    """Bascule entre la grille de vignettes et la liste détaillée."""
    global _view
    _view = view
    _update_toggles()
    _render()


def visible_projects() -> list[RecentProject]:
    """Projets affichés, après filtrage par la recherche."""
    query = (dpg.get_value(SEARCH_TAG) or "").strip().casefold()
    return [p for p in _projects if query in p.name.casefold()]


def _render() -> None:
    global _layout_key, _popups
    for popup in _popups:
        if dpg.does_item_exist(popup):
            dpg.delete_item(popup)
    _popups = []
    _highlights.clear()
    dpg.delete_item(LIST_TAG, children_only=True)
    shown = visible_projects()
    _layout_key = (_view, _columns(), not shown and _area())
    if not _projects:
        _empty("Aucun projet pour l'instant. Crée un nouveau projet ou ouvre un fichier .makitop.",
               with_button=True)
        return
    if not shown:
        _empty(f"Aucun projet ne correspond à « {dpg.get_value(SEARCH_TAG).strip()} ».")
        return
    for project in shown:
        home_thumbnails.request(project.path, _executor)
    if _view == GRID:
        _render_grid(shown)
    else:
        _render_list(shown)


def _empty(message: str, with_button: bool = False) -> None:
    width, height = _area()
    y = max(px(24), height // 2 - px(70))
    dpg.add_text(message, parent=LIST_TAG, color=_MUTED,
                 pos=(max(0, (width - _text_width(message)) // 2), y))
    if with_button:
        dpg.add_button(tag=EMPTY_NEW_BUTTON, label="+   Créer un projet", parent=LIST_TAG,
                       width=px(200), height=px(40),
                       pos=(max(0, (width - px(200)) // 2), y + px(40)),
                       callback=lambda *_: _on_new())
        dpg.bind_item_theme(EMPTY_NEW_BUTTON, _PRIMARY_THEME)


def _render_grid(shown: list[RecentProject]) -> None:
    columns = _columns()
    for start in range(0, len(shown), columns):
        with dpg.group(horizontal=True, horizontal_spacing=_CARD_GAP, parent=LIST_TAG):
            for rank, project in enumerate(shown[start:start + columns], start):
                _card(project, rank)
        dpg.add_spacer(height=_CARD_GAP - px(8), parent=LIST_TAG)


def _card(project: RecentProject, rank: int) -> None:
    thumbnail = home_thumbnails.get(project.path)
    with dpg.child_window(width=CARD_W, height=CARD_H + _CARD_INFO_H, border=False,
                          no_scrollbar=True, no_scroll_with_mouse=True) as card:
        # Zone cliquable sur toute la carte (texte rendu invisible). Elle est créée en
        # premier : dans ImGui, le premier élément d'une zone capte le survol, et le
        # drawlist posé ensuite par-dessus le lui volerait sinon.
        overlay = dpg.add_selectable(label=project.name, pos=(0, 0), width=CARD_W,
                                     height=CARD_H + _CARD_INFO_H,
                                     callback=lambda sender, *_, p=project.path: _open(sender, p))
        with dpg.drawlist(width=CARD_W, height=CARD_H, pos=(0, 0)):
            _draw_cover(project, thumbnail, CARD_W, CARD_H, badge=True)
            edge = pxf(1)
            highlight = dpg.draw_rectangle((edge, edge), (CARD_W - edge, CARD_H - edge),
                                           show=False,
                                           color=COLORS["accent_active"], thickness=pxf(2),
                                           fill=COLORS["card_hover"])
        with dpg.group(pos=(px(12), CARD_H + px(8))):
            dpg.add_text(_truncate(project.name, CARD_W - px(24)))
            date = dpg.add_text(format_last_used(project.last_used, datetime.now()),
                                color=_MUTED)
            if dpg.does_item_exist(_SMALL_FONT):
                dpg.bind_item_font(date, _SMALL_FONT)
    dpg.bind_item_theme(card, _CARD_THEME)
    dpg.bind_item_theme(overlay, _OVERLAY_THEME)
    _decorate(overlay, project, rank)
    _highlights.append((overlay, highlight))


def _render_list(shown: list[RecentProject]) -> None:
    thumb_w, thumb_h = _LIST_THUMB
    now = datetime.now()
    with dpg.table(parent=LIST_TAG, header_row=True, borders_innerH=True,
                   policy=dpg.mvTable_SizingStretchProp, pad_outerX=True):
        dpg.add_table_column(label="", width_fixed=True, init_width_or_weight=thumb_w)
        dpg.add_table_column(label="Nom", init_width_or_weight=3)
        dpg.add_table_column(label="Dossier", init_width_or_weight=5)
        dpg.add_table_column(label="Durée", width_fixed=True, init_width_or_weight=px(64))
        dpg.add_table_column(label="Format", width_fixed=True, init_width_or_weight=px(56))
        dpg.add_table_column(label="Dernière utilisation", init_width_or_weight=3)
        for rank, project in enumerate(shown):
            thumbnail = home_thumbnails.get(project.path)
            preview = thumbnail.preview if thumbnail else None
            with dpg.table_row():
                with dpg.drawlist(width=thumb_w, height=thumb_h):
                    _draw_cover(project, thumbnail, thumb_w, thumb_h, badge=False)
                row = dpg.add_selectable(
                    label=project.name, span_columns=True, height=thumb_h,
                    callback=lambda sender, *_, p=project.path: _open(sender, p))
                for value in (str(project.path.parent),
                              format_duration(preview.duration) if preview else "—",
                              preview.canvas_format if preview else "—",
                              format_last_used(project.last_used, now)):
                    _aligned_text(value)
            _decorate(row, project, rank)


def _aligned_text(value: str) -> None:
    """Texte de cellule aligné sur le nom, que SelectableTextAlign centre dans la ligne."""
    with dpg.group():
        # Sans cette marge, le texte est 4 px trop haut ; une marge vide suffit :
        # l'ItemSpacing.y (4 px) ajouté après elle fait le décalage.
        dpg.add_spacer(height=0)
        dpg.add_text(value, color=_MUTED)


def _decorate(item, project: RecentProject, rank: int) -> None:
    """Infobulle (chemin complet) et menu clic droit d'un projet."""
    with dpg.tooltip(item):
        dpg.add_text(str(project.path))
    with dpg.popup(item, mousebutton=dpg.mvMouseButton_Right) as popup:
        dpg.add_menu_item(label="Ouvrir", callback=lambda *_, p=project.path: _on_select(p))
        dpg.add_menu_item(label="Afficher dans le dossier",
                          callback=lambda *_, p=project.path: reveal(p))
        if _on_remove is not None:
            dpg.add_separator()
            dpg.add_menu_item(tag=f"{REMOVE_ITEM}_{rank}", label="Retirer de la liste",
                              callback=lambda *_, p=project.path: _on_remove(p))
    dpg.bind_item_theme(popup, _POPUP_THEME)
    _popups.append(popup)


def _open(sender, path: Path) -> None:
    dpg.set_value(sender, False)  # la carte ne reste pas « sélectionnée »
    _on_select(path)


def _draw_cover(project, thumbnail, width: int, height: int, badge: bool) -> None:
    """Vignette du projet ; en attendant (ou sans visuel), un fond avec son initiale."""
    texture = thumbnail.texture if thumbnail and thumbnail.texture else None
    dpg.draw_image(texture or _PLACEHOLDER, (0, 0), (width, height))
    if texture is None:
        size = height * 0.42
        letter = (project.name[:1] or "?").upper()
        dpg.draw_text((width / 2 - size * 0.3, height / 2 - size * 0.55), letter, size=size,
                      color=(205, 210, 230, 200))
    if not badge or thumbnail is None:
        return
    preview = thumbnail.preview
    label = (f"{format_duration(preview.duration)}  {preview.canvas_format}" if preview
             else "Projet illisible")
    text_size = px(13)
    label_w = len(label) * text_size * 0.46  # chasse moyenne d'Inter à cette taille
    fill = COLORS["badge_bg"] if preview else COLORS["danger"]
    dpg.draw_rectangle((width - label_w - pxf(18), height - pxf(26)),
                       (width - pxf(6), height - pxf(6)),
                       fill=fill, color=(0, 0, 0, 0), rounding=pxf(4))
    dpg.draw_text((width - label_w - pxf(12), height - pxf(23)), label, size=text_size,
                  color=COLORS["timecode"])


# --- Mise en page ----------------------------------------------------------------------

def resize(width: int, height: int, inset: int = 0) -> None:
    """Adapte la barre latérale, la zone des projets et le nombre de colonnes.

    `inset` : marge laissée vide tout autour (fenêtre agrandie, voir screens.resize)."""
    global _size
    _size = (width, height)
    dpg.configure_item(BODY_TAG, pos=(inset, TITLE_BAR_HEIGHT + inset))
    body_h = max(height - TITLE_BAR_HEIGHT, px(200))
    dpg.configure_item(SIDEBAR_TAG, height=body_h)
    dpg.configure_item(MAIN_TAG, width=max(width - SIDEBAR_WIDTH, px(320)), height=body_h)
    if _layout_key != (_view, _columns(), not visible_projects() and _area()):
        _render()


def _area() -> tuple[int, int]:
    """Taille utile de la zone des projets (sans marges ni barre de défilement)."""
    width, height = _size
    return (max(width - SIDEBAR_WIDTH - 2 * _MAIN_PADDING[0] - _SCROLLBAR, CARD_W),
            max(height - TITLE_BAR_HEIGHT - 2 * _MAIN_PADDING[1] - px(56), px(120)))


def _columns() -> int:
    return max(1, (_area()[0] + _CARD_GAP) // (CARD_W + _CARD_GAP))


def tick() -> None:
    """À appeler à chaque image : affiche les vignettes calculées en arrière-plan."""
    changed, stale = home_thumbnails.tick()
    if changed:
        _render()
    for texture in stale:  # plus rien ne les affiche depuis le rendu ci-dessus
        if dpg.does_item_exist(texture):
            dpg.delete_item(texture)
    for overlay, highlight in _highlights:
        hovered = dpg.is_item_hovered(overlay)
        if hovered != dpg.is_item_shown(highlight):
            dpg.configure_item(highlight, show=hovered)


# --- Utilitaires -----------------------------------------------------------------------

def format_last_used(when: datetime | None, now: datetime) -> str:
    if when is None:
        return "—"
    days = (now.date() - when.date()).days
    if days <= 0:
        return f"Aujourd'hui à {when:%H:%M}"
    if days == 1:
        return f"Hier à {when:%H:%M}"
    if days < 7:
        return f"Il y a {days} jours"
    return f"{when:%d/%m/%Y}"


def format_duration(seconds: float) -> str:
    total = int(round(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{secs:02}" if hours else f"{minutes:02}:{secs:02}"


def reveal(path: Path) -> None:
    """Ouvre le dossier du projet dans l'explorateur de fichiers, fichier sélectionné."""
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{path}"])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path.parent)])
    except OSError:
        log.warning("Impossible d'ouvrir le dossier de %s", path)


def _text_width(text: str) -> int:
    size = dpg.get_text_size(text) if dpg.is_dearpygui_running() else None
    return int(size[0]) if size else round(len(text) * pxf(7))


def _truncate(name: str, max_width: int) -> str:
    if _text_width(name) <= max_width:
        return name
    while name and _text_width(name + "...") > max_width:
        name = name[:-1]
    return name + "..."


def _update_toggles() -> None:
    for button, view in ((GRID_BUTTON, GRID), (LIST_BUTTON, LIST)):
        dpg.bind_item_theme(button, _TOGGLE_ACTIVE_THEME if _view == view else _TOGGLE_THEME)


def _add_logo() -> None:
    """Affiche logo+titre.png ; à défaut (fichier absent ou illisible), le texte « Makitop »."""
    image = dpg.load_image(str(LOGO_TITLE)) if LOGO_TITLE.exists() else None
    if image is None:
        dpg.add_text("Makitop", tag=TITLE_TAG)
        if dpg.does_item_exist(_TITLE_FONT):
            dpg.bind_item_font(TITLE_TAG, _TITLE_FONT)
        return
    width, height, _channels, data = image
    if not dpg.does_item_exist(LOGO_TEXTURE):
        dpg.add_static_texture(width=width, height=height, default_value=data,
                               tag=LOGO_TEXTURE, parent=_REGISTRY)
    # Hauteur fixe, largeur proportionnelle, sans dépasser la barre latérale.
    scale = min(_LOGO_HEIGHT / height, _LOGO_MAX_WIDTH / width)
    dpg.add_image(LOGO_TEXTURE, tag=LOGO_TAG,
                  width=round(width * scale), height=round(height * scale))


def _toggle_mask(name, x, y):
    if name == "home_grid":
        u, v = np.where(x < 0.5, x, x - 0.46), np.where(y < 0.5, y, y - 0.46)
        return (u >= 0.1) & (u <= 0.44) & (v >= 0.1) & (v <= 0.44)
    if name == "home_list":
        bars = (np.abs(y - 0.24) <= 0.07) | (np.abs(y - 0.5) <= 0.07) | (np.abs(y - 0.76) <= 0.07)
        return bars & (x >= 0.1) & (x <= 0.9)
    raise KeyError(name)


def _load_textures() -> None:
    if dpg.does_item_exist(_REGISTRY):
        return
    with dpg.texture_registry(tag=_REGISTRY):
        for name in ("home_grid", "home_list"):
            dpg.add_static_texture(
                width=_TOGGLE_ICON, height=_TOGGLE_ICON,
                default_value=transport_icons.icon_rgba(name, _TOGGLE_ICON, _toggle_mask),
                tag=transport_icons.texture_tag(name))
        # Visuel d'attente : dégradé vertical discret, aux couleurs de l'interface.
        w, h = home_thumbnails.WIDTH, home_thumbnails.HEIGHT
        top = np.array(COLORS["section_header"], dtype=np.float32) / 255
        bottom = np.array(COLORS["bg_main"], dtype=np.float32) / 255
        t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        pixels = np.broadcast_to(top * (1 - t) + bottom * t, (h, w, 4))
        dpg.add_static_texture(width=w, height=h, default_value=pixels.ravel(),
                               tag=_PLACEHOLDER)


def _load_fonts() -> None:
    if not os.path.exists(FONT_INTER) or dpg.does_item_exist(_HEADING_FONT):
        return
    with dpg.font_registry():
        dpg.add_font(FONT_INTER, px(_HEADING_FONT_SIZE), tag=_HEADING_FONT)
        dpg.add_font(FONT_INTER, px(_TITLE_FONT_SIZE), tag=_TITLE_FONT)


def _themes() -> None:
    if dpg.does_item_exist(_HOME_THEME):
        return
    clear = (0, 0, 0, 0)
    with dpg.theme(tag=_HOME_THEME), dpg.theme_component(dpg.mvAll):
        dpg.add_theme_color(dpg.mvThemeCol_WindowBg, COLORS["bg_panel"])
        dpg.add_theme_color(dpg.mvThemeCol_ChildBg, COLORS["bg_panel"])
        dpg.add_theme_color(dpg.mvThemeCol_Text, COLORS["text_main"])
        dpg.add_theme_color(dpg.mvThemeCol_FrameBg, COLORS["field_bg"])
        dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, COLORS["field_hover"])
        dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, COLORS["field_hover"])
        dpg.add_theme_color(dpg.mvThemeCol_Button, COLORS["section_header"])
        dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, COLORS["section_hover"])
        dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, COLORS["accent"])
        dpg.add_theme_color(dpg.mvThemeCol_Header, COLORS["section_header"])
        dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, COLORS["section_hover"])
        dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, COLORS["accent"])
        dpg.add_theme_color(dpg.mvThemeCol_TableHeaderBg, COLORS["bg_panel"])
        dpg.add_theme_color(dpg.mvThemeCol_TableBorderLight, COLORS["section_header"])
        dpg.add_theme_color(dpg.mvThemeCol_Separator, COLORS["section_header"])
        dpg.add_theme_color(dpg.mvThemeCol_ScrollbarBg, clear)
        dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrab, COLORS["section_header"])
        dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabHovered, COLORS["section_hover"])
        dpg.add_theme_color(dpg.mvThemeCol_PopupBg, COLORS["bg_main"])
        dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, *_MAIN_PADDING)
        dpg.add_theme_style(dpg.mvStyleVar_WindowBorderSize, 0)
        dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, px(6))
        dpg.add_theme_style(dpg.mvStyleVar_FramePadding, px(10), px(7))
        dpg.add_theme_style(dpg.mvStyleVar_ChildRounding, 0)
        dpg.add_theme_style(dpg.mvStyleVar_ScrollbarSize, px(10))
        dpg.add_theme_style(dpg.mvStyleVar_ScrollbarRounding, px(6))
        dpg.add_theme_style(dpg.mvStyleVar_CellPadding, px(8), px(6))
        dpg.add_theme_style(dpg.mvStyleVar_SelectableTextAlign, 0, 0.5)
    with dpg.theme(tag=_SIDEBAR_THEME), dpg.theme_component(dpg.mvAll):
        dpg.add_theme_color(dpg.mvThemeCol_ChildBg, COLORS["title_bar"])
        dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, _SIDEBAR_PADDING, 0)
        dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, px(8), px(8))
    with dpg.theme(tag=_PRIMARY_THEME), dpg.theme_component(dpg.mvButton):
        dpg.add_theme_color(dpg.mvThemeCol_Button, COLORS["accent"])
        dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, COLORS["accent_active"])
        dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, COLORS["accent"])
        dpg.add_theme_color(dpg.mvThemeCol_Text, (255, 255, 255, 255))
        dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, px(8))
    for tag, idle in ((_TOGGLE_THEME, clear), (_TOGGLE_ACTIVE_THEME, COLORS["section_header"])):
        with dpg.theme(tag=tag), dpg.theme_component(dpg.mvImageButton):
            dpg.add_theme_color(dpg.mvThemeCol_Button, idle)
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, COLORS["section_hover"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, COLORS["accent"])
            dpg.add_theme_style(dpg.mvStyleVar_FramePadding, px(9), px(8))
            dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, px(6))
    with dpg.theme(tag=_CARD_THEME), dpg.theme_component(dpg.mvAll):
        dpg.add_theme_color(dpg.mvThemeCol_ChildBg, COLORS["card_bg"])
        dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 0, 0)
        dpg.add_theme_style(dpg.mvStyleVar_ChildRounding, px(8))
        dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, px(8), px(3))
    with dpg.theme(tag=_OVERLAY_THEME), dpg.theme_component(dpg.mvSelectable):
        dpg.add_theme_color(dpg.mvThemeCol_Text, clear)
        dpg.add_theme_color(dpg.mvThemeCol_Header, clear)
        dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, COLORS["card_hover"])
        dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, COLORS["card_hover"])
    with dpg.theme(tag=_NAV_THEME), dpg.theme_component(dpg.mvSelectable):
        dpg.add_theme_color(dpg.mvThemeCol_Header, COLORS["section_header"])
        dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, COLORS["section_header"])
        dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, COLORS["section_header"])
        dpg.add_theme_style(dpg.mvStyleVar_SelectableTextAlign, 0, 0.5)
    with dpg.theme(tag=_POPUP_THEME), dpg.theme_component(dpg.mvAll):
        dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, px(8), px(8))
        dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, px(8), px(6))
        dpg.add_theme_style(dpg.mvStyleVar_PopupRounding, px(6))
        dpg.add_theme_style(dpg.mvStyleVar_PopupBorderSize, px(1))
        dpg.add_theme_color(dpg.mvThemeCol_Border, COLORS["section_header"])
