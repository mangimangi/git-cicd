"""What several of this repository's tools do alike: their one source.

An install copies this file into each package that uses it (`files` in the
package's install.json), and a tool reads the copy it was released with, never
another package's; run from this repository's source, it reads this file. So a
change here is a change of every package, and raises the version of each.

A helper belongs here when two programs need the same of it. What names a host
or a platform, or exists to talk to one, does not: that is in the adapters and
beside them. It uses the Python standard library and git only, and nothing of
the tool that loads it.
"""

import argparse
import base64
import functools
import os
import re
import subprocess
import sys
import textwrap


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


# ── git ─────────────────────────────────────────────────────────────────────

def git(*args, cwd=None, check=False, env=None):
    """Run git with a list argv (never through a shell). `env`, when given,
    is its whole environment."""
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          text=True, check=check, env=env)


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


def format_tag(version, subdir=None):
    """The tag of a version: vX.Y.Z at the root, <subdir>/vX.Y.Z for a
    subdirectory."""
    return f"{subdir}/v{version}" if subdir else f"v{version}"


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
    not take, a traceback). A program does this first when it is run."""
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
