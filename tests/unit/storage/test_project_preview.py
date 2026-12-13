from makitop.media.probe import probe
from makitop.model.project import Project
from makitop.model.timeline import ImageClip, MediaClip, TextClip, Timeline
from makitop.storage import project_preview
from makitop.storage.project_file import save


def test_duree_format_et_premier_visuel_du_montage(video_file, image_file, tmp_path):
    video, photo = probe(video_file), probe(image_file)
    path = tmp_path / "film.makitop"
    save(Project(canvas_format="9:16", media=[photo, video], timeline=Timeline(clips=[
        TextClip(0, 3, "Titre", track=5),
        MediaClip(1, video, 0.2, 0.8, track=1),
        ImageClip(1, photo, 6, track=0),  # même début, piste plus basse : c'est elle
    ])), path)

    preview = project_preview.read(path)
    assert preview.canvas_format == "9:16"
    assert preview.duration == 7
    assert (preview.cover.path, preview.cover_time) == (photo.path, 0.0)


def test_couverture_video_au_point_d_entree_du_clip(video_file, tmp_path):
    video = probe(video_file)
    path = tmp_path / "film.makitop"
    save(Project(media=[video], timeline=Timeline(clips=[MediaClip(0, video, 0.4, 0.9)])), path)
    preview = project_preview.read(path)
    assert preview.cover.path == video.path
    assert preview.cover_time == 0.4


def test_sans_clip_on_prend_le_premier_visuel_importe(image_file, tmp_path):
    photo = probe(image_file)
    path = tmp_path / "vide.makitop"
    save(Project(media=[photo]), path)
    preview = project_preview.read(path)
    assert preview.duration == 0
    assert preview.cover.path == photo.path


def test_projet_vide_sans_couverture(tmp_path):
    path = tmp_path / "vide.makitop"
    save(Project(), path)
    assert project_preview.read(path).cover is None


def test_projet_illisible(tmp_path):
    path = tmp_path / "casse.makitop"
    path.write_text("{", encoding="utf-8")
    assert project_preview.read(path) is None
    assert project_preview.read(tmp_path / "absent.makitop") is None
