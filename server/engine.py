"""Deterministic engine for Centro Lirmi synthesis & grade reports."""

import glob
import json
import os
import re
import subprocess
import unicodedata
from datetime import datetime
from pathlib import Path

import docx
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

import app_paths
import desktop_settings

LOCAL_ROOT = str(app_paths.get_app_root())
DEFAULT_OUT_DIR = app_paths.default_folder_map()["sintesis"]
DEFAULT_PIE_DIR = app_paths.default_folder_map()["pie"]
TEACHER_LINE = "Profesor(a): Docente"


def get_profile_config(data_dir):
    if not data_dir:
        return {}
    cfg_path = os.path.join(data_dir, "profile_config.json")
    if not os.path.exists(cfg_path):
        return {}
    try:
        with open(cfg_path, encoding="utf-8-sig") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_profile_config(data_dir, **updates):
    if not data_dir:
        return {}
    os.makedirs(data_dir, exist_ok=True)
    cur = get_profile_config(data_dir)
    for k, v in updates.items():
        if v is not None:
            cur[k] = v
    cfg_path = os.path.join(data_dir, "profile_config.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, indent=2)
    return cur

TOTAL_W = 10800
CLEAN_TOTAL_W = 11100

NAVY = "1B365D"
SLATE_HEADER = "334E68"
CARD_BG = "F4F7FA"
ROW_ALT = "F8FAFC"
BORDER_LIGHT = "CBD5E1"
PIE_BADGE_BG = "EEF2FF"
ORANGE_HEADER = "9A3412"
ORANGE_BG = "FFF7ED"
RED_HEADER = "991B1B"
RED_BG = "FEF2F2"
EXIM_ROW_BG = "DCFCE7"
EXIM_BADGE_BG = "BBF7D0"
NOEXIM_BADGE_BG = "FEE2E2"

RGB_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
RGB_MUTED_LIGHT = RGBColor(0xCB, 0xD5, 0xE1)
RGB_SUB_LIGHT = RGBColor(0xE2, 0xE8, 0xF0)
RGB_DARK = RGBColor(0x0F, 0x17, 0x2A)
RGB_MUTED = RGBColor(0x64, 0x74, 0x8B)
RGB_NAVY = RGBColor(0x1B, 0x36, 0x5D)
RGB_PIE = RGBColor(0x37, 0x30, 0xA3)
RGB_ORANGE = RGBColor(0x9A, 0x34, 0x12)
RGB_RED = RGBColor(0x99, 0x1B, 0x1B)
RGB_GREEN = RGBColor(0x16, 0x65, 0x34)


def fmt_grade(val):
    if val is None:
        return "—"
    return f"{val:.1f}".replace(".", ",")


def fmt_pct(val):
    return f"{val:.1f}%".replace(".", ",")


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^A-Za-z0-9\s]", " ", s).upper()
    return re.sub(r"\s+", " ", s).strip()


def parse_grade(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return round(float(v), 1)
    s = str(v).strip().replace(",", ".")
    if not s or s in ("-", "—", "S/N"):
        return None
    try:
        return round(float(s), 1)
    except ValueError:
        return None


def load_dataset(data_dir):
    path = os.path.join(data_dir, "latest_dataset.json")
    if not os.path.exists(path):
        return {"updated_at": None, "courses": []}
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, list):
        return {"updated_at": datetime.now().strftime("%d-%m-%Y"), "courses": raw}
    return raw


def save_dataset(data_dir, payload):
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, "latest_dataset.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return path


def _norm_subject_token(subject: str | None) -> str:
    raw = norm_name(subject or "")
    return raw if raw else "GENERAL"


def make_synthesis_course_key(course_name: str, subject: str | None = None, course_key: str | None = None) -> str:
    if course_key and str(course_key).startswith("custom::"):
        return str(course_key)
    cname = course_name or ""
    if not cname and course_key and "::" in str(course_key):
        cname = str(course_key).split("::", 1)[1]
    return f"{_norm_subject_token(subject)}::{norm_name(cname)}"


def resolve_synthesis_override(overrides, course_name: str, subject: str | None = None, course_key: str | None = None):
    """Return (found: bool, value: str | None). Distinguishes missing (auto) vs '' (none) vs column."""
    if not overrides:
        return (False, None)
    canon = make_synthesis_course_key(course_name, subject=subject, course_key=course_key)
    if canon in overrides:
        return (True, overrides[canon])
    if course_key and course_key in overrides:
        return (True, overrides[course_key])
    # Unambiguous legacy fallback (only for legacy sync:: / ingles:: / bare course name)
    subj_norm = norm_name(subject or "")
    legacy_cands = []
    if course_name:
        legacy_cands.append(f"sync::{course_name}")
        if not subj_norm or subj_norm == "INGLES" or "INGLES" in subj_norm:
            legacy_cands.append(f"ingles::{course_name}")
        legacy_cands.append(course_name)
    for k in legacy_cands:
        if k in overrides:
            return (True, overrides[k])
    return (False, None)


