"""CSV-backed label store with upsert semantics.

The output CSV has exactly two columns: ``video_name,label``. There is one row
per video; re-labelling a video updates its row in place rather than appending
a duplicate. Writes are immediate and atomic so a crash mid-session never
leaves a half-written file.
"""

from __future__ import annotations

import csv
import os
import tempfile
from pathlib import Path

CSV_HEADER: tuple[str, str] = ("video_name", "label")


class LabelStore:
    """Loads, holds, and persists video -> label assignments.

    The in-memory mapping is the source of truth during a session; every
    mutation is flushed to disk atomically. Insertion order is preserved so the
    CSV reads in the order videos were first labelled.
    """

    def __init__(self, csv_path: Path) -> None:
        self._csv_path = Path(csv_path)
        self._labels: dict[str, str] = {}
        self._load_existing()

    @property
    def csv_path(self) -> Path:
        return self._csv_path

    def reload(self) -> None:
        """Re-read the CSV from disk, replacing the in-memory mapping.

        Used when navigating between videos so the displayed label always
        reflects what is actually persisted on disk — the CSV is the source of
        truth the user sees.
        """
        self._labels.clear()
        self._load_existing()

    def _load_existing(self) -> None:
        """Read prior labels so a session can resume an existing CSV.

        A malformed existing file is a real problem the user should know about,
        so parse errors propagate rather than being swallowed.
        """
        if not self._csv_path.exists():
            return

        with self._csv_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            rows = list(reader)

        if not rows:
            return

        start = 1 if tuple(rows[0][:2]) == CSV_HEADER else 0
        for row in rows[start:]:
            if len(row) < 2:
                continue  # tolerate stray blank lines, but not corrupt columns silently
            video_name, label = row[0], row[1]
            if video_name:
                self._labels[video_name] = label

    def get(self, video_name: str) -> str | None:
        """Return the current label for *video_name*, or None if unlabelled."""
        return self._labels.get(video_name)

    def set_label(self, video_name: str, label: str) -> None:
        """Assign *label* to *video_name* (upsert) and flush to disk."""
        if not video_name:
            raise ValueError("video_name must be non-empty")
        self._labels[video_name] = label
        self._flush()

    def as_dict(self) -> dict[str, str]:
        """Return a copy of the current label mapping."""
        return dict(self._labels)

    def _flush(self) -> None:
        """Write the full mapping atomically via a temp file + replace.

        Writing to a sibling temp file and then ``os.replace`` guarantees the
        on-disk CSV is always a complete, valid file even if the process dies.
        """
        target_dir = self._csv_path.parent
        target_dir.mkdir(parents=True, exist_ok=True)

        fd, tmp_name = tempfile.mkstemp(
            dir=target_dir, prefix=".labels-", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(CSV_HEADER)
                for video_name, label in self._labels.items():
                    writer.writerow([video_name, label])
            os.replace(tmp_name, self._csv_path)
        except BaseException:
            # Clean up the temp file on any failure, then re-raise loudly.
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
