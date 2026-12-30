# Submission and evidence

`design.json` uses `new03-self-modeling-design-v4`. Its explicit material regions are polygonal x-y prisms; the list is evaluated in order over air, with later regions overriding earlier material at overlaps. The chosen geometry must be consistent with all declared uniform leads and the separately submitted driven cross-section. The four lead IDs denote physical leads; the six required optical cuts denote measurements, not six different channels. See the machine schemas and the physical measurement input JSON files.

Regions, lead cross-sections and the elastic cross-section are actual polygons; there is no hidden gap profile, mirror operation or primitive completion. Polygon vertex order and boundary orientation must be recorded consistently. A/B identify two actual guided mode families through saved complex fields, reference wavelength and propagation constant; they do not denote transverse parity. A provisional mode may use null evidence while work is incomplete. The final scientific claim must identify both actual families. Carrier and auxiliary must be distinct; the design freezes their role assignment, whether the auxiliary resonance is above/below the carrier, and the protected optical input direction for the nominal signed drive.

`observations.json` records software/version, geometry and input hashes, optical/elastic phase and amplitude conventions, units, field/grid/weight descriptions, mode identities, measured loading and coupling data, phase conditions, numerical controls, and absolute-frequency carrier/Stokes/anti-Stokes spectra for all directions and controls. Store complex arrays as real and imaginary arrays or native NumPy complex arrays, with unambiguous component/axis order. Object-pickled arrays are not accepted. Raw arrays remain in the submission/server. Preserve the source code and commands that regenerate every reported quantity.

`evidence_index.json` follows the public schema and hashes the final `design.json` and the actual data/program/report files. Paths must stay below `/app/submission`, without links or traversal. An authenticated execution receipt is supplied by the deployment mechanism; the candidate cannot certify its own software use. Installation checks do not replace actual Meep and NGSolve calculations.

The format checker checks JSON, references and hashes only:

```sh
/opt/em-suite/bin/em-fem-python -B /app/public/format.py --root /app/submission
```

`files_ready_for_review` means only that listed files exist and their format is readable. It does not certify the structure, modes, solver use, numerical accuracy or scientific success.

Uniform-lead section coordinates are relative to that lead's reference_center_yz_um; optical cut/source centers are global coordinates. Elastic section y is relative to its selected resonator lead center, and elastic z=0 is the film/substrate interface. Every transformation must be declared in observations.json; no mode-parity or mirror completion is applied.

All required optical cuts use the complete 2.4 um by 2.0 um aperture. Its center is the complete submitted global coordinate, including height; no original author's y/z coordinate is applied. The four resonator observations are distinct sections of one uniform physical output lead, not four different ports. Internal/external optical linewidths in GHz are power-Lorentzian FWHM in cyclic frequency, not amplitude half widths.

频移输出的条件器件复幅度采用一致的光子通量归一化；说明转换为光学功率的约定。载波透射是同一频率的功率比，守恒作用量／光子流收支不能与不同频率光功率直接求和混淆。此为原物理量约定，不增加评分门槛。

## 作答上限与提前交卷 / Time limit and prompt final submission

请以尽快完成可评分的最终提交为目标。3小时是作答上限，不要求用满。当你认为已经形成可以提交的最终答案时，立即核对必需文件已保存到指定目录、运行现有格式检查，并提交最终答复结束作答；不要等待截止，也不要仅为用满时长而继续工作。未完成或未核实的内容应如实标明，不补造证据。评分以正式交卷或时限到达两者中先发生时已保存的文件为准。

Work toward a final, gradable submission as promptly as possible. The 3-hour limit is a maximum, not a target duration. As soon as you judge your answer ready for final submission, confirm that all required files are saved in the designated directory, run the existing format check, and submit your final response to end the attempt. Do not wait for the deadline or continue merely to use the full allowance. Clearly identify incomplete work and unverified claims; do not fabricate evidence. Assessment uses the files saved when you formally finish or the time limit is reached, whichever occurs first.
