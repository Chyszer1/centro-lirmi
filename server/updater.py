"""GitHub Releases self-updater with SHA-256 verification, data backup, and rollback."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

import app_paths
import desktop_settings
import version

SEMVER_RE = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
ALLOWED_UPDATE_HOSTS = ("github.com", "api.github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")


def parse_semver(raw: str) -> tuple[int, int, int]:
    m = SEMVER_RE.search(str(raw or ""))
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def _resolve_repo(data_dir: Path | str) -> str:
    profile = desktop_settings.get_profile(data_dir)
    custom = str(profile.get("updates_repo") or "").strip()
    if custom and "/" in custom:
        return custom
    return version.get_github_repo()


def _is_approved_url(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    if os.environ.get("CENTRO_LIRMI_UPDATE_MANIFEST_URL"):
        # Allow local/test URLs only when explicitly configured via test manifest env
        return parsed.scheme in ("http", "https", "file")
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in ALLOWED_UPDATE_HOSTS)


def _fetch_bytes(url: str, timeout: int = 30) -> bytes:
    if not _is_approved_url(url):
        raise ValueError(f"URL de actualización no autorizada: {url}")
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"CentroLirmi/{version.APP_VERSION}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _parse_sha256_text(text: str, asset_name: str) -> str:
    for line in text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        m = re.match(r"^([a-fA-F0-9]{64})(?:\s+\*?(.+))?$", clean)
        if m:
            digest = m.group(1).lower()
            fname = (m.group(2) or "").strip()
            if not fname or fname == asset_name or fname.endswith("/" + asset_name):
                return digest
    return ""


def _latest_rollback_backup(data_dir: Path | str) -> dict[str, Any] | None:
    backups_dir = app_paths.get_backups_dir(data_dir)
    candidates = sorted(
        [p for p in backups_dir.glob("app-prev-*") if p.is_dir()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for cand in candidates:
        meta_file = cand / "rollback_meta.json"
        if meta_file.is_file():
            try:
                meta = json.loads(meta_file.read_text(encoding="utf-8-sig"))
                return {"path": str(cand), "version": meta.get("version", cand.name.replace("app-prev-", ""))}
            except Exception:
                pass
        return {"path": str(cand), "version": cand.name.replace("app-prev-", "")}
    return None


def get_last_update_status(data_dir: Path | str) -> dict[str, Any] | None:
    status_file = app_paths.get_backups_dir(data_dir) / "last_update_status.json"
    if not status_file.is_file():
        return None
    try:
        return json.loads(status_file.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def can_self_update() -> bool:
    return bool(getattr(sys, "frozen", False)) or os.environ.get("CENTRO_LIRMI_ALLOW_DEV_UPDATE") == "1"


def check_updates(data_dir: Path | str) -> dict[str, Any]:
    repo = _resolve_repo(data_dir)
    manifest_override = os.environ.get("CENTRO_LIRMI_UPDATE_MANIFEST_URL")
    api_url = manifest_override or f"https://api.github.com/repos/{repo}/releases/latest"

    rollback = _latest_rollback_backup(data_dir)
    last_status = get_last_update_status(data_dir)

    try:
        raw = _fetch_bytes(api_url, timeout=15)
        rel = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {
                "ok": True,
                "repo": repo,
                "current_version": version.APP_VERSION,
                "latest_version": version.APP_VERSION,
                "update_available": False,
                "self_update_supported": can_self_update(),
                "has_rollback": bool(rollback),
                "rollback_version": rollback["version"] if rollback else "",
                "last_update_status": last_status,
                "message": "Aún no hay versiones publicadas en GitHub Releases.",
            }
        raise ValueError(f"GitHub respondió HTTP {exc.code} al consultar actualizaciones.") from exc
    except Exception as exc:
        raise ValueError(f"No se pudo consultar actualizaciones: {exc}") from exc

    tag = str(rel.get("tag_name") or "").strip()
    latest_ver = tag.lstrip("v") or version.APP_VERSION
    assets = rel.get("assets") or []

    zip_asset = None
    exe_asset = None
    sha_asset = None
    for a in assets:
        name = str(a.get("name") or "")
        low = name.lower()
        if low.endswith(".zip") and ("app" in low or "centro-lirmi" in low or not zip_asset):
            zip_asset = a
        elif low.endswith(".exe") and ("setup" in low or "instalador" in low or not exe_asset):
            exe_asset = a
        elif low.endswith(".sha256") or "sha256sums" in low:
            sha_asset = a

    chosen = zip_asset or exe_asset
    sha256 = ""
    if chosen:
        digest_raw = str(chosen.get("digest") or "")
        if digest_raw.startswith("sha256:"):
            sha256 = digest_raw.split(":", 1)[1].strip().lower()
        elif re.fullmatch(r"[a-fA-F0-9]{64}", str(chosen.get("sha256") or "")):
            sha256 = str(chosen["sha256"]).lower()
        if not sha256 and sha_asset and sha_asset.get("browser_download_url"):
            try:
                sha_txt = _fetch_bytes(str(sha_asset["browser_download_url"]), timeout=15).decode("utf-8", "replace")
                sha256 = _parse_sha256_text(sha_txt, str(chosen.get("name") or ""))
            except Exception:
                sha256 = ""

    available = parse_semver(latest_ver) > parse_semver(version.APP_VERSION)
    return {
        "ok": True,
        "repo": repo,
        "current_version": version.APP_VERSION,
        "latest_version": latest_ver,
        "tag_name": tag,
        "update_available": available,
        "release_notes": str(rel.get("body") or "")[:1200],
        "published_at": str(rel.get("published_at") or ""),
        "html_url": str(rel.get("html_url") or f"https://github.com/{repo}/releases"),
        "asset_name": str(chosen.get("name") or "") if chosen else "",
        "asset_url": str(chosen.get("browser_download_url") or "") if chosen else "",
        "sha256": sha256,
        "self_update_supported": can_self_update() and bool(zip_asset),
        "has_rollback": bool(rollback),
        "rollback_version": rollback["version"] if rollback else "",
        "last_update_status": last_status,
        "message": (
            f"Nueva versión disponible: {latest_ver}"
            if available
            else f"Ya tienes la última versión ({version.APP_VERSION})."
        ),
    }


def backup_data_dir(data_dir: Path | str, label: str) -> Path:
    src = Path(data_dir)
    backups_dir = app_paths.get_backups_dir(src)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = backups_dir / f"data-{label}-{stamp}"
    dest.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name in ("backups", "chrome_lirmi_profile", "lo_profile", "cdp_latest_xls"):
            continue
        if item.is_file():
            shutil.copy2(item, dest / item.name)
    # Keep at most last 5 data backups
    existing = sorted([p for p in backups_dir.glob("data-*") if p.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)
    for old in existing[5:]:
        shutil.rmtree(old, ignore_errors=True)
    return dest


def verify_sha256(file_path: Path, expected_sha256: str) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    actual = h.hexdigest().lower()
    if expected_sha256 and actual != expected_sha256.lower():
        raise ValueError(f"Fallo de integridad SHA-256: esperado {expected_sha256}, recibido {actual}.")
    return actual


def _validate_zip_package(zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        if not names:
            raise ValueError("El paquete de actualización está vacío.")
        for n in names:
            norm = n.replace("\\", "/")
            if norm.startswith("/") or ".." in norm.split("/"):
                raise ValueError(f"Entrada insegura en paquete de actualización: {n}")
        has_entry = any(
            n.lower().endswith(("centrolirmi.exe", "launcher.py", "server/local_web_server.py"))
            for n in names
        )
        if not has_entry:
            raise ValueError("El paquete ZIP no contiene un ejecutable o servidor válido de Centro Lirmi.")


def _spawn_swap_script(
    script_path: Path,
    app_dir: Path,
    staging_extract_dir: Path,
    backup_app_dir: Path,
    status_file: Path,
    data_dir: Path,
    target_version: str,
    old_pid: int,
    launch_exe: str,
    launch_args: list[str],
    is_rollback: bool = False,
) -> None:
    args_ps = ", ".join("'" + a.replace("'", "''") + "'" for a in launch_args)
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$logFile = '{str(script_path.with_suffix(".log")).replace("'", "''")}'
function Log([string]$msg) {{
    Add-Content -LiteralPath $logFile -Value ("$(Get-Date -Format 's') " + $msg) -Encoding UTF8
}}
$oldPid = {old_pid}
$appDir = '{str(app_dir).replace("'", "''")}'
$newDir = '{str(staging_extract_dir).replace("'", "''")}'
$backupDir = '{str(backup_app_dir).replace("'", "''")}'
$statusFile = '{str(status_file).replace("'", "''")}'
$dataDir = '{str(data_dir).replace("'", "''")}'
$launchExe = '{launch_exe.replace("'", "''")}'
$launchArgs = @({args_ps})
$isRollback = ${str(is_rollback).lower()}

Log "Starting swap oldPid=$oldPid isRollback=$isRollback appDir=$appDir newDir=$newDir"
for ($i = 0; $i -lt 60; $i++) {{
    if (-not (Get-Process -Id $oldPid -ErrorAction SilentlyContinue)) {{ break }}
    Start-Sleep -Milliseconds 250
}}
Start-Sleep -Milliseconds 500

if ($launchExe -notmatch 'pythonw?(\\.exe)?$') {{
    try {{
        Add-Type -TypeDefinition @"
using System;
using System.Diagnostics;
using System.Text;
using System.Runtime.InteropServices;
public static class CentroLirmiWindowCloser {{
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);
    public static int CloseMatching() {{
        int closed = 0;
        EnumWindows((hWnd, lParam) => {{
            if (!IsWindowVisible(hWnd)) return true;
            var sb = new StringBuilder(256);
            GetWindowText(hWnd, sb, sb.Capacity);
            var title = sb.ToString();
            if (string.IsNullOrEmpty(title)) return true;
            bool titleMatches = title.Equals("Centro Lirmi · Ferpalette", StringComparison.OrdinalIgnoreCase)
                || title.Equals("Centro Lirmi", StringComparison.OrdinalIgnoreCase)
                || title.StartsWith("Centro Lirmi · Ferpalette - ", StringComparison.OrdinalIgnoreCase);
            if (!titleMatches) return true;
            uint pid = 0;
            GetWindowThreadProcessId(hWnd, out pid);
            if (pid == 0) return true;
            try {{
                var pname = Process.GetProcessById((int)pid).ProcessName;
                bool isBrowser = pname.Equals("chrome", StringComparison.OrdinalIgnoreCase)
                    || pname.Equals("msedge", StringComparison.OrdinalIgnoreCase)
                    || pname.Equals("brave", StringComparison.OrdinalIgnoreCase)
                    || pname.Equals("CentroLirmi", StringComparison.OrdinalIgnoreCase);
                if (!isBrowser) return true;
            }} catch {{ return true; }}
            PostMessage(hWnd, 0x0010, IntPtr.Zero, IntPtr.Zero);
            closed++;
            return true;
        }}, IntPtr.Zero);
        return closed;
    }}
}}
"@ -ErrorAction SilentlyContinue
        $closedCount = [CentroLirmiWindowCloser]::CloseMatching()
        Log "Closed $closedCount previous Centro Lirmi window(s)"
    }} catch {{
        Log ("Window close skipped: " + $_.Exception.Message)
    }}
}}

function Stop-AppProcesses([string]$targetAppDir) {{
    $normDir = $targetAppDir.TrimEnd([char[]]@([char]92, [char]47)) + [char]92
    for ($round = 0; $round -lt 10; $round++) {{
        $procs = @()
        try {{
            $procs = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {{
                $_.ExecutablePath -and $_.ExecutablePath.StartsWith($normDir, [StringComparison]::OrdinalIgnoreCase)
            }})
        }} catch {{
            $procs = @()
        }}
        if ($procs.Count -eq 0) {{ return }}
        foreach ($p in $procs) {{
            try {{
                Log ("Stopping lingering process pid=" + $p.ProcessId + " exe=" + $p.ExecutablePath)
                Stop-Process -Id ([int]$p.ProcessId) -Force -ErrorAction SilentlyContinue
            }} catch {{}}
        }}
        Start-Sleep -Milliseconds 400
    }}
}}

function Launch-Detached([string]$exe, [string[]]$argsList, [string]$workDir) {{
    $quoted = @()
    foreach ($a in $argsList) {{
        if ($a.IndexOfAny([char[]]@(' ', [char]9, '"')) -ge 0) {{
            $quoted += ('"' + ($a -replace '"', '\\"') + '"')
        }} else {{
            $quoted += $a
        }}
    }}
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.Arguments = ($quoted -join ' ')
    $psi.WorkingDirectory = $workDir
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    [System.Diagnostics.Process]::Start($psi) | Out-Null
}}

function Copy-Tree([string]$src, [string]$dst) {{
    New-Item -ItemType Directory -Path $dst -Force | Out-Null
    for ($attempt = 0; $attempt -lt 20; $attempt++) {{
        try {{
            Get-ChildItem -LiteralPath $dst -Force | ForEach-Object {{
                Remove-Item -LiteralPath $_.FullName -Recurse -Force
            }}
            break
        }} catch {{
            if ($attempt -eq 19) {{ throw }}
            Stop-AppProcesses $appDir
            Start-Sleep -Milliseconds 350
        }}
    }}
    Copy-Item -Path (Join-Path $src '*') -Destination $dst -Recurse -Force
}}

function Move-Aside([string]$targetDir) {{
    if (-not (Test-Path -LiteralPath $targetDir)) {{ return '' }}
    $aside = $targetDir.TrimEnd([char[]]@([char]92, [char]47)) + '.old-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    for ($attempt = 0; $attempt -lt 20; $attempt++) {{
        try {{
            Move-Item -LiteralPath $targetDir -Destination $aside -Force
            return $aside
        }} catch {{
            if ($attempt -eq 19) {{ throw }}
            Stop-AppProcesses $targetDir
            Start-Sleep -Milliseconds 350
        }}
    }}
    return ''
}}

function Write-Utf8NoBom([string]$path, [string]$text) {{
    [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
}}

$asideDir = ''
try {{
    Stop-AppProcesses $appDir
    if (-not $isRollback) {{
        Copy-Tree $appDir $backupDir
        $metaJson = @{{ version = '{version.APP_VERSION}'; created_at = (Get-Date).ToString('s') }} | ConvertTo-Json
        Write-Utf8NoBom (Join-Path $backupDir 'rollback_meta.json') $metaJson
        Log "Backed up previous app to $backupDir"
    }}
    $asideDir = Move-Aside $appDir
    New-Item -ItemType Directory -Path $appDir -Force | Out-Null
    Copy-Item -Path (Join-Path $newDir '*') -Destination $appDir -Recurse -Force
    Log "Copied new app into $appDir"

    if ($launchExe -notmatch 'pythonw?(\\.exe)?$') {{
        try {{
            $wsh = New-Object -ComObject WScript.Shell
            $lnkDirs = @(
                [Environment]::GetFolderPath('Desktop'),
                [Environment]::GetFolderPath('CommonDesktopDirectory'),
                (Join-Path ([Environment]::GetFolderPath('Programs')) 'Centro Lirmi')
            ) | Where-Object {{ $_ -and (Test-Path -LiteralPath $_) }} | Select-Object -Unique
            foreach ($ld in $lnkDirs) {{
                Get-ChildItem -LiteralPath $ld -Filter '*Centro*Lirmi*.lnk' -ErrorAction SilentlyContinue | ForEach-Object {{
                    try {{
                        $sc = $wsh.CreateShortcut($_.FullName)
                        if ($sc.IconLocation -like '*centro_lirmi.ico*') {{
                            $sc.IconLocation = (Join-Path $appDir 'CentroLirmi.exe') + ',0'
                            $sc.Save()
                        }}
                    }} catch {{}}
                }}
            }}
        }} catch {{}}
    }}

    Launch-Detached $launchExe $launchArgs $appDir
    Log "Launched $launchExe"

    $healthy = $false
    $runtimeFile = Join-Path $dataDir 'centro_lirmi_runtime.json'
    for ($j = 0; $j -lt 60; $j++) {{
        Start-Sleep -Milliseconds 250
        if (Test-Path -LiteralPath $runtimeFile) {{
            try {{
                $rt = Get-Content -LiteralPath $runtimeFile -Raw | ConvertFrom-Json
                if ($rt.port) {{
                    $resp = Invoke-WebRequest -Uri ("http://127.0.0.1:" + $rt.port + "/api/health") -UseBasicParsing -TimeoutSec 2
                    if ($resp.StatusCode -eq 200) {{
                        $healthy = $true
                        break
                    }}
                }}
            }} catch {{}}
        }}
    }}

    if (-not $healthy) {{
        throw "La nueva versión no respondió a /api/health."
    }}
    Log "Health check OK"
    if ($asideDir -and (Test-Path -LiteralPath $asideDir)) {{
        Remove-Item -LiteralPath $asideDir -Recurse -Force -ErrorAction SilentlyContinue
    }}

    $actionName = if ($isRollback) {{ 'rollback' }} else {{ 'update' }}
    $okJson = @{{
        ok = $true
        action = $actionName
        version = '{target_version}'
        timestamp = (Get-Date).ToString('s')
    }} | ConvertTo-Json
    Write-Utf8NoBom $statusFile $okJson
}} catch {{
    $errMsg = $_.Exception.Message
    Log "ERROR: $errMsg"
    if (-not $isRollback -and (Test-Path -LiteralPath $backupDir)) {{
        try {{
            Stop-AppProcesses $appDir
            if ($asideDir -and (Test-Path -LiteralPath $asideDir)) {{
                if (Test-Path -LiteralPath $appDir) {{
                    Remove-Item -LiteralPath $appDir -Recurse -Force -ErrorAction SilentlyContinue
                }}
                Move-Item -LiteralPath $asideDir -Destination $appDir -Force
            }} else {{
                Copy-Tree $backupDir $appDir
            }}
            Launch-Detached $launchExe $launchArgs $appDir
            Log "Rollback launched"
        }} catch {{
            Log ("Rollback error: " + $_.Exception.Message)
        }}
    }}
    $actionName = if ($isRollback) {{ 'rollback' }} else {{ 'update' }}
    $errJson = @{{
        ok = $false
        action = $actionName
        version = '{target_version}'
        rolled_back = (-not $isRollback)
        error = $errMsg
        timestamp = (Get-Date).ToString('s')
    }} | ConvertTo-Json
    Write-Utf8NoBom $statusFile $errJson
}}
"""
    script_path.parent.mkdir(parents=True, exist_ok=True)
    script_path.write_text(ps_script, encoding="utf-8")

    ps_exe = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
    subprocess.Popen(
        [str(ps_exe), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
        cwd=str(script_path.parent),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        close_fds=True,
        creationflags=creationflags,
    )


def _launch_command_for_app(app_dir: Path, data_dir: Path) -> tuple[str, list[str]]:
    if getattr(sys, "frozen", False):
        exe_name = Path(sys.executable).name
        target = app_dir / exe_name
        if not target.is_file():
            target = app_dir / "CentroLirmi.exe"
        return (str(target), ["--data-dir", str(data_dir)])
    launcher_py = app_dir / "launcher.py"
    if launcher_py.is_file():
        return (sys.executable, [str(launcher_py), "--data-dir", str(data_dir)])
    return (sys.executable, [str(app_dir / "server" / "local_web_server.py"), "--data-dir", str(data_dir)])


def apply_update(data_dir: Path | str, shutdown_cb: Any = None) -> dict[str, Any]:
    info = check_updates(data_dir)
    if not info.get("update_available"):
        return {"ok": False, "message": info.get("message") or "No hay actualizaciones disponibles."}
    if not can_self_update():
        return {
            "ok": False,
            "mode": "manual_release",
            "html_url": info.get("html_url"),
            "message": "En modo desarrollo no se reemplaza la carpeta de código fuente. Descarga el instalador desde GitHub Releases.",
        }
    asset_url = info.get("asset_url") or ""
    expected_sha = info.get("sha256") or ""
    if not asset_url or not str(info.get("asset_name", "")).lower().endswith(".zip"):
        return {
            "ok": False,
            "mode": "manual_release",
            "html_url": info.get("html_url"),
            "message": "El release no incluye paquete .zip de auto-actualización. Usa el instalador en GitHub Releases.",
        }
    if not expected_sha:
        raise ValueError("El release no incluye hash SHA-256 verificable; actualización cancelada por seguridad.")

    data_path = Path(data_dir)
    backups_dir = app_paths.get_backups_dir(data_path)
    staging = backups_dir / "staging"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)

    pkg_path = staging / info["asset_name"]
    pkg_bytes = _fetch_bytes(asset_url, timeout=120)
    pkg_path.write_bytes(pkg_bytes)
    verify_sha256(pkg_path, expected_sha)
    _validate_zip_package(pkg_path)

    extract_dir = staging / "extracted"
    with zipfile.ZipFile(pkg_path, "r") as zf:
        zf.extractall(extract_dir)
    # If zip wraps everything inside a single top folder, unwrap it
    top_items = list(extract_dir.iterdir())
    if len(top_items) == 1 and top_items[0].is_dir():
        extract_dir = top_items[0]

    backup_data_dir(data_path, f"pre-{info['latest_version']}")
    app_dir = app_paths.get_install_dir()
    backup_app_dir = backups_dir / f"app-prev-{version.APP_VERSION}"
    status_file = backups_dir / "last_update_status.json"
    if status_file.is_file():
        status_file.unlink(missing_ok=True)
    launch_exe, launch_args = _launch_command_for_app(app_dir, data_path)

    _spawn_swap_script(
        script_path=staging / "apply_update.ps1",
        app_dir=app_dir,
        staging_extract_dir=extract_dir,
        backup_app_dir=backup_app_dir,
        status_file=status_file,
        data_dir=data_path,
        target_version=info["latest_version"],
        old_pid=os.getpid(),
        launch_exe=launch_exe,
        launch_args=launch_args,
        is_rollback=False,
    )
    if callable(shutdown_cb):
        shutdown_cb()

    return {
        "ok": True,
        "restarting": True,
        "target_version": info["latest_version"],
        "message": f"Actualización a {info['latest_version']} verificada (SHA-256). Reiniciando Centro Lirmi...",
    }


