"""Local-only settings, configurable folders, and system requirements for Centro Lirmi."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Any

import app_paths

FIELDS = ("plantillas", "pie", "sintesis", "monitoreos")

PACKAGES: dict[str, dict[str, str]] = {
    "libreoffice": {
        "winget_id": "TheDocumentFoundation.LibreOffice",
        "official_url": "https://www.libreoffice.org/download/download-libreoffice/",
        "label": "LibreOffice",
    },
    "chrome": {
        "winget_id": "Google.Chrome",
        "official_url": "https://www.google.com/chrome/",
        "label": "Google Chrome",
    },
}

APPROVED_URLS = {info["official_url"] for info in PACKAGES.values()}


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def paths(state: Path | str) -> dict[str, str]:
    state_dir = Path(state)
    defaults = app_paths.ensure_default_folders()
    file = state_dir / "folders.json"
    if not file.exists():
        return defaults
    try:
        values = json.loads(file.read_text(encoding="utf-8"))
    except Exception:
        return defaults
    if not isinstance(values, dict):
        return defaults
    merged = dict(defaults)
    for k in FIELDS:
        v = values.get(k)
        if isinstance(v, str) and v.strip():
            merged[k] = v.strip()
    return merged


def save_paths(state: Path | str, values: dict[str, Any]) -> dict[str, str]:
    state_dir = Path(state)
    unknown = set(values) - set(FIELDS)
    if unknown:
        raise ValueError(f"Claves de carpeta no válidas: {', '.join(sorted(unknown))}")
    current = paths(state_dir)
    for key, value in values.items():
        if not isinstance(value, str):
            raise ValueError(f"Ruta no válida para {key}.")
        raw = value.strip()
        if not raw:
            current[key] = app_paths.ensure_default_folders()[key]
            continue
        candidate = Path(raw)
        if not candidate.is_absolute():
            raise ValueError(f"La ruta de {key} debe ser una carpeta absoluta en Windows.")
        candidate.mkdir(parents=True, exist_ok=True)
        current[key] = str(candidate.resolve())
    _atomic_write_json(state_dir / "folders.json", current)
    return current


def reset_paths(state: Path | str) -> dict[str, str]:
    state_dir = Path(state)
    defaults = app_paths.ensure_default_folders()
    _atomic_write_json(state_dir / "folders.json", defaults)
    return defaults


def get_profile(state: Path | str) -> dict[str, Any]:
    state_dir = Path(state)
    cfg = state_dir / "profile_config.json"
    if not cfg.is_file():
        return {}
    try:
        data = json.loads(cfg.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_profile(state: Path | str, updates: dict[str, Any]) -> dict[str, Any]:
    state_dir = Path(state)
    cur = get_profile(state_dir)
    for k in ("school_name", "teacher_name", "subject", "updates_repo"):
        if k in updates and updates[k] is not None:
            cur[k] = str(updates[k]).strip()
    _atomic_write_json(state_dir / "profile_config.json", cur)
    return cur


def requirements() -> dict[str, Any]:
    req_modules = ("docx", "xlrd", "openpyxl", "pypdf", "requests", "websockets", "reportlab", "matplotlib", "numpy")
    modules = {m: importlib.util.find_spec(m) is not None for m in req_modules}
    missing_modules = [m for m, ok in modules.items() if not ok]
    soffice = app_paths.find_libreoffice()
    browser = app_paths.find_browser()
    winget = shutil.which("winget.exe") or shutil.which("winget")

    items = [
        {
            "id": "python",
            "label": "Entorno Python y bibliotecas",
            "installed": len(missing_modules) == 0,
            "required": True,
            "path": sys.executable,
            "detail": (
                f"Python {sys.version.split()[0]}"
                + (" (empaquetado)" if getattr(sys, "frozen", False) else " (local)")
                + ("" if not missing_modules else f" · Faltan: {', '.join(missing_modules)}")
            ),
            "impact": "Necesario para ejecutar el servidor local, leer planillas XLS/XLSX y generar DOCX e Informe Visual PDF.",
            "can_install": False,
        },
        {
            "id": "browser",
            "label": "Navegador compatible (Chrome / Edge)",
            "installed": bool(browser),
            "required": True,
            "path": browser or "",
            "detail": browser or "No detectado en rutas estándar ni registro de Windows.",
            "impact": "Necesario para abrir la app en ventana dedicada y sincronizar calificaciones directamente con Lirmi.",
            "can_install": True,
            "install_key": "chrome",
            "official_url": PACKAGES["chrome"]["official_url"],
        },
        {
            "id": "libreoffice",
            "label": "LibreOffice (soffice)",
            "installed": bool(soffice),
            "required": False,
            "path": soffice or "",
            "detail": soffice or "No detectado en Program Files ni PATH.",
            "impact": "Opcional. Solo sirve para convertir determinados DOCX a PDF (Eximidos, Lista Completa, Pendientes, Rojos y Monitoreos). No es necesario para generar archivos DOCX ni el Informe Visual PDF.",
            "can_install": True,
            "install_key": "libreoffice",
            "official_url": PACKAGES["libreoffice"]["official_url"],
        },
    ]

    return {
        "python": sys.version.split()[0],
        "frozen": bool(getattr(sys, "frozen", False)),
        "modules": modules,
        "missing_modules": missing_modules,
        "libreoffice": bool(soffice),
        "libreoffice_path": soffice or "",
        "browser": bool(browser),
        "browser_path": browser or "",
        "winget": bool(winget),
        "items": items,
    }


def install(key: str, method: str = "auto") -> dict[str, Any]:
    if key not in PACKAGES:
        raise ValueError("Componente no autorizado para instalación.")
    pkg = PACKAGES[key]
    winget = shutil.which("winget.exe") or shutil.which("winget")

    if method == "url" or not winget:
        url = pkg["official_url"]
        if url not in APPROVED_URLS:
            raise ValueError("URL de descarga no autorizada.")
        webbrowser.open(url, new=2)
        return {
            "ok": True,
            "mode": "official_url",
            "url": url,
            "message": f"Se abrió la descarga oficial de {pkg['label']} en tu navegador.",
        }

    cmd = [
        winget,
        "install",
        "--id",
        pkg["winget_id"],
        "--source",
        "winget",
        "--exact",
        "--interactive",
        "--accept-package-agreements",
        "--accept-source-agreements",
    ]
    result = subprocess.run(cmd, timeout=900, check=False)
    if result.returncode != 0:
        url = pkg["official_url"]
        return {
            "ok": False,
            "mode": "winget_failed",
            "returncode": result.returncode,
            "url": url,
            "message": f"WinGet no completó la instalación de {pkg['label']} (código {result.returncode}). Puedes usar la descarga oficial.",
        }
    return {
        "ok": True,
        "mode": "winget",
        "message": f"{pkg['label']} instalado correctamente. Vuelve a comprobar requisitos.",
    }


def open_folder_in_explorer(folder_path: str | Path) -> str:
    target = Path(folder_path)
    target.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        os.startfile(str(target))  # type: ignore[attr-defined]
    return str(target)


def choose_folder(initial_dir: str | None = None) -> str:
    init_escaped = (initial_dir or "").replace("'", "''")
    script = f"""
Add-Type -AssemblyName System.Windows.Forms
$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.Description = 'Centro Lirmi - elige una carpeta'
if ('{init_escaped}' -ne '' -and (Test-Path -LiteralPath '{init_escaped}')) {{
    $dialog.SelectedPath = '{init_escaped}'
}}
if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {{
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    [Console]::Write($dialog.SelectedPath)
}}
"""
    executor = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    call = subprocess.run(
        [str(executor), "-NoProfile", "-STA", "-Command", script],
        stdout=subprocess.PIPE,
        encoding="utf-8",
        timeout=180,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return call.stdout.strip()
