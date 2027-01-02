"""What several of this repository's tools do alike: their one source.

An install copies this file into each package that uses it (`files` in the
package's install.json), and a tool reads the copy it was released with, never
another package's; run from this repository's source, it reads this file. So a
change here is a change of every package, and raises the version of each.

A helper belongs here when two programs need the same of it. What names a host
or a platform, or exists to talk to one, does not: that is in the adapters, the
files hosts/ and runners/ beside this one, which an install copies too and
`Adapters` loads. It uses the Python standard library and git only, and nothing of
the tool that loads it.
"""

import argparse
import base64
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import types


class ConfigError(Exception):
    """The config breaks the interface. Carries every error found."""

    def __init__(self, errors):
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


class UsageError(Exception):
    """A request the tool refuses (exit 2)."""


# ── Values and paths ────────────────────────────────────────────────────────

def is_str_list(value):
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool) \
        and value >= 0


# The name of a vendor and of a package: a directory, the start of a file's
# name and of a tag, and a word of a command line, so safe as each.
_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
NAME_RULE = ("letters, digits, '.', '_', '-', starting with a letter or "
             "digit")


def is_name(value):
    """Whether a value may name a vendor or a package (NAME_RULE)."""
    return isinstance(value, str) and _NAME_RE.fullmatch(value) is not None


def norm(path):
    return os.path.normpath(path).replace(os.sep, "/")


def check_relpath(path, where):
    """Errors for a path that must stay in the repository: non-empty,
    relative, without `..` segments."""
    if path == "":
        return [f"{where}: empty path"]
    if os.path.isabs(path):
        return [f"{where}: {path} is an absolute path; use a path relative "
                "to the repository root"]
    if ".." in path.replace("\\", "/").split("/"):
        return [f"{where}: {path} contains a '..' segment"]
    return []


@functools.lru_cache(maxsize=None)
def compile_pattern(pattern):
    """Compile a path pattern to a regex matching a whole path.

    `*` matches any characters within one path segment (never `/`), `?` one
    character other than `/`, `**` any characters, `/` included: a trailing
    `dir/**` matches everything under `dir`, and a `**/` segment may also
    match no directory at all (`docs/**/*.md` matches `docs/a.md`).
    Everything else is literal. fnmatch is not used: its `*` crosses `/`.
    """
    words = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    out = [words.get(part) or re.escape(part) for part in
           re.split(r"((?:(?<=/)|\A)\*\*/|\*\*|\*|\?)", pattern)]
    return re.compile("".join(out) + r"\Z", re.DOTALL)


def matches(pattern, path):
    """Whether the path pattern matches the path as a whole."""
    return compile_pattern(pattern).match(path) is not None


def matches_any(patterns, path):
    return any(matches(pattern, path) for pattern in patterns)


# ── JSON Schema ─────────────────────────────────────────────────────────────
#
# The part of JSON Schema a config's schema may use. git-docs renders these
# words and refuses a schema with any other; schema_findings reads the same.

SCHEMA_TYPES = ("string", "integer", "number", "boolean", "array", "object",
                "null")


def json_type(value):
    """The JSON type of a parsed value."""
    if value is None or isinstance(value, bool):
        return "null" if value is None else "boolean"
    return {str: "string", int: "integer", float: "number", list: "array",
            dict: "object"}[type(value)]


def _is_types(value):
    return value in SCHEMA_TYPES if isinstance(value, str) else (
        is_str_list(value) and value != []
        and all(t in SCHEMA_TYPES for t in value))


def _schema_regex(pattern):
    """A schema's pattern compiled. Its `$` is the end of the text, as JSON
    Schema has it; Python's also matches before a newline there."""
    return re.compile(re.sub(r"(\\.|\[\^?\]?(?:\\.|[^\]\\])*\])|\$",
                             lambda m: m[1] or r"\Z", pattern, flags=re.S))


def _is_pattern(value):
    try:
        return isinstance(value, str) and bool(_schema_regex(value))
    except re.error:
        return False


