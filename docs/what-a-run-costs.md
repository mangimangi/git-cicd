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
| manual `release` or `upgrade-check` | 3 | 3 | 1 | 1 |

In general a run whose needed jobs all hold nothing goes from 2 + N runner
jobs (2 + N minutes at least) to one, billed at its total time rounded up
once; a run with K jobs that hold a secret or a permission is 1 + K + 1. The
open runs of 2026-11-28 would have billed about 89 minutes instead of 249,
and Merge since 0.3.0 one minute per merge instead of three.

## After

### Runs read

**None yet, of any kind.** On 2026-11-29, when gcd-c316.2-.4 were committed
(branch `gcd-c316/impl`, commits 00866c5, 12a8e3c and cee5e6e), the branch
had not been pushed and the epic had no pull request: the host read API
returned no workflow run for `gcd-c316/impl` and no pull request from it.

- **Open**: the first Open run of the new workflows is the epic's pull
  request into `plan/git-dev-4ed0`, which this session did not open.
- **Merge**: none until a merge job runs on a branch with the new workflow
  (here only `main`, after the integration pull request is merged).
- **Manual**: none until the owner starts one from `main` with the new
  workflow.
- **Cron**: none; the schedule (`0 9 * * 1`) runs only from `main`'s copy,
  and has not fired with the old one either.

So the numbers below are **projected, not measured**: the same runs read
for "Before", with each run's step times (not its runner jobs) added up as
the folded workflow runs them, one after another in one runner job. The
projection leaves out the few seconds each folded job no longer spends
setting up a runner and checking out, and it leaves out queueing: a run
then waits once for a runner instead of once per job. Replace this section
with the measured runs (ids and dates) once the epic's pull request has run.

### Before and after, per kind of run

Successful first attempts only. "Wall" is from the first runner job's start
to the last one's end; "after" wall is the sum of the step times.

| kind of run | runs | runner jobs before | billed before | wall before | runner jobs after | billed after (projected) | wall after (projected) |
|---|---|---|---|---|---|---|---|
| open, needing nothing | 2 | 3 | 3.0 | 22 s | 1 | 1.0 | 8 s |
| open, needing 1 job | 6 | 3 | 3.0 | 54 s | 1 | 1.0 | 36 s |
| open, needing 2 jobs | 15 | 4 | 5.0 | 117 s | 1 | 2.0 | 96 s |
| open, needing 3 jobs | 15 | 5 | 6.3 | 129 s | 1 | 2.6 | 127 s |
| open, needing 4 jobs (today's PR: test, version-check, vendor-check, upgrade-check) | 5 | 6 | 8.2 | 147 s | 1 | 3.8 | 201 s |
| merge on `main` (`release`) | 20 | 3 | 3.0 | 27 s | 1 | 1.0 | 15 s |
| merge needing nothing (stopped by 0.3.0) | 113 | 3 | 3.0 | 51 s | 1 | 1.0 | 10 s |
| manual `update-vendored` (a secret: runs alone) | 8 | 3 | 3.1 | 44 s | 3 | 3 | about 44 s |
| manual `release` or `upgrade-check` | 0 | 3 | 3 | - | 1 | 1 | - |
| cron `update-vendored` (a secret: runs alone) | 0 | 3 | 3 | - | 3 | 3 | - |

**What the fold costs in time.** Jobs that ran side by side now run one
after another. A run whose jobs are short gets faster (no runner to set up
per job, no queue per job); a run with several long jobs gets slower by
about the length of all but its longest job. This repository's Open run
needing all four jobs - `test` (about 105 s) and `upgrade-check` (about
100 s) are the long ones - goes from about 2.5 minutes to about 3.4 minutes
of wall time, while its billed minutes go from 8 to 4.

### Conclusion

Projected from git-cicd's own 219 runs of 2026-11-27 to 2026-11-29 and to be
confirmed by the first runs of the new workflows: since the fold, a
git-cicd run whose needed jobs declare no secret and no permission is one
runner job instead of two plus one per job, so it bills its total time
rounded up once - 1 minute instead of 3 for a run that needs nothing or a
merge into `main`, and about 2 to 4 minutes instead of 5 to 8 for a pull
request that needs two to four jobs (roughly half, or 89 instead of 249 of
the Open minutes of 2026-11-28). A job that declares a secret or a
permission still runs alone, so runs like a scheduled or manual
`update-vendored` still bill 3 minutes. The price is wall time: jobs that
held nothing now run one after another, so a pull request with several
long jobs takes about the sum of their times instead of the longest of
them (about a minute more for this repository). The Merge minutes that
matched Open minutes on 2026-11-28 came from Merge then running on every
branch (fixed in 0.3.0), not from the queue's wait, which bills seconds.
