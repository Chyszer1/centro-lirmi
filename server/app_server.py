"""MCP server + desktop backend tools for Centro Lirmi."""

import argparse
import os
import sys
import threading

from fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app_paths
import desktop_settings
import engine
import lirmi_cdp_sync
import monitoreo_engine
import pending_tracker
import rice_engine
import updater
import version

APP_URI = "ui://centro-lirmi/app.html"
UI_HTML_PATH = str(app_paths.get_bundle_dir() / "ui" / "app.html")

parser = argparse.ArgumentParser(add_help=False)
parser.add_argument("--data-dir", default=str(app_paths.get_default_data_dir()))
args, _ = parser.parse_known_args()
DATA_DIR = args.data_dir
os.makedirs(DATA_DIR, exist_ok=True)
app_paths.ensure_default_folders()

_SHUTDOWN_CALLBACK = None

mcp = FastMCP("centro-lirmi")


def _default_sintesis_out() -> str:
    return desktop_settings.paths(DATA_DIR).get("sintesis") or engine.DEFAULT_OUT_DIR


def _schedule_shutdown() -> None:
    if callable(_SHUTDOWN_CALLBACK):
        t = threading.Timer(0.5, _SHUTDOWN_CALLBACK)
        t.daemon = True
        t.start()


def _list_existing_outputs(out_dir):
    if not os.path.isdir(out_dir):
        return []
    out = []
    for name in sorted(os.listdir(out_dir)):
        if name.lower().endswith((".pdf", ".docx")):
            fp = os.path.join(out_dir, name)
            out.append({
                "name": name,
                "path": fp,
                "uri": "file:///" + fp.replace("\\", "/"),
                "ext": os.path.splitext(name)[1].lower().lstrip("."),
                "size_kb": round(os.path.getsize(fp) / 1024, 1),
            })
    return out


