"""The runner adapter for GitHub Actions: what runs the jobs.

The workflow files and their language (the templates are in github-actions/,
beside this file), the limits their syntax puts on a config, which jobs share
a runner job, and how a step hands back outputs, a summary and log groups.

git-cicd loads this file by its name and calls it through ADAPTER, at the end;
what each function is given and returns is written in git-cicd (INTERFACE).
It uses the standard library and its own templates, and nothing of git-cicd.
"""

import json
import os
import re
import urllib.parse

# One generated workflow per trigger: (workflow name, file). The names and the
# files are fixed for good, so no adopter has to rename a file again. Only the
# triggers in GENERATED_TRIGGERS are written; adding one adds its template in
# github-actions/ and its word here, and changes no other file.
WORKFLOWS = {
    "open": ("Open", ".github/workflows/git-cicd-open.yml"),
    "merge": ("Merge", ".github/workflows/git-cicd-merge.yml"),
    "cron": ("Cron", ".github/workflows/git-cicd-cron.yml"),
}

# The manual trigger has one workflow per job that allows manual runs,
# rendered from the one template github-actions/manual.yml for that job:
# `git-cicd-manual-<job>.yml` (<job> the config key, a validated word, so the
# file matches the `git-cicd-*.yml` pattern the vendor check allows), named by
# the job's row name. The job a run is for is written into its file; no form
# value selects it.
MANUAL_WORKFLOW_PREFIX = ".github/workflows/git-cicd-manual-"
MANUAL_WORKFLOW_SUFFIX = ".yml"
GENERATED_TRIGGERS = ("open", "merge", "cron", "manual")
# The templates' directory: this file's name without its ending, beside it.
TEMPLATE_DIR = os.path.splitext(os.path.realpath(__file__))[0]

# `runner`: runs-on of every runner job, when the config names no label.
DEFAULT_RUNNER = "ubuntu-latest"

# What the run's own token (GITHUB_TOKEN) may do: the least that the steps of
# the templates need, and nothing for a job's scripts, whose rights are those of
# the secrets they declare. A runner job has a right when the text of one of its
# steps holds `step` (token_rights).
#   (right, level, step, why)
TOKEN_RIGHTS = (
    ("contents", "read", "actions/checkout@",
     "the checkout reads the repository, which may be private"),
    ("pull-requests", "read", "post-status --trigger=(?!open)",
     "post-status asks whether an open pull request owns the commit's status"),
    ("statuses", "write", "post-status ",
     "post-status sets the verdict"),
    ("actions", "read", "wait-turn ",
     "wait-turn lists the earlier runs of the branch"),
)

# The most inputs a workflow_dispatch workflow may have, so the most inputs
# a job that allows manual runs may declare (each job's manual workflow has
# a form of its own, with no field but the job's inputs).
# Source: GitHub changelog 2025-12-04, "Actions workflow_dispatch workflows
# now support 25 inputs"
# (https://github.blog/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/),
# re-checked 2026-11-28.
MANUAL_FORM_LIMIT = 25

# GitHub evaluates `${{ ... }}` in every workflow string and YAML has no
# escape for it, so it is refused in what the form writes from the config.
EXPRESSION_MARK = "${{"


def runs_on(job, trigger):
    """True when the job can run on the trigger (manual: allows manual
    runs)."""
    return job["manual"] if trigger == "manual" else trigger in job["on"]


def holds_nothing(job):
    """True when a job declares no secret: it runs in the runner job that
    decides and reports, one after another with the other jobs that hold
    nothing."""
    return not job.get("secrets")


def per_job(config):
    """True when the config gives each job a runner job of its own."""
    return config.get("runner_jobs") == "per-job"


def own_runner_jobs(config, trigger):
    """The jobs that can run on the trigger and do not run in the runner job
    that decides, in config order. With `runner_jobs` single: those that
    declare a secret, each in a runner job of its own or in one it shares with
    the jobs that declare exactly the same (runner_groups), so the code of a job that holds nothing
    never shares a machine with a token. With per-job: every one."""
    return [name for name, job in config["jobs"].items()
            if runs_on(job, trigger)
            and (per_job(config) or not holds_nothing(job))]


def held_set(job):
    """What a job holds: its declared secrets, as a set. Jobs that hold the
    same share a runner job."""
    return frozenset(job.get("secrets") or [])


