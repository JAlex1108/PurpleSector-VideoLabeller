"""Tkinter startup dialog: choose source (folder or file) + output CSV path.

Returns a :class:`LaunchSelection` describing the user's choices, or ``None`` if
they cancelled.
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from tkinter import filedialog, messagebox

from .video_sources import SUPPORTED_EXTENSIONS


class SourceMode(str, Enum):
    FOLDER = "folder"
    FILE = "file"


@dataclass(frozen=True)
class LaunchSelection:
    mode: SourceMode
    source_path: Path
    csv_path: Path


def _file_dialog_types() -> list[tuple[str, str]]:
    patterns = " ".join(f"*{ext}" for ext in sorted(SUPPORTED_EXTENSIONS))
    return [("Videos", patterns), ("All files", "*.*")]


class TkLaunchDialog:
    """Modal launch dialog. Call :meth:`show` to run it and get a selection."""

    def __init__(self) -> None:
        self._selection: LaunchSelection | None = None
        self._root = tk.Tk()
        self._root.title("Video Playback Classifier — Open")
        self._root.geometry("620x300")
        self._root.resizable(False, False)

        self._mode = tk.StringVar(value=SourceMode.FOLDER.value)
        self._source_var = tk.StringVar()
        self._csv_var = tk.StringVar()
        self._build_ui()

    def _build_ui(self) -> None:
        pad = {"padx": 12, "pady": 4}

        tk.Label(self._root, text="Source mode:", anchor="w").pack(
            fill="x", **pad
        )
        mode_frame = tk.Frame(self._root)
        mode_frame.pack(fill="x", padx=12)
        tk.Radiobutton(
            mode_frame, text="Folder (classify many videos)",
            variable=self._mode, value=SourceMode.FOLDER.value,
            command=self._on_mode_change,
        ).pack(side="left")
        tk.Radiobutton(
            mode_frame, text="Single file",
            variable=self._mode, value=SourceMode.FILE.value,
            command=self._on_mode_change,
        ).pack(side="left", padx=12)

        tk.Label(self._root, text="Source:", anchor="w").pack(fill="x", **pad)
        src_frame = tk.Frame(self._root)
        src_frame.pack(fill="x", padx=12)
        tk.Entry(src_frame, textvariable=self._source_var).pack(
            side="left", fill="x", expand=True
        )
        tk.Button(src_frame, text="Browse…", command=self._browse_source).pack(
            side="left", padx=6
        )

        tk.Label(
            self._root, text="Output CSV (labels are appended/updated here):",
            anchor="w",
        ).pack(fill="x", **pad)
        csv_frame = tk.Frame(self._root)
        csv_frame.pack(fill="x", padx=12)
        tk.Entry(csv_frame, textvariable=self._csv_var).pack(
            side="left", fill="x", expand=True
        )
        tk.Button(csv_frame, text="Browse…", command=self._browse_csv).pack(
            side="left", padx=6
        )

        btn_frame = tk.Frame(self._root)
        btn_frame.pack(fill="x", padx=12, pady=16, side="bottom")
        tk.Button(btn_frame, text="Cancel", command=self._cancel).pack(
            side="right"
        )
        tk.Button(btn_frame, text="Open", command=self._accept, default="active").pack(
            side="right", padx=6
        )
        self._root.bind("<Return>", lambda e: self._accept())
        self._root.bind("<Escape>", lambda e: self._cancel())

    def _on_mode_change(self) -> None:
        self._source_var.set("")

    def _browse_source(self) -> None:
        if self._mode.get() == SourceMode.FOLDER.value:
            chosen = filedialog.askdirectory(title="Select video folder")
            if chosen:
                self._source_var.set(chosen)
        else:
            chosen = filedialog.askopenfilename(
                title="Select video file", filetypes=_file_dialog_types()
            )
            if chosen:
                self._source_var.set(chosen)
                self._suggest_csv(Path(chosen).parent)

    def _browse_csv(self) -> None:
        chosen = filedialog.asksaveasfilename(
            title="Select output CSV", defaultextension=".csv",
            initialfile="labels.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if chosen:
            self._csv_var.set(chosen)

    def _suggest_csv(self, folder: Path) -> None:
        if not self._csv_var.get().strip():
            self._csv_var.set(str(folder / "labels.csv"))

    def _accept(self) -> None:
        source_text = self._source_var.get().strip()
        csv_text = self._csv_var.get().strip()

        if not source_text:
            messagebox.showwarning("Invalid selection", "Please choose a source folder or file.")
            return
        if not csv_text:
            messagebox.showwarning("Invalid selection", "Please choose an output CSV path.")
            return

        mode = SourceMode(self._mode.get())
        source_path = Path(source_text)

        if mode == SourceMode.FOLDER and not source_path.is_dir():
            messagebox.showwarning("Invalid selection", f"Folder does not exist:\n{source_path}")
            return
        if mode == SourceMode.FILE and not source_path.is_file():
            messagebox.showwarning("Invalid selection", f"File does not exist:\n{source_path}")
            return

        csv_path = Path(csv_text)
        if csv_path.suffix.lower() != ".csv":
            csv_path = csv_path.with_suffix(".csv")

        self._selection = LaunchSelection(
            mode=mode, source_path=source_path, csv_path=csv_path
        )
        self._root.destroy()

    def _cancel(self) -> None:
        self._selection = None
        self._root.destroy()

    def show(self) -> LaunchSelection | None:
        self._root.mainloop()
        return self._selection