@mcp.resource(
    APP_URI,
    name="Centro Lirmi (Ferpalette UI)",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def get_app_html() -> str:
    override = os.environ.get("FERNANDO_EDU_APP_HTML")
    path = override if (override and os.path.isfile(override)) else UI_HTML_PATH
    with open(path, encoding="utf-8") as f:
        return f.read()


@mcp.tool(
    name="open_sintesis_panel",
    title="Centro Lirmi",
    description="Abre el Centro Lirmi estilo Ferpalette para gestionar Síntesis (Eximidos, Lista Completa, Pendientes, Rojos x̄F, Informe Visual) y Monitoreos por evaluación de cualquier asignatura.",
    meta={
        "ui": {"resourceUri": APP_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [
                {"type": "aux_pane", "title": "Centro Lirmi"},
                {"type": "global", "title": "Centro Lirmi"},
            ]
        },
    },
)
def open_sintesis_panel(
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
) -> CallToolResult:
    payload = engine.load_dataset(DATA_DIR)
    ev = engine.evaluate_dataset(payload, general_min=general_min, pie_min=pie_min, red_max=red_max, require_complete=require_complete, data_dir=DATA_DIR)
    t = ev["totals"]
    summary_text = (
        f"Centro Lirmi abierto ({ev['updated_at']}): "
        f"{t['courses']} cursos, {t['act']} activos, {t['ex']} eximidos ({t['ex_pct']}%), "
        f"{t['rinden']} rinden síntesis, {t['pend_students']} pendientes, {t['rojo']} con x̄F < {red_max}."
    )
    return CallToolResult(
        content=[TextContent(type="text", text=summary_text)],
        structuredContent={
            "ready": True,
            "updated_at": ev["updated_at"],
            "params": ev["params"],
            "totals": t,
            "out_dir": _default_sintesis_out(),
        },
    )


@mcp.tool(name="get_centro_dashboard", title="Carga completa Centro Lirmi", meta={"ui": {"visibility": ["app"]}})
def get_centro_dashboard(
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
    out_dir: str | None = None,
) -> CallToolResult:
    resolved_out = (out_dir or "").strip() or _default_sintesis_out()
    payload = engine.load_dataset(DATA_DIR)
    ev = engine.evaluate_dataset(payload, general_min=general_min, pie_min=pie_min, red_max=red_max, require_complete=require_complete, data_dir=DATA_DIR)
    ev["out_dir"] = resolved_out
    ev["existing_files"] = _list_existing_outputs(resolved_out)
    mon = monitoreo_engine.get_all_monitoreos(DATA_DIR, general_min=general_min, pie_min=pie_min, require_complete=require_complete)
    pt = pending_tracker.reconcile_and_build_view(DATA_DIR, ev, payload)
    rice = rice_engine.get_catalog()
    rice["records"] = rice_engine.load_records(DATA_DIR)
    return CallToolResult(
        content=[TextContent(type="text", text="OK")],
        structuredContent={
            "sintesis": ev,
            "monitoreos": mon,
            "pending_tracker": pt,
            "rice": rice,
            "desktop": _build_desktop_config(),
        },
    )


@mcp.tool(name="get_sintesis_data", title="Datos Síntesis", meta={"ui": {"visibility": ["app"]}})
def get_sintesis_data(
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
    out_dir: str | None = None,
) -> CallToolResult:
    resolved_out = (out_dir or "").strip() or _default_sintesis_out()
    payload = engine.load_dataset(DATA_DIR)
    ev = engine.evaluate_dataset(payload, general_min=general_min, pie_min=pie_min, red_max=red_max, require_complete=require_complete, data_dir=DATA_DIR)
    ev["out_dir"] = resolved_out
    ev["existing_files"] = _list_existing_outputs(resolved_out)
    return CallToolResult(content=[TextContent(type="text", text="OK")], structuredContent=ev)


@mcp.tool(name="generate_sintesis_reports", title="Generar reportes Síntesis", meta={"ui": {"visibility": ["app"]}})
def generate_sintesis_reports(
    targets: list[str] | None = None,
    out_dir: str | None = None,
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
) -> CallToolResult:
    resolved_out = (out_dir or "").strip() or _default_sintesis_out()
    tgt = targets or ["all"]
    payload = engine.load_dataset(DATA_DIR)
    ev = engine.evaluate_dataset(payload, general_min=general_min, pie_min=pie_min, red_max=red_max, require_complete=require_complete, data_dir=DATA_DIR)
    files = engine.generate_reports(ev, tgt, resolved_out, DATA_DIR)
    return CallToolResult(
        content=[TextContent(type="text", text=f"Generados {len(files)} archivos.")],
        structuredContent={
            "generated": [{"name": os.path.basename(f), "path": f, "uri": "file:///" + f.replace("\\", "/")} for f in files],
            "existing_files": _list_existing_outputs(resolved_out),
            "out_dir": resolved_out,
        },
    )


@mcp.tool(name="reprocess_xls_folder", title="Reprocesar Excel Lirmi", meta={"ui": {"visibility": ["app"]}})
def reprocess_xls_folder(
    xls_folder: str,
    pie_pdf_path: str | None = None,
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
    out_dir: str | None = None,
) -> CallToolResult:
    resolved_out = (out_dir or "").strip() or _default_sintesis_out()
    payload = engine.reprocess_xls_folder(xls_folder, DATA_DIR, pie_pdf_path=pie_pdf_path)
    ev = engine.evaluate_dataset(payload, general_min=general_min, pie_min=pie_min, red_max=red_max, require_complete=require_complete, data_dir=DATA_DIR)
    ev["out_dir"] = resolved_out
    ev["existing_files"] = _list_existing_outputs(resolved_out)
    return CallToolResult(
        content=[TextContent(type="text", text=f"Reprocesados {len(ev['courses'])} cursos.")],
        structuredContent=ev,
    )


# ------------------------------------------------------------------------------
# MONITOREOS MULTI-ASIGNATURA (app-only tools)
# ------------------------------------------------------------------------------
@mcp.tool(name="get_monitoreos_data", title="Datos Monitoreos", meta={"ui": {"visibility": ["app"]}})
def get_monitoreos_data() -> CallToolResult:
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR)
    return CallToolResult(content=[TextContent(type="text", text="OK")], structuredContent=data)


@mcp.tool(name="save_monitoreo_notes", title="Guardar notas pedagógicas Monitoreo", meta={"ui": {"visibility": ["app"]}})
def save_monitoreo_notes(course_key: str, eval_notes: dict) -> CallToolResult:
    monitoreo_engine.save_pedagogical_notes(DATA_DIR, course_key, eval_notes)
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR)
    return CallToolResult(content=[TextContent(type="text", text="Guardado")], structuredContent=data)