# Each word, with what its value must be.
SCHEMA_WORDS = {
    **dict.fromkeys(("title", "description", "$ref"),
                    lambda v: isinstance(v, str)),
    "pattern": _is_pattern,
    **dict.fromkeys(("default", "const"), lambda v: True),
    **dict.fromkeys(("examples", "enum", "oneOf", "anyOf"),
                    lambda v: isinstance(v, list) and v != []),
    **dict.fromkeys(("minLength", "maxLength", "minItems", "maxItems",
                     "minProperties", "maxProperties"), is_count),
    **dict.fromkeys(("minimum", "maximum"),
                    lambda v: json_type(v) in ("integer", "number")),
    "type": _is_types,
    "required": is_str_list,
    "uniqueItems": lambda v: isinstance(v, bool),
    "properties": lambda v: isinstance(v, dict),
    # what these hold is a schema, checked as one
    **dict.fromkeys(("items", "propertyNames", "additionalProperties"),
                    lambda v: True),
}
SCHEMA_ROOT_WORDS = {"$schema": lambda v: isinstance(v, str),
                     "$id": lambda v: isinstance(v, str),
                     "$defs": lambda v: isinstance(v, dict)}
SCHEMA_DEFS = "#/$defs/"
# The limits of a size: the type they are for, and what they say for a count
# of one and for more.
SCHEMA_LIMITS = {
    "minLength": ("string", "at least", "character", "characters"),
    "maxLength": ("string", "at most", "character", "characters"),
    "minItems": ("array", "at least", "item", "items"),
    "maxItems": ("array", "at most", "item", "items"),
    "minProperties": ("object", "at least", "entry", "entries"),
    "maxProperties": ("object", "at most", "entry", "entries"),
}


def limit_text(word, n):
    """What a limit of a size says: at least 1 character."""
    _, bound, one, many = SCHEMA_LIMITS[word]
    return f"{bound} {n} {one if n == 1 else many}"


def _comparable(value):
    """A parsed value to compare as JSON does: true is not 1."""
    if isinstance(value, dict):
        return {key: _comparable(held) for key, held in value.items()}
    if isinstance(value, list):
        return [_comparable(held) for held in value]
    return (value, isinstance(value, bool))


