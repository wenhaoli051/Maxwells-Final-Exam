[Maxwell’s Final Exam](../README.md#case-studies) / [Task 22](../Optics40/tasks/22/instruction.md) / Optical fibers

# Can a topological defect hold light in a fiber?

A conventional fiber confines light with a higher refractive index in its core. Here the agent had to arrange air holes in silica so that a defect in the surrounding pattern could localize light. The pattern had to stay uniform along the fiber axis.

**GPT-6.2 Astra was the only system to pass all 13 checks.** Its design used 451 air holes. Moving around the core, the phase of the structural modulation completed one full turn. The modulation opened a frequency gap in the surrounding material, and a localized mode appeared inside that gap.

![Plate IV. The 451-hole cross section, a close-up of the core, the common gap and two controls for radial profile and phase winding.](../assets/plates/task22_fiber.png)

## What the verifier checked

The grader connected the effective physical model to the simulated structure. Among other checks, it tested the parent lattice, the opening of a common gap, the phase winding, confinement and numerical convergence. It also required an independent time-domain calculation with Meep and a control without phase winding.

Of the nine unsuccessful attempts, four omitted the required Meep simulation and four supplied incomplete or noncompliant files. One failed to establish a common gap or a localized mode. These outcomes support different conclusions about what went wrong.

## Three measurements on the submitted design

**Where is the mode?** At an axial wavevector of 4π/a, the core mode had a normalized frequency of **1.73782**. It lay inside the common cladding gap of **1.73353–1.74134** estimated from eight sampled modulation phases. Here a is the parent lattice spacing and the normalized frequency is f = ωa/(2πc).

**How fast does the field decay?** The first comparison held the cladding size, outer modulation and phase winding fixed. It replaced the radial modulation profile with a steep monotonic baseline. At the same real axial wavevector, the baseline decayed about **9.2 times as fast** as the submitted design.

| Fine-mesh measurement | Monotonic baseline | Astra design |
|---|---:|---:|
| Magnitude of the imaginary part of f | 2.42 × 10⁻⁶ | 2.63 × 10⁻⁷ |
| Quality factor Q | 3.6 × 10⁵ | 3.3 × 10⁶ |

The ratio of decay rates changed from 9.49 to 9.19 as the mesh spacing decreased from 0.173a to 0.127a. This comparison measures decay in time at a fixed wavevector. It does not establish propagation loss per unit length.

**Does the winding matter?** A second comparison kept the radial profile and excitation fixed and removed the phase winding. At one instant, t = 1,210 a/c, the winding design retained **326.70** units of energy inside r < 2.7a. The control retained **14.666**. The ratio of **22.3** describes this one snapshot, with energy in simulation units.

The two ratios describe separate controls. Neither sets an additional passing threshold. Plate IV uses the air-hole outlines in the submitted design. The illustrated thickness of the slice is schematic. The two energy maps use the same logarithmic scale and mark the core boundary with a dashed ring.

## Inspect the submitted work

The archive includes Astra’s final fiber design, the two Meep field snapshots and the solver record. The replay guide separates the original grading checks from the additional comparisons above.

[Download Task 22 evidence](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/case-data-v1/MFE-Task-22.zip) · [Verification guide](../examples/README.md)

[Reduced measurements](../analysis/figure_data/task22.csv) · [Figure methods](../analysis/README.md) · [Next case · Task 14](task14.md)
