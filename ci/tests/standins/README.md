# Stand-ins for the four packages

Small local versions of git-vendored, git-semver, git-cicd and git-docs that behave as
the real packages document (their manifests, the handover,
overrides and labels read by git-vendored itself, generate/verify/decide,
version and check-bump, `git-cicd workspace check` over the installed
`git-host.requires.json` files), so the tests can run the whole upgrade
check without the network. `tests/standin.py` builds one git repository
standing in for the packages' source, each package in its own directory
with one commit and one tag per version (`<package>/vX.Y.Z`), writing each
version's knobs into `<package>/standin.json` (read by the scripts from
beside themselves, or from the checkout an installer runs from). A package holds, in the
place of an `install.json`, the script `stand-in.sh`, which the stand-in
git-vendored runs. A knob
makes a version break an upgrade in one of the ways seen before.
