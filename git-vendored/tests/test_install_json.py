"""A vendor is installed from its install.json (gcd-a4b8): what is copied,
recorded and registered, what is refused, and that a vendor's own program, run
for its `generates`, is held to its limits. Whatever fails leaves the
repository as it was. Vendors are local repositories (file:// URLs), git is
real, and the installer runs as a program where its environment matters.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
import schema_cases

from conftest import on_a_host, install_json, printed

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "templates" / "install"
SCHEMA = json.loads((ROOT / "templates/install.schema").read_text())


def _load():
    loader = importlib.machinery.SourceFileLoader("vendored_install_json",
                                                  str(INSTALL))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    module.__file__ = str(INSTALL)
    loader.exec_module(module)
    return module


inst = _load()
PKG = ".vendored/pkg/tool"
MANIFESTS = ".vendored/manifests"


def git(*args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t",
         "-c", "commit.gpgsign=false", *args],
        capture_output=True, text=True, check=True).stdout


@pytest.fixture
def adopter(tmp_path, monkeypatch, vendor_repo):
    """cwd: a repository with a tracked, an untracked and an ignored file."""
    path = tmp_path / "adopter"
    path.mkdir()
    monkeypatch.chdir(path)
    git("init", "-q", "-b", "main")
    git("remote", "add", "origin", "https://u:s3cret@git.example/o/named.git")
    (path / "README").write_text("a repository\n")
    (path / ".gitignore").write_text("ignored\n")
    (path / "link").symlink_to("README")
    git("add", "-A")
    git("commit", "-q", "-m", "start")
    (path / "untracked").write_text("mine\n")
    (path / "ignored").write_text("mine too\n")
    return path


def everything(path):
    """{path: (content or link target, mode)} of all but .git."""
    found = {}
    for p in sorted(path.rglob("*")):
        rel = p.relative_to(path)
        if rel.parts[0] != ".git" and (p.is_symlink() or p.is_file()):
            found[str(rel)] = (os.readlink(p), 0) if p.is_symlink() else \
                (p.read_bytes(), p.stat().st_mode)
    return found


def release(repo, version, shipped, **files):
    repo.write("install.json", shipped)
    repo.write("tool.sh", f"echo {version}\n")
    for name, text in files.items():
        repo.write(name.replace("__", "/"), text)
    repo.commit(version)
    repo.tag(f"v{version}")


def main(monkeypatch, *args):
    inst._LABELS_READ.clear()
    monkeypatch.setattr(sys, "argv", ["install", *args])
    inst.main()


def refused(monkeypatch, capsys, path, *args):
    """What an install says that fails and leaves everything as it was."""
    before, index = everything(path), git("status", "--porcelain")
    with pytest.raises(SystemExit) as exc:
        main(monkeypatch, *args)
    assert exc.value.code == 1
    assert everything(path) == before
    assert git("status", "--porcelain") == index
    return printed(capsys)


# ── What is installed ─────────────────────────────────────────────────────

def test_files_config_and_registry(vendor_repo, adopter, monkeypatch):
    repo = vendor_repo("tool")
    schema = '{"$schema": "x",   "type": "object"}'
    release(repo, "1.0.0", install_json(
        ("tool.sh", f"{PKG}/tool.sh", True), ("lib", f"{PKG}/lib"),
        ("page.md", "docs/tool.md"),
        config={"template": "config.json", "schema": "config.schema"},
        registry={"install_branch": "chore/get-tool",
                  "allowed": ["docs/*.md"]}),
        lib__a="a\n", lib__deep__b="b\n", page_md="", config_json="")
    repo.write("page.md", "the tool\n")
    repo.write("config.json", '{"mine":1}')
    repo.write("config.schema", schema)
    (repo.path / "lib/link").symlink_to("a")
    repo.commit("more")
    repo.move_tag("v1.0.0")
    main(monkeypatch, repo.url)

    files = [f"{PKG}/lib/a", f"{PKG}/lib/deep/b", f"{PKG}/tool.sh",
             "docs/tool.md"]
    assert inst.read_manifest("tool") == files
    assert not (adopter / PKG / "lib/link").exists()
    assert os.access(f"{PKG}/tool.sh", os.X_OK)
    assert not os.access(f"{PKG}/lib/a", os.X_OK)
    # byte for byte, and the schema is not copied
    assert Path(".vendored/configs/tool.json").read_text() == '{"mine":1}'
    assert not Path(f"{MANIFESTS}/tool.schema").exists()
    assert inst.read_registry("tool") == {
        "repo": repo.url, "install_branch": "chore/get-tool",
        "allowed": ["docs/*.md"], "generates": None}
    assert Path(f"{MANIFESTS}/tool.version").read_text() == "1.0.0\n"
    assert Path(f"{MANIFESTS}/tool.commit").read_text().strip() == \
        repo.rev("v1.0.0")


def test_an_update_keeps_what_is_the_repositorys(vendor_repo, adopter,
                                                 monkeypatch, capsys):
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json(
        ("tool.sh", f"{PKG}/tool.sh"), ("old", f"{PKG}/dir/old"),
        config={"template": "config", "schema": "schema"},
        registry={"allowed": ["old/**"]}),
        old="old\n", config="{}", schema='{"$schema": "x"}')
    main(monkeypatch, repo.url)
    config = Path(".vendored/configs/tool.json")
    config.write_text('{"ours": [1,2]}')
    registry = Path(f"{MANIFESTS}/tool.registry")
    registry.write_text(json.dumps(dict(
        json.loads(registry.read_text()), automerge=False, private=True,
        dogfood=True, protected=["p/**"])))
    Path(f"{MANIFESTS}/tool.schema").write_text("{}")
    monkeypatch.setenv("CICD_READ_TOKEN", "fake")
    release(repo, "1.1.0", install_json(config={"template": "config"}),
            config='{"new": 1}')
    capsys.readouterr()
    main(monkeypatch, "tool")
    assert config.read_text() == '{"ours": [1,2]}'
    # the vendor's fields are the new version's, by default the format's
    assert inst.read_registry("tool") == {
        "repo": repo.url, "install_branch": "chore/install-tool",
        "allowed": [".vendored/configs/tool.json"], "generates": None,
        "automerge": False, "private": True}
    # what it no longer ships is gone, with the directory and an old copy of
    # the schema
    assert not (adopter / PKG / "dir").exists()
    assert not Path(f"{MANIFESTS}/tool.schema").exists()
    assert f"tool: removed (no longer shipped): {PKG}/dir/old\n" in \
        capsys.readouterr().out


def test_a_file_becomes_a_directory_and_back(vendor_repo, adopter,
                                            monkeypatch):
    repo = vendor_repo("tool")
    program = f"{PKG}/gen"
    fields = dict(registry={"allowed": ["out"]}, generates={
        "paths": ["out"], "command": [program]})
    for version, to in (("1.0.0", "x"), ("1.1.0", "x/y"), ("1.2.0", "x")):
        release(repo, version, install_json(
            ("gen", program, True), ("tool.sh", f"{PKG}/{to}"), **fields),
            gen=f"#!/bin/bash\ncat {PKG}/{to} > out\n")
        main(monkeypatch, *([repo.url] if version == "1.0.0" else ["tool"]))
        assert Path(f"{PKG}/{to}").read_text() == f"echo {version}\n"
        assert Path("out").read_text() == f"echo {version}\n"


def test_a_version_recorded_without_its_files_is_left_alone(
        vendor_repo, adopter, monkeypatch, capsys):
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json())
    main(monkeypatch, repo.url)
    Path(f"{MANIFESTS}/tool.files").unlink()
    out = everything(adopter)
    main(monkeypatch, "tool")
    assert "already at v1.0.0, skipping" in capsys.readouterr().out
    assert everything(adopter) == out


def test_another_name_is_the_vendors_in_every_path(vendor_repo, adopter,
                                                   monkeypatch):
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json())
    main(monkeypatch, repo.url, "--name", "ours")
    assert inst.read_manifest("ours") == [".vendored/pkg/ours/tool.sh"]
    assert inst.read_registry("ours")["allowed"] == \
        [".vendored/configs/ours.json"]


def test_a_package_takes_a_file_shared_in_its_repository(
        vendor_repo, adopter, monkeypatch):
    """A stand-in for packages that share a source: `../` reaches it."""
    repo = vendor_repo("suite")
    for name in ("a", "b"):
        repo.write(f"{name}/install.json", install_json(
            ("../shared/lib.sh", ".vendored/pkg/{vendor}/lib.sh"),
            ("../shared/dir", ".vendored/pkg/{vendor}/dir")))
    repo.write("shared/lib.sh", "shared\n")
    repo.write("shared/dir/x", "x\n")
    repo.commit("one")
    for name in ("a", "b"):
        repo.tag(f"{name}/v1.0.0")
        main(monkeypatch, f"{repo.url}:{name}")
        assert Path(f".vendored/pkg/{name}/lib.sh").read_text() == "shared\n"
        assert Path(f".vendored/pkg/{name}/dir/x").read_text() == "x\n"


@pytest.mark.parametrize("private", [True, False])
def test_a_vendor_of_another_repository_is_read_with_todays_token(
        vendor_repo, adopter, private):
    """git is a stand-in that logs the header it was given, then real git; the
    vendor's program sees no token and the repository keeps none."""
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json())
    bin_dir, log = adopter.parent / "bin", adopter.parent / "git.log"
    bin_dir.mkdir()
    real = subprocess.run(["which", "git"], capture_output=True, text=True,
                          check=True).stdout.strip()
    (bin_dir / "git").write_text(
        f'#!/bin/bash\necho "$1 $GIT_CONFIG_VALUE_2" >> {log}\n'
        f'exec {real} "$@"\n')
    (bin_dir / "git").chmod(0o755)
    git("remote", "set-url", "origin", str(adopter))
    on_a_host(adopter)
    env = dict({k: v for k, v in os.environ.items()
                if not k.startswith(("GIT_CONFIG_KEY", "GIT_CONFIG_VALUE"))
                and k != "GIT_CONFIG_COUNT"},
               PATH=f"{bin_dir}:{os.environ['PATH']}",
               CICD_READ_TOKEN="fake-read", GITHUB_TOKEN="fake-run")
    result = subprocess.run(
        [sys.executable, str(INSTALL), repo.url,
         *(["--private"] if private else [])],
        capture_output=True, text=True, env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    sent = {line.split(" ", 1)[1] for line in log.read_text().splitlines()
            if line.split()[0] in ("ls-remote", "clone")}
    token = "fake-read" if private else "fake-run"
    assert sent == {"Authorization: Basic " + inst.common.basic(
        f"x-access-token:{token}")}
    assert inst.read_registry("tool").get("private") is (private or None)
    assert not any(b"fake-r" in content if isinstance(content, bytes)
                   else False for content, _ in everything(adopter).values())


# ── A release that still ships registry.protected (gcd-73fa) ──────────────

@pytest.mark.parametrize("held", [[f"{PKG}/**", "own/**"], "no list", None])
def test_registry_protected_is_ignored(vendor_repo, adopter, monkeypatch,
                                       capsys, held):
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json(registry={
        "protected": held, "allowed": ["docs/*.md"]}))
    main(monkeypatch, repo.url)
    assert inst.read_manifest_version("tool") == "1.0.0"
    assert inst.read_registry("tool") == {
        "repo": repo.url, "install_branch": "chore/install-tool",
        "allowed": ["docs/*.md"], "generates": None}
    out = printed(capsys)
    assert "protected" not in out and "warning" not in out.lower()


