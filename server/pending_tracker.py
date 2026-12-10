"""Persistent per-evaluation pending-grades tracker with Lirmi auto-reconciliation."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import engine

BACKUP_FORMAT = "centro-lirmi-pending-backup"


def _tracker_path(data_dir: str) -> str:
    return os.path.join(data_dir, "pending_tracker.json")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def make_record_key(course_name: str, student_name: str, eval_name: str) -> str:
    return f"{engine.norm_name(course_name)}::{engine.norm_name(student_name)}::{engine.norm_name(eval_name)}"


def load_tracker_store(data_dir: str) -> dict:
    p = _tracker_path(data_dir)
    if not os.path.isfile(p):
        return {"format": BACKUP_FORMAT, "version": 1, "records": {}}
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    if "records" not in data or not isinstance(data["records"], dict):
        data["records"] = {}
    return data


def save_tracker_store(data_dir: str, store: dict) -> None:
    os.makedirs(data_dir, exist_ok=True)
    store["format"] = BACKUP_FORMAT
    store["version"] = 1
    store["updated_at"] = _now_iso()
    with open(_tracker_path(data_dir), "w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, indent=2)


def _round_cl(val: float) -> float:
    return round(val + 1e-9, 1)


def reconcile_and_build_view(
    data_dir: str,
    eval_data: dict,
    payload: dict | None = None,
) -> dict:
    """Reconcile saved tracker records against current Lirmi data and return enriched rows + counts."""
    store = load_tracker_store(data_dir)
    records: dict = store["records"]
    changed = False
    now_iso = _now_iso()

    if payload is None:
        payload = engine.load_dataset(data_dir)

    p = eval_data["params"]
    general_min = float(p["general_min"])
    pie_min = float(p["pie_min"])
    red_max = float(p["red_max"])

    # Index active and withdrawn students from raw payload for grade lookup
    raw_by_course = {c["course"]["name"]: c for c in payload.get("courses", [])}
    seen_active_keys = set()
    eval_course_map = {c["name"]: c for c in eval_data.get("courses", [])}

    # Build quick lookup of current Lirmi grades per (course, norm_name)
    student_lookup: dict[tuple[str, str], dict] = {}
    for c_eval in eval_data.get("courses", []):
        cname = c_eval["name"]
        c_short = c_eval["short"]
        calif_headers = c_eval.get("calif_headers", [])
        for s in c_eval.get("students", []):
            sn = engine.norm_name(s["nombre"])
            student_lookup[(cname, sn)] = {
                "course_name": cname,
                "course_short": c_short,
                "course_idx": c_eval["idx"],
                "calif_headers": calif_headers,
                "synthesis_col": c_eval.get("synthesis_col"),
                "student": s,
            }
            for ev_name in s.get("missing", []):
                rkey = make_record_key(cname, s["nombre"], ev_name)
                seen_active_keys.add(rkey)
                rec = records.get(rkey)
                if rec is None:
                    records[rkey] = {
                        "key": rkey,
                        "course_name": cname,
                        "course_short": c_short,
                        "course_idx": c_eval["idx"],
                        "n_lista": s["n_lista"],
                        "nombre": s["nombre"],
                        "pie": bool(s["pie"]),
                        "eval_name": ev_name,
                        "status": "pendiente",
                        "tentative_grade": None,
                        "lirmi_grade": None,
                        "date": "",
                        "notes": "",
                        "withdrawn": False,
                        "updated_at": now_iso,
                    }
                    changed = True
                else:
                    # Refresh metadata; if previously marked registrada but now empty again in Lirmi, revert to pendiente
                    rec["n_lista"] = s["n_lista"]
                    rec["nombre"] = s["nombre"]
                    rec["pie"] = bool(s["pie"])
                    rec["course_short"] = c_short
                    rec["course_idx"] = c_eval["idx"]
                    rec["withdrawn"] = False
                    rec["exempted"] = False
                    if rec.get("status") == "registrada":
                        rec["status"] = "pendiente"
                        rec["lirmi_grade"] = None
                        rec["updated_at"] = now_iso
                        changed = True

    # Check existing records that are no longer in missing[] (either graded in Lirmi or withdrawn)
    for rkey, rec in list(records.items()):
        if rkey in seen_active_keys:
            continue
        cname = rec.get("course_name", "")
        sn = engine.norm_name(rec.get("nombre", ""))
        ev_name = rec.get("eval_name", "")
        found_active = student_lookup.get((cname, sn))
        if found_active:
            g = found_active["student"]["grades"].get(ev_name)
            if g is not None:
                if rec.get("status") != "registrada" or rec.get("lirmi_grade") != g or rec.get("exempted"):
                    rec["status"] = "registrada"
                    rec["lirmi_grade"] = g
                    rec["withdrawn"] = False
                    rec["exempted"] = False
                    rec["resolved_at"] = rec.get("resolved_at") or now_iso
                    rec["updated_at"] = now_iso
                    changed = True
            elif ev_name == found_active.get("synthesis_col") and found_active["student"].get("eximido"):
                if not rec.get("exempted"):
                    rec["exempted"] = True
                    rec["updated_at"] = now_iso
                    changed = True
            elif rec.get("exempted"):
                rec["exempted"] = False
                changed = True
        else:
            # Check if student is withdrawn in raw dataset
            raw_c = raw_by_course.get(cname)
            if raw_c:
                is_ret = any(engine.norm_name(rs["nombre"]) == sn and rs.get("retirado") for rs in raw_c.get("students", []))
                if is_ret and not rec.get("withdrawn"):
                    rec["withdrawn"] = True
                    rec["updated_at"] = now_iso
                    changed = True

    if changed:
        save_tracker_store(data_dir, store)

    # Enrich every non-withdrawn record with registered grades & simulated averages
    rows = []
    unique_pending_students = set()
    cnt_pendiente = cnt_rendida = cnt_registrada = cnt_affect_exim = 0

    for rkey, rec in records.items():
        if rec.get("withdrawn") or rec.get("exempted"):
            continue
        cname = rec.get("course_name", "")
        sn = engine.norm_name(rec.get("nombre", ""))
        ctx = student_lookup.get((cname, sn))
        if not ctx:
            continue
        s = ctx["student"]
        headers = ctx["calif_headers"]
        reg_parts = [f"{h.replace('Calif ', 'N')}: {engine.fmt_grade(s['grades'].get(h))}" for h in headers if s["grades"].get(h) is not None]

        # Build simulated grades using all tentative_grade entries for this student
        sim_grades = dict(s["grades"])
        for h in headers:
            if sim_grades.get(h) is None:
                other_key = make_record_key(cname, s["nombre"], h)
                other_rec = records.get(other_key)
                if other_rec and other_rec.get("status") == "rendida" and other_rec.get("tentative_grade") is not None:
                    sim_grades[h] = float(other_rec["tentative_grade"])

        sim_vals = [float(sim_grades[h]) for h in headers if sim_grades.get(h) is not None]
        sim_all_complete = len(sim_vals) == len(headers) and len(headers) > 0
        sim_x2 = _round_cl(sum(sim_vals) / len(sim_vals)) if sim_vals else s["x2"]
        if s["x1"] is not None and sim_x2 is not None:
            sim_xf = _round_cl((float(s["x1"]) + sim_x2) / 2.0)
        else:
            sim_xf = sim_x2

        thresh = pie_min if s["pie"] else general_min
        sim_reaches_exim = bool(sim_all_complete and sim_x2 is not None and sim_x2 >= thresh)
        sim_exits_red = bool(s["rojo"] and sim_xf is not None and sim_xf >= red_max)

        status = rec.get("status", "pendiente")
        if status == "pendiente":
            cnt_pendiente += 1
            unique_pending_students.add((cname, sn))
        elif status == "rendida":
            cnt_rendida += 1
            unique_pending_students.add((cname, sn))
        elif status == "registrada":
            cnt_registrada += 1

        if status != "registrada" and s["blocked"]:
            cnt_affect_exim += 1

        rows.append({
            "key": rkey,
            "course_idx": ctx["course_idx"],
            "course_name": cname,
            "course_short": ctx["course_short"],
            "n_lista": s["n_lista"],
            "nombre": s["nombre"],
            "pie": bool(s["pie"]),
            "eval_name": rec["eval_name"],
            "status": status,
            "tentative_grade": rec.get("tentative_grade"),
            "lirmi_grade": rec.get("lirmi_grade"),
            "date": rec.get("date", ""),
            "notes": rec.get("notes", ""),
            "updated_at": rec.get("updated_at", ""),
            "registered_summary": " · ".join(reg_parts) if reg_parts else "Sin notas",
            "x1": s["x1"],
            "x2": s["x2"],
            "xf": s["xf"],
            "blocked": bool(s["blocked"]),
            "rojo": bool(s["rojo"]),
            "sim_x2": sim_x2,
            "sim_xf": sim_xf,
            "sim_all_complete": sim_all_complete,
            "sim_reaches_exim": sim_reaches_exim,
            "sim_exits_red": sim_exits_red,
        })

    rows.sort(key=lambda r: (r["course_idx"], r["n_lista"], r["eval_name"]))
    return {
        "counts": {
            "unique_students_active": len(unique_pending_students),
            "pendiente": cnt_pendiente,
            "rendida": cnt_rendida,
            "registrada": cnt_registrada,
            "active_evals": cnt_pendiente + cnt_rendida,
            "affect_exim": cnt_affect_exim,
        },
        "rows": rows,
    }


def update_record(
    data_dir: str,
    record_key: str,
    status: str,
    tentative_grade: float | None = None,
    date: str = "",
    notes: str = "",
) -> dict:
    if status not in ("pendiente", "rendida", "registrada"):
        raise ValueError(f"Estado inválido: {status}")

    grade_val = None
    if tentative_grade is not None and str(tentative_grade).strip() != "":
        g = round(float(tentative_grade), 1)
        if g < 1.0 or g > 7.0:
            raise ValueError("La nota debe estar entre 1,0 y 7,0.")
        grade_val = g

    store = load_tracker_store(data_dir)
    rec = store["records"].get(record_key)
    if not rec:
        raise KeyError(f"Registro no encontrado: {record_key}")

    rec["status"] = status
    rec["tentative_grade"] = grade_val
    rec["date"] = (date or "").strip()
    rec["notes"] = (notes or "").strip()
    rec["updated_at"] = _now_iso()
    save_tracker_store(data_dir, store)
    return rec


def export_backup_payload(data_dir: str) -> dict:
    store = load_tracker_store(data_dir)
    return {
        "format": BACKUP_FORMAT,
        "version": 1,
        "exported_at": _now_iso(),
        "records": store.get("records", {}),
    }


def import_backup_payload(data_dir: str, raw_json_text: str, merge: bool = True) -> dict:
    incoming = json.loads(raw_json_text)
    if incoming.get("format") != BACKUP_FORMAT or not isinstance(incoming.get("records"), dict):
        raise ValueError("El archivo JSON no corresponde a un respaldo válido de Notas Pendientes de Centro Lirmi.")

    store = load_tracker_store(data_dir)
    if not merge:
        store["records"] = incoming["records"]
    else:
        cur = store["records"]
        for k, inc_rec in incoming["records"].items():
            if not isinstance(inc_rec, dict):
                continue
            existing = cur.get(k)
            if not existing:
                cur[k] = inc_rec
            else:
                # Keep whichever record has the newer ISO timestamp
                if str(inc_rec.get("updated_at", "")) >= str(existing.get("updated_at", "")):
                    cur[k] = inc_rec
    save_tracker_store(data_dir, store)
    return store
