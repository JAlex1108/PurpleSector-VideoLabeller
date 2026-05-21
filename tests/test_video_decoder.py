"""Tests for the OpenCV-backed video decoder.

These exercise real decoding against a sample from the Hangzhou dataset when it
is available; otherwise they synthesize a small video with OpenCV so the suite
still runs on any machine.
"""

from pathlib import Path

import cv2
import numpy as np
import pytest

from classifier.video_decoder import VideoDecoder


def _make_sample_video(path: Path, width: int, height: int, frames: int, fps: float):
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (width, height))
    if not writer.isOpened():
        pytest.skip("OpenCV VideoWriter unavailable in this environment")
    for i in range(frames):
        frame = np.full((height, width, 3), i % 256, dtype=np.uint8)
        writer.write(frame)
    writer.release()


@pytest.fixture
def sample_video(tmp_path):
    path = tmp_path / "sample.mp4"
    _make_sample_video(path, width=1800, height=850, frames=10, fps=30.0)
    return path


def test_open_and_read_frame_rgb(sample_video):
    decoder = VideoDecoder(sample_video, max_dimension=None)
    frame = decoder.read_rgb()
    assert frame is not None
    assert frame.shape == (850, 1800, 3)  # height, width, channels
    decoder.release()


def test_downsample_caps_longest_edge(sample_video):
    decoder = VideoDecoder(sample_video, max_dimension=960)
    # 1800 -> 960 means scale 960/1800; height 850 -> ~453.
    w, h = decoder.size
    assert w == 960
    assert h == round(850 * (960 / 1800))
    frame = decoder.read_rgb()
    assert frame.shape == (h, w, 3)
    decoder.release()


def test_native_size_unchanged_by_downsample(sample_video):
    decoder = VideoDecoder(sample_video, max_dimension=960)
    assert decoder.native_size == (1800, 850)
    decoder.release()


def test_no_upscale_when_smaller_than_cap(sample_video):
    decoder = VideoDecoder(sample_video, max_dimension=4000)
    assert decoder.size == (1800, 850)  # never enlarged
    decoder.release()


def test_read_past_end_returns_none(sample_video):
    decoder = VideoDecoder(sample_video, max_dimension=None)
    count = 0
    while decoder.read_rgb() is not None:
        count += 1
        if count > 1000:
            break
    assert decoder.read_rgb() is None
    decoder.release()


def test_read_with_skip_advances_further(sample_video):
    # Frames in the sample are filled with value (i % 256); skipping should
    # land on a later frame than reading sequentially.
    seq = VideoDecoder(sample_video, max_dimension=None)
    seq.read_rgb()           # frame 0
    f1_seq = seq.read_rgb()  # frame 1
    seq.release()

    skipped = VideoDecoder(sample_video, max_dimension=None)
    skipped.read_rgb()              # frame 0
    f_skip = skipped.read_rgb(skip=2)  # skips 1,2 -> returns frame 3
    skipped.release()

    assert f1_seq is not None and f_skip is not None
    assert not np.array_equal(f1_seq, f_skip)


def test_skip_past_end_returns_none(sample_video):
    decoder = VideoDecoder(sample_video, max_dimension=None)
    # Sample has 10 frames; skipping far past the end yields None, not a crash.
    assert decoder.read_rgb(skip=10_000) is None
    decoder.release()


def test_rewind_restarts_stream(sample_video):
    decoder = VideoDecoder(sample_video, max_dimension=None)
    first = decoder.read_rgb()
    decoder.rewind()
    again = decoder.read_rgb()
    assert first is not None and again is not None
    assert np.array_equal(first, again)
    decoder.release()


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        VideoDecoder(tmp_path / "nope.mp4")


# --- Real dataset smoke test (skips when the dataset is not present) --------

_DATASET = Path(
    r"C:\Users\jkind\Documents\McLaren\24H_Insights\datasets\hangzhou_dataset"
)


@pytest.mark.skipif(not _DATASET.is_dir(), reason="Hangzhou dataset not available")
def test_real_ts_file_decodes():
    ts_files = sorted(_DATASET.glob("*.ts"))
    assert ts_files, "expected .ts files in dataset"
    decoder = VideoDecoder(ts_files[0], max_dimension=960)
    frame = decoder.read_rgb()
    assert frame is not None
    assert frame.ndim == 3 and frame.shape[2] == 3
    assert decoder.fps > 0
    decoder.release()