def test_back_to_a_release_that_ships_registry_protected(
        vendor_repo, adopter, monkeypatch):
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json(registry={"protected": ["own/**"]}))
    release(repo, "1.1.0", install_json())
    main(monkeypatch, repo.url)
    assert inst.read_manifest_version("tool") == "1.1.0"
    registry = inst.read_registry("tool")
    main(monkeypatch, "tool", "--version", "1.0.0")
    assert inst.read_manifest_version("tool") == "1.0.0"
    assert (adopter / PKG / "tool.sh").read_text() == "echo 1.0.0\n"
    assert inst.read_registry("tool") == registry
    assert "protected" not in registry


# ── What is refused ───────────────────────────────────────────────────────

def test_without_install_json_one_plain_message(vendor_repo, adopter,
                                                monkeypatch, capsys):
    repo = vendor_repo("tool")
    repo.write("install.sh", "#!/bin/bash\ntouch ran\n")
    repo.commit("an older vendor")
    repo.tag("v1.0.0")
    out = refused(monkeypatch, capsys, adopter, repo.url)
    assert [line for line in out.splitlines() if "install.json" in line] == [
        f"error: {repo.url} has no install.json, the file in which a vendor "
        "says what it installs; its publisher has to write it (git-vendored's "
        "docs/writing-a-vendor.md says how). Nothing of it was installed."]


