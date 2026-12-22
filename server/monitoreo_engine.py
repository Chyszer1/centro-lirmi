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
DEFAULT_ANNUAL_TEMPLATE = app_paths.get_bundle_dir() / "assets" / "templates" / "monitoreo-anual.docx"
DEFAULT_MONITOREOS_OUT = app_paths.default_folder_map()["monitoreos"]


def resolve_template(data_dir) -> Path:
    if data_dir:
        plantillas_dir = Path(desktop_settings.paths(data_dir).get("plantillas") or "")
        if plantillas_dir.is_dir():
            for pat in ("monitoreo-base.docx", "monitoreo*.docx", "*.docx"):
                hits = [h for h in sorted(plantillas_dir.glob(pat)) if "anual" not in h.stem.lower()]
                if hits:
                    return hits[0]
    return app_paths.get_bundle_dir() / "assets" / "templates" / "monitoreo-base.docx"


def resolve_annual_template(data_dir) -> Path:
    if data_dir:
        plantillas_dir = Path(desktop_settings.paths(data_dir).get("plantillas") or "")
        if plantillas_dir.is_dir():
            for pat in ("monitoreo-anual.docx", "*anual*.docx", "*segundo semestre*.docx"):
                hits = sorted(plantillas_dir.glob(pat))
                if hits:
                    return hits[0]
    cand = app_paths.get_bundle_dir() / "assets" / "templates" / "monitoreo-anual.docx"
    return cand if cand.is_file() else resolve_template(data_dir)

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


def _annual_data_path(data_dir):
    return os.path.join(data_dir, "monitoreo_annual.json")


def _canon_annual_key(course_key):
    return str(course_key or "").replace("º", "°").replace("ª", "°")


def _merge_annual_entry(dst, src):
    if not isinstance(src, dict):
        return dst
    out = dict(dst or {})
    if src.get("sem1_source") and not out.get("sem1_source"):
        out["sem1_source"] = src["sem1_source"]
    if src.get("unidad_0_objetivos") and not out.get("unidad_0_objetivos"):
        out["unidad_0_objetivos"] = src["unidad_0_objetivos"]
    if "include_diagnostico" in src and "include_diagnostico" not in out:
        out["include_diagnostico"] = src["include_diagnostico"]
    if "include_unidad_0" in src and "include_unidad_0" not in out:
        out["include_unidad_0"] = src["include_unidad_0"]
    if src.get("manual_columns"):
        merged_m = dict(out.get("manual_columns") or {})
        for mk, mv in src["manual_columns"].items():
            if mk not in merged_m:
                merged_m[mk] = mv
        out["manual_columns"] = merged_m
    return out


def load_annual_data(data_dir):
    p = _annual_data_path(data_dir)
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        normalized = {}
        for k, v in data.items():
            ck = _canon_annual_key(k)
            normalized[ck] = _merge_annual_entry(normalized.get(ck), v)
        return normalized
    except Exception:
        return {}


def save_annual_store(data_dir, annual_map):
    os.makedirs(data_dir, exist_ok=True)
    normalized = {}
    for k, v in (annual_map or {}).items():
        ck = _canon_annual_key(k)
        normalized[ck] = _merge_annual_entry(normalized.get(ck), v) if ck in normalized else v
    p = _annual_data_path(data_dir)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(normalized, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)
    return normalized


def _merge_sem1_roster_flags(parsed, ref_students):
    if not ref_students:
        return parsed
    by_nl = {}
    by_name = {}
    for rs in ref_students:
        if rs.get("n_lista") is not None:
            by_nl[int(rs["n_lista"])] = rs
        nm = engine.norm_name(rs.get("nombre") or "")
        if nm:
            by_name[nm] = rs
    for st in parsed.get("students", []):
        ref = by_name.get(engine.norm_name(st.get("nombre") or "")) or by_nl.get(st.get("n_lista"))
        if ref:
            st["pie_pdf"] = bool(ref.get("pie_pdf"))
            if ref.get("retirado"):
                st["retirado"] = True
    return parsed