def load_synthesis_overrides(data_dir):
    if not data_dir:
        return {}
    path = os.path.join(data_dir, "synthesis_overrides.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_synthesis_override(data_dir, course_key_or_name, eval_name, course_name: str | None = None, subject: str | None = None):
    os.makedirs(data_dir, exist_ok=True)
    overrides = load_synthesis_overrides(data_dir)
    raw_key = str(course_key_or_name or "")
    cname = course_name or (raw_key.split("::", 1)[1] if raw_key.startswith(("sync::", "ingles::")) else raw_key)
    canon = make_synthesis_course_key(cname, subject=subject, course_key=raw_key)

    # Clean up unambiguous legacy keys for the same course so modules never disagree
    stale_keys = {raw_key}
    if not raw_key.startswith("custom::") and cname:
        stale_keys.update({f"sync::{cname}", cname})
        subj_norm = norm_name(subject or "")
        if not subj_norm or subj_norm == "INGLES" or "INGLES" in subj_norm:
            stale_keys.add(f"ingles::{cname}")
    for sk in stale_keys:
        if sk != canon:
            overrides.pop(sk, None)

    # None -> clear override back to auto-detection; "" -> explicitly disable synthesis col; "Calif X" -> force that column
    if eval_name is None:
        overrides.pop(canon, None)
    else:
        overrides[canon] = str(eval_name)
    path = os.path.join(data_dir, "synthesis_overrides.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(overrides, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return overrides


def _pre_avg(grades, prev_cols, fallback_x2=None):
    vals = [grades[h] for h in prev_cols if grades.get(h) is not None]
    if not vals:
        return fallback_x2
    return round(sum(vals) / len(vals) + 1e-9, 1)


def is_pre_synthesis_exempt(student, prev_cols, general_min=6.3, pie_min=6.0, require_complete=True):
    grades = student.get("grades", {})
    miss_pre = [h for h in prev_cols if grades.get(h) is None]
    if require_complete and miss_pre:
        return False
    # If synthesis grade is empty in Lirmi, Lirmi's x2 matches the exact pre-synthesis average
    pre_avg = student.get("x2") if student.get("x2") is not None else _pre_avg(grades, prev_cols)
    if pre_avg is None:
        return False
    is_pie = bool(student.get("pie_pdf"))
    thresh = pie_min if is_pie else general_min
    return pre_avg >= thresh


def resolve_synthesis_col(c_data, general_min=6.3, pie_min=6.0, overrides=None, subject=None):
    """Detect or resolve which Calif column represents the end-of-semester Synthesis exam."""
    headers = list(c_data.get("calif_headers") or [])
    if not headers:
        return None
    cname = c_data.get("course", {}).get("name") or c_data.get("curso") or ""
    ckey = c_data.get("key")
    subj = subject if subject is not None else c_data.get("asignatura")
    overrides = overrides or {}
    found, val = resolve_synthesis_override(overrides, cname, subject=subj, course_key=ckey)
    if found:
        if not val:
            return None
        return val if val in headers else None

    if len(headers) < 4:
        return None
    last_col = headers[-1]
    prev_cols = headers[:-1]
    act = [s for s in c_data.get("students", []) if not s.get("retirado")]
    graded_last = sum(1 for s in act if s.get("grades", {}).get(last_col) is not None)
    empty_last = [s for s in act if s.get("grades", {}).get(last_col) is None]
    if graded_last < 1 or len(empty_last) < 2:
        return None
    exempt_empty = sum(
        1 for s in empty_last if is_pre_synthesis_exempt(s, prev_cols, general_min=general_min, pie_min=pie_min, require_complete=True)
    )
    if exempt_empty >= 2 and (exempt_empty / len(empty_last)) >= 0.55:
        return last_col
    return None


def _find_xls_col(headers, variants):
    norm_headers = [norm_name(h) for h in headers]
    norm_variants = [norm_name(v) for v in variants]
    for i, nh in enumerate(norm_headers):
        if nh in norm_variants:
            return i
    return None


def parse_xls_folder(xls_folder, data_dir=None, pie_pdf_path=None, lirmi_roster_by_file=None):
    """Parse and validate all Lirmi .xls exports in xls_folder without modifying saved data."""
    import xlrd
    import pypdf

    existing = load_dataset(data_dir) if data_dir else {"courses": []}
    prev_by_course = {c["course"]["name"]: c for c in existing.get("courses", [])}

    # Optional PIE PDF matching from configured PIE folder
    pie_names_by_course = {}
    configured_pie_dir = desktop_settings.paths(data_dir).get("pie") if data_dir else DEFAULT_PIE_DIR
    if pie_pdf_path is None and configured_pie_dir and os.path.isdir(configured_pie_dir):
        matches = sorted(glob.glob(os.path.join(configured_pie_dir, "*.pdf")))
        if matches:
            pie_pdf_path = matches[0]
    if pie_pdf_path and os.path.isfile(pie_pdf_path):
        reader = pypdf.PdfReader(pie_pdf_path)
        for idx in range(1, min(11, len(reader.pages))):
            txt = reader.pages[idx].extract_text() or ""
            in_ret = False
            names = []
            for line in txt.splitlines():
                l = line.strip()
                if "Estudiantes retirados" in l or "Retirados / Trasladados" in l or re.match(r"^Retirados\b", l):
                    in_ret = True
                    continue
                m = re.match(r"^(\d{1,2})\s+(.+?)\s+(Transitorio|Permanente)\b", l)
                if m and not in_ret:
                    names.append(norm_name(m.group(2)))
            pie_names_by_course[idx] = names

    xls_files = sorted(glob.glob(os.path.join(xls_folder, "*.xls")))
    if not xls_files:
        raise FileNotFoundError(f"No se encontraron archivos .xls en: {xls_folder}")

    COURSE_ORDER = [
        ("Primer Nivel Transición A", "NT1", 0),
        ("Segundo Nivel Transición A", "NT2", 0),
        ("1° Básico A", "1° Básico", 0),
        ("2° Básico A", "2° Básico", 0),
        ("3° Básico A", "3° Básico", 0),
        ("4° Básico A", "4° Básico", 0),
        ("5° Básico A", "5° Básico", 0),
        ("6° Básico A", "6° Básico", 0),
        ("7° Básico A", "7° Básico", 0),
        ("8° Básico A", "8° Básico", 0),
    ]
    order_map = {norm_name(n): (i + 1, n, sh, gid) for i, (n, sh, gid) in enumerate(COURSE_ORDER)}
    next_extra_idx = len(COURSE_ORDER)

    parsed_courses = []
    rejected_files = []
    date_seen = None
    subject_seen = None
    periodo_seen = None
    teacher_seen = None
    for xp in xls_files:
        fname = os.path.basename(xp)
        wb = xlrd.open_workbook(xp, ignore_workbook_corruption=True)
        sh = wb.sheet_by_index(0)
        if sh.nrows <= 8:
            rejected_files.append(f"{fname} (formato incompleto: pocas filas)")
            continue
        xls_meta = {}
        for mr in range(min(10, sh.nrows)):
            mk = str(sh.cell_value(mr, 0) or "").strip().rstrip(":").lower()
            mv = str(sh.cell_value(mr, 1) or "").strip() if sh.ncols > 1 else ""
            if mk and mv:
                xls_meta[mk] = mv
        raw_cname = xls_meta.get("curso") or str(sh.cell_value(2, 1)).strip()
        raw_date = xls_meta.get("fecha") or str(sh.cell_value(5, 1)).strip()
        if raw_date:
            date_seen = raw_date
        if not subject_seen and xls_meta.get("asignatura"):
            subject_seen = xls_meta["asignatura"]
        if not periodo_seen and xls_meta.get("periodo"):
            periodo_seen = xls_meta["periodo"]
        if not teacher_seen and xls_meta.get("profesor"):
            teacher_seen = xls_meta["profesor"]
        norm_c = norm_name(raw_cname.replace("º", "°"))
        meta_c = order_map.get(norm_c)
        if not meta_c:
            next_extra_idx += 1
            clean_c = raw_cname.replace("º", "°").strip() or os.path.splitext(fname)[0]
            meta_c = (next_extra_idx, clean_c, clean_c, 0)
        idx, std_name, short_name, gid = meta_c
        headers = [str(sh.cell_value(7, col)).strip() for col in range(sh.ncols)]
        calif_cols = [(col, h) for col, h in enumerate(headers) if h.lower().startswith("calif")]
        col_x1 = _find_xls_col(headers, ["x̄1", "x1", "x 1", "prom 1", "promedio 1"])
        col_x2 = _find_xls_col(headers, ["x̄2", "x2", "x 2", "prom 2", "promedio 2"])
        col_xf = _find_xls_col(headers, ["x̄F", "xf", "x f", "prom final", "promedio final"])
        missing_req = []
        if col_x1 is None:
            missing_req.append("x̄1")
        if col_x2 is None:
            missing_req.append("x̄2")
        if col_xf is None:
            missing_req.append("x̄F")
        if missing_req:
            rejected_files.append(f"{fname} (faltan columnas: {', '.join(missing_req)})")
            continue

        prev_c = prev_by_course.get(std_name, {})
        prev_ret_names = {norm_name(s["nombre"]) for s in prev_c.get("students", []) if s.get("retirado")}
        prev_pie_names = {norm_name(s["nombre"]) for s in prev_c.get("students", []) if s.get("pie_pdf")}
        pdf_pie = pie_names_by_course.get(idx, [])

        lirmi_roster = (lirmi_roster_by_file or {}).get(fname) or []
        lirmi_by_name = {}
        lirmi_by_nl = {}
        for item in lirmi_roster:
            if item.get("norm_name"):
                lirmi_by_name[item["norm_name"]] = item
            if item.get("alt_name"):
                lirmi_by_name[item["alt_name"]] = item
            if item.get("n_lista") is not None:
                lirmi_by_nl[int(item["n_lista"])] = item

        students = []
        for r in range(8, sh.nrows):
            raw_n = sh.cell_value(r, 0)
            if raw_n == "" or raw_n is None:
                continue
            try:
                n_lista = int(float(raw_n))
            except (ValueError, TypeError):
                continue
            nombre = str(sh.cell_value(r, 1)).strip()
            if not nombre:
                continue
            sn = norm_name(nombre)
            x1 = parse_grade(sh.cell_value(r, col_x1))
            x2 = parse_grade(sh.cell_value(r, col_x2))
            xf = parse_grade(sh.cell_value(r, col_xf))
            grades = {}
            missing = []
            for col_i, h in calif_cols:
                g = parse_grade(sh.cell_value(r, col_i))
                grades[h] = g
                if g is None:
                    missing.append(h)

            lirmi_match = lirmi_by_name.get(sn)
            if lirmi_match is None and n_lista in lirmi_by_nl:
                cand = lirmi_by_nl[n_lista]
                sn_tokens = set(sn.split())
                cand_tokens = set((cand.get("norm_name") or "").split())
                if sn_tokens & cand_tokens:
                    lirmi_match = cand

            pdf_pie_match = any(pn == sn or pn in sn or sn in pn for pn in pdf_pie) if pdf_pie else False
            if lirmi_match is not None:
                is_pie = bool(lirmi_match.get("es_pie")) or pdf_pie_match
                is_ret = bool(lirmi_match.get("retirado"))
            else:
                is_pie = pdf_pie_match if pdf_pie else (sn in prev_pie_names)
                is_ret = sn in prev_ret_names

            st_row = {
                "n_lista": n_lista,
                "nombre": nombre,
                "x1": x1,
                "grades": grades,
                "missing": missing,
                "x2": x2,
                "xf": xf,
                "retirado": is_ret,
                "pie_dom": is_pie,
                "pie_pdf": is_pie,
            }
            if lirmi_match is not None:
                st_row["pie_lirmi"] = bool(lirmi_match.get("es_pie"))
                if lirmi_match.get("fecha_retiro"):
                    st_row["fecha_retiro"] = lirmi_match["fecha_retiro"]
            students.append(st_row)

        parsed_courses.append({
            "course": {"idx": idx, "grupo_id": gid, "name": std_name, "short": short_name, "xls": fname},
            "calif_headers": [h for _, h in calif_cols],
            "students": students,
        })

    if rejected_files:
        raise ValueError("Planilla(s) rechazada(s); se conservaron los datos vigentes: " + "; ".join(rejected_files))
    if not parsed_courses:
        raise ValueError("No se encontraron cursos válidos en las planillas .xls; se conservaron los datos vigentes.")

    parsed_courses.sort(key=lambda c: c["course"]["idx"])
    updated_at = (date_seen or datetime.now().strftime("%d-%m-%Y")).replace("/", "-")
    payload = {"updated_at": updated_at, "courses": parsed_courses}
    if subject_seen:
        payload["subject"] = subject_seen
    if periodo_seen:
        payload["periodo"] = periodo_seen
    if teacher_seen:
        payload["teacher_name"] = teacher_seen
    return payload


def reprocess_xls_folder(xls_folder, data_dir, pie_pdf_path=None, lirmi_roster_by_file=None):
    """Validate and re-read Lirmi .xls exports in xls_folder before atomically saving dataset."""
    payload = parse_xls_folder(xls_folder, data_dir=data_dir, pie_pdf_path=pie_pdf_path, lirmi_roster_by_file=lirmi_roster_by_file)
    save_dataset(data_dir, payload)
    return payload


def evaluate_dataset(payload, general_min=6.3, pie_min=6.0, red_max=4.0, require_complete=True, data_dir=None):
    """Apply exemption, pending, and red-average rules dynamically."""
    courses_raw = payload.get("courses", [])
    updated_at = payload.get("updated_at") or datetime.now().strftime("%d-%m-%Y")
    overrides = load_synthesis_overrides(data_dir) if data_dir else {}

    course_views = []
    calif_missing = {}
    pie_totals = {"act": 0, "ex": 0, "pend": 0, "rojo": 0}
    gen_totals = {"act": 0, "ex": 0, "pend": 0, "rojo": 0}
    xf_bands_tot = {"6,0–7,0": 0, "5,0–5,9": 0, "4,0–4,9": 0, "1,0–3,9": 0}

    for c_data in courses_raw:
        c = c_data["course"]
        act = sorted([s for s in c_data["students"] if not s.get("retirado")], key=lambda x: x["n_lista"])
        ret_cnt = sum(1 for s in c_data["students"] if s.get("retirado"))
        n = len(act)
        headers = list(c_data.get("calif_headers") or [])
        syn_col = resolve_synthesis_col(
            c_data,
            general_min=general_min,
            pie_min=pie_min,
            overrides=overrides,
            subject=payload.get("subject"),
        )
        prev_cols = [h for h in headers if h != syn_col] if syn_col else headers

        enriched = []
        ex_gen = ex_pie_high = ex_pie_low = 0
        pend_exim = pend_all = rojo_xf = rojo_and_pend = 0
        bands = {"6,0–7,0": 0, "5,0–5,9": 0, "4,0–4,9": 0, "1,0–3,9": 0}
        missing_grades_course = 0

        for s in act:
            is_pie = bool(s.get("pie_pdf"))
            x2 = s.get("x2")
            xf = s.get("xf")
            grades = s.get("grades", {})
            miss_raw = [h for h in headers if grades.get(h) is None] if headers else list(s.get("missing") or [])
            miss_pre = [m for m in miss_raw if m != syn_col] if syn_col else miss_raw

            # If a synthesis column is present and empty for this student, evaluate exemption on prior grades
            sat_syn = bool(syn_col and grades.get(syn_col) is not None)
            eval_avg = _pre_avg(grades, prev_cols, fallback_x2=x2) if (syn_col and sat_syn) else x2
            meets_gen = eval_avg is not None and eval_avg >= general_min
            meets_pie = is_pie and eval_avg is not None and (pie_min <= eval_avg < general_min)
            meets_thresh = (meets_gen or meets_pie) and not sat_syn

            relevant_miss = miss_pre if syn_col else miss_raw
            blocked = bool(relevant_miss) and require_complete and meets_thresh
            is_exim = meets_thresh and (not require_complete or len(relevant_miss) == 0)

            # Exempted students do NOT owe the Synthesis exam (empty syn_col is intentional in Lirmi)
            miss = list(miss_pre) if (is_exim and syn_col) else list(miss_raw)
            is_red = xf is not None and xf < red_max

            if is_exim:
                if meets_gen and is_pie:
                    crit = f"Promedio ≥ {fmt_grade(general_min)} (PIE)"
                    ex_pie_high += 1
                elif meets_gen:
                    crit = f"Promedio ≥ {fmt_grade(general_min)}"
                    ex_gen += 1
                else:
                    crit = f"PIE (≥ {fmt_grade(pie_min)})"
                    ex_pie_low += 1
            elif blocked:
                crit = "Retenido (Nota Pend.)"
                pend_exim += 1
            else:
                crit = "Rinde Síntesis"

            if miss:
                pend_all += 1
                missing_grades_course += len(miss)
                for m in miss:
                    calif_missing[m] = calif_missing.get(m, 0) + 1
            if is_red:
                rojo_xf += 1
                if miss:
                    rojo_and_pend += 1

            bucket = pie_totals if is_pie else gen_totals
            bucket["act"] += 1
            if is_exim:
                bucket["ex"] += 1
            if miss:
                bucket["pend"] += 1
            if is_red:
                bucket["rojo"] += 1

            if xf is not None:
                if xf >= 6.0:
                    bands["6,0–7,0"] += 1
                    xf_bands_tot["6,0–7,0"] += 1
                elif xf >= 5.0:
                    bands["5,0–5,9"] += 1
                    xf_bands_tot["5,0–5,9"] += 1
                elif xf >= red_max:
                    bands["4,0–4,9"] += 1
                    xf_bands_tot["4,0–4,9"] += 1
                else:
                    bands["1,0–3,9"] += 1
                    xf_bands_tot["1,0–3,9"] += 1

            enriched.append({
                "n_lista": s["n_lista"],
                "nombre": s["nombre"],
                "pie": is_pie,
                "x1": s.get("x1"),
                "grades": s.get("grades", {}),
                "missing": miss,
                "x2": x2,
                "xf": xf,
                "eximido": is_exim,
                "blocked": blocked,
                "rojo": is_red,
                "criterio": crit,
            })

        ex_tot = ex_gen + ex_pie_high + ex_pie_low
        rinden = n - ex_tot
        x1_vals = [s["x1"] for s in act if s.get("x1") is not None]
        x2_vals = [s["x2"] for s in act if s.get("x2") is not None]
        xf_vals = [s["xf"] for s in act if s.get("xf") is not None]

        course_views.append({
            "idx": c["idx"],
            "name": c["name"],
            "short": c["short"],
            "calif_headers": c_data.get("calif_headers", []),
            "synthesis_col": syn_col,
            "act": n,
            "ret": ret_cnt,
            "ex_tot": ex_tot,
            "ex_gen": ex_gen,
            "ex_pie_high": ex_pie_high,
            "ex_pie_low": ex_pie_low,
            "ex_pie_tot": ex_pie_high + ex_pie_low,
            "rinden": rinden,
            "pend_exim": pend_exim,
            "pend_all": pend_all,
            "missing_grades": missing_grades_course,
            "rojo_xf": rojo_xf,
            "rojo_and_pend": rojo_and_pend,
            "rinden_ok": n - ex_tot - pend_exim - rojo_xf,
            "avg_x1": round(sum(x1_vals) / len(x1_vals), 2) if x1_vals else 0.0,
            "avg_x2": round(sum(x2_vals) / len(x2_vals), 2) if x2_vals else 0.0,
            "avg_xf": round(sum(xf_vals) / len(xf_vals), 2) if xf_vals else 0.0,
            "bands": bands,
            "students": enriched,
        })

    tot_act = sum(c["act"] for c in course_views)
    tot_ret = sum(c["ret"] for c in course_views)
    tot_ex = sum(c["ex_tot"] for c in course_views)
    tot_rinden = tot_act - tot_ex
    tot_pend = sum(c["pend_all"] for c in course_views)
    tot_miss_g = sum(c["missing_grades"] for c in course_views)
    tot_pend_exim = sum(c["pend_exim"] for c in course_views)
    tot_rojo = sum(c["rojo_xf"] for c in course_views)

    profile = get_profile_config(data_dir) if data_dir else {}
    return {
        "updated_at": updated_at,
        "school_name": profile.get("school_name") or payload.get("school_name") or "Establecimiento",
        "teacher_name": profile.get("teacher_name") or payload.get("teacher_name") or "Docente",
        "subject": payload.get("subject") or profile.get("subject") or "Asignatura",
        "periodo": payload.get("periodo") or profile.get("periodo") or f"Periodo {datetime.now().strftime('%Y')}",
        "params": {
            "general_min": general_min,
            "pie_min": pie_min,
            "red_max": red_max,
            "require_complete": require_complete,
        },
        "totals": {
            "courses": len(course_views),
            "act": tot_act,
            "ret": tot_ret,
            "ex": tot_ex,
            "ex_pct": round(tot_ex / tot_act * 100, 1) if tot_act else 0.0,
            "rinden": tot_rinden,
            "rinden_pct": round(tot_rinden / tot_act * 100, 1) if tot_act else 0.0,
            "pend_students": tot_pend,
            "missing_grades": tot_miss_g,
            "pend_exim": tot_pend_exim,
            "rojo": tot_rojo,
            "rojo_pct": round(tot_rojo / tot_act * 100, 1) if tot_act else 0.0,
        },
        "pie": pie_totals,
        "gen": gen_totals,
        "calif_missing": calif_missing,
        "xf_bands": xf_bands_tot,
        "courses": course_views,
    }


# ------------------------------------------------------------------------------
# OOXML & DOCX BUILDER HELPERS
# ------------------------------------------------------------------------------
def _init_doc(footer_text, total_w=TOTAL_W, margins=(1.07, 1.22, 1.27, 1.27), footer_dist=0.6):
    doc = docx.Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.59)
    sec.page_height = Cm(27.94)
    sec.top_margin = Cm(margins[0])
    sec.bottom_margin = Cm(margins[1])
    sec.left_margin = Cm(margins[2])
    sec.right_margin = Cm(margins[3])
    sec.footer_distance = Cm(footer_dist)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(9.5)
    normal.font.color.rgb = RGB_DARK

    ftr = sec.footer
    p = ftr.paragraphs[0]
    pPr = p._p.get_or_add_pPr()
    pPr.append(parse_xml(f'<w:tabs {nsdecls("w")}><w:tab w:val="right" w:pos="{total_w}"/></w:tabs>'))
    pPr.append(parse_xml(f'<w:spacing {nsdecls("w")} w:before="0" w:after="0"/>'))

    def add_run(text=None, fld=None):
        r = p.add_run()
        r.font.name = "Calibri"
        r.font.size = Pt(8)
        r.font.color.rgb = RGB_MUTED
        if text is not None:
            r.text = text
        if fld is not None:
            r._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
            r._r.append(parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> {fld} </w:instrText>'))
            r._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))
            t = OxmlElement("w:t")
            t.text = "1"
            r._r.append(t)
            r._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))
        return r

    r0 = add_run(footer_text)
    r0._r.append(OxmlElement("w:tab"))
    add_run("Página ")
    add_run(fld="PAGE")
    add_run(" de ")
    add_run(fld="NUMPAGES")
    return doc


