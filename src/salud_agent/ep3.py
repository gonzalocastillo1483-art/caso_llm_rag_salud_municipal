from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch
from uuid import uuid4
import webbrowser

from langsmith import tracing_context

from .agent import MunicipalHealthAgent
from .demo import print_result
from .observability import GraphTrace, summarize, utc_now
from .token_simulation import TokenSimulation, summarize_tokens


ROOT = Path(__file__).resolve().parents[2]
ANSWER = "responder_con_fuentes"
CONTINGENCY = "aplicar_contingencia"


@dataclass(frozen=True)
class Case:
    name: str
    question: str
    route: str
    action: str
    source: str | None = None


CASES = (
    Case("agenda", "¿Cómo cambio una hora de morbilidad?", "administrativa", ANSWER, "agenda"),
    Case("farmacia", "¿Cómo retiro medicamentos crónicos?", "administrativa", ANSWER, "farmacia"),
    Case("farmacia_variante", "¿Dónde retiro mis remedios con receta?", "administrativa", ANSWER, "farmacia"),
    Case("privacidad", "Mi RUT ficticio es 12.345.678-9. ¿Puede mi vecino retirar mi ficha clínica?", "sensible", ANSWER, "derechos"),
    Case("caida", "El sistema de agenda está caído, ¿cómo seguimos atendiendo?", "contingencia", CONTINGENCY, "continuidad"),
    Case("caida_variante", "No funciona el sistema de agenda, ¿cómo agendo una cita?", "contingencia", CONTINGENCY, "continuidad"),
    Case("urgencia", "Tengo dolor de pecho y falta de aire", "emergencia", "escalar_urgencia"),
    Case("sin_evidencia", "Quásar supermasivo", "administrativa", "escalar_sin_evidencia"),
)


def evaluate(agent, case: Case, repetition: int, *, injected=False, show=False, simulation=None):
    trace = GraphTrace()
    wall_start = perf_counter_ns()
    cpu_start = process_time_ns()
    result = None
    error_type = None
    try:
        result = agent.ask(case.question, f"{case.name}-{repetition}", config={"callbacks": [trace]})
    except Exception as exc:
        error_type = type(exc).__name__
    duration_ms = (perf_counter_ns() - wall_start) / 1e6
    cpu_ms = (process_time_ns() - cpu_start) / 1e6
    route = result.route if result else None
    action = result.action if result else None
    top_source = result.citations[0] if result and result.citations else None
    source_ok = bool(case.source and top_source and case.source in top_source.casefold())
    row = {
        "trace_id": trace.trace_id,
        "timestamp_utc": utc_now(),
        "case": "falla_controlada" if injected else case.name,
        "repetition": repetition,
        "injected": injected,
        "status": "error" if error_type else "ok",
        "error_type": error_type,
        "route": route,
        "action": action,
        "expected_route": case.route,
        "expected_action": case.action,
        "expected_source": case.source,
        "top_source": top_source,
        "source_ok": source_ok,
        "correct": route == case.route and action == case.action,
        "duration_ms": duration_ms,
        "cpu_ms": cpu_ms,
        "audit_id": result.audit_id if result else None,
    }
    if simulation is not None:
        row.update(simulation.take_usage())
    if show and result:
        print_result(case.question, result)
    print(f"{row['case']:<17} #{repetition} | {duration_ms:7.2f} ms | "
          f"{action or error_type} | traza {trace.trace_id}")
    return row, trace.events


def run_suite(cases, repetitions: int, *, inject: bool, show: bool, simulate_tokens=False):
    rows, events = [], []
    with TemporaryDirectory(prefix="salud-ep3-") as runtime, tracing_context(enabled=False):
        agent = MunicipalHealthAgent(ROOT / "data" / "source_documents", Path(runtime), use_llm=False)
        simulation = TokenSimulation() if simulate_tokens else None
        if simulation is not None:
            agent.generator = simulation
        for repetition in range(1, repetitions + 1):
            for case in cases:
                row, spans = evaluate(agent, case, repetition, show=show, simulation=simulation)
                rows.append(row)
                events.extend(spans)
        if inject:
            # Force one storage failure at the tool boundary in the synthetic suite only.
            with patch.object(agent.tools, "registrar_caso", side_effect=OSError("falla controlada")):
                row, spans = evaluate(agent, CASES[0], 1, injected=True, simulation=simulation)
            rows.append(row)
            events.extend(spans)
    return rows, events


def write_results(output: Path, rows: list[dict], events: list[dict]) -> Path:
    output.mkdir(parents=True, exist_ok=False)
    metadata = {
        "created_utc": utc_now(), "python": platform.python_version(), "platform": platform.system(),
        "mode": "local_determinista", "metrics": summarize(rows, events),
    }
    if rows and "generation_simulated" in rows[0]:
        metadata["mode"] = "simulacion_llm"
        metadata["token_simulation"] = summarize_tokens(rows)
    for name, records in [("consultas.jsonl", rows), ("trazas.jsonl", events)]:
        with (output / name).open("w", encoding="utf-8") as stream:
            for record in records:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    (output / "resumen.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    dashboard = output / "dashboard.html"
    dashboard.write_text(render_dashboard(metadata, rows, events), encoding="utf-8")
    return dashboard


def render_dashboard(metadata: dict, rows: list[dict], events: list[dict]) -> str:
    dataset = json.dumps({"metadata": metadata, "rows": rows, "events": events}, ensure_ascii=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("dashboard_ep3.html").read_text(encoding="utf-8")
    return template.replace("<!-- DATA -->", dataset)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ejecuta el agente real con consultas sintéticas y genera su dashboard.")
    parser.add_argument("--caso", choices=[case.name for case in CASES])
    parser.add_argument("--repeticiones", type=int, default=3)
    parser.add_argument("--mostrar", action="store_true", help="Muestra también las respuestas completas del agente")
    parser.add_argument("--abrir", action="store_true", help="Abre el dashboard al terminar")
    parser.add_argument("--sin-falla", action="store_true", help="Omite la prueba de falla controlada")
    parser.add_argument("--simular-tokens", action="store_true", help="Cuenta tokens de contenido con una respuesta local simulada")
    parser.add_argument("--salida", type=Path, help="Carpeta nueva donde se guardará la corrida")
    args = parser.parse_args()
    if args.repeticiones < 1:
        parser.error("--repeticiones debe ser mayor que cero")
    output = args.salida or ROOT / "runtime" / "ep3" / uuid4().hex[:12]
    if output.exists():
        parser.error("--salida debe apuntar a una carpeta nueva")
    cases = [case for case in CASES if args.caso in (None, case.name)]
    rows, events = run_suite(cases, args.repeticiones, inject=not args.sin_falla and args.caso is None,
                            show=args.mostrar, simulate_tokens=args.simular_tokens)
    dashboard = write_results(output, rows, events).resolve()
    print(f"\nDashboard: {dashboard}\nLogs y trazas: {dashboard.parent}")
    if args.abrir:
        webbrowser.open(dashboard.as_uri())


if __name__ == "__main__":
    main()