def schema_findings(value, schema, name, hide):
    """What of a parsed value the schema does not allow, one line each: `name`,
    the file's, then the path of the keys to the place, then what is wrong.

        config: jobs.test.steps[0]: expected string or array, got 3

    The schema is one git-docs can show: it has SCHEMA_WORDS only. `default`,
    `examples`, `title` and `description` allow or refuse nothing. An integer
    is written without a fraction: 3.0 is none. `hide` is the tool's function
    from a text to it without a token; a value is hidden before it is cut
    short, which could leave a part of a token. The keys are the caller's to
    hide, with the whole line."""

    def text(value):
        return hide(json.dumps(value))[:60]

    def got(value):
        return f"got {text(value)}"

    def shown(key):
        return key if key and key.isprintable() else json.dumps(key)

    def either(texts):
        return " or ".join(texts)

    def definition(node):
        return schema["$defs"][node["$ref"].removeprefix(SCHEMA_DEFS)]

    def whole(node):
        while "$ref" in node:
            node = {**definition(node),
                    **{k: v for k, v in node.items() if k != "$ref"}}
        return node

    def kinds(node):
        """The types a schema allows; none when it does not say."""
        kind = whole(node).get("type", [])
        return [kind] if isinstance(kind, str) else kind

    def fits(value, node):
        kind, allowed = json_type(value), kinds(node)
        return not allowed or kind in allowed or (
            kind == "integer" and "number" in allowed)

    def called(node):
        """Its title, else the first sentence of its description."""
        words = (node.get("title") or node.get("description", "")).split()
        sentence = " ".join(words).partition(". ")[0].rstrip(".")
        return f" ({sentence})" if sentence else ""

    def form(node):
        """One of the forms of a oneOf or anyOf, in words."""
        node = whole(node)
        if "const" in node or "enum" in node:
            return either(map(json.dumps, node.get("enum")
                              or [node["const"]]))
        keys = " and ".join(node.get("required", []))
        return (either(kinds(node)) or ("object" if keys else "a value")) + (
            f" with {keys}" if keys else "") + called(node)

    def look_forms(value, forms, only_one, place):
        found = [look(value, node, place) for node in forms]
        fit = found.count([])
        if fit == 1 or (fit and not only_one):
            return []
        # the one form it can be meant as says more than a list of them
        meant = [errors for errors, node in zip(found, forms)
                 if kinds(node) and fits(value, node)
                 and not {"const", "enum"} & set(whole(node))]
        if not fit and len(meant) == 1:
            return meant[0]
        return [f"{at(place)}: expected {'only one of ' if fit else ''}"
                f"{either(map(form, forms))}, {got(value)}"]

    def at(place):
        return f"{name}: {place}" if place else name

    def look(value, node, place):
        if "type" in node and not fits(value, node):
            return [f"{at(place)}: expected {either(kinds(node))}, "
                    f"{got(value)}"]
        found = look(value, definition(node), place) if "$ref" in node else []
        kind = json_type(value)

        def expected(what):
            found.append(f"{at(place)}: expected {what}, {got(value)}")

        for values in ([node["const"]] if "const" in node else None,
                       node.get("enum")):
            if values and _comparable(value) not in map(_comparable, values):
                expected(either(map(json.dumps, values)))
        for word in ("oneOf", "anyOf"):
            if word in node:
                found += look_forms(value, node[word], word == "oneOf", place)
        for word, (sized, *_) in SCHEMA_LIMITS.items():
            if word in node and kind == sized and (
                    len(value) < node[word] if word.startswith("min")
                    else len(value) > node[word]):
                expected(limit_text(word, node[word]))
        if kind in ("integer", "number"):
            if value < node.get("minimum", value):
                expected(f"at least {node['minimum']}")
            if value > node.get("maximum", value):
                expected(f"at most {node['maximum']}")
        elif kind == "string":
            if "pattern" in node and not _schema_regex(
                    node["pattern"]).search(value):
                expected(f"text that matches {node['pattern']}{called(node)}")
        elif kind == "array":
            same = [_comparable(held) for held in value]
            for i, held in enumerate(value):
                if node.get("uniqueItems") and same[i] in same[:i]:
                    found.append(f"{at(f'{place}[{i}]')}: {text(held)} is "
                                 f"there already, at [{same.index(same[i])}]")
                found += look(held, node.get("items", {}), f"{place}[{i}]")
        elif kind == "object":
            found += look_keys(value, node, place)
        return found

    def look_keys(value, node, place):
        found = [f"{at(place)}: {key} is missing"
                 for key in node.get("required", []) if key not in value]
        known = node.get("properties", {})
        others = node.get("additionalProperties", True)
        for key, held in value.items():
            below = f"{place}.{shown(key)}" if place else shown(key)
            found += look(key, node.get("propertyNames", {}),
                          f"{place}: a key" if place else "a key")
            if key in known:
                found += look(held, known[key], below)
            elif others is False or known and others is not True \
                    and not fits(held, others):
                # beside known keys, a value of another type is a slip in one
                more = [] if others is False else [
                    f"any other that holds {either(kinds(others))}"]
                found.append(f"{at(place)}: unknown field {shown(key)} "
                             f"(allowed: {', '.join([*known, *more])})")
            elif others is not True:
                found += look(held, others, below)
        return found

    return look(value, schema, "")


# ── Files with one form ─────────────────────────────────────────────────────

def read_config(path):
    """The JSON a tool's config holds. ConfigError when the file cannot be
    read, is not UTF-8 or is not JSON; what it holds is the tool's to check."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise ConfigError([f"config: cannot read {path}: {e.strerror}"])
    except UnicodeDecodeError:
        raise ConfigError([f"config: {path} is not UTF-8 text"])
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ConfigError([f"config: {path} is not valid JSON: {e}"])


def own_templates(program):
    """The directory templates/ beside `program`, the tool's file, in its
    source and in an install alike."""
    return os.path.join(os.path.dirname(os.path.realpath(program)),
                        "templates")


def own_schema(program):
    """The schema of a tool's config."""
    return read_config(os.path.join(own_templates(program), "config.schema"))


