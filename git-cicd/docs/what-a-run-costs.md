# What a run costs

GitHub bills every runner job of a workflow run on its own, each rounded up to
a whole minute (on private repositories; this repository is public and is not
billed, but its runs have the same shape as every adopter's, so they are the
measurement). This document counts the runner jobs of git-cicd's own runs and
the minutes they imply, before and after epic gcd-c316 (a run is one runner
job where it can be).

How it was measured: the host's read API (`gh api
repos/mangimangi/git-cicd/actions/workflows/<file>/runs`, then
`/actions/runs/<id>/jobs?filter=all`) for every run of each generated
workflow, each runner job's `started_at` and `completed_at` and each step's
duration. "Billed" below is the sum over a run's runner jobs of
`max(1, ceil(seconds / 60))`; skipped jobs and jobs that never started are not
counted. The helper scripts stayed in the session's scratchpad.

## Before (git-cicd 0.3.x-0.4.2, read 2026-11-29)

### Runs read

Every run of each workflow that existed on 2026-11-29 (all of them, more than
the 30 asked for where there were more):

- **Open** (`git-cicd-open.yml`): 69 runs, 2026-11-27T20:20Z (46062917555)
  to 2026-11-29T03:55Z (46222478141). Ids: 46222478141 46222216963
  46219659166 46218603220 46215784061 46215442362 46215426807 46212851545
  46207840948 46197386409 46196450522 46196390383 46196344851 46192243122
  46191880080 46191857965 46187153803 46186866236 46186846396 46171485553
  46168192498 46167922727 46167903278 46166979501 46166939625 46164802591
  46161216765 46156922726 46156172752 46156150996 46154868738 46154848057
  46153387777 46153168157 46153148757 46119633161 46119337150 46119319585
  46113958744 46113909615 46113779631 46113766536 46113302420 46113284955
  46112485259 46112338385 46112004821 46110043975 46110028045 46109458545
  46109442481 46105282752 46105268946 46104374971 46104355356 46103293658
  46103276600 46095617934 46091925934 46091557598 46091537618 46067472758
  46063841538 46063819575 46063714009 46063363540 46063103563 46063083400
  46062917555.
- **Merge** (`git-cicd-merge.yml`): 133 runs, 2026-11-28T01:03Z
  (46091122793) to 2026-11-29T03:57Z (46222638907). Ids: 46222638907
  46222396288 46219875006 46218806892 46216100541 46213066442 46208120149
  46197564253 46196619861 46193474439 46188617753 46171704992 46168476059
  46165125262 46164654461 46157278189 46155160699 46155063447 46154866512
  46154844050 46153538472 46153507346 46153383556 46153165617 46153144070
  46152340963 46152335900 46121143832 46119533218 46119334780 46119295711
  46119286403 46119278436 46119232156 46119185731 46119173513 46119161034
  46118968075 46117311761 46117294544 46117286507 46117277186 46117229136
  46117210975 46117173629 46117102271 46117007172 46116818658 46116718499
  46114151123 46113955340 46113858907 46113777557 46113762907 46113535248
  46113455807 46113300187 46113259029 46112604827 46112556671 46112465793
  46110220450 46110042172 46110024936 46109699235 46109642555 46109456416
  46109421565 46109411632 46109404227 46109355035 46109336057 46109327520
  46109318258 46109122960 46107369619 46107352856 46107345812 46107337663
  46107295351 46107275088 46107241181 46107239384 46107229720 46107025458
  46105431393 46105280818 46105265902 46104924220 46104537862 46104373010
  46104352025 46104350557 46103526976 46103468134 46103290942 46103252837
  46103241522 46103233325 46103187171 46103159208 46103150306 46103141717
  46103129170 46102936576 46100836846 46100810281 46100800341 46100791382
  46100731087 46100711906 46100691251 46100659812 46100650198 46100627064
  46100484567 46100475209 46095880132 46095801055 46095586211 46091911411
  46091767745 46091555291 46091510818 46091499903 46091491226 46091446089
  46091417544 46091405994 46091395769 46091385188 46091373817 46091122793.
- **Manual** (`git-cicd-manual.yml`): 17 runs (fewer than 30: that is all
  there were), 2026-11-28T04:13Z (46106498616) to 2026-11-29T03:54Z
  (46222452719). Ids: 46222452719 46222189697 46218946641 46218159833
  46212816669 46207964718 46207808883 46196324983 46196317228 46196316833
  46171432607 46164759239 46160755637 46157501563 46151342575 46111895426
  46106498616.
- **Cron** (`git-cicd-cron.yml`): no runs. The schedule (`0 9 * * 1`) has
  not fired since the workflow was added on 2026-11-28 (a Saturday).

### Open

| | |
|---|---|
| runs counted | 69 (one, 46112338385, failed before any job started: 0 runner jobs) |
| runner jobs per run | 4.2 on average (0 to 6): decide, one per needed job, report |
| billed minutes | 338 (4.9 per run) |
| decide | 68 min (20%) |
| placeholder `(nothing)` | 2 min (1%) |
| report (`Verdict`) | 68 min (20%) |
| the jobs themselves | 200 min (59%) |

By the number of jobs the change needed (current runs; a cancelled run that a
newer push superseded still bills every job that had started):

| needed jobs | runs | billed per run |
|---|---|---|
| 0 (placeholder) | 2 | 3.0 |
| 1 | 8 | 3.0 |
| 2 | 35 | 4.5 |
| 3 | 18 | 6.1 |
| 4 | 5 | 8.2 |

A push that needs nothing bills **3** minutes, not 2: decide, the placeholder
entry `Nothing needed / git-cicd:(nothing)` (about 3 seconds, all steps
skipped, still a whole minute) and the report.

### Merge

| | |
|---|---|
| runs counted | 133 (113 on branches other than `main`, 20 on `main`) |
| runner jobs per run | 2.7 on average (2 to 3): decide, the release or the placeholder, report |
| billed minutes | 396 (3.0 per run) |
| decide | 169 min (43%), of which 36 min are the wait for earlier runs |
| placeholder `(nothing)` | 74 min (19%) |
| report | 133 min (34%) |
| the jobs themselves (`release`) | 20 min (5%) |

### Manual

| | |
|---|---|
| runs counted | 17 (one, 46111895426, is two attempts: 6 runner jobs) |
| runner jobs per run | 3.2 on average (3 to 6): decide, the job, report |
| billed minutes | 55 (3.2 per run) |
| decide | 19 min (35%), of which 1 min is the wait |
| placeholder `(nothing)` | 0 |
| report | 18 min (33%) |
| the jobs themselves (`update-vendored`) | 18 min (33%) |

### Cron

No runs to count. By the template a cron run is decide, one runner job per
needed job and the report: for this repository's one cron job
(`update-vendored`), 3 runner jobs, 3 billed minutes.

### Why Merge minutes match Open minutes

On 2026-11-28 the runs read here bill **375 Merge minutes and 249 Open
minutes**; the owner's usage export says 375 and 243 for that day. The Merge
figure matches to the minute, so these runs are what the export counted.

Of those 375 Merge minutes, **336 come from 113 runs on branches other than
`main`** (`gcd-*/plan`, `gcd-*/impl`, `plan/git-dev-*`), every one of which
needed nothing: decide, the placeholder `Nothing needed /
git-cicd:(nothing)` and the report, 3 runner jobs and 3 billed minutes for
about 10 seconds of work. Only 39 minutes are the 13 runs on `main`. Until
git-cicd 0.3.0 (#30, merged 2026-11-28T14:57Z) the Merge workflow started on a
push to any branch, so every push to a pull request's branch ran Open and
Merge both; the last non-`main` Merge run is 46155160699 at 14:32Z, and since
0.3.0 Merge starts only for the branches a merge job names (`main` here).
Since then Merge bills 3 minutes per merge into `main` and nothing else (7
runs, 21 minutes on 2026-11-29).
Since 0.11.0 the same holds for Open: a pull request into a branch no
`open` job names starts no workflow, so it costs no runner job (a
repository whose open jobs name `**`, like this one, is unchanged).

**The wait for earlier runs bills, but it is not the cause.** Decide's step
"Wait for earlier Merge and Manual runs on this branch" took 3,471 seconds in
total over 59 runs (up to 124 s in one run: 46117311761 waited 103 s, its
decide job lasted 108 s and billed 2 minutes). It pushed decide over a
minute 36 times: 36 of the 396 Merge minutes (9%). The waits come from
bursts of pushes to one branch (for example 9 pushes to `gcd-cf98/impl`
between 06:57Z and 07:02Z, each waiting for the one before) - the same
non-`main` pushes that 0.3.0 stopped. On `main` the wait took 1 to 2 seconds
in every run read. The Manual workflow shares the queue: 96 seconds in total,
1 extra minute.

So the fold (gcd-c316.2) keeps today's means of the one-at-a-time rule for
`merge` and `manual` (the wait step): it is what makes runs on one branch go
one at a time without a run ever being cancelled (a GitHub concurrency group
cancels the pending run when a newer one joins, even with
`cancel-in-progress: false`), and what it bills is small and now rare.

### What the fold is expected to save

The fold (gcd-c316.2): the needed jobs that declare no secret and no
permission run in the runner job that decides and reports, one after
another. In this repository every `open` and `merge` job holds nothing;
`update-vendored` declares secrets and keeps a runner job of its own. The
"after" estimate is `ceil` of the measured step time of the run, without the
wait and without the per-job setup that the shared job does once.

| kind of run | runner jobs before | billed before | runner jobs after | billed after (estimate) |
|---|---|---|---|---|
| open, needing nothing | 3 | 3 | 1 | 1 |
| open, needing 1 job | 3 | 3.0 | 1 | 1.0 |
| open, needing 2 jobs | 4 | 4.5 | 1 | 1.5 |
| open, needing 3 jobs | 5 | 6.1 | 1 | 2.6 |
| open, needing 4 jobs | 6 | 8.2 | 1 | 3.8 |
| merge on `main` (`release`) | 3 | 3.0 | 1 | 1.0 |
| merge needing nothing | 3 | 3.0 | 1 | 1.0 |
| cron (`update-vendored`, a secret) | 3 | 3 | 3 | 3 |
| manual `update-vendored` (a secret) | 3 | 3.2 | 3 | 3 |
| manual `release` or `check-upgrade` | 3 | 3 | 1 | 1 |

In general a run whose needed jobs all hold nothing goes from 2 + N runner
jobs (2 + N minutes at least) to one, billed at its total time rounded up
once; a run with K jobs that hold a secret or a permission is 1 + K + 1. The
open runs of 2026-11-28 would have billed about 89 minutes instead of 249,
and Merge since 0.3.0 one minute per merge instead of three.

## After (git-cicd at commit 0dcee70 on `gcd-c316/impl`, read 2026-11-29)

### Runs read

- **Open**: **46249978667**, the Open run of the epic's pull request #51
  (`gcd-c316/impl` into `plan/git-dev-4ed0`), event `pull_request`, attempt
  1, head 0dcee7021435f2d70e36c32a5190bc3b9323e6ac, created
  2026-11-29T09:58:19Z, completed 10:03:41Z, `success`. It is the only run
  of the new workflows so far: `gh api
  "repos/mangimangi/git-cicd/actions/runs?branch=gcd-c316/impl"` lists no
  other, of any workflow.
- **Merge**: none. The new Merge workflow starts only on a push to the
  branches a merge job names (`release`: `main`), and the new workflow
  reaches `main` only when the integration pull request of plan
  `git-dev-4ed0` is merged.
- **Manual**: none. The owner starts Manual from `main`'s copy of the
  workflow, which is still the old one; starting it on the epic branch would
  run `release` or `update-vendored` from an unmerged branch, which only the
  owner does.
- **Cron**: none. A schedule runs only `main`'s copy of the workflow, and
  the schedule (`0 9 * * 1`) has not fired with the old one either.

Measured as for "Before": `gh api
repos/mangimangi/git-cicd/actions/runs/46249978667/jobs?filter=all` for the
runner jobs, their `started_at`/`completed_at` and each step's duration, and
the job's log (`/actions/jobs/141305791101/logs`) for the time of each config
job inside the shared runner job (`==> git-cicd: job <name>: passed in`).

### The Open run, measured

The change needed `test`, `check-vendored` and `upgrade-check` (3 of 6 jobs;
`check-version` was not needed: "target plan/git-dev-4ed0 does not match
branches"). All three hold nothing, so the run is **one runner job**:

(Measured before the rename: the first runner job is now named `Checks /
git-cicd:run`, its steps renamed for what they do; and the job `test`, here
and below, is now one job per suite: `test-git-cicd`, `test-git-vendored`,
`test-git-semver` and `test-ci`. The figures stand as measured.)

| runner job | started | completed | seconds | billed |
|---|---|---|---|---|
| `Decide / git-cicd:decide` | 09:58:22Z | 10:03:40Z | 318 | 6 |

| step of that runner job | seconds |
|---|---|
| set up job, pending status, checkout, decide, superseded check | 3 |
| run the jobs that hold nothing (`run-jobs`) | 309 |
| - `test` (setup `ci/setup.sh` 10 s, 768 tests in 165 s, 35 bats tests) | 183.6 |
| - `check-vendored` | 0.1 |
| - `upgrade-check` (4 baselines) | 125.0 |
| upload decisions and results | skipped (it runs only when a job holding a secret or permission has a runner job of its own) |
| verify, report, final status, post checkout | 1 |

No `Report` runner job, no placeholder, no runner job per config job: the
`Upload decisions and results` step was skipped because nothing else runs.

**The verdict status (gcd-c316.2's criterion).** The commit's statuses
(`gh api repos/mangimangi/git-cicd/commits/0dcee70.../statuses`) show
`Verdict / git-cicd:verdict` **pending** at 09:58:24Z ("waiting for the
verdict", posted by the first step of the runner job) and **success** at
10:03:35Z ("PASSED - 3 of 6 jobs needed, 3 passed", posted by its last).
The criterion names a run needing only `test` and `check-vendored`; in this
repository no pull request needs only those two any more, because
`upgrade-check` (included from git-dev, no `paths`) is needed by every pull
request. This run needs those two and `upgrade-check`, all holding nothing,
and is one runner job, so it meets the criterion with one job to spare.
(The upgrade check is now this repository's own job `check-upgrade`, with
`paths` the three packages and `ci/`, so a pull request that changes none of
them no longer needs it.)

### Before and after, per kind of run

"Wall" is from the first runner job's start to the last one's end. The
"before" Open row is the most recent "before" run that needed the same three
jobs: **46215442362** (2026-11-29T02:21:55Z, `plan/git-dev-0b7f`): decide,
check-vendored, test, upgrade-check, report.

| kind of run | runs | runner jobs before | billed before | wall before | runner jobs after | billed after | wall after |
|---|---|---|---|---|---|---|---|
| open, needing test, check-vendored, upgrade-check | 46215442362 / **46249978667** | 5 | 7 | 158 s | **1** | **6** (measured) | **318 s** (measured) |
| open, needing nothing | 2 before / none after | 3 | 3.0 | 22 s | 1 | 1 (projected) | about 8 s (projected) |
| merge on `main` (`release`) | 20 before / none after | 3 | 3.0 | 27 s | 1 | 1 (projected) | about 15 s (projected) |
| merge needing nothing (stopped by 0.3.0) | 113 before / none after | 3 | 3.0 | 51 s | 1 | 1 (projected) | about 10 s (projected) |
| manual `update-vendored` (a secret: runs alone) | 8 before / none after | 3 | 3.1 | 44 s | 3 | 3 (projected) | about 44 s (projected) |
| manual `release` or `check-upgrade` | none either | 3 | 3 | - | 1 | 1 (projected) | - |
| cron `update-vendored` (a secret: runs alone) | none either | 3 | 3 | - | 3 | 3 (projected) | - |

The projected rows are the projection made before any run of the new
workflows existed: the "before" runs' step times added up as the folded
workflow runs them, one after another in one runner job. They stay
projections until Merge, Manual and Cron have run with the new workflows
(above: why each has none yet).

**The jobs got longer between the two runs, the runner jobs did not.** The
"before" run's jobs were shorter than this run's: `test` ran 678 tests in
107 s (121 s with setup), this one 768 tests in 165 s (184 s with setup;
the epic added 90 tests), and `upgrade-check` checked 2 baselines in 52 s,
this one 4 in 125 s (git-dev 0.1.1). The same jobs at today's length under
the old workflows would have been 5 runner jobs billed about 10 minutes
(decide 1, test 4, check-vendored 1, upgrade-check 3, report 1) in about 200 s
of wall time. That is also why the projection made before this run (3 jobs:
2.6 billed, 127 s) is below what was measured: it used the old job lengths.

**What the fold costs in time.** The three jobs ran one after another:
184 + 0.1 + 125 s, plus about 9 s of the runner job's own setup, decide and report, is the run's 318 s. Side
by side, as before, the run takes about as long as its longest job plus
about 20 s for decide, the report and a runner per job: about 200 s for
today's jobs. So this run took about 2 minutes longer than it would have,
and billed 6 minutes instead of about 10. A run whose jobs are short (one
job, or nothing needed) gets faster as well as cheaper; a run with several
long jobs trades wall time for minutes, by about the length of all but its
longest job.

### Conclusion

Measured on the first run of the new workflows (Open run 46249978667 of pull
request #51, 2026-11-29) against git-cicd's own 219 runs of 2026-11-27 to
2026-11-29: since the fold, a git-cicd run whose needed jobs declare no
secret and no permission is one runner job instead of two plus one per job,
and it bills its total time rounded up once. The pull request that needed
`test`, `check-vendored` and `upgrade-check` ran as one runner job and billed
6 minutes in 318 seconds, where the same three jobs at the same length as
five runner jobs would bill about 10 (the last such run before the fold,
with shorter jobs, billed 7). The verdict status went pending then success
from that one runner job. The price is wall time: the jobs run one after
another, so that run took about the sum of its jobs (318 s) instead of its
longest job plus overhead (about 200 s). Projected, not yet measured
because no such run has used the new workflows: a run that needs nothing,
or a merge into `main`, bills 1 minute instead of 3, and a job that
declares a secret or a permission (a scheduled or manual `update-vendored`)
still runs alone and bills 3. The Merge minutes that matched Open minutes on
2026-11-28 came from Merge then running on every branch (fixed in 0.3.0),
not from the queue's wait, which bills seconds.

## Jobs that declare the same secret share a runner job (gcd-2a70)

Since gcd-2a70, jobs whose declared secrets (as a set) and effective
permissions are identical run one after another in one runner job
(`run-<job>-<job>`), as the jobs that hold nothing share decide. Jobs that
hold anything different stay apart, and nothing that holds less shares with
something that holds more.

**Projected, not measured.** This unit's own pull request produces no such
run: in this repository only `update-vendored` declares secrets, so every
runner job here is a group of one and the generated jobs are unchanged. The
example is git-vendored's pull request into `main`, which runs
`check-version` and `check-install`, both declaring `CICD_WRITE_TOKEN` and no
permission, with the jobs that hold nothing in decide. Each runner job is
billed rounded up to a whole minute; the projection assumes each of the two
jobs, with its runner job's setup and checkout, takes under a minute (their
lengths are not measured here).

| kind of run | runner jobs before | billed before | runner jobs after | billed after |
|---|---|---|---|---|
| open into `main`, two jobs declaring `CICD_WRITE_TOKEN` (projected) | 4 (decide, `run-check-version`, `run-check-install`, report) | 4 | 3 (decide, `run-check-version-check-install`, report) | 3 |

In general K jobs that declare the same thing go from K runner jobs, each
billed at least a minute, to one, billed at their total time rounded up
once: a saving of up to K - 1 minutes per run, paid for in wall time (the
jobs run one after another instead of side by side). A run whose jobs all
declare different things is unchanged.

## A runner job for each job (`runner_jobs`: `per-job`)

Everything above is `runner_jobs` `single`, the default. With `per-job` a run
that needs N jobs is N + 2 runner jobs (the decision, one per job, the
report), each billed at least a minute, whatever the jobs declare; a run that
needs none is still one. **By count, not measured.** What it buys is wall
time: the jobs run side by side.