def runner_groups(config, trigger):
    """[(runner job id, [jobs])] for the jobs of own_runner_jobs: the jobs
    that hold exactly the same (held_set) in one group, in config order,
    the groups in the order of their first job. A group runs in one runner
    job (runner_job_id), its jobs one after another; jobs that hold anything
    different never share one, and the jobs that hold nothing are never in
    a group (they run in decide). On manual every job has a workflow of its
    own, so each such job is a group of one, and with `runner_jobs` per-job
    each job is, on every trigger."""
    groups = {}
    for name in own_runner_jobs(config, trigger):
        if trigger == "manual" or per_job(config):
            groups[name] = [name]
            continue
        groups.setdefault(held_set(config["jobs"][name]), []).append(name)
    return [(runner_job_id(members), members) for members in groups.values()]


def runner_job_id(members):
    """The runner job id of a group: `run-` and its jobs' validated names
    joined by `-` (`run-<job>` for a group of one), so a reader finds a job's
    runner job by its name; validate refuses a config where two runner jobs
    would get the same id."""
    return "run-" + "-".join(members)


# ── The limits of this runner ───────────────────────────────────────────────
#
# What a config may ask and these workflows cannot hold: a function each, whose
# docstring is what a reader is told (github_limits, printed by `git-cicd
# docs`), from the config to its errors.

def branch_limit(config):
    """`runner_branches`, and the `branches` of a job on `open` or `merge`,
    hold no `${{` and no control character: they are written into the
    workflow's trigger."""
    return [f"{where}: branches pattern {b!r} contains {EXPRESSION_MARK} "
            "or a control character, which cannot be written into the "
            f"{WORKFLOWS[trigger][0]} workflow's trigger"
            for trigger in FILTERED_TRIGGERS
            for named in named_branches(config, trigger) for where, b in named
            if EXPRESSION_MARK in b or not b.isprintable()]


def name_limit(config):
    """The `name` of a job that can be started by hand, or that has a runner
    job of its own, holds no `${{`, which GitHub would evaluate."""
    errors = []
    for name, job in config["jobs"].items():
        if EXPRESSION_MARK not in job["title"]:
            continue
        if job["manual"]:
            errors.append(f"job {name}: the name contains {EXPRESSION_MARK}, "
                          "which GitHub would evaluate in the name of the "
                          "job's manual workflow; remove "
                          f"{EXPRESSION_MARK}, or set \"manual\": false on "
                          "the job")
        elif any(name in own_runner_jobs(config, t)
                 for t in GENERATED_TRIGGERS):
            why = ("runner_jobs is per-job" if per_job(config)
                   else "it declares secrets")
            errors.append(f"job {name}: the name contains {EXPRESSION_MARK}, "
                          "which GitHub would evaluate in the row name of "
                          f"the job's own runner job ({why}); remove "
                          f"{EXPRESSION_MARK}")
    return errors


def input_limit(config):
    """A job that can be started by hand has at most 25 `inputs`, and no
    description, default or choice of one holds `${{`: they are the form of
    its workflow."""
    errors = []
    for name, job in config["jobs"].items():
        if not job["manual"]:
            continue
        for key, decl in job["inputs"].items():
            texts = [("description", decl["description"]),
                     ("default", decl["default"] or "")]
            texts += [("choice", c) for c in decl["choices"] or []]
            for what in dict.fromkeys(w for w, t in texts
                                      if EXPRESSION_MARK in t):
                errors.append(f"job {name}: input {key}: the {what} "
                              f"contains {EXPRESSION_MARK}, which GitHub "
                              "would evaluate in the form of the job's "
                              f"manual workflow; remove {EXPRESSION_MARK}, "
                              "or set \"manual\": false on the job")
        if len(job["inputs"]) > MANUAL_FORM_LIMIT:
            errors.append(f"job {name}: its manual workflow's form would have "
                          f"{len(job['inputs'])} fields (one per input); "
                          f"GitHub allows at most {MANUAL_FORM_LIMIT} inputs "
                          "in a manually started workflow: declare at most "
                          f"{MANUAL_FORM_LIMIT} inputs, or set \"manual\": "
                          "false on the job")
    return errors


