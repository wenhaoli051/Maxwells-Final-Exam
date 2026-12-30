# H08 · Does the star move, or only its light?

## Usage

Harbor 0.24.0, Docker Compose and the prepared image em-harbor-science:wave13-1219-r1. The environment directory and the instructions are public. Keep tests and solution private.

    harbor run -p h08-mass-frame-v7-s12 -a nop --max-retries 0
    harbor run -p h08-mass-frame-v7-s12 -a oracle --max-retries 0

## Background

A synthetic experiment with the instrument interface and constraints specified in instruction.md. Public tools use scipy.signal.

## Difficulty

Actions determine which measurements are available later. Expert time and author metadata are pending review.

## Reference solution

Reconstruct three unresolved photospheric flows from excitation ladders with uncertain strengths and recover the reflex orbit in the mass frame. The standalone program uses only the files available at each stage.

## Verification

Every submitted program runs from fresh input in a separate offline verifier. The instrument is simulated from private parameters and the submitted actions. The verifier evaluates the resulting numerical predictions and decisions using the rules in instruction.md. All 12 cases must pass in full (12/12). Expected rewards are 0 for nop and 1 for oracle.
