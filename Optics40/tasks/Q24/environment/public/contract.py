"""Public physical geometry and submission validation. This does not score designs."""

import json
import math
from pathlib import Path

SPEC = json.loads(Path(__file__).with_name('spec.json').read_bytes())
KEYS = {'schema', 'layers', 'pump_frequency', 'pole_frequencies', 'control_signs',
        'domain_amplitudes_right', 'harmonic_power'}


def real(value, lower, upper, label):
    if type(value) not in (float, int) or not lower <= value <= upper or not math.isfinite(value):
        raise ValueError(label)
    return float(value)


def pair(value, bound, label):
    if type(value) is not list or len(value) != 2:
        raise ValueError(label)
    return complex(*(real(x, -bound, bound, label) for x in value))


def parse(raw):
    design = json.loads(raw)
    if type(design) is not dict or set(design) != KEYS or design['schema'] != SPEC['schema']:
        raise ValueError('expected exact top-level keys and declared schema')
    rows = design['layers']
    if type(rows) is not list or not SPEC['allowed_layers'][0] <= len(rows) <= SPEC['allowed_layers'][1]:
        raise ValueError('layer count')
    layers = []
    for row in rows:
        if type(row) is not list or len(row) != 2 or type(row[0]) is not str or row[0] not in SPEC['material_indices']:
            raise ValueError('layer must be [material, width]')
        if layers and layers[-1][0] == row[0]:
            raise ValueError('merge adjacent equal layers')
        layers.append((row[0], real(row[1], *SPEC['width_range'], 'layer width')))
    if layers[0][0] == 'N' or layers[-1][0] == 'N':
        raise ValueError('outermost layers must be passive')
    active_widths = [w for name, w in layers if name == 'N']
    count = len(active_widths)
    if not SPEC['allowed_active_domains'][0] <= count <= SPEC['allowed_active_domains'][1]:
        raise ValueError('active domain count')
    real(sum(w for _, w in layers), *SPEC['stack_length_range'], 'stack length')
    real(sum(active_widths), *SPEC['active_length_range'], 'active length')
    driver = real(design['pump_frequency'], *SPEC['pump_range'], 'pump frequency')
    poles = design['pole_frequencies']
    if type(poles) is not list or len(poles) != 2:
        raise ValueError('two pole frequencies required')
    pole_values = [pair(p, 3.0, 'complex pole frequency') for p in poles]
    signs = design['control_signs']
    if type(signs) is not list or len(signs) != count or set(map(type, signs)) != {int} or set(signs) != {-1, 1}:
        raise ValueError('control_signs requires both integer signs')
    amps = design['domain_amplitudes_right']
    if type(amps) is not list or len(amps) != count:
        raise ValueError('one complex outgoing contribution per active layer')
    amplitudes = [pair(x, 1e5, 'domain amplitudes') for x in amps]
    power = design['harmonic_power']
    if type(power) is not dict or set(power) != {'right', 'left', 'control_right', 'control_left'}:
        raise ValueError('harmonic_power object')
    for name, value in power.items():
        real(value, 0.0, 1e10, f'harmonic power {name}')
    return layers, driver, pole_values, signs, amplitudes, power
