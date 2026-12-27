"""Offline responses for Inspect's mock model."""

from inspect_ai.model import ModelOutput, ModelUsage


def mock_output(content: str) -> ModelOutput:
    """Supply usage so Inspect skips the first-run tokenizer download."""
    output = ModelOutput.from_content("mockllm/model", content)
    output.usage = ModelUsage()
    return output
