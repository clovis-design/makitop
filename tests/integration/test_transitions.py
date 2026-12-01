from dataclasses import replace

import av
import dearpygui.dearpygui as dpg
import numpy as np
import pytest
from PIL import Image

from makitop.application.composition import CompositionEditor
from makitop.application.projects import ProjectSession
from makitop.application.timeline_playback import TimelinePlaybackController
from makitop.engine.audio import SAMPLE_RATE, TimelineAudioRenderer
from makitop.engine.timeline import TimelineRenderer
from makitop.engine.transitions import XFadeStream, blend, is_available
from makitop.export.mp4 import ExportSettings, export_mp4
from makitop.media.probe import probe
from makitop.model.composition import Transform
from makitop.model.media import MediaKind
from makitop.model.project import Project
from makitop.model.timeline import ImageClip, MediaClip, TextClip, Timeline
from makitop.model.transitions import CATALOG, Transition
from makitop.storage.project_file import load, save
from makitop.storage.recent import RecentProjects
from makitop.ui import main_window
from makitop.ui.panels import properties, sidebar, timeline, transitions
from makitop.ui.panels.timeline import panel


@pytest.mark.parametrize("kind", CATALOG)
def test_catalog_preset_produces_a_thumbnail_and_preserves_endpoints(kind):
    if not is_available(kind):
        pytest.skip("Préréglage absent de cette version de FFmpeg.")
    assert np.isfinite(transitions.thumbnail(kind)).all()
    a = np.full((24, 32, 4), (255, 0, 0, 255), np.uint8)
    b = np.full_like(a, 255)
    b[..., :3] = (0, 0, 255)
    a[4:16, 2:10, :3] = (45, 155, 180)
    b[8:19, 18:25, :3] = (50, 145, 170)
    np.testing.assert_array_equal(blend(a, b, kind, 0), a)
    np.testing.assert_array_equal(blend(a, b, kind, 1), b)
    phases = [blend(a, b, kind, p) for p in (0.2, 0.45, 0.7)]
    assert all(frame.shape == a.shape and frame.dtype == np.uint8 for frame in phases)
    assert any(not np.array_equal(frame, a) and not np.array_equal(frame, b)
               for frame in phases)


def _image(tmp_path, name, color):
    path = tmp_path / name
    Image.new("RGB", (64, 36), color).save(path)
    return probe(path)


@pytest.mark.parametrize("kind", ["circleopen", "dissolve", "zoomin"])
def test_stream_keeps_current_frames_and_phase_when_seeking(kind):
    if not is_available(kind):
        pytest.skip("Préréglage absent de cette version de FFmpeg.")
    stream = XFadeStream()
    rng = np.random.default_rng(3)
    for p in (.09, .13, .33, .89, .15, .15, .46):
        a, b = rng.integers(0, 256, (2, 97, 133, 4), dtype=np.uint8)
        np.testing.assert_array_equal(blend(a, b, kind, p, stream=stream), blend(a, b, kind, p))


def test_xfade_preserves_rgba_channel_order_on_unaligned_frames():
    if not is_available("diagtl"):
        pytest.skip("Préréglage absent de cette version de FFmpeg.")
    a = np.full((35, 133, 4), (177, 98, 11, 210), np.uint8)
    b = np.full_like(a, (0, 37, 99, 141))
    middle = blend(a, b, "diagtl", .5)
    for color in (a[0, 0], b[0, 0]):
        assert np.any(np.all(np.abs(middle.astype(int) - color) <= 1, axis=2))


@pytest.mark.parametrize("kind,value", [("fadeblack", 0), ("fadewhite", 255)])
def test_dip_reaches_its_color_without_covering_transparent_margins(kind, value):
    a = np.zeros((24, 32, 4), np.uint8)
    b = a.copy()
    a[:, 4:24] = (255, 30, 10, 255)
    b[:, 4:24] = (10, 30, 255, 255)
    middle = blend(a, b, kind, .5)
    assert middle[10, 16].tolist() == [value, value, value, 255]
    assert middle[10, 0].tolist() == [0, 0, 0, 0]


