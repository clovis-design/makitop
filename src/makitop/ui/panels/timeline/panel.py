"""Panneau timeline : règle, pistes et clips."""

import dearpygui.dearpygui as dpg

from makitop.media.thumbnails import THUMB_H, THUMB_W
from makitop.model.keyframes import PROPERTIES
from makitop.model.media import MediaKind
from makitop.model.timeline import BaseClip, ImageClip, MediaClip, TextClip
from makitop.model.transitions import CATALOG, MAX_DURATION, MIN_DURATION
from makitop.ui.assets.style import COLORS
from makitop.ui.panels.timeline import icons
from makitop.ui.scale import SCALE, px, pxf

TAG = "timeline_panel"
CURSOR = "timeline_cursor"
CLIPS = "timeline_clips"
IN = "timeline_source_in"
OUT = "timeline_source_out"
SELECTION = "timeline_selection"

# ── Tags ──────────────────────────────────────────────────────────────────────
_TOOLBAR_TAG = "timeline_toolbar"
_TOOLBAR_THEME = "timeline_toolbar_theme"
_TOGGLE_ON_THEME = "timeline_toggle_on_theme"
_KEYFRAMES_BUTTON = "timeline_show_keyframes"
_MAIN_GROUP_TAG = "timeline_main_group"
_HEADERS_TAG = "timeline_headers"
_SCROLL_TAG = "timeline_scroll"
_DRAWLIST_TAG = "timeline_drawlist"
_HANDLER_TAG = "timeline_resize_handler"
_STATIC_LAYER = "timeline_static_layer"
_GHOST_LAYER = "timeline_ghost_layer"
_PLAYHEAD_LAYER = "timeline_playhead_layer"
_CURSOR_LAYER = "timeline_cursor_layer"
_RULER_TAG = "timeline_ruler_panel"
_RULER_DRAWLIST_TAG = "timeline_ruler_drawlist"
_RULER_STATIC_LAYER = "timeline_ruler_static_layer"
_RULER_CURSOR_LAYER = "timeline_ruler_cursor_layer"
_LEFT_COL_TAG = "timeline_left_col"
_RIGHT_COL_TAG = "timeline_right_col"

# ── Dimensions ────────────────────────────────────────────────────────────────
_HEADER_W = px(130) # largeur colonne labels (gauche, fixe)
_RULER_H = px(24)   # hauteur de la règle temporelle
_TRACK_H = px(60)   # hauteur d'une piste
_MIN_CONTENT_W = px(800)

# ── Zoom ──────────────────────────────────────────────────────────────────────
_ZOOM_LEVELS = [1, 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 32, 40, 50, 63, 80, 100,
                125, 155, 195, 245, 275, 310, 350, 390]
_DEFAULT_ZOOM_IDX = 17  # 100 px/s par défaut
# Les niveaux (enregistrés dans le projet) sont des px/s « à 100 % » ; _px_per_sec est leur
# valeur à l'écran, mise à l'échelle.
_zoom_idx: int = _DEFAULT_ZOOM_IDX
_px_per_sec: float = _ZOOM_LEVELS[_DEFAULT_ZOOM_IDX] * SCALE

# ── Snap magnétique ───────────────────────────────────────────────────────────
_SNAP_THRESHOLD_PX = px(10)

# ── Couleurs ──────────────────────────────────────────────────────────────────
_COLOR_RULER_BG = (28, 28, 32, 255)
_COLOR_TICK = (120, 120, 130, 255)
_COLOR_TICK_LABEL = (170, 170, 180, 255)
_COLOR_CLIP_FILL = (50, 110, 170, 210)
_COLOR_CLIP_BORDER = (90, 150, 210, 255)
_COLOR_MISSING_FILL = (120, 30, 30, 210)
_COLOR_MISSING_BORDER = (200, 60, 60, 255)
_COLOR_MISSING_TEXT = (255, 100, 100, 255)
_COLOR_TEXT_FILL = (170, 90, 20, 235)
_COLOR_TEXT_BORDER = (225, 145, 55, 255)
_COLOR_CLIP_SELECTED = (255, 200, 60, 255)
_COLOR_CLIP_TEXT = (220, 225, 235, 255)
_COLOR_FX_BADGE = (140, 90, 220, 230)
_COLOR_KEY_BADGE = (30, 110, 145, 245)
_COLOR_PLAYHEAD = (210, 60, 60, 255)
_COLOR_CURSOR = (255, 255, 255, 55)
_COLOR_AUDIO_FILL = (35, 140, 100, 210)
_COLOR_AUDIO_BORDER = (65, 185, 140, 255)
_COLOR_TRANSITION = (160, 100, 220)
_COLOR_TRANSITION_HOVER = (195, 150, 250)
_COLOR_TRANSITION_DRAG = (135, 75, 195)
_COLOR_GAP_HOVER = (255, 100, 80, 55)

# ── État ──────────────────────────────────────────────────────────────────────
# _tracks[0] = piste en haut (priorité la plus haute dans le lecteur)
_tracks: list[list[BaseClip]] = []
_playhead_sec: float = 0.0
_on_seek = None            # Callable[[float], None]
_on_delete = None          # Callable[[MediaClip], None]
_on_split = None           # Callable[[], None]
_on_duplicate = None       # Callable[[], None]
_on_copy = None            # Callable[[], None]
_on_cut = None             # Callable[[], None]
_on_paste = None           # Callable[[], None]
_on_drag_start = None      # Callable[[], None]
_on_clip_moved = None      # Callable[[MediaClip], None]  — drag d'un clip
_on_track_reordered = None # Callable[[], None]           — réordonnancement ▲/▼
_on_select = None          # Callable[[MediaClip], None]
_on_zoom = None            # Callable[[int], None]        — nouveau zoom en px/s
_dragging: bool = False
_drag_clip: BaseClip | None = None
_drag_offset_px: float = 0.0
_drag_source_row: int | None = None
_drag_start_time: float | None = None
_drag_started: bool = False    # True dès que le seuil de déplacement est franchi
_incompatible_drop_target: int | None = None
_selected_clip: BaseClip | None = None
_pending_fit_zoom: bool = False
_show_keyframes = False
_selected_keyframe = None
_transition_spans = ()
_transition_index = 0
_transition_action = None
_on_close_gap = None
_gap_icon_bbox: tuple | None = None   # (x1, y1, x2, y2) coords contenu
_gap_pending: tuple | None = None     # (gap_start, gap_end, clips_after) du gap survolé
_ruler_dragging: bool = False
_transition_inspect_mode: bool = False
_transition_drag = None
_transition_pointer = None
_focus_junction = None
_drag_keyframe = None  # (propriété, temps initial, temps provisoire)
_on_key_select = None
_on_key_move = None
_on_key_add = None
_KEY_ROW_H = px(22)
_RESIZE_HIT_PX = px(8) # zone de détection du bord d'un clip (pixels)
_MIN_CLIP_SEC = 0.1    # durée minimale d'un clip après resize
_resize_clip: BaseClip | None = None
_resize_edge: str | None = None      # "left" | "right"
_resize_started: bool = False
_resize_orig_start: float | None = None     # timeline_start original
_resize_orig_data = None                    # source_end (Media) ou display_duration (Image/Text)
_resize_orig_edge_time: float | None = None # position temporelle du bord avant le resize
_on_resize_start = None  # Callable[[], None] — push undo une fois
_KEY_COLOR = (105, 210, 245, 255)
_get_dragging_media = None   # Callable[[], Media | None]
_on_media_drop = None        # Callable[[Media, float, int], None]
_get_dragging_text = None    # Callable[[], str | None]
_on_text_drop = None         # Callable[[str, float], None]