def _configure_fixed_table(table, col_widths, border_color=BORDER_LIGHT):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    tbl = table._tbl
    tblPr = tbl.tblPr
    for tag in ("w:tblW", "w:tblLayout", "w:tblBorders"):
        old = tblPr.find(qn(tag))
        if old is not None:
            tblPr.remove(old)
    tblPr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{sum(col_widths)}" w:type="dxa"/>'))
    tblPr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))
    if border_color:
        tblPr.append(
            parse_xml(
                f'<w:tblBorders {nsdecls("w")}>'
                f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
                f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{border_color}"/>'
                f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
                f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
                f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
                f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
                f'</w:tblBorders>'
            )
        )
    else:
        tblPr.append(
            parse_xml(
                f'<w:tblBorders {nsdecls("w")}>'
                f'<w:top w:val="none"/><w:bottom w:val="none"/>'
                f'<w:left w:val="none"/><w:right w:val="none"/>'
                f'<w:insideH w:val="none"/><w:insideV w:val="none"/>'
                f'</w:tblBorders>'
            )
        )
    old_grid = tbl.find(qn("w:tblGrid"))
    if old_grid is not None:
        tbl.remove(old_grid)
    grid = OxmlElement("w:tblGrid")
    for w in col_widths:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(w))
        grid.append(gc)
    tblPr.addnext(grid)


def _set_cell(cell, width_dxa, fill=None, pad_tb=55, pad_lr=80):
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("w:tcW", "w:shd", "w:tcMar"):
        old = tcPr.find(qn(tag))
        if old is not None:
            tcPr.remove(old)
    tcPr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{width_dxa}" w:type="dxa"/>'))
    if fill:
        tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill}"/>'))
    tcPr.append(
        parse_xml(
            f'<w:tcMar {nsdecls("w")}>'
            f'<w:top w:w="{pad_tb}" w:type="dxa"/>'
            f'<w:bottom w:w="{pad_tb}" w:type="dxa"/>'
            f'<w:left w:w="{pad_lr}" w:type="dxa"/>'
            f'<w:right w:w="{pad_lr}" w:type="dxa"/>'
            f'</w:tcMar>'
        )
    )


def _set_row(row, cant_split=True, tbl_header=False):
    trPr = row._tr.get_or_add_trPr()
    if cant_split and trPr.find(qn("w:cantSplit")) is None:
        trPr.append(OxmlElement("w:cantSplit"))
    if tbl_header and trPr.find(qn("w:tblHeader")) is None:
        trPr.append(OxmlElement("w:tblHeader"))


def _add_spacer(doc, pt_after=3):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(pt_after)
    p.paragraph_format.line_spacing = 1.0
    p.add_run("").font.size = Pt(2)


def _add_banner(doc, kicker, title, subtitle, total_w=TOTAL_W, pad_tb=110):
    tbl = doc.add_table(rows=1, cols=1)
    _configure_fixed_table(tbl, [total_w], border_color=None)
    row = tbl.rows[0]
    _set_row(row, cant_split=True)
    cell = row.cells[0]
    _set_cell(cell, total_w, fill=NAVY, pad_tb=pad_tb, pad_lr=150)

    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.line_spacing = 1.08
    rk = p.add_run(kicker)
    rk.font.name = "Calibri"
    rk.font.size = Pt(8.2)
    rk.font.bold = True
    rk.font.color.rgb = RGB_MUTED_LIGHT

    p2 = cell.add_paragraph()
    p2.paragraph_format.space_before = Pt(0)
    p2.paragraph_format.space_after = Pt(1)
    p2.paragraph_format.line_spacing = 1.08
    rt = p2.add_run(title)
    rt.font.name = "Calibri"
    rt.font.size = Pt(13.5)
    rt.font.bold = True
    rt.font.color.rgb = RGB_WHITE

    p3 = cell.add_paragraph()
    p3.paragraph_format.space_before = Pt(0)
    p3.paragraph_format.space_after = Pt(0)
    p3.paragraph_format.line_spacing = 1.08
    rs = p3.add_run(subtitle)
    rs.font.name = "Calibri"
    rs.font.size = Pt(8.6)
    rs.font.color.rgb = RGB_SUB_LIGHT


