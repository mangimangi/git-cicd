# With runner_jobs per-job the decide runner job could hold a narrower token

> Captured: 2026-12-23

## Context

Came up while implementing gcd-2203.5 (git-cicd 0.14.0, the setting `runner_jobs`). The templates `git-cicd/templates/workflows/merge.yml`, `cron.yml` and `manual.yml` give the `decide` runner job `contents: write` and `pull-requests: write` because in `single` it runs the jobs that hold nothing. In `per-job` it runs no script of the config, and the permissions were left as they are.

## Idea

With runner_jobs per-job the decide runner job could hold a narrower token: `contents: read`, `pull-requests: read`, `statuses: write`, and `actions: read` on merge and manual for the queue. The report job already checks out, reads pull requests and posts the status with the first three. Reading the starter's role on manual has to be checked too. It needs a named real run to prove it (rule 14).
