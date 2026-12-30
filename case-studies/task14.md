[Maxwell’s Final Exam](../README.md#case-studies) / [Task 14](../Optics40/tasks/14/instruction.md) / Imaging and microscopy

# A good edge image can still fail verification

The task asks for a photonic crystal that suppresses uniform illumination and emphasizes edges in any direction. The agent must also predict how its resonances change with the angle of illumination and provide the complex optical field produced by the design.

![A smooth field and the magnitude of its ideal Laplacian, with a schematic photonic crystal between them.](../assets/cases/task14_edges.svg)

In a uniform region the Laplacian vanishes. At a sharp change it becomes large. The drawing uses the exact mathematical response of smooth test disks to show this effect. The grader uses the full vector field of the submitted design.

**No system passed.** Claude Fable 5.2, Claude Opus 5.5 and Kimi K3.1 Pro each met 19 of the 20 required checks. Two missed the band test. The third produced too little edge signal.

![Four groups of checks for ten systems. Three systems met 19 checks. Astra passed the image error test and exceeded the field and band error limits.](../assets/cases/task14_filter.svg)

## What the checks measure

| Group | Checks | Physical question |
|---|---:|---|
| Edge | 10 | Does the slab reject uniform light while producing a strong enough edge signal with controlled polarization? |
| Modes | 5 | Are the two resonances at normal incidence physically consistent? |
| Bands | 2 | Do the predicted resonance frequencies and linewidths agree with an independent solve at new wavevectors? |
| Image | 3 | Does the output approximate a Laplacian, and can the grader reproduce the submitted field from the design and input? |

A group passes only when all its checks pass. A dash means that the grader stopped before the full set of checks. DeepSeek evaluated the bands outside the prescribed wavevector range. Its final score is zero, and the missing measurements stay unreported.

## Two different ways to miss one check

Fable and Kimi missed the band test. Their submitted predictions used a coarse numerical approximation. Opus resolved the bands but produced an edge signal below the required amplitude of 0.025. Similar totals can conceal different scientific errors.

## The Astra submission

Astra met **17 of 20** checks. The independently computed field differed from the ideal edge image by only **5.5%**. A second comparison asked whether the field supplied by the agent agreed with the independently computed field for that very same slab. That discrepancy was **38.1%**.

| Selected diagnostic | Measured | Maximum | Outcome |
|---|---:|---:|---|
| Error relative to the ideal Laplacian | 5.5% | 30% | Pass |
| Submitted vs. recomputed complex field | 38.1% | 10% | Fail |
| Band prediction error | 0.265 HWHM | 0.100 HWHM | Fail |

HWHM means half width at half maximum. The table shows selected diagnostics from the complete check set.

![The transmission matrix difference falls from 44.6% at truncation order one to 0.36% at order seven, measured against order eight.](../assets/cases/task14_convergence.svg)

Rigorous coupled-wave analysis (RCWA) approximates a periodic structure using a finite set of spatial harmonics. Increasing the truncation order m retains more harmonics. Astra explored orders 1 through 8, yet the submitted bands and vector field still used order 1. At order 7 the transmission matrix was within 0.36% of the order-8 matrix. The last point is zero by construction because order 8 serves as the comparator.

**The lesson for a new run** is to recompute every dependent quantity at the final resolution, then check that the saved bands and image describe the same device.

## Inspect the submitted work

The archive includes Astra’s submitted filter and numerical predictions. Use them to check which submitted quantities disagree with the independent solve.

[Download Task 14 evidence](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/case-data-v1/MFE-Task-14.zip) · [Verification guide](../examples/README.md)

[Check groups](../analysis/figure_data/task14_checks.csv) · [Selected errors](../analysis/figure_data/task14_errors.csv) · [Convergence data](../analysis/figure_data/task14_convergence.csv) · [Next case · Task 15](task15.md)
