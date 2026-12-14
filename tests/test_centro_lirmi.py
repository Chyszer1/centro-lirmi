"""Automated verification tests for Centro Lirmi using 100% fictitious data."""

from __future__ import annotations

import hashlib
import http.server
import json
import os
import shutil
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
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import app_paths  # noqa: E402
import desktop_settings  # noqa: E402
import engine  # noqa: E402
import monitoreo_engine  # noqa: E402
import updater  # noqa: E402
import version  # noqa: E402


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


def _make_bundle_zip(src_root: Path, out_zip: Path, override_version: str | None = None, break_launcher: bool = False) -> str:
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in ("launcher.py", "ui/app.html", "assets/centro_lirmi.ico", "assets/centro_lirmi.png", "assets/logo.svg", "assets/templates/monitoreo-base.docx"):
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
                        "tag_name": "v1.0.9",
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
                chk = subprocess.run(["tasklist", "/FI", f"PID eq {old_pid_2}"], capture_output=True, text=True)
                if str(old_pid_2) not in chk.stdout:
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


if __name__ == "__main__":
    unittest.main()
