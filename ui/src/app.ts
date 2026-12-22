import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";
import { z } from "zod";

interface StudentRow {
  n_lista: number;
  nombre: string;
  pie: boolean;
  x1: number | null;
  grades: Record<string, number | null>;
  missing: string[];
  x2: number | null;
  xf: number | null;
  eximido: boolean;
  blocked: boolean;
  rojo: boolean;
  criterio: string;
}

interface CourseView {
  idx: number;
  name: string;
  short: string;
  calif_headers: string[];
  act: number;
  ret: number;
  ex_tot: number;
  ex_gen: number;
  ex_pie_high: number;
  ex_pie_low: number;
  ex_pie_tot: number;
  rinden: number;
  pend_exim: number;
  pend_all: number;
  missing_grades: number;
  rojo_xf: number;
  rojo_and_pend: number;
  rinden_ok: number;
  avg_x1: number;
  avg_x2: number;
  avg_xf: number;
  bands: Record<string, number>;
  students: StudentRow[];
}

interface FileEntry {
  name: string;
  path: string;
  uri: string;
  ext: string;
  size_kb: number;
}

interface SintesisPayload {
  updated_at: string | null;
  school_name?: string;
  teacher_name?: string;
  subject?: string;
  periodo?: string;
  out_dir: string;
  params: {
    general_min: number;
    pie_min: number;
    red_max: number;
    require_complete: boolean;
  };
  totals: {
    courses: number;
    act: number;
    ret: number;
    ex: number;
    ex_pct: number;
    rinden: number;
    rinden_pct: number;
    pend_students: number;
    missing_grades: number;
    pend_exim: number;
    rojo: number;
    rojo_pct: number;
  };
  pie: { act: number; ex: number; pend: number; rojo: number };
  gen: { act: number; ex: number; pend: number; rojo: number };
  calif_missing: Record<string, number>;
  xf_bands: Record<string, number>;
  courses: CourseView[];
  existing_files?: FileEntry[];
}

interface MonitoreoBandStudent {
  n_lista: number;
  nombre: string;
  grade: number | null;
}

interface MonitoreoEval {
  index: number;
  name: string;
  is_summary?: boolean;
  is_synthesis?: boolean;
  graded_count: number;
  active_students: number;
  expected_count?: number;
  exempted_count?: number;
  exempted_students?: MonitoreoBandStudent[];
  average: number | null;
  counts: {
    adecuado: number;
    elemental: number;
    insuficiente: number;
    sin_nota: number;
  };
  students_by_band: {
    adecuado: MonitoreoBandStudent[];
    elemental: MonitoreoBandStudent[];
    insuficiente: MonitoreoBandStudent[];
    sin_nota: MonitoreoBandStudent[];
  };
  oa_indicador: string;
  plan_remedial: string;
}

interface MonitoreoAnnualCol {
  key: string;
  name: string;
  mode: "auto" | "manual";
  is_synthesis: boolean;
  graded_count: number;
  active_students: number;
  expected_count?: number;
  exempted_count?: number;
  exempted_students?: MonitoreoBandStudent[];
  average: number | null;
  counts: {
    adecuado: number;
    elemental: number;
    insuficiente: number;
    sin_nota: number;
  };
  students_by_band: {
    adecuado: MonitoreoBandStudent[];
    elemental: MonitoreoBandStudent[];
    insuficiente: MonitoreoBandStudent[];
    sin_nota: MonitoreoBandStudent[];
  };
  oa_indicador: string;
  plan_remedial: string;
  manual_fields: Record<string, string> | null;
}

interface MonitoreoAnnualData {
  promedio_final_curso: number | null;
  unidad_0_objetivos: string;
  include_diagnostico: boolean;
  include_unidad_0: boolean;
  sem1_imported: {
    source_path: string;
    curso: string;
    asignatura: string;
    periodo: string;
    calif_headers: string[];
    synthesis_col: string | null;
  } | null;
  columns: MonitoreoAnnualCol[];
}

interface MonitoreoCourse {
  key: string;
  is_custom: boolean;
  curso: string;
  asignatura: string;
  profesor: string;
  periodo: string;
  fecha: string;
  active_students: number;
  withdrawn_students_count: number;
  total_students: number;
  students_roster: { n_lista: number; nombre: string; retirado: boolean }[];
  evaluations: MonitoreoEval[];
  annual?: MonitoreoAnnualData;
}

interface MonitoreosPayload {
  courses: MonitoreoCourse[];
  default_out_dir: string;
  selected_key?: string;
}

interface PendingRow {
  key: string;
  course_idx: number;
  course_name: string;
  course_short: string;
  n_lista: number;
  nombre: string;
  pie: boolean;
  eval_name: string;
  status: "pendiente" | "rendida" | "registrada";
  tentative_grade: number | null;
  lirmi_grade: number | null;
  date: string;
  notes: string;
  updated_at: string;
  registered_summary: string;
  x1: number | null;
  x2: number | null;
  xf: number | null;
  blocked: boolean;
  rojo: boolean;
  sim_x2: number | null;
  sim_xf: number | null;
  sim_all_complete: boolean;
  sim_reaches_exim: boolean;
  sim_exits_red: boolean;
}

interface PendingTrackerPayload {
  counts: {
    unique_students_active: number;
    pendiente: number;
    rendida: number;
    registrada: number;
    active_evals: number;
    affect_exim: number;
  };
  rows: PendingRow[];
}

interface RiceCategory {
  id: string;
  label: string;
  tone: string;
}

interface RiceCausal {
  id: string;
  cat: string;
  label: string;
  conducta: string;
  medida: string;
  formativa: string;
}

interface RiceFormative {
  id: string;
  label: string;
  text: string;
}

interface RiceProtocol {
  id: string;
  title: string;
  severity: string;
  keywords: string[];
  guidance: string;
}

interface RiceRule {
  art: string;
  title: string;
  summary: string;
}

interface RiceRecord {
  id: string;
  created_at: string;
  updated_at: string;
  category: string;
  course: string;
  student_label: string;
  causal_label: string;
  date: string;
  place: string;
  text: string;
  protocols: string[];
  status: string;
}

interface RicePayload {
  categories: RiceCategory[];
  causales: RiceCausal[];
  formativas?: RiceFormative[];
  protocols: RiceProtocol[];
  rules: RiceRule[];
  records: RiceRecord[];
}

interface RequirementItem {
  id: string;
  label: string;
  installed: boolean;
  required: boolean;
  path: string;
  detail: string;
  impact: string;
  can_install: boolean;
  install_key?: string;
  official_url?: string;
}

interface RequirementsPayload {
  python: string;
  frozen: boolean;
  modules: Record<string, boolean>;
  missing_modules: string[];
  libreoffice: boolean;
  libreoffice_path: string;
  browser: boolean;
  browser_path: string;
  winget: boolean;
  items: RequirementItem[];
}

interface UpdateCheckPayload {
  ok: boolean;
  repo: string;
  current_version: string;
  latest_version: string;
  tag_name?: string;
  update_available: boolean;
  release_notes?: string;
  published_at?: string;
  html_url?: string;
  asset_name?: string;
  asset_url?: string;
  sha256?: string;
  self_update_supported?: boolean;
  has_rollback?: boolean;
  rollback_version?: string;
  message?: string;
}

interface DesktopConfigPayload {
  version: string;
  github_repo: string;
  app_root: string;
  install_dir: string;
  data_dir: string;
  docs_root: string;
  folders: {
    plantillas: string;
    pie: string;
    sintesis: string;
    monitoreos: string;
  };
  cloud_warnings?: Record<string, boolean>;
  profile: {
    school_name: string;
    teacher_name: string;
    updates_repo: string;
  };
  requirements: RequirementsPayload;
  self_update_supported: boolean;
  has_rollback: boolean;
  rollback_version: string;
  last_update_status?: {
    ok: boolean;
    action: string;
    version: string;
    rolled_back?: boolean;
    error?: string;
    timestamp: string;
  } | null;
}

