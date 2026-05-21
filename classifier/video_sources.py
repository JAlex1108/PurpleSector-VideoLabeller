"""Discovery of video files from a folder or a single file.

Two modes are supported by the launch dialog:
  * folder mode  -> collect every supported video in a directory (recursively)
  * file mode    -> a single chosen video

This module only deals with *finding and ordering* videos. It performs no
playback and no I/O beyond directory listing, so it stays trivially testable.
"""

from __future__ import annotations

from pathlib import Path

# Video container / stream formats. Qt Multimedia's FFmpeg backend can demux
# the great majority of these; the list is intentionally broad so reviewers
# are never blocked by an unrecognised extension. Whether a specific file
# actually decodes still depends on the codecs inside it.
SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
    {
        # Common containers
        ".mp4", ".m4v", ".mov", ".qt",
        ".mkv", ".webm",
        ".avi", ".wmv", ".asf",
        ".flv", ".f4v",
        # MPEG program / transport / elementary streams
        ".mpg", ".mpeg", ".mpe", ".m1v", ".m2v", ".mp2", ".mpv",
        ".ts", ".m2ts", ".mts", ".tsv", ".tsa", ".m2t",
        ".vob", ".ps", ".ifo",
        # 3GPP / mobile
        ".3gp", ".3g2", ".3gpp", ".3gp2",
        # Matroska / Ogg / other open formats
        ".ogv", ".ogg", ".ogm",
        # Real / DivX / misc legacy
        ".rm", ".rmvb", ".divx", ".dv", ".dvr-ms",
        # Raw / professional / less common
        ".mxf", ".gxf", ".nut", ".y4m", ".yuv",
        ".h264", ".264", ".h265", ".265", ".hevc",
        ".av1", ".ivf",
        # Apple / streaming playlists & fragments
        ".m4s",
    }
)


def is_supported_video(path: Path) -> bool:
    """Return True when *path* looks like a supported video file."""
    return path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS


def collect_from_folder(folder: Path, recursive: bool = True) -> list[Path]:
    """Return a sorted list of supported videos under *folder*.

    Sorting is case-insensitive on the path string so playback order is
    deterministic and matches what a user sees in a file browser.
    """
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a directory: {folder}")

    walker = folder.rglob("*") if recursive else folder.glob("*")
    videos = [p for p in walker if is_supported_video(p)]
    return sorted(videos, key=lambda p: str(p).lower())


def collect_from_file(file_path: Path) -> list[Path]:
    """Return a single-element playlist for *file_path*.

    Raised errors are explicit so the GUI can show a precise message rather
    than silently presenting an empty playlist.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"File does not exist: {file_path}")
    if not is_supported_video(file_path):
        raise ValueError(
            f"Unsupported video type '{file_path.suffix}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )
    return [file_path]
