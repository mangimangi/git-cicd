# The config

`.vendored/configs/git-cicd.json` belongs to the repository: the installer creates it once and never overwrites it.

```json
{
  "jobs": {
    "test": {
      "on": ["open"],
      "branches": ["**"],
      "paths": ["src/**", "tests/**"],
      "setup": "ci/setup.sh",
      "steps": ["ci/test.sh"]
    }
  },
  "needs_nothing": ["*.md", "docs/**"]
}
```

`git-cicd validate` prints every error on a line of its own, naming the job and the reason, and exits 2. Every other
command refuses an invalid config the same way.

<a id="regenerate"></a>**After changing the config, run `.vendored/pkg/git-cicd/git-cicd generate` and commit what it
writes and removes under `.github/workflows/`, in the same pull request.** Not every change alters a workflow
([what does](workflows.md#what-varies-with-the-config)), but running it is always right: the verdict fails while the
workflows do not match the config, and CI cannot write them itself.

## Top level

| Field | Type | Default | Meaning |
|---|---|---|---|
| `jobs` | object | required | job name → job. A name is letters, digits, `-` and `_` |
| `include` | array | none | jobs taken from files in the repository ([Taking jobs from a file](include.md)) |
| `needs_nothing` | patterns | `[]` | files that need no job: documents, tracker records |
| `runner_jobs` | `single` or `per-job` | `single` | how jobs are spread over machines ([Runner jobs](workflows.md#runner-jobs)) |
| `max_parallel` | positive integer | `3` | on `cron` only: how many branches of one runner job run at once |
| `repository` | letters, digits, `.`, `-`, `_` | the last path segment of `origin`'s URL, else the directory's name | the repository's name, as rows show it ([Rows](report.md#rows)) |
| `manual_role` | `admin` or `write` | `admin` | who may start a manual run ([Who may start one](start.md#who-may-start-one)) |
| `runner` | a label, or an array of labels | `ubuntu-latest` | the machine of every runner job ([The runner](workflows.md#the-runner)) |
| `docs` | object | none | what `docs build` renders ([The documentation site](site.md)) |
| `_vendor` | anything | | git-vendored's key; ignored |

Any other key is refused, `_comment` keys too.

## A job

| Field | Type | Default | Meaning |
|---|---|---|---|
| `name` | one line of text | the job's name in title case | the display name, shown in rows and the report |
| `on` | array of `open`, `merge`, `cron` | `[]` | the triggers ([When a job runs](when-a-job-runs.md)); none means by hand only |
| `branches` | patterns | **required** | the target branches the job runs for. With `cron`, literal names only |
| `paths` | patterns | none | the files that affect the job; without it, any change does |
| `setup` | a repository path | none | the setup script, run before the steps |
| `steps` | array | **required** | each a file (`"ci/test.sh"`), or a file and fixed arguments (`["ci/test.sh", "--fast"]`) |
| `cron` | five-field cron expression | | the schedule; required with `cron` in `on`, refused without |
| `manual` | boolean | `true` | the job can be started by hand and has a workflow for it |
| `blocking` | boolean | `true` | `false`: a failure is reported and does not fail the verdict |
| `inputs` | object | `{}` | what a manual run takes ([Inputs](inputs.md)) |
| `secrets` | array | `[]` | the secrets the scripts receive ([Secrets and permissions](secrets-and-permissions.md)) |
| `secrets_optional_locally` | array | `[]` | declared secrets a local check can do without ([Checking locally](check-locally.md#a-secret-that-is-not-set)) |
| `permissions` | object | `{}` | more permissions for the workflow's own token ([Permissions](secrets-and-permissions.md#permissions)) |

- **Steps** run in order on one machine and stop at the first failure. Jobs have no order between them: if order
  matters, it is steps in one job.
- **A setup or step file** is a relative path, without `..`, to an executable file of the repository. It is run
  directly, never through a shell, so a string with a space in it is refused: use the array form.
- **A display name** is shown as written. Without one, `unit-tests` shows as `Unit Tests`. A newline or another
  control character is refused.

## Patterns

`branches`, `paths` and `needs_nothing` use one matcher:

| Pattern | Matches |
|---|---|
| `*` | any characters but `/`: `*.md` is Markdown at the root only |
| `?` | one character but `/` |
| `**` | any characters: `dir/**` is everything under `dir` |
| `**/` | any directories, or none: `**/*.md` matches `README.md` too |

Everything else is literal.