// Consistent 1.75px stroke inline SVG icon library
const ICONS = {
  sliders: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg>`,
  star: `<svg class="fp-ico fp-ico-sm" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 2.5l2.9 6.1 6.7.9-4.9 4.7 1.2 6.7L12 17.7l-5.9 3.2 1.2-6.7-4.9-4.7 6.7-.9L12 2.5z"/></svg>`,
  file: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>`,
  sparkles: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"/><path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z"/></svg>`,
  save: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/></svg>`,
  refresh: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>`,
  mail: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/></svg>`,
  external: `<svg class="fp-ico fp-ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>`,
  check: `<svg class="fp-ico fp-ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>`,
  chevron: `<svg class="fp-ico fp-ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>`,
  folder: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`,
};

const state = {
  data: null as SintesisPayload | null,
  monitoreos: null as MonitoreosPayload | null,
  pendingTracker: null as PendingTrackerPayload | null,
  pendingFilter: "ACTIVE" as "ACTIVE" | "PEND" | "REND" | "REG" | "EXIM",
  pendingSearch: "",
  rice: null as RicePayload | null,
  riceDraft: {
    id: "",
    category: "leve",
    causalId: "leve_no_trabaja",
    courseIdx: "0",
    studentName: "",
    nameMode: "full" as "full" | "initials",
    gender: "auto" as "auto" | "M" | "F",
    date: new Date().toISOString().slice(0, 10),
    place: "Sala de clases",
    conducta: "no realiza las actividades asignadas durante la clase pese a las indicaciones entregadas",
    medida: "orientación individual y llamado de atención verbal",
    formativa: "acompañamiento en aula para retomar la actividad y fortalecer hábitos de trabajo",
    text: "",
    textEdited: false,
    status: "Borrador",
  },
  riceRulesOpen: false,
  riceRulesQuery: "",
  riceLogOpen: false,
  riceLogLimit: 40,
  selectedMonKey: "" as string,
  selectedEvalName: "" as string,
  monDrafts: {} as Record<string, Record<string, { oa_indicador: string; plan_remedial: string }>>,
  monDirty: false,
  monOutDir: "" as string,
  monFormat: "evaluaciones" as "evaluaciones" | "anual",
  selectedAnnualColKey: "" as string,
  monAnnualDrafts: {} as Record<
    string,
    {
      unidad_0_objetivos: string;
      include_diagnostico: boolean;
      include_unidad_0: boolean;
      manual_columns: Record<string, Record<string, string>>;
      notes: Record<string, { oa_indicador: string; plan_remedial: string }>;
    }
  >,
  monGenerated: [] as { name: string; path: string; uri: string }[],
  monBandOpen: null as null | "elemental" | "insuficiente" | "sin_nota" | "eximido",
  showMonTools: false,
  showWithdrawnDrawer: false,
  openPopover: null as null | "rules" | "sync" | "docs",
  activeTab: "principal" as "principal" | "sintesis" | "pendientes" | "monitoreos" | "rice" | "config",
  sintesisView: "panorama" as "panorama" | "nomina",
  outDirDraft: "",
  xlsFolderDraft: "",
  desktopConfig: null as DesktopConfigPayload | null,
  folderDrafts: {
    plantillas: "",
    pie: "",
    sintesis: "",
    monitoreos: "",
  },
  profileDraft: {
    school_name: "",
    teacher_name: "",
    updates_repo: "",
  },
  updateInfo: null as UpdateCheckPayload | null,
  courseFilter: "ALL" as string,
  statusFilter: "ALL" as "ALL" | "EXIM" | "RIND" | "PEND" | "ROJO" | "PIE",
  search: "",
  busy: false,
  toast: "",
  toastTone: "info" as "info" | "ok" | "error",
  caps: {} as Record<string, unknown>,
  lirmiOptions: {
    asignaturas: [] as { id: number; nombre: string }[],
    periodos: [] as { id: number; nombre: string }[],
    loaded: false,
  },
  selectedAsigId: "" as string,
  selectedAsigQuery: "" as string,
  selectedPeriodoId: "" as string,
  selectedPeriodoQuery: "SEGUNDO SEMESTRE" as string,
  params: {
    general_min: 6.3,
    pie_min: 6.0,
    red_max: 4.0,
    require_complete: true,
  },
};

const app = new App({ name: "Centro Lirmi · Ferpalette", version: "1.2.0" }, {});

function fmtGrade(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return v.toFixed(1).replace(".", ",");
}

function fmtPct(v: number): string {
  return `${v.toFixed(1).replace(".", ",")}%`;
}

function esc(s: unknown): string {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function applyTheme(theme?: string) {
  const t = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", t);
  if (theme === "dark" || theme === "light") {
    applyDocumentTheme(theme);
  }
}

let toastTimer: number | undefined;
function showToast(msg: string, tone: "info" | "ok" | "error" = "info") {
  state.toast = msg;
  state.toastTone = tone;
  if (toastTimer) window.clearTimeout(toastTimer);
  const el = document.getElementById("fpToast");
  if (el) {
    el.textContent = msg;
    el.className = `fp-toast is-${tone} ${msg ? "is-visible" : ""}`;
  }
  if (msg) {
    toastTimer = window.setTimeout(() => {
      state.toast = "";
      const cur = document.getElementById("fpToast");
      if (cur) cur.classList.remove("is-visible");
    }, 5200);
  }
}

function syncMonDrafts(mp: MonitoreosPayload) {
  for (const c of mp.courses) {
    if (!state.monDrafts[c.key]) state.monDrafts[c.key] = {};
    for (const ev of c.evaluations) {
      if (!state.monDrafts[c.key][ev.name]) {
        state.monDrafts[c.key][ev.name] = {
          oa_indicador: ev.oa_indicador || "",
          plan_remedial: ev.plan_remedial || "",
        };
      }
    }
    if (c.annual) {
      if (!state.monAnnualDrafts[c.key]) {
        state.monAnnualDrafts[c.key] = {
          unidad_0_objetivos: c.annual.unidad_0_objetivos || "",
          include_diagnostico: c.annual.include_diagnostico !== false,
          include_unidad_0: c.annual.include_unidad_0 !== false,
          manual_columns: {},
          notes: {},
        };
      }
      const ad = state.monAnnualDrafts[c.key];
      if (!ad.unidad_0_objetivos && c.annual.unidad_0_objetivos) {
        ad.unidad_0_objetivos = c.annual.unidad_0_objetivos;
      }
      ad.include_diagnostico = c.annual.include_diagnostico !== false;
      ad.include_unidad_0 = c.annual.include_unidad_0 !== false;
      for (const col of c.annual.columns) {
        if (!ad.notes[col.key]) {
          ad.notes[col.key] = {
            oa_indicador: col.oa_indicador || "",
            plan_remedial: col.plan_remedial || "",
          };
        }
        if (col.manual_fields && !ad.manual_columns[col.key]) {
          ad.manual_columns[col.key] = { ...col.manual_fields };
        }
      }
    }
  }
}

let inFlightFetch: Promise<void> | null = null;
let lastFetchAt = 0;

function applyDesktopConfig(cfg: DesktopConfigPayload) {
  state.desktopConfig = cfg;
  state.folderDrafts = { ...cfg.folders };
  state.profileDraft = {
    school_name: cfg.profile.school_name || "",
    teacher_name: cfg.profile.teacher_name || "",
    updates_repo: cfg.profile.updates_repo || "",
  };
  if (cfg.folders.sintesis) {
    state.outDirDraft = cfg.folders.sintesis;
  }
  if (cfg.folders.monitoreos && !state.monOutDir) {
    state.monOutDir = cfg.folders.monitoreos;
  }
}

function applyDashboardPayload(sc: {
  sintesis?: SintesisPayload;
  monitoreos?: MonitoreosPayload;
  pending_tracker?: PendingTrackerPayload;
  rice?: RicePayload;
  desktop?: DesktopConfigPayload;
}) {
  if (sc.desktop) {
    applyDesktopConfig(sc.desktop);
  }
  if (sc.sintesis) {
    state.data = sc.sintesis;
    if (!state.outDirDraft && state.data.out_dir) {
      state.outDirDraft = state.data.out_dir;
    }
    if (state.data.courses.length && !state.data.courses.some((c) => String(c.idx) === state.riceDraft.courseIdx)) {
      state.riceDraft.courseIdx = String(state.data.courses[0].idx);
    }
  }
  if (sc.monitoreos) {
    state.monitoreos = sc.monitoreos;
    syncMonDrafts(state.monitoreos);
    if (!state.selectedMonKey && state.monitoreos.courses.length) {
      state.selectedMonKey = state.monitoreos.courses[0].key;
    }
    if (!state.monOutDir) {
      state.monOutDir = state.monitoreos.default_out_dir;
    }
  }
  if (sc.pending_tracker) {
    state.pendingTracker = sc.pending_tracker;
  }
  if (sc.rice) {
    state.rice = sc.rice;
  }
}

async function fetchFullData(force = false) {
  if (inFlightFetch) return inFlightFetch;
  if (!force && state.data && Date.now() - lastFetchAt < 1500) return;

  inFlightFetch = (async () => {
    state.busy = true;
    render();
    try {
      const res = await app.callServerTool({
        name: "get_centro_dashboard",
        arguments: { ...state.params },
      });
      if (res?.structuredContent) {
        applyDashboardPayload(res.structuredContent as unknown as {
          sintesis?: SintesisPayload;
          monitoreos?: MonitoreosPayload;
          pending_tracker?: PendingTrackerPayload;
          rice?: RicePayload;
          desktop?: DesktopConfigPayload;
        });
        lastFetchAt = Date.now();
      }
    } catch (err) {
      showToast("Error cargando datos: " + (err instanceof Error ? err.message : String(err)), "error");
    } finally {
      state.busy = false;
      inFlightFetch = null;
      render();
    }
  })();
  return inFlightFetch;
}

async function runGenerate(targets: string[]) {
  const outDir = state.outDirDraft.trim() || state.data?.out_dir;
  state.busy = true;
  showToast("Generando archivos localmente (0 tokens IA)...", "info");
  render();
  try {
    const res = await app.callServerTool({
      name: "generate_sintesis_reports",
      arguments: { targets, out_dir: outDir, ...state.params },
    });
    const sc = res?.structuredContent as { generated?: FileEntry[]; existing_files?: FileEntry[]; out_dir?: string } | undefined;
    if (state.data && sc?.existing_files) {
      state.data.existing_files = sc.existing_files;
    }
    showToast(`Listo: ${sc?.generated?.length ?? 0} archivo(s) generados en ${sc?.out_dir || outDir}.`, "ok");
  } catch (err) {
    showToast("Error al generar: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function runReprocess() {
  const xlsFolder = state.xlsFolderDraft.trim();
  if (!xlsFolder) {
    showToast("Ingresa la ruta de la carpeta con los archivos .xls de Lirmi.", "error");
    return;
  }
  state.busy = true;
  showToast("Reprocesando archivos .xls de Lirmi...", "info");
  render();
  try {
    const res = await app.callServerTool({
      name: "reprocess_xls_folder",
      arguments: { xls_folder: xlsFolder, ...state.params },
    });
    if (res?.structuredContent) {
      state.data = res.structuredContent as unknown as SintesisPayload;
      const dash = await app.callServerTool({ name: "get_centro_dashboard", arguments: { ...state.params } });
      if (dash?.structuredContent) {
        applyDashboardPayload(dash.structuredContent as unknown as {
          sintesis?: SintesisPayload;
          monitoreos?: MonitoreosPayload;
          pending_tracker?: PendingTrackerPayload;
          rice?: RicePayload;
        });
      }
      showToast(`Datos actualizados: ${state.data.totals.courses} cursos y ${state.data.totals.act} activos.`, "ok");
    }
  } catch (err) {
    showToast("Error reprocesando Excel: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function saveMonNotes(mc: MonitoreoCourse, silent = false) {
  const draftMap = state.monDrafts[mc.key] || {};
  const payload: Record<string, { oa_indicador: string; plan_remedial: string }> = {};
  for (const ev of mc.evaluations) {
    payload[ev.name] = draftMap[ev.name] || {
      oa_indicador: ev.oa_indicador || "",
      plan_remedial: ev.plan_remedial || "",
    };
  }
  const res = await app.callServerTool({
    name: "save_monitoreo_notes",
    arguments: { course_key: mc.key, eval_notes: payload },
  });
  if (res?.structuredContent) {
    state.monitoreos = res.structuredContent as unknown as MonitoreosPayload;
    state.monDirty = false;
  }
  if (!silent) {
    showToast(`Notas guardadas para ${mc.curso} (${mc.asignatura}).`, "ok");
    render();
  }
}

async function saveMonAnnual(mc: MonitoreoCourse, silent = false) {
  const ad = state.monAnnualDrafts[mc.key] || {
    unidad_0_objetivos: mc.annual?.unidad_0_objetivos || "",
    include_diagnostico: mc.annual?.include_diagnostico !== false,
    include_unidad_0: mc.annual?.include_unidad_0 !== false,
    manual_columns: {},
    notes: {},
  };
  const evalNotes: Record<string, { oa_indicador: string; plan_remedial: string }> = {};
  for (const col of mc.annual?.columns || []) {
    const n = ad.notes[col.key] || {
      oa_indicador: col.oa_indicador || "",
      plan_remedial: col.plan_remedial || "",
    };
    evalNotes[`anual::${col.key}`] = n;
  }
  const res = await app.callServerTool({
    name: "save_monitoreo_annual",
    arguments: {
      course_key: mc.key,
      unidad_0_objetivos: ad.unidad_0_objetivos || "",
      manual_columns: ad.manual_columns || {},
      eval_notes: evalNotes,
      include_diagnostico: ad.include_diagnostico !== false,
      include_unidad_0: ad.include_unidad_0 !== false,
    },
  });
  if (res?.structuredContent) {
    state.monitoreos = res.structuredContent as unknown as MonitoreosPayload;
    syncMonDrafts(state.monitoreos);
    state.monDirty = false;
  }
  if (!silent) {
    showToast(`Monitoreo anual guardado para ${mc.curso} (${mc.asignatura}).`, "ok");
    render();
  }
}

async function importMonSem1Excel(mc: MonitoreoCourse) {
  const inp = document.getElementById("monSem1ImportInput") as HTMLInputElement | null;
  const xlsPath = inp?.value?.trim();
  if (!xlsPath) {
    showToast("Ingresa la ruta del Excel de 1° Semestre (.xls o .xlsx).", "error");
    return;
  }
  state.busy = true;
  showToast("Importando Excel de 1° Semestre...", "info");
  render();
  try {
    const res = await app.callServerTool({
      name: "import_monitoreo_sem1_excel",
      arguments: {
        course_key: mc.key,
        xls_path: xlsPath,
        general_min: state.params.general_min,
        pie_min: state.params.pie_min,
      },
    });
    if (res?.structuredContent) {
      const mp = res.structuredContent as unknown as MonitoreosPayload;
      state.monitoreos = mp;
      syncMonDrafts(mp);
      showToast("Excel de 1° Semestre cargado para Prueba Síntesis.", "ok");
    }
  } catch (err) {
    showToast("Error importando Excel 1° Semestre: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function setMonSem1Synthesis(mc: MonitoreoCourse, synthesisCol: string) {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({
      name: "set_monitoreo_sem1_synthesis",
      arguments: {
        course_key: mc.key,
        synthesis_col: synthesisCol,
        general_min: state.params.general_min,
        pie_min: state.params.pie_min,
      },
    });
    if (res?.structuredContent) {
      const mp = res.structuredContent as unknown as MonitoreosPayload;
      state.monitoreos = mp;
      showToast(`Síntesis 1° Semestre actualizada (${synthesisCol}).`, "ok");
    }
  } catch (err) {
    showToast("Error cambiando columna 1° Semestre: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function clearMonSem1Excel(mc: MonitoreoCourse) {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({
      name: "clear_monitoreo_sem1_excel",
      arguments: { course_key: mc.key },
    });
    if (res?.structuredContent) {
      const mp = res.structuredContent as unknown as MonitoreosPayload;
      state.monitoreos = mp;
      showToast("Excel de 1° Semestre quitado; puedes ingresar los datos manualmente.", "ok");
    }
  } catch (err) {
    showToast("Error quitando Excel 1° Semestre: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function exportMonitoreo(mc: MonitoreoCourse) {
  const outInp = document.getElementById("monOutDirInput") as HTMLInputElement | null;
  if (outInp?.value?.trim()) state.monOutDir = outInp.value.trim();
  state.busy = true;
  showToast("Guardando notas y exportando Monitoreo DOCX + PDF...", "info");
  render();
  try {
    if (state.monFormat === "anual") {
      await saveMonAnnual(mc, true);
    } else {
      await saveMonNotes(mc, true);
    }
    const res = await app.callServerTool({
      name: "export_monitoreo_docx",
      arguments: {
        course_key: mc.key,
        out_dir: state.monOutDir,
        general_min: state.params.general_min,
        pie_min: state.params.pie_min,
        require_complete: state.params.require_complete,
        template_format: state.monFormat,
      },
    });
    const sc = res?.structuredContent as { generated?: { name: string; path: string; uri: string }[]; out_dir?: string } | undefined;
    state.monGenerated = sc?.generated || [];
    showToast(`Monitoreo exportado (${state.monGenerated.length} archivo/s).`, "ok");
  } catch (err) {
    showToast("Error exportando Monitoreo: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function importMonExcel() {
  const inp = document.getElementById("monImportInput") as HTMLInputElement | null;
  const xlsPath = inp?.value?.trim();
  if (!xlsPath) {
    showToast("Ingresa la ruta de un archivo .xls o .xlsx de Lirmi.", "error");
    return;
  }
  state.busy = true;
  showToast("Importando Excel de Lirmi...", "info");
  render();
  try {
    const res = await app.callServerTool({
      name: "import_monitoreo_excel",
      arguments: { xls_path: xlsPath },
    });
    if (res?.structuredContent) {
      const mp = res.structuredContent as unknown as MonitoreosPayload;
      state.monitoreos = mp;
      syncMonDrafts(mp);
      if (mp.selected_key) {
        state.selectedMonKey = mp.selected_key;
        state.selectedEvalName = "";
      }
      showToast("Excel importado al módulo de Monitoreos.", "ok");
    }
  } catch (err) {
    showToast("Error importando Excel: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function toggleMonSynthesis(courseKey: string, evalName: string, isSynthesis: boolean) {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({
      name: "toggle_monitoreo_synthesis",
      arguments: {
        course_key: courseKey,
        eval_name: evalName,
        is_synthesis: isSynthesis,
        out_dir: state.outDirDraft || state.data?.out_dir,
        ...state.params,
      },
    });
    if (res?.structuredContent) {
      applyDashboardPayload(res.structuredContent as unknown as {
        sintesis?: SintesisPayload;
        monitoreos?: MonitoreosPayload;
        pending_tracker?: PendingTrackerPayload;
      });
      state.monBandOpen = null;
      showToast(
        isSynthesis
          ? `${evalName} marcada como evaluación de Síntesis (eximidos excluidos de pendientes).`
          : `${evalName} restaurada como evaluación regular.`,
        "ok",
      );
    }
  } catch (err) {
    showToast("Error actualizando regla de Síntesis: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function toggleMonWithdrawn(courseKey: string, nLista: number, retirado: boolean) {
  try {
    const res = await app.callServerTool({
      name: "toggle_monitoreo_withdrawn",
      arguments: { course_key: courseKey, n_lista: nLista, retirado },
    });
    if (res?.structuredContent) {
      state.monitoreos = res.structuredContent as unknown as MonitoreosPayload;
      render();
    }
  } catch (err) {
    showToast("Error actualizando retirado: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

async function openFileInPane(uri: string) {
  try {
    type RawRequestFn = (
      request: { method: string; params: Record<string, unknown> },
      resultSchema: z.ZodType<{ isError?: boolean }>,
    ) => Promise<{ isError?: boolean }>;
    const rawRequest = app.request.bind(app) as unknown as RawRequestFn;
    const resp = await rawRequest(
      {
        method: "com.google.antigravity/toggle-aux-pane",
        params: { tabType: "fileView", uri },
      },
      z.object({ isError: z.boolean().optional() }).passthrough(),
    );
    if (resp?.isError) {
      showToast("No se pudo abrir en panel lateral desde esta superficie.", "info");
    }
  } catch {
    showToast("Vista previa lateral no disponible en esta superficie.", "info");
  }
}

async function sendToAgent(text: string) {
  if (!state.caps?.message) {
    showToast("Esta acción requiere abrir Centro Lirmi dentro de una conversación.", "info");
    return;
  }
  try {
    await app.sendMessage({ role: "user", content: [{ type: "text", text }] });
    showToast("Solicitud enviada al chat.", "ok");
  } catch (err) {
    showToast("No se pudo enviar mensaje: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

async function openDesktopFolder(key: string, customPath?: string) {
  try {
    const res = await app.callServerTool({
      name: "open_desktop_folder",
      arguments: { key, custom_path: customPath || "" },
    });
    const sc = res?.structuredContent as { path?: string } | undefined;
    if (sc?.path) {
      showToast(`Carpeta abierta: ${sc.path}`, "ok");
    }
  } catch (err) {
    showToast("No se pudo abrir la carpeta: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

async function browseFolderFor(key: "plantillas" | "pie" | "sintesis" | "monitoreos") {
  try {
    const res = await app.callServerTool({
      name: "choose_desktop_folder",
      arguments: { initial_dir: state.folderDrafts[key] || state.desktopConfig?.docs_root || "" },
    });
    const sc = res?.structuredContent as { path?: string; cancelled?: boolean } | undefined;
    if (sc?.path && !sc.cancelled) {
      state.folderDrafts[key] = sc.path;
      render();
    }
  } catch (err) {
    showToast("Error al abrir selector de carpetas: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

async function saveFoldersConfig() {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({
      name: "save_desktop_folders",
      arguments: { folders: { ...state.folderDrafts } },
    });
    if (res?.structuredContent) {
      applyDesktopConfig(res.structuredContent as unknown as DesktopConfigPayload);
      showToast("Carpetas guardadas en este equipo. Se conservarán al actualizar.", "ok");
    }
  } catch (err) {
    showToast("Error guardando carpetas: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function resetFoldersConfig() {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({
      name: "reset_desktop_folders",
      arguments: {},
    });
    if (res?.structuredContent) {
      applyDesktopConfig(res.structuredContent as unknown as DesktopConfigPayload);
      showToast("Carpetas restauradas a la ubicación local por defecto.", "ok");
    }
  } catch (err) {
    showToast("Error restaurando carpetas: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function saveProfileConfig() {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({
      name: "save_desktop_profile",
      arguments: { ...state.profileDraft },
    });
    if (res?.structuredContent) {
      applyDesktopConfig(res.structuredContent as unknown as DesktopConfigPayload);
      await fetchFullData(true);
      showToast("Perfil local guardado.", "ok");
    }
  } catch (err) {
    showToast("Error guardando perfil: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function checkSystemRequirements() {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({
      name: "check_system_requirements",
      arguments: {},
    });
    if (res?.structuredContent && state.desktopConfig) {
      state.desktopConfig.requirements = res.structuredContent as unknown as RequirementsPayload;
      showToast("Requisitos comprobados.", "ok");
    }
  } catch (err) {
    showToast("Error comprobando requisitos: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function installSystemRequirement(key: string, method: "auto" | "url" = "auto") {
  state.busy = true;
  showToast(method === "url" ? "Abriendo descarga oficial..." : "Iniciando instalación del requisito...", "info");
  render();
  try {
    const res = await app.callServerTool({
      name: "install_system_requirement",
      arguments: { key, method },
    });
    const sc = res?.structuredContent as { ok?: boolean; message?: string; requirements?: RequirementsPayload } | undefined;
    if (sc?.requirements && state.desktopConfig) {
      state.desktopConfig.requirements = sc.requirements;
    }
    showToast(sc?.message || "Proceso finalizado.", sc?.ok ? "ok" : "error");
  } catch (err) {
    showToast("Error instalando requisito: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function checkAppUpdates() {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({
      name: "check_app_updates",
      arguments: {},
    });
    if (res?.structuredContent) {
      state.updateInfo = res.structuredContent as unknown as UpdateCheckPayload;
      showToast(state.updateInfo.message || "Búsqueda de actualizaciones completa.", state.updateInfo.update_available ? "ok" : "info");
    }
  } catch (err) {
    showToast("No se pudo buscar actualizaciones: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function applyAppUpdate() {
  state.busy = true;
  showToast("Descargando, verificando SHA-256 y respaldando datos...", "info");
  render();
  try {
    const res = await app.callServerTool({
      name: "apply_app_update",
      arguments: {},
    });
    const sc = res?.structuredContent as { ok?: boolean; restarting?: boolean; message?: string } | undefined;
    showToast(sc?.message || "Actualización procesada.", sc?.ok ? "ok" : "info");
    if (sc?.restarting) {
      window.setTimeout(() => {
        try {
          window.parent?.postMessage({ type: "centro-lirmi-close-window" }, window.location.origin);
        } catch {}
        try {
          window.close();
        } catch {}
      }, 600);
    }
  } catch (err) {
    showToast("Error al actualizar: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function rollbackAppUpdate() {
  state.busy = true;
  showToast("Restaurando versión anterior sin modificar datos...", "info");
  render();
  try {
    const res = await app.callServerTool({
      name: "rollback_app_update",
      arguments: {},
    });
    const sc = res?.structuredContent as { ok?: boolean; restarting?: boolean; message?: string } | undefined;
    showToast(sc?.message || "Rollback iniciado.", sc?.ok ? "ok" : "info");
    if (sc?.restarting) {
      window.setTimeout(() => {
        try {
          window.parent?.postMessage({ type: "centro-lirmi-close-window" }, window.location.origin);
        } catch {}
        try {
          window.close();
        } catch {}
      }, 600);
    }
  } catch (err) {
    showToast("Error al volver a la versión anterior: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function attachCourseContext() {
  if (!state.caps?.updateModelContext || !state.data) return;
  const d = state.data;
  const c = state.courseFilter === "ALL" ? null : d.courses.find((x) => String(x.idx) === state.courseFilter);
  const summary = c
    ? `Contexto curso ${c.name}: ${c.act} activos, ${c.ex_tot} eximidos, ${c.rinden} rinden síntesis, ${c.pend_all} con nota pendiente, ${c.rojo_xf} con x̄F < ${fmtGrade(d.params.red_max)}.`
    : `Contexto global (${d.updated_at}): ${d.totals.act} activos, ${d.totals.ex} eximidos (${fmtPct(d.totals.ex_pct)}), ${d.totals.rinden} rinden síntesis, ${d.totals.pend_students} pendientes, ${d.totals.rojo} rojos.`;
  await app.updateModelContext({ content: [{ type: "text", text: summary }] });
  showToast("Resumen adjuntado al próximo mensaje del chat.", "ok");
}

async function launchChromeLirmi() {
  state.busy = true;
  showToast("Abriendo Chrome Lirmi...", "info");
  render();
  try {
    const res = await app.callServerTool({ name: "launch_lirmi_cdp", arguments: {} });
    const sc = res?.structuredContent as { status?: string; message?: string } | undefined;
    showToast(sc?.message || "Navegador listo.", sc?.status === "NO_BROWSER" ? "error" : "ok");
  } catch (err) {
    showToast("Error abriendo navegador: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function inspectLirmiOptions(silent = false) {
  state.busy = true;
  if (!silent) showToast("Detectando asignaturas y periodos desde Chrome Lirmi...", "info");
  render();
  try {
    const res = await app.callServerTool({ name: "inspect_lirmi_options", arguments: {} });
    const sc = res?.structuredContent as {
      status?: string;
      message?: string;
      asignaturas?: { id: number; nombre: string }[];
      periodos?: { id: number; nombre: string }[];
      selected_asignatura_id?: number;
      selected_periodo_id?: number;
    } | undefined;
    if (sc?.status === "OK") {
      state.lirmiOptions = {
        asignaturas: sc.asignaturas || [],
        periodos: sc.periodos || [],
        loaded: true,
      };
      if (sc.selected_asignatura_id && !state.selectedAsigId) {
        const match = state.lirmiOptions.asignaturas.find((a) => String(a.id) === String(sc.selected_asignatura_id));
        if (match) {
          state.selectedAsigId = String(match.id);
          state.selectedAsigQuery = match.nombre;
        }
      }
      if (sc.selected_periodo_id && !state.selectedPeriodoId) {
        const pMatch = state.lirmiOptions.periodos.find((p) => String(p.id) === String(sc.selected_periodo_id));
        if (pMatch) {
          state.selectedPeriodoId = String(pMatch.id);
          state.selectedPeriodoQuery = pMatch.nombre;
        }
      }
      showToast(sc.message || `Detectadas ${state.lirmiOptions.asignaturas.length} asignaturas.`, "ok");
    } else {
      showToast(sc?.message || "Abre Chrome Lirmi e inicia sesión para detectar asignaturas.", sc?.status === "AUTH_REQUIRED" ? "info" : "error");
    }
  } catch (err) {
    showToast("Error detectando asignaturas: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function syncFastCdp() {
  state.busy = true;
  const chosenLabel = state.selectedAsigQuery.trim() || state.data?.subject || "asignatura seleccionada";
  showToast(`Sincronizando (${chosenLabel}) vía CDP...`, "info");
  render();
  try {
    const asigIdNum = state.selectedAsigId ? Number(state.selectedAsigId) : undefined;
    const perIdNum = state.selectedPeriodoId ? Number(state.selectedPeriodoId) : undefined;
    const args: Record<string, unknown> = {
      ...state.params,
      asignatura_query: state.selectedAsigQuery.trim() || state.data?.subject || "Inglés",
      periodo_query: state.selectedPeriodoQuery.trim() || "SEGUNDO SEMESTRE",
    };
    if (asigIdNum && !Number.isNaN(asigIdNum)) args.asignatura_id = asigIdNum;
    if (perIdNum && !Number.isNaN(perIdNum)) args.periodo_id = perIdNum;

    const res = await app.callServerTool({
      name: "sync_lirmi_fast_cdp",
      arguments: args,
    });
    const sc = res?.structuredContent as {
      status?: string;
      partial?: boolean;
      message?: string;
      elapsed_sec?: number;
      downloaded?: number;
      expected?: number;
      skipped?: string[];
      failed?: { curso: string; reason: string }[];
      pie_count?: number;
      retirados_count?: number;
      subject?: string;
      asignaturas?: { id: number; nombre: string }[];
      periodos?: { id: number; nombre: string }[];
      sintesis?: SintesisPayload;
      monitoreos?: MonitoreosPayload;
      pending_tracker?: PendingTrackerPayload;
    } | undefined;
    if (sc?.asignaturas?.length) {
      state.lirmiOptions = {
        asignaturas: sc.asignaturas,
        periodos: sc.periodos || state.lirmiOptions.periodos,
        loaded: true,
      };
    }
    if (sc?.status === "OK" && sc.sintesis) {
      state.data = sc.sintesis;
      if (sc.subject && !state.selectedAsigQuery) state.selectedAsigQuery = sc.subject;
      if (sc.monitoreos) {
        state.monitoreos = sc.monitoreos;
        syncMonDrafts(sc.monitoreos);
        if (!state.selectedMonKey && sc.monitoreos.courses.length) {
          state.selectedMonKey = sc.monitoreos.courses[0].key;
        }
      }
      if (sc.pending_tracker) {
        state.pendingTracker = sc.pending_tracker;
      }
      const skipNote = sc.skipped?.length ? ` (${sc.skipped.length} cursos sin esa asignatura)` : "";
      const flagParts: string[] = [];
      if (typeof sc.pie_count === "number") flagParts.push(`${sc.pie_count} PIE`);
      if (typeof sc.retirados_count === "number") flagParts.push(`${sc.retirados_count} retirados`);
      const flagNote = flagParts.length ? ` · ${flagParts.join(" · ")}` : "";
      const prefix = sc.partial ? "Sincronización parcial" : "Sincronizados";
      showToast(
        `${prefix} ${sc.downloaded} cursos${skipNote} en ${sc.elapsed_sec} s${flagNote}.`,
        sc.partial ? "info" : "ok",
      );
    } else {
      showToast(
        sc?.message || "No se pudo sincronizar vía CDP.",
        sc?.status === "AUTH_REQUIRED" ? "info" : "error",
      );
    }
  } catch (err) {
    showToast("Error en sincronización rápida: " + (err instanceof Error ? err.message : String(err)), "error");
  } finally {
    state.busy = false;
    render();
  }
}

async function savePendingRowUpdate(rowKey: string, status: string, gradeStr: string, date: string, notes: string) {
  let g: number | null = null;
  if (gradeStr.trim() !== "") {
    const parsed = parseFloat(gradeStr.replace(",", "."));
    if (Number.isNaN(parsed) || parsed < 1.0 || parsed > 7.0) {
      showToast("La nota tentativa debe estar entre 1,0 y 7,0.", "error");
      return;
    }
    g = Math.round(parsed * 10) / 10;
  }
  try {
    const res = await app.callServerTool({
      name: "update_pending_record",
      arguments: {
        record_key: rowKey,
        status,
        tentative_grade: g,
        date,
        notes,
        ...state.params,
      },
    });
    if (res?.structuredContent) {
      state.pendingTracker = res.structuredContent as unknown as PendingTrackerPayload;
      showToast("Seguimiento guardado.", "ok");
      render();
    }
  } catch (err) {
    showToast("Error guardando seguimiento: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

async function exportPendingBackup() {
  try {
    const res = await app.callServerTool({
      name: "export_pending_backup",
      arguments: { out_dir: state.data?.out_dir },
    });
    const sc = res?.structuredContent as { filename?: string; path?: string; json_text?: string; count?: number } | undefined;
    if (sc?.json_text) {
      const blob = new Blob([sc.json_text], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = sc.filename || "Respaldo_Notas_Pendientes.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast(`Respaldo exportado (${sc.count ?? 0} registros) en ${sc.path}.`, "ok");
    }
  } catch (err) {
    showToast("Error exportando respaldo: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

async function importPendingBackupFile(file: File) {
  try {
    const txt = await file.text();
    const res = await app.callServerTool({
      name: "import_pending_backup",
      arguments: { json_text: txt, merge: true, ...state.params },
    });
    if (res?.structuredContent) {
      state.pendingTracker = res.structuredContent as unknown as PendingTrackerPayload;
      showToast("Respaldo JSON importado y reconciliado con Lirmi.", "ok");
      render();
    }
  } catch (err) {
    showToast("Error importando respaldo JSON: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

function getScopedMetrics(d: SintesisPayload) {
  const c = state.courseFilter === "ALL" ? null : d.courses.find((x) => String(x.idx) === state.courseFilter) || null;
  if (!c) {
    return {
      label: "Establecimiento completo",
      act: d.totals.act,
      ret: d.totals.ret,
      ex: d.totals.ex,
      ex_pct: d.totals.ex_pct,
      rinden: d.totals.rinden,
      rinden_pct: d.totals.rinden_pct,
      pend: d.totals.pend_students,
      missing_grades: d.totals.missing_grades,
      pend_exim: d.totals.pend_exim,
      rojo: d.totals.rojo,
      rojo_pct: d.totals.rojo_pct,
    };
  }
  const act = Math.max(c.act, 1);
  return {
    label: c.name,
    act: c.act,
    ret: c.ret,
    ex: c.ex_tot,
    ex_pct: (c.ex_tot / act) * 100,
    rinden: c.rinden,
    rinden_pct: (c.rinden / act) * 100,
    pend: c.pend_all,
    missing_grades: c.missing_grades,
    pend_exim: c.pend_exim,
    rojo: c.rojo_xf,
    rojo_pct: (c.rojo_xf / act) * 100,
  };
}

function buildDonutSvg(d: SintesisPayload): string {
  const m = getScopedMetrics(d);
  const act = Math.max(m.act, 1);
  const segs = [
    { label: "Eximidos", val: m.ex, color: "var(--fp-success)" },
    { label: "Retenidos Pend.", val: m.pend_exim, color: "var(--fp-yellow)" },
    { label: "Rinden (≥ 4,0)", val: Math.max(0, m.rinden - m.pend_exim - m.rojo), color: "var(--fp-blue)" },
    { label: "Rinden (x̄F < 4,0)", val: m.rojo, color: "var(--fp-coral)" },
  ];
  const r = 45;
  const circ = 2 * Math.PI * r;
  let offset = 0;
  const circles = segs
    .filter((s) => s.val > 0)
    .map((s) => {
      const len = (s.val / act) * circ;
      const el = `<circle cx="60" cy="60" r="${r}" fill="none" stroke="${s.color}" stroke-width="16" stroke-dasharray="${len.toFixed(2)} ${circ.toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 60 60)" />`;
      offset += len;
      return el;
    })
    .join("");

  const legend = segs
    .map(
      (s) => `
      <div class="fp-legend-item">
        <span class="fp-dot" style="background:${s.color}"></span>
        <span class="fp-legend-label">${esc(s.label)}</span>
        <strong class="fp-num">${s.val}</strong>
        <span class="fp-muted fp-num">(${fmtPct((s.val / act) * 100)})</span>
      </div>`,
    )
    .join("");

  return `
    <div class="fp-donut-wrap">
      <svg viewBox="0 0 120 120" class="fp-donut-svg" aria-hidden="true">
        <circle cx="60" cy="60" r="${r}" fill="none" stroke="var(--fp-surface-muted)" stroke-width="16" />
        ${circles}
        <text x="60" y="56" text-anchor="middle" class="fp-donut-pct">${fmtPct(m.ex_pct)}</text>
        <text x="60" y="71" text-anchor="middle" class="fp-donut-sub">Eximidos</text>
      </svg>
      <div class="fp-legend">${legend}</div>
    </div>`;
}

function renderCourseOptions(d: SintesisPayload): string {
  return `
    <option value="ALL" ${state.courseFilter === "ALL" ? "selected" : ""}>Todos los cursos (${d.courses.length})</option>
    ${d.courses.map((c) => `<option value="${c.idx}" ${state.courseFilter === String(c.idx) ? "selected" : ""}>${esc(c.name)} (${c.act})</option>`).join("")}
  `;
}

function renderMonitoreosTab(): string {
  const mp = state.monitoreos;
  if (!mp || !mp.courses.length) {
    return `<section class="fp-panel fp-empty">No hay cursos cargados en Monitoreos. Importa un Excel de Lirmi para comenzar.</section>`;
  }
  const mc = mp.courses.find((c) => c.key === state.selectedMonKey) || mp.courses[0];
  const isAnual = state.monFormat === "anual" && Boolean(mc.annual?.columns?.length);
  if (!isAnual && !mc.evaluations.length) {
    return `<section class="fp-panel fp-empty">Este curso no registra columnas Calif en el Excel.</section>`;
  }
  const canMsg = Boolean(state.caps?.message);
  const formatSwitchHtml = `
    <div class="fp-seg" role="tablist" aria-label="Formato de monitoreo">
      <button type="button" class="fp-seg-btn ${!isAnual ? "is-active" : ""}" data-mon-format="evaluaciones" aria-selected="${!isAnual}">Por evaluaciones</button>
      <button type="button" class="fp-seg-btn ${isAnual ? "is-active" : ""}" data-mon-format="anual" aria-selected="${isAnual}" ${mc.annual?.columns?.length ? "" : "disabled"}>Final de año (Anual)</button>
    </div>`;

  const toolsDrawer = state.showMonTools
    ? `<div id="monToolsDrawer" class="fp-mon-drawer fp-stack">
         <div class="fp-grid-2">
           <label class="fp-field">
             <span>Importar otro .xls / .xlsx de Lirmi (otra asignatura)</span>
             <div class="fp-inline-form">
               <input id="monImportInput" type="text" placeholder="Ruta completa del archivo .xls/.xlsx..." class="fp-input" />
               <button type="button" id="btnImportMon" class="fp-btn" ${state.busy ? "disabled" : ""}>Importar</button>
             </div>
           </label>
           <label class="fp-field">
             <span>Carpeta destino del Monitoreo</span>
             <input id="monOutDirInput" type="text" value="${esc(state.monOutDir)}" class="fp-input" />
           </label>
         </div>
       </div>`
    : "";

  const withdrawnPanel =
    mc.is_custom && state.showWithdrawnDrawer
      ? `<div class="fp-withdrawn-box">
           <div class="fp-panel-title">Marcar retirados/trasladados en ${esc(mc.curso)}</div>
           <div class="fp-withdrawn-grid">
             ${mc.students_roster
               .map(
                 (s) => `
               <label class="fp-withdrawn-item">
                 <input type="checkbox" data-toggle-ret="${s.n_lista}" ${s.retirado ? "checked" : ""} />
                 <span>${s.n_lista}. ${esc(s.nombre)}</span>
               </label>`,
               )
               .join("")}
           </div>
         </div>`
      : "";

  const listTags = (items: MonitoreoBandStudent[], cls: string) =>
    items.length
      ? items.map((s) => `<span class="fp-mini-student ${cls}">${esc(s.nombre)} <strong class="fp-num">${fmtGrade(s.grade)}</strong></span>`).join("")
      : '<span class="fp-muted">Sin estudiantes en esta categoría.</span>';

  const generatedLinks = state.monGenerated.length
    ? `<div class="fp-mon-generated">
         <strong>Exportado:</strong>
         ${state.monGenerated
           .map((f) => `<button type="button" class="fp-btn fp-btn-ghost fp-btn-sm" data-open-uri="${esc(f.uri)}">${ICONS.external} Abrir ${esc(f.name)}</button>`)
           .join("")}
       </div>`
    : "";

  if (isAnual && mc.annual) {
    const annual = mc.annual;
    const cols = annual.columns;
    const selectedCol = cols.find((c) => c.key === state.selectedAnnualColKey) || cols[0];
    state.selectedAnnualColKey = selectedCol.key;
    const ad = state.monAnnualDrafts[mc.key] || {
      unidad_0_objetivos: annual.unidad_0_objetivos || "",
      include_diagnostico: annual.include_diagnostico !== false,
      include_unidad_0: annual.include_unidad_0 !== false,
      manual_columns: {},
      notes: {},
    };
    const showDiag = ad.include_diagnostico !== false;
    const showU0 = ad.include_unidad_0 !== false;
    const colNote = ad.notes[selectedCol.key] || {
      oa_indicador: selectedCol.oa_indicador || "",
      plan_remedial: selectedCol.plan_remedial || "",
    };
    const mf = ad.manual_columns[selectedCol.key] || selectedCol.manual_fields || {};
    const yrMatch = /\b(20\d{2})\b/.exec(mc.periodo || mc.fecha || "");
    const nextYr = yrMatch ? String(Number(yrMatch[1]) + 1) : String(new Date().getFullYear() + 1);

    const annualStrip = cols
      .map((col) => {
        const isSel = col.key === selectedCol.key;
        const mDraft = ad.manual_columns[col.key] || col.manual_fields || {};
        const cAd = col.mode === "manual" ? Number(mDraft.adecuado || 0) : col.counts.adecuado;
        const cEl = col.mode === "manual" ? Number(mDraft.elemental || 0) : col.counts.elemental;
        const cIn = col.mode === "manual" ? Number(mDraft.insuficiente || 0) : col.counts.insuficiente;
        const cSn = col.mode === "manual" ? Number(mDraft.sin_nota || 0) : col.counts.sin_nota;
        const tot = Math.max(cAd + cEl + cIn + cSn, 1);
        const avgLabel = col.mode === "manual" ? mDraft.promedio || "—" : fmtGrade(col.average);
        const hasNotes = Boolean((ad.notes[col.key]?.oa_indicador || "").trim() || (ad.notes[col.key]?.plan_remedial || "").trim());

        return `
          <button type="button" class="fp-mon-pill-card ${isSel ? "is-selected" : ""} ${col.mode === "manual" ? "is-summary" : ""}" data-select-annual-col="${esc(col.key)}" aria-pressed="${isSel}">
            <div class="fp-mon-pill-top">
              <span class="fp-mon-pill-name">${esc(col.name)} <span class="fp-pill ${col.mode === "auto" ? "fp-pill-pie" : ""}">${col.mode === "auto" ? "Auto" : "Manual"}</span></span>
              <span class="fp-num fp-mon-pill-avg">x̄ ${esc(avgLabel)}</span>
            </div>
            <div class="fp-progress-track">
              <div class="fp-progress-ok" style="width:${((cAd / tot) * 100).toFixed(1)}%"></div>
              <div class="fp-progress-warn" style="width:${((cEl / tot) * 100).toFixed(1)}%"></div>
              <div class="fp-progress-bad" style="width:${((cIn / tot) * 100).toFixed(1)}%"></div>
              <div class="fp-progress-sn" style="width:${((cSn / tot) * 100).toFixed(1)}%"></div>
            </div>
            <div class="fp-mon-pill-sub fp-num">
              <span>${col.mode === "auto" ? (col.is_synthesis ? `${col.graded_count}/${col.expected_count ?? col.active_students} rinden` : `${col.graded_count}/${col.active_students} eval.`) : mDraft.matricula || "Ingresar datos"}</span>
              <span>${cIn} insuf.${hasNotes ? " · Guardado" : ""}</span>
            </div>
          </button>`;
      })
      .join("");

    const sem1Box =
      selectedCol.key === "sintesis_1_sem"
        ? `<div class="fp-mon-drawer fp-stack">
             <div class="fp-grid-2">
               <label class="fp-field">
                 <span>Importar Excel Lirmi 1° Semestre (opcional, para cálculo automático de Síntesis 1° Sem.)</span>
                 <div class="fp-inline-form">
                   <input id="monSem1ImportInput" type="text" value="${esc(annual.sem1_imported?.source_path || "")}" placeholder="Ruta del Excel .xls/.xlsx del 1° Semestre..." class="fp-input" />
                   <button type="button" id="btnImportMonSem1" class="fp-btn" ${state.busy ? "disabled" : ""}>Importar 1° Sem.</button>
                 </div>
               </label>
               ${
                 annual.sem1_imported
                   ? `<div class="fp-field">
                        <span>Columna Síntesis en 1° Semestre (${esc(annual.sem1_imported.periodo || "1° Sem.")})</span>
                        <div class="fp-inline-form">
                          <select id="monSem1SynSel" class="fp-select">
                            ${annual.sem1_imported.calif_headers
                              .map((h) => `<option value="${esc(h)}" ${h === annual.sem1_imported?.synthesis_col ? "selected" : ""}>${esc(h)}</option>`)
                              .join("")}
                          </select>
                          <button type="button" id="btnClearMonSem1" class="fp-btn fp-btn-ghost fp-btn-sm" ${state.busy ? "disabled" : ""}>Quitar</button>
                        </div>
                      </div>`
                   : `<div class="fp-field"><span>Modo actual</span><div class="fp-sub">Manual (puedes completar los campos abajo o importar el Excel del 1° Semestre).</div></div>`
               }
             </div>
           </div>`
        : "";

    const bandMetaAnual: Record<"elemental" | "insuficiente" | "sin_nota" | "eximido", { title: string; cls: string; items: MonitoreoBandStudent[] }> = {
      elemental: { title: `Elemental (${selectedCol.counts.elemental})`, cls: "is-warn", items: selectedCol.students_by_band.elemental },
      insuficiente: { title: `Insuficiente (${selectedCol.counts.insuficiente})`, cls: "is-bad", items: selectedCol.students_by_band.insuficiente },
      sin_nota: { title: `Faltó rendir (${selectedCol.counts.sin_nota})`, cls: "is-sn", items: selectedCol.students_by_band.sin_nota },
      eximido: { title: `Eximidos — no rinden Síntesis (${selectedCol.exempted_count ?? 0})`, cls: "is-exim", items: selectedCol.exempted_students || [] },
    };

    const expandedBandAnualHtml =
      selectedCol.mode === "auto" && state.monBandOpen && bandMetaAnual[state.monBandOpen]
        ? `<div class="fp-mon-roster-bands">
             <div class="fp-mon-band-head">
               <span class="fp-roster-lbl">${esc(bandMetaAnual[state.monBandOpen].title)}</span>
               <button type="button" id="btnCloseBandList" class="fp-btn fp-btn-ghost fp-btn-sm">Ocultar lista</button>
             </div>
             <div class="fp-roster-tags">${listTags(bandMetaAnual[state.monBandOpen].items, bandMetaAnual[state.monBandOpen].cls)}</div>
           </div>`
        : "";

    const detailBody =
      selectedCol.mode === "auto"
        ? `<div class="fp-mon-band-grid">
             <div class="fp-band-box is-ok">
               <div class="fp-band-title">Adecuado (5,3–7,0)</div>
               <div class="fp-band-val fp-num">${selectedCol.counts.adecuado}</div>
             </div>
             <button type="button" class="fp-band-box fp-band-btn is-warn ${state.monBandOpen === "elemental" ? "is-active" : ""}" data-toggle-band="elemental" aria-expanded="${state.monBandOpen === "elemental"}">
               <div class="fp-band-title">Elemental (4,2–5,2)</div>
               <div class="fp-band-val fp-num">${selectedCol.counts.elemental} <span class="fp-band-hint">Ver</span></div>
             </button>
             <button type="button" class="fp-band-btn fp-band-box is-bad ${state.monBandOpen === "insuficiente" ? "is-active" : ""}" data-toggle-band="insuficiente" aria-expanded="${state.monBandOpen === "insuficiente"}">
               <div class="fp-band-title">Insuficiente (1,0–4,1)</div>
               <div class="fp-band-val fp-num">${selectedCol.counts.insuficiente} <span class="fp-band-hint">Ver</span></div>
             </button>
             <button type="button" class="fp-band-btn fp-band-box is-sn ${state.monBandOpen === "sin_nota" ? "is-active" : ""}" data-toggle-band="sin_nota" aria-expanded="${state.monBandOpen === "sin_nota"}">
               <div class="fp-band-title">Faltó rendir</div>
               <div class="fp-band-val fp-num">${selectedCol.counts.sin_nota} <span class="fp-band-hint">Ver</span></div>
             </button>
             ${
               selectedCol.is_synthesis
                 ? `<button type="button" class="fp-band-btn fp-band-box is-exim ${state.monBandOpen === "eximido" ? "is-active" : ""}" data-toggle-band="eximido" aria-expanded="${state.monBandOpen === "eximido"}">
                      <div class="fp-band-title">Eximidos (no rinden)</div>
                      <div class="fp-band-val fp-num">${selectedCol.exempted_count ?? 0} <span class="fp-band-hint">Ver</span></div>
                    </button>`
                 : ""
             }
           </div>
           ${expandedBandAnualHtml}`
        : `<div class="fp-stack">
             <div class="fp-grid-2">
               <label class="fp-field">
                 <span>Matrícula (ej. 34/35)</span>
                 <input type="text" class="fp-input" data-anual-manual="matricula" value="${esc(mf.matricula || "")}" placeholder="Ej: 34/34" />
               </label>
               <label class="fp-field">
                 <span>Promedio (ej. 5,3)</span>
                 <input type="text" class="fp-input" data-anual-manual="promedio" value="${esc(mf.promedio || "")}" placeholder="Ej: 5,4" />
               </label>
               ${
                 selectedCol.key === "sintesis_1_sem"
                   ? `<label class="fp-field">
                        <span>Eximidos</span>
                        <input type="text" class="fp-input" data-anual-manual="eximidos" value="${esc(mf.eximidos || "")}" placeholder="Ej: 12" />
                      </label>
                      <label class="fp-field">
                        <span>Rinden</span>
                        <input type="text" class="fp-input" data-anual-manual="rinden" value="${esc(mf.rinden || "")}" placeholder="Ej: 22" />
                      </label>`
                   : ""
               }
             </div>
             <div class="fp-mon-band-grid">
               <label class="fp-field">
                 <span>Cant. Adecuado (5,3–7,0)</span>
                 <input type="number" min="0" class="fp-input" data-anual-manual="adecuado" value="${esc(mf.adecuado || "")}" />
               </label>
               <label class="fp-field">
                 <span>Cant. Elemental (4,2–5,2)</span>
                 <input type="number" min="0" class="fp-input" data-anual-manual="elemental" value="${esc(mf.elemental || "")}" />
               </label>
               <label class="fp-field">
                 <span>Cant. Insuficiente (1,0–4,1)</span>
                 <input type="number" min="0" class="fp-input" data-anual-manual="insuficiente" value="${esc(mf.insuficiente || "")}" />
               </label>
               <label class="fp-field">
                 <span>Cant. Faltó rendir</span>
                 <input type="number" min="0" class="fp-input" data-anual-manual="sin_nota" value="${esc(mf.sin_nota || "")}" />
               </label>
             </div>
             <div class="fp-grid-2">
               <label class="fp-field">
                 <span>Nombres y notas Elemental (uno por línea)</span>
                 <textarea rows="3" class="fp-textarea" data-anual-manual="elemental_nombres" placeholder="Ej: Pérez Juan 4,8">${esc(mf.elemental_nombres || "")}</textarea>
               </label>
               <label class="fp-field">
                 <span>Nombres y notas Insuficiente (uno por línea)</span>
                 <textarea rows="3" class="fp-textarea" data-anual-manual="insuficiente_nombres" placeholder="Ej: Soto Ana 3,5">${esc(mf.insuficiente_nombres || "")}</textarea>
               </label>
             </div>
             <label class="fp-field">
               <span>Faltó rendir — nombres (uno por línea)</span>
               <textarea rows="2" class="fp-textarea" data-anual-manual="sin_nota_nombres" placeholder="Dejar en blanco si rindieron todos...">${esc(mf.sin_nota_nombres || "")}</textarea>
             </label>
           </div>`;

    return `
      <div class="fp-stack">
        <section class="fp-panel fp-stack">
          <div class="fp-toolbar" style="margin-bottom:0">
            <select id="monCourseSel" class="fp-select" aria-label="Curso para Monitoreo" style="flex:1; min-width:220px">
              ${mp.courses
                .map(
                  (c) =>
                    `<option value="${esc(c.key)}" ${c.key === mc.key ? "selected" : ""}>${esc(c.curso)} — ${esc(c.asignatura)} (${c.periodo || "2026"})${c.is_custom ? " [Importado]" : ""}</option>`,
                )
                .join("")}
            </select>
            ${formatSwitchHtml}
            <div class="fp-chip-group">
              ${mc.is_custom ? `<button type="button" id="btnToggleWithdrawn" class="fp-btn fp-btn-sm">${state.showWithdrawnDrawer ? "Ocultar Retirados" : `Retirados (${mc.withdrawn_students_count})`}</button>` : ""}
              <button type="button" id="btnToggleMonTools" class="fp-btn fp-btn-sm ${state.showMonTools ? "is-open" : ""}" aria-expanded="${state.showMonTools}">
                ${ICONS.sliders} Importar / Carpeta
              </button>
            </div>
          </div>

          ${toolsDrawer}
          ${withdrawnPanel}

          <div class="fp-mon-meta">
            <span><strong>Docente:</strong> ${esc(mc.profesor || "No especificado")}</span>
            <span><strong>Periodo:</strong> ${esc(mc.periodo || "—")}</span>
            <span><strong>Activos:</strong> ${mc.active_students}</span>
            <span><strong>Retirados:</strong> ${mc.withdrawn_students_count}</span>
            <span><strong>Prom. Final Curso:</strong> <span class="fp-num">x̄ ${fmtGrade(annual.promedio_final_curso)}</span></span>
            <label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;margin-left:auto">
              <input type="checkbox" id="chkAnualDiag" ${showDiag ? "checked" : ""} />
              <span>Incluir Diagnóstico</span>
            </label>
            <label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer">
              <input type="checkbox" id="chkAnualUnidad0" ${showU0 ? "checked" : ""} />
              <span>Incluir Unidad 0</span>
            </label>
          </div>

          <div class="fp-mon-master-strip" role="tablist" aria-label="Columnas del Monitoreo Anual">
            ${annualStrip}
          </div>
        </section>

        <section class="fp-panel fp-stack">
          <div class="fp-mon-detail-head">
            <div>
              <h2 class="fp-panel-title" style="margin:0">${esc(selectedCol.name)} — Formato Final de Año</h2>
              <div class="fp-sub">${
                selectedCol.key === "sintesis_2_sem" && !mc.evaluations.some((e) => e.is_synthesis)
                  ? 'Sin columna de Síntesis marcada en 2° Semestre — puedes marcarla en "Por evaluaciones" con "Marcar Síntesis".'
                  : selectedCol.mode === "auto"
                    ? `Calculado automáticamente · Promedio ${fmtGrade(selectedCol.average)}`
                    : "Ingreso manual (o sincroniza/importa Excel 1° Semestre)"
              }${state.monDirty ? ' · <span class="fp-text-warn">Cambios sin guardar</span>' : ""}</div>
            </div>
            <div class="fp-chip-group">
              <button type="button" id="btnSaveMonAnnual" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.save} Guardar</button>
              ${canMsg ? `<button type="button" id="btnSuggestMonAI" class="fp-btn fp-btn-sm">${ICONS.sparkles} Sugerir con IA</button>` : ""}
              <button type="button" id="btnExportMon" class="fp-btn fp-btn-primary fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.file} Exportar Anual DOCX + PDF</button>
            </div>
          </div>

          ${sem1Box}
          ${detailBody}

          <div class="fp-grid-2">
            <label class="fp-field">
              <span>OA / Indicadores menos logrados (75% hacia abajo)</span>
              <textarea id="monAnualOaInput" rows="3" class="fp-textarea" placeholder="Dejar en blanco o escribir OA/indicador...">${esc(colNote.oa_indicador)}</textarea>
            </label>
            <label class="fp-field">
              <span>Plan remedial (Recuperación de aprendizajes / ¿Cuándo?)</span>
              <textarea id="monAnualRemInput" rows="3" class="fp-textarea" placeholder="Dejar en blanco o escribir acciones y fechas...">${esc(colNote.plan_remedial)}</textarea>
            </label>
          </div>

          ${
            showU0
              ? `<label class="fp-field">
                   <span>¿Qué objetivos necesito reforzar en Unidad 0 (${esc(nextYr)})?</span>
                   <textarea id="monUnidad0Input" rows="2" class="fp-textarea" placeholder="Objetivos prioritarios para reforzar al inicio del próximo año...">${esc(ad.unidad_0_objetivos)}</textarea>
                 </label>`
              : ""
          }

          ${generatedLinks}
        </section>
      </div>`;
  }

  const selectedEv = mc.evaluations.find((e) => e.name === state.selectedEvalName) || mc.evaluations[0];
  state.selectedEvalName = selectedEv.name;
  const draft = (state.monDrafts[mc.key] && state.monDrafts[mc.key][selectedEv.name]) || {
    oa_indicador: selectedEv.oa_indicador || "",
    plan_remedial: selectedEv.plan_remedial || "",
  };

  const masterStrip = mc.evaluations
    .map((ev) => {
      const tot = Math.max(ev.active_students, 1);
      const pAd = (ev.counts.adecuado / tot) * 100;
      const pEl = (ev.counts.elemental / tot) * 100;
      const pIn = (ev.counts.insuficiente / tot) * 100;
      const pSn = (ev.counts.sin_nota / tot) * 100;
      const isSel = ev.name === selectedEv.name;
      const hasNotes = Boolean((state.monDrafts[mc.key]?.[ev.name]?.oa_indicador || "").trim() || (state.monDrafts[mc.key]?.[ev.name]?.plan_remedial || "").trim());

      return `
        <button type="button" class="fp-mon-pill-card ${isSel ? "is-selected" : ""} ${ev.is_summary ? "is-summary" : ""}" data-select-eval="${esc(ev.name)}" aria-pressed="${isSel}">
          <div class="fp-mon-pill-top">
            <span class="fp-mon-pill-name">${esc(ev.name)}${ev.is_synthesis ? ' <span class="fp-pill fp-pill-pie">Síntesis</span>' : ""}</span>
            <span class="fp-num fp-mon-pill-avg">x̄ ${fmtGrade(ev.average)}</span>
          </div>
          <div class="fp-progress-track">
            <div class="fp-progress-ok" style="width:${pAd.toFixed(1)}%"></div>
            <div class="fp-progress-warn" style="width:${pEl.toFixed(1)}%"></div>
            <div class="fp-progress-bad" style="width:${pIn.toFixed(1)}%"></div>
            <div class="fp-progress-sn" style="width:${pSn.toFixed(1)}%"></div>
          </div>
          <div class="fp-mon-pill-sub fp-num">
            <span>${ev.is_synthesis ? `${ev.graded_count}/${ev.expected_count ?? ev.active_students} rinden` : `${ev.graded_count}/${ev.active_students} eval.`}</span>
            <span>${ev.counts.insuficiente} insuf.${hasNotes ? " · Guardado" : ""}</span>
          </div>
        </button>`;
    })
    .join("");

  const bandMeta: Record<"elemental" | "insuficiente" | "sin_nota" | "eximido", { title: string; cls: string; items: MonitoreoBandStudent[] }> = {
    elemental: { title: `Elemental (${selectedEv.counts.elemental})`, cls: "is-warn", items: selectedEv.students_by_band.elemental },
    insuficiente: { title: `Insuficiente (${selectedEv.counts.insuficiente})`, cls: "is-bad", items: selectedEv.students_by_band.insuficiente },
    sin_nota: { title: `Faltó rendir (${selectedEv.counts.sin_nota})`, cls: "is-sn", items: selectedEv.students_by_band.sin_nota },
    eximido: { title: `Eximidos — no rinden Síntesis (${selectedEv.exempted_count ?? 0})`, cls: "is-exim", items: selectedEv.exempted_students || [] },
  };

  const expandedBandHtml =
    state.monBandOpen && bandMeta[state.monBandOpen]
      ? `<div class="fp-mon-roster-bands">
           <div class="fp-mon-band-head">
             <span class="fp-roster-lbl">${esc(bandMeta[state.monBandOpen].title)}</span>
             <button type="button" id="btnCloseBandList" class="fp-btn fp-btn-ghost fp-btn-sm">Ocultar lista</button>
           </div>
           <div class="fp-roster-tags">${listTags(bandMeta[state.monBandOpen].items, bandMeta[state.monBandOpen].cls)}</div>
         </div>`
      : "";

  return `
    <div class="fp-stack">
      <section class="fp-panel fp-stack">
        <div class="fp-toolbar" style="margin-bottom:0">
          <select id="monCourseSel" class="fp-select" aria-label="Curso para Monitoreo" style="flex:1; min-width:220px">
            ${mp.courses
              .map(
                (c) =>
                  `<option value="${esc(c.key)}" ${c.key === mc.key ? "selected" : ""}>${esc(c.curso)} — ${esc(c.asignatura)} (${c.periodo || "2026"})${c.is_custom ? " [Importado]" : ""}</option>`,
              )
              .join("")}
          </select>
          ${formatSwitchHtml}
          <div class="fp-chip-group">
            ${mc.is_custom ? `<button type="button" id="btnToggleWithdrawn" class="fp-btn fp-btn-sm">${state.showWithdrawnDrawer ? "Ocultar Retirados" : `Retirados (${mc.withdrawn_students_count})`}</button>` : ""}
            <button type="button" id="btnToggleMonTools" class="fp-btn fp-btn-sm ${state.showMonTools ? "is-open" : ""}" aria-expanded="${state.showMonTools}">
              ${ICONS.sliders} Importar / Carpeta
            </button>
          </div>
        </div>

        ${toolsDrawer}
        ${withdrawnPanel}

        <div class="fp-mon-meta">
          <span><strong>Docente:</strong> ${esc(mc.profesor || "No especificado")}</span>
          <span><strong>Periodo:</strong> ${esc(mc.periodo || "—")}</span>
          <span><strong>Activos:</strong> ${mc.active_students}</span>
          <span><strong>Retirados:</strong> ${mc.withdrawn_students_count}</span>
        </div>

        <div class="fp-mon-master-strip" role="tablist" aria-label="Evaluaciones del curso">
          ${masterStrip}
        </div>
      </section>

      <section class="fp-panel fp-stack">
        <div class="fp-mon-detail-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">${esc(selectedEv.name)}${selectedEv.is_synthesis ? ' <span class="fp-pill fp-pill-pie">Síntesis</span>' : ""} — Planificación Remedial</h2>
            <div class="fp-sub">Promedio ${fmtGrade(selectedEv.average)} · ${selectedEv.is_synthesis ? `Rinden ${selectedEv.graded_count}/${selectedEv.expected_count ?? selectedEv.active_students} (${selectedEv.exempted_count ?? 0} eximidos no rinden)` : `Evaluados ${selectedEv.graded_count}/${selectedEv.active_students}`}${state.monDirty ? ' · <span class="fp-text-warn">Cambios sin guardar</span>' : ""}</div>
          </div>
          <div class="fp-chip-group">
            ${!selectedEv.is_summary ? `<button type="button" id="btnToggleMonSynthesis" class="fp-btn fp-btn-sm ${selectedEv.is_synthesis ? "is-open" : ""}" ${state.busy ? "disabled" : ""} title="Marcar o desmarcar como evaluación de Síntesis (excluye eximidos)">${selectedEv.is_synthesis ? `${ICONS.check} Es Síntesis` : "Marcar Síntesis"}</button>` : ""}
            <button type="button" id="btnSaveMonNotes" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.save} Guardar</button>
            ${canMsg ? `<button type="button" id="btnSuggestMonAI" class="fp-btn fp-btn-sm">${ICONS.sparkles} Sugerir con IA</button>` : ""}
            <button type="button" id="btnExportMon" class="fp-btn fp-btn-primary fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.file} Exportar DOCX + PDF</button>
          </div>
        </div>

        <div class="fp-mon-band-grid">
          <div class="fp-band-box is-ok">
            <div class="fp-band-title">Adecuado (5,3–7,0)</div>
            <div class="fp-band-val fp-num">${selectedEv.counts.adecuado}</div>
          </div>
          <button type="button" class="fp-band-box fp-band-btn is-warn ${state.monBandOpen === "elemental" ? "is-active" : ""}" data-toggle-band="elemental" aria-expanded="${state.monBandOpen === "elemental"}">
            <div class="fp-band-title">Elemental (4,2–5,2)</div>
            <div class="fp-band-val fp-num">${selectedEv.counts.elemental} <span class="fp-band-hint">Ver</span></div>
          </button>
          <button type="button" class="fp-band-btn fp-band-box is-bad ${state.monBandOpen === "insuficiente" ? "is-active" : ""}" data-toggle-band="insuficiente" aria-expanded="${state.monBandOpen === "insuficiente"}">
            <div class="fp-band-title">Insuficiente (1,0–4,1)</div>
            <div class="fp-band-val fp-num">${selectedEv.counts.insuficiente} <span class="fp-band-hint">Ver</span></div>
          </button>
          <button type="button" class="fp-band-btn fp-band-box is-sn ${state.monBandOpen === "sin_nota" ? "is-active" : ""}" data-toggle-band="sin_nota" aria-expanded="${state.monBandOpen === "sin_nota"}">
            <div class="fp-band-title">Faltó rendir</div>
            <div class="fp-band-val fp-num">${selectedEv.counts.sin_nota} <span class="fp-band-hint">Ver</span></div>
          </button>
          ${
            selectedEv.is_synthesis
              ? `<button type="button" class="fp-band-btn fp-band-box is-exim ${state.monBandOpen === "eximido" ? "is-active" : ""}" data-toggle-band="eximido" aria-expanded="${state.monBandOpen === "eximido"}">
                   <div class="fp-band-title">Eximidos (no rinden)</div>
                   <div class="fp-band-val fp-num">${selectedEv.exempted_count ?? 0} <span class="fp-band-hint">Ver</span></div>
                 </button>`
              : ""
          }
        </div>

        ${expandedBandHtml}

        <div class="fp-grid-2">
          <label class="fp-field">
            <span>OA / Indicadores menos logrados (75% hacia abajo)</span>
            <textarea id="monOaInput" rows="3" class="fp-textarea" placeholder="Dejar en blanco o escribir OA/indicador...">${esc(draft.oa_indicador)}</textarea>
          </label>
          <label class="fp-field">
            <span>Plan remedial (Recuperación de aprendizajes / ¿Cuándo?)</span>
            <textarea id="monRemInput" rows="3" class="fp-textarea" placeholder="Dejar en blanco o escribir acciones y fechas...">${esc(draft.plan_remedial)}</textarea>
          </label>
        </div>

        ${generatedLinks}
      </section>
    </div>`;
}

function renderSintesisTab(d: SintesisPayload): string {
  const m = getScopedMetrics(d);

  const scopeBar = `
    <div class="fp-scope-bar">
      <div class="fp-scope-left">
        <select id="courseSelect" class="fp-select" aria-label="Filtrar curso en Síntesis">
          ${renderCourseOptions(d)}
        </select>
        <div class="fp-popover-anchor">
          <button type="button" id="btnRulesToggle" class="fp-btn ${state.openPopover === "rules" ? "is-open" : ""}" aria-expanded="${state.openPopover === "rules"}" aria-haspopup="dialog">
            ${ICONS.sliders} Reglas (${fmtGrade(state.params.general_min)} / ${fmtGrade(state.params.pie_min)})
          </button>
          ${
            state.openPopover === "rules"
              ? `<div id="rulesPopover" class="fp-popover" role="dialog" aria-label="Configurar umbrales de eximición">
                   <div class="fp-popover-title">Reglas de Eximición y Alerta</div>
                   <div class="fp-popover-grid">
                     <label class="fp-field">
                       <span>General ≥</span>
                       <input id="inpGen" type="number" step="0.1" min="1" max="7" value="${state.params.general_min}" class="fp-input" />
                     </label>
                     <label class="fp-field">
                       <span>PIE ≥</span>
                       <input id="inpPie" type="number" step="0.1" min="1" max="7" value="${state.params.pie_min}" class="fp-input" />
                     </label>
                     <label class="fp-field">
                       <span>Rojo x̄F &lt;</span>
                       <input id="inpRed" type="number" step="0.1" min="1" max="7" value="${state.params.red_max}" class="fp-input" />
                     </label>
                   </div>
                   <label class="fp-mini-check">
                     <input id="chkComplete" type="checkbox" ${state.params.require_complete ? "checked" : ""} />
                     <span>Exigir notas del 2° Semestre completas</span>
                   </label>
                   <div class="fp-popover-actions">
                     <button type="button" id="btnCloseRules" class="fp-btn fp-btn-sm">Cancelar</button>
                     <button type="button" id="btnApplyParams" class="fp-btn fp-btn-primary fp-btn-sm" ${state.busy ? "disabled" : ""}>Aplicar</button>
                   </div>
                 </div>`
              : ""
          }
        </div>
      </div>

      <div class="fp-seg" role="tablist" aria-label="Vista de Síntesis">
        <button type="button" role="tab" aria-selected="${state.sintesisView === "panorama"}" class="fp-seg-btn ${state.sintesisView === "panorama" ? "is-active" : ""}" data-sintesis-view="panorama">Panorama</button>
        <button type="button" role="tab" aria-selected="${state.sintesisView === "nomina"}" class="fp-seg-btn ${state.sintesisView === "nomina" ? "is-active" : ""}" data-sintesis-view="nomina">Nómina y Rojos</button>
      </div>
    </div>`;

  const strip = `
    <section class="fp-summary-strip" aria-label="Resumen de indicadores Síntesis">
      <div class="fp-stat-hero">
        <div class="fp-stat-lbl">Eximidos Síntesis · ${esc(m.label)}</div>
        <div class="fp-stat-hero-row">
          <span class="fp-stat-hero-val fp-num">${fmtPct(m.ex_pct)}</span>
          <span class="fp-pill fp-pill-ok fp-num">${m.ex} eximidos</span>
          <span class="fp-pill fp-pill-pie fp-num">${m.rinden} rinden (${fmtPct(m.rinden_pct)})</span>
        </div>
      </div>
      <div class="fp-stat-rail">
        <div class="fp-stat-cell">
          <div class="fp-stat-lbl">Activos</div>
          <div class="fp-stat-val fp-num">${m.act}</div>
          <div class="fp-stat-sub fp-num">+${m.ret} retirados</div>
        </div>
        <button type="button" class="fp-stat-cell fp-stat-btn" id="btnJumpPendientes" title="Ir a Seguimiento de Pendientes">
          <div class="fp-stat-lbl">Pendientes 2° S.</div>
          <div class="fp-stat-val fp-num fp-text-warn">${m.pend} est.</div>
          <div class="fp-stat-sub fp-num">${m.missing_grades} notas · ${m.pend_exim} ret.</div>
        </button>
        <button type="button" class="fp-stat-cell fp-stat-btn" id="btnJumpRojos" title="Filtrar Nómina por Rojos x̄F">
          <div class="fp-stat-lbl">Prom. Rojo x̄F</div>
          <div class="fp-stat-val fp-num fp-text-bad">${m.rojo}</div>
          <div class="fp-stat-sub fp-num">${fmtPct(m.rojo_pct)} (&lt; ${fmtGrade(d.params.red_max)})</div>
        </button>
      </div>
    </section>`;

  if (state.sintesisView === "panorama") {
    const courseBars = d.courses
      .map((c) => {
        const exPct = c.act ? (c.ex_tot / c.act) * 100 : 0;
        const rPct = c.act ? (c.rojo_xf / c.act) * 100 : 0;
        const pPct = c.act ? (c.pend_all / c.act) * 100 : 0;
        const isSel = state.courseFilter === String(c.idx);
        return `
          <button type="button" class="fp-bar-row ${isSel ? "is-selected" : ""}" data-jump-course="${c.idx}">
            <div class="fp-bar-head">
              <span class="fp-bar-name">${esc(c.short)} <span class="fp-muted fp-num">(${c.act})</span></span>
              <span class="fp-bar-meta fp-num">
                <span class="fp-tag-ok">${c.ex_tot} exim. (${Math.round(exPct)}%)</span>
                <span class="fp-tag-neutral">${c.rinden} rinden</span>
                ${c.pend_all ? `<span class="fp-tag-warn">${c.pend_all} pend.</span>` : ""}
                ${c.rojo_xf ? `<span class="fp-tag-bad">${c.rojo_xf} rojo</span>` : ""}
              </span>
            </div>
            <div class="fp-progress-track">
              <div class="fp-progress-ok" style="width:${exPct.toFixed(1)}%"></div>
              <div class="fp-progress-warn" style="width:${pPct.toFixed(1)}%"></div>
              <div class="fp-progress-bad" style="width:${rPct.toFixed(1)}%"></div>
            </div>
          </button>`;
      })
      .join("");

    return `
      <div class="fp-stack">
        ${scopeBar}
        ${strip}
        <div class="fp-grid-2">
          <section class="fp-panel">
            <h2 class="fp-panel-title">Distribución Síntesis — ${esc(m.label)}</h2>
            ${buildDonutSvg(d)}
            <div class="fp-split-box">
              <div><span class="fp-muted">General (${d.gen.act}):</span> <strong class="fp-num">${d.gen.ex}</strong> exim. (${fmtPct((d.gen.ex / Math.max(d.gen.act, 1)) * 100)})</div>
              <div><span class="fp-muted">PIE Oficial (${d.pie.act}):</span> <strong class="fp-num">${d.pie.ex}</strong> exim. (${fmtPct((d.pie.ex / Math.max(d.pie.act, 1)) * 100)})</div>
            </div>
          </section>
          <section class="fp-panel">
            <h2 class="fp-panel-title">Desglose por Curso (clic para abrir nómina)</h2>
            <div class="fp-bars-list">${courseBars}</div>
          </section>
        </div>
      </div>`;
  }

  // Nómina y Rojos unificada
  const q = state.search.trim().toLowerCase();
  const targetCourses = state.courseFilter === "ALL" ? d.courses : d.courses.filter((c) => String(c.idx) === state.courseFilter);
  const filteredStudents: { c: CourseView; s: StudentRow }[] = [];
  for (const c of targetCourses) {
    for (const s of c.students) {
      if (state.statusFilter === "EXIM" && !s.eximido) continue;
      if (state.statusFilter === "RIND" && s.eximido) continue;
      if (state.statusFilter === "PEND" && !s.missing.length) continue;
      if (state.statusFilter === "ROJO" && !s.rojo) continue;
      if (state.statusFilter === "PIE" && !s.pie) continue;
      if (q && !s.nombre.toLowerCase().includes(q) && !String(s.n_lista).includes(q) && !c.short.toLowerCase().includes(q)) continue;
      filteredStudents.push({ c, s });
    }
  }
  if (state.statusFilter === "ROJO") {
    filteredStudents.sort((a, b) => (a.s.xf ?? 9) - (b.s.xf ?? 9));
  }

  const rows = filteredStudents
    .map(({ c, s }) => `
      <tr class="${s.eximido ? "is-exim-row" : ""}">
        <td class="fp-center fp-num">${s.n_lista}</td>
        <td>
          ${state.courseFilter === "ALL" ? `<span class="fp-course-chip">${esc(c.short)}</span>` : ""}${esc(s.nombre)}
          ${s.pie ? ' <span class="fp-pill fp-pill-pie">PIE</span>' : ""}
          ${s.missing.length ? `<div class="fp-pend-sub fp-text-warn">Falta: ${esc(s.missing.join(", "))}</div>` : ""}
        </td>
        <td class="fp-center fp-num">${fmtGrade(s.x1)}</td>
        <td class="fp-center fp-num">${fmtGrade(s.x2)}</td>
        <td class="fp-center fp-num ${s.rojo ? "fp-text-bad" : ""}">${fmtGrade(s.xf)}</td>
        <td class="fp-center">
          ${
            s.eximido
              ? `<span class="fp-pill fp-pill-ok">${ICONS.check} Eximido</span>`
              : s.rojo
                ? '<span class="fp-pill fp-pill-bad">Rinde · Rojo</span>'
                : s.blocked
                  ? '<span class="fp-pill fp-pill-warn">Rinde (Pend.)</span>'
                  : '<span class="fp-pill fp-pill-pie">Rinde Síntesis</span>'
          }
        </td>
      </tr>`)
    .join("");

  return `
    <div class="fp-stack">
      ${scopeBar}
      ${strip}
      <section class="fp-panel">
        <div class="fp-toolbar">
          <input id="searchInput" type="search" value="${esc(state.search)}" placeholder="Buscar estudiante o N° lista..." aria-label="Buscar estudiante" class="fp-input" />
          <div class="fp-chip-group" role="group" aria-label="Filtrar por estado">
            ${(
              [
                ["ALL", "Todos"],
                ["EXIM", "Eximidos"],
                ["RIND", "Rinden"],
                ["PEND", "Pendientes"],
                ["ROJO", "Rojos x̄F"],
                ["PIE", "PIE"],
              ] as const
            )
              .map(
                ([k, lbl]) =>
                  `<button type="button" class="fp-chip ${state.statusFilter === k ? "is-active" : ""}" data-status="${k}" aria-pressed="${state.statusFilter === k}">${lbl}</button>`,
              )
              .join("")}
          </div>
        </div>
        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th class="fp-center">N°</th>
                <th>Estudiante</th>
                <th class="fp-center">x̄1</th>
                <th class="fp-center">x̄2</th>
                <th class="fp-center">x̄F</th>
                <th class="fp-center">Estado Síntesis</th>
              </tr>
            </thead>
            <tbody>
              ${rows || '<tr><td colspan="6" class="fp-empty">No hay estudiantes que coincidan con el filtro seleccionado. Prueba limpiar la búsqueda o cambiar a Todos.</td></tr>'}
            </tbody>
          </table>
        </div>
      </section>
    </div>`;
}

function renderPendientesTab(d: SintesisPayload): string {
  const pt = state.pendingTracker;
  const allRows = pt?.rows || [];
  const scopedRows =
    state.courseFilter === "ALL"
      ? allRows
      : allRows.filter((r) => String(r.course_idx) === state.courseFilter);

  const cntPend = scopedRows.filter((r) => r.status === "pendiente").length;
  const cntRend = scopedRows.filter((r) => r.status === "rendida").length;
  const cntReg = scopedRows.filter((r) => r.status === "registrada").length;
  const cntActive = cntPend + cntRend;
  const cntExim = scopedRows.filter((r) => r.status !== "registrada" && (r.blocked || r.sim_reaches_exim)).length;
  const uniqStudents = new Set(
    scopedRows.filter((r) => r.status !== "registrada").map((r) => `${r.course_idx}::${r.nombre.toLowerCase()}`),
  ).size;

  const q = state.pendingSearch.trim().toLowerCase();
  const filtered = scopedRows.filter((r) => {
    if (state.pendingFilter === "ACTIVE" && r.status === "registrada") return false;
    if (state.pendingFilter === "PEND" && r.status !== "pendiente") return false;
    if (state.pendingFilter === "REND" && r.status !== "rendida") return false;
    if (state.pendingFilter === "REG" && r.status !== "registrada") return false;
    if (state.pendingFilter === "EXIM" && !(r.status !== "registrada" && (r.blocked || r.sim_reaches_exim))) return false;
    if (q) {
      const hay = `${r.nombre} ${r.course_short} ${r.eval_name} ${r.notes} ${r.n_lista}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const chipDefs = [
    ["ACTIVE", `Activas (${cntActive})`],
    ["PEND", `Por rendir (${cntPend})`],
    ["REND", `Rendidas sin subir (${cntRend})`],
    ["REG", `Registradas (${cntReg})`],
    ["EXIM", `Afectan eximición (${cntExim})`],
  ] as const;

  const rowsHtml = filtered
    .map((r) => {
      const gradeVal =
        r.status === "registrada"
          ? r.lirmi_grade !== null
            ? r.lirmi_grade.toFixed(1)
            : ""
          : r.tentative_grade !== null
            ? r.tentative_grade.toFixed(1)
            : "";

      let simHtml = `<span class="fp-muted fp-num">${fmtGrade(r.x2)}</span>`;
      if (r.status === "rendida" && r.tentative_grade !== null) {
        simHtml = `<span class="fp-sim-pill fp-num" title="Promedio simulado solo en vista previa">${fmtGrade(r.x2)} → <strong>${fmtGrade(r.sim_x2)}</strong> (x̄F ${fmtGrade(r.sim_xf)})</span>`;
      } else if (r.status === "registrada" && r.lirmi_grade !== null) {
        simHtml = `<span class="fp-pill fp-pill-ok fp-num">Lirmi ${fmtGrade(r.lirmi_grade)}</span>`;
      }

      const badges: string[] = [];
      if (r.sim_reaches_exim) badges.push('<span class="fp-pill fp-pill-ok">Exime</span>');
      else if (r.blocked) badges.push(`<span class="fp-text-ok" title="Alcanza umbral de eximición al completar">${ICONS.star}</span>`);
      if (r.sim_exits_red) badges.push('<span class="fp-pill fp-pill-ok">Sale de rojo</span>');

      return `
        <tr class="fp-pend-row is-${esc(r.status)}" data-pend-row="${esc(r.key)}">
          <td class="fp-pend-student-cell">
            <div class="fp-pend-student-top">
              <span class="fp-muted fp-num">#${r.n_lista}</span>
              <span class="fp-course-chip">${esc(r.course_short)}</span>
              <strong class="fp-pend-name">${esc(r.nombre)}</strong>
              ${r.pie ? '<span class="fp-pill fp-pill-pie">PIE</span>' : ""}
              <span class="fp-pill fp-pill-warn">${esc(r.eval_name)}</span>
            </div>
            <div class="fp-muted fp-pend-sub">${esc(r.registered_summary)}</div>
          </td>
          <td>
            <select class="fp-inline-ctrl" data-pend-field="status" aria-label="Estado de ${esc(r.eval_name)}">
              <option value="pendiente" ${r.status === "pendiente" ? "selected" : ""}>Pendiente</option>
              <option value="rendida" ${r.status === "rendida" ? "selected" : ""}>Rendida</option>
              <option value="registrada" ${r.status === "registrada" ? "selected" : ""}>Registrada</option>
            </select>
          </td>
          <td>
            <div class="fp-pend-grade-cell">
              <input type="number" min="1" max="7" step="0.1" class="fp-inline-ctrl fp-inline-num fp-num" data-pend-field="grade" placeholder="Nota" value="${esc(gradeVal)}" ${r.status === "registrada" ? "disabled" : ""} aria-label="Nota tentativa" />
              ${simHtml}
              ${badges.join(" ")}
            </div>
          </td>
          <td>
            <div class="fp-pend-follow-cell">
              <input type="date" class="fp-inline-ctrl fp-inline-date fp-num" data-pend-field="date" value="${esc(r.date)}" aria-label="Fecha" />
              <input type="text" class="fp-inline-ctrl fp-inline-note" data-pend-field="notes" placeholder="Observación o acuerdo..." value="${esc(r.notes)}" aria-label="Observación" />
            </div>
          </td>
        </tr>`;
    })
    .join("");

  return `
    <section class="fp-panel fp-stack">
      <div class="fp-pend-head">
        <div>
          <h2 class="fp-panel-title" style="margin:0">Seguimiento Vivo de Notas Pendientes (2° Semestre)</h2>
          <p class="fp-muted fp-pend-caption">
            <strong class="fp-num">${uniqStudents}</strong> estudiantes únicos · <strong class="fp-num">${cntActive}</strong> evaluaciones activas · Simulación visual únicamente (no altera DOCX/PDF oficiales hasta subir a Lirmi).
          </p>
        </div>
        <div class="fp-pend-backup">
          <button type="button" id="btnExportPending" class="fp-btn fp-btn-ghost fp-btn-sm">${ICONS.save} Exportar JSON</button>
          <button type="button" id="btnImportPending" class="fp-btn fp-btn-ghost fp-btn-sm">${ICONS.refresh} Importar JSON</button>
          <input type="file" id="inpImportPending" accept="application/json,.json" hidden />
        </div>
      </div>

      <div class="fp-pend-summary">
        <div class="fp-pend-kpi"><span class="fp-muted">Por rendir</span><strong class="fp-num fp-text-warn">${cntPend}</strong></div>
        <div class="fp-pend-kpi"><span class="fp-muted">Rendidas sin subir</span><strong class="fp-num fp-text-pie">${cntRend}</strong></div>
        <div class="fp-pend-kpi"><span class="fp-muted">Registradas en Lirmi</span><strong class="fp-num fp-text-ok">${cntReg}</strong></div>
        <div class="fp-pend-kpi"><span class="fp-muted">Afectan eximición</span><strong class="fp-num fp-text-bad">${cntExim}</strong></div>
      </div>

      <div class="fp-toolbar" style="margin-bottom:0">
        <select id="pendingCourseSelect" class="fp-select" aria-label="Filtrar curso en Pendientes">
          ${renderCourseOptions(d)}
        </select>
        <input id="pendingSearchInput" type="search" value="${esc(state.pendingSearch)}" placeholder="Buscar estudiante, curso o nota..." class="fp-input" />
      </div>

      <div class="fp-chip-group">
        ${chipDefs
          .map(
            ([k, label]) =>
              `<button type="button" class="fp-chip ${state.pendingFilter === k ? "is-active" : ""}" data-pending-filter="${k}">${label}</button>`,
          )
          .join("")}
      </div>

      <div class="fp-table-wrap">
        <table class="fp-table fp-pend-table">
          <thead>
            <tr>
              <th>Estudiante y Evaluación</th>
              <th>Estado</th>
              <th>Nota / Simulación x̄2</th>
              <th>Fecha y Observación</th>
            </tr>
          </thead>
          <tbody>${
            rowsHtml ||
            `<tr><td colspan="4" class="fp-empty">${pt ? "Sin evaluaciones pendientes en este filtro." : "Cargando seguimiento vivo..."}</td></tr>`
          }</tbody>
        </table>
      </div>
    </section>`;
}

