"""Automated verification tests for Centro Lirmi using 100% fictitious data."""

from __future__ import annotations

import ctypes
import hashlib
import http.server
import json
import os
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = REPO_ROOT / "server"
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(SERVER_DIR))

import app_paths  # noqa: E402
import desktop_settings  # noqa: E402
import engine  # noqa: E402
import launcher  # noqa: E402
import lirmi_cdp_sync  # noqa: E402
import local_web_server  # noqa: E402
import monitoreo_engine  # noqa: E402
import pending_tracker  # noqa: E402
import rice_engine  # noqa: E402
import updater  # noqa: E402
import version  # noqa: E402

app_server = local_web_server.app_server


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


def _make_bundle_zip(src_root: Path, out_zip: Path, override_version: str | None = None, break_launcher: bool = False) -> str:
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in ("launcher.py", "ui/app.html", "assets/centro_lirmi.ico", "assets/centro_lirmi.png", "assets/logo.svg", "assets/templates/monitoreo-base.docx", "assets/templates/monitoreo-anual.docx"):
            p = src_root / rel
            if rel == "launcher.py" and break_launcher:
                zf.writestr(rel, "import sys\nsys.exit(1)\n")
            else:
                zf.write(p, rel)
        for py in (src_root / "server").glob("*.py"):
            rel = f"server/{py.name}"
            if py.name == "version.py" and override_version:
                txt = py.read_text(encoding="utf-8").replace(f'APP_VERSION = "{version.APP_VERSION}"', f'APP_VERSION = "{override_version}"')
                zf.writestr(rel, txt)
            else:
                zf.write(py, rel)
    return hashlib.sha256(out_zip.read_bytes()).hexdigest().lower()


def _wait_health(runtime_file: Path, expected_version: str | None = None, timeout: float = 18.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if runtime_file.is_file():
            try:
                rt = json.loads(runtime_file.read_text(encoding="utf-8"))
                port = int(rt.get("port") or 0)
                if port > 0:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1.5) as resp:
                        if resp.status == 200:
                            data = json.loads(resp.read().decode("utf-8"))
                            if expected_version is None or data.get("version") == expected_version:
                                return data
            except Exception:
                pass
        time.sleep(0.25)
    raise AssertionError(f"Server did not become healthy (expected_version={expected_version})")


