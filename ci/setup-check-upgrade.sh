#!/bin/bash
# ci/setup-check-upgrade.sh - the setup of the job `check-upgrade`: git-cicd's
# (ci/setup.sh git-cicd), whose virtualenv holds what the tests of every suite
# that ci/check-installed-tools.sh runs need. ci/check-upgrade needs none.
exec bash ci/setup.sh git-cicd