# The names GitHub Actions keeps for itself, which it also refuses to store.
RUNNER_NAME_RE = re.compile(r"CI|(GITHUB|RUNNER|ACTIONS)_.*")
# A variable the step that runs a job (RUN_JOB_RE) has beside its secrets.
STEP_NAME_RE = re.compile(r"^          ([A-Z_]+): ", re.M)


def secret_limit(config):
    """No secret is named `CI`, `GITHUB_...`, `RUNNER_...` or `ACTIONS_...`,
    which GitHub sets itself, or `BASE`, `BRANCH`, `HEAD_SHA`, `SOURCE` or
    `TARGET`, which the step that runs a job sets."""
    declared = [(name, secret) for name, job in config["jobs"].items()
                for secret in job["secrets"]]
    taken = {n for t in GENERATED_TRIGGERS
             for n in STEP_NAME_RE.findall(
                 RUN_JOB_RE.search(template_text(t))[0])} \
        if declared else ()
    return [f"job {name}: secret {secret}: GitHub Actions or a step of the "
            "generated workflows sets this name itself; store the secret "
            "under another"
            for name, secret in declared
            if secret in taken or RUNNER_NAME_RE.fullmatch(secret)]


def runner_id_limit(config):
    """No two groups of jobs get the same runner job: its id is `run-` and the
    names of its jobs joined by `-`, so `a-b` beside `a` and `b` that share one
    is refused."""
    errors = []
    for trigger in GENERATED_TRIGGERS:
        seen = {}
        for rid, members in runner_groups(config, trigger):
            if rid in seen:
                errors.append(
                    f"jobs {', '.join(seen[rid] + members)}: their runner "
                    f"jobs on {trigger} would both have the id {rid}; rename "
                    "one of the jobs")
            seen.setdefault(rid, members)
    return errors


LIMITS = (branch_limit, name_limit, input_limit, secret_limit,
          runner_id_limit)


def github_check_jobs(config):
    """The interface's check_jobs."""
    return [error for limit in LIMITS for error in limit(config)]


def github_limits():
    """The interface's limits: the docstrings of LIMITS."""
    return [" ".join(limit.__doc__.split()) for limit in LIMITS]


def template_text(trigger):
    path = os.path.join(TEMPLATE_DIR, f"{trigger}.yml")
    with open(path, encoding="utf-8") as f:
        return f.read()


def schedule_block(config):
    crons = sorted({j["cron"] for j in config["jobs"].values()
                    if "cron" in j["on"] and j["cron"]})
    if not crons:
        return ""
    lines = ["  schedule:"]
    lines += [f"    - cron: {json.dumps(c)}" for c in crons]
    return "\n".join(lines) + "\n"


# The characters a GitHub branch filter reads specially and the config's
# patterns take literally (`?` is one character in the config, "zero or one
# of the preceding character" on GitHub); a pattern holding one cannot be
# passed through. GitHub's filter pattern syntax:
# https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#filter-pattern-cheat-sheet
FILTER_SPECIAL = ("?", "+", "[", "]", "!", "\\")
ANY_BRANCH = "**"


def filter_pattern_ok(pattern):
    """True when a config branches pattern means the same as a GitHub branch
    filter pattern, so the Open or Merge workflow's trigger can name it as
    it is. Both read `*` as any characters but `/` and `**` as any
    characters; the config's `**/` at the start of a segment may also match
    no directory at all, which GitHub's cannot, and `***` is left to
    neither. Everything else must be literal to both."""
    if any(ch in pattern for ch in FILTER_SPECIAL) or "***" in pattern:
        return False
    return not re.search(r"(?:^|/)\*\*/", pattern)


# The workflows whose event carries a branch filter (trigger_branches):
# trigger -> what its workflow does when the filter falls back to any branch
# (branches_note).
FILTERED_TRIGGERS = {
    "open": "starts on a pull request into any branch (no branches filter)",
    "merge": f"starts on a push to any branch ('{ANY_BRANCH}')",
}


def named_branches(config, trigger):
    """The patterns a trigger's filter is made from, each as (where it is
    named, pattern): those of every job whose on includes the trigger
    (config["jobs"], with the include lines applied), and those of
    runner_branches, none when it is not set."""
    return ([(f"job {name}", b) for name, job in config["jobs"].items()
             if trigger in job["on"] for b in job["branches"]],
            [("runner_branches", b)
             for b in config.get("runner_branches") or []])