def create() -> None:
    global _zoom_idx, _px_per_sec, _tracks, _playhead_sec
    global _dragging, _drag_clip, _drag_offset_px, _drag_source_row, _drag_start_time, _selected_clip
    global _drag_started
    global _on_delete, _on_clip_moved, _on_track_reordered, _on_select, _on_zoom, _pending_fit_zoom
    global _show_keyframes, _selected_keyframe, _drag_keyframe, _transition_spans
    global _on_key_select, _on_key_move, _transition_drag
    _transition_drag = None
    _show_keyframes = False
    _selected_keyframe = _drag_keyframe = None
    _transition_spans = ()
    _on_key_select = _on_key_move = None
    _zoom_idx = _DEFAULT_ZOOM_IDX
    _px_per_sec = _ZOOM_LEVELS[_DEFAULT_ZOOM_IDX] * SCALE
    _tracks = []
    _playhead_sec = 0.0
    _dragging = False
    _drag_clip = None
    _drag_offset_px = 0.0
    _drag_source_row = None
    _drag_start_time = None
    _drag_started = False
    _resize_clip = None
    _resize_edge = None
    _resize_started = False
    _resize_orig_start = None
    _resize_orig_data = None
    _resize_orig_edge_time = None
    _selected_clip = None
    _on_delete = None
    _on_clip_moved = None
    _on_track_reordered = None
    _on_select = None
    _on_zoom = None
    _pending_fit_zoom = False

    icons.load_textures()
    _toolbar_theme()
    with dpg.item_handler_registry(tag=_HANDLER_TAG):
        dpg.add_item_resize_handler(callback=_on_resize)

    with dpg.child_window(tag=TAG, border=True):
        # ── Barre d'outils ────────────────────────────────────────────────────
        with dpg.group(horizontal=True, tag=_TOOLBAR_TAG):
            # ── Bloc 1 : Zoom ──────────────────────────────────────────────────
            _icon_button("zoom_out", "timeline_zoom_out", "Zoom arrière  [Ctrl+-]", _zoom_out)
            _icon_button("zoom_in", "timeline_zoom_in", "Zoom avant  [Ctrl++]", _zoom_in)
            dpg.add_spacer(width=px(8))
            # ── Bloc 2 : Presse-papier & sélection ────────────────────────────
            _icon_button("copy", "timeline_copy_clip",
                         "Copier le clip sélectionné  [Ctrl+C]", _copy_selected, enabled=False)
            _icon_button("paste", "timeline_paste_clip",
                         "Coller le clip copié au playhead  [Ctrl+V]", _paste_clip)
            _icon_button("cut", "timeline_cut_clip",
                         "Couper le clip sélectionné  [Ctrl+X]", _cut_selected, enabled=False)
            _icon_button("duplicate", "timeline_duplicate_clip",
                         "Dupliquer le clip sélectionné  [Ctrl+D]", _duplicate_selected,
                         enabled=False)
            _icon_button("delete", "timeline_delete_clip",
                         "Supprimer le clip sélectionné  [Suppr]", delete_selected,
                         enabled=False)
            dpg.add_spacer(width=px(8))
            # ── Bloc 3 : Outils timeline ───────────────────────────────────────
            _icon_button("split", "timeline_split_clip",
                         "Découper le clip à la position de lecture  [Ctrl+B]",
                         _split_at_playhead)
            dpg.add_spacer(width=px(8))
            _icon_button("undo", "timeline_undo",
                         "Annuler la dernière action  [Ctrl+Z]", _do_undo, enabled=False)
            _icon_button("redo", "timeline_redo", "Rétablir  [Ctrl+Y]", _do_redo,
                         enabled=False)
            dpg.add_spacer(width=px(8))
            # Interrupteur : fond accentué tant que les images clés sont affichées.
            _icon_button("keyframes", _KEYFRAMES_BUTTON,
                         "Afficher/masquer les images clés  [Ctrl+K]", toggle_keyframes)

        with dpg.group(horizontal=True, tag="timeline_transition_controls", show=False):
            dpg.add_button(label="Propriétés", callback=lambda: _focus_junction())
            dpg.add_combo([], width=150, tag="clip_transition_name",
                          callback=lambda s, v, labels: _transition_action(
                              "select_transition", labels.index(v)))
            dpg.add_button(label="Monter", tag="clip_transition_up",
                           callback=lambda: _transition_action("move_transition", -1))
            dpg.add_button(label="Descendre", tag="clip_transition_down",
                           callback=lambda: _transition_action("move_transition", 1))
            dpg.add_button(label="Retirer", tag="clip_transition_remove",
                           callback=lambda: _transition_action("remove_transition"))
            dpg.add_text("", tag="clip_transition_info")

        # ── Zone principale : labels (fixe) + timeline (scrollable) ───────────
        with dpg.group(horizontal=True, tag=_MAIN_GROUP_TAG):
            # Colonne gauche : spacer règle (fixe) + entêtes de pistes (scroll vertical)
            with dpg.group(tag=_LEFT_COL_TAG):
                with dpg.child_window(width=_HEADER_W, height=_RULER_H,
                                      border=False, no_scrollbar=True, no_scroll_with_mouse=True):
                    pass
                with dpg.child_window(
                    tag=_HEADERS_TAG,
                    width=_HEADER_W,
                    height=-1,
                    border=False,
                    no_scrollbar=True,
                    no_scroll_with_mouse=True,
                ):
                    pass

            # Colonne droite : règle (fixe) + clips (scroll horizontal + vertical)
            with dpg.group(tag=_RIGHT_COL_TAG):
                with dpg.child_window(tag=_RULER_TAG, width=-1, height=_RULER_H,
                                      border=False, no_scrollbar=True, no_scroll_with_mouse=True):
                    dpg.add_drawlist(tag=_RULER_DRAWLIST_TAG,
                                     width=_MIN_CONTENT_W, height=_RULER_H)
                    dpg.add_draw_layer(tag=_RULER_STATIC_LAYER, parent=_RULER_DRAWLIST_TAG)
                    dpg.add_draw_layer(tag=_RULER_CURSOR_LAYER, parent=_RULER_DRAWLIST_TAG)
                with dpg.child_window(
                    tag=_SCROLL_TAG,
                    width=-1,
                    height=-1,
                    horizontal_scrollbar=True,
                    border=False,
                ):
                    dpg.add_drawlist(
                        tag=_DRAWLIST_TAG,
                        width=_MIN_CONTENT_W,
                        height=_content_height(),
                    )
                    dpg.add_draw_layer(tag=_STATIC_LAYER, parent=_DRAWLIST_TAG)
                    dpg.add_draw_layer(tag=_GHOST_LAYER, parent=_DRAWLIST_TAG)
                    dpg.add_draw_layer(tag=_PLAYHEAD_LAYER, parent=_DRAWLIST_TAG)
                    dpg.add_draw_layer(tag=_CURSOR_LAYER, parent=_DRAWLIST_TAG)

    with dpg.theme() as headers_theme, dpg.theme_component(dpg.mvAll):
        dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, px(8), 0)
    dpg.bind_item_theme(_HEADERS_TAG, headers_theme)
    dpg.bind_item_theme(_TOOLBAR_TAG, _TOOLBAR_THEME)
    with dpg.theme() as col_theme, dpg.theme_component(dpg.mvAll):
        dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 0, 0)
    dpg.bind_item_theme(_LEFT_COL_TAG, col_theme)
    dpg.bind_item_theme(_RIGHT_COL_TAG, col_theme)
    dpg.bind_item_handler_registry(TAG, _HANDLER_TAG)


def _icon_button(name, tag, tooltip, callback, enabled=True) -> None:
    dpg.add_image_button(icons.texture_tag(name), tag=tag, callback=callback, enabled=enabled,
                         width=icons.ICON_SIZE, height=icons.ICON_SIZE)
    with dpg.tooltip(tag):
        dpg.add_text(tooltip)


def _toolbar_theme() -> None:
    """Boutons-icônes transparents (comme la barre de lecture), estompés si désactivés."""
    if dpg.does_alias_exist(_TOOLBAR_THEME):
        return
    with dpg.theme(tag=_TOOLBAR_THEME):
        with dpg.theme_component(dpg.mvImageButton):
            dpg.add_theme_color(dpg.mvThemeCol_Button, (0, 0, 0, 0))
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, COLORS["section_hover"])
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, COLORS["accent"])
            dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, px(4))
            dpg.add_theme_style(dpg.mvStyleVar_FramePadding, px(4), px(3))
        with dpg.theme_component(dpg.mvImageButton, enabled_state=False):
            for color in (dpg.mvThemeCol_Button, dpg.mvThemeCol_ButtonHovered,
                          dpg.mvThemeCol_ButtonActive):
                dpg.add_theme_color(color, (0, 0, 0, 0))
            dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, px(4))
            dpg.add_theme_style(dpg.mvStyleVar_FramePadding, px(4), px(3))
            dpg.add_theme_style(dpg.mvStyleVar_DisabledAlpha, 0.35)
    with dpg.theme(tag=_TOGGLE_ON_THEME), dpg.theme_component(dpg.mvImageButton):
        dpg.add_theme_color(dpg.mvThemeCol_Button, COLORS["accent"])
        dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, COLORS["accent_active"])
        dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, COLORS["accent_active"])
        dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, px(4))
        dpg.add_theme_style(dpg.mvStyleVar_FramePadding, px(4), px(3))
    with dpg.theme(tag="timeline_header_btn_theme"), dpg.theme_component(dpg.mvButton):
        dpg.add_theme_color(dpg.mvThemeCol_Button, (0, 0, 0, 0))
        dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, COLORS["section_hover"])
        dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, COLORS["accent"])
        dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, px(4))
        dpg.add_theme_style(dpg.mvStyleVar_FramePadding, px(2), px(2))


def add_clip(clip: BaseClip) -> None:
    """Ajoute un clip dans la piste correspondante (créée si inexistante)."""
    _insert_clip(clip)
    _redraw()


def _insert_clip(clip: BaseClip) -> None:
    order = clip.track
    for row in _tracks:
        if row[0].track == order:
            row.append(clip)
            row.sort(key=lambda c: c.timeline_start)
            return
    for i, row in enumerate(_tracks):
        if row[0].track < order:
            _tracks.insert(i, [clip])
            return
    _tracks.append([clip])


def set_clips(clips, selected_id, selected_keyframe, spans=(),
              transition_inspect_mode=False) -> None:
    global _transition_inspect_mode
    _transition_inspect_mode = transition_inspect_mode
    _tracks.clear()
    for clip in clips:
        _insert_clip(clip)
    set_selected(selected_id, selected_keyframe, spans)


def bind_transition_actions(fn, focus):
    global _transition_action, _focus_junction
    _transition_action, _focus_junction = fn, focus


def transition_pointer():
    return _transition_pointer


def set_transition_controls(stack, index):
    global _transition_index
    _transition_index = min(index, len(stack) - 1) if stack else 0
    if not stack:
        return
    labels = [f"{i}. {CATALOG[t.kind]}" for i, t in enumerate(stack, 1)]
    dpg.configure_item("clip_transition_name", items=labels, user_data=labels)
    dpg.set_value("clip_transition_name", labels[_transition_index])
    dpg.configure_item("clip_transition_up", enabled=_transition_index > 0)
    dpg.configure_item("clip_transition_down", enabled=_transition_index < len(stack) - 1)
    dpg.set_value("clip_transition_info", "Jonction inactive")


def clear() -> None:
    _tracks.clear()
    _redraw()


def fit_zoom() -> None:
    global _pending_fit_zoom
    _pending_fit_zoom = True


def _apply_fit_zoom() -> None:
    global _zoom_idx, _px_per_sec, _pending_fit_zoom
    all_clips = _all_clips()
    if not all_clips:
        return  # Pas encore de clips — retenter au prochain tick
    total_duration = max(c.timeline_end for c in all_clips)
    if total_duration <= 0:
        return
    available_w = 0
    if dpg.does_item_exist(_SCROLL_TAG):
        available_w = dpg.get_item_rect_size(_SCROLL_TAG)[0]
    if available_w <= px(32) and dpg.does_item_exist(TAG):
        available_w = max(0, dpg.get_item_rect_size(TAG)[0] - _HEADER_W - px(20))
    if available_w <= px(32):
        return  # UI pas encore rendue — on retente au prochain frame
    _pending_fit_zoom = False
    ideal = available_w / total_duration
    best = max((i for i, v in enumerate(_ZOOM_LEVELS) if v * SCALE <= ideal), default=0)
    _zoom_idx = best
    _px_per_sec = _ZOOM_LEVELS[_zoom_idx] * SCALE
    _redraw()