def save_annual_course_config(
    data_dir,
    course_key,
    unidad_0_objetivos=None,
    manual_columns=None,
    eval_notes=None,
    include_diagnostico=None,
    include_unidad_0=None,
):
    all_annual = load_annual_data(data_dir)
    entry = dict(all_annual.get(course_key) or {})
    if unidad_0_objetivos is not None:
        entry["unidad_0_objetivos"] = str(unidad_0_objetivos)
    if include_diagnostico is not None:
        entry["include_diagnostico"] = bool(include_diagnostico)
    if include_unidad_0 is not None:
        entry["include_unidad_0"] = bool(include_unidad_0)
    if manual_columns is not None and isinstance(manual_columns, dict):
        cur_manual = dict(entry.get("manual_columns") or {})
        for col_k, col_v in manual_columns.items():
            if isinstance(col_v, dict):
                cur_manual[col_k] = {str(k): str(v or "") for k, v in col_v.items()}
        entry["manual_columns"] = cur_manual
    all_annual[course_key] = entry
    save_annual_store(data_dir, all_annual)

    if eval_notes is not None and isinstance(eval_notes, dict):
        all_notes = load_pedagogical_notes(data_dir)
        cur_notes = dict(all_notes.get(course_key) or {})
        for k, v in eval_notes.items():
            if isinstance(v, dict):
                cur_notes[k] = {
                    "oa_indicador": str(v.get("oa_indicador") or ""),
                    "plan_remedial": str(v.get("plan_remedial") or ""),
                }
        save_pedagogical_notes(data_dir, course_key, cur_notes)
    return all_annual


def save_annual_sem1_sources_bulk(data_dir, sem1_by_course_key):
    if not sem1_by_course_key:
        return load_annual_data(data_dir)
    all_annual = load_annual_data(data_dir)
    for course_key, parsed in sem1_by_course_key.items():
        if not isinstance(parsed, dict):
            continue
        entry = dict(all_annual.get(course_key) or {})
        entry["sem1_source"] = parsed
        all_annual[course_key] = entry
    return save_annual_store(data_dir, all_annual)


def import_annual_sem1_excel(data_dir, course_key, xls_path, synthesis_col=None, general_min=6.3, pie_min=6.0):
    parsed = parse_lirmi_excel_any_subject(xls_path)
    dataset = engine.load_dataset(data_dir)
    target_cname = course_key.split("::", 1)[1] if "::" in course_key else course_key
    norm_target = engine.norm_name(target_cname)
    for c_data in dataset.get("courses", []):
        if engine.norm_name(c_data.get("course", {}).get("name") or "") == norm_target:
            _merge_sem1_roster_flags(parsed, c_data.get("students", []))
            break

    syn_col = synthesis_col if synthesis_col in parsed.get("calif_headers", []) else None
    if not syn_col:
        syn_col = engine.resolve_synthesis_col(
            parsed,
            general_min=general_min,
            pie_min=pie_min,
            subject=parsed.get("asignatura"),
        )
    if not syn_col and parsed.get("calif_headers"):
        syn_col = parsed["calif_headers"][-1]
    parsed["selected_synthesis_col"] = syn_col

    all_annual = load_annual_data(data_dir)
    entry = dict(all_annual.get(course_key) or {})
    entry["sem1_source"] = parsed
    all_annual[course_key] = entry
    save_annual_store(data_dir, all_annual)
    return parsed


def set_annual_sem1_synthesis(data_dir, course_key, synthesis_col):
    all_annual = load_annual_data(data_dir)
    entry = dict(all_annual.get(course_key) or {})
    sem1 = dict(entry.get("sem1_source") or {})
    if not sem1:
        raise ValueError("No hay un Excel de 1° Semestre importado para este curso.")
    if synthesis_col and synthesis_col not in sem1.get("calif_headers", []):
        raise ValueError(f"Columna no encontrada en Excel 1° Semestre: {synthesis_col}")
    sem1["selected_synthesis_col"] = synthesis_col
    entry["sem1_source"] = sem1
    all_annual[course_key] = entry
    save_annual_store(data_dir, all_annual)
    return sem1


