"""Tests for leapsim.run_all (SPEC M7). No network; the no-data path uses only committed files."""

import socket
from pathlib import Path

import pandas as pd
import pytest

from leapsim import run_all

SIGNATURES = {"main": []}
REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data"
HAVE_DATA = run_all.local_data_present(DATA)


def test_run_all_imports_and_signatures(check):
    check("run_all", SIGNATURES)


@pytest.fixture
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("run_all tried to open a network socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_run_without_local_data(tmp_path, capsys, no_network):
    """Fresh-clone path: a nonexistent data dir, every data-free output written, exit code 0."""
    out = tmp_path / "results"
    code = run_all.run(out_dir=out, data_dir=tmp_path / "no_such_data")
    text = capsys.readouterr().out
    assert code == 0
    for name in run_all.REGENERATED:
        assert (out / name).is_file(), name
        assert (out / name).stat().st_size > 0, name
        assert f"wrote {out / name}" in text
    assert not (out / "segment_lengths.csv").exists()
    assert "SKIPPED (needs local data): results/segment_lengths.csv is used as committed" in text
    assert "data/dlc/" in text and "data/landmarks/" in text
    assert "Regenerated without local data:" in text
    assert "Needs local data (not regenerated here): results/segment_lengths.csv" in text
    assert "data/scans/" in text and "MorphoSource usage agreement" in text


def test_regenerated_csvs_match_committed(tmp_path, capsys):
    out = tmp_path / "results"
    assert run_all.run(out_dir=out, data_dir=tmp_path / "no_such_data") == 0
    for name in run_all.REGENERATED:
        if name.endswith(".csv"):
            assert (out / name).read_bytes() == (REPO / "results" / name).read_bytes(), name


def test_local_data_present_false_for_missing_or_partial(tmp_path):
    assert run_all.local_data_present(tmp_path / "nope") is False
    (tmp_path / "landmarks").mkdir()
    (tmp_path / "landmarks" / "GMOH_3185_r1.mrk.json").write_text("{}")
    assert run_all.local_data_present(tmp_path) is False  # no DLC CSVs


@pytest.mark.skipif(not HAVE_DATA, reason="needs the committed data/dlc and data/landmarks files")
def test_rebuild_segment_table_identical_to_committed(tmp_path, capsys, no_network):
    out = tmp_path / "results"
    assert run_all.run(out_dir=out, data_dir=DATA) == 0
    text = capsys.readouterr().out
    assert "SKIPPED" not in text
    assert f"wrote {out / 'segment_lengths.csv'}" in text
    assert (out / "segment_lengths.csv").read_bytes() == (REPO / "results" / "segment_lengths.csv").read_bytes()
    assert "Rebuilt from the committed data/landmarks/ and data/dlc/ files: results/segment_lengths.csv" in text
    assert "Needs the CT scans (not regenerated here): results/landmark_review/" in text
    pd.testing.assert_frame_equal(
        pd.read_csv(out / "species_comparison.csv"), pd.read_csv(REPO / "results" / "species_comparison.csv"))


def test_mp4_is_optional_and_never_byte_compared(tmp_path, capsys, monkeypatch):
    """Without an ffmpeg program run_all still passes and says the mp4 was skipped."""
    from leapsim import simvideo

    assert simvideo.MP4_NAME not in run_all.REGENERATED and simvideo.GIF_NAME in run_all.REGENERATED
    monkeypatch.setattr(simvideo, "ffmpeg_path", lambda: None)
    out = tmp_path / "results"
    assert run_all.run(out_dir=out, data_dir=tmp_path / "no_such_data") == 0
    text = capsys.readouterr().out
    assert run_all.MP4_SKIPPED_LINE in text and "pip install -e '.[video]'" in text
    assert (out / simvideo.GIF_NAME).is_file() and not (out / simvideo.MP4_NAME).exists()


@pytest.mark.skipif(__import__("leapsim.simvideo").simvideo.ffmpeg_path() is None,
                    reason="needs the optional extra 'video' (imageio-ffmpeg) or an ffmpeg program")
def test_mp4_is_written_when_ffmpeg_is_available(tmp_path, capsys):
    from leapsim import simvideo

    out = tmp_path / "results"
    assert run_all.run(out_dir=out, data_dir=tmp_path / "no_such_data") == 0
    text = capsys.readouterr().out
    mp4 = out / simvideo.MP4_NAME
    assert f"wrote {mp4}" in text and run_all.MP4_SKIPPED_LINE not in text
    assert mp4.read_bytes()[4:8] == b"ftyp" and 10_000 < mp4.stat().st_size < 10 * 1024 * 1024