def get_clip_ids() -> list[str]:
    """Retourne tous les IDs de clips, piste par piste (haut → bas), chronologiques."""
    return [c.id for row in _tracks for c in row]


def get_track_rows() -> list[list[str]]:
    """Retourne les IDs de clips groupés par piste (haut → bas)."""
    return [[c.id for c in row] for row in _tracks]


def bind_seek(fn) -> None:
    global _on_seek
    _on_seek = fn


def bind_delete(fn) -> None:
    global _on_delete
    _on_delete = fn


def bind_split(fn) -> None:
    global _on_split
    _on_split = fn


def _split_at_playhead() -> None:
    if _on_split is not None:
        _on_split()


def bind_duplicate(fn) -> None:
    global _on_duplicate
    _on_duplicate = fn


def _duplicate_selected() -> None:
    if _on_duplicate is not None:
        _on_duplicate()


def bind_clip_drag_start(fn) -> None:
    global _on_drag_start
    _on_drag_start = fn


def bind_clip_resize_start(fn) -> None:
    global _on_resize_start
    _on_resize_start = fn


_on_undo = None            # Callable[[], None]
_on_redo = None            # Callable[[], None]


def bind_undo(fn) -> None:
    global _on_undo
    _on_undo = fn


def bind_redo(fn) -> None:
    global _on_redo
    _on_redo = fn


def _do_undo() -> None:
    if _on_undo is not None:
        _on_undo()


def _do_redo() -> None:
    if _on_redo is not None:
        _on_redo()


def update_undo_redo_buttons(can_undo: bool, can_redo: bool) -> None:
    if dpg.does_item_exist("timeline_undo"):
        dpg.configure_item("timeline_undo", enabled=can_undo)
    if dpg.does_item_exist("timeline_redo"):
        dpg.configure_item("timeline_redo", enabled=can_redo)


def bind_copy(fn) -> None:
    global _on_copy
    _on_copy = fn


def bind_cut(fn) -> None:
    global _on_cut
    _on_cut = fn


def bind_paste(fn) -> None:
    global _on_paste
    _on_paste = fn


def _copy_selected() -> None:
    if _on_copy is not None:
        _on_copy()


def _cut_selected() -> None:
    if _on_cut is not None:
        _on_cut()


def _paste_clip() -> None:
    if _on_paste is not None:
        _on_paste()


def bind_clip_moved(fn) -> None:
    global _on_clip_moved
    _on_clip_moved = fn


def bind_track_reordered(fn) -> None:
    global _on_track_reordered
    _on_track_reordered = fn


def bind_select(fn) -> None:
    global _on_select
    _on_select = fn


def bind_zoom(fn) -> None:
    global _on_zoom
    _on_zoom = fn


def bind_get_dragging_media(fn) -> None:
    global _get_dragging_media
    _get_dragging_media = fn


def bind_media_drop(fn) -> None:
    global _on_media_drop
    _on_media_drop = fn


def bind_get_dragging_text(fn) -> None:
    global _get_dragging_text
    _get_dragging_text = fn


def bind_text_drop(fn) -> None:
    global _on_text_drop
    _on_text_drop = fn


def bind_close_gap(fn) -> None:
    global _on_close_gap
    _on_close_gap = fn


def bind_keyframes(on_select, on_move, on_add=None):
    global _on_key_select, _on_key_move, _on_key_add
    _on_key_select, _on_key_move, _on_key_add = on_select, on_move, on_add


def _toggle_keyframes(sender, value):
    global _show_keyframes
    _show_keyframes = bool(value)
    if dpg.does_item_exist(_KEYFRAMES_BUTTON):
        dpg.bind_item_theme(_KEYFRAMES_BUTTON, _TOGGLE_ON_THEME if _show_keyframes else 0)
    _redraw()
    _redraw()


def set_zoom(pixels_per_second: int) -> None:
    """Applique un zoom enregistré (niveau le plus proche), sans notifier l'éditeur."""
    global _zoom_idx, _px_per_sec
    _zoom_idx = min(range(len(_ZOOM_LEVELS)),
                    key=lambda i: abs(_ZOOM_LEVELS[i] - pixels_per_second))
    _px_per_sec = _ZOOM_LEVELS[_zoom_idx] * SCALE
    _redraw()


def set_selected(clip_id: str | None, keyframe=None, spans=()) -> None:
    global _selected_clip, _selected_keyframe, _transition_spans
    _selected_clip = next((c for c in _all_clips() if c.id == clip_id), None) if clip_id else None
    _selected_keyframe = keyframe
    _transition_spans = spans
    for tag in ("timeline_delete_clip", "timeline_duplicate_clip",
                "timeline_copy_clip", "timeline_cut_clip"):
        if dpg.does_item_exist(tag):
            dpg.configure_item(tag, enabled=_selected_clip is not None)
    _redraw()


def delete_selected() -> None:
    if _selected_clip is not None and _on_delete is not None:
        _on_delete(_selected_clip)


def set_playhead(seconds: float) -> None:
    global _playhead_sec
    _playhead_sec = seconds
    _redraw_playhead()


# ── Tick (appelé chaque frame) ────────────────────────────────────────────────