def clear_annual_sem1_excel(data_dir, course_key):
    all_annual = load_annual_data(data_dir)
    entry = dict(all_annual.get(course_key) or {})
    entry.pop("sem1_source", None)
    all_annual[course_key] = entry
    save_annual_store(data_dir, all_annual)
    return entry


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

    col_x1 = _find_avg_col({"x̄1", "x1", "x 1", "promedio 1", "prom 1"})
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
        x1_val = parse_grade_strict(rvals[col_x1] if col_x1 is not None and col_x1 < len(rvals) else None)
        x2_val = parse_grade_strict(rvals[col_x2] if col_x2 is not None and col_x2 < len(rvals) else None)
        xf_val = parse_grade_strict(rvals[col_xf] if col_xf is not None and col_xf < len(rvals) else None)
        students.append({
            "n_lista": n_lista,
            "nombre": " ".join(nombre.split()),
            "grades": grades,
            "x1": x1_val,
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


def _build_manual_annual_entry(key, title, course_notes, manual_data, fallback_note_key=None, is_synthesis=False):
    raw = manual_data if isinstance(manual_data, dict) else {}

    def _to_int(val):
        s = str(val or "").strip()
        if not s:
            return 0
        try:
            return max(0, int(float(s.replace(",", "."))))
        except (ValueError, TypeError):
            return 0

    def _parse_lines_students(txt):
        out = []
        for line in str(txt or "").splitlines():
            line = line.strip()
            if not line:
                continue
            m = re.match(r"^(.*?)(?:\s+([1-7](?:[.,]\d)?))?$", line)
            if m:
                nm = m.group(1).strip()
                gr = parse_grade_strict(m.group(2)) if m.group(2) else None
                out.append({"n_lista": 0, "nombre": nm, "grade": gr})
        return out

    el_items = _parse_lines_students(raw.get("elemental_nombres"))
    in_items = _parse_lines_students(raw.get("insuficiente_nombres"))
    sn_items = _parse_lines_students(raw.get("sin_nota_nombres"))
    c_ad = _to_int(raw.get("adecuado"))
    c_el = _to_int(raw.get("elemental")) if str(raw.get("elemental") or "").strip() else len(el_items)
    c_in = _to_int(raw.get("insuficiente")) if str(raw.get("insuficiente") or "").strip() else len(in_items)
    c_sn = _to_int(raw.get("sin_nota")) if str(raw.get("sin_nota") or "").strip() else len(sn_items)
    avg_val = parse_grade_strict(raw.get("promedio"))
    ex_cnt = _to_int(raw.get("eximidos"))
    ri_cnt = _to_int(raw.get("rinden"))

    note_obj = course_notes.get(f"anual::{key}") or (course_notes.get(fallback_note_key) if fallback_note_key else None) or {}
    return {
        "key": key,
        "name": title,
        "mode": "manual",
        "is_synthesis": bool(is_synthesis),
        "average": avg_val,
        "graded_count": c_ad + c_el + c_in,
        "active_students": c_ad + c_el + c_in + c_sn,
        "expected_count": ri_cnt if is_synthesis and ri_cnt else (c_ad + c_el + c_in + c_sn),
        "exempted_count": ex_cnt,
        "exempted_students": [],
        "counts": {
            "adecuado": c_ad,
            "elemental": c_el,
            "insuficiente": c_in,
            "sin_nota": c_sn,
        },
        "students_by_band": {
            "adecuado": [],
            "elemental": el_items,
            "insuficiente": in_items,
            "sin_nota": sn_items,
        },
        "oa_indicador": note_obj.get("oa_indicador", ""),
        "plan_remedial": note_obj.get("plan_remedial", ""),
        "manual_fields": {
            "matricula": str(raw.get("matricula") or ""),
            "promedio": str(raw.get("promedio") or ""),
            "eximidos": str(raw.get("eximidos") or ""),
            "rinden": str(raw.get("rinden") or ""),
            "adecuado": str(raw.get("adecuado") or ""),
            "elemental": str(raw.get("elemental") or ""),
            "elemental_nombres": str(raw.get("elemental_nombres") or ""),
            "insuficiente": str(raw.get("insuficiente") or ""),
            "insuficiente_nombres": str(raw.get("insuficiente_nombres") or ""),
            "sin_nota": str(raw.get("sin_nota") or ""),
            "sin_nota_nombres": str(raw.get("sin_nota_nombres") or ""),
        },
    }


def _wrap_auto_annual_entry(key, title, entry, course_notes, fallback_note_key=None):
    note_obj = course_notes.get(f"anual::{key}") or (course_notes.get(fallback_note_key) if fallback_note_key else None) or {}
    return {
        "key": key,
        "name": title,
        "mode": "auto",
        "is_synthesis": bool(entry.get("is_synthesis")),
        "graded_count": entry.get("graded_count", 0),
        "active_students": entry.get("active_students", 0),
        "expected_count": entry.get("expected_count", entry.get("active_students", 0)),
        "exempted_count": entry.get("exempted_count", 0),
        "exempted_students": entry.get("exempted_students", []),
        "average": entry.get("average"),
        "counts": entry.get("counts", {"adecuado": 0, "elemental": 0, "insuficiente": 0, "sin_nota": 0}),
        "students_by_band": entry.get("students_by_band", {"adecuado": [], "elemental": [], "insuficiente": [], "sin_nota": []}),
        "oa_indicador": note_obj.get("oa_indicador", ""),
        "plan_remedial": note_obj.get("plan_remedial", ""),
        "manual_fields": None,
    }


def _build_course_annual_monitoreo(src, active, evaluations, syn_col, course_notes, annual_entry, general_min=6.3, pie_min=6.0, require_complete=True):
    annual_entry = annual_entry if isinstance(annual_entry, dict) else {}
    manual_cols = annual_entry.get("manual_columns") or {}

    col_diag = _build_manual_annual_entry(
        "diagnostico",
        "DIAGNÓSTICO LIRMI",
        course_notes,
        manual_cols.get("diagnostico"),
        is_synthesis=False,
    )

    e_x1 = _build_eval_entry(1, "Prom. 1° Sem. (x̄1)", active, lambda s: s.get("x1"), course_notes, is_summary=True)
    col_x1 = _wrap_auto_annual_entry("prom_1_sem", "PROMEDIO PRIMER SEMESTRE", e_x1, course_notes)

    e_x2 = next((e for e in evaluations if e.get("name") == "Prom. 2° Sem. (x̄2)"), None)
    if e_x2 is None:
        e_x2 = _build_eval_entry(2, "Prom. 2° Sem. (x̄2)", active, lambda s: s.get("x2"), course_notes, is_summary=True)
    col_x2 = _wrap_auto_annual_entry("prom_2_sem", "PROMEDIO SEGUNDO SEMESTRE", e_x2, course_notes, fallback_note_key="Prom. 2° Sem. (x̄2)")

    sem1_src = annual_entry.get("sem1_source")
    sem1_meta = None
    if isinstance(sem1_src, dict) and sem1_src.get("students"):
        _merge_sem1_roster_flags(sem1_src, src.get("students", []))
        s1_students = [s for s in sem1_src.get("students", []) if not s.get("retirado")]
        s1_headers = sem1_src.get("calif_headers", [])
        s1_syn = sem1_src.get("selected_synthesis_col")
        if not s1_syn or s1_syn not in s1_headers:
            s1_syn = s1_headers[-1] if s1_headers else None
        if s1_syn:
            s1_prev = [h for h in s1_headers if h != s1_syn]
            s1_exempt_fn = lambda s, pc=s1_prev: engine.is_pre_synthesis_exempt(
                s, pc, general_min=general_min, pie_min=pie_min, require_complete=require_complete
            )
            e_s1 = _build_eval_entry(
                4,
                s1_syn,
                s1_students,
                lambda s, col=s1_syn: s.get("grades", {}).get(col),
                course_notes,
                is_synthesis=True,
                exempt_fn=s1_exempt_fn,
            )
            col_s1 = _wrap_auto_annual_entry("sintesis_1_sem", "PRUEBA SÍNTESIS PRIMER SEMESTRE", e_s1, course_notes)
        else:
            col_s1 = _build_manual_annual_entry("sintesis_1_sem", "PRUEBA SÍNTESIS PRIMER SEMESTRE", course_notes, manual_cols.get("sintesis_1_sem"), is_synthesis=True)
        sem1_meta = {
            "source_path": sem1_src.get("source_path", ""),
            "curso": sem1_src.get("curso", ""),
            "asignatura": sem1_src.get("asignatura", ""),
            "periodo": sem1_src.get("periodo", ""),
            "calif_headers": s1_headers,
            "synthesis_col": s1_syn,
        }
    else:
        col_s1 = _build_manual_annual_entry("sintesis_1_sem", "PRUEBA SÍNTESIS PRIMER SEMESTRE", course_notes, manual_cols.get("sintesis_1_sem"), is_synthesis=True)

    e_s2 = next((e for e in evaluations if e.get("is_synthesis") and not e.get("is_summary")), None)
    if e_s2 is None:
        e_s2 = _build_eval_entry(5, syn_col or "Síntesis 2° Sem.", [], lambda _s: None, course_notes, is_synthesis=True)
    col_s2 = _wrap_auto_annual_entry("sintesis_2_sem", "PRUEBA SÍNTESIS SEGUNDO SEMESTRE", e_s2, course_notes, fallback_note_key=syn_col)

    e_xf = next((e for e in evaluations if e.get("name") == "Prom. Final (x̄F)"), None)
    if e_xf is None:
        e_xf = _build_eval_entry(6, "Prom. Final (x̄F)", active, lambda s: s.get("xf"), course_notes, is_summary=True)
    col_xf = _wrap_auto_annual_entry("prom_anual", "PROMEDIO ANUAL", e_xf, course_notes, fallback_note_key="Prom. Final (x̄F)")

    include_diag = bool(annual_entry.get("include_diagnostico", True))
    include_u0 = bool(annual_entry.get("include_unidad_0", True))
    cols = [col_x1, col_x2, col_s1, col_s2, col_xf]
    if include_diag:
        cols.insert(0, col_diag)

    return {
        "promedio_final_curso": col_xf["average"],
        "unidad_0_objetivos": str(annual_entry.get("unidad_0_objetivos") or ""),
        "include_diagnostico": include_diag,
        "include_unidad_0": include_u0,
        "sem1_imported": sem1_meta,
        "columns": cols,
    }


def _build_course_monitoreo(src, notes_map, general_min=6.3, pie_min=6.0, require_complete=True, overrides=None, annual_map=None):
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

    annual_entry = (annual_map or {}).get(src["key"], {})
    annual = _build_course_annual_monitoreo(
        src,
        active,
        evaluations,
        syn_col,
        course_notes,
        annual_entry,
        general_min=general_min,
        pie_min=pie_min,
        require_complete=require_complete,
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
        "annual": annual,
    }


def get_all_monitoreos(data_dir, general_min=6.3, pie_min=6.0, require_complete=True):
    payload = engine.load_dataset(data_dir)
    profile = engine.get_profile_config(data_dir)
    notes_map = load_pedagogical_notes(data_dir)
    annual_map = load_annual_data(data_dir)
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
        courses_out.append(_build_course_monitoreo(src, notes_map, general_min=general_min, pie_min=pie_min, require_complete=require_complete, overrides=overrides, annual_map=annual_map))

    for csrc in load_custom_sources(data_dir):
        csrc_copy = dict(csrc)
        csrc_copy["is_custom"] = True
        courses_out.append(_build_course_monitoreo(csrc_copy, notes_map, general_min=general_min, pie_min=pie_min, require_complete=require_complete, overrides=overrides, annual_map=annual_map))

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


def _cell(text="", width=3000, bold=False, shade=False, center=False, size=16, grid_span=None, fill=None):
    fill_hex = fill or ("D9D9D9" if shade else None)
    sh = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill_hex}"/>' if fill_hex else ""
    span = f'<w:gridSpan w:val="{grid_span}"/>' if grid_span else ""
    return f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{span}{sh}<w:vAlign w:val="center"/></w:tcPr>{_para(text, bold=bold, center=center, size=size)}</w:tc>'


def _row(vals, widths, bold=False, shade=False, size=16, fill=None, first_col_fill=None):
    out = []
    for i, v in enumerate(vals):
        cell_fill = first_col_fill if (i == 0 and first_col_fill) else fill
        is_sh = shade or bool(cell_fill)
        out.append(_cell(v, widths[i] if i < len(widths) else 2400, bold=bold, shade=is_sh, center=(i > 0 or is_sh), size=size, fill=cell_fill))
    return "<w:tr>" + "".join(out) + "</w:tr>"


def _table(rows, grid_widths, borderless=False):
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in grid_widths)
    tbl_grid = f"<w:tblGrid>{grid}</w:tblGrid>"
    if borderless:
        borders = '<w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblLayout w:type="fixed"/><w:tblBorders><w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/><w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/><w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/><w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/><w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/><w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/></w:tblBorders></w:tblPr>'
    else:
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


