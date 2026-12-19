# -*- coding: utf-8 -*-
"""
Servidor Local Sniper de Lacunas — Câmara dos Deputados (17/01/2027)
Roda 100% local em http://127.0.0.1:8765 usando biblioteca padrão do Python (zero lentidão).
Serve a interface gamificada, a API de repetição espaçada e os PDFs originais na página exata.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import alertas_windows
import engine

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MATERIAIS_DIR = BASE_DIR / "Materiais"
VENV_PYTHON = BASE_DIR / ".venv" / "Scripts" / "python.exe"

HOST = "127.0.0.1"
PORT = 8765


class SniperRequestHandler(BaseHTTPRequestHandler):
    server_version = "SniperLacunasLocal/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Log enxuto apenas para erros ou ações principais
        if len(args) >= 2 and str(args[1]).startswith(("4", "5")):
            super().log_message(fmt, *args)

    def _send_json(
        self,
        payload: Dict[str, Any],
        status: int = 200,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for hk, hv in extra_headers.items():
                self.send_header(hk, hv)
        self.end_headers()
        self.wfile.write(body)

    def _bind_request_user(self) -> None:
        uid = (self.headers.get("X-Sniper-User") or "").strip().lower()
        if uid not in engine.USERS_CATALOG:
            raw_cookie = self.headers.get("Cookie") or ""
            if raw_cookie:
                try:
                    ck = SimpleCookie()
                    ck.load(raw_cookie)
                    if "sniper_user" in ck:
                        cand = ck["sniper_user"].value.strip().lower()
                        if cand in engine.USERS_CATALOG:
                            uid = cand
                except Exception:
                    pass
        if uid in engine.USERS_CATALOG:
            engine.set_request_user_context(uid, True)
        else:
            engine.set_request_user_context(None, False)

    def _resolve_api_path(self) -> Tuple[str, Dict[str, list[str]]]:
        parsed = urllib.parse.urlparse(self.path)
        raw_path = urllib.parse.unquote(parsed.path)
        qs = urllib.parse.parse_qs(parsed.query)
        if raw_path in ("/api/index", "/api/index.py") and "__route" in qs:
            sub = qs["__route"][0].lstrip("/")
            raw_path = f"/api/{sub}"
        return raw_path, qs

    def _send_file(self, file_path: Path, content_type: str | None = None, inline_pdf: bool = False) -> None:
        if not file_path.exists() or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Arquivo nao encontrado")
            return
        mimetypes.add_type("application/javascript", ".mjs")
        ctype = content_type or mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        if str(file_path).lower().endswith(".mjs"):
            ctype = "application/javascript"
        if ctype.startswith(("text/", "application/javascript", "application/json")):
            ctype += "; charset=utf-8"

        total_size = file_path.stat().st_size
        range_hdr = self.headers.get("Range")
        if inline_pdf and range_hdr and range_hdr.startswith("bytes="):
            try:
                spec = range_hdr.split("=", 1)[1].split(",")[0].strip()
                s_str, e_str = spec.split("-", 1)
                start = int(s_str) if s_str else max(0, total_size - int(e_str))
                end = int(e_str) if (s_str and e_str) else (total_size - 1)
                start = max(0, min(start, total_size - 1))
                end = max(start, min(end, total_size - 1))
                length = end - start + 1
                with file_path.open("rb") as fh:
                    fh.seek(start)
                    chunk = fh.read(length)
                self.send_response(HTTPStatus.PARTIAL_CONTENT)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{total_size}")
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("Content-Disposition", "inline")
                self.end_headers()
                self.wfile.write(chunk)
                return
            except Exception:
                pass

        data = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if inline_pdf:
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Disposition", "inline")
        else:
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw else {}

    def do_HEAD(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        if path.startswith("/materiais/"):
            rel_name = path[len("/materiais/") :]
            target = (MATERIAIS_DIR / rel_name).resolve()
            if MATERIAIS_DIR.resolve() not in target.parents or not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(target.stat().st_size))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Disposition", "inline")
            self.end_headers()
            return
        rel = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
        cand = (STATIC_DIR / rel).resolve()
        if STATIC_DIR.resolve() in cand.parents and cand.is_file():
            mimetypes.add_type("application/javascript", ".mjs")
            ctype = "application/javascript" if str(cand).lower().endswith(".mjs") else (mimetypes.guess_type(str(cand))[0] or "application/octet-stream")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(cand.stat().st_size))
            self.end_headers()
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_GET(self) -> None:
        self._bind_request_user()
        path, qs = self._resolve_api_path()

        if path == "/api/dashboard":
            self._send_json(engine.get_dashboard_stats())
            return

        if path == "/api/backup":
            uid = engine.get_active_user_id()
            engine.ensure_user_ready(uid)
            self._send_json(engine.export_user_state_dict(uid))
            return

        if path == "/api/session":
            subject = qs.get("subject", ["ricd"])[0]
            mode = qs.get("mode", ["daily"])[0]
            module_filter = qs.get("module", [None])[0] or None
            category_filter = qs.get("category", [None])[0] or None
            limit = int(qs.get("limit", ["25"])[0] or "25")
            data = engine.get_session_cards(
                subject=subject,
                mode=mode,
                module_filter=module_filter,
                category_filter=category_filter,
                limit=limit,
            )
            self._send_json(data)
            return

        if path.startswith("/materiais/"):
            rel_name = path[len("/materiais/") :]
            target = (MATERIAIS_DIR / rel_name).resolve()
            if MATERIAIS_DIR.resolve() not in target.parents:
                self.send_error(HTTPStatus.FORBIDDEN, "Acesso negado")
                return
            self._send_file(target, content_type="application/pdf", inline_pdf=True)
            return

        if path in ("/", "/index.html"):
            self._send_file(STATIC_DIR / "index.html", content_type="text/html")
            return

        # Arquivos estáticos em static/
        rel = path.lstrip("/")
        candidate = (STATIC_DIR / rel).resolve()
        if STATIC_DIR.resolve() in candidate.parents and candidate.is_file():
            self._send_file(candidate)
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Rota nao encontrada")

    def do_POST(self) -> None:
        self._bind_request_user()
        path, _ = self._resolve_api_path()

        try:
            payload = self._read_json_body()
        except Exception as exc:
            self._send_json({"ok": False, "error": f"JSON inválido: {exc}"}, status=400)
            return

        if path == "/api/review":
            try:
                res = engine.record_review(
                    card_id=str(payload["card_id"]),
                    correct=bool(payload["correct"]),
                    hesitated=bool(payload.get("hesitated", False)),
                    response_ms=int(payload.get("response_ms", 4000)),
                    mode=str(payload.get("mode", "daily")),
                    combo=int(payload.get("combo", 0)),
                    hardcore_typed=bool(payload.get("hardcore_typed", False)),
                    is_requeue=bool(payload.get("is_requeue", False)),
                )
                self._send_json({"ok": True, **res})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/hesitate":
            try:
                res = engine.mark_last_review_hesitated(
                    card_id=str(payload["card_id"]),
                )
                self._send_json({"ok": True, **res})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/switch_user":
            try:
                uid = str(payload.get("user_id", "")).strip().lower()
                stats = engine.set_active_user(uid)
                if not engine.IS_VERCEL:
                    alertas_windows.configure_scheduled_tasks(
                        stats["alert_times"], stats["alerts_enabled"]
                    )
                cookie = f"sniper_user={uid}; Path=/; Max-Age=31536000; SameSite=Lax"
                self._send_json(
                    {"ok": True, "dashboard": stats},
                    extra_headers={"Set-Cookie": cookie},
                )
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/backup":
            try:
                target_uid = str(payload.get("user_id") or engine.get_active_user_id()).strip().lower()
                state_obj = payload.get("state") if isinstance(payload.get("state"), dict) else payload
                stats = engine.import_user_backup(state_obj, user_id=target_uid)
                self._send_json({"ok": True, "dashboard": stats})
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        if path == "/api/sprint_finish":
            score = int(payload.get("score", 0))
            res = engine.record_sprint_finish(score)
            self._send_json({"ok": True, **res})
            return

        if path == "/api/settings":
            stats = engine.update_settings(payload)
            sched_info = {}
            if not engine.IS_VERCEL and ("alert_times" in payload or "alerts_enabled" in payload):
                sched_info = alertas_windows.configure_scheduled_tasks(
                    stats["alert_times"], stats["alerts_enabled"]
                )
            self._send_json({"ok": True, "dashboard": stats, "schedule": sched_info})
            return

        if path == "/api/test_alert":
            summary = alertas_windows.build_alert_summary()
            if engine.IS_VERCEL:
                self._send_json(
                    {
                        "ok": True,
                        "cloud_mode": True,
                        "message": "Alerta disparado no navegador!",
                        "summary": summary,
                    }
                )
                return
            ok = alertas_windows.show_windows_toast(
                summary["title"], summary["body"], interactive_popup=False
            )
            self._send_json(
                {
                    "ok": ok,
                    "cloud_mode": False,
                    "message": "Alerta enviado ao Windows! Verifique o canto da tela / Central de Notificações.",
                    "summary": summary,
                }
            )
            return

        if path == "/api/sync_materiais":
            if engine.IS_VERCEL:
                counts = engine.load_json_cards_into_db()
                self._send_json(
                    {
                        "ok": True,
                        "sync": {"ok": True, "message": "Na versão online, os PDFs e questões já sincronizam automaticamente a cada atualização no GitHub!"},
                        "counts": counts,
                        "dashboard": engine.get_dashboard_stats(),
                    }
                )
                return
            py_runner = sys.executable
            if VENV_PYTHON.exists():
                chk = subprocess.run([str(VENV_PYTHON), "-c", "import sys"], capture_output=True)
                if chk.returncode == 0:
                    py_runner = str(VENV_PYTHON)
            proc = subprocess.run(
                [py_runner, str(BASE_DIR / "sync_materiais.py")],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            sync_res: Dict[str, Any] = {"ok": False, "message": "Erro na sincronização."}
            if proc.returncode == 0 and proc.stdout.strip():
                try:
                    sync_res = json.loads(proc.stdout.strip())
                except Exception:
                    sync_res = {"ok": True, "message": proc.stdout.strip()}
            counts = engine.load_json_cards_into_db()
            self._send_json({"ok": True, "sync": sync_res, "counts": counts, "dashboard": engine.get_dashboard_stats()})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Endpoint POST nao encontrado")


handler = SniperRequestHandler


def start_server(open_browser: bool = True, port: int = PORT) -> None:
    engine.init_db()
    counts = engine.load_json_cards_into_db()
    stats = engine.get_dashboard_stats()
    # Garante que os alertas agendados do Windows estejam sincronizados
    alertas_windows.configure_scheduled_tasks(stats["alert_times"], stats["alerts_enabled"])

    url = f"http://{HOST}:{port}"
    print("=" * 68)
    print("  SNIPER DE LACUNAS — CÂMARA DOS DEPUTADOS (PROVA: 17/01/2027)")
    print(
        f"  Cartões carregados -> RICD: {counts.get('ricd', 0)} | "
        f"Fala & IA: {counts.get('fala_ia', 0)} | "
        f"Licitação e Contratos: {counts.get('licitacoes', 0)}"
    )
    print(f"  Acesse localmente: {url}")
    print("  (Mantenha esta janela aberta enquanto joga. Ctrl+C para encerrar.)")
    print("=" * 68)

    httpd = ThreadingHTTPServer((HOST, port), SniperRequestHandler)
    if open_browser:
        threading.Timer(0.45, lambda: webbrowser.open(url)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando servidor local Sniper de Lacunas...")
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true", help="Inicia sem abrir navegador automaticamente")
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    start_server(open_browser=not args.no_browser, port=args.port)
