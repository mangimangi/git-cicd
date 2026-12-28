"""The world of the recorded workspace check, built for git-host or git-cicd.

world.json holds a workspace file, the requirement files each covered
repository holds on its default branch, and a stand-in host: the GitHub API's
answers by URL (one for a request with the token, one for a request without
it). build() makes the repositories as local git repositories, points the
workspace's URLs at them through git's `url.<path>.insteadOf` (so git fetches
locally while the check sees the URL's host), replaces the host reader's
transport with the stand-in and runs the check: no network, no real token.

The recorded outputs next to this file (git-host-0.1.2.*) were written once
by running this module as a script with the module of git-host 0.1.2's
script (mangimangi/git-host main, commit 6cdbe44), from a read-only clone
outside this repository:

    python3 world.py <path of git-host's script>

tests/test_workspace_recorded.py builds the same world for git-cicd and
compares its output with them, byte for byte, apart from the tool's name
and the workspace file's name.
"""

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
WORLD = json.loads((HERE / "world.json").read_text())

# What the recording names, and what git-cicd names in its place, replaced
# in this order: the workspace file's name, then the tool's name where it
# prefixes an error ("git-host: "); the requirement files keep their name
# (git-host.requires.json).
NAMES = {"file": ("git-host.json", "git-cicd.workspace.json"),
         "tool": ("git-host: ", "git-cicd: ")}


def _git(*args, cwd):
    env = dict(os.environ, GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull)
    subprocess.run(["git", "-c", "user.name=Test",
                    "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", *args],
                   cwd=cwd, env=env, check=True, capture_output=True)


def _sources(tmp, config):
    """Make each covered repository and point its URL at it."""
    lines = []
    for name, files in WORLD["sources"].items():
        path = tmp / "sources" / name
        path.mkdir(parents=True)
        _git("init", "--quiet", "--initial-branch=trunk", cwd=path)
        for rel, content in files.items():
            target = path / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content if isinstance(content, str)
                              else json.dumps(content))
        if name not in WORLD["unfetchable"]:   # no commit: HEAD is not found
            _git("add", "-A", cwd=path)
            _git("commit", "--quiet", "--allow-empty", "-m", "c", cwd=path)
        url = WORLD["workspace"]["repositories"][name]["url"]
        lines.append(f'[url "{path}"]\n\tinsteadOf = {url}\n')
    config.write_text("".join(lines))


def _transport(url, headers):
    """The stand-in host: the recorded answer, or a 404."""
    answers = WORLD["host"].get(url, {})
    kind = "token" if "Authorization" in headers else "anonymous"
    status, body = answers.get(kind) or answers.get("token") or \
        [404, {"message": "Not Found"}]
    return status, json.dumps(body).encode()


def _query(headers, variables):
    """git-cicd's GraphQL query for the merge settings, which git-host did
    not make: the settings of world.json's anonymous answer, which git-host
    read a second time without the token, under GraphQL's names."""
    url = "https://api.github.com/repos/{owner}/{name}".format(**variables)
    _, body = WORLD["host"].get(url, {}).get("anonymous", [404, {}])
    names = {"allow_merge_commit": "mergeCommitAllowed",
             "allow_squash_merge": "squashMergeAllowed",
             "allow_rebase_merge": "rebaseMergeAllowed",
             "delete_branch_on_merge": "deleteBranchOnMerge",
             "allow_auto_merge": "autoMergeAllowed"}
    found = {names[k]: v for k, v in body.items() if k in names}
    return 200, json.dumps({"data": {"repository": found}}).encode()


@contextlib.contextmanager
def _env(**values):
    saved = {k: os.environ.get(k) for k in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def build(module, tmp, argv_prefix, token_env, file_name, reader=None):
    """Run the check of `module` in a world made under `tmp`; returns
    {"text": ..., "json": ..., "error": ..., "error.json": ...}, each
    "<exit code>\\n<stdout>" (and stderr for the error case)."""
    tmp = Path(tmp)
    config = tmp / "gitconfig"
    _sources(tmp, config)
    ws = tmp / "workspace"
    ws.mkdir()
    (ws / file_name).write_text(json.dumps(WORLD["workspace"], indent=2))
    bad = tmp / "bad"
    bad.mkdir()
    (bad / file_name).write_text(json.dumps(
        dict(WORLD["workspace"], extra=True)))
    reader = reader or module   # where the host is read: git-host was one file
    reader.github_transport = _transport
    reader.github_query = _query
    reader._GITHUB_CLIENTS.clear()
    out = {}
    cwd = os.getcwd()
    try:
        with _env(GIT_CONFIG_GLOBAL=str(config), GIT_CONFIG_NOSYSTEM="1",
                  **{token_env: WORLD["token"]}):
            for key, place, extra in (("text", ws, []), ("json", ws, ["--json"]),
                                      ("error", bad, []),
                                      ("error.json", bad, ["--json"])):
                os.chdir(place)
                reader._GITHUB_CLIENTS.clear()
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), \
                        contextlib.redirect_stderr(stderr):
                    code = module.main(argv_prefix + extra)
                text = f"{code}\n{stdout.getvalue()}"
                if key.startswith("error"):
                    text += f"--- stderr\n{stderr.getvalue()}"
                out[key] = text
    finally:
        os.chdir(cwd)
    return out


def _import(path):
    loader = importlib.machinery.SourceFileLoader("git_host", path)
    spec = importlib.util.spec_from_loader("git_host", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


if __name__ == "__main__":
    import tempfile
    git_host = _import(sys.argv[1])
    with tempfile.TemporaryDirectory() as tmp:
        outputs = build(git_host, tmp, ["check"], "GIT_HOST_TOKEN",
                        "git-host.json")
    for key, text in outputs.items():
        (HERE / f"git-host-0.1.2.{key}.out").write_text(text)
