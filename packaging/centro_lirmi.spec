# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Centro Lirmi (standalone Windows onedir bundle)."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

ROOT = Path(SPECPATH).resolve().parent

datas = [
    (str(ROOT / "ui" / "app.html"), "ui"),
    (str(ROOT / "assets" / "centro_lirmi.ico"), "assets"),
    (str(ROOT / "assets" / "centro_lirmi.png"), "assets"),
    (str(ROOT / "assets" / "logo.svg"), "assets"),
    (str(ROOT / "assets" / "templates" / "monitoreo-base.docx"), "assets/templates"),
    (str(ROOT / "assets" / "templates" / "monitoreo-anual.docx"), "assets/templates"),
    (str(ROOT / "server"), "server"),
] + collect_data_files("certifi")

hiddenimports = [
    "app_paths",
    "app_server",
    "desktop_settings",
    "engine",
    "lirmi_cdp_sync",
    "local_web_server",
    "monitoreo_engine",
    "pending_tracker",
    "rice_engine",
    "updater",
    "version",
    "certifi",
    "docx",
    "xlrd",
    "openpyxl",
    "pypdf",
    "requests",
    "websockets",
    "reportlab",
    "matplotlib",
    "matplotlib.backends.backend_agg",
    "numpy",
]

a = Analysis(
    [str(ROOT / "launcher.py")],
    pathex=[str(ROOT), str(ROOT / "server")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "PyQt5", "PySide6", "IPython", "pytest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CentroLirmi",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ROOT / "assets" / "centro_lirmi.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="CentroLirmi",
)
