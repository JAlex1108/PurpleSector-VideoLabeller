"""Application entry point: launch dialog -> playlist -> Tkinter player."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox

from .label_store import LabelStore
from .tk_launch_dialog import SourceMode, TkLaunchDialog
from .tk_player import TkPlayer
from .video_sources import collect_from_file, collect_from_folder


def _build_playlist(selection):
    if selection.mode == SourceMode.FOLDER:
        return collect_from_folder(selection.source_path)
    return collect_from_file(selection.source_path)


def _error(message: str) -> None:
    """Show an error in a transient Tk dialog (works before any main window)."""
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Video Playback Classifier", message)
    root.destroy()


def run() -> int:
    selection = TkLaunchDialog().show()
    if selection is None:
        return 0

    try:
        playlist = _build_playlist(selection)
    except (OSError, ValueError) as exc:
        _error(f"Could not load videos:\n{exc}")
        return 1

    if not playlist:
        _error(f"No supported video files were found in:\n{selection.source_path}")
        return 1

    label_store = LabelStore(selection.csv_path)
    TkPlayer(playlist, label_store).run()
    return 0


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
