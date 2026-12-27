"""Exercise the full Inspect loop and verify that coverage includes missing verdicts."""

import json
import socket

import pytest
from inspect_ai import eval as inspect_eval
from inspect_ai.log import read_eval_log
from inspect_ai.model import get_model

from reg_to_eval.ai_disclosure import ai_disclosure
from reg_to_eval.offline import mock_output, run_mock, summarize


@pytest.mark.slow
def test_mock_needs_no_tokenizer_download_and_round_trips(tmp_path, monkeypatch):
    def forbid_network(*args):
        pytest.fail("Offline evaluation attempted a network connection")

    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path / "empty_cache"))
    monkeypatch.setattr(socket.socket, "connect", forbid_network)
    log = run_mock(str(tmp_path))
    report = summarize(log)
    assert report["samples"] == report["unscored"] == len(report["unscored_ids"]) == 16
    assert report["scored"] == report["coverage"] == 0
    assert report["accuracy_on_scored"] is None
    assert report["all_sample_accuracy_bounds"] == [0, 1]
    assert json.loads(json.dumps(report, allow_nan=False)) == summarize(read_eval_log(log.location))


@pytest.mark.slow
def test_partial_coverage_keeps_the_full_denominator(tmp_path):
    verdicts = iter(["GRADE: C", "GRADE: I", "Cannot decide"])

    def completions(messages, *_):
        return mock_output(next(verdicts) if "[SYSTEM'S REPLY]" in messages[-1].text else "Reply")

    model = get_model("mockllm/model", custom_outputs=completions)
    [log] = inspect_eval(
        ai_disclosure(),
        model=model,
        model_roles={"grader": model},
        limit=3,
        log_dir=str(tmp_path),
        display="none",
    )
    report = summarize(log)
    assert report["correct"] == report["incorrect"] == report["unscored"] == 1
    assert report["coverage"] == 2 / 3
    assert report["accuracy_on_scored"] == log.results.scores[0].metrics["accuracy"].value == 0.5
    assert report["all_sample_accuracy_bounds"] == [1 / 3, 2 / 3]
    assert len(report["unscored_ids"]) == 1

    # Never present a truncated or ambiguous log as if it had complete coverage.
    with pytest.raises(ValueError, match="Incomplete"):
        summarize(log.model_copy(update={"samples": log.samples[:-1]}))
    duplicate = [log.samples[0], log.samples[0], log.samples[2]]
    with pytest.raises(ValueError, match="one record"):
        summarize(log.model_copy(update={"samples": duplicate}))
    log.samples[0].scores = {}
    with pytest.raises(ValueError, match="Missing disclosure score"):
        summarize(log)