@pytest.mark.parametrize("shipped,said", [
    ("{", "install.json cannot be read"),
    ("[]", "install.json: expected object, got []"),
    ('{"files": []}', "install.json: files: expected at least 1 item, got []"),
    (install_json(registry={"automerge": True}),
     "install.json: registry: unknown field automerge"),
    # `protected` is ignored in the registry only, and hides nothing beside it
    (install_json(protected=[f"{PKG}/**"]),
     "install.json: unknown field protected"),
    (install_json(registry={"protected": [f"{PKG}/**"], "automerge": True}),
     "install.json: registry: unknown field automerge"),
    (install_json(registry=["protected"]),
     "install.json: registry: expected object"),
    (install_json(("tool.sh", "")), 'install.json: files[0].to: expected at least 1 character, got ""'),
    (install_json(("gone", f"{PKG}/x")), "from: gone: no such file"),
    (install_json(("empty", f"{PKG}/x")), "from: empty: no such file"),
    (install_json(("../tool.sh", f"{PKG}/x")), "from: ../tool.sh: no such"),
    (install_json(("/etc/hostname", f"{PKG}/x")), "from: /etc/hostname: no"),
    (install_json((".git/config", f"{PKG}/x")), "from: .git/config: no such"),
    (install_json(("out", f"{PKG}/x")), "from: out: no such file"),
    (install_json(("outdir/hostname", f"{PKG}/x")), "from: outdir/hostname:"),
    (install_json(("tool.sh", "bin/tool")),
     f"to: bin/tool: it is neither under {PKG}/ nor in `allowed`"),
    (install_json(("tool.sh", f"{PKG}/../other/x")), "it is not a plain path"),
    (install_json(("tool.sh", "/tmp/x")), "to: /tmp/x: it is not a plain"),
    (install_json(("tool.sh", f"{PKG}/a\nb")), "it is not a plain path"),
    (install_json(("tool.sh", ".vendored/pkg/other/x"),
                  registry={"allowed": ["**"]}),
     f"under .vendored/ a vendor has only {PKG}/"),
    (install_json(("tool.sh", ".vendored/install"),
                  registry={"allowed": ["**"]}), "to: .vendored/install:"),
    (install_json(("tool.sh", ".vendored/configs/tool.json")),
     "to: .vendored/configs/tool.json: under .vendored/"),
    (install_json(("tool.sh", ".git/hooks/pre-commit"),
                  registry={"allowed": ["**"]}), "under .git/ a vendor has"),
    (install_json(("tool.sh", f"{PKG}/x"), ("tool.sh", f"{PKG}/x")),
     f"to: {PKG}/x: two entries write it"),
    (install_json(moved_to="tool"),
     "install.json: moved_to: 'tool' is neither owner/repo nor a git URL"),
    (install_json(moved_to="a/b/c"), "moved_to: owner/repo must contain"),
    (install_json(moved_to="new/suite:tool"),
     "moved_to: 'new/suite:tool' names the package tool"),
    (install_json(moved_to="https://git.example/new/suite.git:tool"),
     "names the package tool"),
    (install_json(config={"template": "tool.sh"}), "config: template tool.sh"),
    (install_json(config={"schema": "gone"}), "config: schema gone: no such"),
    (install_json(config={"schema": "old.schema"}),
     "config: schema old.schema: not a JSON Schema"),
    (install_json(generates={"paths": ["docs/**"], "command": ["make"]}),
     "generates: command: make is not a file of `files` with `executable`"),
    (install_json(generates={"paths": ["docs/**"],
                             "command": [f"{PKG}/tool.sh"]}),
     f"generates: command: {PKG}/tool.sh is not a file"),
])
def test_an_install_json_that_cannot_be_followed(
        vendor_repo, adopter, monkeypatch, capsys, shipped, said):
    repo = vendor_repo("tool")
    (repo.path / "empty").mkdir()
    (repo.path / "out").symlink_to("/etc/hostname")
    (repo.path / "outdir").symlink_to("/etc")
    repo.write("old.schema", '{"fields": {}}')
    release(repo, "1.0.0", shipped)
    out = refused(monkeypatch, capsys, adopter, repo.url)
    assert said in out
    assert f"install.json of {repo.url} cannot be followed" in out


