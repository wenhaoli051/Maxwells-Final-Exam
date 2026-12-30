"""Trusted private numerical instrument; never installed in the replay jail."""
import time
from collections import defaultdict
from _graded_cf4 import CF4Instrument
from optics_math import MUELLER_WEIGHTS


class CountedBudget:
    def __init__(self, max_predictions=64, wall_seconds=2400):
        self.started = time.monotonic(); self.max_predictions = max_predictions
        self.wall_seconds = wall_seconds; self.counters = defaultdict(int)

    def check(self):
        if time.monotonic()-self.started >= self.wall_seconds:
            raise RuntimeError('Trusted forward wall budget exhausted')

    def prediction(self, purpose):
        self.check()
        if self.counters['logical_predictions'] >= self.max_predictions:
            raise RuntimeError('Trusted predeclared forward budget exhausted')
        self.counters['logical_predictions'] += 1
        self.counters['prediction_'+purpose] += 1


def instrument(max_predictions=64, wall_seconds=2400):
    budget = CountedBudget(max_predictions, wall_seconds)
    return CF4Instrument(budget, MUELLER_WEIGHTS), budget