function renderPrincipalTab(d: SintesisPayload): string {
  const t = d.totals;
  if (d.courses.length === 0) {
    const asigOpts = state.lirmiOptions.asignaturas
      .map((a) => `<option value="${a.id}" ${String(a.id) === state.selectedAsigId ? "selected" : ""}>${esc(a.nombre)}</option>`)
      .join("");
    return `
      <section class="fp-panel" style="max-width:760px;margin:24px auto;padding:24px">
        <div class="fp-panel-title" style="font-size:17px">Bienvenido a Centro Lirmi · Configuración inicial</div>
        <p class="fp-muted" style="margin:6px 0 16px">Aún no hay cursos sincronizados en este computador. Sigue estos 3 pasos con tu cuenta de Lirmi:</p>
        <div style="display:grid;gap:12px">
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
            <button type="button" id="btnOnboardLaunch" class="fp-btn" ${state.busy ? "disabled" : ""}>${ICONS.external} 1. Abrir Chrome Lirmi e iniciar sesión</button>
            <button type="button" id="btnOnboardInspect" class="fp-btn" ${state.busy ? "disabled" : ""}>${ICONS.refresh} 2. Detectar mis asignaturas</button>
          </div>
          ${
            state.lirmiOptions.asignaturas.length
              ? `<label class="fp-field">
                   <span>Asignatura detectada en Lirmi</span>
                   <select id="onboardAsigSelect" class="fp-select">
                     <option value="">-- Elegir asignatura --</option>
                     ${asigOpts}
                   </select>
                 </label>`
              : `<label class="fp-field">
                   <span>Asignatura (detecta arriba o escríbela si quieres filtrar)</span>
                   <input id="onboardAsigInput" type="text" class="fp-input" value="${esc(state.selectedAsigQuery)}" placeholder="Ej: Matemática, Lenguaje, Inglés..." />
                 </label>`
          }
          <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap">
            <button type="button" id="btnOnboardSync" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>${ICONS.refresh} 3. Sincronizar asignatura</button>
            <button type="button" class="fp-btn" data-go-tab="config">${ICONS.sliders} Revisar carpetas y requisitos</button>
          </div>
          <div class="fp-muted" style="font-size:12px">
            Esta instalación inicia vacía y guarda los datos sincronizados solo en este equipo (<code>${esc(state.desktopConfig?.data_dir || "%LOCALAPPDATA%\\Centro Lirmi\\data")}</code>).
          </div>
        </div>
      </section>`;
  }
  const selectedCourse =
    state.courseFilter === "ALL"
      ? null
      : d.courses.find((c) => String(c.idx) === state.courseFilter) || null;
  const scopedCourses = selectedCourse ? [selectedCourse] : d.courses;

  const scopedTotals = selectedCourse
    ? {
        act: selectedCourse.act,
        ex: selectedCourse.ex_tot,
        ex_pct: selectedCourse.act ? (selectedCourse.ex_tot / selectedCourse.act) * 100 : 0,
        rinden: selectedCourse.rinden,
        pend_exim: selectedCourse.pend_exim,
        rojo: selectedCourse.rojo_xf,
        missing_grades: selectedCourse.missing_grades,
        pend_students: selectedCourse.pend_all,
      }
    : t;
  const act = Math.max(scopedTotals.act, 1);

  // 1. Semi-Donut Gauge (Síntesis)
  const segs = [
    { label: "Exim.", val: scopedTotals.ex, color: "var(--fp-success)" },
    { label: "Ret.", val: scopedTotals.pend_exim, color: "var(--fp-yellow)" },
    { label: "Rind.", val: Math.max(0, scopedTotals.rinden - scopedTotals.pend_exim - scopedTotals.rojo), color: "var(--fp-blue)" },
    { label: "Rojo", val: scopedTotals.rojo, color: "var(--fp-coral)" },
  ];
  const r = 74;
  const semiLen = Math.PI * r;
  let arcOffset = 0;
  const semiArcs = segs
    .filter((s) => s.val > 0)
    .map((s) => {
      const len = (s.val / act) * semiLen;
      const el = `<path d="M 36 102 A ${r} ${r} 0 0 1 184 102" fill="none" stroke="${s.color}" stroke-width="18" stroke-linecap="butt" stroke-dasharray="${len.toFixed(2)} ${semiLen.toFixed(2)}" stroke-dashoffset="${(-arcOffset).toFixed(2)}" />`;
      arcOffset += len;
      return el;
    })
    .join("");

  let genPct = d.gen.act ? (d.gen.ex / d.gen.act) * 100 : 0;
  let piePct = d.pie.act ? (d.pie.ex / d.pie.act) * 100 : 0;
  if (selectedCourse) {
    const genAct = selectedCourse.students.filter((s) => !s.pie).length;
    const pieAct = selectedCourse.students.filter((s) => s.pie).length;
    genPct = genAct ? (selectedCourse.ex_gen / genAct) * 100 : 0;
    piePct = pieAct ? (selectedCourse.ex_pie_tot / pieAct) * 100 : 0;
  }

  // 2. Vertical Bar Chart (Bandas x̄F)
  const bandOrder = [
    { key: "1,0–3,9", color: "var(--fp-coral)", clickRojo: true },
    { key: "4,0–4,9", color: "var(--fp-yellow)", clickRojo: false },
    { key: "5,0–5,9", color: "var(--fp-blue)", clickRojo: false },
    { key: "6,0–7,0", color: "var(--fp-success)", clickRojo: false },
  ];
  const bandsSource = selectedCourse ? selectedCourse.bands : d.xf_bands;
  const bandVals = bandOrder.map((b) => bandsSource?.[b.key] || 0);
  const maxBand = Math.max(1, ...bandVals);
  const histSvgBars = bandOrder
    .map((b, i) => {
      const val = bandVals[i];
      const h = Math.max(4, Math.round((val / maxBand) * 84));
      const x = 18 + i * 66;
      const y = 108 - h;
      const pct = Math.round((val / act) * 100);
      return `
        <g ${b.clickRojo ? 'data-go-rojos="1" style="cursor:pointer"' : ""}>
          <rect x="${x}" y="${y}" width="42" height="${h}" rx="7" fill="${b.color}" opacity="0.92" />
          <text x="${x + 21}" y="${y - 6}" text-anchor="middle" class="fp-svg-val">${val}</text>
          <text x="${x + 21}" y="125" text-anchor="middle" class="fp-svg-lbl">${esc(b.key)}</text>
          <text x="${x + 21}" y="139" text-anchor="middle" class="fp-svg-sub">${pct}%</text>
        </g>`;
    })
    .join("");

  // 3. Dumbbell / Slope Chart (x̄1 vs x̄2 por curso)
  const validAvgs = scopedCourses.flatMap((c) => [c.avg_x1, c.avg_x2].filter((v) => v > 0));
  const minDomain = Math.max(1.0, Math.min(4.0, Math.floor((Math.min(...validAvgs, 4.0) - 0.3) * 2) / 2));
  const maxDomain = 7.0;
  const mapX = (v: number) => 66 + ((Math.max(minDomain, Math.min(maxDomain, v)) - minDomain) / (maxDomain - minDomain)) * 212;
  const rowStep = 20;
  const dumbbellHeight = Math.max(110, scopedCourses.length * rowStep + 26);
  const refLines = [4.0, 6.0]
    .filter((v) => v >= minDomain)
    .map((v) => {
      const rx = mapX(v).toFixed(1);
      return `<line x1="${rx}" y1="6" x2="${rx}" y2="${dumbbellHeight - 18}" class="fp-svg-ref" /><text x="${rx}" y="${dumbbellHeight - 4}" text-anchor="middle" class="fp-svg-sub">${fmtGrade(v)}</text>`;
    })
    .join("");

  const dumbbellRows = scopedCourses
    .map((c, idx) => {
      const y = 16 + idx * rowStep;
      const x1 = mapX(c.avg_x1 || minDomain);
      const x2 = mapX(c.avg_x2 || minDomain);
      const delta = (c.avg_x2 || 0) - (c.avg_x1 || 0);
      const dotColor = delta >= 0.05 ? "var(--fp-success)" : delta <= -0.35 ? "var(--fp-coral)" : "var(--fp-blue)";
      return `
        <g data-jump-course="${c.idx}" style="cursor:pointer">
          <text x="6" y="${y + 4}" class="fp-svg-lbl">${esc(c.short)}</text>
          <line x1="${x1.toFixed(1)}" y1="${y}" x2="${x2.toFixed(1)}" y2="${y}" stroke="${dotColor}" stroke-width="2.5" stroke-linecap="round" opacity="0.7" />
          <circle cx="${x1.toFixed(1)}" cy="${y}" r="3.8" fill="var(--fp-surface)" stroke="var(--fp-muted)" stroke-width="1.8" />
          <circle cx="${x2.toFixed(1)}" cy="${y}" r="4.6" fill="${dotColor}" />
          <text x="286" y="${y + 4}" class="fp-svg-num">${fmtGrade(c.avg_x2)}</text>
        </g>`;
    })
    .join("");

  // 4. Stacked Bars by Course (100% Síntesis progress)
  const stackedCourseRows = scopedCourses
    .map((c) => {
      const ca = Math.max(c.act, 1);
      const pEx = (c.ex_tot / ca) * 100;
      const pPen = (c.pend_exim / ca) * 100;
      const pRojo = (c.rojo_xf / ca) * 100;
      const pRind = Math.max(0, 100 - pEx - pPen - pRojo);
      return `
        <button type="button" class="fp-mini-bar-row" data-jump-course="${c.idx}">
          <span class="fp-mini-bar-lbl">${esc(c.short)}</span>
          <span class="fp-progress-track fp-mini-track">
            <span class="fp-progress-ok" style="width:${pEx.toFixed(1)}%"></span>
            <span class="fp-progress-warn" style="width:${pPen.toFixed(1)}%"></span>
            <span class="fp-progress-sn" style="width:${pRind.toFixed(1)}%"></span>
            <span class="fp-progress-bad" style="width:${pRojo.toFixed(1)}%"></span>
          </span>
          <span class="fp-num fp-mini-bar-pct">${Math.round(pEx)}%</span>
        </button>`;
    })
    .join("");

  // 5. Pendientes Donut + Eval Bars
  let ptc = state.pendingTracker?.counts || {
    pendiente: scopedTotals.missing_grades,
    rendida: 0,
    registrada: 0,
    active_evals: scopedTotals.missing_grades,
    affect_exim: scopedTotals.pend_exim,
    unique_students_active: scopedTotals.pend_students,
  };
  if (selectedCourse) {
    if (state.pendingTracker) {
      const scRows = state.pendingTracker.rows.filter((r) => String(r.course_idx) === String(selectedCourse.idx));
      const pendiente = scRows.filter((r) => r.status === "pendiente").length;
      const rendida = scRows.filter((r) => r.status === "rendida").length;
      const registrada = scRows.filter((r) => r.status === "registrada").length;
      const affect_exim = scRows.filter((r) => r.status !== "registrada" && (r.blocked || r.sim_reaches_exim)).length;
      const unique_students_active = new Set(
        scRows.filter((r) => r.status !== "registrada").map((r) => r.nombre.toLowerCase()),
      ).size;
      ptc = {
        pendiente,
        rendida,
        registrada,
        active_evals: pendiente + rendida,
        affect_exim,
        unique_students_active,
      };
    } else {
      ptc = {
        pendiente: selectedCourse.missing_grades,
        rendida: 0,
        registrada: 0,
        active_evals: selectedCourse.missing_grades,
        affect_exim: selectedCourse.pend_exim,
        unique_students_active: selectedCourse.pend_all,
      };
    }
  }
  const ptTotal = Math.max(1, ptc.pendiente + ptc.rendida + ptc.registrada);
  const ptSegs = [
    { label: "Por rendir", val: ptc.pendiente, color: "var(--fp-yellow)" },
    { label: "Rendidas", val: ptc.rendida, color: "var(--fp-blue)" },
    { label: "Registradas", val: ptc.registrada, color: "var(--fp-success)" },
  ];
  const rPt = 40;
  const cPt = 2 * Math.PI * rPt;
  let ptOff = 0;
  const ptCircles = ptSegs
    .filter((s) => s.val > 0)
    .map((s) => {
      const len = (s.val / ptTotal) * cPt;
      const el = `<circle cx="54" cy="54" r="${rPt}" fill="none" stroke="${s.color}" stroke-width="14" stroke-dasharray="${len.toFixed(2)} ${cPt.toFixed(2)}" stroke-dashoffset="${(-ptOff).toFixed(2)}" transform="rotate(-90 54 54)" />`;
      ptOff += len;
      return el;
    })
    .join("");

  const califMissingMap: Record<string, number> = {};
  if (selectedCourse) {
    for (const st of selectedCourse.students) {
      for (const m of st.missing || []) {
        califMissingMap[m] = (califMissingMap[m] || 0) + 1;
      }
    }
  } else {
    Object.assign(califMissingMap, d.calif_missing || {});
  }
  const califEntries = Object.entries(califMissingMap).sort((a, b) => a[0].localeCompare(b[0]));
  const maxCalifMiss = Math.max(1, ...califEntries.map(([, v]) => v));
  const califBarsHtml = califEntries.length
    ? califEntries
        .map(
          ([k, v]) => `
        <div class="fp-h-bar-row">
          <span class="fp-h-bar-lbl">${esc(k.replace("Calif ", "N"))}</span>
          <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-warn" style="width:${((v / maxCalifMiss) * 100).toFixed(1)}%"></span></span>
          <strong class="fp-num fp-h-bar-val">${v}</strong>
        </div>`,
        )
        .join("")
    : '<span class="fp-muted">0</span>';

  // 6. Monitoreos Aggregated Donut + Per-Evaluation Stacked Bars
  const mp = state.monitoreos;
  const aggByEval: Record<string, { ad: number; el: number; in_: number; sn: number; sumAvg: number; cntAvg: number }> = {};
  let monAd = 0;
  let monEl = 0;
  let monIn = 0;
  let monSn = 0;
  const scopedMonCourses = mp
    ? selectedCourse
      ? mp.courses.filter(
          (mc) =>
            mc.key === `sync::${selectedCourse.name}` ||
            normAscii(mc.curso) === normAscii(selectedCourse.name) ||
            normAscii(mc.curso) === normAscii(selectedCourse.short),
        )
      : mp.courses
    : [];
  for (const mc of scopedMonCourses) {
    for (const ev of mc.evaluations) {
      if (ev.is_summary) continue;
      monAd += ev.counts.adecuado;
      monEl += ev.counts.elemental;
      monIn += ev.counts.insuficiente;
      monSn += ev.counts.sin_nota;
      if (!aggByEval[ev.name]) aggByEval[ev.name] = { ad: 0, el: 0, in_: 0, sn: 0, sumAvg: 0, cntAvg: 0 };
      aggByEval[ev.name].ad += ev.counts.adecuado;
      aggByEval[ev.name].el += ev.counts.elemental;
      aggByEval[ev.name].in_ += ev.counts.insuficiente;
      aggByEval[ev.name].sn += ev.counts.sin_nota;
      if (ev.average !== null && ev.average !== undefined) {
        aggByEval[ev.name].sumAvg += ev.average;
        aggByEval[ev.name].cntAvg += 1;
      }
    }
  }
  const monTotal = Math.max(1, monAd + monEl + monIn + monSn);
  const monAdPct = Math.round((monAd / monTotal) * 100);
  const monSegs = [
    { val: monAd, color: "var(--fp-success)" },
    { val: monEl, color: "var(--fp-yellow)" },
    { val: monIn, color: "var(--fp-coral)" },
    { val: monSn, color: "var(--fp-line)" },
  ];
  let mOff = 0;
  const monCircles = monSegs
    .filter((s) => s.val > 0)
    .map((s) => {
      const len = (s.val / monTotal) * cPt;
      const el = `<circle cx="54" cy="54" r="${rPt}" fill="none" stroke="${s.color}" stroke-width="14" stroke-dasharray="${len.toFixed(2)} ${cPt.toFixed(2)}" stroke-dashoffset="${(-mOff).toFixed(2)}" transform="rotate(-90 54 54)" />`;
      mOff += len;
      return el;
    })
    .join("");

  const monEvalRows = Object.entries(aggByEval)
    .slice(0, 4)
    .map(([name, a]) => {
      const tot = Math.max(1, a.ad + a.el + a.in_ + a.sn);
      const avg = a.cntAvg ? a.sumAvg / a.cntAvg : null;
      return `
        <div class="fp-mini-bar-row">
          <span class="fp-mini-bar-lbl is-compact">${esc(name.replace("Calif ", "C"))}</span>
          <span class="fp-progress-track fp-mini-track">
            <span class="fp-progress-ok" style="width:${((a.ad / tot) * 100).toFixed(1)}%"></span>
            <span class="fp-progress-warn" style="width:${((a.el / tot) * 100).toFixed(1)}%"></span>
            <span class="fp-progress-bad" style="width:${((a.in_ / tot) * 100).toFixed(1)}%"></span>
            <span class="fp-progress-sn" style="width:${((a.sn / tot) * 100).toFixed(1)}%"></span>
          </span>
          <span class="fp-num fp-mini-bar-pct">x̄ ${fmtGrade(avg)}</span>
        </div>`;
    })
    .join("");

  const monJumpKey = selectedCourse && scopedMonCourses.length ? scopedMonCourses[0].key : "";

  return `
    <section class="fp-panel fp-principal-bar" aria-label="Filtro de curso en Principal">
      <div class="fp-principal-bar-left">
        <span class="fp-principal-bar-label">Curso</span>
        <select id="principalCourseSelect" class="fp-select" aria-label="Filtrar Principal por curso">
          ${renderCourseOptions(d)}
        </select>
        ${selectedCourse ? `<button type="button" id="btnPrincipalCourseReset" class="fp-btn fp-btn-sm">Ver todos</button>` : ""}
      </div>
      <div class="fp-principal-bar-right">
        ${
          selectedCourse
            ? `<span class="fp-pill fp-pill-pie">${esc(selectedCourse.short)}</span>
               <span class="fp-muted fp-num">${selectedCourse.act} activos${selectedCourse.ret ? ` · ${selectedCourse.ret} ret.` : ""} · x̄1 ${fmtGrade(selectedCourse.avg_x1)} · x̄2 ${fmtGrade(selectedCourse.avg_x2)} · x̄F ${fmtGrade(selectedCourse.avg_xf)}</span>`
            : `<span class="fp-muted fp-num">${d.courses.length} cursos · ${scopedTotals.act} activos${t.ret ? ` · ${t.ret} retirados` : ""}</span>`
        }
      </div>
    </section>

    <div class="fp-dash-grid">
      <section class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Síntesis</h2>
          <button type="button" class="fp-chart-link" data-go-tab="sintesis">Ver módulo</button>
        </div>
        <div class="fp-gauge-wrap">
          <svg viewBox="0 0 220 120" class="fp-gauge-svg" aria-hidden="true">
            <path d="M 36 102 A ${r} ${r} 0 0 1 184 102" fill="none" stroke="var(--fp-surface-muted)" stroke-width="18" />
            ${semiArcs}
            <text x="110" y="84" text-anchor="middle" class="fp-svg-hero">${fmtPct(scopedTotals.ex_pct)}</text>
            <text x="110" y="102" text-anchor="middle" class="fp-svg-sub">${scopedTotals.ex} / ${scopedTotals.act} exim.</text>
          </svg>
          <div class="fp-dual-bars">
            <div class="fp-h-bar-row">
              <span class="fp-h-bar-lbl">Gen</span>
              <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-ok" style="width:${genPct.toFixed(1)}%"></span></span>
              <span class="fp-num fp-h-bar-val">${Math.round(genPct)}%</span>
            </div>
            <div class="fp-h-bar-row">
              <span class="fp-h-bar-lbl">PIE</span>
              <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-pie" style="width:${piePct.toFixed(1)}%"></span></span>
              <span class="fp-num fp-h-bar-val">${Math.round(piePct)}%</span>
            </div>
          </div>
          <div class="fp-chart-legend">
            ${segs.map((s) => `<span class="fp-chart-dot-item"><span class="fp-dot" style="background:${s.color}"></span>${s.label} <strong class="fp-num">${s.val}</strong></span>`).join("")}
          </div>
        </div>
      </section>

      <section class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Notas Finales x̄F</h2>
          <button type="button" class="fp-chart-link fp-text-bad fp-num" data-go-rojos="1">${scopedTotals.rojo} rojos</button>
        </div>
        <svg viewBox="0 0 280 148" class="fp-svg-chart" aria-label="Histograma de notas finales">
          <line x1="12" y1="108" x2="268" y2="108" class="fp-svg-axis" />
          ${histSvgBars}
        </svg>
      </section>

      <section class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Trayectoria x̄1 → x̄2</h2>
          <span class="fp-chart-legend-mini"><span><i class="fp-dot-hollow"></i> x̄1</span><span><i class="fp-dot-solid"></i> x̄2</span></span>
        </div>
        <svg viewBox="0 0 326 ${dumbbellHeight}" class="fp-svg-chart" aria-label="Comparación promedio primer y segundo semestre">
          ${refLines}
          ${dumbbellRows}
        </svg>
      </section>

      <section class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">${selectedCourse ? esc(selectedCourse.name) : "Cursos"}</h2>
          <span class="fp-muted fp-num">${selectedCourse ? `${selectedCourse.act} activos` : `${d.courses.length} cursos`}</span>
        </div>
        <div class="fp-mini-bars-list">${stackedCourseRows}</div>
      </section>

      <section class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Pendientes</h2>
          <button type="button" class="fp-chart-link" data-go-tab="pendientes">Gestionar</button>
        </div>
        <div class="fp-split-visual">
          <div class="fp-ring-box">
            <svg viewBox="0 0 108 108" class="fp-mini-donut" aria-hidden="true">
              <circle cx="54" cy="54" r="${rPt}" fill="none" stroke="var(--fp-surface-muted)" stroke-width="14" />
              ${ptCircles}
              <text x="54" y="54" text-anchor="middle" class="fp-svg-val">${ptc.active_evals}</text>
              <text x="54" y="68" text-anchor="middle" class="fp-svg-sub">activas</text>
            </svg>
            <div class="fp-chart-legend">
              ${ptSegs.map((s) => `<span class="fp-chart-dot-item"><span class="fp-dot" style="background:${s.color}"></span>${s.label} <strong class="fp-num">${s.val}</strong></span>`).join("")}
            </div>
          </div>
          <div class="fp-bars-side">
            <div class="fp-bars-side-head">
              <span class="fp-muted">Por evaluación</span>
              ${ptc.affect_exim ? `<span class="fp-pill fp-pill-bad fp-num">${ptc.affect_exim} exim.</span>` : ""}
            </div>
            ${califBarsHtml}
          </div>
        </div>
      </section>

      <section class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Monitoreos</h2>
          <button type="button" class="fp-chart-link" data-go-tab="monitoreos" ${monJumpKey ? `data-mon-key="${esc(monJumpKey)}"` : ""}>Plan remedial</button>
        </div>
        <div class="fp-split-visual">
          <div class="fp-ring-box">
            <svg viewBox="0 0 108 108" class="fp-mini-donut" aria-hidden="true">
              <circle cx="54" cy="54" r="${rPt}" fill="none" stroke="var(--fp-surface-muted)" stroke-width="14" />
              ${monCircles}
              <text x="54" y="54" text-anchor="middle" class="fp-svg-val">${monAdPct}%</text>
              <text x="54" y="68" text-anchor="middle" class="fp-svg-sub">Adecuado</text>
            </svg>
            <div class="fp-chart-legend">
              <span class="fp-chart-dot-item"><span class="fp-dot" style="background:var(--fp-success)"></span>Ad. <strong class="fp-num">${monAd}</strong></span>
              <span class="fp-chart-dot-item"><span class="fp-dot" style="background:var(--fp-yellow)"></span>El. <strong class="fp-num">${monEl}</strong></span>
              <span class="fp-chart-dot-item"><span class="fp-dot" style="background:var(--fp-coral)"></span>In. <strong class="fp-num">${monIn}</strong></span>
            </div>
          </div>
          <div class="fp-bars-side">
            <div class="fp-bars-side-head"><span class="fp-muted">${selectedCourse ? "Logro del curso" : "Logro global"}</span></div>
            <div class="fp-mini-bars-list">${monEvalRows || '<span class="fp-muted">—</span>'}</div>
          </div>
        </div>
      </section>
    </div>`;
}

