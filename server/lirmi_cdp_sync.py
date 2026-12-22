"""Fast read-only Lirmi CDP downloader & Chrome launcher for Centro Lirmi."""

from __future__ import annotations

import asyncio
import concurrent.futures
import itertools
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import requests
import websockets

import app_paths
import engine
import monitoreo_engine

CDP_PORT = 9333
LEGACY_CDP_PORT = 9222
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"


def _cdp_is_up(cdp_url: str = CDP_URL) -> bool:
    try:
        with urllib.request.urlopen(f"{cdp_url}/json/version", timeout=1.5) as resp:
            if resp.status != 200:
                return False
            data = json.loads(resp.read().decode("utf-8"))
            return isinstance(data, dict) and bool(data.get("Browser") or data.get("webSocketDebuggerUrl"))
    except Exception:
        return False


def _cdp_has_lirmi_tab(cdp_url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{cdp_url}/json/list", timeout=1.5) as resp:
            pages = json.loads(resp.read().decode("utf-8"))
            return any("lirmi.com" in (p.get("url") or "") for p in pages if p.get("type") == "page")
    except Exception:
        return False


def _read_devtools_port(data_dir: str | None) -> int | None:
    if not data_dir:
        return None
    port_file = os.path.join(data_dir, "chrome_lirmi_profile", "DevToolsActivePort")
    try:
        with open(port_file, encoding="utf-8") as f:
            first = f.readline().strip()
            p = int(first)
            return p if 1 <= p <= 65535 else None
    except Exception:
        return None


def _resolve_cdp_url(data_dir: str | None = None, preferred_url: str | None = None) -> str | None:
    """Find an active Chrome/Edge CDP endpoint across IPv4/IPv6 and current/legacy ports."""
    ports: list[int] = []
    file_port = _read_devtools_port(data_dir)
    for p in (file_port, CDP_PORT, LEGACY_CDP_PORT):
        if p and p not in ports:
            ports.append(p)

    candidates: list[str] = []
    if preferred_url and preferred_url not in candidates:
        candidates.append(preferred_url)
    for p in ports:
        for host in ("127.0.0.1", "[::1]"):
            u = f"http://{host}:{p}"
            if u not in candidates:
                candidates.append(u)

    up_urls = [u for u in candidates if _cdp_is_up(u)]
    if not up_urls:
        return None
    for u in up_urls:
        if _cdp_has_lirmi_tab(u):
            return u
    return up_urls[0]


def _find_browser_exe() -> str | None:
    return app_paths.find_browser()


def launch_lirmi_browser(data_dir: str, cdp_url: str | None = None) -> dict:
    """Launch a dedicated persistent Chrome/Edge window on port 9333 pointed at libro.lirmi.com."""
    existing = _resolve_cdp_url(data_dir, preferred_url=cdp_url)
    if existing:
        return {
            "status": "ALREADY_RUNNING",
            "message": "El navegador Chrome Lirmi ya está abierto. Si aún no ingresas, inicia sesión ahí y luego presiona 'Sincronizar rápido'.",
        }

    exe = _find_browser_exe()
    if not exe:
        return {
            "status": "NO_BROWSER",
            "message": "No se encontró Chrome ni Edge en las rutas estándar de Windows.",
        }

    profile_dir = os.path.join(data_dir, "chrome_lirmi_profile")
    os.makedirs(profile_dir, exist_ok=True)

    creationflags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(
        [
            exe,
            f"--remote-debugging-port={CDP_PORT}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "https://libro.lirmi.com/",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
    )

    for _ in range(24):
        time.sleep(0.25)
        if _resolve_cdp_url(data_dir, preferred_url=cdp_url):
            return {
                "status": "LAUNCHED",
                "message": "Se abrió Chrome Lirmi. Inicia sesión manualmente (si te la pide) y luego presiona 'Sincronizar rápido'.",
            }

    return {
        "status": "TIMEOUT",
        "message": "Se lanzó Chrome Lirmi, pero el puerto local tardó en responder. Espera unos segundos e intenta sincronizar.",
    }


async def _cdp_inspect_and_cookies(cdp_url: str, periodo_query: str, asignatura_query: str) -> dict:
    with urllib.request.urlopen(f"{cdp_url}/json/list", timeout=4) as resp:
        pages = json.loads(resp.read().decode("utf-8"))

    page = next((p for p in pages if p.get("type") == "page" and "libro.lirmi.com" in p.get("url", "")), None)
    if page is None:
        page = next((p for p in pages if p.get("type") == "page" and "lirmi.com" in p.get("url", "")), None)
    if page is None:
        page = next((p for p in pages if p.get("type") == "page"), None)
    if page is None:
        return {"status": "NO_PAGE", "message": "No hay pestañas abiertas en Chrome Lirmi."}

    async with websockets.connect(page["webSocketDebuggerUrl"], max_size=20_000_000) as sock:
        ids = itertools.count(1)

        async def call(method: str, params: dict | None = None) -> dict:
            i = next(ids)
            await sock.send(json.dumps({"id": i, "method": method, "params": params or {}}))
            while True:
                msg = json.loads(await sock.recv())
                if msg.get("id") == i:
                    return msg

        await call("Page.enable")
        await call("Runtime.enable")
        await call("Network.enable")

        async def eval_js(expr: str):
            res = await call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
            return res.get("result", {}).get("result", {}).get("value")

        cur_url = await eval_js("window.location.href") or ""
        if "login.lirmi.com" in cur_url:
            return {"status": "AUTH_REQUIRED", "message": "Inicia sesión manualmente en la ventana de Chrome Lirmi y vuelve a presionar 'Sincronizar rápido'."}

        if "libro.lirmi.com" not in cur_url:
            await call("Page.navigate", {"url": "https://libro.lirmi.com/"})
            for _ in range(24):
                await asyncio.sleep(0.35)
                cur_url = await eval_js("window.location.href") or ""
                ready = await eval_js("document.readyState")
                if "login.lirmi.com" in cur_url:
                    return {"status": "AUTH_REQUIRED", "message": "Inicia sesión manualmente en la ventana de Chrome Lirmi y vuelve a presionar 'Sincronizar rápido'."}
                if "libro.lirmi.com" in cur_url and ready == "complete":
                    await asyncio.sleep(0.5)
                    break

        inspect_expr = """
        (() => {
          const st = window.__INITIAL_STATE__ || {};
          const vue = document.querySelector('#app')?.__vue__ || null;
          let libroVm = null;
          const seen = new Set();
          function walk(vm, depth) {
            if (!vm || depth > 10 || seen.has(vm) || libroVm) return;
            seen.add(vm);
            if (Array.isArray(vm.ramos) || (Array.isArray(vm.cursos) && (vm.user_id || vm.userId))) {
              libroVm = vm;
              return;
            }
            for (const c of (vm.$children || [])) walk(c, depth + 1);
          }
          if (vue) walk(vue, 0);

          const store = vue?.$store?.state || {};
          const userId = libroVm?.user_id || libroVm?.userId || st.user?.id || st.user_id || vue?.user_id || vue?.userId || store.user?.id || null;
          const selectedAsignaturaId = libroVm?.asignatura_id || libroVm?.asignaturaId || st.asignatura_id || vue?.asignatura_id || store.asignatura_id || null;
          const selectedPeriodoId = libroVm?.periodoId || libroVm?.periodo_id || libroVm?.semestreId || st.periodo_id || vue?.periodo_id || store.periodo_id || null;
          const rawPeriodos = libroVm?.semestres || libroVm?.periodos || st.periodos || vue?.periodos || store.periodos || [];
          const rawRamos = libroVm?.ramos || [];
          const rawAsignaturas = rawRamos.length ? rawRamos : (st.asignaturas || vue?.asignaturas || store.asignaturas || []);
          const rawCursos = libroVm?.cursos || st.cursos || vue?.cursos || store.cursos || [];

          const selectOptions = Array.from(document.querySelectorAll('select')).map(sel => {
            const label = (sel.id || sel.name || sel.getAttribute('aria-label') || sel.closest('label')?.textContent || '').trim();
            const opts = Array.from(sel.options || []).map(o => ({
              text: (o.textContent || '').trim(),
              value: o.value,
              selected: !!o.selected
            })).filter(o => o.text && o.value !== '');
            return { label, value: sel.value, opts };
          });

          const apiToken = document.querySelector('meta[name="api-token"]')?.content || '';
          const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';

          return {
            url: window.location.href,
            userId,
            apiToken,
            csrfToken,
            selectedAsignaturaId,
            selectedPeriodoId,
            periodos: rawPeriodos,
            asignaturas: rawAsignaturas,
            cursos: rawCursos,
            selectOptions,
            bodySample: (document.body?.innerText || '').slice(0, 350)
          };
        })()
        """
        meta = await eval_js(inspect_expr) or {}
        if "login.lirmi.com" in (meta.get("url") or ""):
            return {"status": "AUTH_REQUIRED", "message": "Inicia sesión manualmente en la ventana de Chrome Lirmi y vuelve a intentar."}

        cookies_resp = await call("Network.getAllCookies")
        cookies = cookies_resp.get("result", {}).get("cookies", [])

        # Resolve userId, periodos, asignaturas, and courses cleanly
        user_id = meta.get("userId")
        if not user_id:
            ls_uid = await eval_js("Object.keys(localStorage).find(k => /^user_\\d+$/.test(k))")
            if ls_uid:
                user_id = int(ls_uid.split("_")[1])

        if not user_id:
            return {"status": "NO_STATE", "message": "Abre Libro Clases: Calificaciones en Chrome Lirmi (que cargue la tabla) e intenta de nuevo."}

        # Collect normalized asignaturas from Vue ramos/asignaturas (preferring real asignatura_id)
        asig_map: dict[int, str] = {}
        for a in (meta.get("asignaturas") or []):
            aid = a.get("asignatura_id") if a.get("asignatura_id") is not None else a.get("id")
            aname = (a.get("nombre") or a.get("asignatura") or a.get("name") or "").strip()
            if aid is not None and aname:
                try:
                    asig_map[int(aid)] = aname
                except (ValueError, TypeError):
                    pass

        periodos_map: dict[int, str] = {}
        for p in (meta.get("periodos") or []):
            pid = p.get("id") if p.get("id") is not None else p.get("periodo_id")
            pname = (p.get("nombre") or p.get("name") or "").strip()
            if pid is not None and pname:
                try:
                    periodos_map[int(pid)] = pname
                except (ValueError, TypeError):
                    pass

        cursos_map: dict[int, str] = {}
        for c in (meta.get("cursos") or []):
            gid = c.get("grupo_id") if c.get("grupo_id") is not None else (c.get("id") if c.get("id") is not None else c.get("curso_id"))
            cname = (c.get("nombre") or c.get("name") or "").strip()
            if gid is not None and cname:
                try:
                    cursos_map[int(gid)] = cname
                except (ValueError, TypeError):
                    pass

        sel_asig_id = meta.get("selectedAsignaturaId")
        sel_per_id = meta.get("selectedPeriodoId")
        for sel in (meta.get("selectOptions") or []):
            lbl = engine.norm_name(sel.get("label") or "")
            opts = sel.get("opts") or []
            if not opts:
                continue
            sample_txt = " ".join(engine.norm_name(o.get("text") or "") for o in opts[:6])
            if "PERIODO" in lbl or "SEMESTRE" in sample_txt or "TRIMESTRE" in sample_txt:
                for o in opts:
                    try:
                        oid = int(o["value"])
                    except (ValueError, TypeError):
                        continue
                    periodos_map.setdefault(oid, o["text"])
                    if o.get("selected") and sel_per_id is None:
                        sel_per_id = oid
            elif "CURSO" in lbl or "BASICO" in sample_txt or "MEDIO" in sample_txt or "TRANSICION" in sample_txt:
                for o in opts:
                    try:
                        oid = int(o["value"])
                    except (ValueError, TypeError):
                        continue
                    cursos_map.setdefault(oid, o["text"])

        asignaturas_list = [{"id": aid, "nombre": nombre} for aid, nombre in asig_map.items()]
        periodos_list = [{"id": pid, "nombre": nombre} for pid, nombre in periodos_map.items()]

        p_norm = engine.norm_name(periodo_query) if periodo_query else ""
        periodo_id = None
        if p_norm:
            for p in periodos_list:
                name = engine.norm_name(p["nombre"])
                if p_norm in name or name in p_norm:
                    periodo_id = p["id"]
                    break
        if periodo_id is None and sel_per_id is not None:
            try:
                periodo_id = int(sel_per_id)
            except (ValueError, TypeError):
                periodo_id = None
        if periodo_id is None:
            periodo_id = 2 if "SEGUNDO" in p_norm else 1

        a_norm = engine.norm_name(asignatura_query) if asignatura_query else ""
        asignatura_id = None
        asignatura_name = ""
        if a_norm:
            for a in asignaturas_list:
                name = engine.norm_name(a["nombre"])
                if a_norm in name or name in a_norm:
                    asignatura_id = a["id"]
                    asignatura_name = a["nombre"]
                    break
        if asignatura_id is None and sel_asig_id is not None:
            try:
                asignatura_id = int(sel_asig_id)
                asignatura_name = asig_map.get(asignatura_id, "")
            except (ValueError, TypeError):
                asignatura_id = None
        if asignatura_id is None and asignaturas_list:
            asignatura_id = asignaturas_list[0]["id"]
            asignatura_name = asignaturas_list[0]["nombre"]
        if asignatura_id is None:
            return {
                "status": "NO_STATE",
                "message": "No se detectó ninguna asignatura en Lirmi. Abre Libro Clases: Calificaciones, selecciona tu asignatura y vuelve a intentar.",
            }

        cursos_resolved = [(cname, gid) for gid, cname in cursos_map.items()]
        if not cursos_resolved:
            return {
                "status": "NO_STATE",
                "message": "No se detectaron cursos en la pantalla actual de Lirmi. Abre Libro Clases: Calificaciones y presiona 'Detectar asignaturas'.",
            }

        return {
            "status": "READY",
            "user_id": int(user_id),
            "periodo_id": int(periodo_id),
            "asignatura_id": int(asignatura_id),
            "asignatura_name": asignatura_name,
            "asignaturas": asignaturas_list,
            "periodos": periodos_list,
            "selected_asignatura_id": int(sel_asig_id) if sel_asig_id is not None else int(asignatura_id),
            "selected_periodo_id": int(sel_per_id) if sel_per_id is not None else int(periodo_id),
            "cursos": cursos_resolved,
            "cookies": cookies,
            "api_token": meta.get("apiToken") or "",
            "csrf_token": meta.get("csrfToken") or "",
        }


def inspect_lirmi_options(
    data_dir: str,
    cdp_url: str | None = None,
) -> dict:
    """Inspect available subjects, periods, and courses from the user's open Chrome Lirmi session."""
    active_cdp = _resolve_cdp_url(data_dir, preferred_url=cdp_url)
    if not active_cdp:
        return {
            "status": "NO_CDP",
            "message": "Chrome Lirmi no está abierto. Presiona 'Abrir Chrome Lirmi', inicia sesión y vuelve a detectar.",
        }
    info = asyncio.run(_cdp_inspect_and_cookies(active_cdp, "SEGUNDO SEMESTRE", ""))
    if info.get("status") != "READY":
        return info
    return {
        "status": "OK",
        "asignaturas": info.get("asignaturas", []),
        "periodos": info.get("periodos", []),
        "cursos": [{"id": gid, "nombre": cname} for cname, gid in info.get("cursos", [])],
        "selected_asignatura_id": info.get("selected_asignatura_id"),
        "selected_periodo_id": info.get("selected_periodo_id"),
        "message": f"Detectadas {len(info.get('asignaturas', []))} asignaturas y {len(info.get('cursos', []))} cursos en Lirmi.",
    }


def sync_all_courses_cdp(
    data_dir: str,
    periodo_query: str = "SEGUNDO SEMESTRE",
    asignatura_query: str = "Inglés",
    asignatura_id: int | None = None,
    periodo_id: int | None = None,
    cdp_url: str | None = None,
) -> dict:
    """Download all courses' official XLS exports in parallel via authenticated CDP cookies and reprocess."""
    t0 = time.perf_counter()
    active_cdp = _resolve_cdp_url(data_dir, preferred_url=cdp_url)
    if not active_cdp:
        return {
            "status": "NO_CDP",
            "message": "Chrome Lirmi no está abierto o no responde su conexión local. Presiona 'Abrir Chrome Lirmi', inicia sesión y vuelve a sincronizar.",
        }

    info = asyncio.run(_cdp_inspect_and_cookies(active_cdp, periodo_query, asignatura_query))
    if info.get("status") != "READY":
        return info

    session = requests.Session()
    for ck in info["cookies"]:
        if "lirmi.com" in ck.get("domain", ""):
            session.cookies.set(ck["name"], ck["value"], domain=ck["domain"], path=ck.get("path", "/"))

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome Safari/537.36",
        "Referer": "https://libro.lirmi.com/",
    }

    sync_dir = os.path.join(data_dir, "cdp_latest_xls")
    sync_tmp = os.path.join(data_dir, f"cdp_tmp_{uuid.uuid4().hex[:8]}")
    os.makedirs(sync_tmp, exist_ok=True)

    user_id = info["user_id"]
    api_token = info.get("api_token") or ""
    csrf_token = info.get("csrf_token") or ""
    resolved_periodo_id = int(periodo_id) if periodo_id is not None else info["periodo_id"]
    resolved_asig_id = int(asignatura_id) if asignatura_id is not None else info["asignatura_id"]
    chosen_subject_name = asignatura_query or info.get("asignatura_name") or ""
    for a in info.get("asignaturas", []):
        if int(a["id"]) == resolved_asig_id:
            chosen_subject_name = a["nombre"]
            break

    def _fetch_course_roster(gid: int) -> list[dict]:
        if not api_token:
            return []
        try:
            m_url = (
                f"https://libro.lirmi.com/api/v1/cursos-aulas/{gid}/matriculas"
                f"?curso_id={gid}&asignatura_id={resolved_asig_id}&user_id={user_id}&type=cursos"
            )
            m_headers = {
                **headers,
                "Accept": "application/json",
                "X-Requested-With": "XMLHttpRequest",
                "Authorization": f"Bearer {api_token}",
            }
            if csrf_token:
                m_headers["X-CSRF-TOKEN"] = csrf_token
            mr = session.get(m_url, headers=m_headers, timeout=20)
            if mr.status_code != 200:
                return []
            data = mr.json().get("data")
            if not isinstance(data, list):
                return []
            out: list[dict] = []
            for s in data:
                if not isinstance(s, dict):
                    continue
                ap_pat = str(s.get("apellido_paterno") or s.get("apellidoPaterno") or "").strip()
                ap_mat = str(s.get("apellido_materno") or s.get("apellidoMaterno") or "").strip()
                nombres = str(s.get("nombres") or "").strip()
                raw_nl = s.get("numero_lista") if s.get("numero_lista") is not None else s.get("numeroLista")
                try:
                    n_lista = int(raw_nl) if raw_nl is not None else None
                except (ValueError, TypeError):
                    n_lista = None
                fecha_ret = str(s.get("fecha_retiro") or s.get("fechaRetiro") or "").strip()
                out.append(
                    {
                        "n_lista": n_lista,
                        "norm_name": engine.norm_name(f"{ap_pat} {ap_mat} {nombres}"),
                        "alt_name": engine.norm_name(f"{nombres} {ap_pat} {ap_mat}"),
                        "es_pie": bool(s.get("es_pie")),
                        "retirado": bool(fecha_ret),
                        "fecha_retiro": fecha_ret,
                    }
                )
            return out
        except Exception:
            return []

    def download_one(item):
        idx, (cname, gid) = item
        url = (
            "https://libro.lirmi.com/docs/resumenexcel/download"
            f"?grupoId={gid}&grupoType=cursos&asignaturaId={resolved_asig_id}"
            f"&periodoId={resolved_periodo_id}&userId={user_id}&tipo_evaluacion_id=1"
        )
        try:
            r = session.get(url, headers=headers, timeout=45, allow_redirects=True)
        except requests.RequestException as exc:
            return ("ERROR", cname, f"Error de red ({exc})", [])
        if "login.lirmi.com" in r.url or b"<html" in r.content[:250].lower():
            return ("AUTH_REQUIRED", cname, None, [])
        if r.status_code >= 500 or r.status_code in (401, 403, 429):
            return ("ERROR", cname, f"HTTP {r.status_code}", [])
        if r.status_code != 200 or len(r.content) < 1000:
            return ("SKIP", cname, f"HTTP {r.status_code} ({len(r.content)} bytes)", [])
        out_path = os.path.join(sync_tmp, f"Resumen_{idx:02d}_{gid}.xls")
        with open(out_path, "wb") as f:
            f.write(r.content)
        roster = _fetch_course_roster(gid)
        return ("OK", cname, out_path, roster)

    try:
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(download_one, enumerate(info["cursos"], 1)))

        ok_results = [r for r in results if r[0] == "OK"]
        skipped = [c for st, c, _, _ in results if st == "SKIP"]
        errors = [(c, msg) for st, c, msg, _ in results if st == "ERROR"]

        if not ok_results and any(st == "AUTH_REQUIRED" for st, _, _, _ in results):
            return {
                "status": "AUTH_REQUIRED",
                "message": "La sesión de Lirmi expiró. Inicia sesión manualmente en la ventana de Chrome Lirmi y reintenta.",
            }

        if errors:
            failed_txt = ", ".join(f"{c} ({msg})" for c, msg in errors[:4])
            if len(errors) > 4:
                failed_txt += f" y {len(errors) - 4} más"
            return {
                "status": "PARTIAL_ERROR",
                "downloaded": len(ok_results),
                "failed": [{"curso": c, "reason": msg} for c, msg in errors],
                "skipped": skipped,
                "message": f"Sincronización incompleta: fallaron {len(errors)} curso(s) [{failed_txt}]. Se conservaron los datos anteriores sin sobrescribir.",
            }

        if not ok_results:
            return {
                "status": "NO_DATA",
                "message": f"No se descargaron planillas válidas para la asignatura seleccionada (ID {resolved_asig_id}). Verifica que esa asignatura tenga calificaciones en Lirmi.",
            }

        roster_by_file = {
            os.path.basename(out_path): roster
            for _, _, out_path, roster in ok_results
            if out_path and roster
        }
        try:
            payload = engine.parse_xls_folder(sync_tmp, data_dir=data_dir, lirmi_roster_by_file=roster_by_file)
        except Exception as exc:
            return {
                "status": "INVALID_DATA",
                "message": str(exc),
            }

        if chosen_subject_name and not payload.get("subject"):
            payload["subject"] = chosen_subject_name
        engine.save_dataset(data_dir, payload)
        if payload.get("subject"):
            engine.save_profile_config(data_dir, subject=payload["subject"])

        # Promote staged XLS folder atomically over cdp_latest_xls only after full validation
        old_sync_dir = f"{sync_dir}.old_{uuid.uuid4().hex[:6]}"
        if os.path.isdir(sync_dir):
            os.replace(sync_dir, old_sync_dir)
        try:
            os.replace(sync_tmp, sync_dir)
        finally:
            shutil.rmtree(old_sync_dir, ignore_errors=True)

        pie_count = sum(
            1
            for c in payload.get("courses", [])
            for s in c.get("students", [])
            if not s.get("retirado") and s.get("pie_pdf")
        )
        retirados_count = sum(
            1
            for c in payload.get("courses", [])
            for s in c.get("students", [])
            if s.get("retirado")
        )

        # Best-effort companion sync of 1st Semester XLS when syncing 2nd Semester so Annual Monitoreo has Síntesis 1° Sem. automatically
        sem1_synced_count = 0
        sem1_periodo_id = None
        for p in info.get("periodos", []):
            p_norm_i = engine.norm_name(p.get("nombre") or "")
            if ("PRIMER" in p_norm_i or "1ER" in p_norm_i or "1°" in p_norm_i) and int(p["id"]) != resolved_periodo_id:
                sem1_periodo_id = int(p["id"])
                break
        if sem1_periodo_id is not None:
            sem1_tmp = os.path.join(data_dir, f"cdp_sem1_tmp_{uuid.uuid4().hex[:8]}")
            os.makedirs(sem1_tmp, exist_ok=True)
            try:
                def download_sem1_one(item):
                    idx_s, (cname_s, gid_s) = item
                    u_s = (
                        "https://libro.lirmi.com/docs/resumenexcel/download"
                        f"?grupoId={gid_s}&grupoType=cursos&asignaturaId={resolved_asig_id}"
                        f"&periodoId={sem1_periodo_id}&userId={user_id}&tipo_evaluacion_id=1"
                    )
                    try:
                        r_s = session.get(u_s, headers=headers, timeout=35, allow_redirects=True)
                    except requests.RequestException:
                        return None
                    if r_s.status_code != 200 or len(r_s.content) < 1000 or b"<html" in r_s.content[:250].lower() or "login.lirmi.com" in r_s.url:
                        return None
                    out_s = os.path.join(sem1_tmp, f"Resumen_S1_{idx_s:02d}_{gid_s}.xls")
                    with open(out_s, "wb") as fs:
                        fs.write(r_s.content)
                    return (cname_s, out_s)

                with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
                    s1_results = list(pool.map(download_sem1_one, enumerate(info["cursos"], 1)))

                def _norm_cname(val: str) -> str:
                    return engine.norm_name(str(val or "").replace("º", "°").replace("ª", "°"))

                course_by_norm = {
                    _norm_cname(c_item["course"]["name"]): c_item
                    for c_item in payload.get("courses", [])
                }
                sem1_by_key = {}
                for res_item in s1_results:
                    if not res_item:
                        continue
                    cname_s, xls_s = res_item
                    try:
                        parsed_s1 = monitoreo_engine.parse_lirmi_excel_any_subject(xls_s)
                    except Exception:
                        continue
                    matched_c = course_by_norm.get(_norm_cname(parsed_s1.get("curso") or cname_s)) or course_by_norm.get(_norm_cname(cname_s))
                    if matched_c:
                        monitoreo_engine._merge_sem1_roster_flags(parsed_s1, matched_c.get("students", []))
                        target_key = f"sync::{matched_c['course']['name']}"
                    else:
                        raw_c = str(parsed_s1.get("curso") or cname_s).replace("º", "°").replace("ª", "°").strip()
                        target_key = f"sync::{raw_c}"
                    syn_s1 = engine.resolve_synthesis_col(parsed_s1, subject=parsed_s1.get("asignatura"))
                    if not syn_s1 and parsed_s1.get("calif_headers"):
                        syn_s1 = parsed_s1["calif_headers"][-1]
                    parsed_s1["selected_synthesis_col"] = syn_s1
                    sem1_by_key[target_key] = parsed_s1
                if sem1_by_key:
                    monitoreo_engine.save_annual_sem1_sources_bulk(data_dir, sem1_by_key)
                    sem1_synced_count = len(sem1_by_key)
            except Exception:
                pass
            finally:
                shutil.rmtree(sem1_tmp, ignore_errors=True)

        elapsed = round(time.perf_counter() - t0, 1)
        return {
            "status": "OK",
            "partial": bool(skipped),
            "elapsed_sec": elapsed,
            "downloaded": len(ok_results),
            "sem1_synced_count": sem1_synced_count,
            "expected": len(info["cursos"]),
            "skipped": skipped,
            "pie_count": pie_count,
            "retirados_count": retirados_count,
            "subject": payload.get("subject") or chosen_subject_name,
            "periodo": payload.get("periodo") or periodo_query,
            "asignaturas": info.get("asignaturas", []),
            "periodos": info.get("periodos", []),
            "updated_at": payload.get("updated_at"),
            "payload": payload,
        }
    finally:
        shutil.rmtree(sync_tmp, ignore_errors=True)
