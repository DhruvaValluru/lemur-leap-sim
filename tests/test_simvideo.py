"""Tests for leapsim.simvideo (SPEC M8). Committed files only; no data/, no network.

The GIF tests need nothing extra. The real .mp4 test needs the optional extra "video"
(imageio-ffmpeg) and is skipped without it.
"""

import math
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from leapsim import analyze, lemur, reference, simvideo

SIGNATURES = {
    "ffmpeg_path": [],
    "clip_timeline": ["t_push_max", "t_max"],
    "clip_time": ["timeline", "s"],
    "actor_leap": ["actor"],
    "actor_drawing": ["actor"],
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
        assert im.size[0] == round(simvideo.FIG_W * simvideo.DPI) == 1280
        assert im.size[0] % 2 == 0 and im.size[1] % 2 == 0          # H.264 needs even sizes
        assert im.n_frames == 14
        assert im.info["duration"] >= 600                           # the crouch is held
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
        m = ref["max_estimate"]["central"] if a["model"] == reference.MAX_ESTIMATE else ref["models"][a["model"]]
        assert a["range_m"] == pytest.approx(m["max_range_m"], rel=1e-12)
        assert a["k"] == m["k"]
        assert a["takeoff_s"] == pytest.approx(m["pushoff_time_s"], rel=1e-12)
        assert a["landing_s"] == pytest.approx(m["pushoff_time_s"] + m["flight_time_s"], rel=1e-12)
        leap = simvideo.actor_leap(a)
        x0 = leap.hip_takeoff_xy[0]
        # x = 0 is the hip at take-off, and the hip lands exactly at the range
        assert lemur.pose(leap, a["landing_s"])["hip"][0] - x0 == pytest.approx(m["max_range_m"], abs=1e-9)
        assert lemur.pose(leap, a["takeoff_s"])["hip"][0] - x0 == 0.0
        assert all(y >= -1e-12 for pts in a["points"].values() for _, y in pts)
        assert all(len(pts) == 30 for pts in a["points"].values())
        assert a["coat"] == "ringtail" and a["tier"] == "anatomical" and a["settle"] is True
        # the main leap (since M9 the maximum estimate) is drawn in full and untinted
        assert a["main"] is (a["model"] == reference.MAX_ESTIMATE)
        assert a["detail"] == ("full" if a["main"] else "lite")
        assert a["tint"] == (None if a["main"] else a["colour"])
        assert a["end_s"] == pytest.approx(a["landing_s"] + lemur.SETTLE_S)
    # the clip ends when the last animal has settled; the model's last landing is t_max minus the settle
    assert scene["t_max"] == max(a["end_s"] for a in scene["actors"]) == scene["times"][-1]
    assert scene["t_max"] - lemur.SETTLE_S == pytest.approx(
        max(m["pushoff_time_s"] + m["flight_time_s"] for m in ref["models"].values()))


def test_clip_timeline_slows_the_pushoff_and_shows_the_flight_in_real_time():
    scene = simvideo.build_scene()
    tl = scene["timeline"]
    assert tl["push_fraction"] == simvideo.PUSH_FRACTION == 0.30 and tl["fps"] == simvideo.FPS == 30
    assert tl["t_push_max_s"] == max(a["takeoff_s"] for a in scene["actors"])
    assert tl["t_max_s"] == max(a["end_s"] for a in scene["actors"])
    # flight piece: (1 - 0.30) of the clip shows t_push_max .. t_max in real time
    assert (1 - 0.30) * tl["duration_s"] == pytest.approx(tl["t_max_s"] - tl["t_push_max_s"], rel=1e-12)
    # push-off piece: 0.30 of the clip shows 0 .. t_push_max, so it is slowed by this factor
    assert tl["pushoff_slowdown"] == pytest.approx(0.30 * tl["duration_s"] / tl["t_push_max_s"], rel=1e-12)
    assert tl["pushoff_slowdown"] > 1.0
    assert simvideo.clip_time(tl, 0.0) == 0.0 and simvideo.clip_time(tl, 1.0) == tl["t_max_s"]
    assert simvideo.clip_time(tl, 0.30) == pytest.approx(tl["t_push_max_s"], rel=1e-12)
    assert simvideo.clip_time(tl, 0.15) == pytest.approx(0.5 * tl["t_push_max_s"], rel=1e-12)
    assert simvideo.clip_time(tl, 0.65) == pytest.approx(0.5 * (tl["t_push_max_s"] + tl["t_max_s"]), rel=1e-12)
    assert simvideo.clip_time(tl, -3) == 0.0 and simvideo.clip_time(tl, 7) == tl["t_max_s"]
    ts = [simvideo.clip_time(tl, i / 200) for i in range(201)]
    assert ts == sorted(ts)
    assert len(scene["times"]) == tl["n_frames"] == round(tl["duration_s"] * 30) + 1
    assert (tl["hold_start_s"], tl["hold_end_s"]) == (0.6, 0.8)
    import json
    json.dumps({k: v for k, v in scene.items()}, allow_nan=False)        # the whole scene is plain data


def test_each_view_of_the_page_has_its_own_timeline():
    """The close-up ends when its own animal has settled and slows the flight; only the
    three-models view keeps every animal on the shared real-time clock."""
    ref_only = simvideo.build_scene(n_frames=2)
    assert set(ref_only["timelines"]) == {"models", "closeup_reference"}
    assert ref_only["timelines"]["models"] == ref_only["timeline"] and ref_only["timeline"]["flight_slowdown"] == 1.0
    row = analyze.analyze_source(analyze.template_csv())["rows"][0]
    scene = simvideo.build_scene(user_row=row, n_frames=2)
    tls = scene["timelines"]
    assert set(tls) == {"models", "closeup_reference", "closeup_user", "versus"}
    fl = {a["who"]: a for a in scene["actors"] if a["main"]}      # the leap each close-up shows
    assert {a["model"] for a in fl.values()} == {reference.MAX_ESTIMATE}
    slow = simvideo.CLOSE_FLIGHT_SLOWDOWN
    assert slow == 2.0
    for name, group in (("closeup_reference", [fl["reference"]]), ("closeup_user", [fl["user"]]),
                        ("versus", [fl["reference"], fl["user"]])):
        tl = tls[name]
        assert tl["t_push_max_s"] == max(a["takeoff_s"] for a in group)
        assert tl["t_max_s"] == max(a["end_s"] for a in group) < tls["models"]["t_max_s"]
        assert tl["flight_slowdown"] == slow
        assert (1 - 0.30) * tl["duration_s"] == pytest.approx(slow * (tl["t_max_s"] - tl["t_push_max_s"]), rel=1e-12)
        assert tl["pushoff_slowdown"] == pytest.approx(0.30 * tl["duration_s"] / tl["t_push_max_s"], rel=1e-12)
        assert simvideo.clip_time(tl, 1.0) == tl["t_max_s"] and simvideo.clip_time(tl, 0.30) == pytest.approx(tl["t_push_max_s"])
        # the flight of the latest animal fills a real share of the clip (it used to be over in the first half)
        last = max(group, key=lambda a: a["end_s"])
        share = (last["landing_s"] - tl["t_push_max_s"]) / (tl["t_max_s"] - tl["t_push_max_s"]) * 0.70
        assert share > 0.40
    import json
    json.dumps(tls, allow_nan=False)


def test_actor_drawing_is_the_packed_shape_list_with_both_palettes():
    scene = simvideo.build_scene(n_frames=2)
    for a in scene["actors"]:
        d = simvideo.actor_drawing(a)
        leap = simvideo.actor_leap(a)
        assert lemur.decode_pack(d["pack"]) == lemur.pack(leap, a["coat"], a["detail"])   # compact form, lossless
        assert set(d["palette"]) == {"light", "dark"}
        for theme in ("light", "dark"):
            assert d["palette"][theme] == lemur.palette(theme, a["coat"], a["tint"])
        fills = {t["fill"] for t in d["pack"]["template"]}
        assert fills <= set(d["palette"]["light"])
        assert d["pack"]["t"][-1] == pytest.approx(a["end_s"], abs=1e-6)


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
        m = row["max_estimate"]["central"] if a["model"] == reference.MAX_ESTIMATE else row["models"][a["model"]]
        assert a["range_m"] == pytest.approx(m["max_range_m"], rel=1e-12)
    gif = simvideo.make_video(tmp_path / "u.gif", user_row=row, n_frames=10, mp4=False)
    with Image.open(gif) as im:
        assert im.n_frames > 1


def test_stills(tmp_path):
    paths = simvideo.save_stills(tmp_path / "stills", count=3, n_frames=12)
    assert len(paths) == 3
    assert all(p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" for p in paths)


def test_no_mp4_without_an_ffmpeg_program(tmp_path, monkeypatch):
    import shutil

    monkeypatch.setitem(sys.modules, "imageio_ffmpeg", None)           # as if the optional extra were absent
    monkeypatch.setattr(shutil, "which", lambda name: "/somewhere/ffmpeg")   # even with an ffmpeg on the machine
    assert simvideo.ffmpeg_path() is None
    with pytest.raises(RuntimeError, match="no ffmpeg program"):
        simvideo.make_video(tmp_path / "x.gif", n_frames=4, mp4=True)
    gif = simvideo.make_video(tmp_path / "y.gif", n_frames=4)        # default: GIF only, no error
    assert gif.is_file() and not gif.with_suffix(".mp4").exists()
    # an ffmpeg that merely happens to be installed is NOT used: a plain install must never rewrite
    # the committed results/leap_simulator.mp4 with another build's bytes
    assert not hasattr(simvideo, "shutil") and "shutil.which" not in open(simvideo.__file__, encoding="utf-8").read()


@pytest.mark.skipif(simvideo.ffmpeg_path() is None,
                    reason="needs the optional extra 'video' (imageio-ffmpeg)")
def test_mp4_is_real_h264_video(tmp_path):
    """A real file from a real encoder: H.264, yuv420p, even size, 30 fps, the GIF's frames plus the holds."""
    from PIL import Image

    n = 12
    gif = simvideo.make_video(tmp_path / "v.gif", n_frames=n, mp4=True)
    mp4 = gif.with_suffix(".mp4")
    data = mp4.read_bytes()
    assert data[4:8] == b"ftyp" and b"moov" in data[:4096]            # faststart: the index comes first
    assert 5_000 < len(data) < 10 * 1024 * 1024
    info = subprocess.run([simvideo.ffmpeg_path(), "-hide_banner", "-i", str(mp4)], capture_output=True, text=True).stderr
    with Image.open(gif) as im:
        w, h = im.size
    assert "Video: h264" in info and "yuv420p" in info and f"{w}x{h}" in info and "30 fps" in info
    assert w % 2 == 0 and h % 2 == 0
    # decode it again: every frame is there (holds included) and the last one shows the same picture as the GIF
    out = subprocess.run([simvideo.ffmpeg_path(), "-loglevel", "error", "-i", str(mp4), "-f", "rawvideo", "-pix_fmt",
                          "rgb24", "-"], capture_output=True).stdout
    frames = len(out) // (w * h * 3)
    assert len(out) % (w * h * 3) == 0
    assert frames == n + round(simvideo.HOLD_START_S * simvideo.FPS) + round(simvideo.HOLD_END_S * simvideo.FPS)
    last = Image.frombytes("RGB", (w, h), out[-w * h * 3:])
    with Image.open(gif) as im:
        im.seek(im.n_frames - 1)
        ref = im.convert("RGB")
    diff = sum(abs(a - b) for a, b in zip(last.resize((64, 50)).tobytes(), ref.resize((64, 50)).tobytes())) / (64 * 50 * 3)
    assert diff < 6.0                                                 # same picture (codec and palette noise only)
    first = Image.frombytes("RGB", (w, h), out[:w * h * 3])
    assert first.tobytes() != last.tobytes()                          # it moves
    assert math.isfinite(diff)


def test_no_network(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("simvideo tried to open a network socket")

    monkeypatch.setattr(socket, "socket", refuse)
    assert simvideo.make_video(tmp_path / "n.gif", n_frames=4, mp4=False).is_file()


def test_caption_says_illustration_and_not_a_maximum_force():
    scene = simvideo.build_scene(n_frames=5)
    text = " ".join(scene["caption"])
    for word in ("The animal is an illustration", "only the hip path, the planted toe and the three leg lengths",
                 "change no number", "submaximal lab jumps", "not the animal's maximum force", "can leap farther"):
        assert word in text, word
    assert "stick diagram" not in text
    # the crouch sentence of the reference animal's main leap, with its numbers from the plan
    fl = next(a for a in scene["actors"] if a["main"])
    leap = simvideo.actor_leap(fl)
    assert fl["notes"] == leap.notes and fl["notes"][0] in scene["caption"]
    assert f"the hip starts {leap.crouch_hip_toe_per_L:.2f} leg lengths from the toe, not c = 0.40" in text
    assert f"d = L(1 - c) = {leap.d * 1000:.1f} mm" in text


def test_user_animal_has_a_plain_coat_and_its_notes_are_shown():
    odd = analyze.analyze_source("name,mass_kg,L1_mm,L2_mm,L3_mm\nodd one,1,250,5,5\n")["rows"][0]
    scene = simvideo.build_scene(user_row=odd, n_frames=4)
    user = [a for a in scene["actors"] if a["who"] == "user"]
    assert {a["coat"] for a in user} == {"plain"} and {a["coat"] for a in scene["actors"][:3]} == {"ringtail"}
    fl = next(a for a in user if a["main"])
    assert fl["tier"] != "anatomical" and fl["notes"]
    assert any(line.startswith("odd one: ") and fl["notes"][-1] in line for line in scene["caption"])


def test_mp4_branches_without_a_real_ffmpeg(tmp_path, monkeypatch, capsys):
    """The .mp4 branch logic with a path that is not a working ffmpeg (the real encoder is tested above)."""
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


def test_same_leap_names_only_models_with_exactly_the_same_leap():
    """The page joins two name tags with "=" only on this field, so it must not claim a false equality."""
    rows = analyze.analyze_source(
        (Path(simvideo.__file__).parent / "web" / "template.csv").read_text(encoding="utf-8"))["rows"]
    joined = 0
    for row in rows:
        scene = simvideo.build_scene(user_row=row, n_frames=4)
        by = {(a["who"], a["model"]): a for a in scene["actors"]}
        # the reference lemur's three models give three different leaps: never joined
        assert [a["same_leap"] for a in scene["actors"][:3]] == [[], [], []]
        assert len({round(a["range_m"], 6) for a in scene["actors"][:3]}) == 3
        for (who, model), a in by.items():
            for other in a["same_leap"]:
                b = by[(who, other)]
                joined += 1
                assert model in b["same_leap"] and b is not a
                assert b["range_m"] == a["range_m"] and b["takeoff_s"] == a["takeoff_s"] and b["k"] == a["k"]
            for (who2, model2), b in by.items():          # and nothing equal is left out
                if who2 == who and model2 != model and b["range_m"] == a["range_m"]:
                    assert model2 in a["same_leap"]
    assert joined >= 2                                        # the anchor animal: Models A and B coincide


def test_name_tags_stand_clear_of_every_animal_on_the_same_spot():
    """Lower panel of the GIF: before push-off the three animals share one spot; no tag may lie on a body."""
    scene = simvideo.build_scene(n_frames=6)
    fig = simvideo._Figure(scene)
    try:
        for now in (0.0, 0.5 * min(a["takeoff_s"] for a in scene["actors"])):
            fig.render(now)
            wide = [s for s in fig.sets if s["ax"] is fig.ax_wide]
            assert len(wide) == 3
            tops = []
            for s in wide:
                shapes = lemur.shapes(s["leap"], now, s["a"]["coat"], s["detail"])
                tops.append(max(p[1] for sh in shapes if sh["layer"] >= 0 for p in sh["points"]))
            ys = sorted(s["art"]["name"].get_position()[1] for s in wide)
            assert ys[0] > max(tops)                              # every tag starts above the tallest body
            assert all(b - a > 1e-6 for a, b in zip(ys, ys[1:]))  # and the tags are stacked, not on each other
    finally:
        fig.close()
