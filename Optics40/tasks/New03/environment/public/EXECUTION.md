# Running your own saved program

Save all actual program sources and `design.json` below `/app/submission`. The public helper below hashes files and creates a request. It does not construct geometry, run a solver or certify software use.

For example, if your own entry program is `driver.py` and your own auxiliary source is `analysis.py`, package their exact current bytes as follows:

```sh
/opt/em-suite/bin/em-fem-python -B /app/public/make_execution_request.py --root /app/submission --source driver.py --source analysis.py --geometry design.json -- /opt/em-suite/bin/em-fdtd-python -E -s -B @source/driver.py @geometry @output
```

Your program chooses how to interpret its two final arguments: the frozen design path and the assigned output directory. Use the fixed input files; create genuine scientific outputs in the assigned output directory. The entry interpreter is one of the installed software environments. Your own program may start the other interpreter to run its other physical calculation. Include all your program files in `source_files`, even if imported rather than used as the entry. General installed library sources need not be copied.

Call the registered `run_student_code` tool with an empty object. It reads `execution_request.json`, freezes the registered source files and design, and starts the saved command in a bounded environment. The fields are only `source_files`, `geometry`, and `argv`; see `execution_request.schema.json`. `@source/...`, `@geometry`, and `@output` are resolved by the execution service. Do not replace them with guessed host paths. An unchanged installation/import test is not evidence of solving the submitted optical or elastic structure.

Keep returned execution records and actual outputs, and register them in your evidence index. The deployment later binds execution to the stopped final design, source and artifact bytes. If you change the final geometry or scientific program, create a new request and execute that version. Do not fabricate a `solver_pass`, software-use count, or authenticated receipt. Execution evidence and independent scientific verification answer different questions.
