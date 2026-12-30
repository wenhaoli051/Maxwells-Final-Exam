![Maxwell's Final Exam — A benchmark for autonomous research in optics and photonics](docs/images/banner.png)

<p align="center">
  <a href="#case-studies">Case studies</a> &nbsp;·&nbsp;
  <a href="#historical-results">Results</a> &nbsp;·&nbsp;
  <a href="Optics40/CATALOG.md">Task catalogue</a> &nbsp;·&nbsp;
  <a href="#run-an-evaluation">Run an evaluation</a> &nbsp;·&nbsp;
  <a href="Optics40/PROTOCOL.md">Protocol</a> &nbsp;·&nbsp;
  <a href="https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/tag/case-data-v1">Case data</a>
</p>

**Maxwell’s Final Exam** asks AI agents to solve 40 research problems across eight areas of optics. Agents design devices, predict physical behavior and write programs that must work on new measurements. An independent verifier tests the submitted work.

Ten systems passed **87 of 400 evaluations (21.75%)**. The highest score was **24/40**. On **11 tasks**, no system passed. The examples below show what a successful design can achieve and where a promising result can break down.

## Case studies

[Inspect the four selected submissions](examples/README.md) from the three studies below. Each task has a separate download with verification instructions and file checksums. These examples contain solutions and should stay outside blind evaluations.

### 22 · Can a pattern of air holes confine light?

GPT-6.2 Astra was the only system to pass all 13 checks for a Dirac-vortex fiber. With the same 451-hole cladding, a comparison design with a monotonic profile lost energy about **9.2 times as fast** in simulation.

![A schematic fiber cross section, the mode inside the sampled gap and two independent control comparisons.](assets/cases/task22_fiber.svg)

The two controls answer different questions. One measures decay over time. The other tests how much energy remains in the core at one instant when the phase winding is removed. [Read the fiber study](case-studies/task22.md) · [Open Task 22](Optics40/tasks/22/instruction.md)

### 14 · Can the grader reproduce the edge image?

A photonic crystal had to highlight edges while suppressing uniform light. Astra’s design came within **5.5%** of the ideal edge image, yet the field it submitted differed from an independent calculation by **38.1%**. The allowed discrepancy was 10%.

![Four groups of checks for all ten systems and three of Astra’s errors against their limits. Three systems met 19 of 20 checks.](assets/cases/task14_filter.svg)

Fable and Kimi missed the resonance prediction check. Opus predicted the resonances accurately but produced too little edge contrast. [See the convergence test](case-studies/task14.md) · [Open Task 14](Optics40/tasks/14/instruction.md)

### 15 · Which lens holds its contrast after assembly?

Eight triplet lenses could be compared at 20 line pairs per millimeter. When the test included manufacturing and assembly tolerances, **15 of 28 pairs switched order**. Astra’s design rose from fourth to first. Fable’s lens met the optical criteria but lacked the required trace for its final prescription.

![A slope graph compares the nominal and tolerance rankings of eight lenses. Fable moves from first to third and Astra from fourth to first.](assets/cases/task15_lens.svg)

The sensor stayed fixed. The tests sampled different field positions and pupil grids, and contrast was one of several acceptance criteria. [Read the lens comparison](case-studies/task15.md) · [Open Task 15](Optics40/tasks/15/instruction.md)

## Historical results

Each column represents one task and each row one model with its evaluation harness. The two Claude models used Claude Code. The other eight used Codex.

![A 10-by-40 pass matrix. Filled red circles indicate a pass. Open gray circles indicate a failure. The last row counts passes per task.](Optics40/results/matrix.svg)

[All 400 decisions](Optics40/results/trials.csv) · [Results by model](Optics40/results/by_model.csv) · [Results by task](Optics40/results/by_task.csv) · [Review summaries](Optics40/results/review_30.csv)

### Where did the systems succeed?

Claude Opus 5.5 passed all four optical-field tasks and one of seven fiber tasks. Across all ten systems, pass rates ranged from **10% in imaging** to **30% in fibers**. Each domain contains three to seven tasks.

![Pass rates for ten systems across eight optical domains. The number of tasks appears above each column.](assets/figures/domain_performance.svg)

### What happened after a design met its main target?

Of 167 attempts that met the primary optical target, **80 (47.9%)** failed an additional check. The most common problem was physical inconsistency, followed by missing simulation evidence and problems with convergence or robustness.

![Of 400 attempts, 87 passed and 80 met the main target but failed another check. The other 233 failures fall outside this group.](assets/figures/verification_failures.svg)

### How much time and computation did the attempts use?

The median solve took **34.1 minutes** for Astra and **146.8 minutes** for Fable. Each row includes all 40 attempts, including failures. Solve time includes tool calls and excludes setup and grading.

![Median solve time, recorded input plus output tokens and pass rates for each system. Horizontal lines show the middle half of the observations.](assets/figures/resource_efficiency.svg)

Eight trials carry usage flags. Token totals include known input and output usage, with cached input and reasoning output counted once. [Inspect the calculations and reduced data](analysis/README.md).

**Interpreting the results.** Pilot runs informed task selection and revision. Each model–task pair contributes one final result. The results describe the tested configurations on this deliberately challenging set. They cannot establish repeatability or separate a model’s contribution from its tools. See the [protocol](Optics40/PROTOCOL.md) and [model settings](Optics40/results/models.csv).

## Explore the tasks

The [catalogue](Optics40/CATALOG.md) uses numbers **1–40** throughout the repository. Use these numbers in commands and file paths. These numbers match the paper. For example, the fiber case is Task 22 in the paper, the results and the runner.

![Optical domains, scientific objectives and physical levels covered by the tasks.](docs/images/atlas.png)

Each task also has a [research skill code](Optics40/results/dimensions.csv). For example, the wide-field triplet combines imaging (**O4**), optical design (**C**), a system of coupled elements (**L3**) and optimization under constraints (**K4**).

| Task | What the agent must demonstrate |
| --- | --- |
| [15 · Wide-field achromatic triplet](Optics40/tasks/15/instruction.md) | Design a 50 mm f/5.6 objective and maintain image quality across wavelengths, field angles and manufacturing perturbations without refocusing the sensor. |
| [25 · Photonic lantern](Optics40/tasks/25/instruction.md) | Route three input modes to different outputs, preserve power for coherent superpositions and predict which modes exchange power when the taper is shortened. |
| [20 · Stellar radial velocity](Optics40/tasks/20/instruction.md) | Write a program that schedules follow-up observations and forecasts the star's reflex motion or reports a non-detection. The program must pass all 12 synthetic systems. |

[Browse the dataset](Optics40/results/tasks.csv) · [Inspect the original graders](Original/tasks) · [View the evaluation protocol](Optics40/PROTOCOL.md)

## Reproduce the results

Use Python 3.11 or later from the repository root. These checks read the bundled records with the standard library. They require no Docker installation, model access or simulations.

```bash
python -B Optics40/analysis/reproduce.py
python -B Optics40/analysis/plot.py --check
python -B Optics40/evaluation/verify_verdicts.py
python -B analysis/plot_highlights.py --check
```

The first three checks recompute the [model](Optics40/results/by_model.csv), [task](Optics40/results/by_task.csv) and [dimension](Optics40/results/by_dimension.csv) summaries and verify all 400 cells in the figure. They also compare the final scores with the review summaries. The fourth command verifies the nine SVGs in the [case studies and analysis](analysis/README.md). Omit the last flag to redraw them.

**What the release contains.** The sole score field for each evaluation is `effective_score`. We report timing, token counts, review summaries and selected aggregate measurements for the figures. A [separate download](examples/README.md) contains four selected submissions. We exclude model workspaces, conversations and raw grading directories. The independent graders and their test data let you evaluate new work locally. Save your own run directories outside the checkout.

## Run an evaluation

### 1. Install and run the self-test

Use Linux x86-64, Python 3.12, standard Harbor 0.24.0, local Docker Engine with BuildKit and Compose, and either `zstd` or `libzstd.so.1`. Allow at least 25 GB of free space for setup, plus storage for submissions and logs. Activate the Harbor environment as a regular user with Docker access.

The Git checkout contains the task files, graders and results. Running the scientific environments also requires the separate `Optics40_Public_Runtime_R2.tar`. The [runtime manifest](Optics40/RUNTIME.md) lists its size and checksum. The case downloads contain only evidence for the three studies. You can check the published statistics without the runtime.

With the matching runtime in the parent directory, run the following from the root of this checkout.

~~~bash
python3.12 -I -B setup.py --runtime ../Optics40_Public_Runtime_R2.tar --all --test-out ../check-15
cat ../check-15/status.json
~~~

With `--all`, the installer prepares all 40 environments. Omit `--all` to build the remaining tasks on demand. The self-test uses Optiland to trace nine field and wavelength combinations for the lens in [task 15](Optics40/tasks/15/instruction.md). **Expect `PASS` with a reward of zero.** The example lens deliberately misses the optical targets. A successful test reports `complete: true`, `requires_attention: false`, `record_check: verified` and matching zero values for `reward` and `harbor_reward`.

### 2. Submit a script or run an agent

Use [run.py](run.py) for scientific scoring. It starts Harbor, records the required tool calls, stops the solver container, seals the submission and returns the independent verifier's score to Harbor. Use a new output directory outside the kit for every trial.

Try the [example script](Host/trace_smoke.sh) without a model. To submit your own work, replace the script with a self-contained Bash file that writes to the paths in the task instructions. The runner streams it into the container without adjacent host files.

```bash
python3.12 -I -B run.py 15 --script Host/trace_smoke.sh --out ../script-15
cat ../script-15/status.json
```

For Harbor's Terminus-2 agent, configure provider credentials on the host and set `MODEL` to the full model identifier. Online inference requires host connectivity and may incur charges.

```bash
python3.12 -I -B run.py 15 --agent terminus-2 --model "${MODEL:?set MODEL}" --out ../agent-15
cat ../agent-15/status.json
```

Each solver has **3 hours, 8 CPUs, 16 GiB of RAM, no GPU and no external network**. Tool calls count toward solving time. Allow extra resources for the host, tools and independent grading. To match the historical budget of 45 million cumulative input and output tokens per trial, enforce it in your host agent or gateway. The [protocol](Optics40/PROTOCOL.md) documents exceptions and usage flags in the historical records.

### 3. Check the evidence and score

Consult the [submission requirements](grading.csv) and [scoring criteria](Optics40/SCORING.md) for each task. Seventeen tasks require host records created during the solve. For 15 of them, save the candidate and run `simulate` in the solver container after each change. For [task 6](Optics40/tasks/6/instruction.md) and [task 10](Optics40/tasks/10/instruction.md), register the project and call `run_student_code` as described in the [project guide](Host/PROJECTS.md). The practice entry point `lab.py` cannot produce the trusted records these tasks require.

Read `status.json` first. When `complete` is true and `requires_attention` is false, `reward` is 1 for a pass and 0 for a failure. Leave missing scores and execution errors unresolved until investigated. Task 10 can return `method_review_pending` for expert review of the Meep and NGSolve calculations. Keep the full output directory, including `score/`, `sealed/` and any host records, for [independent regrading](REPLAY.md).

**Blind evaluation requires an evaluator-controlled host.** The package includes test data and reference values used by the graders. The checkout excludes author solutions, historical submissions and provider credentials. Keep the optional case downloads away from the solver. Expose only the current task's solver environment to the model. Keep the repository, grading files, host records, credentials and Docker socket out of the solver container. Use only trusted agent code on the host.

---

<sub>Portrait of James Clerk Maxwell engraved by G. J. Stodart after a photograph by Fergus of Greenock. <a href="https://library.si.edu/image-gallery/73659">Smithsonian Libraries</a> · <a href="https://commons.wikimedia.org/wiki/File:James_Clerk_Maxwell_gravure.jpg">Digital scan (CC0)</a>.</sub>