def trigger_branches(config, trigger):
    """The branch filter of the trigger's workflow (open: the pull request's
    target, merge: the pushed branch): the jobs' branches, in config order and
    without duplicates; or runner_branches, when it is set and does not list
    every one of them. Return (patterns, refused): when a pattern cannot be
    passed through (filter_pattern_ok), patterns is [ANY_BRANCH] and refused
    is (where, pattern) for the first such one, else refused is None. The
    filter falls back wider, never narrower."""
    named, limit = named_branches(config, trigger)
    if limit and not {b for _, b in named} <= {b for _, b in limit}:
        named = limit
    for where, b in named:
        if not filter_pattern_ok(b):
            return [ANY_BRANCH], (where, b)
    return list(dict.fromkeys(b for _, b in named)), None


def _yaml_single(text):
    return "'" + text.replace("'", "''") + "'"


def branches_flow(patterns):
    """Branch patterns as a YAML flow sequence of single-quoted strings, from
    validated patterns (no `${{`, no control character)."""
    return "[" + ", ".join(_yaml_single(p) for p in patterns) + "]"


def branches_block(config):
    """The Merge trigger's push branches (trigger_branches; `['**']` when it
    falls back)."""
    return branches_flow(trigger_branches(config, "merge")[0])


def open_branches_block(config):
    """The Open trigger's pull_request `branches:` line (the target
    branches), or nothing when the union is any branch: it holds `**`, or a
    pattern falls back (trigger_branches). Then the event is unfiltered."""
    patterns, _ = trigger_branches(config, "open")
    if ANY_BRANCH in patterns:
        return ""
    return f"    branches: {branches_flow(patterns)}\n"


def branches_note(config, trigger="merge"):
    """generate's one line when the trigger's workflow (open or merge) falls
    back to any branch, else None."""
    _, refused = trigger_branches(config, trigger)
    if refused is None:
        return None
    where, pattern = refused
    return (f"note: the {WORKFLOWS[trigger][0]} workflow "
            f"{FILTERED_TRIGGERS[trigger]}: pattern {pattern!r} of "
            f"{where} means something else in a GitHub branch filter; the "
            "tool still decides each job against the branch")


def manual_job_names(config):
    return [n for n, j in config["jobs"].items() if j["manual"]]


def _form_default(decl):
    """The value a declaration gives the script when the form leaves it
    alone: an absent default and "" are the same."""
    return decl["default"] or ""


def form_block(config, name):
    """The form of the manual workflow of job `name`, the `inputs:` of its
    `workflow_dispatch`: one field per input the job declares, in the order
    declared, each with its description, default, `required` and, for
    choices, a dropdown; nothing at all when the job declares no input
    (GitHub refuses an empty `inputs:`). There is no `job` field: the job is
    the workflow's. The tool still enforces `required` (an empty value is
    missing). Names are validated identifiers, written bare; every
    description, default and option is written with json.dumps (a JSON
    string is a YAML double-quoted scalar), so it cannot leave its place."""
    inputs = config["jobs"][name].get("inputs") or {}
    if not inputs:
        return ""
    lines = ["    inputs:"]
    for key, decl in inputs.items():
        lines += [f"      {key}:",
                  f"        description: {json.dumps(decl['description'])}",
                  f"        required: {'true' if decl['required'] else 'false'}"]
        if _form_default(decl):
            lines.append(f"        default: {json.dumps(_form_default(decl))}")
        if decl["choices"] is not None:
            lines += ["        type: choice", "        options:"]
            lines += [f"          - {json.dumps(c)}" for c in decl["choices"]]
        else:
            lines.append("        type: string")
    return "\n".join(lines) + "\n"


# A template's text for one value of `runner_jobs`: lines between __SINGLE__
# and __PER_JOB__ (or __END__, when per-job has nothing there) are written
# with single, those between __PER_JOB__ and __END__ with per-job.
MODE_RE = re.compile(r"^__SINGLE__\n(.*?)(?:^__PER_JOB__\n(.*?))?^__END__\n",
                     re.S | re.M)


def mode_text(config, template):
    """The template with the text of the config's `runner_jobs`."""
    if per_job(config):
        return MODE_RE.sub(lambda m: m.group(2) or "", template)
    return MODE_RE.sub(lambda m: m.group(1), template)


