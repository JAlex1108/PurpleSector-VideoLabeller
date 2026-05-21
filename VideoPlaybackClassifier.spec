# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Video Playback Classifier.

Produces a single self-contained executable (onefile). Playback is handled by
OpenCV (which bundles its own FFmpeg), and the GUI is Tkinter (bundled with
CPython). OpenCV decodes the MPEG-TS / H.264 source files — including unusual
frame rates and resolutions — that Qt's multimedia backend silently refused.

Build with:
    pyinstaller VideoPlaybackClassifier.spec
"""

from PyInstaller.utils.hooks import collect_dynamic_libs

block_cipher = None

# OpenCV ships FFmpeg as a bundled shared library; collect it explicitly so
# video decoding works in the frozen build.
binaries = collect_dynamic_libs("cv2")

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=binaries,
    datas=[],
    hiddenimports=[
        "cv2",
        "numpy",
        "PIL",
        "PIL._tkinter_finder",  # ensures Pillow's Tk bridge is bundled
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Trim heavy libraries we do not use to keep the binary lean.
        "matplotlib",
        "scipy",
        "pandas",
        "PySide6",
        "PyQt5",
        "PyQt6",
    ],
    noarchive=False,
    cipher=block_cipher,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="VideoPlaybackClassifier",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX can corrupt native DLLs (OpenCV/FFmpeg) and break loading.
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # GUI app: no console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