function normAscii(s: string): string {
  return s
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}

function toInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return parts.length ? parts.map((p) => `${p[0].toUpperCase()}.`).join(" ") : "[INICIALES]";
}

function formatDateCl(iso: string): string {
  if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso || "[FECHA]";
  const [y, m, d] = iso.split("-");
  return `${d}-${m}-${y}`;
}

function getRiceStudentLabel(d: SintesisPayload): { courseLabel: string; studentLabel: string; ageGroup: string; resolvedGender: "M" | "F" } {
  const course = d.courses.find((c) => String(c.idx) === state.riceDraft.courseIdx) || d.courses[0];
  const courseLabel = course ? course.name : "[CURSO]";
  const short = (course?.short || "").toUpperCase();
  const ageGroup = short.startsWith("NT")
    ? "Primer nivel (4–6 años, Art. 30.a.1)"
    : /^[1-4]/.test(short)
      ? "Segundo nivel (1°–4° básico, Art. 30.a.1)"
      : "Tercer nivel (5°–8° básico, Art. 30.a.1)";
  const rawName = state.riceDraft.studentName || course?.students[0]?.nombre || "[ESTUDIANTE]";
  const studentLabel = state.riceDraft.nameMode === "initials" ? toInitials(rawName) : rawName;
  const resolvedGender = state.riceDraft.gender === "auto" ? inferStudentGender(rawName) : state.riceDraft.gender;
  return { courseLabel, studentLabel, ageGroup, resolvedGender };
}

