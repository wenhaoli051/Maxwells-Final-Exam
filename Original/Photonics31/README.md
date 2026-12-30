# Independent regrading of 25 specialized tasks

Use a trusted Linux host. Check the outer manifest, the submission directory of ordinary files after all writes have stopped, and the Docker images. Run the example from the parent directory of `Original`. Use a working directory outside both the task package and the submission.

~~~bash
python3.12 -I -B Original/Photonics31/replay.py 37 --submission /path/to/submission --out /path/to/new-dir --tasks Optics40/tasks
~~~

The program uses installed local images without pulling images or calling a model. By default it reads tests from `Original/tasks` and public inputs from `--tasks`. A run that fails because an original tool is missing must remain unscored. See `tasks.json` for each task's images, time limits and prerequisites. Accept records only from a trusted host. Exclude device nodes, links and files pointing outside the submission. First restore compressed assets in full at their original paths.

- Tasks 11, 14, 23, 26, 37 and 38 directly regrade the frozen numerical submission.
- Tasks 13 and 24 require the original optics images on Linux. The original isolation program runs submitted code in a separate offline container. The host reconstructs the five-frame camera experiment or four dual-comb observations. The solver sees only the frozen inputs required for each call. Task 13 retains only the original scenes, criteria, forward propagation and physical thresholds. Task 24 requires byte-identical public calibration data and four private observations. These tasks generate new offline replay records that cannot substitute for the original trial signatures.
- For the remaining 17 tasks, pass `--proofs` with the [evidence directory](PROOFS.md) saved by the trusted evaluator. Fifteen require `photonics-required-solver-use.json` plus any task-specific supplementary files. Tasks 6 and 10 require project execution records. Task 10 tracks method review separately. Missing records leave the score pending. Never substitute JSON from the submission, examples or fabricated receipts.
- Use `--image` only to test another locally installed compatible runtime. Use `--python` to select the grading container's Python interpreter. Both options affect only the outer layer. Except for the interpreter path, the original `test.sh` stays unchanged. The results record the image digest, match status and interpreter override. Internal replay images must still match exactly.
- Exit code 0 means a valid native score was obtained, including a score of 0. Exit code 2 means the score is unavailable. Check `result.json`, `stdout.txt`, `stderr.txt` and `logs/verifier`. The program computes the native score independently. Historical reviews, scores adopted for publication and missing-submission decisions do not modify the grader.