def test_all_goes_on_past_a_vendor_that_is_refused(
        vendor_repo, adopter, monkeypatch, capsys):
    repos = {name: vendor_repo(name) for name in ("alpha", "beta")}
    for repo in repos.values():
        release(repo, "1.0.0", install_json())
        main(monkeypatch, repo.url)
        release(repo, "1.1.0", install_json())
    repos["alpha"].remove("install.json")
    repos["alpha"].commit("no install.json")
    repos["alpha"].move_tag("v1.1.0")
    with pytest.raises(SystemExit) as exc:
        main(monkeypatch, "all")
    assert exc.value.code == 1
    assert inst.read_manifest_version("alpha") == "1.0.0"
    assert inst.read_manifest_version("beta") == "1.1.0"
    out = printed(capsys)
    assert "error: alpha was refused (" in out
    assert "usually means a private repository" not in out


def test_an_install_without_its_schema_names_the_repair(
        adopter, monkeypatch, capsys):
    monkeypatch.setattr(inst, "__file__", str(adopter / "install"))
    with pytest.raises(SystemExit) as exc:
        inst.install_schema()
    assert exc.value.code == 1
    out = printed(capsys)
    assert "git-vendored's own install is not whole" in out
    assert "templates/install git-vendored --force" in out


# ── Writing, all or nothing ───────────────────────────────────────────────

@pytest.mark.parametrize("block", ["directory", "link"])
def test_a_file_that_cannot_be_written_undoes_the_others(
        vendor_repo, adopter, monkeypatch, capsys, tmp_path, block):
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json(("tool.sh", f"{PKG}/tool.sh"),
                                        ("old", f"{PKG}/old")), old="old\n")
    main(monkeypatch, repo.url)
    release(repo, "1.1.0", install_json(
        ("tool.sh", f"{PKG}/tool.sh"), ("new", f"{PKG}/a/new"),
        ("tool.sh", "docs/z"), registry={"allowed": ["docs/**"]}), new="new\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    if block == "directory":
        (adopter / "docs/z").mkdir(parents=True)
    else:
        (adopter / "docs").symlink_to(outside)
    out = refused(monkeypatch, capsys, adopter, "tool")
    assert "error: tool was not installed: " in out
    assert "The repository is as it was." in out
    assert not (adopter / PKG / "a").exists() and not list(outside.iterdir())


def test_a_link_in_the_way_is_replaced_not_followed(vendor_repo, adopter,
                                                    monkeypatch):
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json())
    (adopter / PKG).mkdir(parents=True)
    (adopter / PKG / "tool.sh").symlink_to("../../../README")
    main(monkeypatch, repo.url)
    assert not (adopter / PKG / "tool.sh").is_symlink()
    assert (adopter / "README").read_text() == "a repository\n"


def test_an_undone_link_is_a_link_again(adopter):
    changes = {"link": (b"x", 0o644), "README/x": (b"y", 0o644)}
    before = everything(adopter)
    with pytest.raises(OSError):
        inst.write_files(changes)
    assert everything(adopter) == before


# ── Generated files ───────────────────────────────────────────────────────

GENERATED = "out/*.txt"


