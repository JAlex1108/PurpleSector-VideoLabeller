"""OpenCV-backed video decoder.

Wraps ``cv2.VideoCapture`` with a small, explicit interface the Tkinter player
drives frame-by-frame. OpenCV bundles its own FFmpeg, which decodes the
MPEG-TS / H.264 source files (including unusual frame rates and resolutions)
that Qt's multimedia backend silently refused.

This module owns *decoding only*. Display timing/pacing lives in the player so
the decode logic stays simple and testable.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

# Fallback frame rate when a container reports a nonsensical value. Real files
# here report ~155fps; this only guards against 0/NaN metadata.
_FALLBACK_FPS = 25.0
_MAX_PLAUSIBLE_FPS = 1000.0


class VideoDecoder:
    """Sequential frame reader for a single video file.

    Frames are returned as RGB ``numpy`` arrays (Tkinter/Pillow expect RGB,
    OpenCV decodes BGR). The decoder is created lazily on first use so building
    a playlist does not open dozens of file handles at once.
    """

    def __init__(self, path: Path, max_dimension: int | None = 960) -> None:
        """Open *path* for decoding.

        ``max_dimension`` downsamples frames at decode time so neither edge
        exceeds it (preserving aspect ratio). This caps per-frame memory and
        keeps the Tk repaint cheap — a 1800x850 source frame is 4.6 MB, but
        downsampled to 960px wide it is ~1.3 MB. Pass ``None`` to keep native
        resolution.
        """
        self._path = Path(path)
        if not self._path.is_file():
            raise FileNotFoundError(f"Video file not found: {self._path}")

        if max_dimension is not None and max_dimension <= 0:
            raise ValueError("max_dimension must be positive or None")
        self._max_dimension = max_dimension

        self._cap = cv2.VideoCapture(str(self._path))
        if not self._cap.isOpened():
            raise RuntimeError(
                f"OpenCV could not open video (unsupported/corrupt?): {self._path}"
            )

        self._fps = self._read_fps()
        self._frame_count = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self._native_width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        self._native_height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        self._scale = self._compute_scale()

    def _compute_scale(self) -> float:
        """Return the decode-time downsample factor in (0, 1]."""
        if self._max_dimension is None:
            return 1.0
        longest = max(self._native_width, self._native_height)
        if longest <= 0 or longest <= self._max_dimension:
            return 1.0
        return self._max_dimension / longest

    def _read_fps(self) -> float:
        fps = float(self._cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if not (0.0 < fps < _MAX_PLAUSIBLE_FPS):
            return _FALLBACK_FPS
        return fps

    @property
    def path(self) -> Path:
        return self._path

    @property
    def fps(self) -> float:
        return self._fps

    @property
    def frame_count(self) -> int:
        return self._frame_count

    @property
    def native_size(self) -> tuple[int, int]:
        """The source resolution before any downsampling."""
        return self._native_width, self._native_height

    @property
    def size(self) -> tuple[int, int]:
        """The decoded (possibly downsampled) frame resolution."""
        return (
            max(1, round(self._native_width * self._scale)),
            max(1, round(self._native_height * self._scale)),
        )

    def read_rgb(self, skip: int = 0) -> np.ndarray | None:
        """Return the next frame as a (downsampled) RGB array, or None at EOS.

        ``skip`` discards that many frames *before* the returned one. This keeps
        wall-clock pace on high-fps sources without decoding-then-resizing
        frames that would never be shown: ``grab()`` advances the demuxer
        without the colour conversion that ``retrieve()``/``read()`` does.
        """
        for _ in range(max(0, skip)):
            if not self._cap.grab():
                break  # hit end of stream while skipping
        ok, frame_bgr = self._cap.read()
        if not ok or frame_bgr is None:
            return None
        if self._scale < 1.0:
            # INTER_AREA is the right interpolation for shrinking.
            frame_bgr = cv2.resize(
                frame_bgr,
                None,
                fx=self._scale,
                fy=self._scale,
                interpolation=cv2.INTER_AREA,
            )
        return cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

    def rewind(self) -> None:
        """Seek back to the first frame (used to loop a clip)."""
        self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def release(self) -> None:
        """Release the underlying capture. Safe to call more than once."""
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> "VideoDecoder":
        return self

    def __exit__(self, *exc_info) -> None:
        self.release()