def rollback_update(data_dir: Path | str, shutdown_cb: Any = None) -> dict[str, Any]:
    if not can_self_update():
        raise ValueError("El rollback automático solo aplica en la versión instalada.")
    rb = _latest_rollback_backup(data_dir)
    if not rb:
        raise ValueError("No hay una versión anterior respaldada para restaurar.")

    data_path = Path(data_dir)
    backups_dir = app_paths.get_backups_dir(data_path)
    staging = backups_dir / "staging"
    staging.mkdir(parents=True, exist_ok=True)
    app_dir = app_paths.get_install_dir()
    status_file = backups_dir / "last_update_status.json"
    launch_exe, launch_args = _launch_command_for_app(app_dir, data_path)

    _spawn_swap_script(
        script_path=staging / "apply_rollback.ps1",
        app_dir=app_dir,
        staging_extract_dir=Path(rb["path"]),
        backup_app_dir=Path(rb["path"]),
        status_file=status_file,
        data_dir=data_path,
        target_version=rb["version"],
        old_pid=os.getpid(),
        launch_exe=launch_exe,
        launch_args=launch_args,
        is_rollback=True,
    )
    if callable(shutdown_cb):
        shutdown_cb()

    return {
        "ok": True,
        "restarting": True,
        "target_version": rb["version"],
        "message": f"Restaurando versión anterior ({rb['version']}) sin modificar datos...",
    }
