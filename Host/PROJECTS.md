# Recording project execution for tasks 6 and 10

Both tasks require participants to write and run scientific software. Before solving begins, the evaluator starts the host recording service. Participants then run the commands below in the solver container. These commands require a working connection to the service. Follow the [suite guide](../README.md) to start the evaluation.

## Participant instructions

Place the geometry, project source and any required modules in `/app/submission`. Register the files you will actually run as described in the task's `EXECUTION.md`. The examples assume your main program, `driver.py`, accepts a geometry path and an output directory. The agent must develop the physical model and implement the simulation.

**Task 6** follows `/app/q01/public/EXECUTION.md`.

~~~sh
cd /app/submission
q01-python -B /app/q01/public/make_execution_request.py --root /app/submission \
  --source driver.py --geometry layout.json -- \
  /opt/em-suite/bin/em-fem-python -E -s -B @source/driver.py @geometry @output
run_student_code > execution_receipt.json
~~~

**Task 10** follows `/app/public/EXECUTION.md`. The main program must also call the appropriate solvers for the elastic and optical calculations.

~~~sh
cd /app/submission
/opt/em-suite/bin/em-fem-python -B /app/public/make_execution_request.py --root /app/submission \
  --source driver.py --geometry design.json -- \
  /opt/em-suite/bin/em-fdtd-python -E -s -B @source/driver.py @geometry @output
run_student_code > execution_receipt.json
~~~

For a project with multiple source files, add a `--source` argument for each additional file. The command-line tool and the MCP call to `run_student_code` with no arguments use the same host service. Choose either interface. Check `exit_code` and `output_relative_path` in the receipt. Save the outputs, source files, execution index and explanatory material required by the task. Whenever you change the design or source, register and run the updated version and retain the results of the last actual run. Tool execution counts toward the solver time limit.

## What the host verifies

- The evaluator specifies the container and image IDs. Before execution, the host checks resources, network access, mounts and permissions. It verifies the source files and geometry against the manifest, freezes them and runs them as an unprivileged user inside the original solver container. Participant code never runs directly on the host.
- The host independently records the command, process exit status, output summary and hashes of the source and geometry. Only the evaluator controls the original trial directory. Keep the records, verifier and Docker control interface inaccessible to the solver.
- Once the container stops and the submission is sealed, the host binds the execution records to the files captured at shutdown. Flag missing records and reject matches to modified files. The final artifacts alone cannot establish which numerical algorithm ran.
- Task 6 retains the original automated scientific criteria. For new trials, the temporary grading directory binds the snapshot collector digest to this suite's `snapshot.py`. Historical snapshots retain their previous binding. The scoring output records this change. The scientific code and tolerances remain unchanged.
- Task 10 scores 0 if the physics checks fail. If they pass and the project records match, the original verifier still requires expert review of actual Meep and NGSolve use. The status `method_review_pending` indicates an outstanding review. Successful imports, program execution and a clean exit are insufficient to establish compliance.

## Independent review of the method for task 10

Only an independent evaluator may perform these steps. Set `TRIAL` to the controlled trial directory that directly contains `trusted_project_open.json`, `trusted_submission_snapshot.json`, `trusted_student_execution_final.json`, `trusted_verifier_start.json` and `artifacts/submission/`. Substitute the actual path below. Preserve the original directory name, score, submission and evidence. Run from the suite root and write to a private directory outside both the trial and the suite.

~~~sh
umask 077
TRIAL=/path/to/your/private/run-10/sealed/ACTUAL_TRIAL_NAME
WORK=$(mktemp -d "$HOME/optics40-review.XXXXXXXX")
python3.12 -I -B Host/review_10.py --trial "$TRIAL" --draft "$WORK/review.json"
~~~

The template starts in the pending state, with no passing decision. Inspect the frozen source, design, raw physics outputs, and commands and logs in `trusted_student_execution/<execution-id>/`. Verify that the program ran on the final structure, performed the required finite-thickness optical simulation and forced elastic calculation, and included the specified reverse-drive, mesh and time-window checks. Limit the review to whether the method satisfies the original task. Preserve the independent physics result.

**Once the evidence supports a decision**, edit only these four fields in `review.json`.

| Field | Entry by the evaluator |
|---|---|
| `reviewer` | Reviewer identifier |
| `findings` | Nonempty array of strings describing the evidence and the reasoning behind the decision |
| `status` | `pass` for demonstrated compliance or `fail` for demonstrated noncompliance |
| `required_Meep_and_NGSolve_calculations` | Corresponding JSON boolean, `true` or `false` |

Leave the review pending if the evidence is inconclusive. After review, export the complete evidence and run the original program for a fresh independent calculation. This step repeats the physics scoring without calling a model.

~~~sh
python3.12 -I -B Host/review_10.py --trial "$TRIAL" \
  --decision "$WORK/review.json" --out "$WORK/proofs"
python3.12 -I -B grade.py 10 --submission "$TRIAL/artifacts/submission" \
  --proofs "$WORK/proofs" --out "$WORK/score"
cat "$WORK/score/result.json"
~~~

The program checks only the linkage of records and consistency of the review file. The evaluator remains responsible for the judgment. Never treat participant-supplied host records, completed reviews or entire trial directories from external sources as trusted inputs.