def tick() -> None:
    global _dragging, _drag_clip, _drag_offset_px, _drag_source_row, _drag_start_time, _selected_clip
    global _drag_keyframe, _incompatible_drop_target, _drag_started
    global _resize_clip, _resize_edge, _resize_started, _resize_orig_start, _resize_orig_data, _resize_orig_edge_time
    global _transition_drag, _transition_pointer
    global _gap_icon_bbox, _gap_pending
    global _ruler_dragging
    _transition_pointer = None
    if _pending_fit_zoom:
        _apply_fit_zoom()
    if dpg.does_item_exist(_GHOST_LAYER):
        dpg.delete_item(_GHOST_LAYER, children_only=True)

    # Étendre le drawlist pendant un drag externe pour autoriser le drop en bas
    ext_active = (
        (_get_dragging_media is not None and _get_dragging_media() is not None)
        or (_get_dragging_text is not None and _get_dragging_text() is not None)
    )
    if dpg.does_item_exist(_DRAWLIST_TAG):
        target_h = _content_height() + (_TRACK_H if ext_active else 0)
        if dpg.get_item_rect_size(_DRAWLIST_TAG)[1] != target_h:
            dpg.configure_item(_DRAWLIST_TAG, height=target_h)

    btn_down = dpg.is_mouse_button_down(dpg.mvMouseButton_Left)
    if not dpg.does_item_exist(_DRAWLIST_TAG) or not dpg.does_item_exist(_CURSOR_LAYER):
        return
    scroll_y = dpg.get_y_scroll(_SCROLL_TAG)
    if dpg.get_y_scroll(_HEADERS_TAG) != scroll_y:
        dpg.set_y_scroll(_HEADERS_TAG, scroll_y)
    scroll_x = dpg.get_x_scroll(_SCROLL_TAG)
    if dpg.does_item_exist(_RULER_TAG) and dpg.get_x_scroll(_RULER_TAG) != scroll_x:
        dpg.set_x_scroll(_RULER_TAG, scroll_x)

    hovered = dpg.is_item_hovered(_DRAWLIST_TAG)
    if _transition_drag is not None:
        span, side, origin, before, after = _transition_drag
        mx, _ = dpg.get_mouse_pos(local=False)
        delta = (mx - origin) / _px_per_sec
        if side == "left":
            before = _side_length(before - delta, after, span.outgoing.duration)
        elif side == "right":
            after = _side_length(after + delta, before, span.incoming.duration)
        if not btn_down:
            _transition_drag = None
            range_tag = f"timeline_transition_{span.incoming.id}_range_{side}"
            if side and dpg.does_item_exist(range_tag):
                dpg.show_item(range_tag)
            if (side and abs(mx - origin) >= 1 and _transition_action
                    and _selected_clip is span.incoming and span in _transition_spans):
                _transition_action("set_transition_sides", before, after)
        elif side and _selected_clip is span.incoming:
            _transition_pointer = ("resize", 0)
            range_tag = f"timeline_transition_{span.incoming.id}_range_{side}"
            if dpg.does_item_exist(range_tag):
                dpg.hide_item(range_tag)
            for piece_side, x, _vh, y, (_, inside) in _transition_pieces(span, before, after):
                if piece_side == side:
                    _draw_transition_range(x, y, inside, _COLOR_TRANSITION_DRAG,
                                           _GHOST_LAYER, tag="timeline_transition_drag")
            dpg.set_value("clip_transition_info", _duration_label(before, after))
        return
    active = (_dragging or _drag_clip is not None or _drag_keyframe is not None
              or _resize_clip is not None)

    # Relâchement du bouton
    if not btn_down:
        if _drag_keyframe is not None:
            property, old_time, new_time = _drag_keyframe
            _drag_keyframe = None
            if new_time != old_time and _on_key_move:
                _on_key_move(property, old_time, new_time)
            _redraw_static_only()
        if _drag_clip is not None:
            if _incompatible_drop_target is not None:
                current_row = next((i for i, row in enumerate(_tracks) if _drag_clip in row), None)
                if current_row is not None:
                    _tracks[current_row].remove(_drag_clip)
                    insert_at = _incompatible_drop_target
                    if not _tracks[current_row]:
                        _tracks.pop(current_row)
                        if insert_at > current_row:
                            insert_at -= 1
                    insert_at = max(0, min(len(_tracks), insert_at))
                    _tracks.insert(insert_at, [_drag_clip])
                _incompatible_drop_target = None
            dest_row_idx = next((i for i, row in enumerate(_tracks) if _drag_clip in row), None)
            reorder_needed = dest_row_idx != _drag_source_row
            # Si la row de destination a plusieurs clips ET que le clip a bougé, un merge
            # a eu lieu (les indices ont pu se décaler après un pop() pendant le drag).
            clip_moved = _drag_clip.timeline_start != _drag_start_time
            if not reorder_needed and clip_moved and dest_row_idx is not None and len(_tracks[dest_row_idx]) > 1:
                reorder_needed = True
            if dest_row_idx is not None:
                row = _tracks[dest_row_idx]
                row.sort(key=lambda c: c.timeline_start)
                if _has_overlap(_drag_clip, row):
                    row.remove(_drag_clip)
                    # Un clip descendu sur une piste occupée passe derrière cette piste.
                    insert_at = dest_row_idx + int(_drag_clip.track > row[0].track)
                    _tracks.insert(insert_at, [_drag_clip])
                    reorder_needed = True
            if reorder_needed:
                if _on_track_reordered is not None:
                    _on_track_reordered()
                _redraw()
            elif _drag_clip.timeline_start != _drag_start_time:
                if _on_clip_moved is not None:
                    _on_clip_moved(_drag_clip)
            _drag_clip = None
            _drag_start_time = None
            _drag_source_row = None
            _drag_started = False
        if _resize_clip is not None:
            if _resize_started and _on_clip_moved is not None:
                _on_clip_moved(_resize_clip)
            elif _resize_started:
                _redraw_static_only()
            _resize_clip = None
            _resize_edge = None
            _resize_started = False
            _resize_orig_start = None
            _resize_orig_data = None
            _resize_orig_edge_time = None
        _dragging = False

    if hovered or active:
        mx, my = dpg.get_mouse_pos(local=False)
        dl_state = dpg.get_item_state(_DRAWLIST_TAG)
        if "rect_min" not in dl_state:
            return
        dl_min = dl_state["rect_min"]
        local_x = mx - dl_min[0]
        local_y = my - dl_min[1]

        # Début d'un drag — bloqué si un média externe est en cours de drop
        _external_drag = (
            (_get_dragging_media is not None and _get_dragging_media() is not None)
            or (_get_dragging_text is not None and _get_dragging_text() is not None)
        )
        hit = (_transition_hit(local_x, local_y)
               if hovered and not active and not _external_drag else None)
        if hit:
            span, side, before, after = hit
            _transition_pointer = ("pointer", 0)
            row_bounds: dict[float, list] = {}
            for _, _h, visual_handle, top, (join, _ins) in _transition_pieces(span, before, after):
                if top not in row_bounds:
                    row_bounds[top] = [min(join, visual_handle), max(join, visual_handle)]
                else:
                    row_bounds[top][0] = min(row_bounds[top][0], join, visual_handle)
                    row_bounds[top][1] = max(row_bounds[top][1], join, visual_handle)
            for top, (x1, x2) in row_bounds.items():
                bottom = top + _TRACK_H - px(8)
                dpg.draw_rectangle(
                    (x1, top), (x2, bottom),
                    fill=(180, 130, 240, 55),
                    color=(0, 0, 0, 0),
                    parent=_GHOST_LAYER,
                )
        elif hovered and not active and not _external_drag:
            hov_clip = _clip_at(local_x, local_y)
            if hov_clip is not None and hov_clip is not _selected_clip:
                for row_idx, row in enumerate(_tracks):
                    if hov_clip in row:
                        hx = int(hov_clip.timeline_start * _px_per_sec)
                        hw = max(pxf(2), hov_clip.duration * _px_per_sec)
                        hy = _row_top(row_idx) + px(4)
                        hh = _TRACK_H - px(8)
                        dpg.draw_rectangle(
                            (hx, hy), (hx + hw, hy + hh),
                            fill=(255, 255, 255, 30),
                            color=(0, 0, 0, 0),
                            parent=_GHOST_LAYER,
                        )
                        break
        if hovered and btn_down and not active and not _external_drag:
            if hit:
                _transition_action("inspect_transition", span.incoming.id)
                if not side:
                    _focus_junction()
                _transition_drag = span, side, mx, before, after
                return
            key = _keyframe_at(local_x, local_y)
            clip = _clip_at(local_x, local_y)
            if key is not None:
                _drag_keyframe = (key.property, key.time, key.time)
                if _on_key_select:
                    _on_key_select(_selected_clip.id, key.property, key.time)
            elif (resize_hit := _resize_edge_at(local_x, local_y)):
                _resize_clip, _resize_edge = resize_hit
                _resize_started = False
                _resize_orig_start = _resize_clip.timeline_start
                if isinstance(_resize_clip, MediaClip):
                    _resize_orig_data = (_resize_clip.source_start, _resize_clip.source_end)
                else:
                    _resize_orig_data = _resize_clip.display_duration
                _resize_orig_edge_time = (
                    _resize_clip.timeline_end if _resize_edge == "right"
                    else _resize_clip.timeline_start
                )
                if _selected_clip is not _resize_clip:
                    _selected_clip = _resize_clip
                    _redraw_static_only()
                    if _on_select is not None:
                        _on_select(_resize_clip)
            elif clip is not None:
                _drag_clip = clip
                _drag_start_time = clip.timeline_start
                _drag_offset_px = local_x - clip.timeline_start * _px_per_sec
                _drag_source_row = next(
                    (i for i, row in enumerate(_tracks) if clip in row), None
                )
                _drag_started = False
                if _on_seek is not None:
                    _on_seek(local_x / _px_per_sec)
                if _selected_clip is not clip or _transition_inspect_mode:
                    _selected_clip = clip
                    _redraw_static_only()
                    if _on_select is not None:
                        _on_select(clip)
            elif (kf_hit := _in_keyframe_area(local_x, local_y)):
                if (_on_key_add is not None
                        and dpg.is_mouse_button_double_clicked(dpg.mvMouseButton_Left)):
                    _on_key_add(kf_hit[0], kf_hit[1])
            elif (_gap_icon_bbox is not None and _gap_pending is not None
                  and _gap_icon_bbox[0] <= local_x <= _gap_icon_bbox[2]
                  and _gap_icon_bbox[1] <= local_y <= _gap_icon_bbox[3]):
                # Clic sur icône de suppression de gap
                g_start, g_end, clips_after = _gap_pending
                if _on_close_gap is not None:
                    _on_close_gap(clips_after, g_end - g_start)
            else:
                # Clic sur zone vide : désélectionner + seek
                if _selected_clip is not None:
                    _selected_clip = None
                    _redraw_static_only()
                    if _on_select is not None:
                        _on_select(None)
                _dragging = True

        # Resize d'un clip
        if _resize_clip is not None and btn_down:
            raw_time = local_x / _px_per_sec
            if not _resize_started and abs(raw_time - _resize_orig_edge_time) * _px_per_sec >= px(3):
                _resize_started = True
                if _on_resize_start is not None:
                    _on_resize_start()
            if _resize_started:
                if _resize_edge == "right":
                    snapped_end, _ = _snap_time(raw_time, _resize_clip)
                    new_end = max(_resize_clip.timeline_start + _MIN_CLIP_SEC, snapped_end)
                    if isinstance(_resize_clip, MediaClip):
                        new_src_end = (_resize_clip.source_start
                                       + (new_end - _resize_clip.timeline_start)
                                       * _resize_clip.speed)
                        if _resize_clip.media.duration is not None:
                            new_src_end = min(_resize_clip.media.duration, new_src_end)
                        new_src_end = max(
                            _resize_clip.source_start + _MIN_CLIP_SEC * _resize_clip.speed,
                            new_src_end,
                        )
                        _resize_clip.source_end = new_src_end
                    else:
                        _resize_clip.display_duration = max(
                            _MIN_CLIP_SEC, new_end - _resize_clip.timeline_start
                        )
                else:  # "left"
                    snapped_start, _ = _snap_time(raw_time, _resize_clip)
                    if isinstance(_resize_clip, MediaClip):
                        orig_src_start, orig_src_end = _resize_orig_data
                        delta = snapped_start - _resize_orig_start
                        new_src_start = max(
                            0.0,
                            min(orig_src_end - _MIN_CLIP_SEC * _resize_clip.speed,
                                orig_src_start + delta * _resize_clip.speed),
                        )
                        actual_delta = (new_src_start - orig_src_start) / _resize_clip.speed
                        _resize_clip.timeline_start = max(0.0, _resize_orig_start + actual_delta)
                        _resize_clip.source_start = new_src_start
                    else:
                        orig_end = _resize_orig_start + _resize_orig_data
                        new_start = max(0.0, min(orig_end - _MIN_CLIP_SEC, snapped_start))
                        _resize_clip.timeline_start = new_start
                        _resize_clip.display_duration = orig_end - new_start
                _redraw_static_only()

        # Drag d'un clip
        if _drag_keyframe is not None and btn_down and _selected_clip is not None:
            property, old_time, _ = _drag_keyframe
            time = max(0, min(_selected_clip.duration,
                              local_x / _px_per_sec - _selected_clip.timeline_start))
            if abs(time - old_time) * _px_per_sec < px(3):
                time = old_time
            if time != _drag_keyframe[2]:
                _drag_keyframe = (property, old_time, time)
                _redraw_static_only()
        elif _drag_clip is not None and btn_down:
            raw_start = max(0.0, (local_x - _drag_offset_px) / _px_per_sec)
            if abs(raw_start - _drag_start_time) * _px_per_sec < px(3):
                new_start, snap_x = _drag_start_time, None
            else:
                if not _drag_started:
                    if _on_drag_start is not None:
                        _on_drag_start()
                    _drag_started = True
                new_start, snap_x = _apply_snap(raw_start)

            # Déplacement vertical entre pistes
            target_row = min(_row_at(local_y), len(_tracks) - 1)
            current_row = next((i for i, row in enumerate(_tracks) if _drag_clip in row), None)
            drag_is_text = isinstance(_drag_clip, TextClip)
            drag_is_audio = (not drag_is_text and isinstance(_drag_clip, MediaClip)
                             and _drag_clip.media.kind == MediaKind.AUDIO)

            def _row_kind(row):
                if all(isinstance(c, TextClip) for c in row):
                    return "text"
                if all(isinstance(c, MediaClip) and c.media.kind == MediaKind.AUDIO
                       for c in row):
                    return "audio"
                return "video"

            drag_kind = "text" if drag_is_text else "audio" if drag_is_audio else "video"
            target_compatible = (
                target_row >= len(_tracks)
                or not _tracks[target_row]
                or _row_kind(_tracks[target_row]) == drag_kind
            )
            if current_row is not None and target_row != current_row and target_compatible:
                _incompatible_drop_target = None
                _tracks[current_row].remove(_drag_clip)
                if not _tracks[current_row]:
                    _tracks.pop(current_row)
                    if target_row > current_row:
                        target_row -= 1
                target_row = max(0, min(len(_tracks) - 1, target_row))
                _drag_clip.timeline_start = new_start
                _tracks[target_row].append(_drag_clip)
                _tracks[target_row].sort(key=lambda c: c.timeline_start)
                _redraw()
            elif current_row is not None and not target_compatible:
                _incompatible_drop_target = target_row
                _drag_clip.timeline_start = new_start
                _redraw_static_only()
            else:
                _incompatible_drop_target = None
                _drag_clip.timeline_start = new_start
                _redraw_static_only()

            # Ghost : surbrillance de la piste cible + indicateur si overlap ou incompatibilité
            ghost_row = _incompatible_drop_target if _incompatible_drop_target is not None else target_row
            _draw_drag_ghost(ghost_row, new_start, incompatible=_incompatible_drop_target is not None,
                             snap_x=snap_x)

        # Seek drag
        elif _dragging and btn_down and _on_seek is not None and not _external_drag:
            _on_seek(max(0.0, local_x / _px_per_sec))

        # Drop d'un média externe dans la timeline
        if _external_drag and hovered:
            ext_media = _get_dragging_media()
            if ext_media is not None:
                ext_start = max(0.0, local_x / _px_per_sec)
                ext_row = _row_at(local_y)
                _draw_external_media_ghost(ext_media, ext_start, ext_row)
                if not btn_down and _on_media_drop is not None:
                    _on_media_drop(ext_media, ext_start, ext_row)

        # Drop d'un préréglage de texte dans la timeline
        ext_text = _get_dragging_text() if _get_dragging_text is not None else None
        if ext_text is not None and hovered:
            ext_start = max(0.0, local_x / _px_per_sec)
            ext_row = _row_at(local_y)
            _draw_text_ghost(ext_text, ext_start, ext_row)
            if not btn_down and _on_text_drop is not None:
                _on_text_drop(ext_text, ext_start, ext_row)

        # Curseur hover
        dpg.delete_item(_CURSOR_LAYER, children_only=True)
        if hovered and _drag_clip is None and _resize_clip is None and not _external_drag and local_x >= 0:
            edge_hit = _resize_edge_at(local_x, local_y)
            if edge_hit:
                edge_clip, edge_side = edge_hit
                edge_x = (edge_clip.timeline_end if edge_side == "right"
                          else edge_clip.timeline_start) * _px_per_sec
                row_idx = next((i for i, row in enumerate(_tracks) if edge_clip in row), None)
                if row_idx is not None:
                    ey = _row_top(row_idx) + px(4)
                    dpg.draw_line((edge_x, ey), (edge_x, ey + _TRACK_H - px(8)),
                                  color=(255, 220, 80, 220), thickness=px(2),
                                  parent=_CURSOR_LAYER)
            else:
                dpg.draw_line(
                    (local_x, 0), (local_x, _content_height()),
                    color=_COLOR_CURSOR,
                    thickness=px(1),
                    parent=_CURSOR_LAYER,
                )

        # Indicateur de gap
        if hovered and not active and local_x >= 0:
            gap = _gap_at(local_x)
            if gap is not None:
                g_start, g_end, g_clips_after = gap
                x1 = int(g_start * _px_per_sec)
                x2 = int(g_end * _px_per_sec)
                total_h = _content_height()
                dpg.draw_rectangle(
                    (x1, 0), (x2, total_h),
                    fill=_COLOR_GAP_HOVER,
                    color=(0, 0, 0, 0),
                    parent=_GHOST_LAYER,
                )
                ico = icons.ICON_SIZE
                scroll_y = dpg.get_y_scroll(_SCROLL_TAG)
                viewport_h = dpg.get_item_rect_size(_SCROLL_TAG)[1]
                visible_mid_y = scroll_y + viewport_h / 2
                ico_x = (x1 + x2) / 2 - ico / 2
                ico_y = visible_mid_y - ico / 2
                dpg.draw_image(
                    icons.texture_tag("delete"),
                    (ico_x, ico_y), (ico_x + ico, ico_y + ico),
                    parent=_GHOST_LAYER,
                )
                _gap_icon_bbox = (ico_x, ico_y, ico_x + ico, ico_y + ico)
                _gap_pending = (g_start, g_end, g_clips_after)
            else:
                _gap_icon_bbox = None
                _gap_pending = None
        else:
            _gap_icon_bbox = None
            _gap_pending = None
    else:
        dpg.delete_item(_CURSOR_LAYER, children_only=True)

    # Seek et aperçu curseur via la règle temporelle (séparée depuis B3)
    ruler_hovered = (dpg.does_item_exist(_RULER_DRAWLIST_TAG)
                     and dpg.is_item_hovered(_RULER_DRAWLIST_TAG))
    if ruler_hovered and btn_down:
        _ruler_dragging = True
    elif not btn_down:
        _ruler_dragging = False
    dpg.delete_item(_RULER_CURSOR_LAYER, children_only=True)
    if ruler_hovered or _ruler_dragging:
        mx, my = dpg.get_mouse_pos(local=False)
        ruler_state = dpg.get_item_state(_RULER_DRAWLIST_TAG)
        if "rect_min" in ruler_state:
            ruler_x = mx - ruler_state["rect_min"][0]
            if ruler_x >= 0:
                if _ruler_dragging and _on_seek is not None:
                    _on_seek(max(0.0, ruler_x / _px_per_sec))
                dpg.draw_line(
                    (ruler_x, 0), (ruler_x, _RULER_H),
                    color=_COLOR_CURSOR,
                    thickness=1,
                    parent=_RULER_CURSOR_LAYER,
                )


