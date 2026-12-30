# Four submissions from the case studies

[Overview](../README.md#case-studies) · [Case data release](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/tag/case-data-v1) · [Archive digests](SHA256SUMS) · [File inventory](archives.json)

**Contains answers.** These downloads are for independent review. Store them outside the repository and all future solver environments. The archives contain selected files from the final submissions, measurement summaries and the records needed for each example. They omit conversations, broader workspaces, raw grading directories and author solutions. The original reports record the models’ own interpretations.

| Paper task | System | Final score | Evidence |
|---|---|---:|---|
| [14 · Photonic crystal filter](../case-studies/task14.md) | GPT-6.2 Astra | 0 | [Download](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/case-data-v1/MFE-Task-14.zip) · 17 of 20 checks, saved fields and convergence arrays |
| [15 · Triplet lens](../case-studies/task15.md) | GPT-6.2 Astra | 1 | [Paired lenses](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/case-data-v1/MFE-Task-15.zip) · final prescription with matching Optiland trace |
| [15 · Triplet lens](../case-studies/task15.md) | Claude Fable 5.2 | 0 | Same archive · optical checks passed, no matching trace for the final prescription |
| [22 · Dirac-vortex fiber](../case-studies/task22.md) | GPT-6.2 Astra | 1 | [Download](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/case-data-v1/MFE-Task-22.zip) · geometry, theory, Meep fields, selected FEM data and control study |

The task numbers match the paper. Some original reports and machine-readable input schemas contain older identifiers. Changing those bytes would invalidate the saved evidence. Use the numbered directories and the [catalogue](../Optics40/CATALOG.md) to select tasks.

## 1. Check the downloaded files

Use the checkout at the [case-data-v1 tag](https://github.com/wenhaoli051/Maxwells-Final-Exam/tree/case-data-v1) for these commands. From its root, set DATA to the absolute directory containing the downloaded ZIPs. The script uses Python 3.11+ and the standard library. It checks the archive, each file and the associated entries in the [trial table](../Optics40/results/trials.csv) before reporting the historical score. It does not import agent code or decide scientific correctness.

~~~bash
DATA="$HOME/Downloads"
python3 -I -B examples/verify.py "$DATA/MFE-Task-22.zip"
~~~

## 2. Recalculate selected quantities

For all three cases, use a fresh working directory. Install NumPy in the analysis environment for the two field calculations. This step needs no API key or scientific runtime.

~~~bash
WORK="$(mktemp -d)"
for task in 14 15 22
do
  python3 -I -B examples/verify.py "$DATA/MFE-Task-$task.zip" --extract "$WORK/input-$task"
done
python3 -I -B "$WORK/input-14/14/gpt-astra/check_convergence.py" analysis/figure_data/task14_convergence.csv
python3 -I -B "$WORK/input-15/15/check_lenses.py"
python3 -I -B "$WORK/input-22/22/gpt-astra/verification.py"
~~~

- **14.** Compare the complex transmission matrices in the eight saved arrays against the highest order. The difference at order 1 is 44.57%. The submitted band and image errors are separate metrics.
- **15.** Check the worst MTF across four perturbations and the Optiland records against both prescriptions. The ordering switches between the two measurements. The full 15-of-28 comparison also uses the [six other lens summaries](../analysis/figure_data/task15.csv).
- **22.** Integrate the core energies in both field archives. At the final recorded instant their ratio is 22.2762. The approximate 9.2 decay ratio is a separate study. The arithmetic check uses the paper’s rounded control value because the unrounded control output was absent from the model’s archived submission. For a fresh paired FEM solve, see the isolated container command in the downloaded `22/gpt-astra/README.md`. The common-gap dispersion sweep is outside the scope of this download.

## 3. Run the original independent grader

Full scientific replay needs the [scientific runtime](../Optics40/RUNTIME.md), Linux, Harbor and Docker as described in the [setup guide](../README.md#run-an-evaluation). The case ZIPs contain no runtime. Each command checks and extracts the archive into a new directory before invoking [grade.py](../grade.py). Use new directories for each replay.

~~~bash
WORK="$(mktemp -d)"
replay() {
  python3.12 -I -B examples/verify.py "$DATA/MFE-Task-$1.zip" \
    --extract "$WORK/input-$1-$2" --grade "$2" --out "$WORK/grade-$1-$2"
}
replay 14 gpt-astra
replay 15 gpt-astra
replay 15 claude-fable
replay 22 gpt-astra
~~~

The program compares the fresh reward against the historical decision and flags any mismatch. An error or missing result remains unresolved. Each replay writes a separate `result.json` in its grading directory. Keep those records private. A historical tool receipt belongs only to its sealed files. New runs require their own host records. Never execute submitted programs directly on the host.