def _kill_pid(pid: int) -> None:
    if pid <= 0:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/F", "/T"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if not ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == STILL_ACTIVE
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class CentroLirmiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="centro_lirmi_test_"))
        self.env_patch = mock.patch.dict(
            os.environ,
            {
                "CENTRO_LIRMI_ROOT": str(self.tmp),
                "CENTRO_LIRMI_DATA_DIR": str(self.tmp / "data"),
            },
        )
        self.env_patch.start()
        self.data_dir = Path(app_paths.get_default_data_dir())
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        self.env_patch.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_empty_initial_state_and_default_folders(self) -> None:
        payload = engine.load_dataset(str(self.data_dir))
        self.assertIsNone(payload["updated_at"])
        self.assertEqual(payload["courses"], [])

        folders = desktop_settings.paths(self.data_dir)
        docs_root = str(self.tmp / "Documentos Institucionales")
        self.assertTrue(folders["plantillas"].startswith(docs_root))
        self.assertTrue(folders["pie"].startswith(docs_root))
        self.assertTrue(folders["sintesis"].startswith(docs_root))
        self.assertTrue(folders["monitoreos"].startswith(docs_root))
        for p in folders.values():
            self.assertTrue(Path(p).is_dir())

        custom_out = self.tmp / "CustomExports"
        saved = desktop_settings.save_paths(self.data_dir, {"sintesis": str(custom_out)})
        self.assertEqual(saved["sintesis"], str(custom_out.resolve()))
        self.assertEqual(desktop_settings.paths(self.data_dir)["sintesis"], str(custom_out.resolve()))

        reset = desktop_settings.reset_paths(self.data_dir)
        self.assertTrue(reset["sintesis"].startswith(docs_root))

    def test_ui_app_html_is_valid_js_without_marker(self) -> None:
        html_path = REPO_ROOT / "ui" / "app.html"
        self.assertTrue(html_path.is_file())
        html = html_path.read_text(encoding="utf-8")
        self.assertNotIn("<!--APP_SCRIPT-->", html)
        start = html.index("<script>") + len("<script>")
        end = html.rindex("</script>")
        js = html[start:end]
        self.assertGreater(len(js), 50000)
        node = shutil.which("node")
        if node:
            js_file = self.tmp / "bundle_check.js"
            js_file.write_text(js, encoding="utf-8")
            chk = subprocess.run([node, "--check", str(js_file)], capture_output=True, text=True)
            self.assertEqual(chk.returncode, 0, msg=chk.stderr)

    def test_sanitized_template_has_no_legacy_names(self) -> None:
        tpl = REPO_ROOT / "assets" / "templates" / "monitoreo-base.docx"
        self.assertTrue(tpl.is_file())
        with zipfile.ZipFile(tpl, "r") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
            core = zf.read("docProps/core.xml").decode("utf-8")
        self.assertNotIn("Fernando", xml)
        self.assertNotIn("Fernando", core)
        self.assertNotIn("Santa", xml)
        self.assertNotIn("word/media/image1.png", zf.namelist())

    def test_fictitious_reports_and_monitoreo_without_libreoffice(self) -> None:
        desktop_settings.save_profile(
            self.data_dir,
            {"school_name": "Escuela Ficticia Sur", "teacher_name": "Docente Prueba"},
        )
        fictitious_payload = {
            "updated_at": "10-12-2026",
            "subject": "Matemática Ficticia",
            "periodo": "SEGUNDO SEMESTRE - 2026",
            "teacher_name": "Docente Prueba",
            "courses": [
                {
                    "course": {"idx": 1, "grupo_id": 0, "name": "4° Básico Ficticio", "short": "4° Fic", "xls": "ficticio.xls"},
                    "calif_headers": ["Calif 1", "Calif 2", "Calif 3"],
                    "students": [
                        {
                            "n_lista": 1,
                            "nombre": "ESTUDIANTE FICTICIO UNO",
                            "x1": 6.2,
                            "grades": {"Calif 1": 6.5, "Calif 2": 6.6, "Calif 3": None},
                            "missing": ["Calif 3"],
                            "x2": 6.6,
                            "xf": 6.4,
                            "retirado": False,
                            "pie_dom": False,
                            "pie_pdf": False,
                        },
                        {
                            "n_lista": 2,
                            "nombre": "ESTUDIANTE FICTICIO DOS",
                            "x1": 3.5,
                            "grades": {"Calif 1": 3.2, "Calif 2": None, "Calif 3": 3.8},
                            "missing": ["Calif 2"],
                            "x2": 3.5,
                            "xf": 3.5,
                            "retirado": False,
                            "pie_dom": True,
                            "pie_pdf": True,
                        },
                    ],
                }
            ],
        }
        engine.save_dataset(str(self.data_dir), fictitious_payload)

        ev = engine.evaluate_dataset(fictitious_payload, data_dir=str(self.data_dir))
        self.assertEqual(ev["school_name"], "Escuela Ficticia Sur")
        self.assertEqual(ev["teacher_name"], "Docente Prueba")
        self.assertEqual(ev["totals"]["act"], 2)

        out_dir = desktop_settings.paths(self.data_dir)["sintesis"]
        with mock.patch("app_paths.find_libreoffice", return_value=None):
            files = engine.generate_reports(ev, ["all"], out_dir, str(self.data_dir))
        self.assertEqual(len(files), 5)  # 4 DOCX + 1 Visual PDF even without LibreOffice
        for f in files:
            self.assertTrue(Path(f).is_file())

        mon = monitoreo_engine.get_all_monitoreos(str(self.data_dir))
        self.assertEqual(len(mon["courses"]), 1)
        mon_out = desktop_settings.paths(self.data_dir)["monitoreos"]
        with mock.patch("app_paths.find_libreoffice", return_value=None):
            mon_files = monitoreo_engine.generate_monitoreo_docx(mon["courses"][0], mon_out, str(self.data_dir))
        self.assertEqual(len(mon_files), 1)
        self.assertTrue(Path(mon_files[0]).is_file())

    def test_requirements_report_structure(self) -> None:
        reqs = desktop_settings.requirements()
        self.assertIn("items", reqs)
        ids = {i["id"] for i in reqs["items"]}
        self.assertEqual(ids, {"python", "browser", "libreoffice"})
        lo = next(i for i in reqs["items"] if i["id"] == "libreoffice")
        self.assertIn("DOCX", lo["impact"])
        self.assertIn("PDF", lo["impact"])

    def test_reprocess_xls_merges_lirmi_pie_and_withdrawn_flags(self) -> None:
        xls_dir = self.tmp / "xls_in"
        xls_dir.mkdir(parents=True, exist_ok=True)
        fake_xls = xls_dir / "Resumen_01_250899.xls"
        fake_xls.write_bytes(b"fake")

        rows = [
            ["Asignatura", "Inglés"],
            ["Profesor", "Docente Ficticio"],
            ["Curso", "4° Básico A"],
            ["Periodo", "SEGUNDO SEMESTRE - 2026"],
            ["", ""],
            ["Fecha", "13/12/2026"],
            ["", ""],
            ["N°", "Estudiante", "Calif 1", "Calif 2", "x̄1", "x̄2", "x̄F"],
            [1, "UNO FICTICIO GENERAL", "6.4", "6.6", "6.2", "6.5", "6.4"],
            [2, "DOS FICTICIO PIE", "6.0", "6.2", "5.9", "6.1", "6.0"],
            [3, "TRES FICTICIO RETIRADO", "5.0", "", "5.0", "5.0", "5.0"],
        ]

        class _FakeSheet:
            nrows = len(rows)
            ncols = len(rows[7])

            def cell_value(self, r: int, c: int):
                return rows[r][c] if c < len(rows[r]) else ""

        class _FakeWb:
            def sheet_by_index(self, idx: int):
                return _FakeSheet()

        roster = {
            "Resumen_01_250899.xls": [
                {"n_lista": 1, "norm_name": "UNO FICTICIO GENERAL", "alt_name": "GENERAL UNO FICTICIO", "es_pie": False, "retirado": False, "fecha_retiro": ""},
                {"n_lista": 2, "norm_name": "DOS FICTICIO PIE", "alt_name": "PIE DOS FICTICIO", "es_pie": True, "retirado": False, "fecha_retiro": ""},
                {"n_lista": 3, "norm_name": "TRES FICTICIO RETIRADO", "alt_name": "RETIRADO TRES FICTICIO", "es_pie": False, "retirado": True, "fecha_retiro": "2026-09-15"},
            ]
        }

        with mock.patch("xlrd.open_workbook", return_value=_FakeWb()):
            payload = engine.reprocess_xls_folder(str(xls_dir), str(self.data_dir), lirmi_roster_by_file=roster)

        ev = engine.evaluate_dataset(payload, data_dir=str(self.data_dir))
        self.assertEqual(ev["totals"]["act"], 2)
        self.assertEqual(ev["totals"]["ret"], 1)
        self.assertEqual(ev["totals"]["ex"], 2)
        self.assertEqual(ev["pie"]["act"], 1)
        self.assertEqual(ev["pie"]["ex"], 1)
        by_nl = {s["n_lista"]: s for s in ev["courses"][0]["students"]}
        self.assertNotIn(3, by_nl)
        self.assertTrue(by_nl[2]["pie"])
        self.assertTrue(by_nl[2]["eximido"])

    def test_swap_script_quotes_spaces_and_stops_app_processes(self) -> None:
        spaced_root = self.tmp / "Centro Lirmi Con Espacios"
        app_dir = spaced_root / "app"
        data_dir = spaced_root / "data"
        app_dir.mkdir(parents=True, exist_ok=True)
        data_dir.mkdir(parents=True, exist_ok=True)
        script_path = self.tmp / "swap_test.ps1"
        with mock.patch("subprocess.Popen"):
            updater._spawn_swap_script(
                script_path=script_path,
                app_dir=app_dir,
                staging_extract_dir=self.tmp / "new",
                backup_app_dir=self.tmp / "bak",
                status_file=self.tmp / "status.json",
                data_dir=data_dir,
                target_version="1.0.6",
                old_pid=999999,
                launch_exe=str(app_dir / "CentroLirmi.exe"),
                launch_args=["--data-dir", str(data_dir)],
            )
        txt = script_path.read_text(encoding="utf-8")
        self.assertIn("Launch-Detached", txt)
        self.assertIn("Stop-AppProcesses", txt)
        self.assertIn("Centro Lirmi Con Espacios\\data", txt)

    def test_installer_and_logo_assets_are_wired(self) -> None:
        iss = (REPO_ROOT / "packaging" / "centro_lirmi.iss").read_text(encoding="utf-8")
        self.assertIn('IconFilename: "{app}\\CentroLirmi.exe"', iss)
        self.assertNotIn('IconFilename: "{app}\\assets\\centro_lirmi.ico"', iss)
        self.assertTrue((REPO_ROOT / "assets" / "centro_lirmi.ico").is_file())
        self.assertTrue((REPO_ROOT / "assets" / "centro_lirmi.png").is_file())
        self.assertTrue((REPO_ROOT / "assets" / "logo.svg").is_file())

    def test_update_sha256_rejection_and_live_update_rollback(self) -> None:
        app_dir = self.tmp / "app"
        app_dir.mkdir(parents=True, exist_ok=True)
        # Copy minimal app tree to simulate installed app\
        shutil.copy2(REPO_ROOT / "launcher.py", app_dir / "launcher.py")
        shutil.copytree(REPO_ROOT / "server", app_dir / "server")
        shutil.copytree(REPO_ROOT / "assets", app_dir / "assets")
        (app_dir / "ui").mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / "ui" / "app.html", app_dir / "ui" / "app.html")

        # Seed fictitious local data + document to verify preservation across updates
        marker_data = {"updated_at": "10-12-2026", "courses": [{"course": {"name": "Curso Test"}, "students": []}]}
        engine.save_dataset(str(self.data_dir), marker_data)
        desktop_settings.save_paths(self.data_dir, {"sintesis": str(self.tmp / "Documentos Institucionales" / "Exportaciones" / "Sintesis")})
        doc_marker = self.tmp / "Documentos Institucionales" / "Exportaciones" / "Sintesis" / "mi_archivo.txt"
        doc_marker.parent.mkdir(parents=True, exist_ok=True)
        doc_marker.write_text("preservado", encoding="utf-8")

        # Prepare release artifacts served by local HTTP server
        rel_dir = self.tmp / "releases_srv"
        rel_dir.mkdir()
        zip_v101 = rel_dir / "centro-lirmi-win64-app-v1.1.0.zip"
        sha_v101 = _make_bundle_zip(REPO_ROOT, zip_v101, override_version="1.1.0")
        (rel_dir / "centro-lirmi-win64-app-v1.1.0.zip.sha256").write_text(f"{sha_v101}  {zip_v101.name}\n", encoding="utf-8")

        zip_bad_hash = rel_dir / "centro-lirmi-win64-app-v1.9.0.zip"
        _make_bundle_zip(REPO_ROOT, zip_bad_hash, override_version="1.9.0")

        zip_broken = rel_dir / "centro-lirmi-win64-app-v1.2.0.zip"
        sha_broken = _make_bundle_zip(REPO_ROOT, zip_broken, override_version="1.2.0", break_launcher=True)

        class Handler(_QuietHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(rel_dir), **kwargs)

        httpd = socketserver.TCPServer(("127.0.0.1", 0), Handler)
        srv_port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()

        manifest_file = rel_dir / "latest.json"
        try:
            # 1. Verify corrupted SHA-256 is rejected without changing app/ or data/
            manifest_file.write_text(
                json.dumps(
                    {
                        "tag_name": "v1.9.0",
                        "assets": [
                            {
                                "name": zip_bad_hash.name,
                                "browser_download_url": f"http://127.0.0.1:{srv_port}/{zip_bad_hash.name}",
                                "digest": "sha256:" + ("0" * 64),
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch.dict(
                os.environ,
                {
                    "CENTRO_LIRMI_APP_DIR": str(app_dir),
                    "CENTRO_LIRMI_ALLOW_DEV_UPDATE": "1",
                    "CENTRO_LIRMI_UPDATE_MANIFEST_URL": f"http://127.0.0.1:{srv_port}/latest.json",
                },
            ):
                with self.assertRaises(ValueError):
                    updater.apply_update(self.data_dir)

            # 2. Launch current version subprocess and perform live update -> 1.1.0 -> rollback -> current
            manifest_file.write_text(
                json.dumps(
                    {
                        "tag_name": "v1.1.0",
                        "body": "Prueba ficticia v1.1.0",
                        "assets": [
                            {
                                "name": zip_v101.name,
                                "browser_download_url": f"http://127.0.0.1:{srv_port}/{zip_v101.name}",
                            },
                            {
                                "name": f"{zip_v101.name}.sha256",
                                "browser_download_url": f"http://127.0.0.1:{srv_port}/{zip_v101.name}.sha256",
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            sub_env = dict(os.environ)
            sub_env.update(
                {
                    "CENTRO_LIRMI_ROOT": str(self.tmp),
                    "CENTRO_LIRMI_DATA_DIR": str(self.data_dir),
                    "CENTRO_LIRMI_APP_DIR": str(app_dir),
                    "CENTRO_LIRMI_NO_BROWSER": "1",
                    "CENTRO_LIRMI_ALLOW_DEV_UPDATE": "1",
                    "CENTRO_LIRMI_UPDATE_MANIFEST_URL": f"http://127.0.0.1:{srv_port}/latest.json",
                }
            )
            proc = subprocess.Popen(
                [sys.executable, str(app_dir / "launcher.py"), "--data-dir", str(self.data_dir), "--no-browser"],
                env=sub_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            runtime_file = self.data_dir / "centro_lirmi_runtime.json"
            h1 = _wait_health(runtime_file, expected_version=version.APP_VERSION)
            port1 = h1["port"]

            # Fetch host token from "/" HTML and call apply_app_update
            html = urllib.request.urlopen(f"http://127.0.0.1:{port1}/", timeout=3).read().decode("utf-8")
            import re

            tok_m = re.search(r'HOST_TOKEN\s*=\s*"([^"]+)"', html)
            self.assertIsNotNone(tok_m)
            token = tok_m.group(1)

            req = urllib.request.Request(
                f"http://127.0.0.1:{port1}/api/tool",
                data=json.dumps({"name": "apply_app_update", "arguments": {}}).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-Centro-Token": token, "Host": f"127.0.0.1:{port1}"},
                method="POST",
            )
            resp = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
            self.assertTrue(resp["structuredContent"]["restarting"])

            # Wait for updated 1.1.0 server to come up
            try:
                h2 = _wait_health(runtime_file, expected_version="1.1.0", timeout=20.0)
            except AssertionError:
                swap_log = self.data_dir / "backups" / "staging" / "apply_update.log"
                web_log = self.data_dir / "centro_lirmi_web.log"
                raise AssertionError(
                    f"1.1.0 failed.\nswap_log={swap_log.read_text(encoding='utf-8', errors='replace') if swap_log.is_file() else ''}\n"
                    f"web_log={web_log.read_text(encoding='utf-8', errors='replace') if web_log.is_file() else ''}"
                )
            self.assertEqual(h2["version"], "1.1.0")

            # Data & Documentos Institucionales must be untouched
            self.assertEqual(engine.load_dataset(str(self.data_dir))["courses"][0]["course"]["name"], "Curso Test")
            self.assertEqual(doc_marker.read_text(encoding="utf-8"), "preservado")

            # Rollback from v1.0.1 -> v1.0.0
            port2 = h2["port"]
            html2 = urllib.request.urlopen(f"http://127.0.0.1:{port2}/", timeout=3).read().decode("utf-8")
            token2 = re.search(r'HOST_TOKEN\s*=\s*"([^"]+)"', html2).group(1)
            req_rb = urllib.request.Request(
                f"http://127.0.0.1:{port2}/api/tool",
                data=json.dumps({"name": "rollback_app_update", "arguments": {}}).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-Centro-Token": token2, "Host": f"127.0.0.1:{port2}"},
                method="POST",
            )
            resp_rb = json.loads(urllib.request.urlopen(req_rb, timeout=15).read().decode("utf-8"))
            self.assertTrue(resp_rb["structuredContent"]["restarting"])

            # Wait for rollback 1.0.1 -> 1.0.0 (ensure v1.0.1 PID exited first)
            old_pid_2 = int(h2["pid"])
            deadline_exit = time.time() + 10.0
            while time.time() < deadline_exit:
                if not _is_pid_running(old_pid_2):
                    break
                time.sleep(0.2)
            try:
                h3 = _wait_health(runtime_file, expected_version=version.APP_VERSION, timeout=20.0)
            except AssertionError:
                rb_log = self.data_dir / "backups" / "staging" / "apply_rollback.log"
                web_log = self.data_dir / "centro_lirmi_web.log"
                raise AssertionError(
                    f"rollback to 1.0.0 failed.\nrb_log={rb_log.read_text(encoding='utf-8', errors='replace') if rb_log.is_file() else ''}\n"
                    f"web_log={web_log.read_text(encoding='utf-8', errors='replace') if web_log.is_file() else ''}"
                )
            self.assertEqual(h3["version"], version.APP_VERSION)
            # Wait for apply_rollback.ps1 to finish recording ok=True before killing h3
            rb_deadline = time.time() + 10.0
            rb_status = None
            while time.time() < rb_deadline:
                rb_status = updater.get_last_update_status(self.data_dir)
                if rb_status and rb_status.get("action") == "rollback":
                    break
                time.sleep(0.2)
            self.assertIsNotNone(rb_status)
            self.assertTrue(rb_status["ok"])
            _kill_pid(int(h3["pid"]))
            try:
                proc.wait(timeout=5)
            except Exception:
                _kill_pid(proc.pid)
                proc.wait(timeout=5)

            # 3. Verify automatic rollback if a new version (1.2.0) fails /api/health
            manifest_file.write_text(
                json.dumps(
                    {
                        "tag_name": "v1.2.0",
                        "assets": [
                            {
                                "name": zip_broken.name,
                                "browser_download_url": f"http://127.0.0.1:{srv_port}/{zip_broken.name}",
                                "digest": f"sha256:{sha_broken}",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            proc2 = subprocess.Popen(
                [sys.executable, str(app_dir / "launcher.py"), "--data-dir", str(self.data_dir), "--no-browser"],
                env=sub_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            hb = _wait_health(runtime_file, expected_version=version.APP_VERSION)
            port_b = hb["port"]
            html_b = urllib.request.urlopen(f"http://127.0.0.1:{port_b}/", timeout=3).read().decode("utf-8")
            tok_b = re.search(r'HOST_TOKEN\s*=\s*"([^"]+)"', html_b).group(1)
            req_fail = urllib.request.Request(
                f"http://127.0.0.1:{port_b}/api/tool",
                data=json.dumps({"name": "apply_app_update", "arguments": {}}).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-Centro-Token": tok_b, "Host": f"127.0.0.1:{port_b}"},
                method="POST",
            )
            urllib.request.urlopen(req_fail, timeout=15).read()
            proc2.wait(timeout=10)
            # Swap script tries broken v1.0.2 for ~15s, detects failure, restores v1.0.0 automatically
            deadline_st = time.time() + 35.0
            last_status = None
            while time.time() < deadline_st:
                cand = updater.get_last_update_status(self.data_dir)
                if cand is not None and cand.get("action") == "update" and cand.get("version") == "1.2.0":
                    last_status = cand
                    break
                time.sleep(0.3)
            hr = _wait_health(runtime_file, expected_version=version.APP_VERSION, timeout=20.0)
            self.assertEqual(hr["version"], version.APP_VERSION)
            if last_status is None:
                upd_log = self.data_dir / "backups" / "staging" / "apply_update.log"
                self.fail(f"last_status was None. apply_update.log:\n{upd_log.read_text(encoding='utf-8', errors='replace') if upd_log.is_file() else '<missing>'}")
            self.assertFalse(last_status["ok"])
            self.assertTrue(last_status["rolled_back"])
            _kill_pid(int(hr["pid"]))
            try:
                proc2.wait(timeout=5)
            except Exception:
                _kill_pid(proc2.pid)
                proc2.wait(timeout=5)
        finally:
            httpd.shutdown()
            httpd.server_close()

    def test_cdp_partial_sync_failure_preserves_previous_data(self) -> None:
        prev_payload = {
            "updated_at": "10-12-2026",
            "subject": "Inglés",
            "periodo": "SEGUNDO SEMESTRE - 2026",
            "courses": [
                {"course": {"idx": 1, "grupo_id": 101, "name": "3° Básico A", "short": "3° Básico", "xls": "Resumen_01_101.xls"}, "calif_headers": ["Calif 1"], "students": []},
                {"course": {"idx": 2, "grupo_id": 102, "name": "4° Básico A", "short": "4° Básico", "xls": "Resumen_02_102.xls"}, "calif_headers": ["Calif 1"], "students": []},
            ],
        }
        engine.save_dataset(str(self.data_dir), prev_payload)
        sync_dir = self.data_dir / "cdp_latest_xls"
        sync_dir.mkdir(parents=True, exist_ok=True)
        (sync_dir / "Resumen_01_101.xls").write_bytes(b"OLD_A" * 300)
        (sync_dir / "Resumen_02_102.xls").write_bytes(b"OLD_B" * 300)

        fake_info = {
            "status": "READY",
            "user_id": 1,
            "periodo_id": 2,
            "asignatura_id": 5,
            "asignatura_name": "Inglés",
            "asignaturas": [{"id": 5, "nombre": "Inglés"}],
            "periodos": [{"id": 2, "nombre": "SEGUNDO SEMESTRE"}],
            "cursos": [("3° Básico A", 101), ("4° Básico A", 102)],
            "cookies": [],
            "api_token": "",
            "csrf_token": "",
        }

        class _Resp:
            def __init__(self, status_code: int, content: bytes, url: str = "https://libro.lirmi.com/ok"):
                self.status_code = status_code
                self.content = content
                self.url = url

        def fake_get_partial(url, **_kwargs):
            if "grupoId=102" in url:
                return _Resp(503, b"Service Unavailable")
            return _Resp(200, b"NEW_A" * 300)

        def _fake_run(coro):
            coro.close()
            return fake_info

        with (
            mock.patch.object(lirmi_cdp_sync, "_resolve_cdp_url", return_value="http://127.0.0.1:9333"),
            mock.patch.object(lirmi_cdp_sync.asyncio, "run", side_effect=_fake_run),
            mock.patch.object(lirmi_cdp_sync.requests.Session, "get", side_effect=fake_get_partial),
        ):
            res = lirmi_cdp_sync.sync_all_courses_cdp(str(self.data_dir))

        self.assertEqual(res["status"], "PARTIAL_ERROR")
        self.assertEqual(len(res["failed"]), 1)
        self.assertEqual(res["failed"][0]["curso"], "4° Básico A")
        after_ds = engine.load_dataset(str(self.data_dir))
        self.assertEqual([c["course"]["name"] for c in after_ds["courses"]], ["3° Básico A", "4° Básico A"])
        self.assertTrue((sync_dir / "Resumen_01_101.xls").read_bytes().startswith(b"OLD_A"))
        self.assertTrue((sync_dir / "Resumen_02_102.xls").read_bytes().startswith(b"OLD_B"))

        # Retry succeeds when both return 200 and valid parsed data
        rows_by_gid = {
            "101": [
                ["Asignatura", "Inglés"], ["Profesor", "Docente"], ["Curso", "3° Básico A"],
                ["Periodo", "SEGUNDO SEMESTRE - 2026"], ["", ""], ["Fecha", "14/12/2026"], ["", ""],
                ["N°", "Estudiante", "Calif 1", "x̄1", "x̄2", "x̄F"],
                [1, "ESTUDIANTE A", "6.5", "6.2", "6.5", "6.4"],
            ],
            "102": [
                ["Asignatura", "Inglés"], ["Profesor", "Docente"], ["Curso", "4° Básico A"],
                ["Periodo", "SEGUNDO SEMESTRE - 2026"], ["", ""], ["Fecha", "14/12/2026"], ["", ""],
                ["N°", "Estudiante", "Calif 1", "x̄1", "x̄2", "x̄F"],
                [1, "ESTUDIANTE B", "6.7", "6.3", "6.7", "6.5"],
            ],
        }

        def fake_open(path, **_kwargs):
            gid = "101" if "101" in path else "102"
            rlist = rows_by_gid[gid]

            class _Sh:
                nrows = len(rlist)
                ncols = len(rlist[7])

                def cell_value(self, r, c):
                    return rlist[r][c] if c < len(rlist[r]) else ""

            class _Wb:
                def sheet_by_index(self, _i):
                    return _Sh()

            return _Wb()

        with (
            mock.patch.object(lirmi_cdp_sync, "_resolve_cdp_url", return_value="http://127.0.0.1:9333"),
            mock.patch.object(lirmi_cdp_sync.asyncio, "run", side_effect=_fake_run),
            mock.patch.object(lirmi_cdp_sync.requests.Session, "get", return_value=_Resp(200, b"NEW_OK" * 300)),
            mock.patch("xlrd.open_workbook", side_effect=fake_open),
        ):
            res_ok = lirmi_cdp_sync.sync_all_courses_cdp(str(self.data_dir))

        self.assertEqual(res_ok["status"], "OK")
        self.assertFalse(res_ok["partial"])
        self.assertEqual(len(engine.load_dataset(str(self.data_dir))["courses"]), 2)

    def test_xls_header_variants_and_rejection_preserves_existing(self) -> None:
        xls_dir = self.tmp / "xls_variants"
        xls_dir.mkdir(parents=True, exist_ok=True)
        (xls_dir / "Resumen_01.xls").write_bytes(b"ok")

        rows_variant = [
            ["Asignatura", "Inglés"], ["Profesor", "Docente"], ["Curso", "5° Básico A"],
            ["Periodo", "SEGUNDO SEMESTRE - 2026"], ["", ""], ["Fecha", "14/12/2026"], ["", ""],
            ["N°", "Estudiante", "Calif 1", "x1", "x2", "xf"],
            [1, "ESTUDIANTE VARIANTE", "6.4", "6.0", "6.4", "6.2"],
        ]

        class _ShVar:
            nrows = len(rows_variant)
            ncols = len(rows_variant[7])

            def cell_value(self, r, c):
                return rows_variant[r][c] if c < len(rows_variant[r]) else ""

        class _WbVar:
            def sheet_by_index(self, _i):
                return _ShVar()

        with mock.patch("xlrd.open_workbook", return_value=_WbVar()):
            pl = engine.reprocess_xls_folder(str(xls_dir), str(self.data_dir))

        self.assertEqual(len(pl["courses"]), 1)
        self.assertEqual(pl["courses"][0]["course"]["name"], "5° Básico A")
        ds_file = self.data_dir / "latest_dataset.json"
        original_bytes = ds_file.read_bytes()

        # Now try an invalid XLS batch (missing x̄F) and ensure latest_dataset.json stays identical
        rows_bad = [
            ["Asignatura", "Inglés"], ["Profesor", "Docente"], ["Curso", "5° Básico A"],
            ["Periodo", "SEGUNDO SEMESTRE - 2026"], ["", ""], ["Fecha", "14/12/2026"], ["", ""],
            ["N°", "Estudiante", "Calif 1", "x1", "x2"],
            [1, "ESTUDIANTE BAD", "6.4", "6.0", "6.4"],
        ]

        class _ShBad:
            nrows = len(rows_bad)
            ncols = len(rows_bad[7])

            def cell_value(self, r, c):
                return rows_bad[r][c] if c < len(rows_bad[r]) else ""

        class _WbBad:
            def sheet_by_index(self, _i):
                return _ShBad()

        with mock.patch("xlrd.open_workbook", return_value=_WbBad()):
            with self.assertRaises(ValueError) as ctx:
                engine.reprocess_xls_folder(str(xls_dir), str(self.data_dir))
        self.assertIn("Resumen_01.xls", str(ctx.exception))
        self.assertIn("x̄F", str(ctx.exception))
        self.assertEqual(ds_file.read_bytes(), original_bytes)

    def test_pending_tracker_isolates_by_subject_period_and_preserves_legacy(self) -> None:
        def make_payload(subject: str, periodo: str) -> dict:
            return {
                "updated_at": "14-12-2026",
                "subject": subject,
                "periodo": periodo,
                "courses": [
                    {
                        "course": {"idx": 1, "grupo_id": 1, "name": "6° Básico A", "short": "6° Básico", "xls": "x.xls"},
                        "calif_headers": ["Calif 1", "Calif 2"],
                        "students": [
                            {
                                "n_lista": 1,
                                "nombre": "ESTUDIANTE PRUEBA UNO",
                                "x1": 6.0,
                                "grades": {"Calif 1": 6.2, "Calif 2": None},
                                "missing": ["Calif 2"],
                                "x2": 6.2,
                                "xf": 6.1,
                                "retirado": False,
                                "pie_dom": False,
                                "pie_pdf": False,
                            }
                        ],
                    }
                ],
            }

        p_ing = make_payload("Inglés", "SEGUNDO SEMESTRE - 2026")
        ev_ing = engine.evaluate_dataset(p_ing, data_dir=str(self.data_dir))
        pt_ing = pending_tracker.reconcile_and_build_view(str(self.data_dir), ev_ing, p_ing)
        self.assertEqual(len(pt_ing["rows"]), 1)
        ing_key = pt_ing["rows"][0]["key"]
        pending_tracker.update_record(str(self.data_dir), ing_key, "rendida", tentative_grade=5.7, notes="Rindió en sala PIE")

        # Switch to Matemática in 1° Semestre (same course, student, Calif 2) -> must NOT leak Inglés state
        p_mat = make_payload("Matemática", "PRIMER SEMESTRE - 2026")
        ev_mat = engine.evaluate_dataset(p_mat, data_dir=str(self.data_dir))
        pt_mat = pending_tracker.reconcile_and_build_view(str(self.data_dir), ev_mat, p_mat)
        self.assertEqual(len(pt_mat["rows"]), 1)
        self.assertEqual(pt_mat["rows"][0]["status"], "pendiente")
        self.assertIsNone(pt_mat["rows"][0]["tentative_grade"])
        self.assertEqual(pt_mat["rows"][0]["notes"], "")

        # Switch back to Inglés 2° Semestre -> original values restored
        pt_ing_back = pending_tracker.reconcile_and_build_view(str(self.data_dir), ev_ing, p_ing)
        self.assertEqual(pt_ing_back["rows"][0]["status"], "rendida")
        self.assertEqual(pt_ing_back["rows"][0]["tentative_grade"], 5.7)
        self.assertEqual(pt_ing_back["rows"][0]["notes"], "Rindió en sala PIE")

        # Import legacy v1 backup with 3-part unscoped key -> kept in legacy_records, never mixed into Matemática
        v1_backup = json.dumps({
            "format": pending_tracker.BACKUP_FORMAT,
            "version": 1,
            "records": {
                "6 BASICO A::ESTUDIANTE PRUEBA UNO::CALIF 2": {
                    "course_name": "6° Básico A",
                    "nombre": "ESTUDIANTE PRUEBA UNO",
                    "eval_name": "Calif 2",
                    "status": "rendida",
                    "tentative_grade": 6.9,
                    "notes": "Respaldo antiguo",
                    "updated_at": "2026-11-01T10:00:00+00:00",
                }
            },
        })
        store_after = pending_tracker.import_backup_payload(str(self.data_dir), v1_backup, merge=True)
        self.assertIn("6 BASICO A::ESTUDIANTE PRUEBA UNO::CALIF 2", store_after["legacy_records"])
        pt_mat_after = pending_tracker.reconcile_and_build_view(str(self.data_dir), ev_mat, p_mat)
        self.assertEqual(pt_mat_after["rows"][0]["status"], "pendiente")
        self.assertEqual(pt_mat_after["counts"]["legacy_unscoped_count"], 1)

    def test_synthesis_toggle_syncs_across_monitoreos_sintesis_and_pending(self) -> None:
        payload = {
            "updated_at": "14-12-2026",
            "subject": "Inglés",
            "periodo": "SEGUNDO SEMESTRE - 2026",
            "courses": [
                {
                    "course": {"idx": 1, "grupo_id": 10, "name": "4° Básico A", "short": "4° Básico", "xls": "4b.xls"},
                    "calif_headers": ["Calif 1", "Calif 2"],
                    "students": [
                        {
                            "n_lista": 1,
                            "nombre": "ESTUDIANTE EXIMIDO",
                            "x1": 6.5,
                            "grades": {"Calif 1": 6.6, "Calif 2": None},
                            "missing": ["Calif 2"],
                            "x2": 6.6,
                            "xf": 6.6,
                            "retirado": False,
                            "pie_dom": False,
                            "pie_pdf": False,
                        }
                    ],
                }
            ],
        }
        engine.save_dataset(str(self.data_dir), payload)
        toggle_fn = local_web_server.TOOL_REGISTRY["toggle_monitoreo_synthesis"]
        with mock.patch.object(app_server, "DATA_DIR", str(self.data_dir)):
            res_on = toggle_fn(
                course_key="sync::4° Básico A",
                eval_name="Calif 2",
                is_synthesis=True,
                out_dir=str(self.tmp / "out_syn"),
            ).structuredContent
            self.assertEqual(res_on["sintesis"]["totals"]["ex"], 1)
            self.assertEqual(res_on["sintesis"]["courses"][0]["synthesis_col"], "Calif 2")
            mon_ev = next(e for e in res_on["monitoreos"]["courses"][0]["evaluations"] if e["name"] == "Calif 2")
            self.assertTrue(mon_ev["is_synthesis"])
            self.assertEqual(mon_ev["exempted_count"], 1)
            # Pending tracker must NOT charge synthesis to the exempted student
            self.assertEqual(res_on["pending_tracker"]["counts"]["active_evals"], 0)

            res_off = toggle_fn(
                course_key="sync::4° Básico A",
                eval_name="Calif 2",
                is_synthesis=False,
                out_dir=str(self.tmp / "out_syn"),
            ).structuredContent
            self.assertEqual(res_off["sintesis"]["totals"]["ex"], 0)
            self.assertIsNone(res_off["sintesis"]["courses"][0]["synthesis_col"])
            mon_ev_off = next(e for e in res_off["monitoreos"]["courses"][0]["evaluations"] if e["name"] == "Calif 2")
            self.assertFalse(mon_ev_off["is_synthesis"])
            self.assertEqual(res_off["pending_tracker"]["counts"]["active_evals"], 1)

    def test_rice_preserves_more_than_100_records(self) -> None:
        for i in range(1, 102):
            rice_engine.save_record(
                str(self.data_dir),
                {
                    "id": f"rec-{i:03d}",
                    "category": "leve",
                    "course": "6° Básico A",
                    "student_label": f"Estudiante {i}",
                    "causal_label": "Causal prueba",
                    "date": "14-12-2026",
                    "place": "Sala",
                    "text": f"Registro ficticio número {i}",
                    "status": "Borrador",
                },
            )
        loaded = rice_engine.load_records(str(self.data_dir))
        self.assertEqual(len(loaded), 101)
        by_id = {r["id"]: r for r in loaded}
        self.assertEqual(set(by_id.keys()), {f"rec-{i:03d}" for i in range(1, 102)})
        self.assertEqual(by_id["rec-001"]["text"], "Registro ficticio número 1")

        # Edit the 101st record and verify all 101 remain intact
        rice_engine.save_record(
            str(self.data_dir),
            {
                "id": "rec-101",
                "category": "leve",
                "course": "6° Básico A",
                "student_label": "Estudiante 101",
                "causal_label": "Causal prueba",
                "date": "14-12-2026",
                "place": "Patio",
                "text": "Registro 101 editado",
                "status": "Publicado",
            },
        )
        loaded2 = rice_engine.load_records(str(self.data_dir))
        self.assertEqual(len(loaded2), 101)
        by_id2 = {r["id"]: r for r in loaded2}
        self.assertEqual(by_id2["rec-101"]["text"], "Registro 101 editado")
        self.assertEqual(by_id2["rec-001"]["text"], "Registro ficticio número 1")

    def test_launcher_respects_port_and_no_browser(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            free_port = s.getsockname()[1]

        cli_data = self.tmp / "cli_data"
        cli_data.mkdir(parents=True, exist_ok=True)
        env = os.environ.copy()
        env.pop("CENTRO_LIRMI_NO_BROWSER", None)
        proc = subprocess.Popen(
            [sys.executable, str(REPO_ROOT / "launcher.py"), "--data-dir", str(cli_data), "--port", str(free_port), "--no-browser"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            rt_file = cli_data / "centro_lirmi_runtime.json"
            hb = _wait_health(rt_file, expected_version=version.APP_VERSION, timeout=15.0)
            self.assertEqual(int(hb["port"]), free_port)

            # Second invocation with --no-browser should detect existing instance, exit 0, and NEVER open a browser
            with mock.patch.object(launcher, "open_app_window") as mock_open:
                rc = launcher.main(["--data-dir", str(cli_data), "--port", str(free_port), "--no-browser"])
            self.assertEqual(rc, 0)
            mock_open.assert_not_called()

            second = subprocess.run(
                [sys.executable, str(REPO_ROOT / "launcher.py"), "--data-dir", str(cli_data), "--port", str(free_port), "--no-browser"],
                env=env,
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(second.returncode, 0)
        finally:
            _kill_pid(proc.pid)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass

    def test_convert_to_pdf_encodes_spaces_in_lo_profile_uri(self) -> None:
        lo_profile = self.tmp / "Centro Lirmi" / "data" / "lo_profile"
        out_dir = self.tmp / "out_pdf"
        out_dir.mkdir(parents=True, exist_ok=True)
        docx_path = out_dir / "Monitoreo 3° Básico A.docx"
        docx_path.write_bytes(b"placeholder")
        expected_pdf = out_dir / "Monitoreo 3° Básico A.pdf"

        def _fake_run(cmd, **_kwargs):
            expected_pdf.write_bytes(b"%PDF-1.4\n")
            return subprocess.CompletedProcess(cmd, 0)

        with mock.patch.object(engine.app_paths, "find_libreoffice", return_value=r"C:\Program Files\LibreOffice\program\soffice.com"):
            with mock.patch.object(engine.subprocess, "run", side_effect=_fake_run) as run_mock:
                res = engine.convert_to_pdf(str(docx_path), str(out_dir), str(lo_profile))

        self.assertEqual(res, str(expected_pdf))
        cmd = run_mock.call_args[0][0]
        user_inst_arg = next(arg for arg in cmd if arg.startswith("-env:UserInstallation="))
        self.assertEqual(user_inst_arg, f"-env:UserInstallation={lo_profile.resolve().as_uri()}")
        self.assertIn("Centro%20Lirmi/data/lo_profile", user_inst_arg)
        self.assertNotIn(" ", user_inst_arg)
        if os.name == "nt":
            self.assertEqual(run_mock.call_args.kwargs.get("creationflags"), getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
            self.assertIsNotNone(run_mock.call_args.kwargs.get("startupinfo"))

    def test_annual_monitoreo_format_and_sem1_import(self) -> None:
        import openpyxl

        desktop_settings.save_profile(
            self.data_dir,
            {"school_name": "Escuela Ficticia Sur", "teacher_name": "Docente Prueba"},
        )
        payload = {
            "updated_at": "21-12-2026",
            "subject": "Matemática Ficticia",
            "periodo": "SEGUNDO SEMESTRE - 2026",
            "teacher_name": "Docente Prueba",
            "courses": [
                {
                    "course": {"idx": 1, "grupo_id": 0, "name": "4° Básico Ficticio", "short": "4° Fic", "xls": "f.xls"},
                    "calif_headers": ["Calif 1", "Calif 2", "Calif 3"],
                    "students": [
                        {
                            "n_lista": 1,
                            "nombre": "ESTUDIANTE UNO PRUEBA",
                            "x1": 6.4,
                            "grades": {"Calif 1": 6.5, "Calif 2": 6.6, "Calif 3": None},
                            "missing": ["Calif 3"],
                            "x2": 6.6,
                            "xf": 6.5,
                            "retirado": False,
                            "pie_dom": False,
                            "pie_pdf": False,
                        },
                        {
                            "n_lista": 2,
                            "nombre": "ESTUDIANTE DOS PRUEBA",
                            "x1": 3.5,
                            "grades": {"Calif 1": 3.2, "Calif 2": 3.8, "Calif 3": 3.5},
                            "missing": [],
                            "x2": 3.5,
                            "xf": 3.5,
                            "retirado": False,
                            "pie_dom": False,
                            "pie_pdf": False,
                        },
                    ],
                }
            ],
        }
        engine.save_dataset(str(self.data_dir), payload)

        # Create a 1st semester XLSX to import for Prueba Síntesis Primer Semestre
        sem1_xlsx = self.tmp / "sem1_ficticio.xlsx"
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(["COLEGIO FICTICIO"])
        ws.append(["Asignatura:", "Matemática Ficticia"])
        ws.append(["Curso:", "4° Básico Ficticio"])
        ws.append(["Profesor:", "Docente Prueba"])
        ws.append(["Periodo:", "PRIMER SEMESTRE - 2026"])
        ws.append(["Fecha:", "15/07/2026"])
        ws.append([])
        ws.append(["Nº", "Estudiantes", "Calif 1", "Calif 2", "x̄1"])
        ws.append([1, "ESTUDIANTE UNO PRUEBA", 6.5, "", 6.5])
        ws.append([2, "ESTUDIANTE DOS PRUEBA", 3.6, 3.8, 3.7])
        wb.save(sem1_xlsx)

        course_key = "sync::4° Básico Ficticio"
        save_annual_fn = local_web_server.TOOL_REGISTRY["save_monitoreo_annual"]
        import_sem1_fn = local_web_server.TOOL_REGISTRY["import_monitoreo_sem1_excel"]
        toggle_syn_fn = local_web_server.TOOL_REGISTRY["toggle_monitoreo_synthesis"]
        export_fn = local_web_server.TOOL_REGISTRY["export_monitoreo_docx"]

        with mock.patch.object(app_server, "DATA_DIR", str(self.data_dir)):
            toggle_syn_fn(course_key=course_key, eval_name="Calif 3", is_synthesis=True, out_dir=str(self.tmp / "out_syn"))
            import_sem1_fn(course_key=course_key, xls_path=str(sem1_xlsx))
            res_save = save_annual_fn(
                course_key=course_key,
                unidad_0_objetivos="Reforzar resolución de problemas y lectura comprensiva.",
                manual_columns={
                    "diagnostico": {
                        "matricula": "2/2",
                        "promedio": "4,9",
                        "adecuado": "1",
                        "elemental": "0",
                        "insuficiente": "1",
                        "insuficiente_nombres": "ESTUDIANTE DOS PRUEBA 3,4",
                        "sin_nota": "0",
                    }
                },
                eval_notes={
                    "anual::diagnostico": {"oa_indicador": "OA 1 inicial", "plan_remedial": "Nivelación marzo"},
                    "anual::prom_anual": {"oa_indicador": "OA 5", "plan_remedial": "Tutoría final"},
                },
            ).structuredContent

            c_mon = res_save["courses"][0]
            annual = c_mon["annual"]
            self.assertEqual(annual["promedio_final_curso"], 5.0)
            by_k = {c["key"]: c for c in annual["columns"]}
            self.assertEqual(by_k["diagnostico"]["mode"], "manual")
            self.assertEqual(by_k["diagnostico"]["counts"]["adecuado"], 1)
            self.assertEqual(by_k["prom_1_sem"]["average"], 5.0)
            self.assertEqual(by_k["prom_2_sem"]["average"], 5.0)
            self.assertEqual(by_k["sintesis_1_sem"]["mode"], "auto")
            self.assertEqual(by_k["sintesis_1_sem"]["exempted_count"], 1)
            self.assertEqual(by_k["sintesis_1_sem"]["graded_count"], 1)
            self.assertEqual(by_k["sintesis_2_sem"]["exempted_count"], 1)
            self.assertEqual(by_k["prom_anual"]["average"], 5.0)

            out_dir = self.tmp / "out_anual"
            with mock.patch("app_paths.find_libreoffice", return_value=None):
                exp = export_fn(course_key=course_key, out_dir=str(out_dir), template_format="anual").structuredContent
        docx_path = Path(exp["generated"][0]["path"])
        self.assertTrue(docx_path.is_file())
        self.assertTrue(docx_path.name.startswith("Monitoreo Anual "))
        with zipfile.ZipFile(docx_path, "r") as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        self.assertIn("MONITOREO ANUAL 2026.", xml)
        self.assertIn("PROMEDIO FINAL CURSO: 5,0", xml)
        self.assertIn("DIAGNÓSTICO LIRMI", xml)
        self.assertIn("PROMEDIO PRIMER SEMESTRE", xml)
        self.assertIn("PROMEDIO SEGUNDO SEMESTRE", xml)
        self.assertIn("PRIMER SEMESTRE", xml)
        self.assertIn("SEGUNDO SEMESTRE", xml)
        self.assertIn("PROMEDIO ANUAL", xml)
        self.assertIn("UNIDAD 0 (2027)", xml)
        self.assertIn("Reforzar resolución de problemas", xml)
        self.assertIn("OA 1 inicial", xml)

        # Verify optional hiding of Diagnóstico and Unidad 0
        with mock.patch.object(app_server, "DATA_DIR", str(self.data_dir)):
            res_hidden = save_annual_fn(
                course_key=course_key,
                include_diagnostico=False,
                include_unidad_0=False,
            ).structuredContent
            self.assertEqual([c["key"] for c in res_hidden["courses"][0]["annual"]["columns"]], ["prom_1_sem", "prom_2_sem", "sintesis_1_sem", "sintesis_2_sem", "prom_anual"])
            with mock.patch("app_paths.find_libreoffice", return_value=None):
                exp2 = export_fn(course_key=course_key, out_dir=str(out_dir), template_format="anual").structuredContent
        with zipfile.ZipFile(Path(exp2["generated"][0]["path"]), "r") as zf:
            xml2 = zf.read("word/document.xml").decode("utf-8")
        self.assertNotIn("DIAGNÓSTICO LIRMI", xml2)
        self.assertNotIn("UNIDAD 0", xml2)

    def test_cdp_sync_auto_downloads_sem1_for_annual_synthesis(self) -> None:
        fake_info = {
            "status": "READY",
            "user_id": 1,
            "periodo_id": 2,
            "asignatura_id": 5,
            "asignatura_name": "Lenguaje",
            "asignaturas": [{"id": 5, "nombre": "Lenguaje"}],
            "periodos": [{"id": 1, "nombre": "PRIMER SEMESTRE"}, {"id": 2, "nombre": "SEGUNDO SEMESTRE"}],
            "cursos": [("3° Básico A", 101)],
            "cookies": [],
            "api_token": "",
            "csrf_token": "",
        }

        class _Resp:
            def __init__(self, status_code: int, content: bytes, url: str = "https://libro.lirmi.com/ok"):
                self.status_code = status_code
                self.content = content
                self.url = url

        def fake_get(url, **_kwargs):
            if "periodoId=1" in url:
                return _Resp(200, b"SEM1_XLS_" * 200)
            return _Resp(200, b"SEM2_XLS_" * 200)

        def _fake_run(coro):
            coro.close()
            return fake_info

        sem2_payload = {
            "updated_at": "22-12-2026",
            "subject": "Lenguaje",
            "periodo": "SEGUNDO SEMESTRE - 2026",
            "teacher_name": "Docente Prueba",
            "courses": [
                {
                    "course": {"idx": 1, "grupo_id": 101, "name": "3° Básico A", "short": "3° Básico", "xls": "Resumen_01_101.xls"},
                    "calif_headers": ["Calif 1", "Calif 2"],
                    "students": [
                        {
                            "n_lista": 1,
                            "nombre": "ESTUDIANTE UNO PRUEBA",
                            "x1": 6.4,
                            "grades": {"Calif 1": 6.5, "Calif 2": None},
                            "missing": ["Calif 2"],
                            "x2": 6.5,
                            "xf": 6.5,
                            "retirado": False,
                            "pie_dom": False,
                            "pie_pdf": True,
                        }
                    ],
                }
            ],
        }

        sem1_parsed = {
            "key": "custom::3 basico a::lenguaje::primer semestre",
            "source_path": "sem1.xls",
            "curso": "3° Básico A",
            "asignatura": "Lenguaje",
            "profesor": "Docente Prueba",
            "periodo": "PRIMER SEMESTRE - 2026",
            "fecha": "15/07/2026",
            "calif_headers": ["Calif 1", "Calif 2"],
            "students": [
                {
                    "n_lista": 1,
                    "nombre": "ESTUDIANTE UNO PRUEBA",
                    "grades": {"Calif 1": 6.1, "Calif 2": None},
                    "x1": 6.1,
                    "x2": None,
                    "xf": None,
                    "retirado": False,
                }
            ],
        }

        with (
            mock.patch.object(lirmi_cdp_sync, "_resolve_cdp_url", return_value="http://127.0.0.1:9333"),
            mock.patch.object(lirmi_cdp_sync.asyncio, "run", side_effect=_fake_run),
            mock.patch.object(lirmi_cdp_sync.requests.Session, "get", side_effect=fake_get),
            mock.patch.object(engine, "parse_xls_folder", return_value=sem2_payload),
            mock.patch.object(monitoreo_engine, "parse_lirmi_excel_any_subject", return_value=sem1_parsed),
        ):
            res = lirmi_cdp_sync.sync_all_courses_cdp(str(self.data_dir), asignatura_query="Lenguaje")

        self.assertEqual(res["status"], "OK")
        self.assertEqual(res["sem1_synced_count"], 1)
        mon = monitoreo_engine.get_all_monitoreos(str(self.data_dir))
        by_k = {c["key"]: c for c in mon["courses"][0]["annual"]["columns"]}
        self.assertEqual(by_k["sintesis_1_sem"]["mode"], "auto")
        # Student has 6.1 and pie_pdf=True propagated from Sem 2 -> exempted (>= 6.0)
        self.assertEqual(by_k["sintesis_1_sem"]["exempted_count"], 1)


if __name__ == "__main__":
    unittest.main()
