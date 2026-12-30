"""Validate the independent two-pole model submission."""

import json
import math
from pathlib import Path
import stat


def unpack(raw):
    def pairs(rows):
        obj = {}
        for k, v in rows:
            if k in obj:
                raise ValueError(f"Repeated field {k}")
            obj[k] = v
        return obj

    def bad_constant(value):
        raise ValueError(f"Nonfinite JSON literal {value}")

    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)


def regular(path, limit):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= limit:
        raise ValueError(f"Expected bounded regular file {path.name}")
    raw = path.read_bytes()
    if len(raw) != info.st_size:
        raise ValueError(f"File changed while reading {path.name}")
    return raw


def model_contract():
    return json.loads(Path(__file__).with_name("model_contract.json").read_bytes())


def finite(value, limit=1e6):
    if type(value) not in (float, int) or not math.isfinite(value) or abs(value) > limit:
        raise ValueError("Expected bounded finite number")
    return float(value)


def pair(value):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError("Expected complex number as [real, imaginary]")
    return complex(*(finite(x) for x in value))


def read_theory(raw, samples):
    doc = unpack(raw)
    if not isinstance(doc, dict) or set(doc) != {"schema", "local_sweep", "relative_rms_error", "power_peak_frequency"}:
        raise ValueError("Expected schema, local_sweep, relative_rms_error and power_peak_frequency")
    if doc["schema"] != "q24_two_pole_theory_v1" or not isinstance(doc["local_sweep"], list) or len(doc["local_sweep"]) != samples:
        raise ValueError("Unexpected local frequency-sweep count")
    for point in doc["local_sweep"]:
        if set(point) != {"frequency", "pole_prediction", "fem_right"}:
            raise ValueError("Each point needs frequency, pole_prediction and fem_right")
        finite(point["frequency"])
        pair(point["pole_prediction"])
        pair(point["fem_right"])
    if not 0 <= finite(doc["relative_rms_error"]) or not 0 < finite(doc["power_peak_frequency"]) < 10:
        raise ValueError("Invalid comparison or predicted peak")
    return doc


def grid(drive, pump_pole, offsets):
    return [float(drive + delta * abs(pump_pole.imag)) for delta in offsets]
