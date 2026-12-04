import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.salud_agent.ep3 import CASES, run_suite, write_results


class ObservabilityTests(unittest.TestCase):
    def test_token_simulation_does_not_attribute_previous_tokens_to_escalation(self):
        cases = [case for case in CASES if case.name in {"agenda", "urgencia"}]
        with patch("tiktoken.encoding_for_model") as encoding:
            encoding.return_value.encode_ordinary.side_effect = str.split
            rows, events = run_suite(cases, 1, inject=False, show=False, simulate_tokens=True)
        self.assertGreater(rows[0]["input_tokens"], 0)
        self.assertGreater(rows[0]["output_tokens"], 0)
        self.assertFalse(rows[1]["generation_simulated"])
        self.assertEqual((rows[1]["input_tokens"], rows[1]["output_tokens"]), (0, 0))
        with TemporaryDirectory() as directory:
            output = Path(directory) / "run"
            write_results(output, rows, events)
            simulation = json.loads((output / "resumen.json").read_text(encoding="utf-8"))["token_simulation"]
        self.assertEqual(simulation["simulated_generations"], 1)
        self.assertEqual(simulation["skipped_generation"], 1)

    def test_urgency_trace_and_injected_storage_failure(self):
        urgency = next(case for case in CASES if case.name == "urgencia")
        rows, events = run_suite([urgency], 2, inject=True, show=False)
        by_trace = {row["case"]: row["trace_id"] for row in rows}
        self.assertEqual(
            [event["node"] for event in events if event["trace_id"] == by_trace["urgencia"]],
            ["intake", "plan", "escalate", "persist"],
        )
        failures = [event for event in events if event["status"] == "error"]
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["trace_id"], by_trace["falla_controlada"])
        self.assertEqual((failures[0]["node"], failures[0]["error_type"]), ("persist", "OSError"))
        self.assertIsNone(rows[-1]["audit_id"])
        with TemporaryDirectory() as directory:
            output = Path(directory) / "run"
            dashboard = write_results(output, rows, events)
            self.assertTrue(dashboard.exists())
            summary = json.loads((output / "resumen.json").read_text(encoding="utf-8"))["metrics"]
            self.assertEqual(summary["technical_errors"], 0)
            self.assertEqual(summary["injected_errors"], 1)
            self.assertEqual(summary["consistent_cases"], 1)

    def test_outputs_omit_synthetic_rut_and_query(self):
        privacy = next(case for case in CASES if case.name == "privacidad")
        rows, events = run_suite([privacy], 1, inject=False, show=False)
        with TemporaryDirectory() as directory:
            output = Path(directory) / "run"
            write_results(output, rows, events)
            for artifact in output.iterdir():
                content = artifact.read_text(encoding="utf-8")
                self.assertNotIn("12.345.678-9", content)
                self.assertNotIn(privacy.question, content)