@mcp.tool(name="save_monitoreo_annual", title="Guardar Monitoreo Anual", meta={"ui": {"visibility": ["app"]}})
def save_monitoreo_annual(
    course_key: str,
    unidad_0_objetivos: str = "",
    manual_columns: dict | None = None,
    eval_notes: dict | None = None,
    include_diagnostico: bool | None = None,
    include_unidad_0: bool | None = None,
) -> CallToolResult:
    monitoreo_engine.save_annual_course_config(
        DATA_DIR,
        course_key,
        unidad_0_objetivos=unidad_0_objetivos,
        manual_columns=manual_columns,
        eval_notes=eval_notes,
        include_diagnostico=include_diagnostico,
        include_unidad_0=include_unidad_0,
    )
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR)
    return CallToolResult(content=[TextContent(type="text", text="Monitoreo anual guardado")], structuredContent=data)


@mcp.tool(name="import_monitoreo_sem1_excel", title="Importar Excel 1° Semestre para Monitoreo Anual", meta={"ui": {"visibility": ["app"]}})
def import_monitoreo_sem1_excel(
    course_key: str,
    xls_path: str,
    synthesis_col: str | None = None,
    general_min: float = 6.3,
    pie_min: float = 6.0,
) -> CallToolResult:
    parsed = monitoreo_engine.import_annual_sem1_excel(
        DATA_DIR,
        course_key,
        xls_path,
        synthesis_col=synthesis_col,
        general_min=general_min,
        pie_min=pie_min,
    )
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR, general_min=general_min, pie_min=pie_min)
    data["selected_key"] = course_key
    return CallToolResult(
        content=[TextContent(type="text", text=f"Excel 1° Semestre importado ({parsed.get('curso', '')}).")],
        structuredContent=data,
    )


@mcp.tool(name="set_monitoreo_sem1_synthesis", title="Elegir columna de Síntesis 1° Semestre", meta={"ui": {"visibility": ["app"]}})
def set_monitoreo_sem1_synthesis(
    course_key: str,
    synthesis_col: str,
    general_min: float = 6.3,
    pie_min: float = 6.0,
) -> CallToolResult:
    monitoreo_engine.set_annual_sem1_synthesis(DATA_DIR, course_key, synthesis_col)
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR, general_min=general_min, pie_min=pie_min)
    data["selected_key"] = course_key
    return CallToolResult(content=[TextContent(type="text", text="Síntesis 1° Semestre actualizada.")], structuredContent=data)


@mcp.tool(name="clear_monitoreo_sem1_excel", title="Quitar Excel 1° Semestre de Monitoreo Anual", meta={"ui": {"visibility": ["app"]}})
def clear_monitoreo_sem1_excel(course_key: str) -> CallToolResult:
    monitoreo_engine.clear_annual_sem1_excel(DATA_DIR, course_key)
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR)
    data["selected_key"] = course_key
    return CallToolResult(content=[TextContent(type="text", text="Excel 1° Semestre quitado.")], structuredContent=data)


@mcp.tool(name="import_monitoreo_excel", title="Importar Excel Lirmi a Monitoreos", meta={"ui": {"visibility": ["app"]}})
def import_monitoreo_excel(xls_path: str, withdrawn_numbers: list[int] | None = None) -> CallToolResult:
    parsed = monitoreo_engine.add_or_update_custom_source(DATA_DIR, xls_path, withdrawn_numbers=withdrawn_numbers)
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR)
    data["selected_key"] = parsed["key"]
    return CallToolResult(content=[TextContent(type="text", text=f"Importado {parsed['curso']} ({parsed['asignatura']})")], structuredContent=data)


@mcp.tool(name="toggle_monitoreo_withdrawn", title="Cambiar estado retirado en Monitoreo", meta={"ui": {"visibility": ["app"]}})
def toggle_monitoreo_withdrawn(course_key: str, n_lista: int, retirado: bool) -> CallToolResult:
    monitoreo_engine.toggle_custom_withdrawn(DATA_DIR, course_key, n_lista, retirado)
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR)
    data["selected_key"] = course_key
    return CallToolResult(content=[TextContent(type="text", text="OK")], structuredContent=data)


