# Task 40 · Commission a continuous-wave frequency doubler with a floating electrode array

## Usage

Run task 40 from the [benchmark root](../../../README.md#run-an-evaluation) with a self-contained solver script.

~~~bash
python3.12 -I -B run.py 40 --script /path/to/solve.sh --out ../trial-40
~~~

See [the task instructions](../../../Optics40/tasks/40/instruction.md) for the required submission.

## Background

A synthetic experiment with the instrument interface and constraints specified in instruction.md. Public tools use scipy.linalg.

## Difficulty

Actions determine which measurements are available later. Expert time and author metadata are pending review.

## Reference solution

Design a full-rank codebook inside the zero-current row and column constraints. Tie the continuous-wave phase to the locked carrier and use another detuning to recover the cold-to-hot phase ramp, then co-design the permanent pattern and thermal recovery. The standalone program uses only the files available at each stage.

## Verification

Every submitted program runs from fresh input in a separate offline verifier. The instrument is simulated from private parameters and the submitted actions. The verifier evaluates the resulting numerical predictions and decisions using the rules in instruction.md. All 12 cases must pass in full (12/12). Expected rewards are 0 for nop and 1 for oracle.
