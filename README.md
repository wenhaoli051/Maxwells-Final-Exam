![Maxwell's Final Exam — A benchmark for autonomous research in optics and photonics](docs/images/banner.png)

<p align="center">
  <a href="https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/tag/v5.3"><strong>Download v5.3</strong></a> &nbsp;·&nbsp;
  <a href="Optics40/CATALOG.md">Task catalogue</a> &nbsp;·&nbsp;
  <a href="#historical-results">Results</a> &nbsp;·&nbsp;
  <a href="#run-an-evaluation">Run an evaluation</a> &nbsp;·&nbsp;
  <a href="Optics40/PROTOCOL.md">Protocol</a>
</p>

Can an agent design a lens that stays sharp when its elements shift? Can it distinguish a planet's signal from changes in a star's spectrum? **Maxwell's Final Exam** asks agents to tackle 40 research tasks in optics and photonics. They submit optical designs, numerical predictions or executable programs. An independent verifier checks each submission against the task's physical and numerical criteria.

![Optical domains (O1–O8), scientific objectives (A–E) and physical levels (L1–L4). The task catalogue lists these codes for each problem.](docs/images/atlas.png)

## Task examples

Use the [catalogue](Optics40/CATALOG.md) numbers **1–40** in commands, directories and results. For example, `run.py 12` selects the lens design in `Optics40/tasks/12/`. Keep the schema names, tool paths and receipt filenames specified by each task unchanged. Each task has four [classification codes](Optics40/results/dimensions.csv). For example, the wide-field triplet combines imaging (**O4**), optical design (**C**), a system of coupled elements (**L3**) and optimization under constraints (**K4**).

| Task | What the agent must demonstrate |
| --- | --- |
| [12 · Wide-field achromatic triplet](Optics40/tasks/12/instruction.md) | Design a 50 mm f/5.6 objective and maintain image quality across wavelengths, field angles and manufacturing perturbations without refocusing the sensor. |
| [19 · Photonic lantern](Optics40/tasks/19/instruction.md) | Route three input modes to different outputs, preserve power for coherent superpositions and predict which modes exchange power when the taper is shortened. |
| [32 · Stellar radial velocity](Optics40/tasks/32/instruction.md) | Write a program that schedules follow-up observations and forecasts the star's reflex motion or reports a non-detection. The program must pass all 12 synthetic systems. |

[Browse the dataset](Optics40/results/tasks.csv) · [Inspect the original graders](Original/tasks) · [View the evaluation protocol](Optics40/PROTOCOL.md)

## Historical results

We evaluated ten models on the same 40 tasks, counting one result per model and task. Overall, **87 of 400 evaluations (21.75%)** passed. On 11 tasks, none of the models passed.

| Model | Harness | Tasks passed | Pass rate |
| --- | --- | ---: | ---: |
| GPT-6.2 Astra | Codex | 24/40 | 60.0% |
| Claude Fable 5.2 | Claude Code | 15/40 | 37.5% |
| Claude Opus 5.5 | Claude Code | 15/40 | 37.5% |
| Gemini 4 Carbon | Codex | 12/40 | 30.0% |
| GPT-6.2 Sol | Codex | 10/40 | 25.0% |
| DeepSeek V4.1 Flash | Codex | 3/40 | 7.5% |
| Kimi K3.1 Pro | Codex | 3/40 | 7.5% |
| Hunyuan Hy4 | Codex | 2/40 | 5.0% |
| Qwen4 Max | Codex | 2/40 | 5.0% |
| MiniMax M3.1 Flash | Codex | 1/40 | 2.5% |

![Results by task for ten models. A filled red circle marks a pass and an open grey circle marks a failed attempt.](Optics40/results/matrix.svg)

Columns follow the [task catalogue](Optics40/CATALOG.md) from 1 to 40. The bottom row shows how many models passed each task.

**How to interpret the scores.** Pilot results informed task selection and revision. The runs used Codex 0.163.0 or Claude Code 2.1.326, with [model-specific effort settings](Optics40/results/models.csv). These results describe the tested configurations on a deliberately challenging set. A single observation per pair cannot establish repeatability or isolate the effect of the model from its tools.

The [trial table](Optics40/results/trials.csv) uses `effective_score` for the final binary decision. Reviews resolved six missing `native_reward` values and changed three other scores, including two decisions on [task 37](Optics40/tasks/37/instruction.md) after mesh refinement. The denominator includes timeouts, token limits and incomplete submissions. In 21 trials the agent submitted no files and in three it submitted only part of the required work. Superseded infrastructure failures and duplicate runs are excluded. See the [scoring protocol](Optics40/PROTOCOL.md) and [review records](Optics40/results/review_30.csv).

### Reproduce the tables and figure

From the repository root or the extracted `Optics40_R5_3` directory, use Python 3.11 or later. These checks read the bundled records with the standard library. They require no Docker installation, model access or simulations.

```bash
python -B Optics40/analysis/reproduce.py
python -B Optics40/analysis/plot.py --check
python -B Optics40/evaluation/verify_verdicts.py
```

The checks compare the [model](Optics40/results/by_model.csv), [task](Optics40/results/by_task.csv) and [dimension](Optics40/results/by_dimension.csv) summaries, all 400 cells in the figure and the recorded scoring decisions. The tables include trial metadata and selected review measurements, such as the grid-refinement ranges for task 37. The release excludes model submissions, agent transcripts, intermediate files and raw verifier logs. To rerun the physics checks on a new submission, use the evaluation workflow below.

The v5.3 release uses English throughout. Language-specific column names now end in `_en`. Task numbers, model identifiers and all 400 scoring decisions are unchanged.

## Run an evaluation

### 1. Install and test offline

Use Linux x86-64, Python 3.12, standard Harbor 0.24.0, local Docker Engine with BuildKit and Compose, and either `zstd` or `libzstd.so.1`. Allow at least 25 GB of free space for setup, plus storage for submissions and logs. Activate the Harbor environment as a regular user with Docker access.

The Git checkout contains the task files, graders and results. The offline ZIP also includes the scientific runtime. If you already have the matching `Optics40_Public_Runtime_R2.tar`, place it beside the checkout or pass its path to `setup.py --runtime`. See the [runtime manifest](Optics40/RUNTIME.md) for the expected checksum.

Download the [offline ZIP](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/v5.3/Optics40_Harbor_Offline_R5_3.zip) and its [SHA-256 checksum](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/v5.3/Optics40_Harbor_Offline_R5_3.zip.sha256) into a fresh directory on a local Linux filesystem. Keep the extracted runtime TAR next to `Optics40_R5_3/`.

```bash
sha256sum -c Optics40_Harbor_Offline_R5_3.zip.sha256
python3.12 -I -B -m zipfile -e Optics40_Harbor_Offline_R5_3.zip .
cd Optics40_R5_3
python3.12 -I -B setup.py --all --test-out ../check-12
cat ../check-12/status.json
```

With `--all`, the installer prepares all 40 environments. Omit `--all` to build the remaining tasks on demand. The self-test uses Optiland to trace nine field and wavelength combinations for the lens in [task 12](Optics40/tasks/12/instruction.md). **Expect `PASS` with a reward of zero.** The example lens deliberately misses the optical targets. A successful test reports `complete: true`, `requires_attention: false`, `record_check: verified` and matching zero values for `reward` and `harbor_reward`.

### 2. Submit a script or run an agent

Use [run.py](run.py) for scientific scoring. It starts Harbor, records the required tool calls, stops the solver container, seals the submission and returns the independent verifier's score to Harbor. Use a new output directory outside the kit for every trial.

Try the [example script](Host/trace_smoke.sh) without a model. To submit your own work, replace the script with a self-contained Bash file that writes to the paths in the task instructions. The runner streams it into the container without adjacent host files.

```bash
python3.12 -I -B run.py 12 --script Host/trace_smoke.sh --out ../script-12
cat ../script-12/status.json
```

For Harbor's Terminus-2 agent, configure provider credentials on the host and set `MODEL` to the full model identifier. Online inference requires host connectivity and may incur charges.

```bash
python3.12 -I -B run.py 12 --agent terminus-2 --model "${MODEL:?set MODEL}" --out ../agent-12
cat ../agent-12/status.json
```

Each solver has **3 hours, 8 CPUs, 16 GiB of RAM, no GPU and no external network**. Tool calls count toward solving time. Allow extra resources for the host, tools and independent grading. To match the historical budget of 45 million cumulative input and output tokens per trial, enforce it in your host agent or gateway. The [protocol](Optics40/PROTOCOL.md) documents exceptions and usage flags in the historical records.

### 3. Check the evidence and score

Consult the [submission requirements](grading.csv) and [scoring criteria](Optics40/SCORING.md) for each task. Seventeen tasks require host records created during the solve. For 15 of them, save the candidate and run `simulate` in the solver container after each change. For [task 6](Optics40/tasks/6/instruction.md) and [task 8](Optics40/tasks/8/instruction.md), register the project and call `run_student_code` as described in the [project guide](Host/PROJECTS.md). The practice entry point `lab.py` cannot produce the trusted records these tasks require.

Read `status.json` first. When `complete` is true and `requires_attention` is false, `reward` is 1 for a pass and 0 for a failure. Leave missing scores and execution errors unresolved until investigated. Task 8 can return `method_review_pending` for expert review of the Meep and NGSolve calculations. Keep the full output directory, including `score/`, `sealed/` and any host records, for [independent regrading](REPLAY.md).

**Blind evaluation requires an evaluator-controlled host.** The package includes test data and reference values used by the graders. Author solutions, historical agent submissions and provider credentials are excluded. Expose only the current task's solver environment to the model. Keep the repository, grading files, host records, credentials and Docker socket out of the solver container. Use only trusted agent code on the host.

---

<sub>Portrait of James Clerk Maxwell engraved by G. J. Stodart after a photograph by Fergus of Greenock. <a href="https://library.si.edu/image-gallery/73659">Smithsonian Libraries</a> · <a href="https://commons.wikimedia.org/wiki/File:James_Clerk_Maxwell_gravure.jpg">Digital scan (CC0)</a>.</sub>
