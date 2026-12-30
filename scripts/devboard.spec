# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller recipe for the folder-based Windows build of DevBoard."""

from pathlib import Path
import os

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

ROOT = Path(SPECPATH).resolve().parent
VERSION = os.environ.get("DEVBOARD_VERSION") or "0.0.0"
parts = [int(part) for part in VERSION.split(".")]
parts = (parts + [0, 0, 0, 0])[:4]

version_info = VSVersionInfo(
    ffi=FixedFileInfo(
        filevers=tuple(parts),
        prodvers=tuple(parts),
        mask=0x3F,
        flags=0x0,
        OS=0x40004,
        fileType=0x1,
        subtype=0x0,
        date=(0, 0),
    ),
    kids=[
        StringFileInfo(
            [
                StringTable(
                    "080404b0",
                    [
                        StringStruct("CompanyName", "DevBoard contributors"),
                        StringStruct("FileDescription", "DevBoard 本地需求管理工具"),
                        StringStruct("FileVersion", VERSION),
                        StringStruct("InternalName", "DevBoard"),
                        StringStruct("LegalCopyright", "Copyright (c) 2026 DevBoard contributors"),
                        StringStruct("OriginalFilename", "DevBoard.exe"),
                        StringStruct("ProductName", "DevBoard"),
                        StringStruct("ProductVersion", VERSION),
                    ],
                )
            ]
        ),
        VarFileInfo([VarStruct("Translation", [2052, 1200])]),
    ],
)

analysis = Analysis(
    [str(ROOT / "backend" / "server.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[(str(ROOT / "frontend" / "dist"), "frontend/dist")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pydoc", "doctest"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="DevBoard",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "devboard.ico"),
    version=version_info,
)

coll = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="DevBoard",
)