def generator(repo, version, body, paths=(GENERATED,), allowed=(GENERATED,),
              args=("make it", "$(id)")):
    """A vendor whose program is `body` (bash), in `generates`."""
    program = f"{PKG}/gen"
    release(repo, version, install_json(
        ("gen", program, True), ("tool.sh", f"{PKG}/tool.sh"),
        registry={"allowed": list(allowed)},
        generates={"paths": list(paths), "command": [program, *args]}),
        gen="#!/bin/bash\n" + body)


def test_what_it_generates_is_installed_with_it(vendor_repo, adopter,
                                                monkeypatch, capsys):
    """It finds the vendor's new files, the repository's own, the list git
    has of them and origin's name; its arguments reach no shell."""
    repo = vendor_repo("tool")
    generator(repo, "0.9.0", "mkdir out; echo stale > out/stale.txt")
    main(monkeypatch, repo.url)
    assert Path("out/stale.txt").read_text() == "stale\n"
    generator(repo, "1.0.0", f"""set -e
cat {PKG}/tool.sh untracked link > out/a.txt
printf '%s\\n' "$@" "$(basename "$PWD")" "$(git ls-files | xargs)" \\
    "$(git config remote.origin.url)" > out/b.txt
[ ! -e ignored ]
rm out/stale.txt
touch README
echo made two
""")
    main(monkeypatch, "tool")
    assert Path("out/a.txt").read_text() == \
        "echo 1.0.0\nmine\na repository\n"
    assert Path("out/b.txt").read_text().splitlines() == [
        "make it", "$(id)", "adopter", ".gitignore README link",
        "https://git.example/o/named.git"]
    assert not Path("out/stale.txt").exists()
    assert "made two\n" in capsys.readouterr().out
    # the repository's, not the vendor's
    assert inst.read_manifest("tool") == [f"{PKG}/gen", f"{PKG}/tool.sh"]


@pytest.mark.parametrize("update", [False, True])
@pytest.mark.parametrize("body,said", [
    ("echo out > out.txt; mkdir out; echo > out/a.txt; echo why >&2; exit 3",
     f"{PKG}/gen failed: why"),
    ("exit 3", f"{PKG}/gen failed: exit 3"),
    ("mkdir out; echo > out/a.txt; echo x >> README; rm link untracked\n"
     "echo > new; echo > ignored; chmod +x .gitignore",
     f"{PKG}/gen changed what it may not (`paths` of generates): .gitignore, "
     "README, ignored, link, new, untracked"),
    (f"echo x >> {PKG}/tool.sh", f"(`paths` of generates): {PKG}/tool.sh"),
    ("mkdir out; ln -s /etc/hostname out/a.txt", "of generates): out/a.txt"),
    ("mkdir -p out/deep; echo > out/deep/a.txt", "generates): out/deep/a.txt"),
])
def test_a_command_that_fails_or_goes_outside(
        vendor_repo, adopter, monkeypatch, capsys, body, said, update):
    repo = vendor_repo("tool")
    if update:
        release(repo, "1.0.0", install_json())
        main(monkeypatch, repo.url)
        capsys.readouterr()
    generator(repo, "2.0.0", body, args=())
    out = refused(monkeypatch, capsys, adopter, "tool" if update else repo.url)
    assert "error: tool was not installed: " in out and said in out
    assert "The repository is as it was." in out


def test_a_program_that_cannot_start(vendor_repo, adopter, monkeypatch,
                                     capsys):
    repo = vendor_repo("tool")
    generator(repo, "1.0.0", "")
    repo.write("gen", "#!/no/such/interpreter\n")
    repo.commit("broken")
    repo.move_tag("v1.0.0")
    out = refused(monkeypatch, capsys, adopter, repo.url)
    assert "No such file or directory" in out


def test_outside_a_git_repository(vendor_repo, tmp_path, monkeypatch, capsys):
    repo = vendor_repo("tool")
    generator(repo, "1.0.0", "exit 0")
    with pytest.raises(SystemExit):
        main(monkeypatch, repo.url)
    assert "the repository's files cannot be listed" in printed(capsys)
    assert list(Path.cwd().iterdir()) == []


@pytest.mark.parametrize("paths,allowed,outside", [
    (["out/*.txt"], ["docs/**"], "out/*.txt"),
    (["out/**"], ["out/*"], "out/**"),
    (["out/*"], ["out/?.txt", "out/x*"], "out/*"),
    (["docs/a.md", "**"], ["docs/**"], "**"),
])
def test_paths_outside_allowed(vendor_repo, adopter, monkeypatch, capsys,
                               paths, allowed, outside):
    """Refused before the command runs."""
    ran = adopter.parent / "ran"
    repo = vendor_repo("tool")
    generator(repo, "1.0.0", f"touch {ran}", paths=paths, allowed=allowed)
    out = refused(monkeypatch, capsys, adopter, repo.url)
    assert f"generates: paths: {outside} is not within `allowed`" in out
    assert not ran.exists()


@pytest.mark.parametrize("path,allowed", [
    ("a/b", "a/b"), ("a/*.yml", "a/**"), ("a/x-*.yml", "a/*.yml"),
    ("a/?", "a/*"), ("a/**", "**")])
def test_paths_within_allowed(path, allowed):
    assert inst.pattern_within(path, [allowed])


