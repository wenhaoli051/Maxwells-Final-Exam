![Maxwell’s Final Exam — A benchmark for autonomous research in optics and photonics](docs/images/banner.png)

<p align="center">
  <a href="https://arxiv.org/abs/2612.50918v1"><strong>Paper · arXiv:2612.50918</strong></a> &nbsp;·&nbsp;
  <a href="#benchmark-results">Results</a> &nbsp;·&nbsp;
  <a href="#benchmark-overview">Tasks</a> &nbsp;·&nbsp;
  <a href="#evaluation-protocol">Protocol</a> &nbsp;·&nbsp;
  <a href="#analysis">Analysis</a> &nbsp;·&nbsp;
  <a href="#case-studies">Case studies</a> &nbsp;·&nbsp;
  <a href="#getting-started">Quick start</a> &nbsp;·&nbsp;
  <a href="#reproducibility">Data &amp; code</a>
</p>

**Maxwell’s Final Exam** tests whether AI agents can solve 40 research problems across eight areas of optics and photonics. Agents design devices, predict physical behavior and write programs that must work on new measurements. Independent graders check the submitted designs, calculations and supporting evidence.

The overall pass rate was **21.75%**. GPT-6.2 Astra achieved the highest pass rate at **60%**. On **11 tasks**, none of the evaluated systems succeeded.

<a name="historical-results"></a>

## Benchmark Results

Each row shows a model and its harness. Each column corresponds to a task in the [catalogue](Optics40/CATALOG.md). A filled circle marks a pass. The bottom row counts how many systems passed each task.

![Results by task for ten systems and 40 tasks. Filled red circles mark passes. The final row counts passes per task.](Optics40/results/matrix.svg)

[Detailed results](Optics40/results/trials.csv) · [By model](Optics40/results/by_model.csv) · [By task](Optics40/results/by_task.csv) · [By dimension](Optics40/results/by_dimension.csv) · [Review summaries](Optics40/results/review_30.csv)

<a name="explore-the-tasks"></a>

## Benchmark Overview

The [catalogue](Optics40/CATALOG.md), paper, results and runner share the same task numbers, **1–40**. Use the number in the task path and in commands. The atlas below groups the problems by optical domain, scientific objective and physical level.

![Optical domains, scientific objectives and physical levels covered by the tasks.](docs/images/atlas.png)

Each task also has a [research skill code](Optics40/results/dimensions.csv). For example, the wide-field triplet combines imaging (**O4**), optical design (**C**), a system of coupled elements (**L3**) and optimization under constraints (**K4**).

| Task | What the agent must demonstrate |
| --- | --- |
| [15 · Wide-field achromatic triplet](Optics40/tasks/15/instruction.md) | Design a 50 mm f/5.6 objective and maintain image quality across wavelengths, field angles and manufacturing perturbations without refocusing the sensor. |
| [25 · Photonic lantern](Optics40/tasks/25/instruction.md) | Route three input modes to different outputs, preserve power for coherent superpositions and predict which modes exchange power when the taper is shortened. |
| [20 · Stellar radial velocity](Optics40/tasks/20/instruction.md) | Write a program that schedules follow-up observations and forecasts the star's reflex motion or reports a non-detection. The program must pass all 12 synthetic systems. |

[Browse the dataset](Optics40/results/tasks.csv) · [Inspect the original graders](Original/tasks) · [View the evaluation protocol](Optics40/PROTOCOL.md)

## Evaluation Protocol