def version_text(text):
    """(what a version file's text says, whether it keeps the rule): it is the
    text without the white space around it, and must be one line."""
    text = text.strip()
    return text, len(text.splitlines()) == 1


_NUMBER = "(0|[1-9][0-9]*)"
_VERSION_RE = re.compile(rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}")


def parse_version(text):
    """The three numbers of a version X.Y.Z, or None for any other text (None
    too). They are written in ASCII digits and, as Semantic Versioning says
    (item 2), without leading zeros: 01.2.3 is no version. The v of a tag is
    not part of it: who reads a tag takes it off."""
    match = _VERSION_RE.fullmatch(text or "")
    return tuple(map(int, match.groups())) if match else None


def format_version(version):
    """The text X.Y.Z of a version's three numbers."""
    return ".".join(map(str, version))


# ── Documents ───────────────────────────────────────────────────────────────
#
# The reference a tool writes of itself: Markdown under two lines of front
# matter, its name and description, for a site to take.

def write_document(directory, slug, name, description, body):
    """Write one document as <directory>/<slug>.md, the directory made when it
    is not there. An OSError is the tool's to report."""
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, f"{slug}.md"), "w",
              encoding="utf-8") as f:
        f.write(f"---\nname: {name}\ndescription: {description}\n---\n"
                f"# {name}\n\n{body.strip()}\n")


def write_state(directory, config, templates, **kinds):
    """Write what a tool says of a repository, for the site of `git-docs
    build-state`: its `config` with the schema, and each kind of record, given
    as <kind>=[record, ...], with its schema and view. Those are the files
    config.schema, <kind>.schema and <kind>.view.json of the directory
    `templates`. `directory` is made when it is not there. An OSError is the
    tool's to report."""
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "config.json"), "w",
              encoding="utf-8") as f:
        f.write(json.dumps(config, indent=2) + "\n")
    shipped = ["config.schema"]
    for kind, records in kinds.items():
        data = os.path.join(directory, f"{kind}.records")
        os.makedirs(data, exist_ok=True)
        with open(os.path.join(data, f"{kind}.jsonl"), "w",
                  encoding="utf-8") as f:
            f.writelines(json.dumps(record) + "\n" for record in records)
        shipped += [f"{kind}.schema", f"{kind}.view.json"]
    for name in shipped:
        shutil.copyfile(os.path.join(templates, name),
                        os.path.join(directory, name))


def md_cell(text):
    """Text as a table's cell holds it: on one line, its bars escaped."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def md_code(text):
    """Text as inline code, shown literally whatever it holds, also in a
    table's cell."""
    text = md_cell(text)
    fence = "`"
    while fence in text:
        fence += "`"
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def md_table(header, rows):
    """A Markdown table; a cell is Markdown, whose code may have its bars
    escaped already (md_code)."""
    lines = [header, ["---"] * len(header), *rows]
    return "".join("| " + " | ".join(
        re.sub(r"(?<!\\)\|", r"\\|", " ".join(cell.split()))
        for cell in line) + " |\n" for line in lines)


# ── git ─────────────────────────────────────────────────────────────────────

def git(*args, cwd=None, check=False, env=None):
    """Run git with a list argv (never through a shell). `env`, when given,
    is its whole environment. Bytes that are no text, as a file shown may
    hold, are read as U+FFFD; for the names of files there is git_names."""
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          text=True, errors="replace", check=check, env=env)