# The template's `run` job is the prototype of each group's runner job
# (runner_groups) and `verdict` the report job that goes with them: both are
# written only when a job on the trigger runs outside the runner job that
# decides (own_runner_jobs). The `run` job's steps from RUN_STEP on are one job's
# steps; a group of several repeats them for each of its jobs.
RUN_JOB_RE = re.compile(r"\n  run:\n.*?(?=\n  verdict:\n)", re.S)
REPORT_JOB_RE = re.compile(r"\n  verdict:\n.*\Z", re.S)
OWN_NEEDS = "__OWN_NEEDS__"
RUN_STEP = "      - name: Run __JOB__ (its own log group)\n"
UPLOAD_STEP = "      - name: Upload its result\n        if: always()\n"

# YAML words a plain scalar would not read as the string
YAML_WORDS = {"true", "false", "yes", "no", "on", "off", "y", "n", "null",
              "~"}


def _runner_label(label):
    """A validated label as YAML: bare when YAML reads it as that string,
    else single-quoted (a label like 1.0 or on)."""
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]*", label) and \
            label.lower() not in YAML_WORDS:
        return label
    return _yaml_single(label)


def runner_text(config):
    """`runs-on` of every generated runner job: the config's `runner`, a
    label or a flow list of labels; absent, ubuntu-latest."""
    runner = config.get("runner") or DEFAULT_RUNNER
    if isinstance(runner, list):
        return "[" + ", ".join(_runner_label(lb) for lb in runner) + "]"
    return _runner_label(runner)


def _own_condition(name):
    """The expression that is true when decide's `own` output names the
    job (its name is a validated word, written literally)."""
    return f"contains(needs.decide.outputs.own, '\"{name}\"')"


def _member_steps(steps, trigger, name, grouped):
    """One job's steps in its runner job: the template's, with the job's
    name. In a group of several each job's steps run only when the job is
    needed (on cron: on the matrix entry's branch), after a job before it
    failed too, and write and upload a result file of the job's own."""
    text = steps
    if grouped:
        needed = (f"contains(fromJSON(needs.decide.outputs.own_branches)"
                  f"['{name}'], matrix.branch)" if trigger == "cron"
                  else _own_condition(name))
        text = text.replace(RUN_STEP, (
            f"      - name: Run {name} (its own log group)\n"
            f"        if: ${{{{ !cancelled() && {needed} }}}}\n"), 1)
        text = text.replace(UPLOAD_STEP, (
            f"      - name: Upload the result of {name}\n"
            f"        if: ${{{{ always() && {needed} }}}}\n"), 1)
        text = text.replace("git-cicd/result.json",
                            f"git-cicd/result-{name}.json")
    return text.replace("__JOB__", name)


def own_jobs_block(config, template, trigger, row):
    """The runner job of each group (runner_groups): the template's `run` job
    with the group's id, its row name (row(jobs), as a JSON string, which is a
    YAML double-quoted scalar) and, for each of its jobs, the job's steps (_member_steps) with one env line
    per declared secret. Nothing when the template has no `run` job."""
    m = RUN_JOB_RE.search(template)
    if m is None:
        return ""
    proto = m.group(0)
    cut = proto.index("\n" + RUN_STEP) + 1
    head, steps = proto[:cut], proto[cut:]
    blocks = []
    for rid, members in runner_groups(config, trigger):
        key = rid[len("run-"):]
        text = head.replace("\n  run:\n", f"\n  {rid}:\n", 1)
        text = text.replace("__ROW__", json.dumps(row(members)))
        if len(members) > 1:
            text = text.replace(f"    if: {_own_condition('__JOB__')}\n",
                                "    if: " + " || ".join(
                                    _own_condition(n) for n in members)
                                + "\n")
            text = text.replace(
                "fromJSON(needs.decide.outputs.own_branches)['__JOB__']",
                f"fromJSON(needs.decide.outputs.group_branches)['{rid}']")
        text = text.replace("__JOB__", key)
        parts = []
        for name in members:
            part = _member_steps(steps, trigger, name, len(members) > 1)
            parts.append(part.replace("__SECRETS__\n", "".join(
                f"          {n}: ${{{{ secrets.{n} }}}}\n"
                for n in config["jobs"][name].get("secrets") or [])))
        blocks.append(text + "\n".join(parts))
    return "".join(blocks)


