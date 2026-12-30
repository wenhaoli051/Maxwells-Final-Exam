# Reading and reproducing the figures

[Overview](../README.md) · [Trial table](../Optics40/results/trials.csv) · [Task catalogue](../Optics40/CATALOG.md)

## Illustrated plates

The [nine plates](../assets/plates) follow the reading order of the [analysis](../README.md#analysis) and [case studies](../README.md#case-studies), including the expandable figures. Each plate is a high-resolution PNG. The numerical checks below use compact SVG charts generated from the released tables. Regenerating the charts leaves the illustrated plates intact.

| Plates | How to read them |
| --- | --- |
| [I · Domains](../assets/plates/domain_performance.png) · [II · Verification](../assets/plates/verification_failures.png) · [III · Resources](../assets/plates/resource_efficiency.png) | The task and trial tables give the pass counts, timing and token use. The [failure table](figure_data/failures.csv) gives aggregate causes. Plate II also shows their per-model breakdown from the scientific review. |
| [IV · Fiber](../assets/plates/task22_fiber.png) | The air-hole outlines follow the submitted design. The slice thickness is illustrative. The field maps show energy density on a shared logarithmic scale. The [two controls](../case-studies/task22.md) compare different quantities. |
| [V · Filter](../assets/plates/task14_filter.png) · [VI · Principle](../assets/plates/task14_edges.png) · [VII · Resolution](../assets/plates/task14_convergence.png) | The ideal edge response, the two saved vector fields and the independent grading calculation answer separate questions. See the [filter study](../case-studies/task14.md). |
| [VIII · Lenses](../assets/plates/task15_lens.png) · [IX · Contrast](../assets/plates/task15_contrast.png) | The instrument and ray paths are illustrative. The MTF measurements compare nominal and worst-case performance. Only the Task 15 row in the cross-task comparison can be reconstructed from the [lens table](figure_data/task15.csv). |

The [case archives](../examples/README.md) include the selected designs, saved fields and additional measurements. They are optional for the checks below.

## Regenerate the analytical charts

Use Python 3.11 or later from the repository root. The script uses only the standard library. It needs no model calls, scientific runtime or simulation files.

```bash
python -B analysis/plot_highlights.py --check
python -B analysis/plot_highlights.py
```

The first command compares nine SVGs with their regenerated text without writing files. The second redraws the three case graphics, the three aggregate figures and three supporting diagrams. The original 40-column result matrix has its own check in [Optics40/analysis](../Optics40/analysis/plot.py).

## What can be reproduced

| Figure | Input and calculation |
|---|---|
| [Domain heatmap](../assets/figures/domain_performance.svg) | Group [tasks](../Optics40/results/tasks.csv) by domain. For each model, divide the sum of final scores by the tasks in that column. The bottom row pools all ten systems. Color intensities group the nonzero rates into eight bands. |
| [Verification outcomes](../assets/figures/verification_failures.svg) | Combine formal passes with [four mutually exclusive counts](figure_data/failures.csv) from the scientific review. The first three failure categories concern attempts that met the primary target. |
| [Solve time and tokens](../assets/figures/resource_efficiency.svg) | Use all 40 attempts per system. Divide solve seconds by 60 and recorded input plus output tokens by one million. The median and the 25th and 75th percentiles use linear interpolation at index (n − 1)p in a zero-based sorted sample. |
| [Task 22](../case-studies/task22.md) | [Reduced measurements](figure_data/task22.csv) from the fixed-wavevector and pulse comparisons. Draw the core mode within the sampled gap. Normalize each pair of bars by its larger value. The decay ratio comes from the fine-mesh comparison before rounding the individual values. |
| [Task 14](../case-studies/task14.md) | [Group outcomes](figure_data/task14_checks.csv), [selected errors](figure_data/task14_errors.csv) and [convergence series](figure_data/task14_convergence.csv) from the filter analysis. Divide each error by its allowed maximum. A pre-grading rejection carries no measured check count. |
| [Task 15](../case-studies/task15.md) | Independently sort the [two MTF columns](figure_data/task15.csv) in descending order. Count pairs for which the sign of the MTF difference changes. All 28 pairs have distinct values in both tests. |

The heatmap, resource chart and pass counts can be calculated from the released trial and task tables. The case diagnostics and failure categories come from additional physical analyses. Their compact numerical inputs allow the plots and ratios to be reproduced. The [case data guide](../examples/README.md) explains how to inspect the four selected submissions and which physical comparisons can be repeated from them.

## Reading the data

- The [official trial table](../Optics40/results/trials.csv) contains one final decision per model and task in `effective_score`. The case diagnostics never override it. Each system had one recorded attempt per task.
- The first split in [Plate II](../assets/plates/verification_failures.png) covers all attempts. The second shows only those that met the primary target. Of that group, 47.9% failed a further check. These cases account for 25.6% of all failures. The remaining failures include missed targets, incomplete evidence and execution limits.
- Solve time includes tool execution and excludes setup and independent grading. Known tokens include cached input and reasoning output once. Eight records carry usage flags. No missing usage is imputed.
- Task numbers follow the paper throughout. The catalogue, task directories, scripts and trial records use the same numbering.
- In the generated SVGs, the Task 22 cross section is schematic. Task 14 illustrates the magnitude of an analytic Laplacian on smooth disks. Task 15 uses a generic thin-lens ray construction and sinusoidal patterns with the two systems’ measured contrast values. These analytical SVGs contain no submitted images or prescriptions. The Task 22 numerical results come from separate control experiments. The compact CSV inputs omit exact geometries, field arrays, agent conversations, author solutions and raw grading records.