const RICE_FEMALE_NAMES = new Set([
  "abril", "aiylen", "ailyn", "alessandra", "alexandra", "alice", "alison", "allison", "amancay", "amparo",
  "anais", "andrea", "antonella", "araceli", "aracely", "arlett", "arlette", "ashley", "astrid", "ayelen",
  "aylen", "aylin", "belen", "begona", "berenice", "blanca", "brithany", "britany", "britanny", "carmen",
  "carol", "carolina", "catalina", "celeste", "chloe", "clara", "constanza", "constanze", "consuelo",
  "daniela", "denisse", "edith", "elen", "elena", "elizabeth", "emily", "ester", "esther", "evelyn",
  "flor", "florencia", "franchesca", "francesca", "francisca", "gabriela", "genesis", "gisel", "giselle",
  "helen", "ignacia", "ines", "ingrid", "irene", "iris", "isidora", "isis", "janeth", "jazmin", "jenifer",
  "jennifer", "jocelyn", "josefa", "julieta", "juliet", "karen", "katherine", "kelly", "kimberly", "laura",
  "liz", "lizbeth", "lucia", "luz", "madeline", "madelaine", "magali", "magaly", "mailen", "maite", "maria",
  "marisol", "marta", "martina", "mary", "megan", "melany", "mercedes", "michelle", "millaray", "miriam",
  "monserrat", "montserrat", "myriam", "natalia", "nayareth", "nelly", "nicole", "noemi", "paloma", "paula",
  "paz", "piedad", "pilar", "rachel", "raquel", "rayen", "rocio", "rosa", "ruth", "salome", "sara",
  "scarlet", "scarlett", "sharon", "sofia", "sol", "soledad", "sophie", "stephanie", "tamara", "trinidad",
  "valentina", "valeria", "valery", "victoria", "violeta", "wendy", "yareth", "yasmin", "yocelyn", "yuliet", "zoe",
]);