def _move_track(row: int, direction: int) -> None:
    target = row + direction
    if not (0 <= row < len(_tracks) and 0 <= target < len(_tracks)):
        return
    _tracks[row], _tracks[target] = _tracks[target], _tracks[row]
    if _on_track_reordered is not None:
        _on_track_reordered()
    _redraw()


def move_track_to(from_row: int, to_row: int) -> None:
    """Déplace une piste de from_row vers to_row (sans déclencher les callbacks)."""
    if from_row == to_row:
        return
    if not (0 <= from_row < len(_tracks) and 0 <= to_row < len(_tracks)):
        return
    row = _tracks.pop(from_row)
    _tracks.insert(to_row, row)


def _clip_at(local_x: float, local_y: float) -> BaseClip | None:
    clip_h = _TRACK_H - px(8)
    for row_idx, row in enumerate(_tracks):
        clip_y = _row_top(row_idx) + px(4)
        if not (clip_y <= local_y <= clip_y + clip_h):
            continue
        for clip in row:
            x = clip.timeline_start * _px_per_sec
            w = max(pxf(2), clip.duration * _px_per_sec)
            if x <= local_x <= x + w:
                return clip
    return None


def _has_overlap(clip: BaseClip, row: list[BaseClip]) -> bool:
    for other in row:
        if other is clip:
            continue
        if clip.timeline_start < other.timeline_end and clip.timeline_end > other.timeline_start:
            return True
    return False


def _all_clips() -> list[BaseClip]:
    return [c for row in _tracks for c in row]


# ── Zoom ──────────────────────────────────────────────────────────────────────

def _set_zoom_index(index: int) -> None:
    global _zoom_idx, _px_per_sec
    _zoom_idx = index
    _px_per_sec = _ZOOM_LEVELS[_zoom_idx] * SCALE
    _redraw()
    if _on_zoom is not None:
        # Le projet garde le niveau « à 100 % », indépendant de l'écran.
        _on_zoom(_ZOOM_LEVELS[_zoom_idx])


def _zoom_in() -> None:
    if _zoom_idx < len(_ZOOM_LEVELS) - 1:
        _set_zoom_index(_zoom_idx + 1)


def _zoom_out() -> None:
    if _zoom_idx > 0:
        _set_zoom_index(_zoom_idx - 1)


def zoom_in() -> None:
    _zoom_in()


def zoom_out() -> None:
    _zoom_out()


def toggle_keyframes() -> None:
    _toggle_keyframes(None, not _show_keyframes)


# ── Taille ────────────────────────────────────────────────────────────────────

def _content_height() -> int:
    tracks_h = sum(_row_height(i) for i in range(len(_tracks))) or _TRACK_H
    if dpg.does_item_exist(_SCROLL_TAG):
        visible_h = dpg.get_item_rect_size(_SCROLL_TAG)[1]
        return max(tracks_h, visible_h)
    return tracks_h


def _expanded(row_idx):
    return (_show_keyframes and _selected_clip is not None
            and any(c.id == _selected_clip.id for c in _tracks[row_idx]))