def _write_docx_from_template(template_path: Path, out_docx: Path, body_builder) -> None:
    shutil.copyfile(template_path, out_docx)
    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(out_docx, "r") as z:
            z.extractall(td)
        doc_xml_p = Path(td) / "word" / "document.xml"
        xml = doc_xml_p.read_text(encoding="utf-8")
        body_xml = body_builder(xml) if callable(body_builder) else body_builder
        doc_xml_p.write_text(re.sub(r"<w:body>[\s\S]*</w:body>", "<w:body>" + body_xml + "</w:body>", xml), encoding="utf-8")
        tmp = out_docx.with_suffix(".tmp.docx")
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for f in Path(td).rglob("*"):
                if f.is_file():
                    z.write(f, f.relative_to(td).as_posix())
        tmp.replace(out_docx)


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

    _write_docx_from_template(template_path, out_docx, body_xml)
    pdf_path = engine.convert_to_pdf(str(out_docx), out_dir, os.path.join(data_dir, "lo_profile"))
    return [str(out_docx)] + ([pdf_path] if pdf_path else [])


def generate_monitoreo_anual_docx(course_mon, out_dir, data_dir):
    template_path = resolve_annual_template(data_dir)
    if not template_path.is_file():
        raise FileNotFoundError(f"No se encontró plantilla de monitoreo anual: {template_path}")

    os.makedirs(out_dir, exist_ok=True)
    safe_curso = re.sub(r'[<>:"/\\|?*]', "", course_mon["curso"]).strip()
    safe_asig = re.sub(r'[<>:"/\\|?*]', "", course_mon["asignatura"]).strip()
    out_docx = Path(out_dir) / f"Monitoreo Anual {safe_curso} - {safe_asig}.docx"

    annual = course_mon.get("annual") or {}
    cols = annual.get("columns") or []
    total = course_mon.get("active_students", 0)
    year_m = re.search(r"20\d{2}", str(course_mon.get("periodo", ""))) or re.search(r"20\d{2}", str(course_mon.get("fecha", "")))
    yr = year_m.group(0) if year_m else datetime.now().strftime("%Y")
    next_yr = str(int(yr) + 1)

    def _col_hdr(col):
        k = col.get("key")
        mf = col.get("manual_fields") or {}
        avg_s = _fmt_g(col.get("average")) or (mf.get("promedio") or "").strip()
        if col.get("mode") == "manual":
            mat_s = (mf.get("matricula") or "").strip() or (f"{col['graded_count']}/{total}" if col.get("active_students") else "")
            if k == "sintesis_1_sem":
                ex_s = (mf.get("eximidos") or "").strip()
                ri_s = (mf.get("rinden") or "").strip()
                txt = f"PRUEBA SÍNTESIS\nPRIMER SEMESTRE\nEximidos: {ex_s} - Rinden: {ri_s}\nMATRÍCULA: {mat_s}"
            else:
                txt = f"{col['name']}\nMATRÍCULA: {mat_s}"
            if avg_s:
                txt += f"\nPROMEDIO: {avg_s}"
            return txt

        if k == "sintesis_1_sem":
            exp = col.get("expected_count", col.get("active_students", 0))
            ex_c = col.get("exempted_count", 0)
            return f"PRUEBA SÍNTESIS\nPRIMER SEMESTRE\nEximidos: {ex_c} - Rinden: {exp}\nMATRÍCULA: {col['graded_count']}/{exp}\nPROMEDIO: {avg_s}"
        if k == "sintesis_2_sem":
            exp = col.get("expected_count", total)
            ex_c = col.get("exempted_count", 0)
            return f"PRUEBA SÍNTESIS\nSEGUNDO SEMESTRE\nEximidos: {ex_c} - Rinden: {exp}\nMATRÍCULA: {col['graded_count']}/{exp}\nPROMEDIO: {avg_s}"
        return f"{col['name']}\nMATRÍCULA: {col['graded_count']}/{total}\nPROMEDIO: {avg_s}"

    def _band_list_txt(col, band):
        if col.get("mode") == "manual":
            mf = col.get("manual_fields") or {}
            raw_names = (mf.get(f"{band}_nombres") or "").strip()
            cnt = col["counts"].get(band, 0)
            if band == "sin_nota":
                return f"N° {cnt}\n{raw_names}".strip()
            return f"CANTIDAD: {cnt}\nNOMBRES Y NOTAS:\n{raw_names}".rstrip()
        items = col["students_by_band"].get(band, [])
        cnt = col["counts"].get(band, 0)
        names = _names_txt(items)
        if band == "sin_nota":
            txt = f"N° {cnt}\n{names}".strip()
            if col.get("is_synthesis") and col.get("exempted_count", 0) > 0:
                txt += f"\n(Eximidos no rinden: {col['exempted_count']})"
            return txt
        return f"CANTIDAD: {cnt}\nNOMBRES Y NOTAS:\n{names}".rstrip()

    if len(cols) == 6:
        widths = [1413, 2551, 2268, 2127, 2551, 2693, 1985]
    else:
        col_w = int((15588 - 1413) / max(len(cols), 1))
        widths = [1413] + [col_w] * len(cols)
    rows = [
        _row(["NIVELES DE LOGRO"] + [_col_hdr(c) for c in cols], widths, bold=True, shade=True, size=16, fill="D9E2F3"),
        _row(["NIVEL ADECUADO\n76% a 100%\n5.3 a 7.0"] + [f"CANTIDAD:\n{c['counts']['adecuado']}" for c in cols], widths, bold=True, size=16, first_col_fill="BFBFBF"),
        _row(["NIVEL ELEMENTAL\n60% a 75%\n4.2 a 5.2"] + [_band_list_txt(c, "elemental") for c in cols], widths, bold=False, size=14, first_col_fill="BFBFBF"),
        _row(["NIVEL INSUFICIENTE\n0% a 59%\n1.0 a 4.1"] + [_band_list_txt(c, "insuficiente") for c in cols], widths, bold=False, size=14, first_col_fill="BFBFBF"),
        _row(["FALTÓ RENDIR"] + [_band_list_txt(c, "sin_nota") for c in cols], widths, shade=True, size=14, fill="D9D9D9", first_col_fill="BFBFBF"),
        _row(["OBJETIVOS MENOS LOGRADOS (75% HACIA ABAJO)"] + [f"OA/ INDICADOR:\n{c['oa_indicador'].strip()}" if c.get("oa_indicador", "").strip() else "OA/ INDICADOR:" for c in cols], widths, bold=False, size=14, first_col_fill="BFBFBF"),
        _row(["PLAN REMEDIAL (Recuperación de aprendizajes)"] + [f"ACCIONES/¿Cuándo?\n{c['plan_remedial'].strip()}" if c.get("plan_remedial", "").strip() else "ACCIONES/¿Cuándo?" for c in cols], widths, bold=False, size=14, first_col_fill="BFBFBF"),
    ]

    hdr_widths = [5196, 5196, 5196]
    prom_final = _fmt_g(annual.get("promedio_final_curso"))
    hdr_rows = [
        "<w:tr>"
        + _cell(f"CURSO: {course_mon.get('curso', '')}", hdr_widths[0], True, False, False, 18)
        + _cell(f"PROFESOR(A): {course_mon.get('profesor', '')}", hdr_widths[1] + hdr_widths[2], True, False, False, 18, grid_span=2)
        + "</w:tr>",
        "<w:tr>"
        + _cell(f"FECHA: {course_mon.get('fecha', '')}", hdr_widths[0], True, False, False, 18)
        + _cell(f"ASIGNATURA: {course_mon.get('asignatura', '')}", hdr_widths[1], True, False, False, 18)
        + _cell(f"PROMEDIO FINAL CURSO: {prom_final}", hdr_widths[2], True, False, False, 18)
        + "</w:tr>",
    ]
    hdr_table = _table(hdr_rows, hdr_widths, borderless=True)

    include_u0 = bool(annual.get("include_unidad_0", True))
    u0_txt = (annual.get("unidad_0_objetivos") or "").strip()
    u0_widths = [2268, 13320]
    u0_table = (
        _table(
            [
                "<w:tr>"
                + _cell(f"¿QUÉ OBJETIVOS NECESITO REFORZAR EN UNIDAD 0 ({next_yr})?", u0_widths[0], True, True, False, 16, fill="BFBFBF")
                + _cell(u0_txt, u0_widths[1], False, False, False, 16)
                + "</w:tr>"
            ],
            u0_widths,
        )
        if include_u0
        else ""
    )

    sect_pr = '<w:sectPr><w:pgSz w:w="18722" w:h="12242" w:orient="landscape"/><w:pgMar w:top="567" w:right="1134" w:bottom="425" w:left="1134" w:header="709" w:footer="709" w:gutter="0"/></w:sectPr>'

    def _build_body(orig_xml: str) -> str:
        drawing_m = re.search(r"<w:drawing>[\s\S]*?</w:drawing>", orig_xml)
        drawing_run = f"<w:r>{drawing_m.group(0)}</w:r>" if drawing_m else ""
        title_p = (
            '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
            + drawing_run
            + f'<w:r><w:rPr><w:b/><w:i/><w:u w:val="double"/><w:sz w:val="26"/><w:szCs w:val="28"/></w:rPr><w:t>MONITOREO ANUAL {escape(yr)}.</w:t></w:r></w:p>'
        )
        spacer = "<w:p/>"
        u0_block = (spacer + u0_table) if u0_table else ""
        return title_p + hdr_table + spacer + _table(rows, widths) + u0_block + sect_pr

    _write_docx_from_template(template_path, out_docx, _build_body)
    pdf_path = engine.convert_to_pdf(str(out_docx), out_dir, os.path.join(data_dir, "lo_profile"))
    return [str(out_docx)] + ([pdf_path] if pdf_path else [])