@mcp.tool(name="toggle_monitoreo_synthesis", title="Marcar o desmarcar evaluación de Síntesis", meta={"ui": {"visibility": ["app"]}})
def toggle_monitoreo_synthesis(
    course_key: str,
    eval_name: str,
    is_synthesis: bool,
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
    out_dir: str | None = None,
) -> CallToolResult:
    resolved_out = (out_dir or "").strip() or _default_sintesis_out()
    payload = engine.load_dataset(DATA_DIR)
    target_cname = course_key.split("::", 1)[1] if "::" in course_key else course_key
    target_subject = payload.get("subject")
    if course_key.startswith("custom::"):
        for csrc in monitoreo_engine.load_custom_sources(DATA_DIR):
            if csrc.get("key") == course_key:
                target_cname = csrc.get("curso") or target_cname
                target_subject = csrc.get("asignatura") or target_subject
                break
    engine.save_synthesis_override(
        DATA_DIR,
        course_key,
        eval_name if is_synthesis else "",
        course_name=target_cname,
        subject=target_subject,
    )
    ev = engine.evaluate_dataset(payload, general_min=general_min, pie_min=pie_min, red_max=red_max, require_complete=require_complete, data_dir=DATA_DIR)
    ev["out_dir"] = resolved_out
    ev["existing_files"] = _list_existing_outputs(resolved_out)
    mon = monitoreo_engine.get_all_monitoreos(DATA_DIR, general_min=general_min, pie_min=pie_min, require_complete=require_complete)
    pt = pending_tracker.reconcile_and_build_view(DATA_DIR, ev, payload)
    return CallToolResult(
        content=[TextContent(type="text", text="Regla de Síntesis actualizada.")],
        structuredContent={
            "sintesis": ev,
            "monitoreos": mon,
            "pending_tracker": pt,
        },
    )


@mcp.tool(name="export_monitoreo_docx", title="Exportar Monitoreo institucional DOCX/PDF", meta={"ui": {"visibility": ["app"]}})
def export_monitoreo_docx(
    course_key: str,
    out_dir: str | None = None,
    general_min: float = 6.3,
    pie_min: float = 6.0,
    require_complete: bool = True,
    template_format: str = "evaluaciones",
) -> CallToolResult:
    data = monitoreo_engine.get_all_monitoreos(DATA_DIR, general_min=general_min, pie_min=pie_min, require_complete=require_complete)
    target = next((c for c in data["courses"] if c["key"] == course_key), None)
    if not target:
        raise ValueError(f"Curso no encontrado en Monitoreos: {course_key}")
    dest = out_dir or data["default_out_dir"]
    fmt = (template_format or "evaluaciones").strip().lower()
    if fmt == "anual":
        files = monitoreo_engine.generate_monitoreo_anual_docx(target, dest, DATA_DIR)
    else:
        files = monitoreo_engine.generate_monitoreo_docx(target, dest, DATA_DIR)
    return CallToolResult(
        content=[TextContent(type="text", text=f"Exportado Monitoreo ({len(files)} archivos).")],
        structuredContent={
            "generated": [{"name": os.path.basename(f), "path": f, "uri": "file:///" + f.replace("\\", "/")} for f in files],
            "out_dir": dest,
        },
    )


# ------------------------------------------------------------------------------
# SINCRONIZACIÓN RÁPIDA CDP (0 tokens IA, ~3-5 segundos)
# ------------------------------------------------------------------------------
@mcp.tool(name="launch_lirmi_cdp", title="Abrir Chrome Lirmi (CDP)", meta={"ui": {"visibility": ["app"]}})
def launch_lirmi_cdp() -> CallToolResult:
    res = lirmi_cdp_sync.launch_lirmi_browser(DATA_DIR)
    return CallToolResult(content=[TextContent(type="text", text=res["message"])], structuredContent=res)


@mcp.tool(name="inspect_lirmi_options", title="Detectar asignaturas y cursos en Lirmi (CDP)", meta={"ui": {"visibility": ["app"]}})
def inspect_lirmi_options() -> CallToolResult:
    res = lirmi_cdp_sync.inspect_lirmi_options(DATA_DIR)
    return CallToolResult(content=[TextContent(type="text", text=res.get("message", "OK"))], structuredContent=res)