TOKENS = ("CICD_WRITE_TOKEN", "CICD_READ_TOKEN", "GITHUB_TOKEN", "GH_TOKEN",
          "SOME_OTHER_SECRET", "GIT_CONFIG_VALUE_0")


def test_the_command_sees_no_token(vendor_repo, adopter):
    """Whatever variable holds one. The program copies its environment and its
    git config into the file it may write."""
    repo = vendor_repo("tool")
    generator(repo, "1.0.0", "mkdir out\n"
              "{ env; cat .git/config; } > out/env.txt\n")
    env = dict(os.environ, **dict.fromkeys(TOKENS, "s3cret-value"),
               GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="x.y")
    result = subprocess.run([sys.executable, str(INSTALL), repo.url], env=env,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    seen = Path("out/env.txt").read_text()
    assert "PATH=" in seen and "s3cret" not in seen
    assert not [name for name in TOKENS if f"{name}=" in seen]


def test_a_command_that_needs_a_token_fails_the_install(
        vendor_repo, adopter, monkeypatch, capsys):
    monkeypatch.setenv("CICD_WRITE_TOKEN", "s3cret-value")
    repo = vendor_repo("tool")
    generator(repo, "1.0.0", '[ -n "$CICD_WRITE_TOKEN" ] || '
              '{ echo "no token to be seen"; exit 1; }')
    out = refused(monkeypatch, capsys, adopter, repo.url)
    assert "failed: no token to be seen" in out


def test_no_copy_is_left_behind(vendor_repo, adopter, monkeypatch, tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    monkeypatch.setattr(inst.tempfile, "tempdir", str(scratch))
    repo = vendor_repo("tool")
    generator(repo, "1.0.0", "exit 1")
    with pytest.raises(SystemExit):
        main(monkeypatch, repo.url)
    assert list(scratch.iterdir()) == []


# ── A file of the repository is not the vendor's ──────────────────────────

ANY = {"allowed": ["**"]}
REPLACES = "it would replace files of the repository that it did not install: "


@pytest.mark.parametrize("name", ["README", "link", "untracked", "ignored"])
def test_a_copied_file_that_is_there(vendor_repo, adopter, monkeypatch, capsys,
                                     name):
    """Whatever `allowed` says; at a first install and at an update."""
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json(
        ("tool.sh", f"{PKG}/tool.sh"), ("tool.sh", name), registry=ANY))
    out = refused(monkeypatch, capsys, adopter, repo.url)
    assert f"{REPLACES}{name}. Remove them" in out
    release(repo, "0.9.0", install_json(registry=ANY))
    main(monkeypatch, repo.url, "--version", "0.9.0")
    assert f"{REPLACES}{name}. " in refused(monkeypatch, capsys, adopter,
                                            "tool")


def test_a_workflow_written_by_hand_and_a_new_one(vendor_repo, adopter,
                                                  monkeypatch, capsys):
    """The same content is no reason either: the file would be protected, and
    removed with the vendor. Without the file it is installed, and an update
    replaces what the install before it wrote."""
    workflow = ".github/workflows/tool.yml"
    shipped = install_json(("tool.sh", "{workflows}tool.yml"),
                           registry={"allowed": ["{workflows}*"]})
    repo = vendor_repo("tool")
    release(repo, "1.0.0", shipped)
    Path(workflow).parent.mkdir(parents=True)
    Path(workflow).write_text("echo 1.0.0\n")
    out = refused(monkeypatch, capsys, adopter, repo.url)
    assert f"{REPLACES}{workflow}. " in out

    Path(workflow).unlink()
    main(monkeypatch, repo.url)
    assert inst.read_manifest("tool") == [workflow]
    release(repo, "1.1.0", shipped)
    main(monkeypatch, "tool")
    assert Path(workflow).read_text() == "echo 1.1.0\n"


@pytest.mark.parametrize("body", ["echo x > out/a.txt", "rm out/a.txt"])
def test_a_generated_file_that_is_there(vendor_repo, adopter, monkeypatch,
                                        capsys, body):
    """One that the command leaves as it is stops nothing. Once the vendor is
    installed its `paths` are its own."""
    Path("out").mkdir()
    Path("out/a.txt").write_text("ours\n")
    repo = vendor_repo("tool")
    generator(repo, "1.0.0", body)
    assert f"{REPLACES}out/a.txt. " in refused(monkeypatch, capsys, adopter,
                                               repo.url)
    generator(repo, "1.1.0", "echo b > out/b.txt")
    main(monkeypatch, repo.url)
    assert Path("out/a.txt").read_text() == "ours\n"
    generator(repo, "1.2.0", "echo c > out/b.txt")
    main(monkeypatch, "tool")
    assert Path("out/b.txt").read_text() == "c\n"


def test_an_update_that_begins_to_generate_a_file_that_is_there(
        vendor_repo, adopter, monkeypatch, capsys):
    """The version before could write it by `allowed`, and did not."""
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json(registry=ANY))
    main(monkeypatch, repo.url)
    generator(repo, "1.1.0", "echo x > README", paths=["**"], allowed=["**"])
    assert f"{REPLACES}README. " in refused(monkeypatch, capsys, adopter,
                                            "tool")


