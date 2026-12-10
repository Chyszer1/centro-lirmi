"""Orientative RICE 2025 catalog, protocol rules, and optional local record log for Centro Lirmi."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime

STORE_FILENAME = "rice_records.json"

RICE_CATEGORIES = [
    {"id": "positiva", "label": "Positiva (Art. 28)", "tone": "ok"},
    {"id": "leve", "label": "Leve (Art. 32)", "tone": "warn"},
    {"id": "grave", "label": "Grave (Art. 33)", "tone": "bad"},
    {"id": "muy_grave", "label": "Muy Grave (Art. 34)", "tone": "bad"},
    {"id": "citacion", "label": "Citación Apoderado", "tone": "pie"},
    {"id": "entrevista", "label": "Entrevista / Acuerdos", "tone": "pie"},
    {"id": "derivacion", "label": "Derivación Interna", "tone": "warn"},
]

RICE_FORMATIVAS = [
    {"id": "fmt_resp", "label": "Conversación reflexiva sobre responsabilidad y compromiso escolar", "text": "conversación reflexiva sobre responsabilidad y compromiso escolar"},
    {"id": "fmt_habitos", "label": "Acompañamiento breve en sala para retomar actividad y hábitos de trabajo", "text": "acompañamiento en aula para retomar la actividad y fortalecer hábitos de trabajo"},
    {"id": "fmt_grupo", "label": "Diálogo formativo sobre respeto por el aprendizaje del grupo", "text": "diálogo formativo respecto del cuidado del clima de aula y aprendizaje del grupo"},
    {"id": "fmt_tec", "label": "Orientación sobre uso responsable de tecnología en horario escolar", "text": "orientación formativa sobre el uso responsable de dispositivos en horario escolar"},
    {"id": "fmt_puntual", "label": "Conversación sobre puntualidad y organización personal", "text": "conversación formativa sobre puntualidad y organización personal"},
    {"id": "fmt_trato", "label": "Reflexión guiada sobre respeto, empatía y buen trato entre pares", "text": "reflexión guiada sobre respeto, empatía y buen trato entre pares"},
    {"id": "fmt_reinc", "label": "Compromiso escrito y seguimiento formativo semanal", "text": "compromiso formativo escrito y seguimiento en aula"},
    {"id": "fmt_bienes", "label": "Diálogo reflexivo sobre cuidado de bienes comunes y reparación", "text": "diálogo reflexivo sobre cuidado de bienes comunes y reparación"},
    {"id": "fmt_honest", "label": "Orientación valórica sobre honestidad académica y esfuerzo propio", "text": "orientación valórica sobre honestidad académica y valor del esfuerzo personal"},
    {"id": "fmt_socio", "label": "Contención, seguimiento y articulación con equipo formativo", "text": "instancia de escucha, resguardo y articulación con el equipo formativo"},
    {"id": "fmt_fam", "label": "Compromiso conjunto con la familia y metas verificables", "text": "definición de metas concretas de acompañamiento junto a la familia"},
    {"id": "fmt_none", "label": "Sin acción formativa adicional", "text": ""},
]

RICE_CAUSALES = [
    # Positivas (sin acción formativa por regla)
    {"id": "pos_colab", "cat": "positiva", "label": "Colaboración / Trabajo en equipo (Art. 28.a)", "conducta": "colaborar activamente con sus compañeros y mantener una actitud respetuosa durante la clase", "medida": "felicitación verbal y registro positivo", "formativa": ""},
    {"id": "pos_resp", "cat": "positiva", "label": "Responsabilidad y trabajo constante (Art. 28.a / 29)", "conducta": "cumplir responsablemente con sus deberes y trabajar de manera constante en clases", "medida": "registro positivo en LIRMI", "formativa": ""},
    {"id": "pos_conv", "cat": "positiva", "label": "Buen trato y compañerismo (Art. 28)", "conducta": "demostrar buen trato y compañerismo durante la jornada", "medida": "reconocimiento verbal y registro positivo", "formativa": ""},
    # Leves
    {"id": "leve_no_trabaja", "cat": "leve", "label": "No trabaja en clases / sin avance (Art. 32)", "conducta": "no realiza las actividades asignadas durante la clase pese a las indicaciones entregadas", "medida": "orientación individual y llamado de atención verbal", "formativa": "acompañamiento en aula para retomar la actividad y fortalecer hábitos de trabajo"},
    {"id": "leve_deberes", "cat": "leve", "label": "Incumplimiento de deberes / materiales (Art. 32)", "conducta": "se presenta sin materiales o actividad acordada para la clase", "medida": "diálogo formativo y recordatorio de compromiso escolar", "formativa": "conversación reflexiva sobre responsabilidad y compromiso escolar"},
    {"id": "leve_distraccion", "cat": "leve", "label": "Distracción e interrupción en aula (Art. 32)", "conducta": "interrumpe reiteradamente el desarrollo de la clase pese a los llamados de atención", "medida": "amonestación verbal y cambio preventivo de ubicación", "formativa": "diálogo formativo respecto del cuidado del clima de aula y aprendizaje del grupo"},
    {"id": "leve_celular", "cat": "leve", "label": "Uso de celular / dispositivo no autorizado (Art. 32 / 75)", "conducta": "utiliza teléfono celular durante la clase sin autorización", "medida": "solicitud de guardado preventivo según normativa interna (Art. 75)", "formativa": "orientación formativa sobre el uso responsable de dispositivos en horario escolar"},
    {"id": "leve_atraso", "cat": "leve", "label": "Ingreso tardío sin autorización (Art. 32 / 74)", "conducta": "ingresa atrasado a la sala después del inicio de la clase sin pase de Inspectoría", "medida": "registro de atraso y orientación sobre puntualidad", "formativa": "conversación formativa sobre puntualidad y organización personal"},
    {"id": "leve_irresp", "cat": "leve", "label": "Expresión descortés en aula (Art. 32)", "conducta": "emplea expresiones descorteses durante el desarrollo de la actividad escolar", "medida": "diálogo formativo respecto al trato respetuoso", "formativa": "reflexión guiada sobre respeto, empatía y buen trato entre pares"},
    # Graves
    {"id": "grave_reinc", "cat": "grave", "label": "Reincidencia en falta leve (3 veces) (Art. 33)", "conducta": "reitera conducta leve por tercera vez pese a las orientaciones previas", "medida": "registro de reincidencia según Art. 33.a", "formativa": "compromiso formativo escrito y seguimiento en aula"},
    {"id": "grave_trato", "cat": "grave", "label": "Burlas, apodos o trato ofensivo entre pares (Art. 33)", "conducta": "profirió burlas o comentarios ofensivos hacia un compañero", "medida": "diálogo formativo y contención inicial", "formativa": "reflexión guiada sobre respeto, empatía y buen trato entre pares"},
    {"id": "grave_malos_tratos", "cat": "grave", "label": "Malos tratos normalizados como juego (Art. 33)", "conducta": "participó en golpes o empujones entre compañeros normalizados como juego", "medida": "separación preventiva y diálogo formativo", "formativa": "reflexión guiada sobre respeto, empatía y buen trato entre pares"},
    {"id": "grave_dano", "cat": "grave", "label": "Daño o pérdida de material del establecimiento (Art. 33)", "conducta": "ocasionó daño a mobiliario o materiales de uso común del establecimiento", "medida": "registro del hecho", "formativa": "diálogo reflexivo sobre cuidado de bienes comunes y reparación"},
    {"id": "grave_honradez", "cat": "grave", "label": "Falta a la honradez / copia / falsificación (Art. 33)", "conducta": "incurrió en copia o acción contraria a la honradez escolar durante actividad evaluativa", "medida": "retiro de antecedente evaluativo", "formativa": "orientación valórica sobre honestidad académica y valor del esfuerzo personal"},
    # Muy graves
    {"id": "mgrave_violencia", "cat": "muy_grave", "label": "Agresión física o amenaza grave (Art. 34 / 49)", "conducta": "protagonizó agresión física o amenaza directa hacia otro integrante de la comunidad", "medida": "separación preventiva y primeros auxilios de ser necesario", "formativa": "instancia de escucha, resguardo y articulación con el equipo formativo"},
    {"id": "mgrave_acoso", "cat": "muy_grave", "label": "Posible acoso / hostigamiento / ciberbullying (Art. 34 / 49 / 57)", "conducta": "hostigamiento reiterado o difusión ofensiva presencial o digital hacia un compañero", "medida": "resguardo preventivo y preservación de evidencias", "formativa": "instancia de escucha, resguardo y articulación con el equipo formativo"},
    {"id": "mgrave_sustancias", "cat": "muy_grave", "label": "Porte / sospecha de alcohol o drogas (Art. 34 / 69-70)", "conducta": "presencia o sospecha fundada vinculada a alcohol u otras sustancias prohibidas", "medida": "resguardo preventivo inicial", "formativa": "instancia de escucha, resguardo y articulación con el equipo formativo"},
    # Citación / Entrevista / Derivación
    {"id": "cit_conv", "cat": "citacion", "label": "Citación por dos anotaciones / convivencia (Art. 32.a)", "conducta": "la acumulación de anotaciones en su hoja de vida y la toma de acuerdos formativos", "medida": "citar apoderado para entrevista presencial", "formativa": "definición de metas concretas de acompañamiento junto a la familia"},
    {"id": "cit_rend", "cat": "citacion", "label": "Citación por rendimiento / evaluaciones pendientes", "conducta": "su situación académica actual y el calendario de evaluaciones pendientes", "medida": "entrevista con apoderado", "formativa": "definición de metas concretas de acompañamiento junto a la familia"},
    {"id": "ent_acuerdos", "cat": "entrevista", "label": "Toma de acuerdos con apoderado", "conducta": "los antecedentes recientes de aula y los compromisos de acompañamiento", "medida": "compromiso de seguimiento conjunto con fecha de revisión", "formativa": "definición de metas concretas de acompañamiento junto a la familia"},
    {"id": "der_conv", "cat": "derivacion", "label": "Derivación a Convivencia / Inspectoría / PIE / Dirección", "conducta": "situación observada que requiere evaluación del equipo institucional", "medida": "derivación interna con resguardo inicial", "formativa": "instancia de escucha, resguardo y articulación con el equipo formativo"},
]

RICE_PROTOCOLS = [
    {
        "id": "proto_suicidio",
        "title": "Riesgo suicida o autolesión (Art. 79 y 79.a)",
        "severity": "critical",
        "keywords": ["suicid", "autolesi", "cortarse", "matarse", "morir", "despedida", "desesperanza", "ideación", "quitarse la vida"],
        "guidance": "Prioridad máxima: no dejar sola a la persona, informar de inmediato a Dirección, Convivencia Escolar y apoderado según protocolo, activar redes de emergencia y resguardar estricta confidencialidad.",
    },
    {
        "id": "proto_sexual",
        "title": "Connotación o agresión sexual (Arts. 58–64 y 77)",
        "severity": "critical",
        "keywords": ["sexual", "abuso", "tocaci", "íntim", "intimo", "íntima", "acoso sexual", "gestos sexuados", "contenido íntimo", "nude"],
        "guidance": "No investigar ni hacer preguntas sugestivas; registrar lo textual e indispensable, resguardar al estudiante e informar de inmediato a Dirección y Convivencia Escolar (evaluar deber de denuncia).",
    },
    {
        "id": "proto_vulneracion",
        "title": "Vulneración de derechos / maltrato infantil (Art. 48)",
        "severity": "critical",
        "keywords": ["vulneraci", "maltrato infantil", "abandono", "negligencia", "golpe en casa", "moret", "derechos nna", "violencia intrafamiliar"],
        "guidance": "Registrar hechos objetivamente sin interrogar, resguardar al estudiante, informar de inmediato a Dirección / Convivencia Escolar y revisar deber de denuncia o derivación.",
    },
    {
        "id": "proto_drogas",
        "title": "Drogas y alcohol (Arts. 69–70)",
        "severity": "critical",
        "keywords": ["droga", "alcohol", "marihuana", "vaper", "ebrio", "ebriedad", "sustancia", "tráfico", "trafico", "cigarro"],
        "guidance": "Falta muy grave según RICE. Activar medidas de resguardo e informar de inmediato a Dirección y Convivencia Escolar para activar protocolo específico.",
    },
    {
        "id": "proto_ciber",
        "title": "Ciberbullying / hostigamiento digital (Art. 57)",
        "severity": "high",
        "keywords": ["ciber", "whatsapp", "instagram", "tiktok", "redes sociales", "funa", "chat", "captura", "difusión", "difusion", "meme ofensivo", "foto sin consentimiento"],
        "guidance": "Preservar evidencias sin reenviar ni difundir (capturas, URLs, fechas), evitar revictimización e informar a Convivencia Escolar y Dirección (plazo levantamiento protocolo: 20 días / violencia 15 días hábiles).",
    },
    {
        "id": "proto_violencia",
        "title": "Maltrato, acoso escolar o violencia (Art. 49)",
        "severity": "high",
        "keywords": ["acoso", "bullying", "amenaza", "golpe", "agresi", "pelea", "humillaci", "discriminaci", "hostigamiento", "puñetazo", "patada"],
        "guidance": "Revisar reiteración, intencionalidad y asimetría de poder. Si existe abuso de poder o fuerza ilegítima, NO proponer mediación; derivar a Convivencia / Dirección (levantamiento máx. 15 días hábiles; pronunciamiento máx. 5 días hábiles).",
    },
    {
        "id": "proto_accidente",
        "title": "Accidente escolar o lesión (Art. 71)",
        "severity": "high",
        "keywords": ["accidente", "caída", "caida", "lesión", "lesion", "sangre", "herida", "fractura", "desmayo", "enfermería", "enfermeria"],
        "guidance": "Activar protocolo de accidente escolar: primeros auxilios, registrar hora/lugar/adulto responsable, avisar al apoderado y evaluar derivación médica.",
    },
    {
        "id": "proto_dec",
        "title": "DEC: desregulación emocional y conductual (Art. 76)",
        "severity": "high",
        "keywords": ["dec", "desregulaci", "crisis emocional", "contención", "contencion", "llanto intenso", "desborde"],
        "guidance": "Documentar en bitácora de incidencias, evaluar si requiere protocolo de accidente escolar paralelo y realizar seguimiento dentro de 5 días hábiles junto a Convivencia Escolar y PIE.",
    },
    {
        "id": "proto_tea",
        "title": "Estudiante TEA / apoyos específicos (Art. 78)",
        "severity": "medium",
        "keywords": ["tea", "espectro autista", "pie", "sobrecarga sensorial", "cambio de rutina", "apoyo específico"],
        "guidance": "Coordinar con PIE y Convivencia Escolar; evaluar desencadenantes ambientales o ajustes antes de medidas disciplinarias automáticas.",
    },
    {
        "id": "proto_celular",
        "title": "Uso de celular / grabación (Art. 32 y 75)",
        "severity": "info",
        "keywords": ["celular", "teléfono", "telefono", "tablet", "grabó", "grabo"],
        "guidance": "Por uso no autorizado en clase aplica falta leve con eventual retención para retiro por apoderado al finalizar la jornada (Art. 75). Si hubo grabación o difusión sin consentimiento, escalar a falta muy grave / Art. 57.",
    },
    {
        "id": "proto_atraso",
        "title": "Atrasos e ingreso tardío (Art. 74)",
        "severity": "info",
        "keywords": ["atraso", "tardío", "tardio", "llegó tarde", "llego tarde"],
        "guidance": "Coordinar registro con Inspectoría según protocolo de atrasos; la reiteración puede escalar conforme al historial.",
    },
]

RICE_RULES_REFERENCE = [
    {"art": "Art. 27–29", "title": "Prevención y observaciones positivas", "summary": "Sensibilización, seguimiento y anotaciones positivas en LIRMI por respeto, colaboración, responsabilidad, compañerismo o esfuerzo."},
    {"art": "Art. 30", "title": "Criterios de graduación", "summary": "Nivel etario (NT1-NT2 / 1°-4° / 5°-8°), intencionalidad (casual, premeditada, reincidente), asimetría/abuso de poder y daño."},
    {"art": "Art. 32 y 32.a", "title": "Faltas leves y flujo correlativo", "summary": "Sin daño físico ni psicológico (1ª vez): amonestación verbal/escrita -> LIRMI -> con 2 anotaciones, citación a apoderado con acuerdos y advertencia de suspensión."},
    {"art": "Art. 33 y 33.a", "title": "Faltas graves", "summary": "3 leves reiteradas, falta a honradez, burlas/trato ofensivo, malos tratos como juego, daño material. Profesor Jefe + Inspectoría: citación, eventual suspensión 2 días, retorno con diálogo/UTP."},
    {"art": "Art. 34", "title": "Faltas muy graves", "summary": "Atentan gravemente contra integridad física/psicológica, seguridad o bien común. Resguardo inmediato y derivación a Inspectoría / Convivencia / Dirección."},
    {"art": "Art. 47–49", "title": "Protocolos iniciales y violencia/acoso", "summary": "Máx. 20 días para determinar protocolo (Art. 47). Violencia/acoso (Art. 49): máx. 15 días hábiles levantamiento + 5 días hábiles resolución Dirección."},
    {"art": "Art. 57–64", "title": "Ciberbullying y hechos sexuales", "summary": "Preservar evidencias sin difundir, resguardo inmediato, sin interrogatorios sugestivos; derivación directa a Dirección y Convivencia."},
    {"art": "Art. 71, 75, 76, 78, 79", "title": "Accidente, celular, DEC, TEA y riesgo suicida", "summary": "Celular retenido entrega apoderado al final de jornada (Art. 75). DEC seguimiento 5 días hábiles (Art. 76). TEA coordinar con PIE (Art. 78). Riesgo suicida prioridad máxima (Art. 79)."},
]


def get_catalog() -> dict:
    return {
        "categories": RICE_CATEGORIES,
        "causales": RICE_CAUSALES,
        "formativas": RICE_FORMATIVAS,
        "protocols": RICE_PROTOCOLS,
        "rules": RICE_RULES_REFERENCE,
    }


def _store_path(data_dir: str) -> str:
    return os.path.join(data_dir, STORE_FILENAME)


def load_records(data_dir: str) -> list[dict]:
    path = _store_path(data_dir)
    if not os.path.isfile(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("records"), list):
            return data["records"]
    except Exception:
        pass
    return []


def _save_records(data_dir: str, records: list[dict]) -> None:
    os.makedirs(data_dir, exist_ok=True)
    path = _store_path(data_dir)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "records": records}, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def save_record(data_dir: str, record: dict) -> list[dict]:
    records = load_records(data_dir)
    now = datetime.now().strftime("%d-%m-%Y %H:%M")
    rid = (record.get("id") or "").strip() or uuid.uuid4().hex[:10]
    item = {
        "id": rid,
        "created_at": record.get("created_at") or now,
        "updated_at": now,
        "category": str(record.get("category") or "leve"),
        "course": str(record.get("course") or ""),
        "student_label": str(record.get("student_label") or ""),
        "causal_label": str(record.get("causal_label") or ""),
        "date": str(record.get("date") or ""),
        "place": str(record.get("place") or ""),
        "text": str(record.get("text") or ""),
        "protocols": list(record.get("protocols") or []),
        "status": str(record.get("status") or "Borrador"),
    }
    idx = next((i for i, r in enumerate(records) if r.get("id") == rid), None)
    if idx is not None:
        records[idx] = item
    else:
        records.insert(0, item)
    _save_records(data_dir, records[:100])
    return load_records(data_dir)


def delete_record(data_dir: str, record_id: str) -> list[dict]:
    records = [r for r in load_records(data_dir) if r.get("id") != record_id]
    _save_records(data_dir, records)
    return records