def git_names(command, *args, cwd=None, env=None):
    """(names, "") of the files a git command lists, or (None, git's reason)
    when it fails. The command gets -z: without it git writes a name with a
    quote, a control character or a letter outside ASCII in a quoted form,
    which is the name of no file. A name that is not UTF-8 keeps its bytes as
    surrogates, as Python has a file's name."""
    result = subprocess.run(["git", command, "-z", *args], cwd=cwd,
                            capture_output=True, env=env)
    if result.returncode != 0:
        return None, result.stderr.decode("utf-8", "replace").strip()
    names = result.stdout.decode("utf-8", "surrogateescape").split("\0")
    return [name for name in names if name], ""


def git_out(root, *args):
    result = git(*args, cwd=root)
    return result.stdout.strip() if result.returncode == 0 else ""


def repo_root():
    result = git("rev-parse", "--show-toplevel")
    if result.returncode != 0:
        raise UsageError("not inside a git repository: "
                         + result.stderr.strip())
    return result.stdout.strip()


def git_config_env(env, entries):
    """`env` with the (key, value) `entries` added to the git config it
    holds (GIT_CONFIG_COUNT)."""
    env = dict(env)
    try:
        n = int(env.get("GIT_CONFIG_COUNT", "0"))
    except ValueError:
        n = 0
    for i, (key, value) in enumerate(entries, n):
        env[f"GIT_CONFIG_KEY_{i}"] = key
        env[f"GIT_CONFIG_VALUE_{i}"] = value
    env["GIT_CONFIG_COUNT"] = str(n + len(entries))
    return env


# A remote URL: scheme://[user@]host[:port]/path, or scp-like
# [user@]host:path (git's own two forms of a hosted URL).
_URL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://(?:[^@/]*@)?([^/:]+)"
                     r"(?::\d*)?/(.*)$")
_SCP_RE = re.compile(r"^(?:[^@/:]+@)?([^/:]+):(?!/)(.*)$")


def remote_location(url):
    """(host, path) of a hosted repository's URL, the host lower-cased and
    the path without `.git` and surrounding slashes; None when the URL names
    no host (a local path or file:// URL)."""
    if url.startswith("file:"):
        return None
    m = _URL_RE.match(url) or _SCP_RE.match(url)
    if not m:
        return None
    path = m.group(2).strip("/")
    if path.endswith(".git"):
        path = path[:-len(".git")]
    return m.group(1).lower(), path.strip("/")


def shown_url(url):
    """The URL as messages show it: without the credentials a scheme URL
    may carry (`https://user:secret@host/...`)."""
    return re.sub(r"^([A-Za-z][A-Za-z0-9+.-]*://)[^@/]*@", r"\1", url)


def origin_head(root=None):
    """The default branch of origin as the checkout knows it (its
    refs/remotes/origin/HEAD), "" when it does not. The ref is read whole: its
    short form is another when a branch or a tag is named origin/<branch>."""
    prefix = "refs/remotes/origin/"
    ref = git_out(root, "symbolic-ref", "--quiet", f"{prefix}HEAD")
    return ref[len(prefix):] if ref.startswith(prefix) else ""


def listed_head(listing):
    """The default branch in what `git ls-remote --symref <address> HEAD`
    printed, "" when it names none."""
    for line in listing.splitlines():
        target, _, name = line.partition("\t")
        if name == "HEAD" and target.startswith("ref: refs/heads/"):
            return target[len("ref: refs/heads/"):]
    return ""


def format_tag(version, subdir=None):
    """The tag of a version: vX.Y.Z at the root, <subdir>/vX.Y.Z for a
    subdirectory."""
    return f"{subdir}/v{version}" if subdir else f"v{version}"


# ── Adapters ────────────────────────────────────────────────────────────────
#
# What is particular to where a repository lives (a host) or to what runs its
# jobs (a runner) is in one file each, by its name. A tool names none: it says
# which functions it needs and asks for the file that serves an address. There
# is no default: an address whose host has no file is an error that names it.

