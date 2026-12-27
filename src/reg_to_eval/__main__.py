"""Run the offline disclosure check or summarize a saved single-epoch Inspect log."""

import argparse
import json
from pathlib import Path

from inspect_ai.log import read_eval_log

from .offline import run_mock, summarize


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, help="Read a local log without rerunning the task")
    args = parser.parse_args()
    if args.log is not None and not args.log.is_file():
        parser.error("Expected a local Inspect log file")
    try:
        log = read_eval_log(str(args.log.resolve())) if args.log is not None else run_mock()
        report = summarize(log)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
