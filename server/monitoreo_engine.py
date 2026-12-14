"""Multi-subject Lirmi Monitoreos engine for Centro Lirmi."""

import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime
from html import escape
from pathlib import Path

import xlrd

import app_paths
import desktop_settings
import engine

DEFAULT_TEMPLATE = app_paths.get_bundle_dir() / "assets" / "templates" / "monitoreo-base.docx"
DEFAULT_MONITOREOS_OUT = app_paths.default_folder_map()["monitoreos"]


def resolve_template(data_dir) -> Path:
    if data_dir:
        plantillas_dir = Path(desktop_settings.paths(data_dir).get("plantillas") or "")
        if plantillas_dir.is_dir():
            for pat in ("monitoreo-base.docx", "monitoreo*.docx", "*.docx"):
                hits = sorted(plantillas_dir.glob(pat))
                if hits:
                    return hits[0]
    return app_paths.get_bundle_dir() / "assets" / "templates" / "monitoreo-base.docx"

EMPTY_TOKENS = {"", "nan", "none", "null", "s/n", "sn", "sin nota", "ausente", "a", "-"}


def parse_grade_strict(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        g = round(float(value), 1)
        return g if 1.0 <= g <= 7.0 else None
    s = str(value).strip()
    if s.lower() in EMPTY_TOKENS:
        return None
    norm = s.replace(",", ".")
    if re.fullmatch(r"\d+\s*/\s*\d+", norm) or re.fullmatch(r"\d{2,3}", norm):
        return None
    try:
        g = float(norm)
    except ValueError:
        return None
    return round(g, 1) if 1.0 <= g <= 7.0 else None


def band_for_grade(grade):
    if grade is None:
        return "sin_nota"
    if 5.3 <= grade <= 7.0:
        return "adecuado"
    if 4.2 <= grade <= 5.2:
        return "elemental"
    if 1.0 <= grade <= 4.1:
        return "insuficiente"
    return "sin_nota"


def _notes_path(data_dir):
    return os.path.join(data_dir, "monitoreo_notes.json")


def _custom_sources_path(data_dir):
    return os.path.join(data_dir, "monitoreo_custom_sources.json")


def load_pedagogical_notes(data_dir):
    p = _notes_path(data_dir)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save_pedagogical_notes(data_dir, course_key, eval_notes):
    os.makedirs(data_dir, exist_ok=True)
    all_notes = load_pedagogical_notes(data_dir)
    all_notes[course_key] = eval_notes
    with open(_notes_path(data_dir), "w", encoding="utf-8") as f:
        json.dump(all_notes, f, ensure_ascii=False, indent=2)
    return all_notes


def load_custom_sources(data_dir):
    p = _custom_sources_path(data_dir)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save_custom_sources(data_dir, sources):
    os.makedirs(data_dir, exist_ok=True)
    with open(_custom_sources_path(data_dir), "w", encoding="utf-8") as f:
        json.dump(sources, f, ensure_ascii=False, indent=2)


def parse_lirmi_excel_any_subject(xls_path, withdrawn_numbers=None):
    """Parse any Lirmi grade export (.xls or .xlsx) preserving real subject, teacher, course, and Calif columns."""
    p = Path(xls_path)
    if not p.is_file():
        raise FileNotFoundError(f"No existe el archivo: {xls_path}")

    withdrawn_set = set(withdrawn_numbers or [])
    rows_matrix = []

    if p.suffix.lower() == ".xls":
        wb = xlrd.open_workbook(str(p), ignore_workbook_corruption=True)
        sh = wb.sheet_by_index(0)
        for r in range(sh.nrows):
            rows_matrix.append([sh.cell_value(r, c) for c in range(sh.ncols)])
    else:
        import openpyxl
        wb = openpyxl.load_workbook(str(p), data_only=True)
        sh = wb["Document"] if "Document" in wb.sheetnames else wb.active
        for row in sh.iter_rows(values_only=True):
            rows_matrix.append(list(row))

    meta = {}
    for r in range(min(12, len(rows_matrix))):
        k = str(rows_matrix[r][0] or "").strip().rstrip(":").lower()
        v = str(rows_matrix[r][1] or "").strip() if len(rows_matrix[r]) > 1 else ""
        if k and v:
            meta[k] = v

    header_idx = None
    for r_idx, rvals in enumerate(rows_matrix):
        strs = [str(x or "").strip() for x in rvals]
        if any(v in ("Estudiantes", "Estudiante") for v in strs) and any(v.startswith("Calif") for v in strs):
            header_idx = r_idx
            break
    if header_idx is None:
        raise ValueError("No se encontró fila de encabezados Lirmi (Estudiantes / Calif).")

    headers = [str(x or "").strip() for x in rows_matrix[header_idx]]
    num_col = next((i for i, h in enumerate(headers) if h in ("Nº", "N°", "N?", "No", "Nro")), 0)
    name_col = next((i for i, h in enumerate(headers) if h in ("Estudiantes", "Estudiante")), 1)
    calif_cols = [(i, h) for i, h in enumerate(headers) if h.startswith("Calif")]

    def _find_avg_col(targets):
        for i, h in enumerate(headers):
            hn = engine.norm_name(h)
            hl = h.strip().lower()
            if hl in targets or hn in targets:
                return i
        return None

    col_x2 = _find_avg_col({"x̄2", "x2", "x 2", "promedio 2", "prom 2"})
    col_xf = _find_avg_col({"x̄f", "xf", "x f", "promedio final", "prom final"})

    students = []
    seen = set()
    for rvals in rows_matrix[header_idx + 1:]:
        raw_n = rvals[num_col] if num_col < len(rvals) else None
        if raw_n is None or str(raw_n).strip() == "":
            continue
        try:
            n_lista = int(float(str(raw_n).strip()))
        except (ValueError, TypeError):
            continue
        if n_lista < 1 or n_lista > 200 or n_lista in seen:
            continue
        nombre = str(rvals[name_col] if name_col < len(rvals) else "").strip()
        if len(re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", nombre)) < 2:
            continue
        seen.add(n_lista)
        grades = {}
        for ci, h in calif_cols:
            grades[h] = parse_grade_strict(rvals[ci] if ci < len(rvals) else None)
        x2_val = parse_grade_strict(rvals[col_x2] if col_x2 is not None and col_x2 < len(rvals) else None)
        xf_val = parse_grade_strict(rvals[col_xf] if col_xf is not None and col_xf < len(rvals) else None)
        students.append({
            "n_lista": n_lista,
            "nombre": " ".join(nombre.split()),
            "grades": grades,
            "x2": x2_val,
            "xf": xf_val,
            "retirado": n_lista in withdrawn_set,
        })

    curso = meta.get("curso", p.stem)
    asignatura = meta.get("asignatura", "Asignatura")
    profesor = meta.get("profesor", meta.get("profesor(a)", ""))
    periodo = meta.get("periodo", "")
    fecha = meta.get("fecha", datetime.now().strftime("%d/%m/%Y"))
    key = f"custom::{engine.norm_name(curso)}::{engine.norm_name(asignatura)}::{engine.norm_name(periodo)}"

    return {
        "key": key,
        "source_path": str(p),
        "curso": curso,
        "asignatura": asignatura,
        "profesor": profesor,
        "periodo": periodo,
        "fecha": fecha,
        "calif_headers": [h for _, h in calif_cols],
        "students": students,
    }


def add_or_update_custom_source(data_dir, xls_path, withdrawn_numbers=None):
    parsed = parse_lirmi_excel_any_subject(xls_path, withdrawn_numbers=withdrawn_numbers)
    sources = load_custom_sources(data_dir)
    sources = [s for s in sources if s.get("key") != parsed["key"]]
    sources.append(parsed)
    save_custom_sources(data_dir, sources)
    return parsed


def toggle_custom_withdrawn(data_dir, course_key, n_lista, retirado):
    sources = load_custom_sources(data_dir)
    for src in sources:
        if src.get("key") == course_key:
            for s in src.get("students", []):
                if s["n_lista"] == n_lista:
                    s["retirado"] = bool(retirado)
            save_custom_sources(data_dir, sources)
            return True
    # Also support toggling in main dataset if needed? Keep main dataset immutable unless requested,
    # or allow toggling in custom sources cleanly.
    return False


def _build_eval_entry(idx, name, active, getter, course_notes, is_summary=False, is_synthesis=False, exempt_fn=None):
    counts = {"adecuado": 0, "elemental": 0, "insuficiente": 0, "sin_nota": 0}
    by_band = {"adecuado": [], "elemental": [], "insuficiente": [], "sin_nota": []}
    exempted_students = []
    graded_vals = []

    for s in active:
        g = getter(s)
        if g is None and is_synthesis and exempt_fn and exempt_fn(s):
            exempted_students.append({
                "n_lista": s["n_lista"],
                "nombre": s["nombre"],
                "grade": s.get("x2"),
            })
            continue
        b = band_for_grade(g)
        counts[b] += 1
        if g is not None:
            graded_vals.append(g)
        by_band[b].append({
            "n_lista": s["n_lista"],
            "nombre": s["nombre"],
            "grade": g,
        })

    avg = round(sum(graded_vals) / len(graded_vals), 1) if graded_vals else None
    ev_note = course_notes.get(name, {})
    ex_cnt = len(exempted_students)
    return {
        "index": idx,
        "name": name,
        "is_summary": bool(is_summary),
        "is_synthesis": bool(is_synthesis),
        "graded_count": len(graded_vals),
        "active_students": len(active),
        "expected_count": max(0, len(active) - ex_cnt),
        "exempted_count": ex_cnt,
        "exempted_students": exempted_students,
        "average": avg,
        "counts": counts,
        "students_by_band": by_band,
        "oa_indicador": ev_note.get("oa_indicador", ""),
        "plan_remedial": ev_note.get("plan_remedial", ""),
    }


def _build_course_monitoreo(src, notes_map, general_min=6.3, pie_min=6.0, require_complete=True, overrides=None):
    students = src["students"]
    active = [s for s in students if not s.get("retirado")]
    withdrawn = [s for s in students if s.get("retirado")]
    calif_headers = src["calif_headers"]
    course_notes = notes_map.get(src["key"], {})

    syn_col = engine.resolve_synthesis_col(
        src,
        general_min=general_min,
        pie_min=pie_min,
        overrides=overrides,
        subject=src.get("asignatura"),
    )
    prev_cols = [h for h in calif_headers if h != syn_col] if syn_col else []

    evaluations = []
    for idx, h in enumerate(calif_headers, 1):
        is_syn = bool(syn_col and h == syn_col)
        exempt_fn = (
            (lambda s, pc=prev_cols: engine.is_pre_synthesis_exempt(s, pc, general_min=general_min, pie_min=pie_min, require_complete=require_complete))
            if is_syn
            else None
        )
        evaluations.append(
            _build_eval_entry(
                idx,
                h,
                active,
                lambda s, col=h: s["grades"].get(col),
                course_notes,
                is_summary=False,
                is_synthesis=is_syn,
                exempt_fn=exempt_fn,
            )
        )

    is_segundo = "SEGUNDO" in engine.norm_name(src.get("periodo", ""))
    has_x2 = any(s.get("x2") is not None for s in active)
    has_xf = any(s.get("xf") is not None for s in active)
    if is_segundo or has_x2 or has_xf:
        if has_x2 or is_segundo:
            evaluations.append(
                _build_eval_entry(
                    len(evaluations) + 1,
                    "Prom. 2° Sem. (x̄2)",
                    active,
                    lambda s: s.get("x2"),
                    course_notes,
                    is_summary=True,
                )
            )
        if has_xf or is_segundo:
            evaluations.append(
                _build_eval_entry(
                    len(evaluations) + 1,
                    "Prom. Final (x̄F)",
                    active,
                    lambda s: s.get("xf"),
                    course_notes,
                    is_summary=True,
                )
            )

    return {
        "key": src["key"],
        "is_custom": src.get("is_custom", False),
        "curso": src["curso"],
        "asignatura": src["asignatura"],
        "profesor": src["profesor"],
        "periodo": src["periodo"],
        "fecha": src["fecha"],
        "synthesis_col": syn_col,
        "active_students": len(active),
        "withdrawn_students_count": len(withdrawn),
        "total_students": len(students),
        "students_roster": [
            {"n_lista": s["n_lista"], "nombre": s["nombre"], "retirado": bool(s.get("retirado"))}
            for s in students
        ],
        "evaluations": evaluations,
    }


def get_all_monitoreos(data_dir, general_min=6.3, pie_min=6.0, require_complete=True):
    payload = engine.load_dataset(data_dir)
    profile = engine.get_profile_config(data_dir)
    notes_map = load_pedagogical_notes(data_dir)
    overrides = engine.load_synthesis_overrides(data_dir)
    updated_at = (payload.get("updated_at") or datetime.now().strftime("%d-%m-%Y")).replace("-", "/")
    default_subject = payload.get("subject") or profile.get("subject") or "Asignatura"
    default_teacher = payload.get("teacher_name") or profile.get("teacher_name") or "Docente"
    default_periodo = payload.get("periodo") or profile.get("periodo") or f"PERIODO {datetime.now().strftime('%Y')}"
    folders = desktop_settings.paths(data_dir)

    courses_out = []
    for c_data in payload.get("courses", []):
        c = c_data["course"]
        src = {
            "key": f"sync::{c['name']}",
            "is_custom": False,
            "curso": c["name"],
            "asignatura": default_subject,
            "profesor": default_teacher,
            "periodo": default_periodo,
            "fecha": updated_at,
            "calif_headers": c_data.get("calif_headers", []),
            "students": c_data.get("students", []),
        }
        courses_out.append(_build_course_monitoreo(src, notes_map, general_min=general_min, pie_min=pie_min, require_complete=require_complete, overrides=overrides))

    for csrc in load_custom_sources(data_dir):
        csrc_copy = dict(csrc)
        csrc_copy["is_custom"] = True
        courses_out.append(_build_course_monitoreo(csrc_copy, notes_map, general_min=general_min, pie_min=pie_min, require_complete=require_complete, overrides=overrides))

    return {
        "courses": courses_out,
        "default_out_dir": folders.get("monitoreos") or DEFAULT_MONITOREOS_OUT,
    }


# ------------------------------------------------------------------------------
# INSTITUTIONAL MONITORING DOCX EXPORT (preserving template structure)
# ------------------------------------------------------------------------------
def _fmt_g(x):
    return "" if x is None else f"{round(float(x), 1):.1f}".replace(".", ",")


def _para(text="", bold=False, center=False, size=16):
    jc = '<w:pPr><w:jc w:val="center"/></w:pPr>' if center else ""
    b = f'<w:rPr><w:b/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr>' if bold else f'<w:rPr><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr>'
    parts = str(text).split("\n") if text is not None else [""]
    runs = []
    for i, part in enumerate(parts):
        if i:
            runs.append("<w:r><w:br/></w:r>")
        runs.append(f'<w:r>{b}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return f"<w:p>{jc}{''.join(runs)}</w:p>"


def _cell(text="", width=3000, bold=False, shade=False, center=False, size=16, grid_span=None):
    sh = '<w:shd w:val="clear" w:color="auto" w:fill="D9D9D9"/>' if shade else ""
    span = f'<w:gridSpan w:val="{grid_span}"/>' if grid_span else ""
    return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{span}{sh}<w:vAlign w:val="center"/></w:tcPr>{_para(text, bold=bold, center=center, size=size)}</w:tc>'


def _row(vals, widths, bold=False, shade=False, size=16):
    return "<w:tr>" + "".join(_cell(v, widths[i] if i < len(widths) else 2400, bold=bold, shade=shade, center=(i > 0 or shade), size=size) for i, v in enumerate(vals)) + "</w:tr>"


def _table(rows, grid_widths):
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in grid_widths)
    tbl_grid = f"<w:tblGrid>{grid}</w:tblGrid>"
    borders = '<w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblLayout w:type="fixed"/><w:tblBorders><w:top w:val="single" w:sz="4"/><w:left w:val="single" w:sz="4"/><w:bottom w:val="single" w:sz="4"/><w:right w:val="single" w:sz="4"/><w:insideH w:val="single" w:sz="4"/><w:insideV w:val="single" w:sz="4"/></w:tblBorders></w:tblPr>'
    return "<w:tbl>" + borders + tbl_grid + "".join(rows) + "</w:tbl>"


def _compact_header(title, curso, asig, prof, periodo, fecha, total, withdrawn):
    g = [800, 1300, 900, 1500, 900, 1200, 1700, 700]
    rows = [
        "<w:tr>" + _cell("", g[0], True, True, True, 14) + _cell(title, sum(g[1:]), True, True, False, 28, grid_span=7) + "</w:tr>",
        "<w:tr>" + _cell("CURSO:", g[0], True, True, True, 12) + _cell(curso, g[1], True, False, True, 12) + _cell("ASIGNATURA:", g[2], True, True, True, 12) + _cell(asig, g[3] + g[4], True, False, True, 12, grid_span=2) + _cell("PROFESOR(A):", g[5], True, True, True, 12) + _cell(prof, g[6] + g[7], True, False, True, 12, grid_span=2) + "</w:tr>",
        "<w:tr>" + _cell("PERIODO:", g[0], True, True, True, 12) + _cell(periodo, g[1], True, False, True, 12) + _cell("FECHA:", g[2], True, True, True, 12) + _cell(fecha, g[3], True, False, True, 12) + _cell("MATRÍCULA ACTIVA:", g[4], True, True, True, 12) + _cell(str(total), g[5], True, False, True, 12) + _cell("RETIRADOS/TRASLADADOS:", g[6], True, True, True, 12) + _cell(str(withdrawn), g[7], True, False, True, 12) + "</w:tr>",
    ]
    return _table(rows, g)


def _names_txt(items):
    return "\n".join(f"{x['nombre']} {_fmt_g(x['grade'])}".strip() for x in items)


def generate_monitoreo_docx(course_mon, out_dir, data_dir):
    template_path = resolve_template(data_dir)
    if not template_path.is_file():
        raise FileNotFoundError(f"No se encontró plantilla de monitoreo: {template_path}")

    os.makedirs(out_dir, exist_ok=True)
    safe_curso = re.sub(r'[<>:"/\\|?*]', "", course_mon["curso"]).strip()
    safe_asig = re.sub(r'[<>:"/\\|?*]', "", course_mon["asignatura"]).strip()
    out_docx = Path(out_dir) / f"Monitoreo {safe_curso} - {safe_asig}.docx"

    evals = course_mon["evaluations"]
    total = course_mon["active_students"]
    withdrawn = course_mon["withdrawn_students_count"]
    label_w = 1500
    eval_w = max(850, int((14400 - label_w) / max(len(evals), 1)))
    widths = [label_w] + [eval_w] * len(evals)

    def _hdr_txt(ev):
        if ev.get("is_synthesis"):
            exp = ev.get("expected_count", total)
            ex_c = ev.get("exempted_count", 0)
            return f"{ev['name']} (Síntesis)\nRINDEN: {ev['graded_count']}/{exp} ({ex_c} exim.)\nPROMEDIO: {_fmt_g(ev['average'])}"
        return f"{ev['name']}\nMATRÍCULA ACTIVA: {ev['graded_count']}/{total}\nPROMEDIO: {_fmt_g(ev['average'])}"

    def _sin_nota_txt(ev):
        txt = f"CANTIDAD:\n{ev['counts']['sin_nota']}\nESTUDIANTES\n{_names_txt(ev['students_by_band']['sin_nota'])}"
        if ev.get("is_synthesis") and ev.get("exempted_count", 0) > 0:
            txt += f"\n(Eximidos no rinden: {ev['exempted_count']})"
        return txt

    rows = [
        _row(["NIVELES DE LOGRO"] + [_hdr_txt(ev) for ev in evals], widths, bold=True, shade=True),
        _row(["NIVEL ADECUADO\nCANTIDAD DE ESTUDIANTES\n5.3 a 7.0"] + [f"CANTIDAD:\n{ev['counts']['adecuado']}\nESTUDIANTES" for ev in evals], widths, bold=True, size=14),
        _row(["NIVEL ELEMENTAL\nCANTIDAD DE ESTUDIANTES\n4.2 a 5.2"] + [f"CANTIDAD:\n{ev['counts']['elemental']}\nESTUDIANTES\nNOMBRES Y NOTAS:\n{_names_txt(ev['students_by_band']['elemental'])}" for ev in evals], widths, bold=True, size=14),
        _row(["NIVEL INSUFICIENTE\nCANTIDAD DE ESTUDIANTES\n1.0 a 4.1"] + [f"CANTIDAD:\n{ev['counts']['insuficiente']}\nESTUDIANTES\nNOMBRES Y NOTAS:\n{_names_txt(ev['students_by_band']['insuficiente'])}" for ev in evals], widths, bold=True, size=14),
        _row(["FALTÓ RENDIR"] + [_sin_nota_txt(ev) for ev in evals], widths, shade=True, size=14),
        _row(["OBJETIVOS MENOS LOGRADOS (75% HACIA ABAJO)"] + [ev["oa_indicador"].strip() or "OA/ INDICADOR:" for ev in evals], widths, bold=True),
        _row(["PLAN REMEDIAL (Recuperación de aprendizajes)"] + [ev["plan_remedial"].strip() or "ACCIONES/¿Cuándo?" for ev in evals], widths, bold=True),
    ]

    year_m = re.search(r"20\d{2}", str(course_mon["periodo"])) or re.search(r"20\d{2}", str(course_mon["fecha"]))
    yr = year_m.group(0) if year_m else datetime.now().strftime("%Y")
    header = _compact_header(
        f"Monitoreos de evaluaciones {yr}",
        course_mon["curso"],
        course_mon["asignatura"],
        course_mon["profesor"],
        course_mon["periodo"],
        course_mon["fecha"],
        total,
        withdrawn,
    )
    body_xml = header + _table(rows, widths) + '<w:sectPr><w:pgSz w:w="15840" w:h="12240" w:orient="landscape"/><w:pgMar w:top="720" w:right="720" w:bottom="720" w:left="720" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'

    shutil.copyfile(template_path, out_docx)
    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(out_docx, "r") as z:
            z.extractall(td)
        doc_xml_p = Path(td) / "word" / "document.xml"
        xml = doc_xml_p.read_text(encoding="utf-8")
        doc_xml_p.write_text(re.sub(r"<w:body>[\s\S]*</w:body>", "<w:body>" + body_xml + "</w:body>", xml), encoding="utf-8")
        tmp = out_docx.with_suffix(".tmp.docx")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for f in Path(td).rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(td).as_posix())
        tmp.replace(out_docx)

    pdf_path = engine.convert_to_pdf(str(out_docx), out_dir, os.path.join(data_dir, "lo_profile"))
    return [str(out_docx)] + ([pdf_path] if pdf_path else [])