def _add_kpi_cards(doc, items, total_w=TOTAL_W, default_rgb=RGB_NAVY):
    n = len(items)
    w = total_w // n
    widths = [w] * (n - 1) + [total_w - w * (n - 1)]
    tbl = doc.add_table(rows=1, cols=n)
    _configure_fixed_table(tbl, widths, border_color="E2E8F0")
    row = tbl.rows[0]
    _set_row(row, cant_split=True)
    for idx, item in enumerate(items):
        if len(item) == 4:
            label, value, v_rgb, bg = item
        else:
            label, value = item
            v_rgb, bg = default_rgb, CARD_BG
        cell = row.cells[idx]
        _set_cell(cell, widths[idx], fill=bg, pad_tb=70, pad_lr=65)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.05
        rl = p.add_run(label)
        rl.font.name = "Calibri"
        rl.font.size = Pt(7.0)
        rl.font.bold = True
        rl.font.color.rgb = RGB_MUTED

        p2 = cell.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(0)
        p2.paragraph_format.line_spacing = 1.05
        rv = p2.add_run(str(value))
        rv.font.name = "Calibri"
        rv.font.size = Pt(11.8)
        rv.font.bold = True
        rv.font.color.rgb = v_rgb


def _add_heading(doc, text, color=RGB_NAVY, size=10.5, before=6, after=3):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = color


def _add_note(doc, text, color=RGB_MUTED, size=8.3, before=4, after=2):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.12
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(size)
    r.font.color.rgb = color


def _build_table(doc, headers, rows_data, col_widths, alignments, header_bg=SLATE_HEADER, alt_bg=ROW_ALT, pad_tb=45, font_pt=8.5, hdr_pt=8.4):
    tbl = doc.add_table(rows=1 + len(rows_data), cols=len(headers))
    _configure_fixed_table(tbl, col_widths, border_color=BORDER_LIGHT)
    hdr = tbl.rows[0]
    _set_row(hdr, cant_split=True, tbl_header=True)
    for ci, htxt in enumerate(headers):
        cell = hdr.cells[ci]
        _set_cell(cell, col_widths[ci], fill=header_bg, pad_tb=55, pad_lr=70)
        p = cell.paragraphs[0]
        p.alignment = alignments[ci]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(htxt)
        r.font.name = "Calibri"
        r.font.size = Pt(hdr_pt)
        r.font.bold = True
        r.font.color.rgb = RGB_WHITE

    for ri, rdata in enumerate(rows_data):
        row = tbl.rows[ri + 1]
        _set_row(row, cant_split=True)
        def_bg = alt_bg if (alt_bg and ri % 2 == 1) else None
        for ci, item in enumerate(rdata):
            txt, is_b, rgb, fill_ovr = item if isinstance(item, tuple) else (str(item), False, RGB_DARK, None)
            fill = fill_ovr if fill_ovr is not None else def_bg
            cell = row.cells[ci]
            _set_cell(cell, col_widths[ci], fill=fill, pad_tb=pad_tb, pad_lr=70)
            p = cell.paragraphs[0]
            p.alignment = alignments[ci]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.02
            r = p.add_run(txt)
            r.font.name = "Calibri"
            r.font.size = Pt(font_pt)
            r.font.bold = is_b
            r.font.color.rgb = rgb


def convert_to_pdf(docx_path, out_dir, lo_profile_dir):
    soffice = app_paths.find_libreoffice()
    if not soffice:
        return None
    os.makedirs(lo_profile_dir, exist_ok=True)
    lo_uri = Path(lo_profile_dir).resolve().as_uri()
    run_kwargs = {
        "check": True,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
    }
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = getattr(subprocess, "SW_HIDE", 0)
        run_kwargs["startupinfo"] = si
        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    subprocess.run(
        [soffice, "--headless", f"-env:UserInstallation={lo_uri}", "--convert-to", "pdf", "--outdir", out_dir, docx_path],
        **run_kwargs,
    )
    pdf_path = os.path.splitext(docx_path)[0] + ".pdf"
    return pdf_path if os.path.isfile(pdf_path) else None


def _report_meta(eval_data):
    school = str(eval_data.get("school_name") or "Establecimiento").strip()
    teacher = str(eval_data.get("teacher_name") or "Docente").strip()
    subject = str(eval_data.get("subject") or "Asignatura").strip()
    periodo = str(eval_data.get("periodo") or "").strip()
    date_str = str(eval_data.get("updated_at") or datetime.now().strftime("%d-%m-%Y")).strip()
    ym = re.search(r"20\d{2}", periodo) or re.search(r"20\d{2}", date_str)
    yr = ym.group(0) if ym else datetime.now().strftime("%Y")
    safe_subj = re.sub(r'[<>:"/\\|?*]', "", subject).strip() or "Asignatura"
    return {
        "school": school,
        "school_u": school.upper(),
        "teacher_line": f"Profesor(a): {teacher}",
        "subject": subject,
        "subject_u": subject.upper(),
        "safe_subj": safe_subj,
        "periodo": periodo or f"2° Semestre {yr}",
        "year": yr,
        "date_str": date_str,
    }