@mcp.tool(name="sync_lirmi_fast_cdp", title="Sincronizar rápido desde Lirmi (CDP)", meta={"ui": {"visibility": ["app"]}})
def sync_lirmi_fast_cdp(
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
    out_dir: str | None = None,
    asignatura_id: int | None = None,
    asignatura_query: str = "",
    periodo_id: int | None = None,
    periodo_query: str = "SEGUNDO SEMESTRE",
) -> CallToolResult:
    resolved_out = (out_dir or "").strip() or _default_sintesis_out()
    res = lirmi_cdp_sync.sync_all_courses_cdp(
        DATA_DIR,
        periodo_query=periodo_query,
        asignatura_query=asignatura_query,
        asignatura_id=asignatura_id,
        periodo_id=periodo_id,
    )
    if res.get("status") != "OK":
        return CallToolResult(content=[TextContent(type="text", text=res["message"])], structuredContent=res)

    payload = res["payload"]
    ev = engine.evaluate_dataset(payload, general_min=general_min, pie_min=pie_min, red_max=red_max, require_complete=require_complete, data_dir=DATA_DIR)
    ev["out_dir"] = resolved_out
    ev["existing_files"] = _list_existing_outputs(resolved_out)
    mon = monitoreo_engine.get_all_monitoreos(DATA_DIR, general_min=general_min, pie_min=pie_min, require_complete=require_complete)
    pt = pending_tracker.reconcile_and_build_view(DATA_DIR, ev, payload)
    return CallToolResult(
        content=[TextContent(type="text", text=f"Sincronizados {res['downloaded']} cursos en {res['elapsed_sec']}s.")],
        structuredContent={
            "status": "OK",
            "partial": bool(res.get("partial")),
            "elapsed_sec": res["elapsed_sec"],
            "downloaded": res["downloaded"],
            "expected": res.get("expected", res["downloaded"]),
            "skipped": res.get("skipped", []),
            "failed": res.get("failed", []),
            "pie_count": res.get("pie_count", 0),
            "retirados_count": res.get("retirados_count", 0),
            "subject": res.get("subject", ""),
            "periodo": res.get("periodo", ""),
            "asignaturas": res.get("asignaturas", []),
            "periodos": res.get("periodos", []),
            "sintesis": ev,
            "monitoreos": mon,
            "pending_tracker": pt,
        },
    )


# ------------------------------------------------------------------------------
# SEGUIMIENTO VIVO DE NOTAS PENDIENTES (app-only tools)
# ------------------------------------------------------------------------------
def _build_tracker(general_min=6.3, pie_min=6.0, red_max=4.0, require_complete=True):
    payload = engine.load_dataset(DATA_DIR)
    ev = engine.evaluate_dataset(
        payload,
        general_min=general_min,
        pie_min=pie_min,
        red_max=red_max,
        require_complete=require_complete,
        data_dir=DATA_DIR,
    )
    return pending_tracker.reconcile_and_build_view(DATA_DIR, ev, payload)


@mcp.tool(name="get_pending_tracker", title="Obtener seguimiento de Notas Pendientes", meta={"ui": {"visibility": ["app"]}})
def get_pending_tracker(
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
) -> CallToolResult:
    pt = _build_tracker(general_min, pie_min, red_max, require_complete)
    return CallToolResult(content=[TextContent(type="text", text="OK")], structuredContent=pt)


@mcp.tool(name="update_pending_record", title="Actualizar estado de Nota Pendiente", meta={"ui": {"visibility": ["app"]}})
def update_pending_record(
    record_key: str,
    status: str,
    tentative_grade: float | None = None,
    date: str = "",
    notes: str = "",
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
) -> CallToolResult:
    pending_tracker.update_record(
        DATA_DIR,
        record_key=record_key,
        status=status,
        tentative_grade=tentative_grade,
        date=date,
        notes=notes,
    )
    pt = _build_tracker(general_min, pie_min, red_max, require_complete)
    return CallToolResult(content=[TextContent(type="text", text="Actualizado")], structuredContent=pt)


@mcp.tool(name="export_pending_backup", title="Exportar respaldo JSON de Notas Pendientes", meta={"ui": {"visibility": ["app"]}})
def export_pending_backup(out_dir: str | None = None) -> CallToolResult:
    import json
    backup = pending_tracker.export_backup_payload(DATA_DIR)
    dest = (out_dir or "").strip() or _default_sintesis_out()
    os.makedirs(dest, exist_ok=True)
    fname = "Respaldo_Notas_Pendientes.json"
    fpath = os.path.join(dest, fname)
    txt = json.dumps(backup, ensure_ascii=False, indent=2)
    with open(fpath, "w", encoding="utf-8") as f:
        f.write(txt)
    return CallToolResult(
        content=[TextContent(type="text", text=f"Respaldo guardado en {fpath}")],
        structuredContent={
            "filename": fname,
            "path": fpath,
            "uri": "file:///" + fpath.replace("\\", "/"),
            "json_text": txt,
            "count": len(backup.get("records", {})),
        },
    )