def test_cut_uses_moving_source_frames_instead_of_holding_first_frame(video_file):
    media = probe(video_file)
    a, b = MediaClip(0, media, 0, .4), MediaClip(.4, media, 0, .5)
    model = Timeline([a, b], fps=10, transitions=(Transition(a.id, b.id, "wipeleft", .4),))
    span, = model.transition_spans()
    assert (span.start, span.end) == pytest.approx((.4, .8))
    renderer = TimelineRenderer(64, 48)
    try:
        frames = [renderer.render(Project(timeline=model), i) for i in (5, 6, 7)]
        # Les deux côtés du balayage avancent au lieu de répéter l'image de coupe.
        for x in (0, 63):
            values = [int(frame[24, x, 0]) for frame in frames]
            assert min(np.diff(values)) > 10
    finally:
        renderer.close()


def test_transition_catalog_applies_edits_and_removes_a_transition(tmp_path, monkeypatch):
    dpg.create_context()
    playback = TimelinePlaybackController()
    editor = CompositionEditor(ProjectSession(RecentProjects(tmp_path / "recent.json")), playback)
    errors = []
    monkeypatch.setattr(dpg, "get_text_size", lambda text: (len(text) * 8, 16))
    try:
        main_window.build()
        properties.bind(editor, errors.append)
        timeline.bind(editor, errors.append)
        transitions.bind(timeline.apply_transition)
        editor.on_refresh = lambda: (properties.refresh(), timeline.refresh())
        assert not dpg.does_item_exist(transitions.FILTER)
        sidebar.select("transitions")
        assert dpg.does_item_exist(transitions.FILTER)
        assert sum(dpg.does_item_exist(transitions.button_tag(kind)) for kind in CATALOG) == sum(
            is_available(kind) for kind in CATALOG
        )

        a = editor.add_media(_image(tmp_path, "red.png", "red"), 0)
        b = editor.add_media(_image(tmp_path, "blue.png", "blue"), a.timeline_end)
        dpg.get_item_callback(transitions.button_tag("fade"))(None, None, "fade")
        assert editor.selected_transition == Transition(a.id, b.id, "fade")
        assert editor.project.timeline.duration == 10
        assert not dpg.does_item_exist("clip_tab_transition")
        assert dpg.does_item_exist(f"timeline_transition_{b.id}")
        dpg.get_item_callback(transitions.button_tag("slideleft"))(None, None, "slideleft")
        assert [t.kind for t in editor.clip_transitions] == ["fade", "slideleft"]
        labels = dpg.get_item_user_data("clip_transition_name")
        assert dpg.get_value("clip_transition_name") == labels[1]
        dpg.get_item_callback("clip_transition_name")(None, labels[0], labels)
        assert editor.selected_transition.kind == "fade"
        dpg.get_item_callback("clip_transition_down")()
        assert [t.kind for t in editor.clip_transitions] == ["slideleft", "fade"]
        editor.set_transition_sides(.1, .15)
        assert [t.duration for t in editor.clip_transitions] == [.8, .25]
        dpg.get_item_callback("clip_transition_remove")()
        assert [t.kind for t in editor.clip_transitions] == ["slideleft"]
        assert dpg.does_item_exist(f"timeline_transition_{b.id}")
        timeline.undo()
        assert editor.selected_transition.kind == "fade"
        timeline.undo()
        timeline.undo()
        assert editor.selected_transition.kind == "fade"
        # Annuler l'ajout de la deuxième transition restaure le premier fondu seul.
        timeline.undo()
        assert editor.clip_transitions == (Transition(a.id, b.id, "fade"),)
        editor.set_transition_sides(.15, .25)
        assert editor.selected_transition.duration == pytest.approx(0.4)
        assert dpg.get_value("clip_transition_info") == "Sortant : 0.15 s   ·   Entrant : 0.25 s"
        dpg.get_item_callback("clip_transition_remove")()
        assert not editor.project.timeline.transitions
        assert not dpg.is_item_shown("timeline_transition_controls")
        assert not dpg.does_item_exist(f"timeline_transition_{b.id}")
        timeline.undo()
        assert editor.selected_transition.duration == pytest.approx(0.4)
        assert dpg.does_item_exist(f"timeline_transition_{b.id}")
        timeline.undo()
        assert editor.selected_transition.duration == pytest.approx(0.8)
        timeline.undo()
        assert not editor.project.timeline.transitions
        timeline.redo()
        assert editor.selected_transition == Transition(a.id, b.id, "fade")
        timeline.redo()
        timeline.redo()
        assert not editor.project.timeline.transitions
        assert not dpg.does_item_exist(f"timeline_transition_{b.id}")
        editor.update_clip(b.id, timeline_start=6)
        dpg.get_item_callback(transitions.button_tag("fade"))(None, None, "fade")
        assert errors and not editor.project.timeline.transitions
    finally:
        transitions.bind(None)
        playback.close()
        dpg.destroy_context()