# ------------------------------------------------------------------------------
# GENERATORS FOR ALL 5 DELIVERABLE TYPES
# ------------------------------------------------------------------------------
def generate_eximidos_docx(eval_data, out_dir):
    m = _report_meta(eval_data)
    date_str = m["date_str"]
    p = eval_data["params"]
    t = eval_data["totals"]
    doc = _init_doc(f"{m['school']} · Eximidos Síntesis de {m['subject']} {m['year']} · {m['teacher_line']}")

    summary_rows = []
    tot_63 = tot_pie60 = tot_pie_ex = 0
    for c in eval_data["courses"]:
        c63 = c["ex_gen"] + c["ex_pie_high"]
        tot_63 += c63
        tot_pie60 += c["ex_pie_low"]
        tot_pie_ex += c["ex_pie_tot"]
        summary_rows.append([
            (c["name"], True, RGB_DARK, None),
            (str(c["act"]), False, RGB_DARK, None),
            (str(c63), False, RGB_DARK, None),
            (str(c["ex_pie_low"]), False, RGB_PIE if c["ex_pie_low"] else RGB_DARK, None),
            (str(c["ex_pie_tot"]), False, RGB_DARK, None),
            (str(c["pend_exim"]), False, RGB_ORANGE if c["pend_exim"] else RGB_MUTED, None),
            (str(c["ex_tot"]), True, RGB_NAVY, None),
            (str(c["rinden"]), True, RGB_DARK, None),
        ])
    summary_rows.append([
        ("TOTAL ESTABLECIMIENTO", True, RGB_NAVY, CARD_BG),
        (str(t["act"]), True, RGB_NAVY, CARD_BG),
        (str(tot_63), True, RGB_NAVY, CARD_BG),
        (str(tot_pie60), True, RGB_PIE, CARD_BG),
        (str(tot_pie_ex), True, RGB_NAVY, CARD_BG),
        (str(t["pend_exim"]), True, RGB_ORANGE, CARD_BG),
        (str(t["ex"]), True, RGB_NAVY, CARD_BG),
        (str(t["rinden"]), True, RGB_NAVY, CARD_BG),
    ])

    _add_banner(
        doc,
        f"{m['school_u']} · {m['subject_u']} · AÑO {m['year']}",
        f"Nómina de Estudiantes Eximidos — Síntesis de {m['subject']} {m['year']}",
        f"Criterio: 2° Semestre ≥ {fmt_grade(p['general_min'])} (General) y ≥ {fmt_grade(p['pie_min'])} (PIE)  |  {m['teacher_line']}  |  Fuente: Lirmi ({date_str})",
    )
    _add_spacer(doc, 4)
    _add_kpi_cards(doc, [
        ("MATRÍCULA ACTIVA", t["act"]),
        ("TOTAL EXIMIDOS", t["ex"]),
        ("RINDEN SÍNTESIS", t["rinden"]),
        (f"PROMEDIO ≥ {fmt_grade(p['general_min'])}", tot_63),
        (f"PIE ({fmt_grade(p['pie_min'])}–{fmt_grade(p['general_min'] - 0.1)})", tot_pie60),
        ("NO EXIM. (PEND.)", t["pend_exim"]),
    ])
    _add_heading(doc, f"Resumen por Curso ({m['periodo']})")
    _build_table(
        doc,
        ["Curso", "Activos", f"Prom. ≥ {fmt_grade(p['general_min'])}", f"PIE ({fmt_grade(p['pie_min'])}–{fmt_grade(p['general_min'] - 0.1)})", "PIE Exim.", "No Exim. (Pend.)", "Total Eximidos", "Rinden Síntesis"],
        summary_rows,
        [2900, 960, 1120, 1160, 980, 1260, 1210, 1210],
        [WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 7,
        pad_tb=55,
    )
    _add_note(
        doc,
        "Criterios aplicados:\n"
        f"• Promedio evaluado: x̄2 (Segundo Semestre) de {m['subject']} en Lirmi (matrícula activa).\n"
        f"• Umbral de eximición: ≥ {fmt_grade(p['general_min'])} general y ≥ {fmt_grade(p['pie_min'])} PIE oficial.\n"
        f"• Notas completas obligatorias: {'Activado' if p['require_complete'] else 'Desactivado'}.\n"
        f"• Rinden Síntesis: {t['act']} - {t['ex']} = {t['rinden']} estudiantes.",
    )

    for c in eval_data["courses"]:
        doc.add_page_break()
        _add_banner(
            doc,
            f"{m['school_u']} · {m['subject_u']} · AÑO {m['year']}",
            f"Eximidos Síntesis de {m['subject']} — {c['name']}",
            f"{m['periodo']} ({len(c['calif_headers'])} evaluaciones)  |  {m['teacher_line']}  |  Fuente: Lirmi ({date_str})",
        )
        _add_spacer(doc, 3)
        _add_kpi_cards(doc, [
            ("MATRÍCULA ACTIVA", c["act"]),
            ("EXIMIDOS TOTAL", c["ex_tot"]),
            ("RINDEN SÍNTESIS", c["rinden"]),
            (f"PROM. ≥ {fmt_grade(p['general_min'])}", c["ex_gen"] + c["ex_pie_high"]),
            ("PIE", c["ex_pie_low"]),
            ("NO EXIM. (PEND.)", c["pend_exim"]),
        ])
        _add_spacer(doc, 4)

        ex_list = [s for s in c["students"] if s["eximido"]]
        pend_list = [s for s in c["students"] if s["blocked"]]
        if ex_list:
            rows = []
            for i, s in enumerate(ex_list, 1):
                is_p = "PIE" in s["criterio"]
                rows.append([
                    (str(i), False, RGB_MUTED, None),
                    (str(s["n_lista"]), False, RGB_DARK, None),
                    (s["nombre"], False, RGB_DARK, None),
                    (fmt_grade(s["x2"]), True, RGB_NAVY, None),
                    (s["criterio"], is_p, RGB_PIE if is_p else RGB_DARK, PIE_BADGE_BG if is_p else None),
                ])
            _build_table(
                doc,
                ["N°", "N° Lista", "Nombre Completo", "Prom. 2° Sem.", "Criterio de Eximición"],
                rows,
                [605, 893, 5270, 1656, 2376],
                [WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
                pad_tb=40,
            )
        if pend_list:
            _add_heading(doc, f"No eximidos por evaluación(es) pendiente(s) ({len(pend_list)}):", color=RGB_ORANGE, size=9.2)
            prows = []
            for i, s in enumerate(pend_list, 1):
                prows.append([
                    (str(i), False, RGB_ORANGE, ORANGE_BG),
                    (str(s["n_lista"]), False, RGB_DARK, ORANGE_BG),
                    (s["nombre"], False, RGB_DARK, ORANGE_BG),
                    (fmt_grade(s["x2"]), True, RGB_ORANGE, ORANGE_BG),
                    (", ".join(s["missing"]), True, RGB_ORANGE, ORANGE_BG),
                ])
            _build_table(
                doc,
                ["N°", "N° Lista", "Nombre Completo", "Prom. Parcial", "Evaluación Pendiente"],
                prows,
                [605, 893, 5270, 1656, 2376],
                [WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
                header_bg=ORANGE_HEADER,
                alt_bg=ORANGE_BG,
                pad_tb=38,
                font_pt=8.4,
            )
        if c["ret"] > 0:
            _add_note(doc, f"Nota: Se excluyeron {c['ret']} estudiante(s) retirado(s)/trasladado(s) según Lirmi.", size=8.0)

    out_path = os.path.join(out_dir, f"Eximidos Síntesis {m['safe_subj']} {m['year']} - Consolidado.docx")
    doc.save(out_path)
    return out_path


def generate_clean_list_docx(eval_data, out_dir):
    m = _report_meta(eval_data)
    date_str = m["date_str"]
    t = eval_data["totals"]
    doc = _init_doc(
        f"{m['school']} · {m['subject']} {m['year']} · Lista Completa (Eximidos y Rinden Síntesis)",
        total_w=CLEAN_TOTAL_W,
        margins=(0.85, 0.95, 1.00, 1.00),
        footer_dist=0.50,
    )

    s_rows = []
    for c in eval_data["courses"]:
        s_rows.append([
            (c["name"], True, RGB_DARK, None),
            (str(c["act"]), False, RGB_DARK, None),
            (str(c["ex_tot"]), True, RGB_GREEN, EXIM_ROW_BG),
            (str(c["rinden"]), True, RGB_RED, NOEXIM_BADGE_BG),
        ])
    s_rows.append([
        ("TOTAL ESTABLECIMIENTO", True, RGB_NAVY, CARD_BG),
        (str(t["act"]), True, RGB_NAVY, CARD_BG),
        (str(t["ex"]), True, RGB_GREEN, EXIM_BADGE_BG),
        (str(t["rinden"]), True, RGB_RED, NOEXIM_BADGE_BG),
    ])

    _add_banner(
        doc,
        f"{m['school_u']} · {m['subject_u']} · {m['year']}",
        "Lista Completa por Curso — Eximidos y Rinden Síntesis",
        f"{m['teacher_line']}  |  Fuente: Lirmi ({date_str})",
        total_w=CLEAN_TOTAL_W,
        pad_tb=105,
    )
    _add_spacer(doc, 4)
    _add_kpi_cards(
        doc,
        [
            ("MATRÍCULA ACTIVA", t["act"], RGB_NAVY, CARD_BG),
            ("TOTAL EXIMIDOS", t["ex"], RGB_GREEN, EXIM_ROW_BG),
            ("RINDEN SÍNTESIS", t["rinden"], RGB_RED, NOEXIM_BADGE_BG),
        ],
        total_w=CLEAN_TOTAL_W,
    )
    _add_spacer(doc, 5)
    _build_table(
        doc,
        ["Curso", "Activos", "Eximidos", "Rinden Síntesis"],
        s_rows,
        [5100, 2000, 2000, 2000],
        [WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
        pad_tb=62,
        font_pt=9.4,
        hdr_pt=9.1,
    )

    for c in eval_data["courses"]:
        doc.add_page_break()
        _add_banner(
            doc,
            f"{m['school_u']} · {m['subject_u']} {m['year']}",
            c["name"],
            f"Matrícula Activa: {c['act']}   |   Eximidos: {c['ex_tot']}   |   Rinden Síntesis: {c['rinden']}",
            total_w=CLEAN_TOTAL_W,
            pad_tb=65,
        )
        _add_spacer(doc, 3)
        rows = []
        for s in c["students"]:
            is_ex = s["eximido"]
            row_bg = EXIM_ROW_BG if is_ex else "FFFFFF"
            badge_bg = EXIM_BADGE_BG if is_ex else NOEXIM_BADGE_BG
            rows.append([
                (str(s["n_lista"]), False, RGB_DARK, row_bg),
                (s["nombre"], is_ex, RGB_DARK, row_bg),
                ("PIE" if s["pie"] else "—", s["pie"], RGB_PIE if s["pie"] else RGB_MUTED, row_bg),
                (fmt_grade(s["x2"]), True, RGB_GREEN if is_ex else RGB_DARK, row_bg),
                ("Eximido" if is_ex else "Rinde Síntesis", True, RGB_GREEN if is_ex else RGB_RED, badge_bg),
            ])
        _build_table(
            doc,
            ["N° Lista", "Nombre Completo", "PIE", "Prom. 2° Sem.", "Estado Síntesis"],
            rows,
            [880, 5820, 800, 1400, 2200],
            [WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER],
            alt_bg=None,
            pad_tb=23,
            font_pt=8.0,
            hdr_pt=8.2,
        )

    out_path = os.path.join(out_dir, f"Lista Completa por Curso - Eximidos y Rinden Síntesis {m['safe_subj']} {m['year']}.docx")
    doc.save(out_path)
    return out_path


def generate_pending_docx(eval_data, out_dir):
    m = _report_meta(eval_data)
    date_str = m["date_str"]
    t = eval_data["totals"]
    doc = _init_doc(f"{m['school']} · Notas Pendientes {m['subject']} {m['year']} · {m['teacher_line']}")

    s_rows = []
    for c in eval_data["courses"]:
        p_students = [s for s in c["students"] if s["missing"]]
        counts = {}
        for s in p_students:
            for col_name in s["missing"]:
                counts[col_name] = counts.get(col_name, 0) + 1
        bd = ", ".join(f"{k} ({v})" for k, v in sorted(counts.items())) if counts else "—"
        s_rows.append([
            (c["name"], True, RGB_DARK, None),
            (str(c["act"]), False, RGB_DARK, None),
            (str(c["pend_all"]), True, RGB_ORANGE if c["pend_all"] else RGB_MUTED, None),
            (str(c["missing_grades"]), False, RGB_DARK, None),
            (bd, False, RGB_DARK, None),
            (str(c["pend_exim"]), True, RGB_NAVY if c["pend_exim"] else RGB_MUTED, None),
        ])
    s_rows.append([
        ("TOTAL ESTABLECIMIENTO", True, RGB_NAVY, CARD_BG),
        (str(t["act"]), True, RGB_NAVY, CARD_BG),
        (str(t["pend_students"]), True, RGB_ORANGE, CARD_BG),
        (str(t["missing_grades"]), True, RGB_NAVY, CARD_BG),
        ("Todas las evaluaciones pendientes", True, RGB_MUTED, CARD_BG),
        (str(t["pend_exim"]), True, RGB_NAVY, CARD_BG),
    ])

    _add_banner(
        doc,
        f"{m['school_u']} · {m['subject_u']} · AÑO {m['year']}",
        f"Nómina de Estudiantes con Evaluaciones Pendientes — {m['periodo']}",
        f"Detalle de calificaciones faltantes  |  {m['teacher_line']}  |  Fuente: Lirmi ({date_str})",
    )
    _add_spacer(doc, 4)
    _add_kpi_cards(
        doc,
        [
            ("CURSOS CON PENDIENTES", f"{sum(1 for c in eval_data['courses'] if c['pend_all'])} / {t['courses']}"),
            ("MATRÍCULA ACTIVA", t["act"]),
            ("ESTUDIANTES PENDIENTES", t["pend_students"]),
            ("NOTAS FALTANTES", t["missing_grades"]),
            ("AFECTAN EXIMICIÓN", t["pend_exim"]),
        ],
        default_rgb=RGB_ORANGE,
    )
    _add_heading(doc, f"Resumen por Curso ({m['periodo']})")
    _build_table(
        doc,
        ["Curso", "Activos", "Est. Pend.", "Notas Falt.", "Desglose por Evaluación", "Afectan Exim."],
        s_rows,
        [2850, 950, 1100, 1100, 3550, 1250],
        [WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER],
        header_bg=ORANGE_HEADER,
        pad_tb=55,
    )

    doc.add_page_break()
    _add_banner(
        doc,
        f"{m['school_u']} · {m['subject_u']} · AÑO {m['year']}",
        f"Detalle por Curso — Estudiantes con Notas Pendientes ({m['periodo']})",
        f"Evaluaciones faltantes por estudiante  |  {m['teacher_line']}  |  Fuente: Lirmi ({date_str})",
    )
    for c in eval_data["courses"]:
        p_students = [s for s in c["students"] if s["missing"]]
        _add_heading(doc, f"{c['name']} — {len(p_students)} estudiante(s) con nota pendiente (de {c['act']} activos)", color=RGB_ORANGE if p_students else RGB_MUTED, size=10.0)
        if not p_students:
            _add_note(doc, "Sin evaluaciones pendientes.")
            continue
        rows = []
        for i, s in enumerate(p_students, 1):
            reg = " · ".join(f"{h.replace('Calif ', 'N')}: {fmt_grade(s['grades'].get(h))}" for h in c["calif_headers"] if s["grades"].get(h) is not None) or "Sin notas"
            obs = f"{fmt_grade(s['x2'])} *" if s["blocked"] else fmt_grade(s["x2"])
            rows.append([
                (str(i), False, RGB_MUTED, None),
                (str(s["n_lista"]), False, RGB_DARK, None),
                (s["nombre"], False, RGB_DARK, None),
                ("Sí" if s["pie"] else "No", s["pie"], RGB_PIE if s["pie"] else RGB_MUTED, PIE_BADGE_BG if s["pie"] else None),
                (", ".join(s["missing"]), True, RGB_ORANGE, ORANGE_BG),
                (reg, False, RGB_DARK, None),
                (obs, s["blocked"], RGB_NAVY if s["blocked"] else RGB_DARK, None),
            ])
        _build_table(
            doc,
            ["N°", "Lista", "Nombre Completo", "PIE", "Nota(s) Faltante(s)", "Notas Registradas", "Prom. Parcial"],
            rows,
            [500, 620, 3980, 650, 1750, 2100, 1200],
            [WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER],
            header_bg=ORANGE_HEADER,
            pad_tb=40,
            font_pt=8.4,
        )

    out_path = os.path.join(out_dir, f"Notas Pendientes {m['safe_subj']} {m['year']}.docx")
    doc.save(out_path)
    return out_path


def generate_rojos_docx(eval_data, out_dir):
    m = _report_meta(eval_data)
    date_str = m["date_str"]
    red_max = eval_data["params"]["red_max"]
    t = eval_data["totals"]
    doc = _init_doc(f"{m['school']} · Promedios Finales Rojos (x̄F < {fmt_grade(red_max)}) {m['subject']} {m['year']} · {m['teacher_line']}")

    s_rows = []
    all_min = []
    tot_rojos_pend = 0
    for c in eval_data["courses"]:
        rojos = [s for s in c["students"] if s["rojo"]]
        tot_rojos_pend += c["rojo_and_pend"]
        pct = fmt_pct(len(rojos) / c["act"] * 100) if c["act"] else "0,0%"
        mxf = min((s["xf"] for s in rojos), default=None)
        if mxf is not None:
            all_min.append(mxf)
        s_rows.append([
            (c["name"], True, RGB_DARK, None),
            (str(c["act"]), False, RGB_DARK, None),
            (str(len(rojos)), True, RGB_RED if rojos else RGB_MUTED, RED_BG if rojos else None),
            (pct, False, RGB_DARK if rojos else RGB_MUTED, None),
            (str(c["rojo_and_pend"]), False, RGB_ORANGE if c["rojo_and_pend"] else RGB_MUTED, None),
            (fmt_grade(mxf), True, RGB_RED if rojos else RGB_MUTED, None),
        ])
    s_rows.append([
        ("TOTAL ESTABLECIMIENTO", True, RGB_NAVY, CARD_BG),
        (str(t["act"]), True, RGB_NAVY, CARD_BG),
        (str(t["rojo"]), True, RGB_RED, CARD_BG),
        (fmt_pct(t["rojo_pct"]), True, RGB_NAVY, CARD_BG),
        (str(tot_rojos_pend), True, RGB_ORANGE, CARD_BG),
        (fmt_grade(min(all_min, default=None)), True, RGB_RED, CARD_BG),
    ])

    _add_banner(
        doc,
        f"{m['school_u']} · {m['subject_u']} · AÑO {m['year']}",
        f"Nómina de Estudiantes con Promedio Final Rojo (x̄F < {fmt_grade(red_max)}) — {m['subject']} {m['year']}",
        f"Promedio anual acumulado hasta la fecha  |  {m['teacher_line']}  |  Fuente: Lirmi ({date_str})",
    )
    _add_spacer(doc, 4)
    _add_kpi_cards(
        doc,
        [
            (f"CURSOS CON x̄F < {fmt_grade(red_max)}", f"{sum(1 for c in eval_data['courses'] if c['rojo_xf'])} / {t['courses']}"),
            ("MATRÍCULA ACTIVA", t["act"]),
            (f"ESTUDIANTES x̄F < {fmt_grade(red_max)}", t["rojo"]),
            ("% ESTABLECIMIENTO", fmt_pct(t["rojo_pct"])),
            ("CON NOTA PEND. 2° SEM.", tot_rojos_pend),
        ],
        default_rgb=RGB_RED,
    )
    _add_heading(doc, "Resumen por Curso (Promedio Final Anual x̄F)")
    _build_table(
        doc,
        ["Curso", "Activos", f"Est. x̄F < {fmt_grade(red_max)}", "% Curso", "Con Nota Pend. 2° Sem.", "Menor x̄F"],
        s_rows,
        [3300, 1200, 1550, 1350, 2050, 1350],
        [WD_ALIGN_PARAGRAPH.LEFT] + [WD_ALIGN_PARAGRAPH.CENTER] * 5,
        header_bg=RED_HEADER,
        pad_tb=55,
    )

    doc.add_page_break()
    _add_banner(
        doc,
        f"{m['school_u']} · {m['subject_u']} · AÑO {m['year']}",
        f"Detalle por Curso — Promedio Final Rojo (x̄F < {fmt_grade(red_max)})",
        f"Comparativo x̄1, x̄2 y x̄F  |  {m['teacher_line']}  |  Fuente: Lirmi ({date_str})",
    )
    for c in eval_data["courses"]:
        rojos = sorted([s for s in c["students"] if s["rojo"]], key=lambda x: (x["xf"], x["n_lista"]))
        if not rojos:
            continue
        _add_heading(doc, f"{c['name']} — {len(rojos)} estudiante(s) con promedio final rojo (de {c['act']} activos)", color=RGB_RED, size=10.0)
        rows = []
        for i, s in enumerate(rojos, 1):
            obs = f"Falta: {', '.join(s['missing'])}" if s["missing"] else "Notas completas 2° Sem."
            rows.append([
                (str(i), False, RGB_MUTED, None),
                (str(s["n_lista"]), False, RGB_DARK, None),
                (s["nombre"], False, RGB_DARK, None),
                ("Sí" if s["pie"] else "No", s["pie"], RGB_PIE if s["pie"] else RGB_MUTED, PIE_BADGE_BG if s["pie"] else None),
                (fmt_grade(s["x1"]), False, RGB_RED if (s["x1"] is not None and s["x1"] < red_max) else RGB_DARK, None),
                (fmt_grade(s["x2"]), False, RGB_RED if (s["x2"] is not None and s["x2"] < red_max) else RGB_DARK, None),
                (fmt_grade(s["xf"]), True, RGB_RED, RED_BG),
                (obs, bool(s["missing"]), RGB_ORANGE if s["missing"] else RGB_MUTED, None),
            ])
        _build_table(
            doc,
            ["N°", "Lista", "Nombre Completo", "PIE", "x̄1", "x̄2", "Prom. Final (x̄F)", "Estado 2° Sem."],
            rows,
            [480, 600, 3920, 620, 820, 820, 1440, 2100],
            [WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT],
            header_bg=RED_HEADER,
            pad_tb=42,
            font_pt=8.4,
        )

    out_path = os.path.join(out_dir, f"Promedios Finales Rojos (xF) {m['safe_subj']} {m['year']}.docx")
    doc.save(out_path)
    return out_path


def generate_visual_pdf(eval_data, out_dir, chart_work_dir):
    m_ctx = _report_meta(eval_data)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    os.makedirs(chart_work_dir, exist_ok=True)
    for fn, fp in [("Calibri", r"C:\Windows\Fonts\calibri.ttf"), ("Calibri-Bold", r"C:\Windows\Fonts\calibrib.ttf")]:
        if os.path.isfile(fp):
            pdfmetrics.registerFont(TTFont(fn, fp))

    plt.rcParams["font.sans-serif"] = ["Calibri", "Segoe UI", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False

    C_NAVY, C_TEAL, C_INDIGO, C_INDIGO_LT = "#1B365D", "#0F766E", "#4338CA", "#818CF8"
    C_SLATE_DK, C_ORANGE, C_ORANGE_DK, C_RED, C_RED_DK = "#475569", "#EA580C", "#9A3412", "#DC2626", "#991B1B"
    C_GREEN, C_BLUE, C_AMBER, C_DARK, C_MUTED, C_GRID = "#059669", "#0284C7", "#D97706", "#0F172A", "#64748B", "#E2E8F0"

    cs = eval_data["courses"]
    if not cs:
        raise ValueError("No hay cursos sincronizados para generar el Informe Visual.")
    t = eval_data["totals"]
    p = eval_data["params"]
    date_str = eval_data["updated_at"]

    def clean_ax(ax, grid_axis="x"):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(C_GRID)
        ax.spines["bottom"].set_color(C_GRID)
        if grid_axis:
            ax.grid(axis=grid_axis, color=C_GRID, linestyle="--", linewidth=0.7, alpha=0.8)
            ax.set_axisbelow(True)

    # Chart 1A Donut
    ex_gen = sum(c["ex_gen"] for c in cs)
    ex_ph = sum(c["ex_pie_high"] for c in cs)
    ex_pl = sum(c["ex_pie_low"] for c in cs)
    pend_ex = sum(c["pend_exim"] for c in cs)
    r_ok = sum(c["rinden_ok"] for c in cs)
    rojos = sum(c["rojo_xf"] for c in cs)
    fig, ax = plt.subplots(figsize=(5.4, 3.3), dpi=240)
    sizes = [ex_gen, ex_ph, ex_pl, pend_ex, r_ok, rojos]
    labels = [
        f"Eximido ≥ {fmt_grade(p['general_min'])} (Gen.)\n{ex_gen} ({fmt_pct(ex_gen/t['act']*100)})",
        f"Eximido ≥ {fmt_grade(p['general_min'])} (PIE)\n{ex_ph} ({fmt_pct(ex_ph/t['act']*100)})",
        f"Eximido PIE ({fmt_grade(p['pie_min'])}–{fmt_grade(p['general_min']-0.1)})\n{ex_pl} ({fmt_pct(ex_pl/t['act']*100)})",
        f"Retenidos Nota Pend.\n{pend_ex} ({fmt_pct(pend_ex/t['act']*100)})",
        f"Rinden (x̄F ≥ {fmt_grade(p['red_max'])})\n{r_ok} ({fmt_pct(r_ok/t['act']*100)})",
        f"Rinden (x̄F < {fmt_grade(p['red_max'])})\n{rojos} ({fmt_pct(rojos/t['act']*100)})",
    ]
    wedges, _ = ax.pie(sizes, colors=[C_TEAL, C_INDIGO, C_INDIGO_LT, C_ORANGE, "#CBD5E1", C_RED], startangle=90, counterclock=False, wedgeprops=dict(width=0.40, edgecolor="white", linewidth=1.5), center=(-0.38, 0), radius=0.92)
    ax.text(-0.38, 0.14, fmt_pct(t["ex_pct"]), ha="center", va="center", fontsize=15, fontweight="bold", color=C_NAVY)
    ax.text(-0.38, -0.06, f"Eximidos: {t['ex']}", ha="center", va="center", fontsize=8.3, fontweight="bold", color=C_TEAL)
    ax.text(-0.38, -0.24, f"Rinden: {t['rinden']}", ha="center", va="center", fontsize=8.0, color=C_MUTED)
    ax.legend(wedges, labels, loc="center left", bbox_to_anchor=(0.64, 0.5), frameon=False, fontsize=7.6, labelspacing=0.65)
    ax.set_xlim(-1.4, 1.9); ax.set_ylim(-1.05, 1.05)
    ax.set_title(f"Situación frente a Síntesis (N = {t['act']} activos)", fontsize=10.5, fontweight="bold", color=C_NAVY, loc="left", pad=8)
    c1a = os.path.join(chart_work_dir, "c1a.png")
    fig.savefig(c1a, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    # Chart 1B
    bands = eval_data["xf_bands"]
    btot = max(sum(bands.values()), 1)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(5.0, 3.3), dpi=240, gridspec_kw={"height_ratios": [1.15, 1.0]})
    b_labs = ["Destacado (6,0–7,0)", "Bueno (5,0–5,9)", "Suficiente (4,0–4,9)", "Insuficiente (< 4,0)"]
    b_vals = [bands["6,0–7,0"], bands["5,0–5,9"], bands["4,0–4,9"], bands["1,0–3,9"]]
    y = np.arange(4)[::-1]
    bars = ax1.barh(y, [v / btot * 100 for v in b_vals], color=[C_GREEN, C_BLUE, C_AMBER, C_RED], height=0.58)
    ax1.set_yticks(y); ax1.set_yticklabels(b_labs, fontsize=8); ax1.set_xlim(0, 62); clean_ax(ax1, "x")
    ax1.set_title("Distribución Promedio Final Anual (x̄F)", fontsize=10, fontweight="bold", color=C_NAVY, loc="left", pad=5)
    for bar, v in zip(bars, b_vals):
        ax1.text(bar.get_width() + 1.0, bar.get_y() + bar.get_height() / 2, f"{fmt_pct(v/btot*100)} ({v})", va="center", fontsize=7.8, fontweight="bold", color=C_DARK)

    gen, pie = eval_data["gen"], eval_data["pie"]
    ga, pa = max(gen["act"], 1), max(pie["act"], 1)
    x = np.arange(3); w = 0.33
    b1 = ax2.bar(x - w / 2, [gen["ex"]/ga*100, gen["pend"]/ga*100, gen["rojo"]/ga*100], width=w, color=C_SLATE_DK, label=f"General (n={gen['act']})")
    b2 = ax2.bar(x + w / 2, [pie["ex"]/pa*100, pie["pend"]/pa*100, pie["rojo"]/pa*100], width=w, color=C_INDIGO, label=f"PIE (n={pie['act']})")
    ax2.set_xticks(x); ax2.set_xticklabels(["Eximición", "Pendientes", "x̄F < 4,0"], fontsize=8); ax2.set_ylim(0, 50); clean_ax(ax2, "y")
    ax2.set_title("Comparativa General vs PIE (%)", fontsize=10, fontweight="bold", color=C_NAVY, loc="left", pad=5)
    ax2.legend(frameon=False, fontsize=7.5, loc="upper right", ncol=2)
    for bar in list(b1) + list(b2):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1.2, fmt_pct(bar.get_height()), ha="center", va="bottom", fontsize=7.2, fontweight="bold")
    plt.tight_layout(h_pad=1.1)
    c1b = os.path.join(chart_work_dir, "c1b.png")
    fig.savefig(c1b, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    # Chart 1C Composition
    csr = cs[::-1]
    narr = np.array([max(c["act"], 1) for c in csr], dtype=float)
    p1 = np.array([c["ex_gen"] for c in csr]) / narr * 100
    p2 = np.array([c["ex_pie_tot"] for c in csr]) / narr * 100
    p3 = np.array([c["pend_exim"] for c in csr]) / narr * 100
    p4 = np.array([c["rinden_ok"] for c in csr]) / narr * 100
    p5 = np.array([c["rojo_xf"] for c in csr]) / narr * 100
    fig, ax = plt.subplots(figsize=(10.5, 4.1), dpi=240)
    y = np.arange(len(csr)); h = 0.62
    ax.barh(y, p1, height=h, color=C_TEAL, label="Eximido General")
    ax.barh(y, p2, left=p1, height=h, color=C_INDIGO, label="Eximido PIE")
    ax.barh(y, p3, left=p1+p2, height=h, color=C_ORANGE, label="Retenido Pend.")
    ax.barh(y, p4, left=p1+p2+p3, height=h, color="#CBD5E1", label="Rinde Síntesis")
    ax.barh(y, p5, left=p1+p2+p3+p4, height=h, color=C_RED, label="Prom. Rojo")
    ax.set_yticks(y); ax.set_yticklabels([f"{c['short']} (n={c['act']})" for c in csr], fontsize=8.6, fontweight="bold")
    ax.set_xlim(0, 100); clean_ax(ax, "x")
    ax.set_title("Mapa Completo por Curso (% sobre Activos)", fontsize=11, fontweight="bold", color=C_NAVY, loc="left", pad=20)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.11), ncol=5, frameon=False, fontsize=8)
    for i, c in enumerate(csr):
        if p1[i] + p2[i] >= 10:
            ax.text((p1[i] + p2[i]) / 2, y[i], f"{fmt_pct(p1[i]+p2[i])} ({c['ex_tot']})", ha="center", va="center", fontsize=7.5, fontweight="bold", color="white")
        if p4[i] >= 14:
            ax.text(p1[i]+p2[i]+p3[i]+p4[i]/2, y[i], f"{fmt_pct(p4[i])} ({c['rinden_ok']})", ha="center", va="center", fontsize=7.5, color=C_DARK)
    c1c = os.path.join(chart_work_dir, "c1c.png")
    fig.savefig(c1c, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    # Chart 2A Exim Bars
    act_a = np.array([max(c["act"], 1) for c in cs], dtype=float)
    pg = np.array([c["ex_gen"] for c in cs]) / act_a * 100
    pph = np.array([c["ex_pie_high"] for c in cs]) / act_a * 100
    ppl = np.array([c["ex_pie_low"] for c in cs]) / act_a * 100
    ptot = pg + pph + ppl
    fig, ax = plt.subplots(figsize=(10.5, 3.65), dpi=240)
    x = np.arange(len(cs)); w = 0.56
    ax.bar(x, pg, width=w, color=C_TEAL, label=f"General ≥ {fmt_grade(p['general_min'])}", zorder=2)
    ax.bar(x, pph, bottom=pg, width=w, color=C_INDIGO, label=f"PIE ≥ {fmt_grade(p['general_min'])}", zorder=2)
    ax.bar(x, ppl, bottom=pg+pph, width=w, color=C_INDIGO_LT, label=f"PIE ({fmt_grade(p['pie_min'])}–{fmt_grade(p['general_min']-0.1)})", zorder=2)
    ax.axhline(t["ex_pct"], color=C_NAVY, linestyle="--", linewidth=1.2, label=f"Promedio General ({fmt_pct(t['ex_pct'])})", zorder=3)
    pill = dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=0.92)
    for i, c in enumerate(cs):
        ax.text(x[i], ptot[i] + 1.4, f"{fmt_pct(ptot[i])}\n({c['ex_tot']}/{c['act']})", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_NAVY, bbox=pill, zorder=5)
    ax.set_xticks(x); ax.set_xticklabels([c["short"] for c in cs], fontsize=8.6, fontweight="bold")
    ax.set_ylim(0, 68); clean_ax(ax, "y")
    ax.set_title("Tasa de Eximición por Curso", fontsize=11, fontweight="bold", color=C_NAVY, loc="left", pad=16)
    ax.legend(loc="upper right", frameon=False, fontsize=8, ncol=4, bbox_to_anchor=(1.0, 1.11))
    c2a = os.path.join(chart_work_dir, "c2a.png")
    fig.savefig(c2a, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    # Chart 2B Trend
    fig, ax = plt.subplots(figsize=(5.3, 4.9), dpi=240)
    ax.plot(x, [c["avg_x1"] for c in cs], marker="o", linewidth=1.8, color=C_MUTED, linestyle="--", label="x̄1")
    ax.plot(x, [c["avg_x2"] for c in cs], marker="s", linewidth=2.2, color=C_TEAL, label="x̄2")
    ax.plot(x, [c["avg_xf"] for c in cs], marker="D", linewidth=2.0, color=C_NAVY, label="x̄F")
    ax.axhline(p["general_min"], color=C_INDIGO_LT, linestyle=":", linewidth=1.1, label=f"Umbral ({fmt_grade(p['general_min'])})")
    ax.set_xticks(x); ax.set_xticklabels([c["short"] for c in cs], fontsize=7.5, rotation=28, ha="right")
    ax.set_ylim(4.6, 6.7); clean_ax(ax, "y")
    ax.set_title("Evolución de Promedios (x̄1 → x̄2 → x̄F)", fontsize=10, fontweight="bold", color=C_NAVY, loc="left", pad=8)
    ax.legend(frameon=False, fontsize=7.4, loc="lower left", ncol=2)
    c2b = os.path.join(chart_work_dir, "c2b.png")
    fig.savefig(c2b, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    # Chart 2C xF bands
    fig, ax = plt.subplots(figsize=(4.9, 4.9), dpi=240)
    b6 = np.array([c["bands"]["6,0–7,0"] for c in cs]) / act_a * 100
    b5 = np.array([c["bands"]["5,0–5,9"] for c in cs]) / act_a * 100
    b4 = np.array([c["bands"]["4,0–4,9"] for c in cs]) / act_a * 100
    b1 = np.array([c["bands"]["1,0–3,9"] for c in cs]) / act_a * 100
    ax.bar(x, b6, width=0.58, color=C_GREEN, label="6,0–7,0")
    ax.bar(x, b5, bottom=b6, width=0.58, color=C_BLUE, label="5,0–5,9")
    ax.bar(x, b4, bottom=b6+b5, width=0.58, color=C_AMBER, label="4,0–4,9")
    ax.bar(x, b1, bottom=b6+b5+b4, width=0.58, color=C_RED, label="< 4,0")
    ax.set_xticks(x); ax.set_xticklabels([c["short"] for c in cs], fontsize=7.5, rotation=28, ha="right")
    ax.set_ylim(0, 114); clean_ax(ax, "y")
    ax.set_title("Rangos de Promedio Final (x̄F) por Curso", fontsize=10, fontweight="bold", color=C_NAVY, loc="left", pad=8)
    ax.legend(frameon=False, fontsize=7.3, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.03))
    c2c = os.path.join(chart_work_dir, "c2c.png")
    fig.savefig(c2c, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    # Chart 3A & 3B & 3C & 3D
    fig, ax = plt.subplots(figsize=(5.6, 3.35), dpi=240)
    pe = np.array([c["pend_exim"] for c in cs]) / act_a * 100
    po = np.array([c["pend_all"] - c["pend_exim"] for c in cs]) / act_a * 100
    ax.bar(x, pe, width=0.56, color=C_ORANGE_DK, label="Afecta eximición")
    ax.bar(x, po, bottom=pe, width=0.56, color="#FDBA74", label="Otras pendientes")
    for i, c in enumerate(cs):
        ax.text(x[i], pe[i]+po[i]+0.5, f"{fmt_pct(pe[i]+po[i])}\n({c['pend_all']})", ha="center", va="bottom", fontsize=7.0, fontweight="bold")
    ax.set_xticks(x); ax.set_xticklabels([c["short"] for c in cs], fontsize=7.5, rotation=28, ha="right"); ax.set_ylim(0, 18.5); clean_ax(ax, "y")
    ax.set_title("Estudiantes con Evaluaciones Pendientes", fontsize=10, fontweight="bold", color=C_NAVY, loc="left", pad=10)
    ax.legend(frameon=False, fontsize=7.4, loc="upper left", ncol=2)
    c3a = os.path.join(chart_work_dir, "c3a.png")
    fig.savefig(c3a, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    cm_dict = eval_data["calif_missing"]
    keys = sorted(cm_dict.keys()) or ["Sin pend."]
    vals = [cm_dict[k] for k in sorted(cm_dict.keys())] or [1]
    fig, ax = plt.subplots(figsize=(4.8, 3.35), dpi=240)
    wedges, _ = ax.pie(vals, colors=[C_ORANGE, "#F59E0B", C_ORANGE_DK, "#78350F"][:len(vals)], startangle=90, counterclock=False, wedgeprops=dict(width=0.40, edgecolor="white", linewidth=1.5), center=(-0.30, 0), radius=0.88)
    ax.text(-0.30, 0.06, str(t["missing_grades"]), ha="center", va="center", fontsize=16, fontweight="bold", color=C_ORANGE_DK)
    ax.text(-0.30, -0.15, "Notas\nfaltantes", ha="center", va="center", fontsize=8, color=C_MUTED)
    ax.legend(wedges, [f"{k}: {v}" for k, v in zip(keys, vals)], loc="center left", bbox_to_anchor=(0.62, 0.5), frameon=False, fontsize=7.8)
    ax.set_xlim(-1.3, 1.85); ax.set_ylim(-1.0, 1.0)
    ax.set_title("Notas Faltantes por Evaluación", fontsize=10, fontweight="bold", color=C_NAVY, loc="left", pad=8)
    c3b = os.path.join(chart_work_dir, "c3b.png")
    fig.savefig(c3b, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.6, 3.55), dpi=240)
    ry = np.arange(len(csr))
    rp = np.array([c["rojo_xf"] for c in csr]) / narr * 100
    ax.barh(ry, rp, height=0.60, color=C_RED)
    for i, c in enumerate(csr):
        ax.text(rp[i] + 0.35, ry[i], f"{fmt_pct(rp[i])} ({c['rojo_xf']}/{c['act']})", va="center", fontsize=7.4, fontweight="bold" if c["rojo_xf"] else "normal", color=C_RED_DK if c["rojo_xf"] else C_MUTED)
    ax.set_yticks(ry); ax.set_yticklabels([c["short"] for c in csr], fontsize=8.2, fontweight="bold"); ax.set_xlim(0, 24); clean_ax(ax, "x")
    ax.set_title(f"Incidencia Promedio Final Rojo (x̄F < {fmt_grade(p['red_max'])})", fontsize=10, fontweight="bold", color=C_NAVY, loc="left", pad=10)
    c3c = os.path.join(chart_work_dir, "c3c.png")
    fig.savefig(c3c, dpi=240, bbox_inches="tight", facecolor="white"); plt.close(fig)

    # Assemble 3-page PDF
    out_pdf = os.path.join(out_dir, f"Informe Visual Síntesis y Rendimiento {m_ctx['safe_subj']} {m_ctx['year']}.pdf")
    pw, ph = letter
    m = 1.2 * cm
    uw = pw - 2 * m
    gap = 0.32 * cm
    cv = canvas.Canvas(out_pdf, pagesize=letter)

    def banner(k, ti, sub):
        top = ph - 1.0 * cm
        bh = 2.0 * cm
        cv.setFillColor(colors.HexColor(C_NAVY))
        cv.roundRect(m, top - bh, uw, bh, 5, stroke=0, fill=1)
        cv.setFillColor(colors.HexColor("#CBD5E1")); cv.setFont("Calibri-Bold", 8); cv.drawString(m + 0.45 * cm, top - 0.5 * cm, k)
        cv.setFillColor(colors.white); cv.setFont("Calibri-Bold", 14.2); cv.drawString(m + 0.45 * cm, top - 1.12 * cm, ti)
        cv.setFillColor(colors.HexColor("#E2E8F0")); cv.setFont("Calibri", 8.4); cv.drawString(m + 0.45 * cm, top - 1.66 * cm, sub)
        return top - bh

    def card(x, y, w, h, img):
        cv.setFillColor(colors.white); cv.setStrokeColor(colors.HexColor("#E2E8F0")); cv.setLineWidth(0.7)
        cv.roundRect(x, y, w, h, 5, stroke=1, fill=1)
        cv.drawImage(img, x + 0.2 * cm, y + 0.2 * cm, width=w - 0.4 * cm, height=h - 0.4 * cm, preserveAspectRatio=True, anchor="c", mask="auto")

    def ftr(pn):
        cv.setStrokeColor(colors.HexColor(C_GRID)); cv.line(m, 1.15 * cm, pw - m, 1.15 * cm)
        cv.setFillColor(colors.HexColor(C_MUTED)); cv.setFont("Calibri", 8)
        cv.drawString(m, 0.78 * cm, f"{m_ctx['school']} · Informe Visual {m_ctx['subject']} {m_ctx['year']} · {m_ctx['teacher_line']}")
        cv.drawRightString(pw - m, 0.78 * cm, f"Página {pn} de 3")

    # P1
    y = banner(f"{m_ctx['school_u']} · {m_ctx['subject_u']} · AÑO {m_ctx['year']}", "Panorama Visual: Eximición, Notas Pendientes y Rendimiento", f"{m_ctx['periodo']}  |  {m_ctx['teacher_line']}  |  Fuente: Lirmi ({date_str})")
    r1h = 8.8 * cm; wl = uw * 0.515; wr = uw - wl - gap
    yr1 = y - 0.4 * cm - r1h
    card(m, yr1, wl, r1h, c1a); card(m + wl + gap, yr1, wr, r1h, c1b)
    card(m, 1.45 * cm, uw, yr1 - 1.8 * cm, c1c)
    ftr(1); cv.showPage()

    # P2
    y = banner(f"{m_ctx['school_u']} · ANÁLISIS POR CURSO", "Tasa de Eximición y Evolución de Promedios", f"Eximidos: {t['ex']} ({fmt_pct(t['ex_pct'])})  |  Rinden Síntesis: {t['rinden']} ({fmt_pct(t['rinden_pct'])})  |  Lirmi ({date_str})")
    th = 9.5 * cm; yt = y - 0.35 * cm - th
    card(m, yt, uw, th, c2a)
    wl2 = uw * 0.52; wr2 = uw - wl2 - gap
    card(m, 1.45 * cm, wl2, yt - 1.8 * cm, c2b); card(m + wl2 + gap, 1.45 * cm, wr2, yt - 1.8 * cm, c2c)
    ftr(2); cv.showPage()

    # P3
    y = banner(f"{m_ctx['school_u']} · CIERRE Y ALERTA TEMPRANA", "Evaluaciones Pendientes y Promedios Finales Rojos", f"Pendientes: {t['pend_students']} est. ({t['missing_grades']} notas)  |  Rojos x̄F < {fmt_grade(p['red_max'])}: {t['rojo']}  |  Lirmi ({date_str})")
    p3t = 9.3 * cm; yp3 = y - 0.35 * cm - p3t; wl3 = uw * 0.54; wr3 = uw - wl3 - gap
    card(m, yp3, wl3, p3t, c3a); card(m + wl3 + gap, yp3, wr3, p3t, c3b)
    card(m, 1.45 * cm, uw, yp3 - 1.8 * cm, c3c)
    ftr(3); cv.showPage()
    cv.save()
    return out_pdf


def generate_reports(eval_data, targets, out_dir, data_dir):
    os.makedirs(out_dir, exist_ok=True)
    lo_profile = os.path.join(data_dir, "lo_profile")
    charts_dir = os.path.join(data_dir, "charts_tmp")
    generated = []

    if "all" in targets or "eximidos" in targets:
        dx = generate_eximidos_docx(eval_data, out_dir)
        generated.append(dx)
        pf = convert_to_pdf(dx, out_dir, lo_profile)
        if pf:
            generated.append(pf)

    if "all" in targets or "clean_list" in targets:
        dx = generate_clean_list_docx(eval_data, out_dir)
        generated.append(dx)
        pf = convert_to_pdf(dx, out_dir, lo_profile)
        if pf:
            generated.append(pf)

    if "all" in targets or "pendientes" in targets:
        dx = generate_pending_docx(eval_data, out_dir)
        generated.append(dx)
        pf = convert_to_pdf(dx, out_dir, lo_profile)
        if pf:
            generated.append(pf)

    if "all" in targets or "rojos" in targets:
        dx = generate_rojos_docx(eval_data, out_dir)
        generated.append(dx)
        pf = convert_to_pdf(dx, out_dir, lo_profile)
        if pf:
            generated.append(pf)

    if "all" in targets or "visual" in targets:
        vp = generate_visual_pdf(eval_data, out_dir, charts_dir)
        generated.append(vp)

    return generated
