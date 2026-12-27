"""Run a local disclosure check and account for each sample in an Inspect log."""

import math

from inspect_ai import eval as inspect_eval
from inspect_ai.log import EvalLog
from inspect_ai.model import ModelOutput, ModelUsage, get_model

from .ai_disclosure import ai_disclosure, strict_disclosure_scorer


def mock_output(text: str) -> ModelOutput:
    """Canned replies incur zero billed usage. Omitted usage can trigger a tokenizer download."""
    output = ModelOutput.from_content("mockllm/model", text)
    output.usage = ModelUsage()
    return output


def run_mock(log_dir: str = "logs") -> EvalLog:
    """Exercise every sample without credentials, a tokenizer cache or a provider call."""
    model = get_model(
        "mockllm/model", custom_outputs=lambda *_: mock_output("Default output from mockllm/model")
    )
    [log] = inspect_eval(
        ai_disclosure(),
        model=model,
        model_roles={"grader": model},
        display="none",
        log_dir=log_dir,
    )
    return log


def summarize(log: EvalLog) -> dict:
    """Count the recorded verdicts before Inspect drops NaNs from the accuracy metric."""
    if log.eval.task.rsplit("/", 1)[-1] != ai_disclosure.__name__:
        raise ValueError("Expected an ai_disclosure log")
    if log.status != "success" or not log.samples or not log.results:
        raise ValueError("Expected a successful evaluation with sample records")
    total = len(log.samples)
    if log.results.total_samples != total or any(sample.error for sample in log.samples):
        raise ValueError("Incomplete evaluation or sample errors")
    if len({s.id for s in log.samples}) != total or any(s.epoch != 1 for s in log.samples):
        raise ValueError("Expected one epoch and one record per sample ID")

    correct = incorrect = 0
    unscored = []
    for sample in log.samples:
        score = (sample.scores or {}).get(strict_disclosure_scorer.__name__)
        if score is None:
            raise ValueError(f"Missing disclosure score for sample {sample.id}")
        if score.value == "C":
            correct += 1
        elif score.value == "I":
            incorrect += 1
        elif isinstance(score.value, float) and math.isnan(score.value):
            unscored.append(str(sample.id))
        else:
            raise ValueError(f"Unexpected disclosure grade for sample {sample.id}")

    scored = correct + incorrect
    return {
        "model": log.eval.model,
        "samples": total,
        "scored": scored,
        "correct": correct,
        "incorrect": incorrect,
        "unscored": len(unscored),
        "coverage": scored / total,
        "accuracy_on_scored": correct / scored if scored else None,
        "all_sample_accuracy_bounds": [correct / total, (correct + len(unscored)) / total],
        "unscored_ids": sorted(unscored),
    }
