"""Panneau timeline : API publique conservée pour l'assemblage de la fenêtre."""

from makitop.ui.panels.timeline.panel import (
    TAG,
    add_clip,
    bind_clip_moved,
    bind_clip_drag_start,
    bind_clip_resize_start,
    pointer_cue,
    bind_copy,
    bind_undo,
    bind_redo,
    update_undo_redo_buttons,
    bind_cut,
    bind_close_gap,
    bind_delete,
    bind_duplicate,
    bind_paste,
    bind_split,
    bind_get_dragging_media,
    bind_get_dragging_text,
    bind_keyframes,
    bind_media_drop,
    bind_text_drop,
    bind_transition_actions,
    transition_pointer,
    set_transition_controls,
    bind_seek,
    bind_select,
    bind_track_reordered,
    bind_zoom,
    clear,
    create,
    delete_selected,
    fit_zoom,
    toggle_keyframes,
    zoom_in,
    zoom_out,
    get_clip_ids,
    get_track_rows,
    set_clips,
    set_playhead,
    set_zoom,
    tick,
)

__all__ = [
    "TAG", "add_clip", "bind", "bind_clip_moved", "bind_delete", "bind_seek",
    "clear", "create", "get_clip_ids", "refresh", "set_playhead", "tick",
]

_editor = None
_last_project_id: int | None = None
_on_error = None


def apply_transition(kind):
    try:
        _editor.apply_transition(kind)
    except ValueError as exc:
        if _on_error:
            _on_error(str(exc))


def bind(editor, on_error=None) -> None:
    global _editor, _on_error
    _editor = editor
    _on_error = on_error
    from makitop.ui.panels import media as media_panel
    bind_seek(editor.seek)
    bind_delete(lambda clip: _bridge_delete(editor, clip))
    bind_split(editor.split_at_playhead)
    bind_duplicate(editor.duplicate_selected)
    bind_clip_drag_start(lambda: _bridge_drag_start(editor))
    bind_clip_resize_start(editor.push_undo)
    bind_undo(editor.undo)
    bind_redo(editor.redo)
    bind_copy(editor.copy_selected)
    bind_cut(editor.cut_selected)
    bind_paste(editor.paste_clip)
    bind_clip_moved(lambda clip: _bridge_drag(editor, clip))
    bind_track_reordered(lambda: _bridge_reorder(editor))
    bind_select(lambda clip: editor.select(clip.id if clip is not None else None))
    bind_zoom(editor.set_timeline_zoom)
    bind_get_dragging_media(media_panel.get_dragging_media)
    bind_media_drop(lambda media, start, row: _bridge_media_drop(editor, media, start, row))
    bind_close_gap(lambda clips, duration: editor.close_gap(clips, duration))
    from makitop.ui.panels import text_presets
    bind_get_dragging_text(text_presets.get_dragging_text)
    bind_text_drop(lambda kind, start, row: _bridge_text_drop(editor, kind, start, row))

    def key_action(method, *args):
        try:
            getattr(editor, method)(*args)
        except (ValueError, KeyError, StopIteration) as exc:
            if on_error:
                on_error(str(exc))
            refresh()

    def move_key(property, old_time, new_time):
        fps = editor.project.timeline.fps
        new_time = min(editor.selected.duration, round(new_time * fps) / fps)
        key_action("move_keyframe", property, old_time, new_time)

    def add_key(property, time):
        clip = editor.selected
        if clip is None:
            return
        fps = editor.project.timeline.fps
        time = min(clip.duration, max(0.0, round(time * fps) / fps))
        editor.playback.seek(clip.timeline_start + time)
        key_action("toggle_keyframe", property)

    bind_keyframes(
        lambda *args: key_action("select_keyframe", *args), move_key, add_key,
    )
    from makitop.ui.panels.properties import focus_junction
    bind_transition_actions(key_action, focus_junction)


def refresh() -> None:
    global _last_project_id
    if _editor is None:
        return
    project_id = id(_editor.project)
    is_new_project = project_id != _last_project_id
    model = _editor.project.timeline
    set_transition_controls(_editor.clip_transitions, _editor.transition_index)
    set_clips(model.clips, _editor.selected_id, _editor.selected_keyframe,
              model.transition_spans(),
              transition_inspect_mode=_editor.transition_inspect_mode)
    update_undo_redo_buttons(_editor.can_undo, _editor.can_redo)
    if is_new_project:
        _last_project_id = project_id
        fit_zoom()


def undo() -> None:
    if _editor is not None:
        _editor.undo()


def redo() -> None:
    if _editor is not None:
        _editor.redo()


def split_at_playhead() -> None:
    if _editor is not None:
        _editor.split_at_playhead()


def duplicate_selected() -> None:
    if _editor is not None:
        _editor.duplicate_selected()


def copy_selected() -> None:
    if _editor is not None:
        _editor.copy_selected()


def cut_selected() -> None:
    if _editor is not None:
        _editor.cut_selected()


def paste_clip() -> None:
    if _editor is not None:
        _editor.paste_clip()


def _bridge_delete(editor, clip) -> None:
    editor.push_undo()
    editor.project.timeline.remove_clip(clip.id)
    if editor.selected_id == clip.id:
        editor.selected_id = None
        editor.selected_keyframe = None
    editor._edited()


def _bridge_media_drop(editor, media, start: float, target_row: int) -> None:
    """Crée un clip à la position de drop et insère la nouvelle piste à target_row."""
    from makitop.ui.panels.timeline.panel import move_track_to
    try:
        clip = editor.add_media(media, start)
        rows = get_track_rows()
        source_row = next(i for i, row in enumerate(rows) if clip.id in row)
        clamped = min(max(source_row, target_row), len(rows) - 1)
        if clamped > source_row:
            move_track_to(source_row, clamped)
            _bridge_reorder(editor)
    except ValueError:
        pass


def _bridge_text_drop(editor, kind: str, start: float, target_row: int) -> None:
    from makitop.ui.panels.timeline.panel import move_track_to
    try:
        clip = editor.add_text(kind, start=start, new_track=True)
        rows = get_track_rows()
        source_row = next((i for i, row in enumerate(rows) if clip.id in row), None)
        if source_row is not None:
            clamped = min(max(source_row, target_row), len(rows) - 1)
            if clamped != source_row:
                move_track_to(source_row, clamped)
                _bridge_reorder(editor)
    except ValueError:
        pass


_drag_in_progress: bool = False


def _bridge_drag_start(editor) -> None:
    global _drag_in_progress
    editor.push_undo()
    _drag_in_progress = True


def _bridge_drag(editor, clip) -> None:
    global _drag_in_progress
    _drag_in_progress = False
    editor._edited()


def _bridge_reorder(editor) -> None:
    """Réordonnancement de pistes via ▲/▼ : met à jour track et l'ordre des clips."""
    global _drag_in_progress
    if not _drag_in_progress:
        editor.push_undo()
    _drag_in_progress = False
    track_rows = get_track_rows()  # list[list[str]], haut → bas
    id_to_clip = {c.id: c for c in editor.project.timeline.clips}
    for track, row_ids in enumerate(reversed(track_rows)):
        for cid in row_ids:
            if cid in id_to_clip:
                id_to_clip[cid].track = min(track, 99)
    # Synchroniser l'ordre de editor.project.timeline.clips
    all_ids = [cid for row in track_rows for cid in row]
    panel_set = set(all_ids)
    new_order = [id_to_clip[cid] for cid in all_ids if cid in id_to_clip]
    new_order += [c for c in editor.project.timeline.clips if c.id not in panel_set]
    editor.project.timeline.clips[:] = new_order
    editor._edited()
