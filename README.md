# PurpleSector Video Labeller

A lightweight, cross-platform desktop app for quickly reviewing videos and
assigning a numeric label to each. Labels are saved to a CSV as you go.

Built on **OpenCV** (decoding) + **Tkinter** (UI). OpenCV bundles its own
FFmpeg, so it plays awkward sources — high frame-rate MPEG-TS, non-standard
resolutions — that other players silently refuse. Tkinter ships with Python, so
the dependency footprint is tiny and it packages cleanly into a single
executable for Windows or Linux.

## What it does

1. On launch, a dialog asks for:
   - **Source mode** — a whole **folder** of videos, or a **single file**.
   - **Source path** — the folder or file to classify.
   - **Output CSV** — where labels are written (`video_name,label`).
2. The first video plays on a loop. Watch it, then press a number key to label it.
3. Labels are written to the CSV immediately (no "save" step). The label readout
   reads back from the CSV as you navigate, so you can move between videos and
   always see what's saved.

## Keyboard controls

| Key            | Action                                            |
|----------------|---------------------------------------------------|
| `Space`        | Play / pause                                      |
| `+` (or `=`)   | Speed up by 20% (max 100%)                        |
| `-`            | Slow down by 20% (min 20%)                        |
| `←` / `→`      | Previous / next video                             |
| `0`–`9`        | Assign that digit as the current video's label    |
| `Esc`          | Quit                                              |

No modifier keys are required. The status bar shows a colour-coded label state
(**red `Label: undefined`** until set, **green `Label: N`** once labelled), and
a brief on-video flash confirms each keypress. Speed steps are 20/40/60/80/100%.

### Smooth slow motion on high-fps video

Playback is *frame-paced*. At 100% the app holds real-time wall-clock pace even
on a 155 fps source by skipping frames it can't paint. As you slow down, the
effective rate drops below the display cap and **every frame is rendered** —
giving smooth, evenly-timed slow motion rather than stutter.

### Memory / performance

Frames are downsampled at decode time so the longest edge is at most 960 px
(aspect ratio preserved). A 1800×850 source frame (4.6 MB) decodes to ~960×453
(~1.3 MB), keeping memory low and the repaint cheap. Native resolution is never
upscaled. The cap lives in `classifier/video_decoder.py` (`max_dimension`).

## Output format

A two-column CSV, one row per video:

```csv
video_name,label
clip_001.ts,3
clip_002.ts,1
```

`video_name` is the file name (not the full path). Writes are atomic, so an
interrupted session never corrupts the CSV. Re-labelling a video updates its
existing row (upsert) — there is exactly one row per video. Pointing the app at
an existing CSV resumes from those labels.

## Supported video formats

A broad set of container and stream extensions is accepted, including:

`.mp4 .m4v .mov .qt .mkv .webm .avi .wmv .asf .flv .f4v`
`.mpg .mpeg .mpe .m1v .m2v .mpv .ts .m2ts .mts .m2t .vob .ps`
`.3gp .3g2 .3gpp .ogv .ogg .ogm .rm .rmvb .divx .dv .dvr-ms`
`.mxf .gxf .nut .y4m .yuv .h264 .264 .h265 .265 .hevc .av1 .ivf .m4s`

The extension only decides whether the app will *attempt* a file; actual
playback depends on the codecs OpenCV's bundled FFmpeg supports (which covers
the common cases, including H.264/H.265 in MPEG-TS). The canonical list lives in
`classifier/video_sources.py` (`SUPPORTED_EXTENSIONS`).

## Quick start (run from source)

Requires Python 3.10+. Tkinter must be available (bundled on Windows/macOS; on
Debian/Ubuntu install with `sudo apt install python3-tk`).

**Windows (PowerShell):**

```powershell
python -m venv videoplayer_env
videoplayer_env\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

**Linux / macOS:**

```bash
python3 -m venv videoplayer_env
source videoplayer_env/bin/activate
pip install -r requirements.txt
python main.py
```

## Building a standalone executable

The build bundles everything (Python, OpenCV, FFmpeg) into one file — nothing
needs to be installed on the target machine.

```bash
pip install pyinstaller
pyinstaller VideoPlaybackClassifier.spec
```

Output: `dist/VideoPlaybackClassifier.exe` (Windows) or
`dist/VideoPlaybackClassifier` (Linux).

> PyInstaller does not cross-compile. Build the Windows `.exe` on Windows and
> the Linux binary on Linux.

## Tests

```bash
pip install pytest
python -m pytest tests/ -q
```

The pure-logic and decoder modules are unit tested (40 tests). The decoder
tests synthesize a small video on the fly, so they run on any machine; one
optional test exercises a real dataset path and skips when it isn't present.

## Project layout

```
PurpleSector-VideoLabeller/
├── main.py                       # launcher: python main.py
├── classifier/
│   ├── app.py                    # wires dialog -> playlist -> player
│   ├── tk_launch_dialog.py       # startup folder/file + CSV picker
│   ├── tk_player.py              # playback + keyboard classification + feedback
│   ├── video_decoder.py          # OpenCV decode + decode-time downsampling
│   ├── video_sources.py          # discover/order videos (pure)
│   ├── label_store.py            # CSV upsert persistence + reload
│   └── playback_speed.py         # speed stepping logic (pure)
├── tests/                        # unit tests
├── VideoPlaybackClassifier.spec  # PyInstaller build spec
└── requirements.txt
```