def _in_keyframe_area(x: float, y: float):
    """Renvoie (property, time) si le clic est dans la zone keyframe du clip sélectionné, sinon False."""
    if _selected_clip is None:
        return False
    clip = _selected_clip
    for row_idx in range(len(_tracks)):
        if not _expanded(row_idx):
            continue
        kf_top = _row_top(row_idx) + _TRACK_H
        kf_bottom = _row_top(row_idx) + _row_height(row_idx)
        if kf_top <= y <= kf_bottom:
            left = clip.timeline_start * _px_per_sec
            right = clip.timeline_end * _px_per_sec
            if left <= x <= right:
                content_top = kf_top + px(10)
                prop_idx = max(0, min(len(clip.keyframe_properties) - 1,
                                      int((y - content_top) / _KEY_ROW_H)))
                prop = clip.keyframe_properties[prop_idx]
                time = max(0.0, min(clip.duration, x / _px_per_sec - clip.timeline_start))
                return prop, time
    return False


def _row_height(row_idx):
    return _TRACK_H + (len(_selected_clip.keyframe_properties) * _KEY_ROW_H + px(12)
                       if _expanded(row_idx) else 0)


def _row_top(row_idx):
    return sum(_row_height(i) for i in range(row_idx))


def _row_at(y):
    top = 0
    for i in range(len(_tracks)):
        top += _row_height(i)
        if y < top:
            return i
    return len(_tracks)


def _key_positions():
    if _selected_clip is None:
        return
    clip = _selected_clip
    for index in range(len(_tracks)):
        if not _expanded(index):
            continue
        top = _row_top(index) + _TRACK_H + px(10)
        for key in clip.keyframes:
            if key.time > clip.duration or key.property not in clip.keyframe_properties:
                continue
            time = key.time
            if _drag_keyframe and (key.property, key.time) == _drag_keyframe[:2]:
                time = _drag_keyframe[2]
            x = (clip.timeline_start + time) * _px_per_sec
            y = top + clip.keyframe_properties.index(key.property) * _KEY_ROW_H
            yield key, x, y


def _global_gaps():
    """Intervalles de temps vides sur toutes les pistes : (gap_start, gap_end, clips_after)."""
    all_clips = [c for row in _tracks for c in row]
    if not all_clips:
        return []
    gaps = []
    for end_t in sorted({0.0} | {c.timeline_end for c in all_clips}):
        candidates = [c.timeline_start for c in all_clips if c.timeline_start > end_t + 1e-8]
        if not candidates:
            continue
        next_start = min(candidates)
        if any(c.timeline_start < next_start - 1e-8 and c.timeline_end > end_t + 1e-8
               for c in all_clips):
            continue
        if next_start - end_t >= 1.0 / _px_per_sec:
            clips_after = [c for c in all_clips if c.timeline_start >= next_start - 1e-8]
            gaps.append((end_t, next_start, clips_after))
    return gaps


def _gap_at(local_x: float):
    """Renvoie (gap_start, gap_end, clips_after) si x est dans un gap global, sinon None."""
    time = local_x / _px_per_sec
    for gap_start, gap_end, clips_after in _global_gaps():
        if gap_start <= time < gap_end:
            return (gap_start, gap_end, clips_after)
    return None


def _resize_edge_at(x: float, y: float):
    """Renvoie (clip, 'left'|'right') si le clic est sur un bord redimensionnable, sinon None."""
    clip_h = _TRACK_H - px(8)
    for row_idx, row in enumerate(_tracks):
        clip_y = _row_top(row_idx) + px(4)
        if not (clip_y <= y <= clip_y + clip_h):
            continue
        for clip in row:
            left_x = clip.timeline_start * _px_per_sec
            right_x = clip.timeline_end * _px_per_sec
            if abs(x - left_x) <= _RESIZE_HIT_PX:
                return clip, "left"
            if abs(x - right_x) <= _RESIZE_HIT_PX:
                return clip, "right"
    return None


def _snap_time(t: float, exclude_clip=None) -> tuple[float, float | None]:
    """Snap magnétique d'un seul point temporel. Alt désactive le snap."""
    if dpg.is_key_down(dpg.mvKey_ModAlt):
        return max(0.0, t), None
    threshold = _SNAP_THRESHOLD_PX / _px_per_sec
    best_delta = threshold
    snapped = t
    snap_t: float | None = None
    pts = [_playhead_sec]
    for clip in _all_clips():
        if clip is exclude_clip:
            continue
        pts.append(clip.timeline_start)
        pts.append(clip.timeline_end)
    for pt in pts:
        d = abs(t - pt)
        if d < best_delta:
            best_delta = d
            snapped = pt
            snap_t = pt
    if snap_t is not None:
        return max(0.0, snapped), snap_t * _px_per_sec
    return max(0.0, t), None


def pointer_cue():
    """Renvoie un cue de curseur si l'on survole un bord de clip ou une icône de gap."""
    if _resize_clip is not None:
        return "resize", 0
    if not dpg.does_item_exist(_DRAWLIST_TAG):
        return None
    if not dpg.is_item_hovered(_DRAWLIST_TAG) or _drag_clip is not None or _dragging:
        return None
    mx, my = dpg.get_mouse_pos(local=False)
    dl_state = dpg.get_item_state(_DRAWLIST_TAG)
    if "rect_min" not in dl_state:
        return None
    dl_min = dl_state["rect_min"]
    local_x = mx - dl_min[0]
    local_y = my - dl_min[1]
    if not _transition_hit(local_x, local_y) and _resize_edge_at(local_x, local_y):
        return "resize", 0
    if (_gap_icon_bbox is not None
            and _gap_icon_bbox[0] <= local_x <= _gap_icon_bbox[2]
            and _gap_icon_bbox[1] <= local_y <= _gap_icon_bbox[3]):
        return "pointer", 0
    return None


def _keyframe_at(x, y):
    return next((key for key, kx, ky in _key_positions()
                 if abs(x - kx) + abs(y - ky) <= px(10)), None)


def _content_width() -> int:
    scroll_w = dpg.get_item_rect_size(_SCROLL_TAG)[0] if dpg.does_item_exist(_SCROLL_TAG) else 0
    all_clips = _all_clips()
    if not all_clips:
        return max(_MIN_CONTENT_W, scroll_w)
    max_end = max(c.timeline_end for c in all_clips)
    return max(_MIN_CONTENT_W, scroll_w, int(max_end * _px_per_sec) + px(200))


def _on_resize() -> None:
    _redraw()


# ── Dessin ────────────────────────────────────────────────────────────────────

def _redraw() -> None:
    if not dpg.does_item_exist(_STATIC_LAYER):
        return
    dpg.delete_item(_STATIC_LAYER, children_only=True)
    _update_headers()
    w = _content_width()
    dpg.configure_item(_DRAWLIST_TAG, width=w, height=_content_height())
    if dpg.does_item_exist(_RULER_STATIC_LAYER):
        dpg.delete_item(_RULER_STATIC_LAYER, children_only=True)
        dpg.configure_item(_RULER_DRAWLIST_TAG, width=w)
        _draw_ruler(w)
    if _tracks:
        _draw_clips()
    _redraw_playhead()


def _redraw_static_only() -> None:
    """Redessine les clips sans reconstruire les headers ni la règle."""
    if not dpg.does_item_exist(_STATIC_LAYER) or not _all_clips():
        return
    dpg.delete_item(_STATIC_LAYER, children_only=True)
    w = _content_width()
    dpg.configure_item(_DRAWLIST_TAG, width=w, height=_content_height())
    if dpg.does_item_exist(_RULER_DRAWLIST_TAG):
        dpg.configure_item(_RULER_DRAWLIST_TAG, width=w)
    _draw_clips()


def _redraw_playhead() -> None:
    if not dpg.does_item_exist(_PLAYHEAD_LAYER):
        return
    dpg.delete_item(_PLAYHEAD_LAYER, children_only=True)
    _draw_playhead()


def _update_headers() -> None:
    if not dpg.does_item_exist(_HEADERS_TAG):
        return
    dpg.delete_item(_HEADERS_TAG, children_only=True)
    for i, row in enumerate(_tracks):
        if i > 0:
            with dpg.drawlist(width=_HEADER_W, height=px(1), parent=_HEADERS_TAG):
                dpg.draw_rectangle((0, 0), (_HEADER_W, px(1)),
                                   fill=(255, 255, 255, 25), color=(0, 0, 0, 0))
        with dpg.child_window(
            height=_row_height(i),
            width=-1,
            border=False,
            no_scrollbar=True,
            parent=_HEADERS_TAG,
        ):
            dpg.add_spacer(height=px(4))
            with dpg.group(horizontal=True):
                # Colonne gauche : ▲ / ▼ empilés
                with dpg.group(indent=px(2)):
                    up_btn = dpg.add_button(
                        label="▲", width=px(20), height=px(18),
                        callback=_on_move_up_btn, user_data=i,
                    )
                    dpg.bind_item_theme(up_btn, "timeline_header_btn_theme")
                    down_btn = dpg.add_button(
                        label="▼", width=px(20), height=px(18),
                        callback=_on_move_down_btn, user_data=i,
                    )
                    dpg.bind_item_theme(down_btn, "timeline_header_btn_theme")
                # Colonne droite : nom de piste
                with dpg.group():
                    dpg.add_spacer(height=px(2))
                    if all(isinstance(clip, TextClip) for clip in row):
                        label = f"Texte · {row[0].track + 1}"
                    elif len(row) == 1:
                        label = _truncate(row[0].label, _HEADER_W - px(40))
                    else:
                        label = f"Piste {i + 1} ({len(row)} clips)"
                    dpg.add_text(label)
            if i == 0:
                dpg.configure_item(up_btn, show=False)
            if i == len(_tracks) - 1:
                dpg.configure_item(down_btn, show=False)
            if _expanded(i):
                names = _selected_clip.keyframe_properties
                with dpg.drawlist(width=_HEADER_W - px(10), height=len(names) * _KEY_ROW_H,
                                  pos=(px(4), _TRACK_H + px(2))):
                    for j, name in enumerate(names):
                        dpg.draw_text((0, j * _KEY_ROW_H), PROPERTIES[name][0],
                                      color=_KEY_COLOR, size=px(12))
    # Réserve la place de la barre horizontale pour garder les en-têtes alignés en bas.
    dpg.add_spacer(height=px(14), parent=_HEADERS_TAG)


