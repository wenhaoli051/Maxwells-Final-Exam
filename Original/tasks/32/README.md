# Task 32 · Does the star move, or only its light?

## Usage

Run task 32 from the [benchmark root](../../../README.md#run-an-evaluation) with a self-contained solver script.

~~~bash
python3.12 -I -B run.py 32 --script /path/to/solve.sh --out ../trial-32
~~~

See [the task instructions](../../../Optics40/tasks/32/instruction.md) for the required submission.

## Background

A synthetic experiment with the instrument interface and constraints specified in instruction.md. Public tools use scipy.signal.

## Difficulty

Actions determine which measurements are available later. Expert time and author metadata are pending review.

## Reference solution

Reconstruct three unresolved photospheric flows from excitation ladders with uncertain strengths and recover the reflex orbit in the mass frame. The standalone program uses only the files available at each stage.

## Verification

Every submitted program runs from fresh input in a separate offline verifier. The instrument is simulated from private parameters and the submitted actions. The verifier evaluates the resulting numerical predictions and decisions using the rules in instruction.md. All 12 cases must pass in full (12/12). Expected rewards are 0 for nop and 1 for oracle.
