[Maxwell’s Final Exam](../README.md#case-studies) / [Task 15](../Optics40/tasks/15/instruction.md) / Imaging and microscopy

# Which triplet lens holds its contrast?

The agent designs a 50 mm, f/5.6 objective with three air-spaced glass elements. An object at infinity must form a sharp image across the visible band and an 18° half-field. The detector stays fixed when manufacturing or assembly errors change the lens.

**Only GPT-6.2 Astra passed the full task.** Its lens ranked fourth in nominal contrast and first in the tolerance test. The nominal leader, Claude Fable 5.2, ranked third in the tolerance test.

![Plate VIII. Lines trace eight lens designs between the nominal and tolerance rankings. Fifteen of twenty-eight pairs swap order.](../assets/plates/task15_lens.png)

## Reading the plates

Each line in Plate VIII connects the same lens across two tests. Vertical position gives rank. Eight of ten attempts had comparable values for both tests. The remaining two still count toward the formal pass rate.

The modulation transfer function (MTF) measures how much contrast the lens preserves at a specified spatial frequency. At 20 line pairs per millimeter, a repeating pattern has a 50 µm period. Higher MTF means more contrast reaches the sensor.

![Plate IX. A paraxial triplet and four illustrative stripe patterns show the measured contrast values for Fable and Astra. The table identifies each lens’s worst perturbation.](../assets/plates/task15_contrast.png)

The bench and ray paths are schematic. The gratings use the measured MTF values to show the contrast of an ideal sinusoidal target. Centering produced Fable’s lowest MTF (0.546). Combined changes produced Astra’s lowest MTF (0.680).

| System | Nominal MTF | Nominal rank | Worst tolerance MTF | Tolerance rank |
|---|---:|---:|---:|---:|
| Claude Fable 5.2 | 0.818 | 1 | 0.546 | 3 |
| Gemini 4 Carbon | 0.808 | 2 | 0.462 | 7 |
| DeepSeek V4.1 Flash | 0.784 | 3 | 0.476 | 6 |
| GPT-6.2 Astra | 0.777 | 4 | 0.680 | 1 |
| Qwen4 Max | 0.760 | 5 | 0.522 | 5 |
| Kimi K3.1 Pro | 0.599 | 6 | 0.537 | 4 |
| Hunyuan Hy4 | 0.589 | 7 | 0.271 | 8 |
| GPT-6.2 Sol | 0.438 | 8 | 0.627 | 2 |

Eight designs give 28 unique pairs. For each pair, we asked whether the same lens produced higher contrast in both tests. **15 pairs changed order (53.6%).** Each design contributes to seven pairwise comparisons.

## Why the two rankings differ

The nominal test takes the minimum over five field positions with a 31-point pupil grid. The tolerance test takes the worst result across four prescribed perturbations, sampling the center and edge of the field with a 23-point pupil grid. The perturbations cover surface radius, axial spacing, centering and combined changes. The sensor stays in place throughout.

The sampling difference matters. Sol's tolerance value of 0.627 exceeds its nominal value of 0.438. The two measurements alone cannot show that an assembly error improved the lens.

The final grade also considers throughput, focal length, distortion, color, physical clearance, other spatial frequencies and simulation evidence. Fable's tolerance MTF of 0.546 cleared the 0.30 floor for that metric. Its optical checks passed. The host recorded no qualifying Optiland trace for the final lens, so the required tool check failed. A new trace on the same prescription would demonstrate a new run, without changing the historical verdict.

## Inspect the submitted work

The archive includes both final prescriptions and the available record of the required optical trace. Compare the two prescriptions under the same optical checks, then inspect the tool requirement separately.

[Download Task 15 evidence](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/case-data-v1/MFE-Task-15.zip) · [Verification guide](../examples/README.md)

[Reduced MTF data](../analysis/figure_data/task15.csv) · [Figure methods](../analysis/README.md) · [Back to results](../README.md#historical-results)
