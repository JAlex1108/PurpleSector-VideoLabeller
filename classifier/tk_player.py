"""Tkinter player window: OpenCV-decoded playback + keyboard classification.

Frames are decoded on demand by :class:`VideoDecoder` and displayed via a
Tk ``Label`` holding a Pillow ``PhotoImage``. Playback is *frame-paced*: the
gap between frames is ``1000 / (fps * speed)`` ms, so lowering the speed gives
smooth, evenly-timed slow motion rather than dropped/duplicated frames.

Keyboard map (all without modifiers):
  Space        play / pause
  +  / =       speed up by 20% (cap 100%)
  -            slow down by 20% (floor 20%)
  Left         previous video
  Right        next video
  0-9          assign that digit as the video's label
  Esc          quit
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path

from PIL import Image, ImageTk

from .label_store import LabelStore
from .playback_speed import SPEED_DEFAULT, step_down, step_up
from .video_decoder import VideoDecoder

# Tk cannot realistically repaint at 155fps; cap the display rate. Frames are
# skipped to keep wall-clock pace at high source fps, but slow-mo (low speed)
# always renders every frame because the effective rate drops well below this.
_MAX_DISPLAY_FPS = 60.0


class TkPlayer:
    """Drives playback of a playlist and records one label per video."""

    def __init__(self, playlist: list[Path], label_store: LabelStore) -> None:
        if not playlist:
            raise ValueError("Playlist is empty — nothing to classify.")

        self._playlist = playlist
        self._labels = label_store
        self._index = 0
        self._speed = SPEED_DEFAULT
        self._playing = True
        self._decoder: VideoDecoder | None = None
        self._after_id: str | None = None
        self._photo: ImageTk.PhotoImage | None = None
        # Carries the fractional part of "source frames per display tick" so
        # pacing stays accurate over time instead of rounding every tick.
        self._frame_debt = 0.0

        self._build_window()
        self._load_current()

    # --------------------------------------------------------------- window --
    def _build_window(self) -> None:
        self._root = tk.Tk()
        self._root.title("Video Playback Classifier")
        self._root.configure(bg="black")
        self._root.geometry("1000x680")
        self._root.minsize(480, 360)

        # Video area, with a transient flash overlay for label confirmation.
        video_container = tk.Frame(self._root, bg="black")
        video_container.pack(fill="both", expand=True)
        self._video_label = tk.Label(video_container, bg="black")
        self._video_label.pack(fill="both", expand=True)

        self._flash_var = tk.StringVar()
        self._flash_label = tk.Label(
            video_container, textvariable=self._flash_var,
            fg="white", bg="#0a7d2c", font=("Segoe UI", 22, "bold"),
            padx=18, pady=10,
        )
        # Placed (not packed) so it floats over the video; hidden until used.
        self._flash_after_id: str | None = None

        status = tk.Frame(self._root, bg="#1e1e1e")
        status.pack(fill="x", side="bottom")

        # Prominent, color-coded label readout — the primary feedback element.
        self._label_var = tk.StringVar()
        self._label_widget = tk.Label(
            status, textvariable=self._label_var, bg="#1e1e1e",
            font=("Segoe UI", 13, "bold"), padx=12, pady=4,
        )
        self._label_widget.pack(side="left")

        self._name_var = tk.StringVar()
        self._info_var = tk.StringVar()
        tk.Label(
            status, textvariable=self._name_var, fg="white", bg="#1e1e1e",
            anchor="w", padx=10, pady=4,
        ).pack(side="left", fill="x", expand=True)
        tk.Label(
            status, textvariable=self._info_var, fg="#7fd1ff", bg="#1e1e1e",
            anchor="e", padx=10, pady=4,
        ).pack(side="right")

        helpbar = tk.Label(
            self._root,
            text="Space: play/pause   +/-: speed   ←/→: prev/next   "
                 "0-9: label   Esc: quit",
            fg="gray", bg="#1e1e1e", anchor="w", padx=10,
        )
        helpbar.pack(fill="x", side="bottom")

        # Bind keys on the root so they work regardless of focused widget.
        self._root.bind("<space>", lambda e: self._toggle_play())
        self._root.bind("<plus>", lambda e: self._change_speed(step_up))
        self._root.bind("<equal>", lambda e: self._change_speed(step_up))
        self._root.bind("<KP_Add>", lambda e: self._change_speed(step_up))
        self._root.bind("<minus>", lambda e: self._change_speed(step_down))
        self._root.bind("<KP_Subtract>", lambda e: self._change_speed(step_down))
        self._root.bind("<Left>", lambda e: self._go_to(self._index - 1))
        self._root.bind("<Right>", lambda e: self._go_to(self._index + 1))
        self._root.bind("<Escape>", lambda e: self._quit())
        for digit in range(10):
            self._root.bind(str(digit), self._make_label_handler(str(digit)))
            self._root.bind(f"<KP_{digit}>", self._make_label_handler(str(digit)))
        self._root.protocol("WM_DELETE_WINDOW", self._quit)

    def _make_label_handler(self, label: str):
        return lambda e: self._assign_label(label)

    # ------------------------------------------------------------- playback --
    def _load_current(self) -> None:
        self._cancel_pending_frame()
        if self._decoder is not None:
            self._decoder.release()
        self._frame_debt = 0.0

        path = self._playlist[self._index]
        try:
            self._decoder = VideoDecoder(path)
        except (OSError, RuntimeError) as exc:
            # Surface decode failures in the status bar rather than crashing,
            # so a single bad file does not kill the whole session.
            self._decoder = None
            self._name_var.set(f"⚠ {path.name}")
            self._info_var.set(f"Cannot open: {exc}")
            return

        self._refresh_status()
        if self._playing:
            self._schedule_next_frame(immediate=True)
        else:
            self._show_one_frame()

    def _target_source_fps(self) -> float:
        """Source frames that should elapse per second at the current speed."""
        decoder = self._decoder
        base_fps = decoder.fps if decoder else 25.0
        return max(1.0, base_fps * self._speed)

    def _display_fps(self) -> float:
        """Frames actually painted per second — capped so Tk can keep up."""
        return min(self._target_source_fps(), _MAX_DISPLAY_FPS)

    def _frame_interval_ms(self) -> int:
        return max(1, round(1000.0 / self._display_fps()))

    def _frames_per_tick(self) -> int:
        """How many source frames to consume this tick to hold wall-clock pace.

        When the source runs faster than the display cap (e.g. 155fps source,
        60fps display), each painted frame must skip ahead by roughly
        ``source_fps / display_fps`` frames. The fractional remainder is
        accumulated in ``_frame_debt`` so timing does not drift. At low speeds
        this is 1 (every frame shown) — true smooth slow motion.
        """
        frames = self._target_source_fps() / self._display_fps()
        self._frame_debt += frames
        whole = int(self._frame_debt)
        self._frame_debt -= whole
        return max(1, whole)

    def _schedule_next_frame(self, immediate: bool = False) -> None:
        delay = 0 if immediate else self._frame_interval_ms()
        self._after_id = self._root.after(delay, self._advance_frame)

    def _advance_frame(self) -> None:
        if self._decoder is None:
            return
        # Show one frame, skipping ahead by however many we must drop to keep
        # real-time pace on high-fps sources.
        skip = self._frames_per_tick() - 1
        frame = self._decoder.read_rgb(skip=skip)
        if frame is None:
            # End of clip: loop back to the start.
            self._decoder.rewind()
            self._frame_debt = 0.0
            frame = self._decoder.read_rgb()
            if frame is None:
                return
        self._render(frame)
        if self._playing:
            self._schedule_next_frame()

    def _show_one_frame(self) -> None:
        """Render a single frame without scheduling more (paused state)."""
        if self._decoder is None:
            return
        frame = self._decoder.read_rgb()
        if frame is None:
            self._decoder.rewind()
            frame = self._decoder.read_rgb()
        if frame is not None:
            self._render(frame)

    def _render(self, frame_rgb) -> None:
        image = Image.fromarray(frame_rgb)
        self._photo = ImageTk.PhotoImage(image=image)
        self._video_label.configure(image=self._photo)

    def _cancel_pending_frame(self) -> None:
        if self._after_id is not None:
            self._root.after_cancel(self._after_id)
            self._after_id = None

    # ----------------------------------------------------------- commands --
    def _toggle_play(self) -> None:
        self._playing = not self._playing
        if self._playing:
            self._schedule_next_frame(immediate=True)
        else:
            self._cancel_pending_frame()
        self._refresh_status()

    def _change_speed(self, stepper) -> None:
        self._speed = stepper(self._speed)
        self._refresh_status()
        # New interval applies on the next scheduled frame automatically.

    def _go_to(self, index: int) -> None:
        self._index = index % len(self._playlist)
        # Re-read from disk so the label shown always reflects the saved CSV,
        # letting the user navigate back and forth and trust what they see.
        self._labels.reload()
        self._load_current()

    def _assign_label(self, label: str) -> None:
        video_name = self._playlist[self._index].name
        self._labels.set_label(video_name, label)
        self._refresh_status()
        self._flash(f"✓ Label: {label}")

    def _refresh_status(self) -> None:
        path = self._playlist[self._index]
        label = self._labels.get(path.name)
        decoder = self._decoder
        fps = f"{decoder.fps:.0f}fps" if decoder else "—"
        size = f"{decoder.size[0]}×{decoder.size[1]}" if decoder else "—"

        # Prominent, color-coded label readout.
        if label is None:
            self._label_var.set("Label: undefined")
            self._label_widget.configure(fg="#ff6b6b")  # red = needs labelling
        else:
            self._label_var.set(f"Label: {label}")
            self._label_widget.configure(fg="#51e07a")  # green = labelled

        self._name_var.set(path.name)
        self._info_var.set(
            f"{self._index + 1}/{len(self._playlist)}   "
            f"Speed: {int(round(self._speed * 100))}%   "
            f"{'▶' if self._playing else '⏸'}   {size} {fps}"
        )

    def _flash(self, message: str) -> None:
        """Show a brief overlay confirmation on the video, then auto-hide."""
        self._flash_var.set(message)
        self._flash_label.place(relx=0.5, rely=0.08, anchor="n")
        if self._flash_after_id is not None:
            self._root.after_cancel(self._flash_after_id)
        self._flash_after_id = self._root.after(900, self._hide_flash)

    def _hide_flash(self) -> None:
        self._flash_label.place_forget()
        self._flash_after_id = None

    def _quit(self) -> None:
        self._cancel_pending_frame()
        if self._decoder is not None:
            self._decoder.release()
        self._root.destroy()

    def run(self) -> None:
        self._root.mainloop()