# One runner job of a workflow, from its id to the next one's.
JOB_RE = re.compile(r"^  [\w-]+:\n.*?(?=^  [\w-]+:\n|\Z)", re.M | re.S)


def token_rights(text):
    """A workflow's text with the `permissions` of each runner job: the rights
    of TOKEN_RIGHTS that its own steps need."""
    return JOB_RE.sub(lambda job: job[0].replace("__PERMISSIONS__\n", "".join(
        f"      {right}: {level}\n"
        for right, level, step, _ in TOKEN_RIGHTS
        if re.search(step, job[0]))), text)


def render_workflow(config, tool, template, trigger, row, job=None):
    """One workflow file from its template, deterministic byte for byte. A
    template is fixed text but for these parts, each written from the
    validated config:

      __SINGLE__, __PER_JOB__  the text of one value of runner_jobs (mode_text)
      __SCHEDULE__             cron: the schedule (schedule_block)
      __BRANCHES__             merge: the pushed branches (branches_block)
      __OPEN_BRANCHES__        open: the target branches (open_branches_block)
      __FORM__                 manual: the job's form (form_block)
      __FILE__, __KEY__, __NAME__  manual: the file's path, the job's key and
                               its row name as a JSON string
      __RUNNER__               runs-on (runner_text)
      __PERMISSIONS__          a runner job's rights (token_rights)
      __TOOL__                 `tool`, the path the tool is installed at
      the `run` job            one runner job per group (own_jobs_block)
      the report job           with __OWN_NEEDS__, the runner jobs it waits
                               for; left out when there is none

    `row` gives the row name of a list of jobs. `job` is the job of a manual workflow,
    which is rendered from the config narrowed to it (manual_config)."""
    template = mode_text(config, template)
    if job is not None:
        name = json.dumps(row([job]))
        config = manual_config(config, job)
        template = (template.replace("__FILE__", manual_workflow_path(job))
                    .replace("__KEY__", job).replace("__NAME__", name))
    own = runner_groups(config, trigger)
    text = template
    m = RUN_JOB_RE.search(text)
    if m is not None:
        text = (text[:m.start()] + own_jobs_block(config, template, trigger,
                                                  row) + text[m.end():])
    if own:
        text = text.replace(OWN_NEEDS, "".join(f", {rid}"
                                               for rid, _ in own))
    else:
        text = REPORT_JOB_RE.sub("", text)
    text = text.replace("__RUNNER__", runner_text(config))
    text = text.replace("__SCHEDULE__\n", schedule_block(config))
    if "__BRANCHES__" in template:
        text = text.replace("__BRANCHES__", branches_block(config))
    if "__OPEN_BRANCHES__\n" in template:
        text = text.replace("__OPEN_BRANCHES__\n",
                            open_branches_block(config))
    if "__FORM__\n" in template:
        text = text.replace("__FORM__\n", form_block(config, job) if job
                            else "")
    return token_rights(text).replace("__TOOL__", tool)


def manual_workflow_path(name):
    """The manual workflow of a job that allows manual runs."""
    return MANUAL_WORKFLOW_PREFIX + name + MANUAL_WORKFLOW_SUFFIX


def manual_path_job(rel):
    """The job a path names as `git-cicd-manual-<job>.yml` (the middle a
    valid job name, so no `/`), else None."""
    if not (rel.startswith(MANUAL_WORKFLOW_PREFIX)
            and rel.endswith(MANUAL_WORKFLOW_SUFFIX)):
        return None
    name = rel[len(MANUAL_WORKFLOW_PREFIX):-len(MANUAL_WORKFLOW_SUFFIX)]
    return name if re.fullmatch(r"[A-Za-z0-9_-]+", name) else None


def manual_config(config, name):
    """The config one job's manual workflow is rendered from: the config
    with that job only, so the form, the runner jobs and the report job are
    the job's own."""
    return dict(config, jobs={name: config["jobs"][name]})


# Why a trigger's workflow is not generated, for generate and verify.
NOT_GENERATED = {
    "open": "no job has open in on",
    "merge": "no job has merge in on",
    "cron": "no job has cron in on",
}