const RICE_MALE_NAMES = new Set([
  "aaron", "agustin", "alan", "alejandro", "alex", "alexis", "alonso", "andres", "angel", "anthony",
  "antonio", "axl", "axel", "bastian", "bautista", "benjamin", "borja", "brayan", "brian", "bryan",
  "carlos", "christopher", "claudio", "cristian", "cristobal", "damian", "daniel", "david", "diego", "dylan",
  "eduardo", "elias", "elvis", "emiliano", "emilio", "enrique", "eric", "erick", "esteban", "ethan", "ezra",
  "fabian", "facundo", "felipe", "fernando", "francisco", "franco", "gabriel", "gael", "gaspar", "gonzalo",
  "guillermo", "gustavo", "hector", "hernan", "ian", "ignacio", "isaac", "isaias", "ivan", "javier",
  "jeremias", "jeremy", "jesus", "joaquin", "jonathan", "jorge", "jose", "joshua", "juan", "julian",
  "kevin", "leonardo", "liam", "lorenzo", "luca", "lucas", "luciano", "luis", "manuel", "marcelo", "marco",
  "marcos", "martin", "mateo", "matias", "mauricio", "maximiliano", "maximo", "miguel", "misael", "nahuel",
  "nicolas", "noah", "oscar", "pablo", "patricio", "pedro", "rafael", "raul", "renato", "ricardo", "roberto",
  "rodrigo", "samuel", "santiago", "sebastian", "sergio", "simon", "thiago", "tomas", "vicente", "victor",
]);

function inferStudentGender(fullName: string): "M" | "F" {
  const parts = normAscii(fullName).trim().split(/\s+/).filter((p) => p.length > 1);
  const given = parts.length >= 3 ? parts.slice(2) : parts.length >= 2 ? parts.slice(1) : parts;
  for (const g of given) {
    if (RICE_FEMALE_NAMES.has(g)) return "F";
    if (RICE_MALE_NAMES.has(g)) return "M";
  }
  if (given.length) {
    const g = given[0];
    if (/(a|ah|ia|ie|th|ly|ny|yn)$/.test(g)) return "F";
  }
  return "M";
}

function composeRiceText(d: SintesisPayload): string {
  const { courseLabel, studentLabel, resolvedGender } = getRiceStudentLabel(d);
  const f = formatDateCl(state.riceDraft.date);
  const place = state.riceDraft.place.trim() || "sala de clases";
  const cond = state.riceDraft.conducta.trim() || "[descripción objetiva de la conducta]";
  const med = state.riceDraft.medida.trim() || "[medida aplicada]";
  const form = state.riceDraft.formativa.trim();
  const cat = state.riceDraft.category;

  const art = resolvedGender === "F" ? "la estudiante" : "el estudiante";
  const alA = resolvedGender === "F" ? "a la estudiante" : "al estudiante";
  const delDe = resolvedGender === "F" ? "de la estudiante" : "del estudiante";

  if (cat === "positiva") {
    return `Con fecha ${f} en ${place}, se destaca positivamente ${alA} ${studentLabel} (${courseLabel}) por ${cond}. Su actitud aporta favorablemente al clima de aula y al aprendizaje del grupo.`;
  }

  const formClause = form ? ` y, como acción formativa, ${form}` : "";

  if (cat === "leve") {
    return `Con fecha ${f} en ${place}, ${art} ${studentLabel} (${courseLabel}) ${cond}. Como medida se realiza ${med}${formClause}.`;
  }
  if (cat === "grave") {
    return `Con fecha ${f} en ${place}, ${art} ${studentLabel} (${courseLabel}) ${cond}, situación que afecta la sana convivencia del grupo. Se realiza ${med}${formClause}; se informa a Profesor Jefe e Inspectoría para el seguimiento correspondiente.`;
  }
  if (cat === "muy_grave") {
    return `Con fecha ${f} en ${place}, se registra una situación grave que involucra ${alA} ${studentLabel} (${courseLabel}): ${cond}. Se adopta ${med}${formClause} y se informa de inmediato a Inspectoría, Convivencia Escolar y Dirección para el resguardo y revisión conforme a protocolo.`;
  }
  if (cat === "citacion") {
    const formNote = form ? ` Se orientará ${form}.` : "";
    return `Estimado/a apoderado/a de ${studentLabel} (${courseLabel}): junto con saludar, se solicita su asistencia a entrevista el día ${f} en ${place}, con el fin de conversar sobre ${cond} y acordar apoyos en conjunto para acompañar ${alA}.${formNote} Se agradece confirmar asistencia. Atentamente, Teacher Fernando Barría.`;
  }
  if (cat === "entrevista") {
    const formNote = form ? ` Asimismo, se establece como acción formativa ${form}.` : "";
    return `Con fecha ${f} en ${place}, se realiza entrevista con apoderado/a de ${studentLabel} (${courseLabel}) para abordar ${cond}. Tras revisar la situación en conjunto, se acuerda: ${med}.${formNote} Se deja registro para seguimiento posterior.`;
  }
  const formDer = form ? ` Acción formativa sugerida: ${form}.` : "";
  return `Se informa a Convivencia Escolar / Inspectoría antecedente ocurrido el ${f} en ${place} respecto ${delDe} ${studentLabel} (${courseLabel}): ${cond}. Medida inicial realizada: ${med}.${formDer} Se deriva para su revisión y seguimiento correspondiente.`;
}

function detectRiceProtocols(d: SintesisPayload): RiceProtocol[] {
  const rice = state.rice;
  if (!rice) return [];
  const textToScan = normAscii(
    `${state.riceDraft.causalId} ${state.riceDraft.conducta} ${state.riceDraft.medida} ${state.riceDraft.text} ${composeRiceText(d)}`,
  );
  return rice.protocols.filter((p) => p.keywords.some((kw) => textToScan.includes(normAscii(kw))));
}

async function copyRiceText() {
  const txt = (document.getElementById("ricePreviewInput") as HTMLTextAreaElement | null)?.value || state.riceDraft.text;
  try {
    await navigator.clipboard.writeText(txt);
    showToast("Texto copiado para pegar en LIRMI.", "ok");
  } catch {
    const ta = document.getElementById("ricePreviewInput") as HTMLTextAreaElement | null;
    if (ta) {
      ta.select();
      document.execCommand("copy");
      showToast("Texto copiado al portapapeles.", "ok");
    }
  }
}

