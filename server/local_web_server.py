"""Local standalone HTTP server + MCP Apps postMessage host bridge for Centro Lirmi."""

from __future__ import annotations

import argparse
import json
import logging
import os
import secrets
import signal
import sys
import threading
import urllib.parse
import urllib.request
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import app_paths  # noqa: E402
import version  # noqa: E402

PLUGIN_ROOT = app_paths.get_bundle_dir()
DEFAULT_DATA_DIR = app_paths.get_default_data_dir()
DEFAULT_PORT_START = 8840
DEFAULT_PORT_END = 8860
APP_NAME = version.APP_SLUG


def _resolve_default_data_dir() -> Path:
    return app_paths.get_default_data_dir()


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Servidor local standalone para Centro Lirmi.")
    parser.add_argument("--data-dir", default=str(_resolve_default_data_dir()))
    parser.add_argument("--port-start", type=int, default=DEFAULT_PORT_START)
    parser.add_argument("--port-end", type=int, default=DEFAULT_PORT_END)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    args, _ = parser.parse_known_args(argv)
    return args


DATA_DIR = _resolve_default_data_dir()

import types

# Stub fastmcp & mcp.types before importing app_server so startup takes ~1.5s instead of ~12s
# while reusing 100% of app_server.py's tool implementations directly.
if "fastmcp" not in sys.modules:
    _fastmcp_mod = types.ModuleType("fastmcp")

    class _StubFastMCP:
        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            pass

        def resource(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

        def tool(self, *_args: Any, **_kwargs: Any):
            return lambda fn: fn

        def run(self, *_args: Any, **_kwargs: Any) -> None:
            pass

    _fastmcp_mod.FastMCP = _StubFastMCP  # type: ignore[attr-defined]
    sys.modules["fastmcp"] = _fastmcp_mod

if "mcp.types" not in sys.modules:
    _mcp_mod = types.ModuleType("mcp")
    _mcp_types_mod = types.ModuleType("mcp.types")

    class _StubTextContent:
        def __init__(self, type: str = "text", text: str = "") -> None:
            self.type = type
            self.text = text

    class _StubCallToolResult:
        def __init__(
            self,
            content: list[Any],
            structuredContent: Any = None,
            isError: bool = False,
        ) -> None:
            self.content = content
            self.structuredContent = structuredContent
            self.isError = isError

    _mcp_types_mod.TextContent = _StubTextContent  # type: ignore[attr-defined]
    _mcp_types_mod.CallToolResult = _StubCallToolResult  # type: ignore[attr-defined]
    _mcp_mod.types = _mcp_types_mod  # type: ignore[attr-defined]
    sys.modules["mcp"] = _mcp_mod
    sys.modules["mcp.types"] = _mcp_types_mod

import app_server  # noqa: E402


def _unwrap_tool(obj: Any) -> Any:
    return getattr(obj, "fn", obj)


TOOL_REGISTRY = {
    name: _unwrap_tool(getattr(app_server, name))
    for name in (
        "open_sintesis_panel",
        "get_centro_dashboard",
        "get_sintesis_data",
        "generate_sintesis_reports",
        "reprocess_xls_folder",
        "get_monitoreos_data",
        "save_monitoreo_notes",
        "save_monitoreo_annual",
        "import_monitoreo_sem1_excel",
        "set_monitoreo_sem1_synthesis",
        "clear_monitoreo_sem1_excel",
        "import_monitoreo_excel",
        "toggle_monitoreo_withdrawn",
        "toggle_monitoreo_synthesis",
        "export_monitoreo_docx",
        "launch_lirmi_cdp",
        "inspect_lirmi_options",
        "sync_lirmi_fast_cdp",
        "get_pending_tracker",
        "update_pending_record",
        "export_pending_backup",
        "import_pending_backup",
        "get_rice_data",
        "save_rice_record",
        "delete_rice_record",
        "get_desktop_config",
        "save_desktop_folders",
        "reset_desktop_folders",
        "choose_desktop_folder",
        "open_desktop_folder",
        "save_desktop_profile",
        "check_system_requirements",
        "install_system_requirement",
        "check_app_updates",
        "apply_app_update",
        "rollback_app_update",
    )
}


def setup_logger(log_path: Path) -> logging.Logger:
    logger = logging.getLogger("centro_lirmi_web")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_path, maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)
    return logger


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _file_uri_to_path(uri: str) -> Path | None:
    if not uri:
        return None
    if uri.lower().startswith("file:///"):
        raw = urllib.parse.unquote(uri[8:])
        raw = raw.replace("/", os.sep)
        return Path(raw)
    if uri.lower().startswith("file://"):
        raw = urllib.parse.unquote(uri[7:])
        return Path(raw)
    return Path(uri)