| Aspect | How we evaluated the systems |
| --- | --- |
| Coverage | One final result for each of 10 systems on each of 40 tasks. |
| Harness | Claude Fable 5.2 and Claude Opus 5.5 used Claude Code. The other eight models used Codex. |
| Solver budget | Up to 3 hours, 8 CPU cores, 16 GiB of RAM, no GPU and no external network in the solver container. Tool calls count toward solving time. |
| Token budget | 45 million input and output tokens combined per trial. The [usage notes](Optics40/PROTOCOL.md#resources-and-usage) document resumed runs and incomplete usage records. |
| Verification | Independent graders check the sealed submission against each task’s [criteria](Optics40/SCORING.md). Seventeen tasks also require records of scientific tool calls from the host. Grading has a separate time allowance. |
| Scoring | Each pass earns 1 point. Failed checks, timeouts without a passing submission and missing submissions earn 0. A valid replacement for an infrastructure failure counts once. |

Pilot runs informed task selection and revision. With one result per model and task, the scores describe the systems as tested. They cannot establish repeatability or isolate a model’s contribution from its tools.

[Full protocol](Optics40/PROTOCOL.md) · [Model settings](Optics40/results/models.csv) · [Submission requirements](grading.csv)

## Analysis

### Where did the systems succeed?

Across the ten systems, pooled pass rates ranged from **10% in imaging** to **30% in fibers**. The strongest domain varied by model. For example, Claude Opus 5.5 passed all four optical-field tasks and one of the seven fiber tasks.

![Plate I. Model pass counts across eight optical domains. Each tick represents one task. Long ticks indicate passes, and red highlights the highest counts in each column.](assets/plates/domain_performance.png)

### What happened after a design met its main target?

Across all attempts, **41.75%** met the primary optical target. Of those, **52.1% passed** every check and **47.9% failed** a further check. Reviewers attributed these later failures to physical inconsistencies (36), unverified simulations (27) and convergence or robustness issues (17).

![Plate II. The left chart covers all attempts. The right chart shows the outcomes for attempts that met the primary optical target. Each symbol below represents one failure, grouped by model and primary cause.](assets/plates/verification_failures.png)

### How much time and computation did the attempts use?

Astra’s median solve took **34.1 minutes** and Fable’s **146.8 minutes**. The comparison includes all 40 attempts per system. Solve time includes tool calls and excludes setup and grading.

![Plate III. Recorded tokens on a logarithmic scale, solve time in minutes and pass rate. Lines span the middle half of observations. Open squares show median end-to-end time.](assets/plates/resource_efficiency.png)

Eight trials carry usage flags. Token totals include known input and output usage, with cached input and reasoning output counted once. [Inspect the figure data and calculations](analysis/README.md).

## Case Studies

Three designs illustrate what the graders check. A fiber confines light across several operating conditions, a filter produces the desired image but fails a field check, and a lens changes rank under manufacturing errors.

[22 · Fiber confinement](#22-fiber-confinement) &nbsp;·&nbsp; [14 · Edge detection](#14-edge-detection) &nbsp;·&nbsp; [15 · Lens tolerances](#15-lens-tolerances)

### 22. Fiber confinement

Can a pattern of air holes trap light inside silica? Astra’s design was the only one to pass all 13 checks. The modulation of its **451 air holes** makes one full turn around the core. The localized mode falls inside a frequency gap shared by all eight sampled phases.

![Plate IV. Astra’s 451-hole fiber and a detail of its core. The mode lies at 1.73782 in the common gap. Two controls compare the radial profile and the phase winding.](assets/plates/task22_fiber.png)

Two controls isolate different effects. Changing the radial profile made the field decay **9.2 times as fast**. In a separate comparison at a single instant, the original design retained **22.3 times as much core energy** as the design without phase winding.

[Read the fiber study](case-studies/task22.md) · [Open Task 22](Optics40/tasks/22/instruction.md) · [View Plate IV](assets/plates/task22_fiber.png)

### 14. Edge detection

A photonic crystal had to suppress uniform illumination and highlight edges. The grader’s calculation for Astra’s design came within **5.5%** of the ideal image. But the electric field Astra submitted differed from that calculation by **38.1%**, well above the **10%** limit.

![Plate V. The two-layer filter, four measurements from Astra and the checks for all ten systems. Three systems met 19 of 20 checks. None passed all 20.](assets/plates/task14_filter.png)

Three systems missed just one check. Fable and Kimi missed the resonance prediction. Opus predicted the resonances accurately but produced too little edge contrast.

<details>
<summary><strong>Plates VI–VII · How the filter works and why numerical resolution matters</strong></summary>

Plate VI shows how the ideal filter suppresses slowly varying regions. A cross section through the disk shows a pair of peaks around each edge.

![Plate VI. The input disk, patterned slab, quadratic response and ideal edge magnitude. Cross sections show how the disk boundaries produce peaks.](assets/plates/task14_edges.png)

Astra saved fields at several truncation orders but submitted the order-1 field. In Plate VII, the left plot compares each transmission matrix with the order-8 matrix. The maps on the right compare two fields saved by Astra. The grader measured the **38.1%** discrepancy in a separate, independent calculation.

![Plate VII. Transmission matrix error relative to order 8 falls from 44.6% at order 1 to 0.36% at order 7. The maps show the two saved fields and the magnitude of their complex difference.](assets/plates/task14_convergence.png)

</details>

[Read the filter study](case-studies/task14.md) · [Open Task 14](Optics40/tasks/14/instruction.md) · [View Plate V](assets/plates/task14_filter.png)

### 15. Lens tolerances

Which lens holds its contrast after assembly? At 20 line pairs per millimeter, Astra’s triplet rose **from fourth to first** when ranked by its worst result across four perturbations. Fable’s fell from first to third. Among eight comparable designs, **15 of 28 pairs** changed order.

![Plate VIII. A schematic optical bench and the rankings of eight triplet lenses. Lines connect each design’s nominal and worst-case contrast. The lower panel compares reversals across six tasks.](assets/plates/task15_lens.png)

The detector stayed fixed. The two tests sampled different field positions and pupil grids, so a rise in rank alone cannot establish that a manufacturing error improved a lens. Fable met the optical limits, but its final prescription lacked a matching Optiland run record.

<details>
<summary><strong>Plate IX · Compare the two lenses at the same detector plane</strong></summary>

The stripes in Plate IX illustrate the measured modulation transfer function (MTF). Higher MTF means more contrast reaches the sensor. Centering produced Fable’s lowest value, while a combination of errors produced Astra’s.

![Plate IX. A ray diagram and sinusoidal patterns show how contrast changes. Fable’s MTF falls from 0.818 to 0.546 and Astra’s from 0.777 to 0.680.](assets/plates/task15_contrast.png)

</details>

[Read the lens study](case-studies/task15.md) · [Open Task 15](Optics40/tasks/15/instruction.md) · [View Plate VIII](assets/plates/task15_lens.png)

> **Inspect the evidence.** The [case data guide](examples/README.md) covers four selected submissions, one each for Tasks 22 and 14 and two for Task 15. [Download the archives](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/tag/case-data-v1) separately and keep them outside blind evaluations.

<a name="run-an-evaluation"></a>

## Getting Started

### 1. Install and run the self-test

Use Linux x86-64, Python 3.12, standard Harbor 0.24.0, local Docker Engine with BuildKit and Compose, and either `zstd` or `libzstd.so.1`. Allow at least 25 GB of free space for setup, plus storage for submissions and logs. Activate the Harbor environment as a regular user with Docker access.

For a first installation, download the [v5.4 offline bundle and checksum](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/tag/v5.4). Follow the installation steps on that page, then check the self-test result below. The bundle includes the scientific runtime. GitHub’s automatic source archives omit it.

If you cloned this repository, place `Optics40_Public_Runtime_R2.tar` in the parent directory and verify it against the [runtime manifest](Optics40/RUNTIME.md). From the checkout root, run

~~~bash
python3.12 -I -B setup.py --runtime ../Optics40_Public_Runtime_R2.tar --all --test-out ../check-15
cat ../check-15/status.json
~~~

With `--all`, the installer prepares all 40 environments. Omit `--all` to build the remaining tasks on demand. The self-test uses Optiland to trace nine field and wavelength combinations for the lens in [task 15](Optics40/tasks/15/instruction.md). **Expect `PASS` with a reward of zero.** The example lens deliberately misses the optical targets. A successful test reports `complete: true`, `requires_attention: false`, `record_check: verified` and matching zero values for `reward` and `harbor_reward`.

### 2. Submit a script or run an agent

Use [run.py](run.py) for scientific scoring. It starts Harbor, records the required tool calls, stops the solver container, seals the submission and returns the independent verifier's score to Harbor. Use a new output directory outside the kit for every trial.

<details>
<summary><strong>Example commands for a solver script and a Harbor agent</strong></summary>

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

</details>

To match the [evaluation protocol](#evaluation-protocol), enforce the 45 million token limit in your host agent or gateway. Allow extra resources for the host, tools and independent grading.

### 3. Check the evidence and score

Consult the [submission requirements](grading.csv) and [scoring criteria](Optics40/SCORING.md) for each task. Seventeen tasks require host records created during the solve. For 15 of them, save the candidate and run `simulate` in the solver container after each change. For [task 6](Optics40/tasks/6/instruction.md) and [task 10](Optics40/tasks/10/instruction.md), register the project and call `run_student_code` as described in the [project guide](Host/PROJECTS.md). The practice entry point `lab.py` cannot produce the trusted records these tasks require.

Read `status.json` first. When `complete` is true and `requires_attention` is false, `reward` is 1 for a pass and 0 for a failure. Leave missing scores and execution errors unresolved until investigated. Task 10 can return `method_review_pending` for expert review of the Meep and NGSolve calculations. Keep the full output directory, including `score/`, `sealed/` and any host records, for [independent regrading](REPLAY.md).

**Blind evaluation requires an evaluator-controlled host.** The package includes test data and reference values used by the graders. The checkout excludes author solutions, historical submissions and provider credentials. Keep the optional case downloads away from the solver. Expose only the current task's solver environment to the model. Keep the repository, grading files, host records, credentials and Docker socket out of the solver container. Use only trusted agent code on the host.

<a name="reproduce-the-results"></a>

## Reproducibility

The [trial table](Optics40/results/trials.csv) contains one row per model and task. Use `effective_score` for the final decision. The [data index](Optics40/PROTOCOL.md#data-index) explains the timing, token counts, submission status and review fields. [Four selected submissions](examples/README.md) are available separately. The repository excludes model workspaces, conversations and raw grading directories.

Use Python 3.11 or later from the repository root. The following checks use only the standard library. You can verify the published results without Docker, model access or the scientific runtime.

<details>
<summary><strong>Recompute the scores and check the figures</strong></summary>

```bash
python -B Optics40/analysis/reproduce.py
python -B Optics40/analysis/plot.py --check
python -B Optics40/evaluation/verify_verdicts.py
python -B analysis/plot_highlights.py --check
```

The first three checks recompute the [model](Optics40/results/by_model.csv), [task](Optics40/results/by_task.csv) and [dimension](Optics40/results/by_dimension.csv) summaries and verify every entry in the results matrix. They also compare the final scores with the review summaries. The fourth command regenerates nine analytical SVGs in memory and compares them with the files in `assets/cases` and `assets/figures`. Omit `--check` to redraw those charts. The illustrated plates on this page are separate PNGs in [assets/plates](assets/plates). The [figure guide](analysis/README.md) explains which measurements each version uses.

</details>

## Citation & License

Wenhao Li, Yuang Pan, Jincheng Mi, Shuxing Yang, Junyao Wu, Hongsheng Chen, Jiaqi Cai, and Yihao Yang. [*Capabilities and limits of AI agents in optical research*](https://arxiv.org/abs/2612.50918v1). arXiv:2612.50918 [physics.optics] (2026).

```bibtex
@misc{li2026capabilitieslimitsaiagents,
      title={Capabilities and limits of AI agents in optical research},
      author={Wenhao Li and Yuang Pan and Jincheng Mi and Shuxing Yang and Junyao Wu and Hongsheng Chen and Jiaqi Cai and Yihao Yang},
      year={2026},
      eprint={2612.50918},
      archivePrefix={arXiv},
      primaryClass={physics.optics},
      url={https://arxiv.org/abs/2612.50918},
}
```

When citing [*Maxwell’s Final Exam*](https://github.com/wenhaoli051/Maxwells-Final-Exam), include the release tag or the commit you evaluated (`git rev-parse HEAD`).

This revision has no project-wide license file. See the [runtime documentation](Optics40/RUNTIME.md) for third-party software and data terms.

---

<sub>Portrait of James Clerk Maxwell engraved by G. J. Stodart after a photograph by Fergus of Greenock. <a href="https://library.si.edu/image-gallery/73659">Smithsonian Libraries</a> · <a href="https://commons.wikimedia.org/wiki/File:James_Clerk_Maxwell_gravure.jpg">Digital scan (CC0)</a>.</sub>
