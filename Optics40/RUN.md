> For scientific scoring, run [setup.py and run.py](../README.md) from the parent directory. The `lab.py` commands on this page check the solver environment and let you practice submitting files.

# Running the public tasks

## 1. Prepare the host

We validated the package on Linux x86_64 with Python 3.12, Harbor 0.24.0, Docker Engine 29.10.1 and Docker Compose 5.8.0. You need a local Docker Engine, the Compose plugin and either zstd or libzstd.so.1. Allow at least 25 GB for extraction, image builds and temporary results. Large experiments need additional space. See [runtime information](RUNTIME.md) for third-party software and data terms.

- Activate your Harbor environment and check that `harbor --version`, `docker info` and `docker compose version` work. You can use a dedicated local Docker Engine. Keep all commands in the same Docker context.
- Store `Optics40_Public_Runtime_R2.tar` outside the repository. This scientific runtime archive is 1,638,430,720 bytes. Check the digest in [runtime.json](runtime.json). You can reproduce the historical statistics without this download.
- Preserve the original bytes and executable bits when cloning with Git. Disable line-ending conversion on Windows. If using a ZIP, extract it directly on Linux.

~~~bash
cd Optics40
python3.12 -B lab.py check
python3.12 -B install.py ../../Optics40_Public_Runtime_R2.tar
~~~

The installer checks the SHA-256 digests of the archive and its members, imports the public base images into the selected Docker Engine and checks the network isolation helper image against the local Harbor build manifest. It leaves your system Harbor installation intact. If an existing image with the same name has different contents, use a separate local Docker Engine. If the helper image version differs, use a standard Harbor 0.24.0 environment. Keep task networking disabled.

## 2. Test one task or the entire set

Continue in `Optics40/`. The first run builds the task's solver image locally without network access. Use a [catalogue](CATALOG.md) number from 1 to 40. This example uses task 25.

~~~bash
python3.12 -B lab.py smoke 25
python3.12 -B lab.py nop 25 --out ../optics40-trials
python3.12 -B lab.py demo 25 --out ../optics40-trials
~~~

| Command | Expected behavior |
|---|---|
| smoke | An unprivileged user accesses the task inputs, writes to the submission directory, loads the scientific dependencies and solves a small linear system. |
| nop | Harbor runs an empty agent. Expect `submission_present=0`. |
| demo | The bundled demonstration agent runs the [example](examples/probe.sh) in the container. Expect `artifacts/submission/example.json` and `submission_present=1`. |

The `scientific_score` field in `verifier/public_status.json` always remains null. The submission check looks only for a nonempty regular file in the output directory. It cannot assess correctness. The demonstration agent runs a fixed example without attempting the task. Each run gets its own trial directory.

If your host has sufficient CPU, RAM and storage, replace the task number with `all`. By default, tasks run sequentially.

~~~bash
python3.12 -B lab.py smoke all --jobs 2
python3.12 -B lab.py nop all --out ../empty-trials
python3.12 -B lab.py demo all --out ../demo-trials
~~~

## 3. Run your solver

Prepare a UTF-8 Bash script with LF line endings. The runner streams it to the isolated container over standard input. The container cannot see the local repository or neighboring files. You can create program files in the script using here-documents. The command `optics-python` selects the task's default scientific interpreter. For tasks with multiple tools, use the paths in the instructions. The example checks packaging only. Replace it with your own solver.

~~~bash
python3.12 -B lab.py run 25 --script examples/probe.sh --out ../25-example.tar
tar -tf ../25-example.tar
~~~

Choose an output file that does not yet exist. A direct local script run uses Docker with a 3-hour limit, 8 CPU cores, 16 GiB of RAM, no GPUs and no external network access. It exports the container's output directory as a TAR archive. Treat third-party submissions as untrusted data. Inspect archives before extraction and never run submitted code directly on the host.

| Task | Input | Output |
|---|---|---|
| 5, 8, 16, 18, 20, 34, 36, 40 | /app/input | /app/output |
| 6 | /app/q01/public | /app/submission |
| All others | /app/public | /app/submission |

## 4. Connect a Harbor agent

Build the solver image for the target task first. The example assumes you have installed an external agent. Set `AGENT` to its registered name or `module.path:ClassName` and `MODEL` to your model ID. Configure the provider, credentials, usage limits and logging policy on the host before starting. This example may incur charges.

~~~bash
python3.12 -B lab.py build 25
harbor trial start --path tasks/25 --agent "${AGENT:?set AGENT}" --model "${MODEL:?set MODEL}" --env docker --no-force-build --delete --trials-dir ../model-trials
~~~

The container has no network access. The external agent must communicate with the model from the host and interact with the task container through Harbor. Adapt agents that depend on online tool installation or direct API access inside the container. Keep credentials, results tables and the full repository out of the solver container. The agent or server must meter the standard allowance of 45 million combined input and output tokens. The public package supplies no live accounts, hosted relay or shared controller for paid models.

## 5. Scope of scientific evaluation

All 40 public solver environments can run locally. Some instructions describe dynamic conditions, interfaces or independent scoring steps in the full evaluation. For example, the separate grading area in this package uses the hidden devices for task 5, the camera replay for task 13 and the blind acquisition data for task 24. Another [17 tasks](../Original/Photonics31/PROOFS.md) require trusted records captured during execution. Tasks 6 and 10 specifically require project execution records. Practice outputs carry no such certification.

Use the lab to try solver environments, build code, save submissions and reproduce published statistics. For a formal evaluation, follow the task-specific procedure on a trusted host. A file-presence flag cannot establish a pass, and trusted execution records cannot be issued retroactively. See the [scoring guide](SCORING.md) and [evaluation protocol](PROTOCOL.md).