@pytest.mark.parametrize("track", [0, 1])
def test_drag_each_transition_bar_in_its_clip_row(tmp_path, monkeypatch, track):
    dpg.create_context()
    playback = TimelinePlaybackController()
    editor = CompositionEditor(ProjectSession(RecentProjects(tmp_path / "recent.json")), playback)
    monkeypatch.setattr(dpg, "get_text_size", lambda text: (len(text) * 8, 16))
    try:
        main_window.build()
        timeline.bind(editor)
        properties.bind(editor, None)
        editor.on_refresh = lambda: (properties.refresh(), timeline.refresh())
        a = editor.add_media(_image(tmp_path, "out.png", "red"), 0)
        b = editor.add_media(_image(tmp_path, "in.png", "blue"), a.timeline_end)
        editor.update_clip(b.id, track=track)
        editor.apply_transition("fade")
        monkeypatch.setattr(panel, "_pending_fit_zoom", False)
        monkeypatch.setattr(panel, "_px_per_sec", 100)
        monkeypatch.setattr(dpg, "is_item_hovered", lambda tag: tag == panel._DRAWLIST_TAG)
        get_state = dpg.get_item_state
        monkeypatch.setattr(dpg, "get_item_state", lambda tag: (
            {"rect_min": (10, 20), "rect_size": (1000, 300)} if tag == panel._DRAWLIST_TAG
            else get_state(tag)))
        mouse = [0, 0]
        down = False
        monkeypatch.setattr(dpg, "get_mouse_pos", lambda **_: mouse)
        monkeypatch.setattr(dpg, "is_mouse_button_down", lambda _: down)
        # La moitié sortante sélectionne le clip d'arrivée et affiche le milieu
        # de la transition, même si la tête de lecture était ailleurs.
        editor.select(a.id)
        editor.seek(1)
        span, = panel._transition_spans
        _, _, top, (join, inside) = next(panel._transition_pieces(span, .4, .4))
        mouse[:] = [(join + inside) / 2 + 10, top + 30]
        down = True
        panel.tick()
        down = False
        panel.tick()
        assert editor.selected_id == b.id
        assert playback.current_time() == pytest.approx(5)
        assert dpg.is_item_shown("junction_properties")
        assert dpg.get_value("junction_title") == "Transition : Fondu enchaîné"
        for side, dx in (("left", -10), ("right", 110)):
            span, = panel._transition_spans
            halves = list(panel._transition_pieces(span, *panel._transition_lengths(span)))
            assert (halves[0][2] == halves[1][2]) == (track == 0)
            _, x, y, (_, inside) = next(piece for piece in halves if piece[0] == side)
            name = f"timeline_transition_{b.id}_range_{side}"
            fog = dpg.get_item_configuration(f"{name}_fog")
            assert (fog["pmin"][0], fog["pmax"][0]) == pytest.approx(sorted((x, inside)))
            assert fog["uv_min"][0] == (0 if side == "left" else 1)
            mouse[:] = [x + 10, y + 30]
            panel.tick()
            assert panel.transition_pointer() == ("resize", 0)
            down = True
            panel.tick()
            mouse[0] -= 5 if dx > 0 else -5
            panel.tick()
            fog = dpg.get_item_configuration("timeline_transition_drag_fog")
            assert fog["pmax"][0] - fog["pmin"][0] == pytest.approx(abs(x - inside) - 5)
            assert not dpg.is_item_shown(name)
            mouse[0] = x + 10 + dx
            panel.tick()
            assert panel.transition_pointer() == ("resize", 0)
            down = False
            panel.tick()
            assert dpg.is_item_shown(name)
            assert not dpg.does_item_exist("timeline_transition_drag_fog")
        span, = editor.project.timeline.transition_spans()
        assert (span.start, span.end) == pytest.approx((4.5, 6.5))
        assert editor.selected_transition.before == .5
        assert editor.selected_transition.duration == 2
        assert [c.timeline_start for c in editor.project.timeline.clips] == [0, 5]
        editor.project.media.extend([a.media, b.media])
        path = tmp_path / "sides.makitop"
        save(editor.project, path)
        assert load(path).timeline.transitions == editor.project.timeline.transitions
        editor.undo()
        assert editor.selected_transition.duration == pytest.approx(.9)
    finally:
        playback.close()
        dpg.destroy_context()


