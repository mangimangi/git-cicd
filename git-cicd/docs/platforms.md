# Where GitHub is assumed

git-cicd decides, runs and reports the same way anywhere. Two things around it differ from place to place, and each is
behind one adapter, a file beside the tool:

- the **runner** runs the jobs. Today: GitHub Actions, `runners/github-actions.py`, with its workflow templates in
  `runners/github-actions/`;
- the **host** is where the repository lives. Today: GitHub, `hosts/github.com.py`.

Everything else is the core, the file `git-cicd`. It names neither and calls an adapter only through the functions of its
interface; a test fails when GitHub is named anywhere in it.

## What each adapter owns

| Runner adapter | Host adapter |
|---|---|
| the generated files: where they are, their language, their templates | the API: starting a run, reading settings |
| the limits its syntax puts on a config | the commit status: its states, and 140 characters of text |
| which jobs share a machine | what a run asks: open pull requests of a commit, a person's role; the user name a token goes with in git over https |
| a step's outputs, the run's summary page, log groups, which run this is and which runs are before it | the form of a repository's address |
| the name of its own token, kept out of reports | how each fact of a host is read, and the permission a token needs for it: the docstrings of its readers and one table, which `git-cicd docs` prints |

## How one is found

The tool looks in `runners/` and `hosts/` beside itself, in an install (`.vendored/pkg/git-cicd/`) and in a source
checkout (`git-cicd/`) alike. An adapter's name is its file's name without `.py`.

- **The runner** is the one that is installed. Nothing in a repository chooses between two, so a second one is refused.
- **The host** is the one named in the repository's address: `https://github.com/o/r` needs `hosts/github.com.py`.
  `start`, `workspace check` and the commands `post-status`, `wait-turn` and `read-role` refuse an address no adapter
  knows, and name the file that would be its adapter. A status's text and git's credentials take the form of the first host installed, by name, there.

The interface is written once, in the table `INTERFACE` of the file `git-cicd`: for each kind, every function with what it
is given and returns. A file that lacks one, or has one the table does not name, is refused when it is loaded: one line
that names it, and exit code 2. A runner that is missing, or not the only one, ends every command so. A host without an
adapter is no error of the tool: `start` and the three commands end with 1, and `workspace check` reports the facts as
unknown (3). Only `report --verdict-out` takes any host's, and ends with 2 when none is installed.

## Adding a runner or a host

1. Write the file: `runners/<name>.py`, or `hosts/<host>.py` with the host's name as it is in an address. It defines
   `ADAPTER`, a mapping from the names in `INTERFACE` to functions. It uses the standard library and what its functions are
   given, and imports nothing of git-cicd. One function is there without an import: `hide(text)` returns a text without
   any token. What an adapter returns, git-cicd hides itself, so a file needs it only for a text it cuts short, before the
   cut: a part of a token would not be found.
2. Put it beside the tool: a host next to the others, a runner in place of the one there.

`git-cicd` itself is not edited. [`tests/stand_ins/`](../tests/stand_ins) holds a small one of each, and
`tests/test_adapters.py` does these two steps in a scratch install and carries a run through them. An
install copies every adapter the package has.

A runner's generated files run the tool's commands: `decide`, `run-jobs`, `run-job`, `verify` and `report`, and three
that ask the host with the run's own token: `post-status` (the verdict's status), `wait-turn` (the queue) and `read-role`
(who started a manual run). They also pass a manual run's form (`CICD_MANUAL_FORM`) and who started it (`CICD_ACTOR`,
`CICD_ACTOR_ROLE`).

## Config words that are the runner's

| Field | What GitHub Actions decides about it |
|---|---|
| [`permissions`](secrets-and-permissions.md) | the scopes, the levels, and each trigger's default |
| [`runner`](workflows.md#the-runner) | the machine labels, and their default |
| [`manual_role`](start.md#who-may-start-one) | the roles |
| [`runner_jobs`](workflows.md#runner-jobs) | how jobs are spread over runner jobs |
| [`branches`](workflows.md#branch-filters) | the patterns its branch filter cannot take |
| [`inputs`](inputs.md) | how many its form takes, and what it cannot show |

## What the generated workflows depend on

A runner's machine needs Python 3.11 or later and git. The rest is in the workflow templates:

| Dependency | Used for |
|---|---|
| `actions/checkout` | the checkout |
| `actions/upload-artifact`, `actions/download-artifact` | carrying results to the runner job that reports |
| GitHub's contexts, `GITHUB_TOKEN`, `RUNNER_TEMP` | the facts of the event, the token, temporary files |

## Outside the tool

The other three packages keep their small host section in their program, because each must install alone: git-vendored in `.vendored/install`, git-semver in `git-semver`, git-docs in
`git-docs`.

- git-vendored, which git-cicd is installed by and so cannot be called from it, has a host adapter of its own:
  a marked section of `.vendored/install`, registered in a table `HOSTS`, with its functions listed above
  it. It holds what `owner/repo` stands for, the form of a token, the change request and its auto-merge, the author of
  the commits, the variables of a run (`GITHUB_ACTIONS`, `GITHUB_HEAD_REF`, `GITHUB_BASE_REF`, `GITHUB_OUTPUT`), and the
  form an error takes in its log. `.vendored/check` and `.vendored/remove`
  use the same section, and a test fails when GitHub is named outside it.
- git-semver has one too, in the same form, in the file `git-semver`: the form of a token and the git config key it goes
  under, the name its commits and tags are made in, the release page of a tag (made with `GH_TOKEN` or
  `GITHUB_TOKEN`), and the form an error takes in a run's log, which `GITHUB_ACTIONS` tells it. What a run is for it reads from git-cicd's `CICD_*` variables. A host without release pages leaves those two
  functions out, and gets tags only.
- `gh`, GitHub's command line, is still needed for two things in the four packages:
  - git-vendored's `.vendored/install --pr` and `.vendored/remove --pr` open and update their pull request with it, in that section only, and
    so do the jobs `update-vendored` and `remove-vendored` that run them;
  - `git-semver release` makes the release page of a tag with it, in that section only. The tag itself needs git alone.
- Installing a package takes git: git-vendored reads it at a tag and copies the files its `install.json` names.
- git-docs has the smallest one, in the same form, in the file `git-docs`: the form of a token, and the empty file GitHub
  wants on a branch it serves as pages ([its page](../../git-docs/docs/publishing.md#what-is-particular-to-a-host)).
