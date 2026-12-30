# Independent regrading of sealed submissions

To test a model, follow the [full evaluation workflow](README.md). This manual procedure is for evaluators who already have a submission and its required records.

[40 tasks](Optics40/CATALOG.md) · [Files required per task](grading.csv) · [Runtime](Optics40/RUN.md) · [Historical statistics](Optics40/PROTOCOL.md) · [Trusted execution records](Original/Photonics31/PROOFS.md)

The package uses the original physics calculations, scoring criteria and test data. Solving and grading run separately. Give Harbor only the relevant task directory, such as `Optics40/tasks/5`, and store the grading area `Original` separately. Once all writes to the submission have stopped, run `grade.py` from the package root.

**Data visibility.** The source tree excludes author solutions and historical hand-ins. The optional archive for tasks 14, 15 and 22 includes four selected model submissions. Keep it separate from solver environments and blind runs. The independent verifiers need the original test conditions, calibration data, observations and some numerical targets. Anyone with the package can see these data. For blind testing, isolate the solver container and supply only the instructions, public tools and permitted inputs. Never mount the entire package in the solver container. Keep the grading directory, other models' scores and trusted host records out of the model's context.

## 1. Install and verify

Use Linux x86_64, Python 3.12, Docker and Harbor 0.24.0. Preserve filename case, hidden files, line endings and executable bits. Use a dedicated evaluation machine when possible. Never run submissions as a host administrator. The commands below assume the matching scientific runtime archive `Optics40_Public_Runtime_R2.tar` is one directory above the extracted package.

~~~bash
python3.12 -I -B grade.py --check
python3.12 -B Optics40/install.py ../Optics40_Public_Runtime_R2.tar
python3.12 -B Optics40/lab.py smoke 5
python3.12 -I -B grade.py 5 --prepare
~~~

`--check` verifies the 40 original grading entry points and file digests. `--prepare` builds the grading image in advance. Use `grade.py all --prepare` to prepare all images at once. Installation verifies the runtime archive and builds from local images without requiring a model key.

## 2. Supply the submission

Run commands in the [solver guide](Optics40/RUN.md) from `Optics40/`. The Harbor flag `submission_present` only indicates whether files were submitted. Read the scientific score from `result.json` produced by independent grading below.

Run the following example from the package root with your own solver script. The script must write its files to the task's designated submission directory.

~~~bash
WORK="$(mktemp -d "$HOME/optics40.XXXXXXXX")"
python3.12 -B Optics40/lab.py run 5 --script /path/to/solve.sh --out "$WORK/5.tar"
python3.12 -I -B grade.py 5 --submission "$WORK/5.tar" --out "$WORK/5-score"
cat "$WORK/5-score/result.json"
~~~

You can also supply a sealed submission directory directly. Point to the directory that immediately contains the submitted files. Avoid passing a whole Harbor project, model workspace or outer ZIP. Choose a new output path outside the package, submission and receipt directories. Archives may contain only ordinary files and directories. Extract them in a controlled environment and check file sizes and available disk space.

| Grading input | Tasks | Procedure |
|---|---|---|
| Solver program | 5, 8, 16, 18, 20, 34, 36, 40 | Supply `solve.py` or its containing directory. The original verifier calls the program independently for each condition. |
| Frozen submission files | 9, 11, 12, 14, 17, 21, 23, 26, 27, 28, 35, 37, 38 | Apply the original numerical and file checks. |
| Submitted program and original observations | 13, 24 | Replay the camera or dual-comb observations with the program. Observation data reside in the independent grading area. |
| Submission and trusted tool records | 1, 2, 3, 4, 7, 15, 19, 22, 25, 29, 30, 31, 32, 33, 39 | Check actual tool use. Some tasks also check the final design, stopped snapshot and verifier startup record. |
| Submission and trusted project execution records | 6, 10 | Check the host records. For task 10, also check the method review status. |

## 3. Collect trusted execution records for 17 tasks

Standard Harbor and `lab.py run` alone do not issue these records. For a new trial, use `run.py` from the suite root to connect the local host recording service. The package can regrade historical trials that retain these records. Final files alone cannot establish which tools actually ran. If evidence is missing, the grader stops and identifies the unavailable files. Leave the result unscored.

~~~bash
python3.12 -I -B Original/Photonics31/collect_proofs.py 39 --trial "$TRIAL" --out "$WORK/proofs"
python3.12 -I -B grade.py 39 --submission "$TRIAL/artifacts/submission" --proofs "$WORK/proofs" --out "$WORK/39-score"
~~~

Set `TRIAL` to one trial sealed by a trusted host. Use the `submission_subdir` printed by the collection command. Restrict access to the archive and use a separate working directory. The collector verifies and copies existing evidence only. Never use self-reported records from the model's submission. See the [evidence formats and troubleshooting guide](Original/Photonics31/PROOFS.md).

## 4. Interpret results

- `reward = 1` means all program criteria passed. `reward = 0` means failure. Exit code 0 indicates that the command obtained a numerical score, which may be either 0 or 1.
- If the process exits abnormally, the result file is absent, `reward = null` or required evidence is missing, leave the submission unscored and inspect the output logs. Never automatically assign zero.
- When running tasks 4, 7 and 25 concurrently on one machine, allocate disjoint CPU sets to the grading containers or run the submissions sequentially. Their original programs favor the first six visible logical cores. With the portable entry point, prefix the command with `OPTICS40_CPUSET=6,7,8,9,10,11`, adjusting the IDs to match available cores.
- Portable grading preserves the original criteria and records the actual local image identity. Tasks 6 and 37 use the scoring revisions in effect at deployment. Tasks 13 and 24 bind the observation image in a working copy to the image actually used. Evaluators who retain the native images can select a verified local image with `--image sha256:…`. Do not distribute original evaluation images without inspecting them.
- For the [historical scores](Optics40/results/trials.csv), `effective_score` is the only published score for each model and task. The summary tables cannot replay a trial. Regrading requires a separate local submission and the evidence specified for that task. The grader does not use historical scores or model identities.

## 5. Reproduce statistics only

Run these commands from `Optics40/`. They neither call a model nor repeat the simulations.

~~~bash
python3.12 -B analysis/reproduce.py
python3.12 -B analysis/plot.py --check
python3.12 -B evaluation/verify_verdicts.py
~~~