def rendered_triggers(config):
    """The triggers whose workflow the config generates: open, merge and cron
    when a job has them in on, manual when a job allows manual runs. A
    workflow with nothing to run must not exist: it would start runs that
    never need anything, and GitHub refuses one with no event."""
    used = {t for j in config["jobs"].values() for t in j["on"]}
    if manual_job_names(config):
        used.add("manual")
    return [t for t in GENERATED_TRIGGERS if t in used]


def stale_triggers(config):
    """The triggers of one workflow file (WORKFLOWS) that no job uses.
    Generate removes their files; verify fails while one is there. The
    manual workflows are one per job (stale_paths)."""
    return [t for t in WORKFLOWS if t not in rendered_triggers(config)]


def workflow_files(config):
    """[(trigger, job, path)] of every workflow the config generates, in
    trigger order, the manual workflows one per job that allows manual runs
    in config order (job None for the other triggers)."""
    files = []
    for trigger in rendered_triggers(config):
        if trigger == "manual":
            files += [("manual", n, manual_workflow_path(n))
                      for n in manual_job_names(config)]
        else:
            files.append((trigger, None, WORKFLOWS[trigger][1]))
    return files


def github_files(config, tool, repo, row):
    """The interface's files: every workflow the config generates
    (workflow_files), in that order, each with its branches_note."""
    if EXPRESSION_MARK in repo or not all(ch.isprintable() for ch in repo):
        raise ValueError(f"the repository's name {repo!r} cannot be written "
                         "into a workflow (it holds a control character or "
                         f"{EXPRESSION_MARK}); set \"repository\" in the "
                         "config to the repository's name")
    return [(rel, render_workflow(config, tool, template_text(trigger),
                                  trigger, row, job),
             branches_note(config, trigger) if trigger in FILTERED_TRIGGERS
             else None)
            for trigger, job, rel in workflow_files(config)]


def generated_paths(config):
    """The paths of every workflow the config generates."""
    return [rel for _, _, rel in workflow_files(config)]


# What generate writes, for the help text (which reads no config).
GENERATED_PATTERN = (".github/workflows/git-cicd-<trigger>.yml (open, merge, "
                     "cron) and git-cicd-manual-<job>.yml for each job that "
                     "allows manual runs")


def stale_paths(config, root):
    """[(path, why)] of every git-cicd workflow in the checkout that the
    config does not generate: the file of a trigger no job uses
    (stale_triggers) and every `git-cicd-manual-*.yml` that no job allowing
    manual runs accounts for. generate removes each one; verify fails while
    one is there."""
    out = []
    for trigger in stale_triggers(config):
        rel = WORKFLOWS[trigger][1]
        if os.path.lexists(os.path.join(root, rel)):
            out.append((rel, NOT_GENERATED[trigger]))
    expected = set(generated_paths(config))
    directory = os.path.dirname(MANUAL_WORKFLOW_PREFIX)
    try:
        entries = sorted(os.listdir(os.path.join(root, directory)))
    except OSError:
        entries = []
    prefix = os.path.basename(MANUAL_WORKFLOW_PREFIX)
    for entry in entries:
        rel = f"{directory}/{entry}"
        if entry.startswith(prefix) and entry.endswith(
                MANUAL_WORKFLOW_SUFFIX) and rel not in expected:
            name = manual_path_job(rel)
            why = (f"no job {name} allows manual runs" if name else
                   "no job allows manual runs from it")
            out.append((rel, why))
    return out


def workflow_row(text):
    """The interface's row_in: a workflow's `name:`, when it is written as
    the generator writes a row name (a JSON string)."""
    m = re.search(r"^name: (\".*\")$", text, re.M)
    try:
        value = json.loads(m.group(1)) if m else None
    except ValueError:
        return None
    return value if isinstance(value, str) else None