@mcp.tool(name="import_pending_backup", title="Importar respaldo JSON de Notas Pendientes", meta={"ui": {"visibility": ["app"]}})
def import_pending_backup(
    json_text: str,
    merge: bool = True,
    general_min: float = 6.3,
    pie_min: float = 6.0,
    red_max: float = 4.0,
    require_complete: bool = True,
) -> CallToolResult:
    pending_tracker.import_backup_payload(DATA_DIR, json_text, merge=merge)
    pt = _build_tracker(general_min, pie_min, red_max, require_complete)
    return CallToolResult(
        content=[TextContent(type="text", text="Respaldo importado y reconciliado.")],
        structuredContent=pt,
    )


# ------------------------------------------------------------------------------
# ASISTENTE ORIENTATIVO RICE (app-only tools)
# ------------------------------------------------------------------------------
@mcp.tool(name="get_rice_data", title="Obtener catálogo y bitácora RICE", meta={"ui": {"visibility": ["app"]}})
def get_rice_data() -> CallToolResult:
    payload = rice_engine.get_catalog()
    payload["records"] = rice_engine.load_records(DATA_DIR)
    return CallToolResult(content=[TextContent(type="text", text="OK")], structuredContent=payload)


@mcp.tool(name="save_rice_record", title="Guardar registro orientativo RICE en bitácora", meta={"ui": {"visibility": ["app"]}})
def save_rice_record(
    record: dict,
) -> CallToolResult:
    records = rice_engine.save_record(DATA_DIR, record)
    return CallToolResult(content=[TextContent(type="text", text="Guardado en bitácora")], structuredContent={"records": records})


@mcp.tool(name="delete_rice_record", title="Eliminar registro de bitácora RICE", meta={"ui": {"visibility": ["app"]}})
def delete_rice_record(record_id: str) -> CallToolResult:
    records = rice_engine.delete_record(DATA_DIR, record_id)
    return CallToolResult(content=[TextContent(type="text", text="Eliminado de bitácora")], structuredContent={"records": records})


# ------------------------------------------------------------------------------
# CONFIGURACIÓN DE CARPETAS, REQUISITOS Y ACTUALIZACIONES (DESKTOP WINDOWS)
# ------------------------------------------------------------------------------
def _build_desktop_config() -> dict:
    folders = desktop_settings.paths(DATA_DIR)
    profile = desktop_settings.get_profile(DATA_DIR)
    cloud_warnings = {k: app_paths.is_cloud_synced_path(v) for k, v in folders.items()}
    rb = updater._latest_rollback_backup(DATA_DIR)
    return {
        "version": version.APP_VERSION,
        "github_repo": profile.get("updates_repo") or version.get_github_repo(),
        "app_root": str(app_paths.get_app_root()),
        "install_dir": str(app_paths.get_install_dir()),
        "data_dir": str(DATA_DIR),
        "docs_root": str(app_paths.get_docs_root()),
        "folders": folders,
        "cloud_warnings": cloud_warnings,
        "profile": {
            "school_name": profile.get("school_name") or "",
            "teacher_name": profile.get("teacher_name") or "",
            "updates_repo": profile.get("updates_repo") or "",
        },
        "requirements": desktop_settings.requirements(),
        "self_update_supported": updater.can_self_update(),
        "has_rollback": bool(rb),
        "rollback_version": rb["version"] if rb else "",
        "last_update_status": updater.get_last_update_status(DATA_DIR),
    }


@mcp.tool(name="get_desktop_config", title="Obtener configuración de escritorio", meta={"ui": {"visibility": ["app"]}})
def get_desktop_config() -> CallToolResult:
    cfg = _build_desktop_config()
    return CallToolResult(content=[TextContent(type="text", text="OK")], structuredContent=cfg)


@mcp.tool(name="save_desktop_folders", title="Guardar carpetas configurables", meta={"ui": {"visibility": ["app"]}})
def save_desktop_folders(folders: dict) -> CallToolResult:
    desktop_settings.save_paths(DATA_DIR, folders)
    cfg = _build_desktop_config()
    return CallToolResult(content=[TextContent(type="text", text="Carpetas guardadas.")], structuredContent=cfg)


