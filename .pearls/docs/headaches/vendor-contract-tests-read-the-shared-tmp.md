# The vendor contract end-to-end tests read the shared /tmp

> Captured: 2026-12-11

## What was happening

Proof step 1 of gcd-f993.8 (epic gcd-f993): `.vendored/pkg/git-cicd/git-cicd check --target plan/git-dev-f30c --force --job test --job check-vendored` on a clone of the branch, while proof step 2 ran `bash ci/test.sh` in another scratch copy at the same time. git-vendored's suite failed `tests/test_check_vendor_contract.py::TestValidateEndToEnd::test_compliant_repo_passes_all_eight` and `::test_no_install_sh_at_tag` with `assert False` / `where False = _no_tmp_left(set())`. Both had passed in the same suite when it ran alone.

## Headache

git-vendored/tests/test_check_vendor_contract.py TestValidateEndToEnd asserts no gv-vendor-*/gv-check-vendor-contract-* entry was added to the system temp dir (_no_tmp_left, ~line 403), so two suites running at once on one machine (gcd-f993.8: the branch and a scratch copy with the built packages installed, both ci/test.sh) fail each other's test_compliant_repo_passes_all_eight and test_no_install_sh_at_tag. The test should point TMPDIR at a directory of its own (rule 13: build the world it describes) instead of reading the shared /tmp.
