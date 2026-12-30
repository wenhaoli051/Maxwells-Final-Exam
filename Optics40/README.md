> For scientific scoring, run [setup.py and run.py](../README.md) from the parent directory. The `lab.py` commands on this page check the solver environment and let you practice submitting files.

# Optics40

These 40 research tasks cover eight areas of optics. Participants build models, design devices, choose experiments, run simulations or test predictions under new conditions. The results cover ten model configurations, each evaluated on all 40 tasks, for 400 accepted records.

[Task catalogue](CATALOG.md) · [Scoring guide](SCORING.md) · [Evaluation protocol](PROTOCOL.md) · [Installation and use](RUN.md) · [Trial data](results/trials.csv)

## Start with one task

[Task 19, the mode-selective photonic lantern](tasks/19/instruction.md), asks how a device handles several input modes, coherent superpositions and a shorter taper. You can build your model in the NGSolve environment and export your submission.

On a Linux x86_64 host with Harbor installed, place the matching scientific runtime archive `Optics40_Public_Runtime_R2.tar` one directory above the repository. Run the following commands from `Optics40/`.

~~~bash
python3.12 -B install.py ../../Optics40_Public_Runtime_R2.tar
python3.12 -B lab.py smoke 19
python3.12 -B lab.py demo 19 --out ../optics40-trials
~~~

The last command runs a small numerical example inside an isolated Harbor container, saves the sample files and checks the archive. None of these commands calls a model. The [run guide](RUN.md) also covers batch checks, running your own program and connecting an existing Harbor agent.

**Reading the output.** The public runner sets `submission_present` to indicate whether it found a nonempty submission file. Even if the demonstration returns 1, that alone does not establish a correct answer. After sealing the submission, run [grade.py](../grade.py) in an independent environment for the original verifier's score. Some tasks also require execution records from a trusted host.

## Evaluation results

Each model contributes one result per task. The models passed **87 of 400 evaluations (21.75%)**. On 11 tasks, none of the models passed. See the summaries by [model](results/by_model.csv), [task](results/by_task.csv) and [dimension](results/by_dimension.csv).

![Results for ten models on 40 tasks, with the harness, pass count and pass rate for each model. Filled red circles mark passes and open grey circles mark failures.](results/matrix.svg)

The two Claude models used Claude Code. The other eight used Codex. Columns follow the [task catalogue](CATALOG.md) from 1 to 40. The bottom row counts how many models passed each task.

The [trial table](results/trials.csv) contains one final decision (`effective_score`) per model and task, along with timing, token usage and concise review summaries. A score of 1 means the model passed. A score of 0 means it did not pass. The [evaluation protocol](PROTOCOL.md) explains the fields and how we compute pass rates.

## Reproduce the tables offline

Use Python 3.11 or later. These checks require no Docker installation, runtime archive, model access or private files.

~~~bash
python -B lab.py check
python -B analysis/reproduce.py
python -B analysis/plot.py --check
python -B evaluation/verify_verdicts.py
~~~

The [environment validation records](VALIDATION.csv) cover empty and example submissions for the public edition. These software checks are separate from the 400 evaluations.

## Running an evaluation

Use the [catalogue](CATALOG.md) to open each task and its inputs. Follow the [setup guide](RUN.md) with Harbor 0.24.0 and the matching public scientific runtime. The lab exports submissions and tests the delivery pipeline. Use the separate [grader](../grade.py) for scientific scoring and preserve the original host records when required. Only `effective_score` in the published trial table contributes to the reported results.
