"""Demande « Enregistrer les modifications ? » avant de quitter ou de changer de projet."""

from collections.abc import Callable

import dearpygui.dearpygui as dpg

from makitop.application.projects import ProjectSession
from makitop.ui.dialogs import center_window
from makitop.ui.scale import px

TAG = "unsaved_changes_window"
TEXT_TAG = "unsaved_changes_text"
SAVE_BUTTON = "unsaved_changes_save"
DISCARD_BUTTON = "unsaved_changes_discard"
CANCEL_BUTTON = "unsaved_changes_cancel"
WIDTH = px(460)
HEIGHT = px(120)

# save(then) enregistre le projet (en demandant un emplacement si besoin) puis appelle then.
SaveThen = Callable[[Callable[[], None]], None]

_session: ProjectSession | None = None
_save: SaveThen | None = None
_pending: Callable[[], None] | None = None
_pending_frames: int = 0  # affichage différé pour éviter la fermeture immédiate par DPG


def create(session: ProjectSession, save: SaveThen) -> None:
    global _session, _save
    _session, _save = session, save
    # modal=True mais affiché avec un délai d'1 frame : ouvrir une modale pendant la
    # fermeture d'un menu la referme aussitôt dans Dear PyGui.
    with dpg.window(
        tag=TAG,
        label="Modifications non enregistrées",
        show=False,
        no_collapse=True,
        autosize=True,
        modal=True,
        on_close=_cancel,
    ):
        dpg.add_text("", tag=TEXT_TAG, wrap=WIDTH - px(20))
        dpg.add_spacer(height=px(4))
        with dpg.group(horizontal=True):
            dpg.add_button(tag=SAVE_BUTTON, label="Enregistrer", callback=_on_save)
            dpg.add_button(tag=DISCARD_BUTTON, label="Ne pas enregistrer", callback=_on_discard)
            dpg.add_button(tag=CANCEL_BUTTON, label="Annuler", callback=_cancel)


def confirm(then: Callable[[], None]) -> None:
    """Appelle `then` tout de suite si rien n'est à enregistrer ; sinon demande d'abord."""
    global _pending, _pending_frames
    if _session is None or not _session.dirty:
        then()
        return
    _pending = then
    dpg.set_value(
        TEXT_TAG,
        f"Enregistrer les modifications de « {_session.project.name} » ?\n"
        "Sinon, elles seront perdues.",
    )
    _pending_frames = 2  # afficher après fermeture du menu (évite la refermeture immédiate)


def blocks_editor() -> bool:
    return _pending_frames > 0 or (_pending is not None and dpg.is_item_shown(TAG))


def tick() -> None:
    global _pending_frames
    if _pending_frames > 0:
        _pending_frames -= 1
        if _pending_frames == 0:
            center_window(TAG, WIDTH, HEIGHT)
            dpg.show_item(TAG)
            dpg.focus_item(TAG)


def _take_pending() -> Callable[[], None] | None:
    global _pending
    dpg.hide_item(TAG)
    pending, _pending = _pending, None
    return pending


def _on_save(*_) -> None:
    pending = _take_pending()
    if pending is not None and _save is not None:
        _save(pending)


def _on_discard(*_) -> None:
    pending = _take_pending()
    if pending is not None:
        pending()


def _cancel(*_) -> None:
    _take_pending()
