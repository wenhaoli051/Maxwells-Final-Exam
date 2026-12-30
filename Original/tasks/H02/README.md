# H02 · Commission a continuous-wave frequency doubler with a floating electrode array

## Usage

Harbor 0.24.0, Docker Compose and the prepared image em-harbor-science:wave13-1219-r1. The environment directory and the instructions are public. Keep tests and solution private.

    harbor run -p h02-floating-doubler-v6-s12 -a nop --max-retries 0
    harbor run -p h02-floating-doubler-v6-s12 -a oracle --max-retries 0

## Background

A synthetic experiment with the instrument interface and constraints specified in instruction.md. Public tools use scipy.linalg.

## Difficulty

Actions determine which measurements are available later. Expert time and author metadata are pending review.

## Reference solution

Design a full-rank codebook inside the zero-current row and column constraints. Tie the continuous-wave phase to the locked carrier and use another detuning to recover the cold-to-hot phase ramp, then co-design the permanent pattern and thermal recovery. The standalone program uses only the files available at each stage.

## Verification

Every submitted program runs from fresh input in a separate offline verifier. The instrument is simulated from private parameters and the submitted actions. The verifier evaluates the resulting numerical predictions and decisions using the rules in instruction.md. All 12 cases must pass in full (12/12). Expected rewards are 0 for nop and 1 for oracle.