async function saveCurrentRiceRecord(d: SintesisPayload) {
  if (!state.rice) return;
  const { courseLabel, studentLabel } = getRiceStudentLabel(d);
  const causalObj = state.rice.causales.find((c) => c.id === state.riceDraft.causalId);
  const alerts = detectRiceProtocols(d).map((p) => p.title);
  const txt = (document.getElementById("ricePreviewInput") as HTMLTextAreaElement | null)?.value || state.riceDraft.text || composeRiceText(d);
  try {
    const res = await app.callServerTool({
      name: "save_rice_record",
      arguments: {
        record: {
          id: state.riceDraft.id || undefined,
          category: state.riceDraft.category,
          course: courseLabel,
          student_label: studentLabel,
          causal_label: causalObj?.label || state.riceDraft.category,
          date: formatDateCl(state.riceDraft.date),
          place: state.riceDraft.place,
          text: txt,
          protocols: alerts,
          status: state.riceDraft.status || "Registrado",
        },
      },
    });
    const sc = res?.structuredContent as { records?: RiceRecord[] } | undefined;
    if (sc?.records && state.rice) {
      state.rice.records = sc.records;
      state.riceLogOpen = true;
      showToast("Guardado en bitácora local RICE.", "ok");
      render();
    }
  } catch (err) {
    showToast("Error guardando bitácora: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

async function deleteRiceRecordItem(recordId: string) {
  try {
    const res = await app.callServerTool({
      name: "delete_rice_record",
      arguments: { record_id: recordId },
    });
    const sc = res?.structuredContent as { records?: RiceRecord[] } | undefined;
    if (sc?.records && state.rice) {
      state.rice.records = sc.records;
      showToast("Registro eliminado de bitácora.", "info");
      render();
    }
  } catch (err) {
    showToast("Error eliminando registro: " + (err instanceof Error ? err.message : String(err)), "error");
  }
}

function renderRiceTab(d: SintesisPayload): string {
  const rice = state.rice;
  if (!rice) {
    return `<section class="fp-panel fp-empty">Cargando catálogo RICE...</section>`;
  }

  const course = d.courses.find((c) => String(c.idx) === state.riceDraft.courseIdx) || d.courses[0];
  if (course && !state.riceDraft.studentName && course.students.length) {
    state.riceDraft.studentName = course.students[0].nombre;
  }
  if (!state.riceDraft.textEdited) {
    state.riceDraft.text = composeRiceText(d);
  }

  const causalesCat = rice.causales.filter((c) => c.cat === state.riceDraft.category);
  const { courseLabel, studentLabel, ageGroup, resolvedGender } = getRiceStudentLabel(d);
  const detectedProtocols = detectRiceProtocols(d);
  const canMsg = Boolean(state.caps?.message);

  const rulesQ = normAscii(state.riceRulesQuery.trim());
  const filteredRules = rice.rules.filter(
    (r) => !rulesQ || normAscii(`${r.art} ${r.title} ${r.summary}`).includes(rulesQ),
  );

  const catObj = rice.categories.find((c) => c.id === state.riceDraft.category);

  return `
    <div class="fp-stack">
      <section class="fp-panel fp-stack">
        <div class="fp-rice-top">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Asistente Orientativo RICE</h2>
            <div class="fp-sub">${esc(ageGroup)} · Clasificación orientativa, no reemplaza a Inspectoría, Convivencia ni Dirección.</div>
          </div>
          <div class="fp-chip-group">
            <button type="button" id="btnToggleRiceRules" class="fp-btn fp-btn-sm ${state.riceRulesOpen ? "is-open" : ""}">${ICONS.sliders} Consultar Reglas RICE</button>
            <button type="button" id="btnToggleRiceLog" class="fp-btn fp-btn-sm ${state.riceLogOpen ? "is-open" : ""}">${ICONS.file} Bitácora (${rice.records.length})</button>
          </div>
        </div>

        ${
          state.riceRulesOpen
            ? `<div class="fp-mon-drawer fp-stack">
                 <input id="riceRulesSearch" type="search" value="${esc(state.riceRulesQuery)}" placeholder="Buscar artículo, atrasos, celular, 3 leves, plazos, DEC, TEA..." class="fp-input" />
                 <div class="fp-rice-rules-grid">
                   ${filteredRules
                     .map(
                       (r) => `
                     <div class="fp-rice-rule-card">
                       <div class="fp-rice-rule-art">${esc(r.art)} · ${esc(r.title)}</div>
                       <div class="fp-muted">${esc(r.summary)}</div>
                     </div>`,
                     )
                     .join("")}
                 </div>
               </div>`
            : ""
        }

        ${
          state.riceLogOpen
            ? `<div class="fp-mon-drawer fp-stack">
                 <div class="fp-popover-title">Bitácora local guardada (${rice.records.length})</div>
                 ${
                   rice.records.length
                     ? `<div class="fp-files-list">${rice.records
                         .slice(0, state.riceLogLimit)
                         .map(
                           (rec) => `
                         <div class="fp-file-row">
                           <div class="fp-file-info">
                             <span class="fp-course-chip">${esc(rec.category.toUpperCase())}</span>
                             <span class="fp-file-name">${esc(rec.student_label)} · ${esc(rec.course)}</span>
                             <span class="fp-muted fp-file-size">${esc(rec.date)}</span>
                           </div>
                           <div class="fp-chip-group">
                             <button type="button" class="fp-btn fp-btn-ghost fp-btn-sm" data-rice-load="${esc(rec.id)}">Cargar</button>
                             <button type="button" class="fp-btn fp-btn-ghost fp-btn-sm" data-rice-del="${esc(rec.id)}">Borrar</button>
                           </div>
                         </div>`,
                         )
                         .join("")}</div>
                       ${
                         rice.records.length > state.riceLogLimit
                           ? `<button type="button" id="btnRiceShowMore" class="fp-btn fp-btn-sm">Mostrar más (${rice.records.length - state.riceLogLimit} restantes)</button>`
                           : ""
                       }`
                     : '<div class="fp-muted">No hay registros guardados aún. Solo se guardan si presionas "Guardar en bitácora".</div>'
                 }
               </div>`
            : ""
        }
      </section>

      <div class="fp-grid-2">
        <section class="fp-panel fp-stack">
          <div class="fp-rice-row-2">
            <label class="fp-field">
              <span>Curso</span>
              <select id="riceCourseSel" class="fp-select">
                ${d.courses.map((c) => `<option value="${c.idx}" ${String(c.idx) === state.riceDraft.courseIdx ? "selected" : ""}>${esc(c.name)}</option>`).join("")}
              </select>
            </label>
            <label class="fp-field">
              <span>Estudiante</span>
              <select id="riceStudentSel" class="fp-select">
                ${(course?.students || []).map((s) => `<option value="${esc(s.nombre)}" ${s.nombre === state.riceDraft.studentName ? "selected" : ""}>${s.n_lista}. ${esc(s.nombre)}</option>`).join("")}
              </select>
            </label>
          </div>

          <div class="fp-rice-row-2">
            <label class="fp-field">
              <span>Categoría RICE</span>
              <select id="riceCatSel" class="fp-select">
                ${rice.categories.map((c) => `<option value="${esc(c.id)}" ${c.id === state.riceDraft.category ? "selected" : ""}>${esc(c.label)}</option>`).join("")}
              </select>
            </label>
            <label class="fp-field">
              <span>Trato e identidad</span>
              <div style="display:flex; gap:6px; flex-wrap:wrap">
                <div class="fp-seg" role="group" aria-label="Género del estudiante">
                  <button type="button" class="fp-seg-btn ${resolvedGender === "M" ? "is-active" : ""}" data-rice-gender="M">El</button>
                  <button type="button" class="fp-seg-btn ${resolvedGender === "F" ? "is-active" : ""}" data-rice-gender="F">La</button>
                </div>
                <div class="fp-seg" role="group" aria-label="Formato nombre en texto">
                  <button type="button" class="fp-seg-btn ${state.riceDraft.nameMode === "full" ? "is-active" : ""}" data-rice-namemode="full">Nombre</button>
                  <button type="button" class="fp-seg-btn ${state.riceDraft.nameMode === "initials" ? "is-active" : ""}" data-rice-namemode="initials">Iniciales</button>
                </div>
              </div>
            </label>
          </div>

          <label class="fp-field">
            <span>Causal / Motivo RICE frecuente</span>
            <select id="riceCausalSel" class="fp-select">
              ${causalesCat.map((c) => `<option value="${esc(c.id)}" ${c.id === state.riceDraft.causalId ? "selected" : ""}>${esc(c.label)}</option>`).join("")}
            </select>
          </label>

          <div class="fp-rice-row-2">
            <label class="fp-field">
              <span>Fecha</span>
              <input id="riceDateInp" type="date" value="${esc(state.riceDraft.date)}" class="fp-input" />
            </label>
            <label class="fp-field">
              <span>Lugar / Instancia</span>
              <input id="ricePlaceInp" type="text" value="${esc(state.riceDraft.place)}" class="fp-input" />
            </label>
          </div>

          <label class="fp-field">
            <span>Conducta observable / Hechos objetivos</span>
            <textarea id="riceConductaInp" rows="2" class="fp-textarea">${esc(state.riceDraft.conducta)}</textarea>
          </label>

          <label class="fp-field">
            <span>Medida inmediata / Acuerdos</span>
            <input id="riceMedidaInp" type="text" value="${esc(state.riceDraft.medida)}" class="fp-input" />
          </label>

          ${
            state.riceDraft.category !== "positiva"
              ? `<div class="fp-stack" style="gap:6px">
                   <label class="fp-field">
                     <span>Acción formativa (sugerida por defecto)</span>
                     <select id="riceFormativeSel" class="fp-select">
                       ${(rice.formativas || [])
                         .map(
                           (fo) =>
                             `<option value="${esc(fo.text)}" ${fo.text === state.riceDraft.formativa ? "selected" : ""}>${esc(fo.label)}</option>`,
                         )
                         .join("")}
                       ${
                         state.riceDraft.formativa &&
                         !(rice.formativas || []).some((fo) => fo.text === state.riceDraft.formativa)
                           ? `<option value="${esc(state.riceDraft.formativa)}" selected>Personalizada</option>`
                           : ""
                       }
                     </select>
                   </label>
                   <input id="riceFormativeInp" type="text" value="${esc(state.riceDraft.formativa)}" placeholder="O escribir acción formativa específica (opcional)..." class="fp-input" aria-label="Detalle de acción formativa" />
                 </div>`
              : ""
          }
        </section>

        <section class="fp-panel fp-stack">
          <div class="fp-chart-head">
            <div style="display:flex; align-items:center; gap:7px; flex-wrap:wrap">
              <h3 class="fp-panel-title" style="margin:0">Texto listo para LIRMI</h3>
              <span class="fp-pill fp-pill-${esc(catObj?.tone || "warn")}">${esc(catObj?.label || "Orientativo")}</span>
            </div>
            <button type="button" id="btnRiceResetText" class="fp-btn fp-btn-ghost fp-btn-sm">Restaurar</button>
          </div>

          ${
            detectedProtocols.length
              ? `<div class="fp-rice-alerts">
                   ${detectedProtocols
                     .map(
                       (p) => `
                     <div class="fp-rice-alert is-${esc(p.severity)}">
                       <strong>Alerta Protocolo: ${esc(p.title)}</strong>
                       <div>${esc(p.guidance)}</div>
                     </div>`,
                     )
                     .join("")}
                 </div>`
              : ""
          }

          <textarea id="ricePreviewInput" rows="9" class="fp-textarea fp-rice-preview">${esc(state.riceDraft.text)}</textarea>

          <div class="fp-chip-group">
            <button type="button" id="btnRiceCopy" class="fp-btn fp-btn-primary">${ICONS.check} Copiar para LIRMI</button>
            <button type="button" id="btnRiceSave" class="fp-btn">${ICONS.save} Guardar en bitácora</button>
            ${canMsg ? `<button type="button" id="btnRiceAI" class="fp-btn">${ICONS.sparkles} Afinar con IA</button>` : ""}
          </div>

          <div class="fp-muted fp-pend-sub">
            Vista previa preparada para <strong>${esc(studentLabel)}</strong> (${esc(courseLabel)}). Revisa hechos objetivos antes de pegar en LIRMI.
          </div>
        </section>
      </div>
    </div>`;
}

function renderConfigTab(): string {
  const cfg = state.desktopConfig;
  if (!cfg) {
    return `<section class="fp-panel"><div class="fp-empty">Cargando configuración del equipo...</div></section>`;
  }

  const folderRows: { key: "plantillas" | "pie" | "sintesis" | "monitoreos"; label: string; hint: string }[] = [
    { key: "plantillas", label: "Plantillas DOCX", hint: "Plantillas personalizadas de Monitoreos u otros informes." },
    { key: "pie", label: "Recursos / Nóminas PIE", hint: "Carpeta donde guardas archivos PDF de estudiantes PIE." },
    { key: "sintesis", label: "Exportaciones Síntesis", hint: "Reportes DOCX y PDF generados en Síntesis / Eximidos / Rojos." },
    { key: "monitoreos", label: "Exportaciones Monitoreos", hint: "Informes de monitoreo institucional en DOCX y PDF." },
  ];

  const foldersHtml = folderRows
    .map((row) => {
      const val = state.folderDrafts[row.key] ?? cfg.folders[row.key];
      const cloudWarn = cfg.cloud_warnings?.[row.key];
      return `
        <div class="fp-panel" style="padding:12px;background:var(--fp-canvas)">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px">
            <strong>${esc(row.label)}</strong>
            <span class="fp-muted" style="font-size:12px">${esc(row.hint)}</span>
          </div>
          <div class="fp-inline-form" style="gap:6px">
            <input type="text" class="fp-input" data-folder-input="${row.key}" value="${esc(val)}" />
            <button type="button" class="fp-btn fp-btn-sm" data-browse-folder="${row.key}" ${state.busy ? "disabled" : ""}>Examinar...</button>
            <button type="button" class="fp-btn fp-btn-sm" data-open-folder="${row.key}">${ICONS.folder} Abrir</button>
          </div>
          ${cloudWarn ? `<div class="fp-muted" style="font-size:11.5px;color:var(--fp-yellow-txt);margin-top:4px">Aviso: esta ruta está dentro de una carpeta sincronizada en la nube. Los datos de alumnos siguen guardándose fuera de la nube en <code>data\\</code>.</div>` : ""}
        </div>`;
    })
    .join("");

  const reqs = cfg.requirements;
  const reqRowsHtml = reqs.items
    .map((item) => {
      const badge = item.installed
        ? `<span class="fp-badge is-ok">Instalado</span>`
        : item.required
          ? `<span class="fp-badge is-bad">Falta (requerido)</span>`
          : `<span class="fp-badge is-warn">No detectado (opcional)</span>`;
      const installBtn =
        !item.installed && item.can_install && item.install_key
          ? `<div style="display:flex;gap:6px;flex-wrap:wrap">
               <button type="button" class="fp-btn fp-btn-primary fp-btn-sm" data-install-req="${esc(item.install_key)}" data-install-method="auto" ${state.busy ? "disabled" : ""}>
                 ${reqs.winget ? "Instalar (WinGet)" : "Abrir descarga oficial"}
               </button>
               ${
                 reqs.winget && item.official_url
                   ? `<button type="button" class="fp-btn fp-btn-sm" data-install-req="${esc(item.install_key)}" data-install-method="url" ${state.busy ? "disabled" : ""}>Descarga oficial</button>`
                   : ""
               }
             </div>`
          : "";
      return `
        <div class="fp-panel" style="padding:12px;background:var(--fp-canvas);display:grid;gap:6px">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
            <strong>${esc(item.label)}</strong>
            ${badge}
          </div>
          <div class="fp-muted" style="font-size:12px">${esc(item.detail)}</div>
          <div style="font-size:12.5px"><strong>Qué afecta:</strong> ${esc(item.impact)}</div>
          ${installBtn}
        </div>`;
    })
    .join("");

  const upd = state.updateInfo;
  const lastSt = cfg.last_update_status;
  return `
    <div class="fp-stack">
      <section class="fp-panel fp-stack">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Carpetas de trabajo en este equipo</h2>
            <div class="fp-sub">Ubicación local base: <code>${esc(cfg.app_root)}</code> · Se conserva intacta al actualizar.</div>
          </div>
          <button type="button" id="btnOpenDocsRootCfg" class="fp-btn fp-btn-primary fp-btn-sm">${ICONS.folder} Abrir Documentos Institucionales</button>
        </div>
        <div class="fp-stack">${foldersHtml}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" id="btnSaveFolders" class="fp-btn fp-btn-primary fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.save} Guardar carpetas</button>
          <button type="button" id="btnResetFolders" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>Restaurar rutas por defecto</button>
        </div>
      </section>

      <section class="fp-panel fp-stack">
        <div>
          <h2 class="fp-panel-title" style="margin:0">Requisitos del sistema</h2>
          <div class="fp-sub">Comprobación de Python, navegador compatible y LibreOffice. WinGet disponible: <strong>${reqs.winget ? "Sí" : "No (se usará descarga oficial)"}</strong>.</div>
        </div>
        <div class="fp-stack">${reqRowsHtml}</div>
        <div>
          <button type="button" id="btnCheckReqs" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.refresh} Comprobar requisitos</button>
        </div>
      </section>

      <section class="fp-panel fp-stack">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Actualizaciones (GitHub Releases)</h2>
            <div class="fp-sub">Versión instalada: <strong>v${esc(cfg.version)}</strong> · Repositorio público: <code>${esc(cfg.github_repo)}</code></div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" id="btnCheckUpdates" class="fp-btn fp-btn-primary fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.refresh} Buscar actualizaciones</button>
            ${
              cfg.has_rollback && cfg.self_update_supported
                ? `<button type="button" id="btnRollbackUpdate" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>Volver a v${esc(cfg.rollback_version)}</button>`
                : ""
            }
          </div>
        </div>
        ${
          lastSt
            ? `<div class="fp-muted" style="font-size:12px">Último registro de actualización (${esc(lastSt.timestamp)}): ${lastSt.ok ? "OK" : "Error"} (${esc(lastSt.action)} → v${esc(lastSt.version)}${lastSt.error ? ` · ${esc(lastSt.error)}` : ""})</div>`
            : ""
        }
        ${
          upd
            ? `<div class="fp-panel" style="padding:12px;background:var(--fp-canvas);display:grid;gap:8px">
                 <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
                   <strong>${esc(upd.message || "")}</strong>
                   <span class="fp-badge ${upd.update_available ? "is-warn" : "is-ok"}">Última: v${esc(upd.latest_version)}</span>
                 </div>
                 ${upd.sha256 ? `<div class="fp-muted" style="font-size:11.5px">SHA-256 verificado: <code>${esc(upd.sha256)}</code></div>` : ""}
                 ${upd.release_notes ? `<pre style="margin:0;white-space:pre-wrap;font-size:12px;color:var(--fp-muted)">${esc(upd.release_notes)}</pre>` : ""}
                 <div style="display:flex;gap:8px;flex-wrap:wrap">
                   ${
                     upd.update_available && upd.self_update_supported
                       ? `<button type="button" id="btnApplyUpdate" class="fp-btn fp-btn-primary fp-btn-sm" ${state.busy ? "disabled" : ""}>Actualizar ahora</button>`
                       : ""
                   }
                   ${
                     upd.html_url
                       ? `<a href="${esc(upd.html_url)}" target="_blank" rel="noopener noreferrer" class="fp-btn fp-btn-sm">${ICONS.external} Ver en GitHub Releases</a>`
                       : ""
                   }
                 </div>
               </div>`
            : ""
        }
      </section>

      <section class="fp-panel fp-stack">
        <div>
          <h2 class="fp-panel-title" style="margin:0">Perfil local y privacidad de datos</h2>
          <div class="fp-sub">Los datos sincronizados desde Lirmi se guardan únicamente en <code>${esc(cfg.data_dir)}</code> (fuera de OneDrive, del repositorio y del instalador).</div>
        </div>
        <div class="fp-rice-row-2">
          <label class="fp-field">
            <span>Nombre del establecimiento (opcional para encabezados)</span>
            <input id="profileSchoolInp" type="text" class="fp-input" value="${esc(state.profileDraft.school_name)}" placeholder="Ej: Escuela / Liceo..." />
          </label>
          <label class="fp-field">
            <span>Nombre del docente (opcional; Lirmi lo completa al sincronizar)</span>
            <input id="profileTeacherInp" type="text" class="fp-input" value="${esc(state.profileDraft.teacher_name)}" placeholder="Ej: Prof. ..." />
          </label>
        </div>
        <label class="fp-field">
          <span>Repositorio GitHub de actualizaciones</span>
          <input id="profileRepoInp" type="text" class="fp-input" value="${esc(state.profileDraft.updates_repo || cfg.github_repo)}" />
        </label>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" id="btnSaveProfile" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.save} Guardar perfil</button>
          <button type="button" class="fp-btn fp-btn-sm" data-open-folder="data">${ICONS.folder} Abrir carpeta de datos</button>
        </div>
      </section>
    </div>`;
}

function renderTabBody(d: SintesisPayload): string {
  if (state.activeTab === "principal") return renderPrincipalTab(d);
  if (state.activeTab === "pendientes") return renderPendientesTab(d);
  if (state.activeTab === "monitoreos") return renderMonitoreosTab();
  if (state.activeTab === "rice") return renderRiceTab(d);
  if (state.activeTab === "config") return renderConfigTab();
  return renderSintesisTab(d);
}

function render() {
  const root = document.getElementById("app");
  if (!root) return;

  if (!state.data) {
    root.innerHTML = `
      <div class="fp-shell">
        <div class="fp-panel fp-skeleton-wrap" aria-busy="true">
          <div class="fp-skeleton fp-sk-lg"></div>
          <div class="fp-skeleton fp-sk-md"></div>
          <div class="fp-skeleton fp-sk-box"></div>
        </div>
      </div>`;
    return;
  }

  const d = state.data;
  const t = d.totals;
  const ptUniq = state.pendingTracker?.counts.unique_students_active ?? t.pend_students;
  const canMsg = Boolean(state.caps?.message);
  const canCtx = Boolean(state.caps?.updateModelContext);

  const filesHtml = (d.existing_files || [])
    .map(
      (f) => `
      <div class="fp-file-row">
        <div class="fp-file-info">
          <span class="fp-ext-badge">${esc(f.ext.toUpperCase())}</span>
          <span class="fp-file-name" title="${esc(f.name)}">${esc(f.name)}</span>
          <span class="fp-muted fp-num fp-file-size">${f.size_kb} KB</span>
        </div>
        <button type="button" class="fp-btn fp-btn-ghost fp-btn-sm" data-open-uri="${esc(f.uri)}">${ICONS.external} Abrir</button>
      </div>`,
    )
    .join("");

  const syncAsigOptions = state.lirmiOptions.asignaturas
    .map((a) => `<option value="${a.id}" ${String(a.id) === state.selectedAsigId ? "selected" : ""}>${esc(a.nombre)}</option>`)
    .join("");
  const syncPerOptions = state.lirmiOptions.periodos.length
    ? state.lirmiOptions.periodos
        .map((p) => `<option value="${p.id}" ${String(p.id) === state.selectedPeriodoId ? "selected" : ""}>${esc(p.nombre)}</option>`)
        .join("")
    : `<option value="" ${!state.selectedPeriodoId ? "selected" : ""}>Según nombre (${esc(state.selectedPeriodoQuery)})</option>
       <option value="1" ${state.selectedPeriodoId === "1" ? "selected" : ""}>1° Semestre</option>
       <option value="2" ${state.selectedPeriodoId === "2" ? "selected" : ""}>2° Semestre</option>`;

  const syncPopoverHtml =
    state.openPopover === "sync"
      ? `<div id="syncPopover" class="fp-popover fp-popover-wide" role="dialog" aria-label="Opciones de sincronización Lirmi">
           <div class="fp-popover-title">Origen de Datos y Asignatura Lirmi</div>
           <div class="fp-inline-form" style="gap:6px;margin-bottom:8px">
             <button type="button" id="btnLaunchCdp" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.external} Abrir Chrome Lirmi</button>
             <button type="button" id="btnInspectLirmi" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>${ICONS.refresh} Detectar asignaturas</button>
           </div>
           ${
             state.lirmiOptions.asignaturas.length
               ? `<label class="fp-field">
                    <span>Asignatura en Lirmi (${state.lirmiOptions.asignaturas.length} detectadas)</span>
                    <select id="syncAsigSelect" class="fp-select">
                      <option value="">-- Automática / usar texto --</option>
                      ${syncAsigOptions}
                    </select>
                  </label>`
               : ""
           }
           <label class="fp-field">
             <span>Nombre de asignatura (filtro)</span>
             <input id="syncAsigQueryInput" type="text" value="${esc(state.selectedAsigQuery || d.subject || "")}" placeholder="Ej: Matemática, Lenguaje, Inglés" class="fp-input" />
           </label>
           <label class="fp-field">
             <span>Periodo / Semestre</span>
             <select id="syncPeriodoSelect" class="fp-select">
               ${syncPerOptions}
             </select>
           </label>
           <button type="button" id="btnSyncSelectedCdp" class="fp-btn fp-btn-primary fp-btn-sm" style="margin-top:6px;width:100%" ${state.busy ? "disabled" : ""}>${ICONS.refresh} Sincronizar asignatura</button>
           <div class="fp-divider"></div>
           <label class="fp-field">
             <span>O reprocesar carpeta .xls local</span>
             <div class="fp-inline-form">
               <input id="xlsFolderInput" type="text" value="${esc(state.xlsFolderDraft)}" placeholder="Ej: D:\\Descargas\\Lirmi_2026" class="fp-input" />
               <button type="button" id="btnReprocess" class="fp-btn fp-btn-sm" ${state.busy ? "disabled" : ""}>Reprocesar</button>
             </div>
           </label>
           ${
             canMsg
               ? `<div class="fp-divider"></div>
                  <button type="button" id="btnSyncLirmi" class="fp-btn">${ICONS.refresh} Sincronizar vía Navegador IA</button>`
               : ""
           }
         </div>`
      : "";

  const docsPopoverHtml =
    state.openPopover === "docs"
      ? `<div id="docsPopover" class="fp-popover fp-popover-docs" role="dialog" aria-label="Generar documentos y abrir archivos">
           <div class="fp-docs-head">
             <div class="fp-popover-title">Documentos Síntesis (0 tokens IA)</div>
             <button type="button" id="btnCloseDocs" class="fp-btn fp-btn-ghost fp-btn-sm">Cerrar</button>
           </div>
           <label class="fp-field">
             <span>Carpeta destino</span>
             <div class="fp-inline-form">
               <input id="outDirInput" type="text" value="${esc(state.outDirDraft || d.out_dir)}" class="fp-input" />
               <button type="button" id="btnOpenOutDir" class="fp-btn fp-btn-sm" title="Abrir carpeta destino">${ICONS.folder} Abrir</button>
             </div>
           </label>
           <div style="display:flex;justify-content:flex-end;margin-bottom:4px">
             <button type="button" id="btnOpenDocsRoot" class="fp-btn fp-btn-ghost fp-btn-sm">${ICONS.folder} Abrir Documentos Institucionales</button>
           </div>
           <div class="fp-btn-grid">
             <button type="button" class="fp-btn fp-btn-primary fp-btn-sm" data-gen="all" ${state.busy ? "disabled" : ""}>${ICONS.file} Generar Todos</button>
             <button type="button" class="fp-btn fp-btn-sm" data-gen="eximidos" ${state.busy ? "disabled" : ""}>Eximidos Síntesis</button>
             <button type="button" class="fp-btn fp-btn-sm" data-gen="clean_list" ${state.busy ? "disabled" : ""}>Lista Verde/Rosado</button>
             <button type="button" class="fp-btn fp-btn-sm" data-gen="pendientes" ${state.busy ? "disabled" : ""}>Notas Pendientes</button>
             <button type="button" class="fp-btn fp-btn-sm" data-gen="rojos" ${state.busy ? "disabled" : ""}>Promedios Rojos (x̄F)</button>
             <button type="button" class="fp-btn fp-btn-sm" data-gen="visual" ${state.busy ? "disabled" : ""}>Informe Visual (PDF)</button>
           </div>
           ${
             canMsg || canCtx
               ? `<div class="fp-chip-group">
                    ${canMsg ? `<button type="button" id="btnSendGmail" class="fp-btn fp-btn-sm">${ICONS.mail} Enviar por Gmail</button>` : ""}
                    ${canCtx ? `<button type="button" id="btnAttachCtx" class="fp-btn fp-btn-sm">${ICONS.sparkles} Adjuntar al chat</button>` : ""}
                  </div>`
               : ""
           }
           <div class="fp-divider"></div>
           <div class="fp-popover-title">Archivos en Carpeta (${d.existing_files?.length || 0})</div>
           <div class="fp-files-list">${filesHtml || '<div class="fp-empty">Sin archivos aún. Usa Generar Todos.</div>'}</div>
         </div>`
      : "";

  root.innerHTML = `
    <div class="fp-shell">
      <header class="fp-header">
        <div class="fp-brand">
          <img class="fp-mark" src="data:image/png;base64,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" alt="" />
          <div>
            <h1 class="fp-title">Centro Lirmi</h1>
            <div class="fp-sub">${esc(d.school_name || state.profileDraft.school_name || "Gestión Académica Local")} · ${esc(state.selectedAsigQuery || d.subject || "Sin asignatura")} · ${esc(d.updated_at || "Sin sincronizar")}</div>
          </div>
        </div>

        <div class="fp-controls">
          <button type="button" id="btnPickSubjectChip" class="fp-btn fp-btn-sm" title="Elegir asignatura y semestre de Lirmi">
            ${esc(state.selectedAsigQuery || d.subject || "Elegir asignatura")} ▾
          </button>
          <div class="fp-popover-anchor">
            <div class="fp-split-btn">
              <button type="button" id="btnSyncFastCdp" class="fp-btn fp-btn-primary fp-split-main" ${state.busy ? "disabled" : ""}>
                ${ICONS.refresh} Sincronizar rápido
              </button>
              <button type="button" id="btnSyncMenu" class="fp-btn fp-btn-primary fp-split-caret ${state.openPopover === "sync" ? "is-open" : ""}" aria-label="Más opciones de sincronización" aria-expanded="${state.openPopover === "sync"}" aria-haspopup="dialog">
                ${ICONS.chevron}
              </button>
            </div>
            ${syncPopoverHtml}
          </div>

          <div class="fp-popover-anchor">
            <button type="button" id="btnDocsToggle" class="fp-btn ${state.openPopover === "docs" ? "is-open" : ""}" aria-expanded="${state.openPopover === "docs"}" aria-haspopup="dialog">
              ${ICONS.folder} Documentos (${d.existing_files?.length || 0})
            </button>
            ${docsPopoverHtml}
          </div>
        </div>
      </header>

      <nav class="fp-tabs" role="tablist" aria-label="Módulos de Centro Lirmi">
        ${(
          [
            ["principal", "Principal"],
            ["sintesis", "Síntesis"],
            ["pendientes", `Pendientes (${ptUniq})`],
            ["monitoreos", "Monitoreos"],
            ["rice", "RICE"],
            ["config", "Configuración"],
          ] as const
        )
          .map(
            ([id, label]) =>
              `<button type="button" role="tab" aria-selected="${state.activeTab === id}" class="fp-tab ${state.activeTab === id ? "is-active" : ""}" data-tab="${id}">${label}</button>`,
          )
          .join("")}
      </nav>

      <div id="fpToast" role="status" aria-live="polite" class="fp-toast is-${state.toastTone} ${state.toast ? "is-visible" : ""}">${esc(state.toast)}</div>
      <main>${renderTabBody(d)}</main>
    </div>`;

  bindEvents();
}

function bindEvents() {
  document.querySelectorAll<HTMLElement>("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTab = btn.dataset.tab as typeof state.activeTab;
      state.openPopover = null;
      render();
    });
  });

  document.querySelectorAll<HTMLElement>("[data-go-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTab = (btn.dataset.goTab as typeof state.activeTab) || "principal";
      if (btn.dataset.monKey) {
        state.selectedMonKey = btn.dataset.monKey;
      }
      state.openPopover = null;
      render();
    });
  });

  // Principal course filter
  document.getElementById("principalCourseSelect")?.addEventListener("change", (e) => {
    state.courseFilter = (e.target as HTMLSelectElement).value;
    render();
  });
  document.getElementById("btnPrincipalCourseReset")?.addEventListener("click", () => {
    state.courseFilter = "ALL";
    render();
  });

  document.querySelectorAll<HTMLElement>("[data-go-rojos]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTab = "sintesis";
      state.sintesisView = "nomina";
      state.statusFilter = "ROJO";
      state.openPopover = null;
      render();
    });
  });

  // Header Split Sync + Docs popovers
  document.getElementById("btnSyncFastCdp")?.addEventListener("click", () => {
    state.openPopover = null;
    syncFastCdp();
  });
  document.getElementById("btnSyncMenu")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = state.openPopover === "sync" ? null : "sync";
    render();
  });
  document.getElementById("btnDocsToggle")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = state.openPopover === "docs" ? null : "docs";
    render();
  });
  document.getElementById("btnCloseDocs")?.addEventListener("click", () => {
    state.openPopover = null;
    render();
  });
  document.getElementById("outDirInput")?.addEventListener("input", (e) => {
    state.outDirDraft = (e.target as HTMLInputElement).value;
  });
  document.getElementById("xlsFolderInput")?.addEventListener("input", (e) => {
    state.xlsFolderDraft = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnLaunchCdp")?.addEventListener("click", launchChromeLirmi);
  document.getElementById("btnInspectLirmi")?.addEventListener("click", () => inspectLirmiOptions(false));
  document.getElementById("btnPickSubjectChip")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = state.openPopover === "sync" ? null : "sync";
    render();
  });
  document.getElementById("syncAsigSelect")?.addEventListener("change", (e) => {
    const val = (e.target as HTMLSelectElement).value;
    state.selectedAsigId = val;
    const found = state.lirmiOptions.asignaturas.find((a) => String(a.id) === val);
    if (found) state.selectedAsigQuery = found.nombre;
    render();
  });
  document.getElementById("syncAsigQueryInput")?.addEventListener("input", (e) => {
    state.selectedAsigQuery = (e.target as HTMLInputElement).value;
    state.selectedAsigId = "";
  });
  document.getElementById("syncPeriodoSelect")?.addEventListener("change", (e) => {
    const val = (e.target as HTMLSelectElement).value;
    state.selectedPeriodoId = val;
    const found = state.lirmiOptions.periodos.find((p) => String(p.id) === val);
    if (found) {
      state.selectedPeriodoQuery = found.nombre;
    } else if (val === "1") {
      state.selectedPeriodoQuery = "PRIMER SEMESTRE";
    } else if (val === "2") {
      state.selectedPeriodoQuery = "SEGUNDO SEMESTRE";
    }
  });
  document.getElementById("btnSyncSelectedCdp")?.addEventListener("click", () => {
    state.openPopover = null;
    syncFastCdp();
  });
  document.getElementById("btnOnboardLaunch")?.addEventListener("click", launchChromeLirmi);
  document.getElementById("btnOnboardInspect")?.addEventListener("click", () => inspectLirmiOptions(false));
  document.getElementById("onboardAsigSelect")?.addEventListener("change", (e) => {
    const val = (e.target as HTMLSelectElement).value;
    state.selectedAsigId = val;
    const found = state.lirmiOptions.asignaturas.find((a) => String(a.id) === val);
    if (found) state.selectedAsigQuery = found.nombre;
    render();
  });
  document.getElementById("onboardAsigInput")?.addEventListener("input", (e) => {
    state.selectedAsigQuery = (e.target as HTMLInputElement).value;
    state.selectedAsigId = "";
  });
  document.getElementById("btnOnboardSync")?.addEventListener("click", () => syncFastCdp());
  document.getElementById("btnReprocess")?.addEventListener("click", runReprocess);
  document.getElementById("btnSyncLirmi")?.addEventListener("click", () => {
    state.openPopover = null;
    sendToAgent("Usa lirmi-auto para descargar los Excel actualizados de los 10 cursos (NT1 a 8° Básico) desde libro.lirmi.com y reprocesa la carpeta en el Centro Lirmi.");
  });
  document.getElementById("btnSendGmail")?.addEventListener("click", () => {
    state.openPopover = null;
    sendToAgent(`Envía por Gmail los reportes actuales de la carpeta ${state.outDirDraft || state.data?.out_dir || ""}.`);
  });
  document.getElementById("btnOpenOutDir")?.addEventListener("click", () => {
    openDesktopFolder("sintesis", state.outDirDraft || state.data?.out_dir || "");
  });
  document.getElementById("btnOpenDocsRoot")?.addEventListener("click", () => {
    openDesktopFolder("docs_root");
  });
  document.getElementById("btnOpenDocsRootCfg")?.addEventListener("click", () => {
    openDesktopFolder("docs_root");
  });
  document.querySelectorAll<HTMLInputElement>("[data-folder-input]").forEach((inp) => {
    inp.addEventListener("input", () => {
      const k = inp.dataset.folderInput as keyof typeof state.folderDrafts;
      if (k in state.folderDrafts) state.folderDrafts[k] = inp.value;
    });
  });
  document.querySelectorAll<HTMLElement>("[data-browse-folder]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const k = btn.dataset.browseFolder as keyof typeof state.folderDrafts;
      if (k) browseFolderFor(k);
    });
  });
  document.querySelectorAll<HTMLElement>("[data-open-folder]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const k = btn.dataset.openFolder || "docs_root";
      const custom = k in state.folderDrafts ? state.folderDrafts[k as keyof typeof state.folderDrafts] : "";
      openDesktopFolder(k, custom);
    });
  });
  document.getElementById("btnSaveFolders")?.addEventListener("click", saveFoldersConfig);
  document.getElementById("btnResetFolders")?.addEventListener("click", resetFoldersConfig);
  document.getElementById("btnCheckReqs")?.addEventListener("click", checkSystemRequirements);
  document.querySelectorAll<HTMLElement>("[data-install-req]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const k = btn.dataset.installReq;
      const m = (btn.dataset.installMethod as "auto" | "url") || "auto";
      if (k) installSystemRequirement(k, m);
    });
  });
  document.getElementById("btnCheckUpdates")?.addEventListener("click", checkAppUpdates);
  document.getElementById("btnApplyUpdate")?.addEventListener("click", applyAppUpdate);
  document.getElementById("btnRollbackUpdate")?.addEventListener("click", rollbackAppUpdate);
  document.getElementById("profileSchoolInp")?.addEventListener("input", (e) => {
    state.profileDraft.school_name = (e.target as HTMLInputElement).value;
  });
  document.getElementById("profileTeacherInp")?.addEventListener("input", (e) => {
    state.profileDraft.teacher_name = (e.target as HTMLInputElement).value;
  });
  document.getElementById("profileRepoInp")?.addEventListener("input", (e) => {
    state.profileDraft.updates_repo = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnSaveProfile")?.addEventListener("click", saveProfileConfig);
  document.getElementById("btnAttachCtx")?.addEventListener("click", () => {
    state.openPopover = null;
    attachCourseContext();
  });
  document.querySelectorAll<HTMLElement>("[data-gen]").forEach((btn) => {
    btn.addEventListener("click", () => runGenerate([btn.dataset.gen || "all"]));
  });
  document.querySelectorAll<HTMLElement>("[data-open-uri]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const uri = btn.dataset.openUri;
      if (uri) openFileInPane(uri);
    });
  });

  // Síntesis events
  document.getElementById("courseSelect")?.addEventListener("change", (e) => {
    state.courseFilter = (e.target as HTMLSelectElement).value;
    render();
  });
  document.getElementById("btnRulesToggle")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = state.openPopover === "rules" ? null : "rules";
    render();
  });
  document.getElementById("btnCloseRules")?.addEventListener("click", () => {
    state.openPopover = null;
    render();
  });
  document.getElementById("btnApplyParams")?.addEventListener("click", () => {
    const g = parseFloat((document.getElementById("inpGen") as HTMLInputElement).value);
    const p = parseFloat((document.getElementById("inpPie") as HTMLInputElement).value);
    const r = parseFloat((document.getElementById("inpRed") as HTMLInputElement).value);
    const c = (document.getElementById("chkComplete") as HTMLInputElement).checked;
    if (!Number.isNaN(g)) state.params.general_min = g;
    if (!Number.isNaN(p)) state.params.pie_min = p;
    if (!Number.isNaN(r)) state.params.red_max = r;
    state.params.require_complete = c;
    state.openPopover = null;
    fetchFullData(true);
  });
  document.querySelectorAll<HTMLElement>("[data-sintesis-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.sintesisView = (btn.dataset.sintesisView as typeof state.sintesisView) || "panorama";
      render();
    });
  });
  document.getElementById("btnJumpPendientes")?.addEventListener("click", () => {
    state.activeTab = "pendientes";
    render();
  });
  document.getElementById("btnJumpRojos")?.addEventListener("click", () => {
    state.sintesisView = "nomina";
    state.statusFilter = "ROJO";
    render();
  });
  document.querySelectorAll<HTMLElement>("[data-jump-course]").forEach((row) => {
    row.addEventListener("click", () => {
      state.courseFilter = row.dataset.jumpCourse || "ALL";
      state.activeTab = "sintesis";
      state.sintesisView = "nomina";
      render();
    });
  });
  document.getElementById("searchInput")?.addEventListener("input", (e) => {
    state.search = (e.target as HTMLInputElement).value;
    render();
    const el = document.getElementById("searchInput") as HTMLInputElement | null;
    if (el) {
      el.focus();
      el.setSelectionRange(el.value.length, el.value.length);
    }
  });
  document.querySelectorAll<HTMLElement>("[data-status]").forEach((chip) => {
    chip.addEventListener("click", () => {
      state.statusFilter = (chip.dataset.status as typeof state.statusFilter) || "ALL";
      render();
    });
  });

  // Pendientes events
  document.getElementById("pendingCourseSelect")?.addEventListener("change", (e) => {
    state.courseFilter = (e.target as HTMLSelectElement).value;
    render();
  });
  document.getElementById("pendingSearchInput")?.addEventListener("input", (e) => {
    state.pendingSearch = (e.target as HTMLInputElement).value;
    render();
    const el = document.getElementById("pendingSearchInput") as HTMLInputElement | null;
    if (el) {
      el.focus();
      el.setSelectionRange(el.value.length, el.value.length);
    }
  });
  document.querySelectorAll<HTMLElement>("[data-pending-filter]").forEach((chip) => {
    chip.addEventListener("click", () => {
      state.pendingFilter = (chip.dataset.pendingFilter as typeof state.pendingFilter) || "ACTIVE";
      render();
    });
  });
  document.getElementById("btnExportPending")?.addEventListener("click", exportPendingBackup);
  document.getElementById("btnImportPending")?.addEventListener("click", () => {
    (document.getElementById("inpImportPending") as HTMLInputElement | null)?.click();
  });
  document.getElementById("inpImportPending")?.addEventListener("change", (e) => {
    const file = (e.target as HTMLInputElement).files?.[0];
    if (file) importPendingBackupFile(file);
  });
  document.querySelectorAll<HTMLElement>("[data-pend-row]").forEach((tr) => {
    const rowKey = tr.dataset.pendRow || "";
    const selStatus = tr.querySelector<HTMLSelectElement>('[data-pend-field="status"]');
    const inpGrade = tr.querySelector<HTMLInputElement>('[data-pend-field="grade"]');
    const inpDate = tr.querySelector<HTMLInputElement>('[data-pend-field="date"]');
    const inpNotes = tr.querySelector<HTMLInputElement>('[data-pend-field="notes"]');

    const commit = (autoPromoteOnGrade = false) => {
      let st = selStatus?.value || "pendiente";
      const gStr = inpGrade?.value || "";
      if (autoPromoteOnGrade && st === "pendiente" && gStr.trim() !== "") {
        st = "rendida";
      }
      savePendingRowUpdate(rowKey, st, gStr, inpDate?.value || "", inpNotes?.value || "");
    };

    selStatus?.addEventListener("change", () => commit(false));
    inpGrade?.addEventListener("change", () => commit(true));
    inpDate?.addEventListener("change", () => commit(false));
    inpNotes?.addEventListener("change", () => commit(false));
  });

  // Monitoreos Master-Detail events
  const mc = state.monitoreos?.courses.find((c) => c.key === state.selectedMonKey) || state.monitoreos?.courses[0];
  document.getElementById("monCourseSel")?.addEventListener("change", (e) => {
    state.selectedMonKey = (e.target as HTMLSelectElement).value;
    state.selectedEvalName = "";
    state.selectedAnnualColKey = "";
    state.monBandOpen = null;
    state.showWithdrawnDrawer = false;
    state.monGenerated = [];
    render();
  });
  document.querySelectorAll<HTMLElement>("[data-mon-format]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const fmt = btn.dataset.monFormat as "evaluaciones" | "anual";
      if (fmt && fmt !== state.monFormat) {
        state.monFormat = fmt;
        state.monBandOpen = null;
        state.monGenerated = [];
        render();
      }
    });
  });
  document.querySelectorAll<HTMLElement>("[data-select-annual-col]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedAnnualColKey = btn.dataset.selectAnnualCol || "";
      state.monBandOpen = null;
      render();
    });
  });
  const ensureAnnualDraft = (courseKey: string) => {
    if (!state.monAnnualDrafts[courseKey]) {
      state.monAnnualDrafts[courseKey] = {
        unidad_0_objetivos: "",
        include_diagnostico: true,
        include_unidad_0: true,
        manual_columns: {},
        notes: {},
      };
    }
    return state.monAnnualDrafts[courseKey];
  };
  document.getElementById("chkAnualDiag")?.addEventListener("change", (e) => {
    if (!mc) return;
    const ad = ensureAnnualDraft(mc.key);
    ad.include_diagnostico = (e.target as HTMLInputElement).checked;
    if (!ad.include_diagnostico && state.selectedAnnualColKey === "diagnostico") {
      state.selectedAnnualColKey = "";
    }
    saveMonAnnual(mc, true).then(() => render());
  });
  document.getElementById("chkAnualUnidad0")?.addEventListener("change", (e) => {
    if (!mc) return;
    const ad = ensureAnnualDraft(mc.key);
    ad.include_unidad_0 = (e.target as HTMLInputElement).checked;
    saveMonAnnual(mc, true).then(() => render());
  });
  document.getElementById("monAnualOaInput")?.addEventListener("input", (e) => {
    if (!mc) return;
    const ad = ensureAnnualDraft(mc.key);
    if (!ad.notes[state.selectedAnnualColKey]) ad.notes[state.selectedAnnualColKey] = { oa_indicador: "", plan_remedial: "" };
    ad.notes[state.selectedAnnualColKey].oa_indicador = (e.target as HTMLTextAreaElement).value;
    state.monDirty = true;
  });
  document.getElementById("monAnualRemInput")?.addEventListener("input", (e) => {
    if (!mc) return;
    const ad = ensureAnnualDraft(mc.key);
    if (!ad.notes[state.selectedAnnualColKey]) ad.notes[state.selectedAnnualColKey] = { oa_indicador: "", plan_remedial: "" };
    ad.notes[state.selectedAnnualColKey].plan_remedial = (e.target as HTMLTextAreaElement).value;
    state.monDirty = true;
  });
  document.getElementById("monUnidad0Input")?.addEventListener("input", (e) => {
    if (!mc) return;
    const ad = ensureAnnualDraft(mc.key);
    ad.unidad_0_objetivos = (e.target as HTMLTextAreaElement).value;
    state.monDirty = true;
  });
  document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>("[data-anual-manual]").forEach((el) => {
    el.addEventListener("input", () => {
      if (!mc) return;
      const field = el.dataset.anualManual;
      if (!field) return;
      const ad = ensureAnnualDraft(mc.key);
      if (!ad.manual_columns[state.selectedAnnualColKey]) ad.manual_columns[state.selectedAnnualColKey] = {};
      ad.manual_columns[state.selectedAnnualColKey][field] = el.value;
      state.monDirty = true;
    });
  });
  document.getElementById("btnSaveMonAnnual")?.addEventListener("click", () => {
    if (mc) saveMonAnnual(mc);
  });
  document.getElementById("btnImportMonSem1")?.addEventListener("click", () => {
    if (mc) importMonSem1Excel(mc);
  });
  document.getElementById("monSem1SynSel")?.addEventListener("change", (e) => {
    if (mc) setMonSem1Synthesis(mc, (e.target as HTMLSelectElement).value);
  });
  document.getElementById("btnClearMonSem1")?.addEventListener("click", () => {
    if (mc) clearMonSem1Excel(mc);
  });
  document.getElementById("btnToggleMonTools")?.addEventListener("click", () => {
    state.showMonTools = !state.showMonTools;
    render();
  });
  document.getElementById("monOutDirInput")?.addEventListener("input", (e) => {
    state.monOutDir = (e.target as HTMLInputElement).value;
  });
  document.querySelectorAll<HTMLElement>("[data-select-eval]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedEvalName = btn.dataset.selectEval || "";
      state.monBandOpen = null;
      render();
    });
  });
  document.querySelectorAll<HTMLElement>("[data-toggle-band]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const band = btn.dataset.toggleBand as typeof state.monBandOpen;
      state.monBandOpen = state.monBandOpen === band ? null : band;
      render();
    });
  });
  document.getElementById("btnCloseBandList")?.addEventListener("click", () => {
    state.monBandOpen = null;
    render();
  });
  document.getElementById("monOaInput")?.addEventListener("input", (e) => {
    if (!mc) return;
    if (!state.monDrafts[mc.key]) state.monDrafts[mc.key] = {};
    if (!state.monDrafts[mc.key][state.selectedEvalName]) {
      state.monDrafts[mc.key][state.selectedEvalName] = { oa_indicador: "", plan_remedial: "" };
    }
    state.monDrafts[mc.key][state.selectedEvalName].oa_indicador = (e.target as HTMLTextAreaElement).value;
    state.monDirty = true;
  });
  document.getElementById("monRemInput")?.addEventListener("input", (e) => {
    if (!mc) return;
    if (!state.monDrafts[mc.key]) state.monDrafts[mc.key] = {};
    if (!state.monDrafts[mc.key][state.selectedEvalName]) {
      state.monDrafts[mc.key][state.selectedEvalName] = { oa_indicador: "", plan_remedial: "" };
    }
    state.monDrafts[mc.key][state.selectedEvalName].plan_remedial = (e.target as HTMLTextAreaElement).value;
    state.monDirty = true;
  });
  document.getElementById("btnToggleWithdrawn")?.addEventListener("click", () => {
    state.showWithdrawnDrawer = !state.showWithdrawnDrawer;
    render();
  });
  document.querySelectorAll<HTMLInputElement>("[data-toggle-ret]").forEach((chk) => {
    chk.addEventListener("change", () => {
      if (mc) toggleMonWithdrawn(mc.key, Number(chk.dataset.toggleRet), chk.checked);
    });
  });
  document.getElementById("btnImportMon")?.addEventListener("click", importMonExcel);
  document.getElementById("btnToggleMonSynthesis")?.addEventListener("click", () => {
    if (!mc) return;
    const ev = mc.evaluations.find((e) => e.name === state.selectedEvalName) || mc.evaluations[0];
    if (ev && !ev.is_summary) {
      toggleMonSynthesis(mc.key, ev.name, !ev.is_synthesis);
    }
  });
  document.getElementById("btnSaveMonNotes")?.addEventListener("click", () => {
    if (mc) saveMonNotes(mc);
  });
  document.getElementById("btnExportMon")?.addEventListener("click", () => {
    if (mc) exportMonitoreo(mc);
  });
  document.getElementById("btnSuggestMonAI")?.addEventListener("click", () => {
    if (!mc) return;
    if (state.monFormat === "anual" && mc.annual) {
      const col = mc.annual.columns.find((c) => c.key === state.selectedAnnualColKey) || mc.annual.columns[0];
      sendToAgent(
        `Para ${col.name} del Monitoreo Anual de ${mc.curso} en ${mc.asignatura} (${mc.periodo}) [prom ${fmtGrade(col.average)}, ${col.counts.insuficiente} insuficientes, ${col.counts.elemental} elementales], sugiéreme OA/indicadores menos logrados, plan remedial breve y objetivos para Unidad 0.`,
      );
      return;
    }
    const ev = mc.evaluations.find((e) => e.name === state.selectedEvalName) || mc.evaluations[0];
    sendToAgent(
      `Para ${ev.name} del Monitoreo de ${mc.curso} en ${mc.asignatura} (${mc.periodo}) [prom ${fmtGrade(ev.average)}, ${ev.counts.insuficiente} insuficientes, ${ev.counts.elemental} elementales], sugiéreme OA/indicadores menos logrados y un plan remedial breve.`,
    );
  });

  // RICE 2025 events
  const dCur = state.data;
  document.getElementById("btnToggleRiceRules")?.addEventListener("click", () => {
    state.riceRulesOpen = !state.riceRulesOpen;
    render();
  });
  document.getElementById("riceRulesSearch")?.addEventListener("input", (e) => {
    state.riceRulesQuery = (e.target as HTMLInputElement).value;
    render();
    const el = document.getElementById("riceRulesSearch") as HTMLInputElement | null;
    if (el) {
      el.focus();
      el.setSelectionRange(el.value.length, el.value.length);
    }
  });
  document.getElementById("btnToggleRiceLog")?.addEventListener("click", () => {
    state.riceLogOpen = !state.riceLogOpen;
    render();
  });
  document.getElementById("btnRiceShowMore")?.addEventListener("click", () => {
    state.riceLogLimit += 50;
    render();
  });
  document.getElementById("riceCourseSel")?.addEventListener("change", (e) => {
    state.riceDraft.courseIdx = (e.target as HTMLSelectElement).value;
    const c = dCur?.courses.find((x) => String(x.idx) === state.riceDraft.courseIdx);
    state.riceDraft.studentName = c?.students[0]?.nombre || "";
    state.riceDraft.gender = "auto";
    state.riceDraft.textEdited = false;
    render();
  });
  document.getElementById("riceStudentSel")?.addEventListener("change", (e) => {
    state.riceDraft.studentName = (e.target as HTMLSelectElement).value;
    state.riceDraft.gender = "auto";
    state.riceDraft.textEdited = false;
    render();
  });
  document.querySelectorAll<HTMLElement>("[data-rice-gender]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.riceDraft.gender = (btn.dataset.riceGender as "M" | "F") || "auto";
      state.riceDraft.textEdited = false;
      render();
    });
  });
  document.getElementById("riceCatSel")?.addEventListener("change", (e) => {
    state.riceDraft.category = (e.target as HTMLSelectElement).value;
    const firstCausal = state.rice?.causales.find((c) => c.cat === state.riceDraft.category);
    if (firstCausal) {
      state.riceDraft.causalId = firstCausal.id;
      state.riceDraft.conducta = firstCausal.conducta;
      state.riceDraft.medida = firstCausal.medida;
      state.riceDraft.formativa = state.riceDraft.category === "positiva" ? "" : (firstCausal.formativa || "");
    }
    state.riceDraft.textEdited = false;
    render();
  });
  document.getElementById("riceCausalSel")?.addEventListener("change", (e) => {
    const cid = (e.target as HTMLSelectElement).value;
    state.riceDraft.causalId = cid;
    const found = state.rice?.causales.find((c) => c.id === cid);
    if (found) {
      state.riceDraft.conducta = found.conducta;
      state.riceDraft.medida = found.medida;
      state.riceDraft.formativa = state.riceDraft.category === "positiva" ? "" : (found.formativa || "");
    }
    state.riceDraft.textEdited = false;
    render();
  });
  document.querySelectorAll<HTMLElement>("[data-rice-namemode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.riceDraft.nameMode = (btn.dataset.riceNamemode as "full" | "initials") || "full";
      state.riceDraft.textEdited = false;
      render();
    });
  });
  document.getElementById("riceDateInp")?.addEventListener("change", (e) => {
    state.riceDraft.date = (e.target as HTMLInputElement).value;
    state.riceDraft.textEdited = false;
    render();
  });
  const preserveRiceInput = (id: string) => {
    render();
    const el = document.getElementById(id) as HTMLInputElement | HTMLTextAreaElement | null;
    if (el) {
      el.focus();
      const len = el.value.length;
      el.setSelectionRange(len, len);
    }
  };
  document.getElementById("ricePlaceInp")?.addEventListener("input", (e) => {
    state.riceDraft.place = (e.target as HTMLInputElement).value;
    if (!state.riceDraft.textEdited) preserveRiceInput("ricePlaceInp");
  });
  document.getElementById("riceConductaInp")?.addEventListener("input", (e) => {
    state.riceDraft.conducta = (e.target as HTMLTextAreaElement).value;
    if (!state.riceDraft.textEdited) preserveRiceInput("riceConductaInp");
  });
  document.getElementById("riceMedidaInp")?.addEventListener("input", (e) => {
    state.riceDraft.medida = (e.target as HTMLInputElement).value;
    if (!state.riceDraft.textEdited) preserveRiceInput("riceMedidaInp");
  });
  document.getElementById("riceFormativeSel")?.addEventListener("change", (e) => {
    state.riceDraft.formativa = (e.target as HTMLSelectElement).value;
    state.riceDraft.textEdited = false;
    render();
  });
  document.getElementById("riceFormativeInp")?.addEventListener("input", (e) => {
    state.riceDraft.formativa = (e.target as HTMLInputElement).value;
    if (!state.riceDraft.textEdited) preserveRiceInput("riceFormativeInp");
  });
  document.getElementById("ricePreviewInput")?.addEventListener("input", (e) => {
    state.riceDraft.text = (e.target as HTMLTextAreaElement).value;
    state.riceDraft.textEdited = true;
  });
  document.getElementById("btnRiceResetText")?.addEventListener("click", () => {
    state.riceDraft.textEdited = false;
    render();
  });
  document.getElementById("btnRiceCopy")?.addEventListener("click", copyRiceText);
  document.getElementById("btnRiceSave")?.addEventListener("click", () => {
    if (dCur) saveCurrentRiceRecord(dCur);
  });
  document.getElementById("btnRiceAI")?.addEventListener("click", () => {
    if (!dCur) return;
    const { courseLabel, studentLabel } = getRiceStudentLabel(dCur);
    sendToAgent(
      `Usa la skill rice-convivencia-escolar (RICE) para afinar esta situación de ${studentLabel} (${courseLabel}, categoría ${state.riceDraft.category}, fecha ${formatDateCl(state.riceDraft.date)}, lugar ${state.riceDraft.place}):\n"${state.riceDraft.text}"`,
    );
  });
  document.querySelectorAll<HTMLElement>("[data-rice-load]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rec = state.rice?.records.find((r) => r.id === btn.dataset.riceLoad);
      if (rec) {
        state.riceDraft.id = rec.id;
        state.riceDraft.category = rec.category;
        state.riceDraft.place = rec.place;
        state.riceDraft.text = rec.text;
        state.riceDraft.textEdited = true;
        render();
      }
    });
  });
  document.querySelectorAll<HTMLElement>("[data-rice-del]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rid = btn.dataset.riceDel;
      if (rid) deleteRiceRecordItem(rid);
    });
  });
}

