"""A runner for the tests: one file for all jobs, naming them. What it is
handed it writes to the file $STAND_IN_LOG, one JSON line each."""

import json
import os


def log(*entry):
    with open(os.environ["STAND_IN_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def files(config, tool, repo, row):
    lines = [tool, *(row([name]) for name in config["jobs"])]
    return [("ci/pipeline", "\n".join(lines) + "\n", "note: one pipeline")]


def stale_files(config, root):
    old = "ci/pipeline.old"
    return [(old, "old")] if os.path.exists(os.path.join(root, old)) else []


def words():
    return {"platform": "Stand-in", "files": ("ci/pipeline", "the pipeline"),
            "generated": "ci/pipeline", "templates": "(none)",
            "outputs": "(none)", "summary": "(none)", "schedule": "(none)",
            "log_group": "[...]", "run": "(the test)",
            "secrets": ("STAND_IN_TOKEN",), "token": "STAND_IN_TOKEN"}


def check_jobs(config):
    """This runner takes any text and any number of inputs, which GitHub
    Actions does not; its own limit is one that Actions does not have."""
    return [f"job {name}: steps: at most 2 on this runner"
            for name, job in config["jobs"].items() if len(job["steps"]) > 2]


ADAPTER = {
    "check_jobs": check_jobs,
    "limits": lambda: ["A job has at most 2 `steps`."],
    "job_groups": lambda config, trigger: [("m1", ["alone"])],
    "files": files,
    "stale_files": stale_files,
    "manual_file": lambda job: f"ci/manual/{job}",
    "row_in": lambda text: None,
    "hand_over": lambda config, decision, own: log("own", own),
    "summary": lambda text: log("summary", text),
    "log_group": lambda title: f"[{title or 'end'}]",
    "words": words,
    "this_run": lambda: {
        "repository": "https://forge.example/team/thing", "id": 7,
        "link": "https://forge.example/runs/7", "job": "the machine"},
    "earlier_runs": lambda run, branch, read: read(f"queue/{branch}"),
    "output": lambda name, value: log(name, value),
}
