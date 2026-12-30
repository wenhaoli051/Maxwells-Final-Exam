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

| Model | Tasks passed | Pass rate |
|---|---:|---:|
| GPT-6.2 Astra | 24/40 | 60.0% |
| Claude Fable 5.2 | 15/40 | 37.5% |
| Claude Opus 5.5 | 15/40 | 37.5% |
| Gemini 4 Carbon | 12/40 | 30.0% |
| GPT-6.2 Sol | 10/40 | 25.0% |
| DeepSeek V4.1 Flash | 3/40 | 7.5% |
| Kimi K3.1 Pro | 3/40 | 7.5% |
| Hunyuan Hy4 | 2/40 | 5.0% |
| Qwen4 Max | 2/40 | 5.0% |
| MiniMax M3.1 Flash | 1/40 | 2.5% |

![Results by task for ten models. Dark red filled circles denote passes and open gray circles denote failures.](results/matrix.svg)

The matrix follows tasks 1–40 in [catalogue order](CATALOG.md). Each row represents a model. The bottom row counts the models that passed each task.

The final score is `effective_score`. The same row preserves the native result and any necessary review notes. Pilot performance informed task selection and the models used different harnesses, so these results describe only the tested configurations. In 21 trials the agent submitted no files and in three it submitted only part of the required work. The [evaluation protocol](PROTOCOL.md) explains scoring and missing data.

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