def test_round_trip_and_export_use_same_transition_without_moving_cuts(tmp_path):
    red = _image(tmp_path, "red.png", "red")
    blue = _image(tmp_path, "blue.png", "blue")
    a, b = ImageClip(0, red, 0.5), ImageClip(0.5, blue, 0.5, track=1)
    transition = Transition(a.id, b.id, "fade", 0.4)
    project = Project(media=[red, blue],
                      timeline=Timeline([a, b], fps=10, transitions=(transition,)))
    path = tmp_path / "transition.makitop"
    save(project, path)
    project = load(path)
    assert project.timeline.transitions == (transition,)
    assert project.timeline.duration == 1
    renderer = TimelineRenderer(64, 36)
    try:
        # Rendu dans le désordre, comme un seek dans le lecteur.
        assert renderer.render(project, 9)[18, 32].tolist() == [0, 0, 255]
        assert renderer.render(project, 5)[18, 32].tolist() == [128, 0, 128]
        assert renderer.render(project, 2)[18, 32].tolist() == [255, 0, 0]
    finally:
        renderer.close()
    result = export_mp4(project, tmp_path / "transition.mp4", settings=ExportSettings(height=360))
    with av.open(str(result)) as container:
        frames = [frame.to_ndarray(format="rgb24")[180, 320] for frame in container.decode(video=0)]
    assert len(frames) == 10
    assert frames[5] == pytest.approx([128, 0, 128], abs=6)
    project.timeline.remove_clip(a.id)
    assert not project.timeline.transitions


def test_overlap_switches_to_incoming_even_if_outgoing_is_higher(tmp_path):
    red = _image(tmp_path, "red.png", "red")
    blue = _image(tmp_path, "blue.png", "blue")
    a, b = ImageClip(0, red, 3, track=2), ImageClip(1, blue, 4, track=0)
    timeline_model = Timeline([a, b], fps=10, transitions=(Transition(a.id, b.id, "fade", 0.4),))
    renderer = TimelineRenderer(64, 36)
    try:
        frame = renderer.render(Project(timeline=timeline_model), 15)
        assert frame[18, 32].tolist() == [0, 0, 255]
    finally:
        renderer.close()