// Close active header/rules popover on Escape or outside click
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && state.openPopover) {
    state.openPopover = null;
    render();
  }
});
document.addEventListener("click", (e) => {
  if (!state.openPopover) return;
  const target = e.target as Node;
  const map = {
    rules: ["rulesPopover", "btnRulesToggle"],
    sync: ["syncPopover", "btnSyncMenu"],
    docs: ["docsPopover", "btnDocsToggle"],
  } as const;
  const [popId, btnId] = map[state.openPopover];
  const pop = document.getElementById(popId);
  const btn = document.getElementById(btnId);
  if (pop && !pop.contains(target) && (!btn || !btn.contains(target))) {
    state.openPopover = null;
    render();
  }
});

// Register SDK handlers BEFORE connect()
app.ontoolinput = () => showToast("");
app.ontoolresult = () => fetchFullData();
app.ontoolcancelled = () => {
  state.busy = false;
  showToast("Operación cancelada.", "info");
  render();
};
app.onhostcontextchanged = (ctx) => {
  applyTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function boot() {
  render();
  // Allow local visual screenshot preview harness when window.__PREVIEW_DATA__ is injected
  const preview = (window as unknown as {
    __PREVIEW_DATA__?: {
      sintesis: SintesisPayload;
      monitoreos: MonitoreosPayload;
      pendingTracker?: PendingTrackerPayload;
      rice?: RicePayload;
    };
  }).__PREVIEW_DATA__;
  if (preview) {
    state.data = preview.sintesis;
    state.outDirDraft = preview.sintesis.out_dir || "";
    state.monitoreos = preview.monitoreos;
    if (preview.pendingTracker) state.pendingTracker = preview.pendingTracker;
    if (preview.rice) state.rice = preview.rice;
    if (preview.sintesis.courses.length) state.riceDraft.courseIdx = String(preview.sintesis.courses[0].idx);
    syncMonDrafts(preview.monitoreos);
    state.selectedMonKey = preview.monitoreos.courses[0]?.key || "";
    state.monOutDir = preview.monitoreos.default_out_dir;
    state.caps = { message: true, updateModelContext: true };
    render();
    return;
  }
  await app.connect();
  state.caps = (app.getHostCapabilities() as Record<string, unknown>) || {};
  const ctx = app.getHostContext();
  applyTheme(ctx?.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  await fetchFullData();
}

boot().catch((err) => {
  const root = document.getElementById("app");
  if (root) {
    root.innerHTML = `<div class="fp-shell"><div class="fp-panel fp-empty">Error iniciando Centro Lirmi: ${esc(err)}</div></div>`;
  }
});
