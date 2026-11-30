from datetime import datetime
from pathlib import Path

import dearpygui.dearpygui as dpg
import pytest

from makitop.application.projects import ProjectSession
from makitop.model.media import Media, MediaKind
from makitop.storage.recent import RecentProject, RecentProjects
from makitop.ui import home, main_window, screens, title_bar
from makitop.ui.dialogs import project_file, unsaved_changes


@pytest.fixture
def context():
    dpg.create_context()
    yield
    dpg.destroy_context()


def _click(tag):
    dpg.get_item_callback(tag)(tag, None, None)


def _selectables() -> list[int]:
    found = []

    def walk(item):
        for children in dpg.get_item_children(item).values():
            for child in children:
                if dpg.get_item_type(child) == "mvAppItemType::mvSelectable":
                    found.append(child)
                walk(child)

    walk(home.LIST_TAG)
    return found


# --- Contenu de la page -----------------------------------------------------------------


def test_boutons_nouveau_et_ouvrir(context):
    calls = []
    home.create(on_new=lambda: calls.append("nouveau"), on_open=lambda: calls.append("ouvrir"))
    _click(home.NEW_BUTTON)
    _click(home.OPEN_BUTTON)
    assert calls == ["nouveau", "ouvrir"]


def test_logo_affiche_a_l_echelle(context, tmp_path, monkeypatch):
    from PIL import Image

    logo = tmp_path / "logo+titre.png"
    Image.new("RGBA", (400, 100), (255, 0, 0, 255)).save(logo)
    monkeypatch.setattr(home, "LOGO_TITLE", logo)
    home.create(on_new=lambda: None, on_open=lambda: None)
    assert not dpg.does_item_exist(home.TITLE_TAG)
    config = dpg.get_item_configuration(home.LOGO_TAG)
    # Hauteur fixe, proportions conservées (400 × 100 → 4 × la hauteur).
    assert (config["width"], config["height"]) == (4 * home._LOGO_HEIGHT, home._LOGO_HEIGHT)
    assert config["width"] <= home.SIDEBAR_WIDTH


def test_titre_texte_si_logo_absent(context, tmp_path, monkeypatch):
    monkeypatch.setattr(home, "LOGO_TITLE", tmp_path / "absent.png")
    home.create(on_new=lambda: None, on_open=lambda: None)
    assert not dpg.does_item_exist(home.LOGO_TAG)
    assert dpg.get_value(home.TITLE_TAG) == "Makitop"


def test_liste_vide(context):
    home.create(on_new=lambda: None, on_open=lambda: None)
    assert _selectables() == []
    texts = [dpg.get_value(i) for i in dpg.get_item_children(home.LIST_TAG, 1)]
    assert texts and texts[0].startswith("Aucun projet")


def test_liste_des_projets_et_clic(context):
    home.create(on_new=lambda: None, on_open=lambda: None)
    opened = []
    projects = [
        RecentProject(Path("C:/films/Vacances.makitop"), datetime(2026, 10, 7, 14, 30)),
        RecentProject(Path("C:/films/Mariage.makitop"), datetime(2026, 9, 1, 8, 0)),
    ]
    home.set_projects(projects, opened.append)

    rows = _selectables()
    assert [dpg.get_item_label(r) for r in rows] == ["Vacances", "Mariage"]
    _click(rows[1])
    assert opened == [Path("C:/films/Mariage.makitop")]

    home.set_projects(projects[:1], opened.append)  # la liste est remplacée, pas complétée
    assert len(_selectables()) == 1


_PROJECTS = [
    RecentProject(Path("C:/films/Vacances.makitop"), datetime(2026, 10, 7, 14, 30)),
    RecentProject(Path("C:/films/Mariage.makitop"), datetime(2026, 9, 1, 8, 0)),
    RecentProject(Path("C:/films/Marathon.makitop"), datetime(2026, 8, 1, 8, 0)),
]


def _labels():
    return [dpg.get_item_label(r) for r in _selectables()]


def test_recherche_filtre_par_nom(context):
    home.create(on_new=lambda: None, on_open=lambda: None)
    home.set_projects(_PROJECTS, lambda path: None)
    dpg.set_value(home.SEARCH_TAG, "  MAR ")
    dpg.get_item_callback(home.SEARCH_TAG)(home.SEARCH_TAG, None, None)
    assert _labels() == ["Mariage", "Marathon"]

    dpg.set_value(home.SEARCH_TAG, "zzz")
    dpg.get_item_callback(home.SEARCH_TAG)(home.SEARCH_TAG, None, None)
    assert _labels() == []
    texts = [dpg.get_value(i) for i in dpg.get_item_children(home.LIST_TAG, 1)]
    assert texts[0].startswith("Aucun projet ne correspond")


def test_grille_et_liste_affichent_les_memes_projets(context):
    home.create(on_new=lambda: None, on_open=lambda: None)
    home.set_projects(_PROJECTS, lambda path: None)
    in_grid = _labels()
    _click(home.LIST_BUTTON)
    assert _labels() == in_grid == ["Vacances", "Mariage", "Marathon"]
    _click(home.GRID_BUTTON)
    assert _labels() == in_grid


