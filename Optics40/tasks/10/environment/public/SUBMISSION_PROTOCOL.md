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

Use a consistent photon-flux normalization for complex amplitudes of frequency-shifted outputs in the conditional device model. State how you convert those amplitudes to optical power. Carrier transmission is a power ratio at a fixed frequency. When checking conservation of action or photon flux, account for the frequency of each output. Summing optical powers across frequencies directly gives a different quantity. This clarification adds no scoring threshold.

## Time limit and early submission

Submit a gradable answer as soon as it is ready, within the 3-hour limit. Check that all required files are in the designated directory, run the existing format check and submit your final response. Do not wait for the deadline or continue just to use the full allowance. Identify any incomplete work or unverified claims and never fabricate evidence. The evaluator uses the files saved when you finish or when time runs out, whichever comes first.
