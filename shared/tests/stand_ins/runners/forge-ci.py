"""A runner for the tests of the tools that need to know of a run, beside the
host forge.example. A process is in a run of it when $FORGE_RUN is set."""

import json
import os


def output(values):
    if os.environ.get("STAND_IN_LOG"):
        with open(os.environ["STAND_IN_LOG"], "a", encoding="utf-8") as f:
            f.write(json.dumps(["output", values["changed"]]) + "\n")


ADAPTER = {
    "in_run": lambda: bool(os.environ.get("FORGE_RUN")),
    "change": lambda: (os.environ.get("FORGE_FROM", ""), "main")
    if os.environ.get("FORGE_FROM") else ("", ""),
    "annotation": lambda level, text: f"[{level}] {text}",
    "output": output,
    "words": lambda: {"runner": "Forge CI", "workflows": ".forge/"},
}
