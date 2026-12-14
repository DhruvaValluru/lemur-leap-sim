"""Tests for leapsim.simvideo (SPEC M8). Committed files only; no data/, no network, no ffmpeg needed."""

import socket

import pytest

from leapsim import analyze, reference, simvideo

SIGNATURES = {
    "ffmpeg_path": [],
    "build_scene": ["c", "table", "user_row", "n_frames"],
    "make_video": ["out_path", "c", "table", "user_row", "n_frames", "mp4"],
    "save_stills": ["out_dir", "count", "c", "table", "user_row", "n_frames"],
    "main": [],
}
USER_CSV = "name,mass_kg,L1_mm,L2_mm,L3_mm\nMy $big$ <b>sifaka</b>,6.0,200,190,80\n"


def test_simvideo_imports_and_signatures(check):
    check("simvideo", SIGNATURES)


@pytest.fixture(scope="module")
def gifs(tmp_path_factory):
    out = tmp_path_factory.mktemp("sim")
    a = simvideo.make_video(out / "a.gif", n_frames=14, mp4=False)
    b = simvideo.make_video(out / "b.gif", n_frames=14, mp4=False)
    return a, b


def test_gif_written_with_frames(gifs):
    from PIL import Image

    a, _ = gifs
    assert a.is_file() and a.stat().st_size < 10 * 1024 * 1024
    with Image.open(a) as im:
        assert im.format == "GIF" and im.n_frames > 1
        assert im.size[0] == round(simvideo.FIG_W * simvideo.DPI)
        first = im.convert("RGB").tobytes()
        im.seek(im.n_frames - 1)
        assert im.convert("RGB").tobytes() != first      # it moves
    assert not a.with_suffix(".mp4").exists()


def test_gif_is_deterministic(gifs):
    a, b = gifs
    assert a.read_bytes() == b.read_bytes()


def test_scene_numbers_are_the_reference_numbers():
    scene = simvideo.build_scene(n_frames=30)
    ref = reference.reference_leap()
    assert len(scene["times"]) == 30 and scene["times"][0] == 0.0
    assert [a["model"] for a in scene["actors"]] == list(simvideo.DRAW_ORDER)
    assert {a["who"] for a in scene["actors"]} == {"reference"}
    for a in scene["actors"]:
        m = ref["models"][a["model"]]
        assert a["range_m"] == pytest.approx(m["max_range_m"], rel=1e-12)
        assert a["k"] == m["k"]
        hip = a["points"]["hip"]
        assert hip[-1][0] == pytest.approx(m["max_range_m"], abs=1e-9)    # x = 0 is the hip at take-off
        assert all(y >= -1e-12 for pts in a["points"].values() for _, y in pts)
    assert scene["t_max"] == pytest.approx(max(m["pushoff_time_s"] + m["flight_time_s"] for m in ref["models"].values()))


def test_caption_states_the_assumptions_from_data():
    scene = simvideo.build_scene(n_frames=5)
    text = " ".join(scene["caption"])
    ref = reference.reference_leap()
    for word in ("ONE measured", "LCAT_6848", "not a population average", "c = 0.40 is an ASSUMPTION",
                 f"k = {ref['force']['k']:g} body weights", "VERTICAL PEAK", "RUNNING", "MEAN", "STANDING",
                 "not a measurement", "ILLUSTRATION ONLY", "not believable", f"{ref['animal']['mass_kg']:g} kg",
                 "Lemur catta (n=3) and Eulemur fulvus (n=3) together"):
        assert word in text, word
    assert "c = 0.35 is an ASSUMPTION" in " ".join(simvideo.build_scene(c=0.35, n_frames=5)["caption"])


def test_user_row_is_drawn_beside_the_reference(tmp_path):
    from PIL import Image

    row = analyze.analyze_source(USER_CSV)["rows"][0]
    scene = simvideo.build_scene(user_row=row, n_frames=10)
    assert [a["who"] for a in scene["actors"]] == ["reference"] * 3 + ["user"] * 3
    assert scene["user_name"] == r"My \$big\$ <b>sifaka</b>"          # no mathtext, kept as text
    for a in scene["actors"][3:]:
        assert a["range_m"] == pytest.approx(row["models"][a["model"]]["max_range_m"], rel=1e-12)
    gif = simvideo.make_video(tmp_path / "u.gif", user_row=row, n_frames=10, mp4=False)
    with Image.open(gif) as im:
        assert im.n_frames > 1


def test_stills(tmp_path):
    paths = simvideo.save_stills(tmp_path / "stills", count=3, n_frames=12)
    assert len(paths) == 3
    assert all(p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" for p in paths)


def test_mp4_only_with_an_existing_ffmpeg(tmp_path, monkeypatch):
    monkeypatch.setattr(simvideo.shutil, "which", lambda name: None)
    assert simvideo.ffmpeg_path() is None
    with pytest.raises(RuntimeError, match="no ffmpeg binary"):
        simvideo.make_video(tmp_path / "x.gif", n_frames=4, mp4=True)
    gif = simvideo.make_video(tmp_path / "y.gif", n_frames=4)        # default: GIF only, no error
    assert gif.is_file() and not gif.with_suffix(".mp4").exists()


def test_no_network(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("simvideo tried to open a network socket")

    monkeypatch.setattr(socket, "socket", refuse)
    assert simvideo.make_video(tmp_path / "n.gif", n_frames=4, mp4=False).is_file()


def test_caption_says_diagram_and_not_a_maximum_force():
    text = " ".join(simvideo.build_scene(n_frames=5)["caption"])
    for word in ("stick diagram", "not a realistic lemur body", "not an anatomical crouch", "submaximal lab jumps",
                 "not the animal's maximum force", "can leap farther"):
        assert word in text, word


def test_mp4_branches_without_a_real_ffmpeg(tmp_path, monkeypatch, capsys):
    """The .mp4 branch logic, exercised with a path that is not a working ffmpeg.

    This does NOT show that a real ffmpeg produces a playable file; that path is unverified
    on a machine without ffmpeg.
    """
    fake = tmp_path / "ffmpeg"
    fake.write_text("not a program")
    monkeypatch.setattr(simvideo, "ffmpeg_path", lambda: str(fake))
    monkeypatch.setitem(__import__("matplotlib").rcParams, "animation.ffmpeg_path", str(fake))
    gif = simvideo.make_video(tmp_path / "a.gif", n_frames=4)            # default: tries, fails, GIF still complete
    assert gif.is_file() and gif.read_bytes()[:6] in (b"GIF87a", b"GIF89a")
    assert "mp4 not written" in capsys.readouterr().err
    mp4 = gif.with_suffix(".mp4")
    assert not mp4.exists() or mp4.stat().st_size == 0
    with pytest.raises(Exception):                                       # mp4=True: the failure is not hidden
        simvideo.make_video(tmp_path / "b.gif", n_frames=4, mp4=True)
    gif = simvideo.make_video(tmp_path / "c.gif", n_frames=4, mp4=False)  # mp4=False: never tried
    assert gif.is_file() and not gif.with_suffix(".mp4").exists() and capsys.readouterr().err == ""
    monkeypatch.setattr(simvideo, "ffmpeg_path", lambda: None)
    gif = simvideo.make_video(tmp_path / "d.gif", n_frames=4)
    assert gif.is_file() and not gif.with_suffix(".mp4").exists()