@mcp.tool(name="reset_desktop_folders", title="Restaurar carpetas por defecto", meta={"ui": {"visibility": ["app"]}})
def reset_desktop_folders() -> CallToolResult:
    desktop_settings.reset_paths(DATA_DIR)
    cfg = _build_desktop_config()
    return CallToolResult(content=[TextContent(type="text", text="Carpetas por defecto restauradas.")], structuredContent=cfg)


@mcp.tool(name="choose_desktop_folder", title="Seleccionar carpeta de Windows", meta={"ui": {"visibility": ["app"]}})
def choose_desktop_folder(initial_dir: str | None = None) -> CallToolResult:
    chosen = desktop_settings.choose_folder(initial_dir=initial_dir)
    return CallToolResult(
        content=[TextContent(type="text", text=chosen or "Cancelado")],
        structuredContent={"path": chosen, "cancelled": not bool(chosen)},
    )


@mcp.tool(name="open_desktop_folder", title="Abrir carpeta local en Explorador", meta={"ui": {"visibility": ["app"]}})
def open_desktop_folder(key: str = "docs_root", custom_path: str | None = None) -> CallToolResult:
    folders = desktop_settings.paths(DATA_DIR)
    if custom_path and custom_path.strip():
        target = custom_path.strip()
    elif key == "docs_root":
        target = str(app_paths.get_docs_root())
    elif key == "data":
        target = str(DATA_DIR)
    elif key in folders:
        target = folders[key]
    else:
        target = str(app_paths.get_docs_root())
    opened = desktop_settings.open_folder_in_explorer(target)
    return CallToolResult(content=[TextContent(type="text", text=opened)], structuredContent={"path": opened})


@mcp.tool(name="save_desktop_profile", title="Guardar datos del establecimiento/docente", meta={"ui": {"visibility": ["app"]}})
def save_desktop_profile(school_name: str = "", teacher_name: str = "", updates_repo: str = "") -> CallToolResult:
    desktop_settings.save_profile(
        DATA_DIR,
        {
            "school_name": school_name,
            "teacher_name": teacher_name,
            "updates_repo": updates_repo,
        },
    )
    cfg = _build_desktop_config()
    return CallToolResult(content=[TextContent(type="text", text="Perfil guardado.")], structuredContent=cfg)


@mcp.tool(name="check_system_requirements", title="Comprobar requisitos del sistema", meta={"ui": {"visibility": ["app"]}})
def check_system_requirements() -> CallToolResult:
    reqs = desktop_settings.requirements()
    return CallToolResult(content=[TextContent(type="text", text="OK")], structuredContent=reqs)


@mcp.tool(name="install_system_requirement", title="Instalar requisito del sistema", meta={"ui": {"visibility": ["app"]}})
def install_system_requirement(key: str, method: str = "auto") -> CallToolResult:
    res = desktop_settings.install(key, method=method)
    res["requirements"] = desktop_settings.requirements()
    return CallToolResult(content=[TextContent(type="text", text=res.get("message", "OK"))], structuredContent=res)


@mcp.tool(name="check_app_updates", title="Buscar actualizaciones en GitHub Releases", meta={"ui": {"visibility": ["app"]}})
def check_app_updates() -> CallToolResult:
    res = updater.check_updates(DATA_DIR)
    return CallToolResult(content=[TextContent(type="text", text=res.get("message", "OK"))], structuredContent=res)


@mcp.tool(name="apply_app_update", title="Descargar y aplicar actualización", meta={"ui": {"visibility": ["app"]}})
def apply_app_update() -> CallToolResult:
    res = updater.apply_update(DATA_DIR, shutdown_cb=_schedule_shutdown)
    return CallToolResult(content=[TextContent(type="text", text=res.get("message", "OK"))], structuredContent=res)


@mcp.tool(name="rollback_app_update", title="Volver a la versión anterior", meta={"ui": {"visibility": ["app"]}})
def rollback_app_update() -> CallToolResult:
    res = updater.rollback_update(DATA_DIR, shutdown_cb=_schedule_shutdown)
    return CallToolResult(content=[TextContent(type="text", text=res.get("message", "OK"))], structuredContent=res)


if __name__ == "__main__":
    mcp.run(show_banner=False)