class Adapters:
    """The adapter files of one kind ("host", "runner") for one tool.

    An adapter's name is its file's without `.py`; a host's is the host in a
    repository's address. The file gives ADAPTER, a mapping from names to
    functions. `needs` names the ones this tool calls: a file that lacks one is
    refused, by its name; what else it has is another tool's (`exact`: is
    refused too, for a file only this tool has). The files are in `directory`,
    by default the one for their kind beside this file, in an install and in
    the source alike.

    A file uses the standard library and what it is given: `hide`, this tool's
    function from a text to it without a token, for a text the file cuts short
    (a part of a token would not be found afterwards), and what `load` adds.
    """

    def __init__(self, kind, needs, hide, directory=None, exact=False):
        self.kind = kind
        self.needs = tuple(needs)
        self.hide = hide
        self.directory = directory or os.path.join(
            os.path.dirname(os.path.realpath(__file__)), f"{kind}s")
        self.exact = exact
        self.modules = {}       # (name, host) -> the file, loaded

    def path(self, name):
        return os.path.join(self.directory, f"{name}.py")

    def names(self):
        """The adapters that are there, sorted."""
        try:
            entries = os.listdir(self.directory)
        except OSError:
            return []
        return sorted(e[:-3] for e in entries if e.endswith(".py"))

    def load(self, name, host=None, **given):
        """The functions of the adapter `name`, whose file is run once for
        each `host`, from its text, so no bytecode is written. It finds the
        host's name in the addresses it is asked about as `host` (by default
        its own name), and `given` under their names. UsageError for a file
        that is not there, cannot be run or lacks a function."""
        host = host or name
        if (name, host) in self.modules:
            return self.modules[name, host].ADAPTER
        what, path = f"{self.kind} adapter", self.path(name)
        installed = self.names()
        if name not in installed:
            raise UsageError(f"no {what} {name!r} is installed in "
                             f"{self.directory} (installed: "
                             f"{', '.join(installed) or 'none'})")
        module = types.ModuleType(name)
        module.__dict__.update(given, __file__=path, hide=self.hide, host=host)
        try:
            with open(path, encoding="utf-8") as f:
                exec(compile(f.read(), path, "exec"), module.__dict__)
        except Exception as e:  # whatever is wrong with the file, in one line
            why = " ".join(str(e).split())
            raise UsageError(f"the {what} {path} cannot be loaded: "
                             f"{type(e).__name__}: {why}") from None
        found = getattr(module, "ADAPTER", None)
        if not isinstance(found, dict):
            raise UsageError(f"the {what} {path} has no mapping ADAPTER")
        wrong = [f"lacks {f}" for f in self.needs if f not in found]
        wrong += [f"has {f}, which the interface does not name" for f in found
                  if self.exact and f not in self.needs]
        wrong += [f"has {f}, which is not a function" for f in self.needs
                  if f in found and not callable(found[f])]
        if wrong:
            raise UsageError(f"the {what} {path} {'; '.join(wrong)}")
        self.modules[name, host] = module
        return found

    def usable(self):
        """Every adapter that is loaded or can be, for what is asked of all of
        them: how a token may look. One that cannot be loaded has sent none."""
        found = []
        for name in sorted({name for name, _ in self.modules}.union(
                self.names())):
            try:
                found.append(self.load(name))
            except UsageError:
                pass
        return found

    def every(self):
        """Every adapter that is there, each fit for this tool. UsageError for
        one that is not, and when there is none."""
        if not self.names():
            raise UsageError(f"no {self.kind} adapter is installed in "
                             f"{self.directory}")
        return [self.load(name) for name in self.names()]

    def find(self, host, stated=None):
        """The adapter of a host by its name in an address, or None. `stated`
        is the one the repository's config names for it (`stated_host`): the
        host is an instance of that one's platform."""
        name = stated or host
        return self.load(name, host) if name in self.names() else None

    def missing(self, host, stated=None):
        """What a refusal says of a host without an adapter: the file that
        would be it, and the ones that are there."""
        names = self.names()
        return (f"no {self.kind} adapter for {host}: "
                f"{self.path(stated or host)} does not exist ("
                + (f"installed: {', '.join(names)}" if names else
                   f"no {self.kind} adapter is installed") + ")")

    def no_such(self, stated):
        """What is wrong with a config's `host` that names no adapter."""
        return ("host must be the name of a host adapter that is installed "
                f"({', '.join(self.names()) or 'none is'}), not "
                f"{json.dumps(stated)}")

    def serving(self, address, stated=None):
        """The adapter of the host in a repository's address. None for an
        address that names no host (a path, no address at all) and has none
        `stated`: what needs no host works there. UsageError for a host
        without an adapter."""
        location = remote_location(address)
        host = location[0] if location else stated
        if host is None:
            return None
        adapter = self.find(host, stated)
        if adapter is None:
            raise UsageError(self.missing(host, stated))
        return adapter