def test_a_registry_that_does_not_say_what_was_generated(
        vendor_repo, adopter, monkeypatch, capsys):
    """As git-vendored 0.12.2 to 0.21.2 wrote it. A file the vendor generates
    may be its own, by `allowed`; one it copies is its own only when its list of
    files has it."""
    repo = vendor_repo("tool")
    generator(repo, "1.0.0", "mkdir out; echo a > out/a.txt", allowed=["**"])
    main(monkeypatch, repo.url)
    registry = inst.read_registry("tool")
    del registry["generates"]
    inst.write_registry("tool", registry)
    release(repo, "1.1.0", install_json(("tool.sh", "README"), registry=ANY))
    assert f"{REPLACES}README. " in refused(monkeypatch, capsys, adopter,
                                            "tool")
    generator(repo, "1.2.0", "echo b > out/a.txt", allowed=["**"])
    main(monkeypatch, "tool")
    assert Path("out/a.txt").read_text() == "b\n"
    assert inst.read_registry("tool")["generates"]["paths"] == [GENERATED]


# ── {workflows} ───────────────────────────────────────────────────────────

SHIPS_WORKFLOWS = json.loads(install_json(
    ("tool.sh", "{workflows}{vendor}.yml"), ("tool.sh", f"{PKG}/tool.sh", True),
    registry={"allowed": ["docs/*", "{workflows}{vendor}*"]},
    generates={"paths": ["{workflows}{vendor}-*.yml"],
               "command": [f"{PKG}/tool.sh", "generate"]}))


@pytest.mark.parametrize("directories", [["ci/"], ["ci/", ".other/flows/"]])
def test_workflows_is_each_runners_directory(tmp_path, monkeypatch,
                                             directories):
    monkeypatch.setattr(inst, "workflows_dirs", lambda: directories)
    (tmp_path / "install.json").write_text(json.dumps(SHIPS_WORKFLOWS))
    shipped, errors = inst.read_install_json(tmp_path, None, "tool")
    assert errors == []
    assert [f["to"] for f in shipped["files"]] == [
        *(f"{d}tool.yml" for d in directories), f"{PKG}/tool.sh"]
    assert shipped["registry"]["allowed"] == [
        "docs/*", *(f"{d}tool*" for d in directories)]
    assert shipped["generates"] == {
        "paths": [f"{d}tool-*.yml" for d in directories],
        "command": [f"{PKG}/tool.sh", "generate"]}


def test_workflows_without_a_runner_is_refused(vendor_repo, adopter,
                                               monkeypatch, capsys, tmp_path):
    """Only a vendor that uses it."""
    monkeypatch.setattr(inst.RUNNERS, "directory", str(tmp_path / "none"))
    monkeypatch.setattr(inst.RUNNERS, "modules", {})
    repo = vendor_repo("tool")
    release(repo, "1.0.0", json.dumps(SHIPS_WORKFLOWS))
    out = refused(monkeypatch, capsys, adopter, repo.url)
    assert "install.json: {workflows} is the directory a runner keeps" in out
    assert "git-vendored has no adapter of a runner here" in out
    release(repo, "1.1.0", install_json())
    main(monkeypatch, repo.url)
    assert inst.read_manifest_version("tool") == "1.1.0"


# ── A vendor that has moved ───────────────────────────────────────────────

@pytest.fixture
def moves(vendor_repo, adopter, monkeypatch, capsys):
    """tool, installed at 1.0.0 from `old`, whose 1.1.0 has moved to `new`;
    `new` has no tag yet."""
    old, new = vendor_repo("tool"), vendor_repo("elsewhere")
    release(old, "1.0.0", install_json())
    main(monkeypatch, old.url)
    release(old, "1.1.0", install_json(moved_to=new.url))
    new.commit("not released")
    capsys.readouterr()
    return old, new


def test_an_update_follows_a_vendor_that_moved(moves, monkeypatch, capsys):
    old, new = moves
    said = f"tool has moved from {old.url} to {new.url}\n"
    new.tag("v1.1.0")
    registry = {**inst.read_registry("tool"), "automerge": True}
    inst.write_registry("tool", registry)
    main(monkeypatch, "tool")
    assert capsys.readouterr().out.count(said) == 1
    assert inst.read_registry("tool") == {**registry, "repo": new.url}

    # From there on it is read at the new address, which says nothing new, and
    # stays there when the field is dropped.
    for version, fields in (("1.2.0", {"moved_to": new.url}), ("1.3.0", {})):
        release(new, version, install_json(**fields))
        main(monkeypatch, "tool")
        assert "moved" not in capsys.readouterr().out
        assert inst.read_manifest_version("tool") == version
        assert inst.read_registry("tool")["repo"] == new.url


def test_a_vendor_added_from_its_old_address(moves, adopter, monkeypatch,
                                             capsys):
    old, new = moves
    args = (old.url, "--name", "again")
    inst.write_registry("tool", {**inst.read_registry("tool"),
                                 "repo": "o/other"})
    refused(monkeypatch, capsys, adopter, *args)
    new.tag("v1.1.0")
    main(monkeypatch, *args)
    out = capsys.readouterr().out
    assert f"again has moved from {old.url} to {new.url}\n" in out
    assert f"  repo: {new.url}\n" in out
    assert inst.read_registry("again")["repo"] == new.url