def _serialize_tool_result(res: Any) -> dict[str, Any]:
    if isinstance(res, dict):
        return res
    content_out: list[dict[str, Any]] = []
    for item in getattr(res, "content", None) or []:
        if hasattr(item, "model_dump"):
            content_out.append(item.model_dump())
        elif isinstance(item, dict):
            content_out.append(item)
        else:
            content_out.append({"type": "text", "text": str(getattr(item, "text", item))})
    structured = getattr(res, "structuredContent", None)
    is_error = bool(getattr(res, "isError", False))
    return {
        "content": content_out,
        "structuredContent": structured,
        "isError": is_error,
    }


def build_host_html(token: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Centro Lirmi · Ferpalette</title>
  <link rel="icon" type="image/png" sizes="256x256" href="/icon-256.png" />
  <link rel="icon" type="image/x-icon" href="/favicon.ico" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="apple-touch-icon" href="/icon-256.png" />
  <style>
    html, body {{
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: #f6f1e8;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    }}
    iframe#centroFrame {{
      border: 0;
      width: 100%;
      height: 100%;
      display: block;
    }}
  </style>
</head>
<body>
  <iframe id="centroFrame" src="/app.html" title="Centro Lirmi"></iframe>
  <script>
    (function () {{
      const HOST_TOKEN = {json.dumps(token)};
      const frame = document.getElementById("centroFrame");

      function reply(id, result) {{
        if (!frame || !frame.contentWindow || id === undefined || id === null) return;
        frame.contentWindow.postMessage({{ jsonrpc: "2.0", id, result }}, location.origin);
      }}

      function replyError(id, message, code) {{
        if (!frame || !frame.contentWindow || id === undefined || id === null) return;
        frame.contentWindow.postMessage({{
          jsonrpc: "2.0",
          id,
          error: {{ code: code || -32000, message: String(message || "Error desconocido") }}
        }}, location.origin);
      }}

      async function postJson(url, body) {{
        const resp = await fetch(url, {{
          method: "POST",
          headers: {{
            "Content-Type": "application/json",
            "X-Centro-Token": HOST_TOKEN
          }},
          body: JSON.stringify(body || {{}})
        }});
        const data = await resp.json();
        if (!resp.ok) {{
          throw new Error(data && data.error ? data.error : ("HTTP " + resp.status));
        }}
        return data;
      }}

      window.addEventListener("message", async (event) => {{
        if (!frame || event.source !== frame.contentWindow || event.origin !== location.origin) return;
        const msg = event.data;
        if (msg && typeof msg === "object" && msg.type === "centro-lirmi-close-window") {{
          try {{ window.close(); }} catch (_e) {{}}
          document.body.innerHTML =
            '<div style="display:flex;align-items:center;justify-content:center;height:100vh;font-family:system-ui,sans-serif;background:#f8fafc;color:#1e293b;text-align:center;padding:24px"><div><h2 style="margin:0 0 8px">Actualizando Centro Lirmi…</h2><p style="margin:0;color:#64748b">Esta ventana se cerrará automáticamente y se abrirá la nueva versión.</p></div></div>';
          return;
        }}
        if (!msg || typeof msg !== "object" || msg.jsonrpc !== "2.0") return;

        const id = msg.id;
        const method = msg.method;
        const params = msg.params || {{}};

        if (method === "ui/initialize") {{
          reply(id, {{
            protocolVersion: params.protocolVersion || "2026-01-26",
            hostInfo: {{ name: "Centro Lirmi Standalone", version: {json.dumps(version.APP_VERSION)} }},
            hostCapabilities: {{
              openLinks: {{}},
              serverTools: {{}}
            }},
            hostContext: {{
              theme: "light",
              displayMode: "fullscreen",
              availableDisplayModes: ["fullscreen"],
              platform: "desktop",
              locale: "es-CL"
            }}
          }});
          return;
        }}

        if (method === "ui/notifications/initialized" || method === "ui/notifications/size-changed") {{
          return;
        }}

        if (method === "tools/call") {{
          try {{
            const toolResult = await postJson("/api/tool", {{
              name: params.name,
              arguments: params.arguments || {{}}
            }});
            reply(id, toolResult);
          }} catch (err) {{
            replyError(id, err instanceof Error ? err.message : String(err));
          }}
          return;
        }}

        if (method === "com.google.antigravity/toggle-aux-pane") {{
          try {{
            const res = await postJson("/api/open-file", {{ uri: params.uri || "" }});
            reply(id, {{ isError: !res.ok }});
          }} catch (err) {{
            reply(id, {{ isError: true }});
          }}
          return;
        }}

        if (method === "ui/open-link") {{
          const targetUrl = String(params.url || "");
          if (targetUrl.startsWith("file://")) {{
            try {{
              const res = await postJson("/api/open-file", {{ uri: targetUrl }});
              reply(id, {{ isError: !res.ok }});
            }} catch {{
              reply(id, {{ isError: true }});
            }}
          }} else if (/^https?:\\/\\//i.test(targetUrl)) {{
            window.open(targetUrl, "_blank", "noopener,noreferrer");
            reply(id, {{ isError: false }});
          }} else {{
            reply(id, {{ isError: true }});
          }}
          return;
        }}

        if (id !== undefined && id !== null) {{
          replyError(id, "Método no soportado en modo standalone: " + method, -32601);
        }}
      }});
    }})();
  </script>
