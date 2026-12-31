# gcd-1a84: a vendor that has moved says so

## 1. What an installer that does not know `moved_to` does

| Installed git-vendored | A vendor whose `install.json` has `moved_to` |
|---|---|
| 0.16.0 to 0.24.0 | **refused**: "install.json: unknown field moved_to", exit 1; the installed version and the registry stay |
| 0.12.2 to 0.15.0 | **ignored**: these install with the vendor's `install.sh` and do not read `install.json`. The new version is installed and the registry keeps the old address. A vendor without `install.sh` they refuse with or without the field |

**So a consumer needs git-vendored 0.25.0 installed before a package carries the field.** The changelog entry says it.

- An update of `all`, which the job `update-vendored` does, needs no step of its own: 0.12.2 and 0.24.0 both hand over to
  0.25.0 first, and that installs the vendor and records the new address.
- An update of the one vendor by its name is done by the installed version, as in the table.
- git-vendored's own `install.json` is read by the version handed over to, so it may carry the field itself.

**How it was shown.** Real runs on 2026-12-31 in scratch repositories, with `file://` addresses and no host:

- `git archive git-vendored/v<X>` of 0.12.2, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.17.0, 0.17.1, 0.18.1, 0.19.0, 0.20.1,
  0.21.2, 0.22.1, 0.23.0 and 0.24.0, each installing 1.0.0 (without the field) and then 1.1.0 (with it) of two vendors:
  one with `install.json` alone, one with `install.sh` too. The table is their output.
- 0.12.2 and 0.24.0 installed, and this source tagged `git-vendored/v0.25.0` in a scratch clone. `.vendored/install all`
  printed "handing the update over to git-vendored git-vendored/v0.25.0" and "both has moved from ... to ...", exit 0,
  with the new address in the registry. In a copy, `.vendored/install both` did what the table says.

## 2. What was reused

- **"Never merges itself"**: the reason `why_not` in `_pr_metadata`, which gcd-7b3b built. It is now a list, since a move
  and another reason can come together. That line of the description, "Auto-merge: not requested: tool has moved from A
  to B.", is also where the proposal names the move. The other reasons are not in the title, so the move is not.
- **Is the version there**: `resolve_override_ref`, which already finds a tag, branch or commit at an address. It also
  serves a version installed through `VENDORED_OVERRIDES`. The token is `get_auth_token`'s for the new address, so none
  of the old host is sent to another.
- **Is it an address**: `validate_target` and `_is_repo_spec`, which check what is typed for an install. It is asked in
  `read_install_json`, which the install and `check-vendor-contract` share.

## 3. What is new, and what breaks without it

- `moved_to_problem`: without it `moved_to` could be a bare name or name a package, and the registry would hold it.
- `address_from_now_on`: without it the registry keeps the old address, or takes one with nothing behind it.
- `moved` in a vendor's result: without it the proposal cannot know the old address, which the registry no longer has.
  Like the other keys it is in the `results` that a run of `all` prints.

No option, setting or environment variable is new. `git-vendored/templates/install`: 3559 lines before, 3604 after.

## 4. Choices

- "Differs from the registry's `repo`" compares the text, as the issue says it. `owner/tool` and
  `https://github.com/owner/tool` count as a move.
- The tag has to exist at the new address. That it names the same commit is not asked, since the issue asks only that the
  version is found. When it differs, a later run at that version warns that the tag points elsewhere, as today.

## 5. Not covered, for the owner

- **Auto-merge that an earlier run requested stays requested.** Several vendors' updates share the branch
  `chore/install-vendors`. When its open pull request already has auto-merge and a later run adds a move to it, git-vendored
  does not request it again but cannot take the request back, so **that pull request can still merge by itself**. gcd-7b3b
  found the same limit. It needs a new function in the host's adapter, which is the owner's decision (rule 11). A pull
  request for one vendor has the version in its branch, so this does not happen there.
- **An update started again on the install branch** writes the description anew from that branch, whose registry has the
  new address already. The move is then no longer named there. Auto-merge is not requested, as for every such run, and the
  registry's change is in the diff.
- No package of this repository carries `moved_to`.

## 6. The tests

`test_install_json.py` ("A vendor that has moved"), `test_automerge.py` (`TestAVendorThatMoved`) and
`test_check_vendor_contract.py`. Versions: git-vendored 0.25.0.
