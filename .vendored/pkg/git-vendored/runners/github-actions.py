"""The runner adapter for GitHub Actions: what a tool needs to know of the run
it is part of.

A tool loads this file with `Adapters` of common.py, says there which of the
functions of ADAPTER, at the end, it calls, and asks `in_run` first. How
workflows are written is not here: that is git-cicd's own runner adapter. It
relies on what GitHub sets for every step:

  GITHUB_ACTIONS   set in every run
  GITHUB_HEAD_REF, GITHUB_BASE_REF
                   a pull request's source and target branch
  GITHUB_OUTPUT    the file a step writes its outputs to
"""

import os


def github_in_run():
    """in_run: given nothing, returns whether this process is part of a
    run."""
    return bool(os.environ.get("GITHUB_ACTIONS"))


def github_change():
    """change: given nothing, returns the (source, target) branches of the
    change the run is for, "" for one not known."""
    return (os.environ.get("GITHUB_HEAD_REF", ""),
            os.environ.get("GITHUB_BASE_REF", ""))


def github_annotation(level, text):
    """annotation: given a level (error, warning, notice) and a text, returns
    the line that shows it on the run's page: a workflow command."""
    return f"::{level}::{text}"


def github_output(values):
    """output: given a mapping of names to values, hands them to the run's
    later steps, when the run asks: lines appended to $GITHUB_OUTPUT."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            for name, value in values.items():
                f.write(f"{name}={value}\n")


def github_words():
    """words: given nothing, returns what messages name: the runner, and where
    its workflow files are (workflows), with a trailing `/`."""
    return {"runner": "GitHub Actions", "workflows": ".github/workflows/"}


ADAPTER = {
    "in_run": github_in_run,
    "change": github_change,
    "annotation": github_annotation,
    "output": github_output,
    "words": github_words,
}
