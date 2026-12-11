from __future__ import annotations

import argparse
from functools import partial
from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs
from uuid import uuid4
import webbrowser

from .ep3 import CASES, ROOT, render_dashboard, run_suite, write_results
from .observability import summarize


HOST = "127.0.0.1"
CASES_BY_NAME = {case.name: case for case in CASES}


class DashboardSession:
    def __init__(self, output: Path) -> None:
        self.output = output
        self._latest: tuple[Path, str] | None = None
        self._run_lock = Lock()

    def run(self, selected: str) -> None:
        full_run = selected == "todos"
        cases = CASES if full_run else [CASES_BY_NAME[selected]]
        with self._run_lock:
            rows, events = run_suite(cases, 3 if full_run else 1, inject=False, show=False, simulate_tokens=True)
            dashboard = write_results(self.output / uuid4().hex[:12], rows, events)
            self._latest = (dashboard, selected)

    def page(self, error: str = "") -> str:
        dashboard, selected = self._latest or (None, "todos")
        options = [("todos", "Todos los casos"), *((name, name.replace("_", " ")) for name in CASES_BY_NAME)]
        options_html = "".join(
            f'<option value="{escape(name)}"{" selected" if name == selected else ""}>{escape(label)}</option>'
            for name, label in options
        )
        run_status = "Corrida completada" if dashboard else "Listo para ejecutar"
        status = f'<p class="warn" role="alert">{escape(error)}</p>' if error else f'<p class="muted" role="status">{run_status}</p>'
        form = (
            '<form id="live-run" class="run-controls" action="/ejecutar" method="post">'
            f'<label>Escenario <select name="escenario">{options_html}</select></label>'
            f'<button type="submit">Ejecutar agente</button>{status}</form>'
        )
        if dashboard is None:
            page = render_dashboard({"metrics": summarize([], [])}, [], [])
        else:
            page = dashboard.read_text(encoding="utf-8")
        return page.replace("<!-- LIVE CONTROLS -->", form, 1)


class DashboardHandler(BaseHTTPRequestHandler):
    timeout = 10

    def __init__(self, *args, session: DashboardSession, **kwargs) -> None:
        self.session = session
        super().__init__(*args, **kwargs)

    @property
    def authority(self) -> str:
        return f"{HOST}:{self.server.server_port}"

    def respond_page(self, status: HTTPStatus = HTTPStatus.OK, error: str = "") -> None:
        body = self.session.page(error).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.headers.get("Host") != self.authority or self.path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self.respond_page()

    def do_POST(self) -> None:
        if self.headers.get("Host") != self.authority or self.headers.get("Origin") != f"http://{self.authority}":
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if self.path != "/ejecutar":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        length = self.headers.get("Content-Length", "")
        if self.headers.get_content_type() != "application/x-www-form-urlencoded" or not length.isascii() or not length.isdecimal() or len(length) > 3:
            self.send_error(HTTPStatus.BAD_REQUEST)
            return
        try:
            parameters = parse_qs(self.rfile.read(int(length)).decode("utf-8"), max_num_fields=1)
            selected, = parameters["escenario"]
        except (ValueError, KeyError):
            self.send_error(HTTPStatus.BAD_REQUEST)
            return
        if selected != "todos" and selected not in CASES_BY_NAME:
            self.send_error(HTTPStatus.BAD_REQUEST)
            return
        try:
            self.session.run(selected)
        except Exception as exc:
            self.log_error("La corrida falló: %s", type(exc).__name__)
            self.respond_page(HTTPStatus.INTERNAL_SERVER_ERROR, f"La corrida falló ({type(exc).__name__}).")
            return
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", "/")
        self.end_headers()


def main() -> None:
    parser = argparse.ArgumentParser(description="Dashboard local interactivo para ejecutar el agente EP3.")
    parser.add_argument("--puerto", type=int, default=8765)
    parser.add_argument("--abrir", action="store_true", help="Abre el dashboard en el navegador")
    args = parser.parse_args()
    handler = partial(DashboardHandler, session=DashboardSession(ROOT / "runtime" / "ep3_web"))
    with ThreadingHTTPServer((HOST, args.puerto), handler) as server:
        url = f"http://{HOST}:{server.server_port}/"
        print(f"Dashboard EP3: {url}", flush=True)
        if args.abrir:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Dashboard detenido.")


if __name__ == "__main__":
    main()
