"""Tests for leapsim.animate (SPEC M7). Uses only the committed segment table; no data/, no network."""

import pytest

from leapsim import animate, experiments, measure

SIGNATURES = {"main": []}


def test_animate_imports_and_signatures(check):
    check("animate", SIGNATURES)


@pytest.fixture(scope="module")
def outputs(tmp_path_factory):
    out = tmp_path_factory.mktemp("anim")
    gif = animate.make_animation(out / "leaps.gif")
    png = animate.make_static(out / "leaps.png")
    return gif, png


def test_gif_written_with_frames_and_small(outputs):
    from PIL import Image

    gif, _ = outputs
    assert gif.is_file()
    assert gif.stat().st_size < 2 * 1024 * 1024
    with Image.open(gif) as im:
        assert im.format == "GIF"
        assert im.n_frames > 10


def test_png_written(outputs):
    _, png = outputs
    assert png.is_file() and png.stat().st_size > 5000
    assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_trajectories_only_for_measured_species_and_match_model():
    """One leap per MEASURED species; landing x equals the model's max range (m)."""
    for model in ("A", "B"):
        tr = animate.trajectories(model=model)
        assert sorted(tr) == ["GMOH", "LCAT", "LTAR"]
        assert sorted(tr) == sorted(measure.ok_segment_rows(measure.load_segment_table())["taxon"])
        comp = experiments.run_species_comparison()
        for taxon, t in tr.items():
            row = comp[(comp.taxon == taxon) & (comp.model == model)].iloc[0]
            assert t["range_m"] == pytest.approx(row.max_range_m, rel=1e-12)
            x_end, y_end = t["xy"](t["flight_time_s"])
            assert x_end == pytest.approx(row.max_range_m, rel=1e-9)
            assert y_end == pytest.approx(0.0, abs=1e-9)
            assert 0.0 < t["apex_m"] < row.max_vertical_rise_m


def test_caption_names_assumption_and_unmeasured_species():
    cap = animate.caption(0.40)
    assert "c = 0.40 (ASSUMPTION)" in cap
    table = measure.load_segment_table()
    n_ok = int((table["status"] == "ok").sum())
    assert n_ok == 3 and f"n = {n_ok} measured species" in cap
    for taxon in table[table["status"] != "ok"]["taxon"]:
        assert taxon in cap
    assert "HGG" in cap and "MMUR" in cap and "LTAR" not in cap


def test_bad_model_rejected(tmp_path):
    with pytest.raises(ValueError):
        animate.make_animation(tmp_path / "x.gif", model="C")