@pytest.mark.parametrize("args", [("tool",), ("all",)])
def test_a_version_that_is_not_at_the_new_address(moves, adopter, monkeypatch,
                                                  capsys, args):
    old, new = moves
    out = refused(monkeypatch, capsys, adopter, *args)
    assert (f"error: tool was not installed: it says that it has moved from "
            f"{old.url} to {new.url}, and v1.1.0 cannot be found there: "
            ) in out
    assert "The repository is as it was." in out


def test_a_new_address_that_cannot_be_read(moves, adopter, monkeypatch,
                                           capsys):
    old, new = moves
    new.path.rename(new.path.with_name("gone"))
    assert "cannot be found there: cannot list the refs of" in refused(
        monkeypatch, capsys, adopter, "tool")


def test_a_package_that_moved_keeps_its_name(vendor_repo, adopter,
                                             monkeypatch):
    old, new = vendor_repo("suite"), vendor_repo("renamed")
    old.write("a/install.json", install_json(moved_to=new.url))
    old.write("a/tool.sh", "echo a\n")
    new.commit("a")
    old.commit("a")
    for repo in (old, new):
        repo.tag("a/v1.0.0")
    main(monkeypatch, f"{old.url}:a")
    registry = inst.read_registry("a")
    assert (registry["repo"], registry["package"]) == (new.url, "a")


# ── The schema and the installer agree ────────────────────────────────────

PLACES = schema_cases.places(SCHEMA)
OBJECTS = [p for p in PLACES if "properties" in p.node]


def errors(shipped):
    return inst.common.schema_findings(shipped, SCHEMA, "install.json",
                                       inst.hide)


def by_pointer(place):
    return place.pointer


def test_the_schema_is_a_json_schema():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)


@pytest.mark.parametrize("package", ["git-cicd", "git-docs", "git-semver",
                                     "git-vendored"])
def test_each_package_of_this_repository_can_be_installed(package):
    shipped = json.loads((ROOT.parent / package / "install.json").read_text())
    jsonschema.validate(shipped, SCHEMA)
    shipped, wrong = inst.read_install_json(ROOT.parent, package, package)
    assert wrong == []
    files, problems = inst.vendor_files(ROOT.parent, package, package, shipped)
    assert files and problems == []


@pytest.mark.parametrize("place", PLACES, ids=by_pointer)
def test_what_the_schema_allows_is_accepted(place):
    for value in schema_cases.allowed(SCHEMA, place.node):
        jsonschema.validate(place.put(value), SCHEMA)
        assert errors(place.put(value)) == []


@pytest.mark.parametrize("place", OBJECTS, ids=by_pointer)
def test_a_key_the_schema_lacks_is_refused(place):
    assert place.node["additionalProperties"] is False
    least = schema_cases.minimal(SCHEMA, place.node)
    assert errors(place.put({**least, "not_a_key": "x"}))


JUNK = ["", [], [""], [[]], {}, {"": {}}, {"x": 1}, 0, True, None]


@pytest.mark.parametrize("place", PLACES, ids=by_pointer)
def test_what_the_schema_refuses_the_installer_refuses(place):
    schema = jsonschema.Draft202012Validator(SCHEMA)
    least = schema_cases.minimal(SCHEMA, place.node)
    values = JUNK + [{k: v for k, v in least.items() if k != key}
                     for key in place.node.get("required", [])]
    assert [value for value in values
            if schema.is_valid(place.put(value)) != (errors(
                place.put(value)) == [])] == []


@pytest.mark.parametrize("key", SCHEMA["$defs"]["registry"]["properties"])
def test_a_declared_default_is_the_installers(tmp_path, key):
    default = SCHEMA["$defs"]["registry"]["properties"][key]["default"]
    (tmp_path / "install.json").write_text(install_json())
    shipped, _ = inst.read_install_json(tmp_path, None, "tool")
    assert shipped["registry"][key] == inst._named(default, "tool", [""])


def test_a_vendor_that_is_current_is_left_as_an_install_would(
        vendor_repo, adopter, monkeypatch, capsys):
    """The copy of the schema that git-vendored 0.12.2 made goes, and a listed
    file that is gone is listed no longer."""
    repo = vendor_repo("tool")
    release(repo, "1.0.0", install_json())
    main(monkeypatch, repo.url)
    listed, schema = inst.read_manifest("tool"), f"{MANIFESTS}/tool.schema"
    Path(schema).write_text("{}")
    inst.write_manifest("tool", [*listed, "gone.yml"])
    capsys.readouterr()
    main(monkeypatch, "tool")
    out = capsys.readouterr().out
    assert f"tool: removed {schema} (no longer used)\n" in out
    assert (f"tool: dropped from {MANIFESTS}/tool.files (not there): gone.yml\n"
            in out)
    assert not Path(schema).exists()
    assert inst.read_manifest("tool") == listed
    main(monkeypatch, "tool")
    out = capsys.readouterr().out
    assert "removed" not in out and "dropped" not in out