def _on_move_up_btn(sender, app_data, row: int) -> None:
    _move_track(row, -1)


def _on_move_down_btn(sender, app_data, row: int) -> None:
    _move_track(row, +1)


def _on_delete_track_btn(sender, app_data, track_idx: int) -> None:
    if 0 <= track_idx < len(_tracks):
        _confirm_delete_track(track_idx)


def _confirm_delete_track(track_idx: int) -> None:
    dialog_tag = "timeline_confirm_delete"
    if dpg.does_item_exist(dialog_tag):
        dpg.delete_item(dialog_tag)

    row = _tracks[track_idx]
    if len(row) == 1:
        name = _truncate(row[0].label, px(160))
        msg = f'Supprimer « {name} » de la timeline ?'
    else:
        msg = f'Supprimer la piste et ses {len(row)} clips de la timeline ?'

    w, h = px(320), px(110)
    vw, vh = dpg.get_viewport_width(), dpg.get_viewport_height()
    with dpg.window(
        tag=dialog_tag,
        label="Confirmer la suppression",
        modal=True,
        no_resize=True,
        width=w,
        height=h,
        pos=((vw - w) // 2, (vh - h) // 2),
    ):
        dpg.add_text(msg)
        dpg.add_spacer(height=px(8))
        with dpg.group(horizontal=True):
            dpg.add_button(
                label="Supprimer",
                width=px(100),
                callback=lambda: _do_delete_track(track_idx, dialog_tag),
            )
            dpg.add_button(
                label="Annuler",
                width=px(80),
                callback=lambda: dpg.delete_item(dialog_tag),
            )


def _do_delete_track(track_idx: int, dialog_tag: str) -> None:
    dpg.delete_item(dialog_tag)
    if not (0 <= track_idx < len(_tracks)):
        return
    clips_to_delete = list(_tracks[track_idx])
    del _tracks[track_idx]
    if _on_delete is not None:
        for clip in clips_to_delete:
            _on_delete(clip)
    _redraw()


def _snap_points() -> list[float]:
    """Débuts et fins de tous les clips (sauf le clip draggé) + playhead."""
    pts = [_playhead_sec]
    for clip in _all_clips():
        if clip is _drag_clip:
            continue
        pts.append(clip.timeline_start)
        pts.append(clip.timeline_end)
    return pts


def _apply_snap(new_start: float) -> tuple[float, float | None]:
    """Snap magnétique : retourne (position snappée, x écran du point d'accrochage ou None).
    Alt désactive le snap."""
    if dpg.is_key_down(dpg.mvKey_ModAlt) or _drag_clip is None:
        return new_start, None
    duration = _drag_clip.duration
    threshold_sec = _SNAP_THRESHOLD_PX / _px_per_sec
    best_delta = threshold_sec
    snapped = new_start
    snap_t: float | None = None
    for t in _snap_points():
        d_start = abs(new_start - t)
        if d_start < best_delta:
            best_delta = d_start
            snapped = t
            snap_t = t
        d_end = abs((new_start + duration) - t)
        if d_end < best_delta:
            best_delta = d_end
            snapped = t - duration
            snap_t = t
    if snap_t is not None:
        return max(0.0, snapped), snap_t * _px_per_sec
    return new_start, None


def _draw_drag_ghost(target_row: int, new_start: float, incompatible: bool = False,
                     snap_x: float | None = None) -> None:
    if not dpg.does_item_exist(_GHOST_LAYER) or _drag_clip is None:
        return
    total_w = _content_width()
    row_y = _row_top(target_row)

    # Surbrillance de la piste cible
    dpg.draw_rectangle(
        (0, row_y), (total_w, row_y + _TRACK_H),
        fill=(255, 255, 255, 12),
        color=(160, 190, 255, 60),
        thickness=px(1),
        parent=_GHOST_LAYER,
    )

    dest_row_clips = _tracks[target_row] if 0 <= target_row < len(_tracks) else []
    if incompatible:
        # Type incompatible → ligne orange = nouvelle piste sera créée ici
        dpg.draw_line(
            (0, row_y), (total_w, row_y),
            color=(255, 150, 50, 220),
            thickness=px(2),
            parent=_GHOST_LAYER,
        )
        dpg.draw_text(
            (px(4), row_y + px(2)),
            "Nouvelle piste",
            color=(255, 150, 50, 200),
            size=px(11),
            parent=_GHOST_LAYER,
        )
    elif _has_overlap(_drag_clip, dest_row_clips):
        # Overlap → ligne jaune = future nouvelle piste
        dpg.draw_line(
            (0, row_y), (total_w, row_y),
            color=(255, 210, 50, 220),
            thickness=px(2),
            parent=_GHOST_LAYER,
        )
        dpg.draw_text(
            (px(4), row_y + px(2)),
            "Nouvelle piste",
            color=(255, 210, 50, 200),
            size=px(11),
            parent=_GHOST_LAYER,
        )

    if snap_x is not None:
        total_h = _content_height()
        dpg.draw_line(
            (snap_x, 0), (snap_x, total_h),
            color=(255, 255, 255, 180),
            thickness=px(1),
            parent=_GHOST_LAYER,
        )


def _draw_external_media_ghost(media, start: float, target_row: int) -> None:
    """Ghost vert à la position d'insertion calculée depuis la souris."""
    if not dpg.does_item_exist(_GHOST_LAYER):
        return
    total_w = _content_width()
    insert_y = _row_top(target_row)

    # Ligne d'insertion horizontale
    dpg.draw_line(
        (0, insert_y), (total_w, insert_y),
        color=(80, 220, 120, 220),
        thickness=px(2),
        parent=_GHOST_LAYER,
    )
    # Ghost clip à la position d'insertion
    gx = int(start * _px_per_sec)
    duration = getattr(media, "duration", None) or 10.0
    gw = max(px(10), int(duration * _px_per_sec))
    clip_h = _TRACK_H - px(8)
    gy = insert_y + px(4)
    dpg.draw_rectangle(
        (gx, gy), (gx + gw, gy + clip_h),
        fill=(80, 200, 100, 55),
        color=(80, 220, 120, 200),
        thickness=px(2),
        parent=_GHOST_LAYER,
    )
    if gw >= px(40):
        dpg.draw_text(
            (gx + px(5), gy + clip_h // 2 - px(6)),
            media.path.stem,
            color=(200, 255, 210, 220),
            size=px(12),
            parent=_GHOST_LAYER,
        )


def _draw_text_ghost(kind: str, start: float, target_row: int) -> None:
    """Ghost violet à la position d'insertion d'un clip texte (durée fixe 5 s)."""
    if not dpg.does_item_exist(_GHOST_LAYER):
        return
    from makitop.model.text import PRESETS as _PRESETS
    label = _PRESETS[kind].label if kind in _PRESETS else kind
    total_w = _content_width()
    insert_y = _row_top(target_row)
    gx = int(start * _px_per_sec)
    gw = max(px(10), int(5.0 * _px_per_sec))
    clip_h = _TRACK_H - px(8)
    dpg.draw_line(
        (0, insert_y), (total_w, insert_y),
        color=(160, 130, 255, 180),
        thickness=px(2),
        parent=_GHOST_LAYER,
    )
    gy = insert_y + px(4)
    dpg.draw_rectangle(
        (gx, gy), (gx + gw, gy + clip_h),
        fill=(130, 100, 220, 55),
        color=(160, 130, 255, 200),
        thickness=px(2),
        parent=_GHOST_LAYER,
    )
    if gw >= px(20):
        dpg.draw_text(
            (gx + px(5), gy + clip_h // 2 - px(6)),
            label,
            color=(220, 200, 255, 220),
            size=px(12),
            parent=_GHOST_LAYER,
        )


def _draw_ruler(total_w: int) -> None:
    dpg.draw_rectangle(
        (0, 0), (total_w, _RULER_H),
        fill=_COLOR_RULER_BG,
        color=(0, 0, 0, 0),
        parent=_RULER_STATIC_LAYER,
    )
    if _px_per_sec >= pxf(50):
        minor_step, major_step = 1, 5
    elif _px_per_sec >= pxf(10):
        minor_step, major_step = 5, 30
    else:
        minor_step, major_step = 30, 60

    max_sec = int(total_w / _px_per_sec) + 1
    s = 0
    while s <= max_sec:
        x = int(s * _px_per_sec)
        is_major = s % major_step == 0
        tick_h = px(10) if is_major else px(5)
        dpg.draw_line(
            (x, _RULER_H - tick_h), (x, _RULER_H),
            color=_COLOR_TICK,
            parent=_RULER_STATIC_LAYER,
        )
        if is_major:
            dpg.draw_text(
                (x + px(3), _RULER_H - tick_h - px(13)),
                _format_time(s),
                color=_COLOR_TICK_LABEL,
                size=px(11),
                parent=_RULER_STATIC_LAYER,
            )
        s += minor_step


def _draw_clips() -> None:
    clip_h = _TRACK_H - px(8)
    th_w = int(clip_h * THUMB_W / THUMB_H)
    total_w = _content_width()

    for row_idx, row in enumerate(_tracks):
        # Séparateur entre pistes
        if row_idx > 0:
            sep_y = _row_top(row_idx)
            dpg.draw_line((0, sep_y), (total_w, sep_y),
                          color=(255, 255, 255, 18), thickness=px(1),
                          parent=_STATIC_LAYER)
        clip_y = _row_top(row_idx) + px(4)
        for clip in row:
            x = int(clip.timeline_start * _px_per_sec)
            w = max(px(2), int(clip.duration * _px_per_sec))

            is_text = isinstance(clip, TextClip)
            is_audio = (not is_text and isinstance(clip, MediaClip)
                        and clip.media.kind == MediaKind.AUDIO)
            is_missing = (not is_text
                          and hasattr(clip, "media")
                          and not clip.media.path.is_file())
            if is_missing:
                fill, border = _COLOR_MISSING_FILL, _COLOR_MISSING_BORDER
            elif is_text:
                fill, border = _COLOR_TEXT_FILL, _COLOR_TEXT_BORDER
            elif is_audio:
                fill, border = _COLOR_AUDIO_FILL, _COLOR_AUDIO_BORDER
            else:
                fill, border = _COLOR_CLIP_FILL, _COLOR_CLIP_BORDER
            if clip is _selected_clip and not _transition_inspect_mode:
                border = _COLOR_CLIP_SELECTED
            dpg.draw_rectangle(
                (x, clip_y), (x + w, clip_y + clip_h),
                fill=fill,
                color=border,
                thickness=px(2) if clip is _selected_clip else px(1),
                parent=_STATIC_LAYER,
            )

            texture_tag = None if (is_text or is_audio or is_missing) else f"texture_{clip.media.id}"
            if texture_tag and w >= px(8) and dpg.does_item_exist(texture_tag):
                img_w = min(th_w, w)
                dpg.draw_image(
                    texture_tag,
                    (x, clip_y),
                    (x + img_w, clip_y + clip_h),
                    parent=_STATIC_LAYER,
                )

            if w >= px(40):
                label = "INTROUVABLE" if is_missing else _truncate(clip.label, w - px(10))
                dpg.draw_text(
                    (x + px(5), clip_y + clip_h // 2 - px(6)),
                    label,
                    color=_COLOR_MISSING_TEXT if is_missing else _COLOR_CLIP_TEXT,
                    size=px(12),
                    parent=_STATIC_LAYER,
                )

            _draw_clip_badges(clip, x, clip_y, w)
    _draw_transition_spans()
    _draw_keyframes()


def _side_length(length, other, available):
    return max(max(0, MIN_DURATION - other), min(length, available, MAX_DURATION - other))


def _duration_label(before, after):
    return f"Sortant : {before:.2f} s   ·   Entrant : {after:.2f} s"


def _transition_lengths(span):
    index = _transition_index if _selected_clip is span.incoming else 0
    start, end = span.bounds_for(span.transitions[min(index, len(span.transitions) - 1)])
    cut = span.incoming.timeline_start
    return max(0, cut - start), max(0, end - cut)


def _transition_pieces(span, before, after):
    for side, clip, seconds in (("left", span.outgoing, before), ("right", span.incoming, after)):
        row = next((i for i, clips in enumerate(_tracks) if clip in clips), None)
        if row is None:
            continue
        direction = -1 if side == "left" else 1
        edge = clip.timeline_end if side == "left" else clip.timeline_start
        join = edge * _px_per_sec
        half = min(6, clip.duration * _px_per_sec / 4)
        inside = join + direction * half
        visual_reach = min(clip.duration * _px_per_sec, seconds * _px_per_sec)
        # Laisser la barre saisissable même si sa durée est nulle.
        reach = min(clip.duration * _px_per_sec, max(half + 10, seconds * _px_per_sec))
        yield (side, join + direction * reach, join + direction * visual_reach,
               _row_top(row) + 4, (join, inside))


def _transition_hit(x, y):
    for span in reversed(_transition_spans):
        before, after = _transition_lengths(span)
        for side, handle, visual_handle, top, (join, inside) in _transition_pieces(span, before, after):
            if top <= y <= top + _TRACK_H - 8:
                direction = -1 if side == "left" else 1
                click_handle = join + direction * max(abs(visual_handle - join), 6)
                if min(click_handle, join) <= x <= max(click_handle, join):
                    return span, None, before, after
    return None


def _draw_transition_bar(x, y, color, parent, *, tag=0):
    bottom = y + _TRACK_H - 8
    dpg.draw_line((x, y), (x, bottom), thickness=3, color=color, parent=parent, tag=tag)
    mid = (y + bottom) / 2
    dpg.draw_rectangle((x - 3, mid - 7), (x + 3, mid + 7),
                       fill=color, color=(87, 64, 40), rounding=2, parent=parent)


def _draw_transition_range(handle, top, inside, color, parent, *, tag, bar_tag=0,
                           visual_handle=None):
    if visual_handle is None:
        visual_handle = handle
    bottom = top + _TRACK_H - 8
    left, right = sorted((visual_handle, inside))
    # La même texture est retournée pour la moitié entrante.
    u0, u1 = (0, 1) if visual_handle < inside else (1, 0)
    dpg.draw_image(icons.TRANSITION_FOG, (left, top), (right, bottom),
                   uv_min=(u0, 0), uv_max=(u1, 1), color=(*color, 255),
                   parent=parent, tag=f"{tag}_fog")
    dpg.draw_line((inside, bottom - 2), (visual_handle, bottom - 2),
                  color=(*color, 150), parent=parent)
    _draw_transition_bar(handle, top, color, parent, tag=bar_tag)


def _draw_transition_spans():
    for span in _transition_spans:
        before, after = _transition_lengths(span)
        if _selected_clip is span.incoming:
            dpg.set_value("clip_transition_info", _duration_label(before, after))
        is_selected = _transition_inspect_mode and _selected_clip is span.incoming
        t_color = _COLOR_CLIP_SELECTED if is_selected else _COLOR_TRANSITION
        t_fill = (200, 150, 30, 240) if is_selected else (120, 70, 185, 240)
        for side, _handle, visual_handle, top, (join, inside) in _transition_pieces(span, before, after):
            bottom = top + _TRACK_H - 8
            name = f"timeline_transition_{span.incoming.id}"
            x1, x2 = sorted((visual_handle, join))
            dpg.draw_rectangle((x1, top), (x2, bottom),
                               fill=t_fill, color=t_color,
                               parent=_STATIC_LAYER,
                               tag=name if side == "right" else name + "_left")
            dpg.draw_rectangle((min(join, inside), top), (max(join, inside), bottom),
                               fill=(*t_color, 255), color=(0, 0, 0, 0),
                               parent=_STATIC_LAYER)


def _draw_clip_badges(clip: BaseClip, x: int, y: int, width: int) -> None:
    """Badges compacts en haut à droite, par clip (même si les lignes sont masquées)."""
    if width < px(24):
        return
    has_keys = bool(clip.keyframes)
    has_effects = bool(getattr(clip, "effects", ()))
    if not has_keys and not has_effects:
        return
    # Sur un clip court, privilégier l'animation ; éviter deux badges superposés.
    show_fx = has_effects and (not has_keys or width >= px(44))
    bx = x + width - px(22)
    if has_keys:
        dpg.draw_rectangle((bx, y + px(3)), (bx + px(19), y + px(16)),
                           fill=_COLOR_KEY_BADGE, color=(0, 0, 0, 0), rounding=px(3),
                           parent=_STATIC_LAYER)
        dpg.draw_quad((bx + px(9), y + px(5)), (bx + px(13), y + px(9)),
                      (bx + px(9), y + px(13)), (bx + px(5), y + px(9)),
                      fill=_COLOR_CLIP_TEXT, color=_COLOR_CLIP_TEXT,
                      parent=_STATIC_LAYER, tag=f"key_badge_{clip.id}")
        bx -= px(22)
    if show_fx:
        dpg.draw_rectangle((bx, y + px(3)), (bx + px(19), y + px(16)),
                           fill=_COLOR_FX_BADGE, color=(0, 0, 0, 0), rounding=px(3),
                           parent=_STATIC_LAYER)
        dpg.draw_text((bx + px(4), y + px(3)), "fx", color=_COLOR_CLIP_TEXT, size=px(12),
                      parent=_STATIC_LAYER, tag=f"fx_badge_{clip.id}")


def _draw_keyframes():
    if _selected_clip is None:
        return
    clip = _selected_clip
    for index in range(len(_tracks)):
        if not _expanded(index):
            continue
        top = _row_top(index) + _TRACK_H
        left = clip.timeline_start * _px_per_sec
        right = clip.timeline_end * _px_per_sec
        count = len(clip.keyframe_properties)
        dpg.draw_rectangle((left, top), (right, top + count * _KEY_ROW_H + px(10)),
                           fill=(25, 35, 48, 255), color=(55, 75, 95, 255), parent=_STATIC_LAYER)
        for i in range(count):
            y = top + px(10) + i * _KEY_ROW_H
            dpg.draw_line((left, y), (right, y), color=(60, 80, 100, 255), parent=_STATIC_LAYER)
    for key, x, y in _key_positions():
        color = (_COLOR_CLIP_SELECTED if (key.property, key.time) == _selected_keyframe
                 else _KEY_COLOR)
        dpg.draw_quad((x, y - px(6)), (x + px(6), y), (x, y + px(6)), (x - px(6), y),
                      fill=color, color=(245, 245, 255, 255), parent=_STATIC_LAYER,
                      tag=f"keyframe_{clip.id}_{key.property}_{key.time}")


def _draw_playhead() -> None:
    x = int(_playhead_sec * _px_per_sec)
    total_h = _content_height()
    dpg.draw_triangle(
        (x - px(6), 0), (x + px(6), 0), (x, px(10)),
        fill=_COLOR_PLAYHEAD,
        color=(0, 0, 0, 0),
        parent=_PLAYHEAD_LAYER,
    )
    dpg.draw_line(
        (x, 0), (x, total_h),
        color=_COLOR_PLAYHEAD,
        thickness=px(2),
        parent=_PLAYHEAD_LAYER,
    )


def _format_time(seconds: int) -> str:
    m, s = divmod(seconds, 60)
    if m:
        return f"{m}:{s:02}"
    return f"{s}s"


def _truncate(text: str, max_px: float) -> str:
    def text_width(value):
        size = dpg.get_text_size(value) if dpg.is_viewport_ok() else None
        return size[0] if size else len(value) * px(7)

    if text_width(text) <= max_px:
        return text
    ellipsis = "…"
    text = text[:int(max_px // px(3))]
    while text and text_width(text + ellipsis) > max_px:
        text = text[:-1]
    return (text + ellipsis) if text else ellipsis
