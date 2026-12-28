# gcd-be16: the host fact `repository.license`

The record of gcd-be16. Version: git-cicd 0.26.0.

## The value in each case

| The host's answer (`license` of the repository) | The fact | `"is": "MIT"` |
|---|---|---|
| an object with `"spdx_id": "MIT"`, `"Apache-2.0"`, ... | that identifier, as the host spells it | met for `MIT`, else not met |
| `null`: no license file, or none the host reports | `none` | not met |
| `"spdx_id": "NOASSERTION"` (its key is `other`), or `null` | `other` | not met |
| refused, unreachable, not JSON, without `license` or `spdx_id`, or an identifier that is no name | unknown, with the reason | unknown |

- **`none` and `other`** are plain lower-case words like `public` and `private`, and neither is an SPDX identifier.
  `NOASSERTION` is not handed on: it reads like an identifier, and it is one platform's way of saying it. A statement may
  name them: `"is": "none"` says that a repository has no license.
- **An absent key is not `null`.** `null` is the host saying there is none. Without the key it said nothing, so the
  fact is unknown and never `none`.
- **An `spdx_id` of `null`** is a license the host found and gives no identifier for, so `other`.
- **The identifier is compared exactly.** Any non-empty string is valid in a statement; the tool keeps no list of
  licenses, which would age. Two statements that name different licenses conflict.

The fact stands beside `repository.visibility` in the table, the schemas and the page. No requirements file names it.

## The lines of `workspace check`

A real run on 2026-12-26 with this change's `git-cicd`, on `https://github.com/mangimangi/git-cicd`, whose `license`
was `{"key": "mit", "name": "MIT License", "spdx_id": "MIT", ...}`. Exit 0 with `"is": "MIT"`:

```text
  met       repository.license: "MIT"
```

Exit 1 with `"is": "Apache-2.0"`:

```text
  differs   repository.license
      expected: "Apache-2.0"
      found:    "MIT"
      source:   git-cicd.workspace.json
      why:      the public repositories are MIT
```

The other cases **were not read from a real repository**: the session could reach this one only. The answers are
stand-ins in the shape GitHub documents, given to the real reader and report, with `"is": "MIT"`.

No license (`"license": null`), exit 1:

```text
  differs   repository.license
      expected: "MIT"
      found:    "none"
      source:   git-cicd.workspace.json
      why:      the public repositories are MIT
```

One the host cannot name (`"spdx_id": "NOASSERTION"`), exit 1:

```text
  differs   repository.license
      expected: "MIT"
      found:    "other"
      source:   git-cicd.workspace.json
      why:      the public repositories are MIT
```

An answer without the key, exit 3, and a refusal (HTTP 403), exit 3:

```text
  unknown   repository.license: the repository's license is not in the host's answer
      source:   git-cicd.workspace.json
  unknown   repository.license: the token may not read the repository (HTTP 403): it needs Metadata: read
      source:   git-cicd.workspace.json
```

## The generated facts page

The row of `git-cicd-facts-github-com.md`, as `git-cicd pages` writes it:

```text
| `repository.license` | the license's SPDX identifier; none without a license, other for one the host cannot name | The repository: the license GitHub detected in its default branch. None is `none`; one GitHub cannot name (`NOASSERTION`) is `other`. | Metadata: read |
```

## Tests and documents

- The drift tests take the facts from the tool's table: the names in both schemas, now also each fact's own definition
  (`test_schemas_define_every_fact`), and the rows of the facts page. The reader for each case is in
  `test_workspace_adapter_github.py`, the report's lines in `TestLicense` of `test_workspace_check.py`.
- No page under `docs/` counts or lists the facts, so none changed. "Fifteen" was in the tests of git-vendored's and
  git-semver's requirements files, which hold the vocabulary; those now have sixteen. Tests raise no version.