def write_github_output(config, decision, own):
    """Append the outputs the generated workflow reads to $GITHUB_OUTPUT,
    when it is set:

      own            the needed jobs outside the runner job that decides
      own_any        whether there is one: then the last job reports,
                     otherwise decide does

    and on cron:

      own_branches   job -> the branches it runs on
      group_branches runner job id of a group of several -> the branches any
                     of its needed jobs runs on, in decision order
      heads          branch -> commit
      max_parallel   the bound on each matrix"""
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"own={json.dumps(own)}\n")
        f.write(f"own_any={'true' if own else 'false'}\n")
        if decision["trigger"] == "cron":
            branches = {n: [r["branch"] for r in decision["runs"]
                            if r["job"] == n] for n in own}
            heads = {b: sha for b, sha in decision["heads"].items() if sha}
            groups = {}
            for rid, members in runner_groups(config, "cron"):
                if len(members) > 1 and any(m in own for m in members):
                    groups[rid] = list(dict.fromkeys(
                        r["branch"] for r in decision["runs"]
                        if r["job"] in members))
            f.write(f"own_branches={json.dumps(branches)}\n")
            f.write(f"group_branches={json.dumps(groups)}\n")
            f.write(f"heads={json.dumps(heads)}\n")
            f.write(f"max_parallel={decision['max_parallel']}\n")


# The rows of git-cicd's own runner jobs, by their ids in the templates.
GITHUB_JOB_ROWS = {"decide": "Checks / git-cicd:run",
                   "verdict": "Report / git-cicd:report"}


def github_this_run():
    """The interface's this_run, from the variables GitHub sets for every
    step."""
    server, repository, run_id, job = (
        os.environ.get(name, "") for name in (
            "GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID",
            "GITHUB_JOB"))
    if not (server and repository and job and run_id.isdecimal()):
        return None
    address = f"{server}/{repository}"
    return {"repository": address, "id": int(run_id),
            "link": f"{address}/actions/runs/{run_id}",
            "job": GITHUB_JOB_ROWS.get(job, job)}


def _in_merge_queue(rel):
    """Whether a workflow's runs share the queue of merge and manual runs:
    the Merge workflow, each job's manual workflow, and the single manual
    workflow of early versions (a run still queued across an upgrade)."""
    middle = rel[len(MANUAL_WORKFLOW_PREFIX):]
    return (rel in (WORKFLOWS["merge"][1],
                    ".github/workflows/git-cicd-manual.yml")
            or (rel.startswith(MANUAL_WORKFLOW_PREFIX)
                and rel.endswith(MANUAL_WORKFLOW_SUFFIX)
                and "/" not in middle))


def github_earlier_runs(run, branch, read):
    """The interface's earlier_runs: a lower run id is an earlier run."""
    answer, reason = read("actions/runs?per_page=100&branch="
                          + urllib.parse.quote(branch, safe=""))
    if reason:
        return None, reason
    runs = answer.get("workflow_runs") if isinstance(answer, dict) else None
    if not isinstance(runs, list):
        return None, "the answer has no list of runs"
    return [r["id"] for r in runs
            if r["status"] != "completed" and r["id"] < run["id"]
            and _in_merge_queue(r["path"])], None


def write_github_value(name, value):
    """The interface's output: one line of $GITHUB_OUTPUT, when it is set."""
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def write_github_summary(text):
    """Append the text to $GITHUB_STEP_SUMMARY, when it is set."""
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text)


def github_log_group(title):
    """The workflow command that opens a log group, or closes it (None)."""
    return "::endgroup::" if title is None else f"::group::{title}"


def github_words():
    """The interface's words: what help, messages and reports name."""
    return {
        "platform": "GitHub",
        "files": (".github/workflows/git-cicd-*.yml",
                  "the generated workflows, one per trigger and "
                  "git-cicd-manual-<job>.yml per job with manual runs"),
        "generated": GENERATED_PATTERN,
        "templates": "runners/github-actions/*.yml",
        "outputs": "$GITHUB_OUTPUT",
        "summary": "$GITHUB_STEP_SUMMARY",
        "schedule": "github.event.schedule",
        "log_group": "::group:: ... ::endgroup::",
        "secrets": ("GITHUB_TOKEN",),
        "token": "GITHUB_TOKEN",
        "run": "GITHUB_SERVER_URL, GITHUB_REPOSITORY, GITHUB_RUN_ID and "
               "GITHUB_JOB",
    }


ADAPTER = {
    "check_jobs": github_check_jobs,
    "limits": github_limits,
    "job_groups": runner_groups,
    "files": github_files,
    "stale_files": stale_paths,
    "manual_file": manual_workflow_path,
    "row_in": workflow_row,
    "hand_over": write_github_output,
    "summary": write_github_summary,
    "log_group": github_log_group,
    "words": github_words,
    "this_run": github_this_run,
    "earlier_runs": github_earlier_runs,
    "output": write_github_value,
}
