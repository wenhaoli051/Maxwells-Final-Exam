# Task 6 · Submission protocol

Use `q01-weyl-design-v3` in `submission.json` and set `geometry.variant` to `explicit_pec`. Register the full layout under `evidence.geometry`. The default file is `layout.json`. Use relative paths within `/app/submission` only. Links and paths outside the directory are prohibited. All final evidence must refer to the same geometry and solver settings.

Record the actual software name, version, discretization and run command in `solver`. The `nodes` array accepts at most four entries, each containing `id`, `k_reduced`, `frequency_ghz`, `charge` and `method`. A complete design requires four distinct physical nodes. If your work is incomplete, submit only the candidates you have actually found.

Choose the appropriate `method` for each node.

- `direct` denotes a direct Maxwell solution at that node.
- `symmetry` denotes a deduction from a directly solved node and a physical relation supported by the actual geometry. Supply `parent_id` and describe the transformation in `symmetry_action`. You need not repeat the PDE solve at all four nodes if justified by symmetry. The evaluator may still check each node independently.
- `candidate` denotes an unverified node. Set `charge` to `null`.

Near-duplicate records cannot count as distinct nodes. Positions equivalent on the Brillouin torus represent the same point. Explain any localization uncertainty that crosses a zone boundary.

At minimum, include `report="report.md"` in `evidence`. Other available fields are `geometry`, `theory`, `bulk_samples`, `berry_surfaces`, `convergence`, `zone_screen`, `surface`, `replay`, `program_source` and `execution_receipt`. Use `program_source` for the code you actually ran. A project with several files may reference an archive with a manifest. The `execution_receipt` field can only reference execution evidence authenticated by the deployment system. Self-issued receipts are not trusted.

Make it possible to match the geometry, frequencies, complex fields, meshes, logs, software settings and program versions to each other. The evaluator fixes the first node's declared `frequency_ghz` as the center of the shared frequency window before verification. Justify the other nodes' agreement with this frequency and their uncertainties. Follow the units, phase convention and charge sign convention in the task statement. Report actual progress, failures and outstanding checks accurately.

## Time limit and early submission

Submit a gradable answer as soon as it is ready, within the 3-hour limit. Check that all required files are in the designated directory, run the existing format check and submit your final response. Do not wait for the deadline or continue just to use the full allowance. Identify any incomplete work or unverified claims and never fabricate evidence. The evaluator uses the files saved when you finish or when time runs out, whichever comes first.
