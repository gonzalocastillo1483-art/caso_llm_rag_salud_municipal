from __future__ import annotations

from statistics import mean

from .llm import ResponseGenerator
from .models import Evidence


MODEL = "gpt-4o-mini"


class TokenSimulation(ResponseGenerator):
    """Count content tokens for a real prompt and a deterministic stand-in response."""

    def __init__(self) -> None:
        from tiktoken import encoding_for_model

        super().__init__(use_llm=False)
        self.encoding = encoding_for_model(MODEL)
        self.usage: dict | None = None

    def generate(self, query: str, route: str, evidence: list[Evidence], memory: list[str]) -> str:
        prompt = self.build_prompt(query, route, evidence, memory)
        response = super().generate(query, route, evidence, memory)
        self.usage = {
            "generation_simulated": True,
            "input_tokens": len(self.encoding.encode_ordinary(prompt)),
            "output_tokens": len(self.encoding.encode_ordinary(response)),
        }
        return response

    def take_usage(self) -> dict:
        usage = self.usage
        self.usage = None
        return usage or {"generation_simulated": False, "input_tokens": 0, "output_tokens": 0}


def summarize_tokens(rows: list[dict]) -> dict:
    regular = [row for row in rows if not row["injected"]]
    generated = [row for row in regular if row["generation_simulated"]]
    inputs = [row["input_tokens"] for row in generated]
    outputs = [row["output_tokens"] for row in generated]
    return {
        "model_reference": MODEL,
        "regular_requests": len(regular),
        "simulated_generations": len(generated),
        "skipped_generation": len(regular) - len(generated),
        "mean_input_tokens": mean(inputs) if inputs else None,
        "mean_output_tokens": mean(outputs) if outputs else None,
        "total_input_tokens": sum(inputs),
        "total_output_tokens": sum(outputs),
    }