def test_stack_save_preview_and_export(tmp_path):
    red, blue = _image(tmp_path, "a.png", "red"), _image(tmp_path, "b.png", "blue")
    a, b = ImageClip(0, red, 1), ImageClip(1, blue, 1)
    wipe = Transition(a.id, b.id, "wipeleft", 1)
    fade = Transition(a.id, b.id, "fade", .5)
    project = Project(media=[red, blue], timeline=Timeline([a, b], 8, (wipe, fade)))
    path = tmp_path / "stack.makitop"
    save(project, path)
    project = load(path)
    assert project.timeline.transitions == (wipe, fade)
    span, = project.timeline.transition_spans()
    assert (span.start, span.end) == (.5, 1.5)
    renderer = TimelineRenderer(64, 36)
    try:
        # À 1,25 s : le balayage révèle la droite, le fondu est à mi-parcours.
        frame = renderer.render(project, 10)
        assert frame[18, 2].tolist() == [128, 0, 128]
        assert frame[18, 60].tolist() == [0, 0, 255]
        assert renderer.render(project, 6)[18, 2].tolist() == [255, 0, 0]
    finally:
        renderer.close()
    result = export_mp4(project, tmp_path / "stack.mp4", settings=ExportSettings(height=360))
    with av.open(str(result)) as container:
        midpoint = next(f for i, f in enumerate(container.decode(video=0)) if i == 10)
        rgb = midpoint.to_ndarray(format="rgb24")
        assert rgb[180, 20] == pytest.approx([128, 0, 128], abs=6)
        assert rgb[180, 600] == pytest.approx([0, 0, 255], abs=6)


def test_transition_preserves_text_overlay_and_handles_rotated_stretched_layer(tmp_path):
    red = _image(tmp_path, "red.png", "red")
    blue = _image(tmp_path, "blue.png", "blue")
    a = ImageClip(0, red, 1, transform=Transform(rotation=90, stretch=True))
    b = ImageClip(1, blue, 1)
    title = TextClip(0, 2, "Titre", track=3)
    model = Timeline([a, b, title], fps=10, transitions=(Transition(a.id, b.id, "fade"),))
    renderer = TimelineRenderer(320, 180)
    try:
        frame = renderer.render(Project(timeline=model), 10)
        assert (frame[..., 1] > 180).any()  # Le titre blanc reste visible.
        assert frame[25, 160] == pytest.approx([128, 0, 128], abs=1)
        assert frame[25, 30] == pytest.approx([0, 0, 128], abs=1)
    finally:
        renderer.close()


@pytest.mark.parametrize("speed", [1.0, 2.0])
def test_audio_crossfade_blends_source_handles(tmp_path, speed):
    path = tmp_path / "stereo.wav"
    signal = np.zeros((2, SAMPLE_RATE * 2), dtype=np.float32)
    signal[0, :SAMPLE_RATE] = 0.5
    signal[1, SAMPLE_RATE:] = 0.5
    with av.open(str(path), "w") as container:
        stream = container.add_stream("pcm_f32le", rate=SAMPLE_RATE)
        stream.layout = "stereo"
        frame = av.AudioFrame.from_ndarray(signal, format="fltp", layout="stereo")
        frame.sample_rate = SAMPLE_RATE
        container.mux(stream.encode(frame))
        container.mux(stream.encode(None))
    media = replace(probe(path), kind=MediaKind.VIDEO)
    a = MediaClip(0, media, 0.2, 0.7, speed=speed)
    b = MediaClip(a.timeline_end, media, 1.3, 1.8, speed=speed)
    project = Project(timeline=Timeline([a, b], transitions=(
        Transition(a.id, b.id, "fade", 0.4 / speed),
        Transition(a.id, b.id, "slideleft", 0.2 / speed),
    )))
    renderer = TimelineAudioRenderer()
    try:
        signal = renderer.render(project, 0, SAMPLE_RATE)
        assert signal[int(0.2 * SAMPLE_RATE / speed)] == pytest.approx([0.5, 0])
        assert signal[int(0.5 * SAMPLE_RATE / speed)] == pytest.approx([0.25, 0.25])
        assert signal[int(0.8 * SAMPLE_RATE / speed)] == pytest.approx([0, 0.5])
    finally:
        renderer.close()