</body>
</html>
"""


class CentroWebServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def server_bind(self) -> None:
        if os.name == "nt" and hasattr(socket := self.socket, "setsockopt"):
            import socket as _sock

            if hasattr(_sock, "SO_EXCLUSIVEADDRUSE"):
                try:
                    socket.setsockopt(_sock.SOL_SOCKET, _sock.SO_EXCLUSIVEADDRUSE, 1)
                except OSError:
                    pass
        super().server_bind()

    def __init__(self, server_address: tuple[str, int], handler_cls: type[BaseHTTPRequestHandler], state: dict[str, Any]):
        self.app_state = state
        super().__init__(server_address, handler_cls)


class CentroRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        self.server.app_state["logger"].info("%s - %s", self.client_address[0], format % args)

    def _send_bytes(self, status: int, content_type: str, payload: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, status: int, data: Any) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", raw)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        if length > 20 * 1024 * 1024:
            raise ValueError("Payload demasiado grande.")
        raw = self.rfile.read(length)
        parsed = json.loads(raw.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("Se esperaba un objeto JSON.")
        return parsed

    def _authorized(self) -> bool:
        expected = self.server.app_state["token"]
        got = self.headers.get("X-Centro-Token", "")
        return bool(got) and secrets.compare_digest(got, expected)

    def _valid_host(self) -> bool:
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_address[1]}"

    def do_GET(self) -> None:
        if not self._valid_host():
            self._send_json(HTTPStatus.FORBIDDEN, {"error": "Host no autorizado."})
            return
        path = urllib.parse.urlsplit(self.path).path
        if path == "/" or path == "/index.html":
            html = build_host_html(self.server.app_state["token"]).encode("utf-8")
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", html)
            return

        if path == "/app.html":
            app_html_path = PLUGIN_ROOT / "ui" / "app.html"
            if not app_html_path.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "No se encontró ui/app.html"})
                return
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", app_html_path.read_bytes())
            return

        if path == "/favicon.ico":
            ico_path = PLUGIN_ROOT / "assets" / "centro_lirmi.ico"
            if ico_path.is_file():
                self._send_bytes(HTTPStatus.OK, "image/x-icon", ico_path.read_bytes())
                return
            self._send_bytes(HTTPStatus.NO_CONTENT, "image/x-icon", b"")
            return

        if path == "/favicon.svg":
            svg_path = PLUGIN_ROOT / "assets" / "logo.svg"
            if svg_path.is_file():
                self._send_bytes(HTTPStatus.OK, "image/svg+xml; charset=utf-8", svg_path.read_bytes())
                return
            self._send_bytes(HTTPStatus.NO_CONTENT, "image/svg+xml", b"")
            return

        if path == "/icon-256.png":
            png_path = PLUGIN_ROOT / "assets" / "centro_lirmi.png"
            if png_path.is_file():
                self._send_bytes(HTTPStatus.OK, "image/png", png_path.read_bytes())
                return
            self._send_bytes(HTTPStatus.NO_CONTENT, "image/png", b"")
            return

        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "app": APP_NAME,
                    "version": version.APP_VERSION,
                    "pid": self.server.app_state["pid"],
                    "port": self.server.app_state["port"],
                    "data_dir": str(DATA_DIR),
                },
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Ruta no encontrada."})

    def do_POST(self) -> None:
        path = urllib.parse.urlsplit(self.path).path
        if not self._valid_host() or not self._authorized():
            self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Token inválido."})
            return

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        if path == "/api/tool":
            tool_name = body.get("name")
            arguments = body.get("arguments") or {}
            if not isinstance(tool_name, str) or tool_name not in TOOL_REGISTRY:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Tool desconocida: {tool_name}"})
                return
            if not isinstance(arguments, dict):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "arguments debe ser un objeto."})
                return
            try:
                fn = TOOL_REGISTRY[tool_name]
                with self.server.app_state["tool_lock"]:
                    result = fn(**arguments)
                self._send_json(HTTPStatus.OK, _serialize_tool_result(result))
            except Exception as exc:
                self.server.app_state["logger"].exception("Error ejecutando tool %s", tool_name)
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
            return

        if path == "/api/open-file":
            uri = str(body.get("uri") or "").strip()
            target = _file_uri_to_path(uri)
            if target is None or not target.exists():
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Archivo no encontrado."})
                return
            try:
                os.startfile(str(target))  # type: ignore[attr-defined]
                self._send_json(HTTPStatus.OK, {"ok": True, "path": str(target)})
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": str(exc)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Endpoint no encontrado."})


def check_existing_instance(runtime_state_path: Path) -> int | None:
    if not runtime_state_path.is_file():
        return None
    try:
        state = json.loads(runtime_state_path.read_text(encoding="utf-8"))
        port = int(state.get("port", 0))
        if port <= 0:
            return None
        url = f"http://127.0.0.1:{port}/api/health"
        with urllib.request.urlopen(url, timeout=1.2) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("app") == APP_NAME and data.get("ok"):
                    return port
    except Exception:
        return None
    return None


def bind_server(state: dict[str, Any], port_start: int, port_end: int) -> CentroWebServer:
    last_err: OSError | None = None
    for port in range(port_start, port_end + 1):
        try:
            srv = CentroWebServer(("127.0.0.1", port), CentroRequestHandler, state)
            state["port"] = srv.server_address[1]
            return srv
        except OSError as exc:
            last_err = exc
    raise RuntimeError(f"No hay puertos disponibles en {port_start}-{port_end}: {last_err}")


def main(argv: list[str] | None = None) -> int:
    global DATA_DIR
    args = _parse_args(argv)
    DATA_DIR = Path(args.data_dir)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    app_server.DATA_DIR = str(DATA_DIR)
    runtime_state_path = DATA_DIR / "centro_lirmi_runtime.json"
    log_path = DATA_DIR / "centro_lirmi_web.log"
    logger = setup_logger(log_path)

    existing_port = check_existing_instance(runtime_state_path)
    if existing_port is not None:
        logger.info("Instancia previa detectada en puerto %s.", existing_port)
        return 0

    state = {
        "pid": os.getpid(),
        "port": 0,
        "token": secrets.token_urlsafe(24),
        "logger": logger,
        "tool_lock": threading.Lock(),
    }

    if args.port > 0:
        httpd = bind_server(state, args.port, args.port)
    else:
        httpd = bind_server(state, args.port_start, args.port_end)

    _atomic_write_json(
        runtime_state_path,
        {
            "app": APP_NAME,
            "pid": state["pid"],
            "port": state["port"],
            "data_dir": str(DATA_DIR),
            "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        },
    )
    logger.info("Centro Lirmi web iniciado en http://127.0.0.1:%s (PID %s)", state["port"], state["pid"])

    def _stop(*_args: Any) -> None:
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    app_server._SHUTDOWN_CALLBACK = _stop

    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _stop)
            except Exception:
                pass

    try:
        httpd.serve_forever(poll_interval=0.4)
    finally:
        httpd.server_close()
        if runtime_state_path.is_file():
            try:
                cur = json.loads(runtime_state_path.read_text(encoding="utf-8"))
                if cur.get("pid") == state["pid"]:
                    runtime_state_path.unlink()
            except Exception:
                pass
        logger.info("Centro Lirmi web detenido (PID %s).", state["pid"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
