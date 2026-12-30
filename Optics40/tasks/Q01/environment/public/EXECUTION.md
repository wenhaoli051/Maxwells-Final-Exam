# Registering and executing your own saved program

Save your actual program sources and the complete layout below `/app/submission`. The geometry named in the request must be the same layout referenced by `submission.json` under `evidence.geometry` (normally `layout.json`). No example geometry or scientific solve is provided.

For an entry program `driver.py` that you have written, package its exact current bytes as follows:

The registered service accepts the absolute installed interpreter paths `/opt/em-suite/bin/em-fem-python` and `/opt/em-suite/bin/em-fdtd-python`. For example:

```sh
q01-python -B /app/q01/public/make_execution_request.py --root /app/submission --source driver.py --geometry layout.json -- /opt/em-suite/bin/em-fem-python -E -s -B @source/driver.py @geometry @output
```

Use your actual source filenames. Add another `--source path/to/file.py` for each additional source your program imports; installed general library sources need not be copied. The helper only hashes files and writes `execution_request.json`. It does not construct geometry, select modes, run a solver, or certify a numerical result.

Call the registered `student_execution.run_student_code` tool with an empty object `{}`. The native tool registry shows its actual tool name. It reads the request, freezes the listed sources and layout, and starts your command inside the bounded answer environment. Request fields are only `source_files`, `geometry`, and `argv`; see `execution_request.schema.json`. The service resolves `@source/...`, `@geometry`, and `@output`; do not replace them with guessed host paths.

Your program must accept the frozen layout path and assigned output directory as the last two arguments, and save real outputs there. The program may start the other installed interpreter for a physical calculation. It still has to implement the electromagnetic model, boundary conditions, solve, topology and interpretation itself. All execution time and subprocess resources count toward the answer limit.

Preserve the returned execution metadata exactly as a JSON file below `/app/submission`, and retain the actual output directory. Reference that metadata file as `evidence.execution_receipt` and your actual sources as `evidence.program_source` in the existing `submission.json`; describe supplementary outputs in `report.md`. The returned metadata is an execution index. The host keeps its original authenticated receipt separately and verifies it independently; copying the metadata into a file does not certify software use. Do not guess a host receipt path. If you change the final geometry or source, register and execute that version. The stopped final submission is bound to the recorded execution independently. A source file, import/version probe, self-written log or receipt does not prove a successful scientific solve. Independent trusted physics verification remains separate.