def stated_host(root, config_path, address):
    """The adapter a repository's config names for its own host (the field
    `host` of `config_path`), when `address` is on that host, origin's; else
    None. This one word is read of the config, whatever else is wrong with
    it: the config's own check says that."""
    try:
        with open(os.path.join(root or "", config_path),
                  encoding="utf-8") as f:
            config = json.load(f)
    except (OSError, ValueError):
        return None
    stated = config.get("host") if isinstance(config, dict) else None
    if not (isinstance(stated, str) and stated):
        return None
    origin = remote_location(git_out(root or None, "config", "--get",
                                     "remote.origin.url"))
    asked = remote_location(address)
    return stated if (origin and origin[0]) == (asked and asked[0]) else None


# ── Tokens ──────────────────────────────────────────────────────────────────
#
# A token goes to git in the environment of one command, and never into a text
# that is printed or raised. How a host takes a token (the user name it goes
# with) is the host's: what is here is given `user:password`.

def basic(credentials):
    """`user:password` as the value of HTTP's basic authorization."""
    return base64.b64encode(
        credentials.encode(errors="surrogateescape")).decode()


def token_git_env(key, credentials):
    """The environment that offers `credentials` (user:password), and nothing
    else, for one git command: `key`, the http.<url>.extraHeader of the
    address they are for, through GIT_CONFIG_COUNT; never argv, a URL or a
    config file. An empty value first drops every inherited header (a runner's
    checkout may leave one, which reads only the repository the job runs in).
    What the caller's GIT_CONFIG_COUNT holds stays, before these;
    GIT_CONFIG_PARAMETERS is read after them, so it is dropped. Credential
    helpers and askpass are off, so a refused token never makes git forget a
    credential a helper holds."""
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="",
               LC_ALL="C")
    env.pop("GIT_CONFIG_PARAMETERS", None)
    return git_config_env(env, [
        ("credential.helper", ""), (key, ""),
        (key, f"Authorization: Basic {basic(credentials)}")])


HIDDEN = "***"
# A shorter form is not hidden: one or two characters are in nearly every
# line, so stars in their place would destroy the text and protect nothing.
SHORTEST_HIDDEN = 3
# The credentials an address carries: a user with a password, and over http a
# user alone, which may be a token. Over ssh a user alone is a login name. A
# quote, `<`, `?` or `#` ends an address's host, so an @ after one is not its.
_ADDRESS_CREDENTIALS_RE = re.compile(
    r"""(https?://)[^@/\s"`<>?#]*@|(://)[^@/\s"`<>?#:]*:[^@/\s"`<>?#]*@""",
    re.I)


def token_forms(tokens, credentials=()):
    """The strings `redact` is to hide for the values `tokens` (an empty one
    has none): each value, each line of it, without the white space around it,
    and its basic authorization with each of `credentials`, a host's function
    from a token to the user:password it is sent as. (A bearer header holds
    the value itself.)"""
    forms = set()
    for token in filter(None, tokens):
        forms.update((token, *map(str.strip, token.splitlines())))
        forms.update(basic(form(value)) for form in credentials
                     for value in (token, token.strip()))
    return forms


def _form_pattern(form):
    """A form as it is, or with any of its characters percent-encoded, as in
    an address."""
    return "".join(
        f"(?:{re.escape(char)}|" + "".join(
            f"%(?i:{byte:02x})"
            for byte in char.encode(errors="surrogateescape")) + ")"
        for char in form)