def test_la_grille_s_adapte_a_la_largeur(context):
    home.create(on_new=lambda: None, on_open=lambda: None)
    home.set_projects(_PROJECTS, lambda path: None)

    def rows():
        return [c for c in dpg.get_item_children(home.LIST_TAG, 1)
                if dpg.get_item_type(c) == "mvAppItemType::mvGroup"]

    home.resize(home.SIDEBAR_WIDTH + 4 * (home.CARD_W + 40), 800)
    assert len(rows()) == 1
    home.resize(home.SIDEBAR_WIDTH + home.CARD_W + 80, 800)
    assert len(rows()) == 3


def test_retirer_un_projet_de_la_liste(context):
    removed = []
    home.create(on_new=lambda: None, on_open=lambda: None, on_remove=removed.append)
    home.set_projects(_PROJECTS, lambda path: None)
    _click(f"{home.REMOVE_ITEM}_1")
    assert removed == [Path("C:/films/Mariage.makitop")]


def test_bouton_creer_si_aucun_projet(context):
    calls = []
    home.create(on_new=lambda: calls.append("nouveau"), on_open=lambda: None)
    _click(home.EMPTY_NEW_BUTTON)
    assert calls == ["nouveau"]


class _SyncExecutor:
    def submit(self, fn, *args):
        fn(*args)


def test_vignette_calculee_en_arriere_plan(context, image_file, tmp_path):
    from makitop.media.probe import probe
    from makitop.model.project import Project
    from makitop.model.timeline import ImageClip, Timeline
    from makitop.storage.project_file import save
    from makitop.ui import home_thumbnails

    photo = probe(image_file)
    path = tmp_path / "Film.makitop"
    save(Project(media=[photo], timeline=Timeline(clips=[ImageClip(0, photo, 65)])), path)

    home.create(on_new=lambda: None, on_open=lambda: None, executor=_SyncExecutor())
    home.set_projects([RecentProject(path, datetime(2026, 10, 7))], lambda p: None)
    assert home_thumbnails.get(path) is None  # calculée, mais pas encore prise en compte
    home.tick()
    thumbnail = home_thumbnails.get(path)
    assert dpg.does_item_exist(thumbnail.texture)
    assert (thumbnail.preview.duration, thumbnail.preview.canvas_format) == (65, "16:9")
    assert home.format_duration(thumbnail.preview.duration) == "01:05"


@pytest.mark.parametrize(
    ("seconds", "expected"), [(0, "00:00"), (59.6, "01:00"), (754, "12:34"), (3725, "1:02:05")]
)
def test_format_duree(seconds, expected):
    assert home.format_duration(seconds) == expected


@pytest.mark.parametrize(
    ("when", "expected"),
    [
        (None, "—"),
        (datetime(2026, 10, 7, 9, 5), "Aujourd'hui à 09:05"),
        (datetime(2026, 10, 6, 23, 59), "Hier à 23:59"),
        (datetime(2026, 10, 4, 12, 0), "Il y a 3 jours"),
        (datetime(2026, 9, 30, 12, 0), "30/09/2026"),
    ],
)
def test_format_derniere_utilisation(when, expected):
    assert home.format_last_used(when, now=datetime(2026, 10, 7, 16, 0)) == expected


# --- Passage accueil <-> éditeur --------------------------------------------------------


@pytest.fixture
def app(context, tmp_path):
    """Assemblage minimal : accueil, éditeur et session, branchés comme dans app.py."""
    session = ProjectSession(RecentProjects(tmp_path / "recent.json"))
    main_window.build()
    home.create(on_new=project_file.new_project, on_open=project_file.open_dialog)
    project_file.create(session)
    session.on_project_changed(lambda project: screens.show_editor())
    screens.show_home()
    return session


def test_accueil_affiche_au_lancement(app):
    assert screens.home_shown()
    assert not dpg.is_item_shown(main_window.ROOT)
    assert dpg.is_item_shown(title_bar.TAG)
    assert not dpg.is_item_shown(title_bar.MENUS_GROUP)  # pas de menus sur l'accueil


def test_nouveau_projet_ouvre_l_editeur(app):
    _click(home.NEW_BUTTON)
    assert not screens.home_shown()
    assert dpg.is_item_shown(main_window.ROOT)
    assert dpg.is_item_shown(title_bar.MENUS_GROUP)


def test_ouvrir_un_projet_de_la_liste_ouvre_l_editeur(app, tmp_path):
    app.save_as(tmp_path / "Film")
    screens.show_home()
    home.set_projects(app.recent.entries(), project_file.open_path)

    _click(_selectables()[0])
    assert not screens.home_shown()
    assert app.path == tmp_path / "Film.makitop"


def test_projet_illisible_reste_sur_l_accueil(app, tmp_path):
    (tmp_path / "casse.makitop").write_text("{", encoding="utf-8")
    project_file.open_path(tmp_path / "casse.makitop")
    assert screens.home_shown()


def test_fermer_le_projet_revient_a_l_accueil(app, tmp_path):
    _click(home.NEW_BUTTON)
    project_file.close_project(screens.show_home)
    assert screens.home_shown()


def test_fermer_un_projet_modifie_demande_confirmation(app, tmp_path):
    _click(home.NEW_BUTTON)
    app.project.add_media(Media(path=tmp_path / "a.png", kind=MediaKind.IMAGE))
    app.mark_dirty()

    project_file.close_project(screens.show_home)
    assert dpg.is_item_shown(unsaved_changes.TAG)
    assert not screens.home_shown()

    _click(unsaved_changes.DISCARD_BUTTON)
    assert screens.home_shown()
    assert app.project.media == []
