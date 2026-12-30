# Optics40 evaluation protocol

Ten models each attempted 40 tasks. The overall pass rate was **21.75%**. On 11 tasks, none of the models passed. We count one accepted record per model and task. These scores describe the tested models and tools in this evaluation. A single trial per pair cannot estimate the probability of passing on repeated attempts.

## Scoring

The final decision is `effective_score`, where 1 means pass and 0 means fail. A model’s pass rate is the percentage of tasks it passed. The overall pass rate is the percentage of all accepted model–task pairs that passed, with equal weight for each pair. We include normal timeouts, usage limits and incomplete submissions. We exclude infrastructure failures superseded by valid trials, debugging runs and duplicates.

All models face the same criteria for a given task. Tasks 8, 20 and 40 each require all 12 instances to pass. If an interruption occurs after submission, an evaluator can independently check the sealed originals. We adopt a review decision only when supported by evidence.

The only published score per model and task is `effective_score`. The `review_note_en` field summarizes the evidence for reviewed cases. The [review table](results/review_30.csv) also gives the minimum and maximum peak coupling measured across refined grids where available. These summaries omit original grading files and individual simulation outputs.

| Task | Basis for the decision | Passed |
|---|---|---:|
| 9 | Check the data type of the material ID array in the original submission before evaluating the physical conditions. | 2/10 |
| 12 | Peak coupling to nontarget modes must stay at or below 0.60%. Five submissions with complete recalculation records were checked on five refined meshes. The peak covers only the six operating conditions examined. | 2/10 |
| 21 | The new instrument has a total exposure of 1. The coherent readout and error requirements both apply. | 0/10 |

## Submission status

There were 21 records with no files and three more with incomplete submissions, a total of 24 (6.00%). Distinguish these outcomes from inaccurate physical predictions. Two submissions with missing native grading directories appear in a separate review category.

| audit_category | Records | Evidence |
|---|---:|---|
| cap | 13 | A single reply reached the output limit. No submission files. |
| ref | 5 | The harness recorded a refusal. No submission files. |
| time | 3 | The solver exhausted its time allowance. No submission files. |
| partial | 3 | Some required files were missing. |
| review | 2 | DeepSeek on task 6 and Claude Opus on task 24 both submitted files but had no native grading directory. Independent regrading gave both a score of 0. |
| other | 374 | Outside this targeted submission audit. The category alone does not establish completeness. |

`artifact_files` and `verifier_files` are file counts. They describe the submitted files excluding the manifest and the grading directory, respectively. The main checkout omits historical hand-ins and raw grading directories. Four case-study submissions for tasks 14, 15 and 22 are distributed in a separate archive. Keep that archive outside all solver environments. The fields `audit_reason_en` and `audit_check_en` summarize submission problems and the checks performed. In the summary tables, `no_files` counts empty submissions, `unsubmitted` also includes partial submissions, and `no_native_verifier` counts missing native grading directories.

## Resources and usage

- The nominal solver allocation was 8 CPU cores, 16 GiB of RAM, 0 GPUs, 3 hours and 45 million combined input and output tokens. Independent grading had a separate allowance. Codex 0.163.0 handled 320 trials and Claude Code 2.1.326 handled 80. DeepSeek used V4.1 Flash 1017. The field `configured_effort` records the setting in each harness. It cannot directly compare actual reasoning effort across providers.
- `config_timeout_seconds` gives the configured duration for the selected run segment. It was 10800 seconds for 396 records. For resumed Hunyuan runs on tasks 40, 28 and 12, the limits were 6115, 2834 and 6745 seconds, respectively. The resumed Gemini 4 Carbon run on task 27 had 1719 seconds. We exclude time and usage from earlier superseded attempts. `solve_seconds`, `verify_seconds` and `wall_seconds` give the solver time, native grading time and total elapsed time in seconds. The last includes setup and cleanup. Two records without native grading directories lack native grading times.
- Known usage totals **6,429,006,626 tokens**. `known_total_tokens` adds input and output tokens, including cached input and reasoning output exactly once. `settled_requests` counts settled requests. Eight records have a nonzero `unknown_or_violation` value. The summary field `usage_flagged` counts these records. Known usage cannot establish the full cost.

## Reproducing the results

Run the following commands from `Optics40/` with Python 3.11 or later. They use only the standard library and require no network access, model calls or simulations.

~~~sh
python -B analysis/reproduce.py
python -B analysis/plot.py --check
python -B evaluation/verify_verdicts.py
~~~

The first command recomputes the statistics from the full trial table and compares them field by field with the published model, task and dimension summaries. Add `--output reproduced` to write fresh tables. The remaining commands verify every entry in the results matrix and the scoring review records, respectively.

## Data index

The CSV files in `results/` use UTF-8 with a byte order mark. Task numbers are integers from 1 through 40. These numbers follow the paper. The retained and added groups record the original selection cohorts, independent of their current positions. Join records on `question` and `model_key`. Blank cells indicate missing or inapplicable values.

| File | Contents |
|---|---|
| tasks.csv, dimensions.csv | The number, version, domain, ability, physical level and research skill for each of the 40 tasks, plus definitions of the 22 classification codes |
| models.csv | Model names, IDs, harnesses, versions and effort settings |
| trials.csv | Final binary scores, time, token usage, submission status and review summaries for each model–task pair |
| review_30.csv | Review summaries for all 30 results on tasks 9, 12 and 21. These repeat the final decisions in trials.csv and do not add evaluations. |
| by_model.csv | Per-model and overall results. Select `group=all` for the full set. |
| by_task.csv | Each task's results across the ten models |
| by_dimension.csv | Per-model and overall results by dimension. Each task appears once in each of four dimensions. Do not add counts across dimensions. |

Pilot performance informed task selection and revision, favoring challenging research problems. Differences in harnesses and tools also affect model results. The scores cannot be generalized directly to all of optics.