def redact(text, forms, addresses=True):
    """`text` with every one of `forms` (token_forms) replaced by ***, also
    where it is percent-encoded, and without the credentials of the addresses
    in it (`addresses` false: they stay, for a text another program reads
    addresses from). Forms that overlap are hidden as one, so that no part of
    either is left. This is the one place that takes a token out of a text."""
    text = text or ""
    found = []
    for form in forms:
        if len(form) < SHORTEST_HIDDEN:
            continue
        pattern = _form_pattern(form) if "%" in text else re.escape(form)
        # in a lookahead, so that a match may overlap the one before
        found += [match.span(1)
                  for match in re.finditer(f"(?=({pattern}))", text)]
    shown, at = [], 0
    for start, end in sorted(found):
        if start >= at:
            shown += [text[at:start], HIDDEN]
        at = max(at, end)
    text = "".join(shown) + text[at:]
    if addresses:
        text = _ADDRESS_CREDENTIALS_RE.sub(
            lambda match: match[1] or match[2], text)
    return text


class HiddenOutput:
    """`stream`, with every text written to it through `hide` first.
    `unhidden` is the stream itself, for a text another program reads and
    that is hidden in another way."""

    def __init__(self, stream, hide):
        self.unhidden = stream
        self._hide = hide

    def write(self, text):
        self.unhidden.write(self._hide(text))
        return len(text)

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def __getattr__(self, name):
        return getattr(self.unhidden, name)


def hide_output(hide):
    """From here on this process prints nothing without `hide`, a program's
    function from a text to it without a token: also what Python prints
    itself, which no caller can hide (argparse's line for an argument it does
    not take, a traceback). A program does this first when it is run. What
    the output's encoding does not have, such as the bytes of a file's name
    that is not UTF-8, is printed escaped, as Python does on stderr."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    sys.stdout = HiddenOutput(sys.stdout, hide)
    sys.stderr = HiddenOutput(sys.stderr, hide)


# ── --help ──────────────────────────────────────────────────────────────────
#
# Every command's --help ends in man-style FILES and EXIT STATUS sections,
# printed as written.

MAN_SECTIONS = ("FILES\n", "EXIT STATUS\n")
HELP_WIDTH = 78     # what argparse takes on a terminal of 80 columns


class HelpFormatter(argparse.HelpFormatter):
    """argparse's formatter; an epilog of FILES and EXIT STATUS sections is
    printed as written, so its layout does not depend on the terminal."""

    def _fill_text(self, text, width, indent):
        if text.startswith(MAN_SECTIONS):
            return "".join(indent + line
                           for line in text.splitlines(keepends=True))
        return super()._fill_text(text, width, indent)


def man_sections(files, exits):
    """FILES (path, what it is and how it is used) and EXIT STATUS (code,
    meaning) as the end of a --help, wrapped at a fixed width."""
    lines = ["FILES"]
    for path, text in files:
        lines.append(f"  {path}")
        lines += textwrap.wrap(text, 76, initial_indent=" " * 6,
                               subsequent_indent=" " * 6,
                               break_on_hyphens=False)
    lines += ["", "EXIT STATUS"]
    for code, text in exits:
        lines += textwrap.wrap(text, 76, initial_indent=f"  {code}  ",
                               subsequent_indent=" " * 5,
                               break_on_hyphens=False)
    return "\n".join(lines) + "\n"


def help_epilog(command, files, exits):
    """The FILES and EXIT STATUS sections of a command's --help: its entries
    in the tool's two tables."""
    return man_sections(files[command], exits[command])


def command_helps(parser):
    """[(command, its --help)] of a parser and its subcommands, in the order
    they are declared, laid out for one width and without colours whatever the
    terminal is."""
    parser.formatter_class = functools.partial(HelpFormatter,
                                               width=HELP_WIDTH)
    parser.color = False
    found = [(parser.prog, parser.format_help())]
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for child in action.choices.values():
                found += command_helps(child)
    return found
