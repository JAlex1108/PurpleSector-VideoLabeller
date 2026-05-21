"""Tests for video discovery from folders and single files."""

import pytest

from classifier.video_sources import (
    collect_from_file,
    collect_from_folder,
    is_supported_video,
)


def _touch(path):
    path.write_bytes(b"\x00")
    return path


def test_is_supported_video_by_extension(tmp_path):
    mp4 = _touch(tmp_path / "a.mp4")
    txt = _touch(tmp_path / "a.txt")
    assert is_supported_video(mp4)
    assert not is_supported_video(txt)


@pytest.mark.parametrize(
    "name",
    ["a.ts", "b.m2ts", "c.mts", "d.mkv", "e.webm", "f.vob", "g.3gp", "h.hevc"],
)
def test_wide_format_scope_is_supported(tmp_path, name):
    assert is_supported_video(_touch(tmp_path / name))


def test_extension_match_is_case_insensitive(tmp_path):
    assert is_supported_video(_touch(tmp_path / "CLIP.TS"))
    assert is_supported_video(_touch(tmp_path / "Movie.MP4"))


def test_collect_from_folder_is_sorted_and_filtered(tmp_path):
    _touch(tmp_path / "b.mp4")
    _touch(tmp_path / "A.mov")
    _touch(tmp_path / "notes.txt")

    result = collect_from_folder(tmp_path)

    names = [p.name for p in result]
    assert names == ["A.mov", "b.mp4"]  # case-insensitive sort, txt excluded


def test_collect_from_folder_recurses(tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    _touch(sub / "deep.mp4")
    _touch(tmp_path / "top.mp4")

    result = collect_from_folder(tmp_path, recursive=True)
    names = sorted(p.name for p in result)
    assert names == ["deep.mp4", "top.mp4"]


def test_collect_from_folder_rejects_non_directory(tmp_path):
    f = _touch(tmp_path / "a.mp4")
    with pytest.raises(NotADirectoryError):
        collect_from_folder(f)


def test_collect_from_file_returns_singleton(tmp_path):
    f = _touch(tmp_path / "clip.mp4")
    assert collect_from_file(f) == [f]


def test_collect_from_file_rejects_unsupported(tmp_path):
    f = _touch(tmp_path / "clip.txt")
    with pytest.raises(ValueError):
        collect_from_file(f)


def test_collect_from_file_rejects_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        collect_from_file(tmp_path / "nope.mp4")
