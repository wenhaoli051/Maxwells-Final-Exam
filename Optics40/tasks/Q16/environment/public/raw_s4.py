"""Run S4 for a bi-meta-atom cell and return Cartesian E and power data."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile
import time

import numpy as np


S4 = '/opt/em-suite/bin/em-s4'
N_IN = 1.45
N_PILLAR = 3.68 + .018j
ORDERS = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
FIRST_CENTER = (-.20, 0.)
LIMITS = ((.095, .195), (.043, .130), (-90., 90.), (.085, .195), (.043, .130),
          (-90., 90.), (.145, .285), (-.18, .18), (.46, .60), (.89, .99))
WAVELENGTHS = (.798, .808, .818)
INPUTS = {
    'H': (1., 0.), 'V': (0., 1.), 'D': (2**-.5, 2**-.5), 'A': (2**-.5, -2**-.5),
    'R': (2**-.5, -1j * 2**-.5), 'L': (2**-.5, 1j * 2**-.5),
}


def validate(geometry):
    if not isinstance(geometry, list) or len(geometry) != len(LIMITS):
        raise ValueError('Geometry must be a list of ten numbers')
    for value, (lo, hi) in zip(geometry, LIMITS, strict=True):
        if type(value) not in (float, int) or not math.isfinite(value) or not lo <= value <= hi:
            raise ValueError('Parameter outside the declared design range')
    a1, b1, _, a2, b2, _, x, y, _, pitch = geometry
    dist = min(math.hypot(x - FIRST_CENTER[0] + i, y + j)
               for i in (-1, 0, 1) for j in (-1, 0, 1))
    if a1 < b1 or a2 < b2 or pitch * (dist - a1 - a2) < .056:
        raise ValueError('Major-axis ordering or periodic conservative gap violated')
    return [float(value) for value in geometry]


def make_lua(geometry, wavelength, bias, requested, state_names, grid, near):
    a1, b1, theta1, a2, b2, theta2, x2, y2, height, pitch = geometry
    x1, y1 = FIRST_CENTER
    h = height / pitch
    normalized_bias = bias / pitch
    eps = N_PILLAR**2
    f = pitch / wavelength
    offset = .055
    lines = ['S=S4.NewSimulation()', 'S:SetLattice({1,0},{0,1})', f'S:SetNumG({requested})',
             'S:AddMaterial("air",{1,0})', f'S:AddMaterial("substrate",{{{N_IN**2:.17g},0}})',
             f'S:AddMaterial("pillar",{{{eps.real:.17g},{eps.imag:.17g}}})',
             'S:AddLayer("incident",0,"substrate")', f'S:AddLayer("pattern",{h:.17g},"air")']
    for x, y, a, b, theta in ((x1, y1, a1, b1, theta1), (x2, y2, a2, b2, theta2)):
        lines.append(f'S:SetLayerPatternEllipse("pattern","pillar",{{{x:.17g},{y:.17g}}},'
                     f'{theta:.17g},{{{a+normalized_bias:.17g},{b+normalized_bias:.17g}}})')
    lines.extend(['S:AddLayer("output",0.2,"air")', 'S:AddLayer("exit",0,"air")',
                  'S:UseLessMemory(true)', f'S:SetFrequency({f:.17g})', 'inputs={'])
    for key in state_names:
        x, y = INPUTS[key]
        lines.append(f'{{{abs(x):.17g},{np.angle(x,deg=True):.17g},{abs(y):.17g},{np.angle(y,deg=True):.17g}}},')
    lines.extend(['}', 'for i,q in ipairs(inputs) do',
                  ' S:SetExcitationPlanewave({0,0},{q[3],q[4]},{q[1],q[2]})',
                  ' assert(S:GetDiffractionOrder(0,0)==1)',
                  ' print(string.format("G %d %d",i,S:GetNumG()))',
                  f' for x=1,{grid} do for y=1,{grid} do',
                  f'  xr,yr,zr,xi,yi,zi=S:GetEField({{(x-1)/{grid},(y-1)/{grid},{h+offset:.17g}}})',
                  '  print(string.format("E %d %d %d %.17g %.17g %.17g %.17g %.17g %.17g",i,x,y,xr,xi,yr,yi,zr,zi))',
                  ' end end',
                  ' inc,refl=S:GetPowerFlux("incident",0)',
                  f' powers=S:GetPowerFluxByOrder("output",{offset:.17g})',
                  ' print(string.format("P %d %.17g %.17g",i,inc,refl))',
                  ' for j,g in ipairs(S:GetGList()) do',
                  '  print(string.format("T %d %d %d %.17g",i,g[1],g[2],powers[j][1]))',
                  ' end'])
    if near:
        # Point samples give a positive electric-field proxy even for lossy pillars.
        for pillar, (x, y, a, b, theta) in enumerate(((x1,y1,a1,b1,theta1),(x2,y2,a2,b2,theta2)), 1):
            a += normalized_bias
            b += normalized_bias
            c, s = math.cos(math.radians(theta)), math.sin(math.radians(theta))
            lines.append(' u=0')
            lines.append(' for iz=1,3 do for ir=1,4 do for ip=1,12 do')
            lines.append('  r=math.sqrt((ir-.5)/4); angle=2*math.pi*(ip-.5)/12')
            lines.append(f'  a={a:.17g}*r*math.cos(angle); b={b:.17g}*r*math.sin(angle)')
            lines.append(f'  xr,yr,zr,xi,yi,zi=S:GetEField({{{x:.17g}+({c:.17g})*a-({s:.17g})*b,'
                         f'{y:.17g}+({s:.17g})*a+({c:.17g})*b,iz*({h/4:.17g})}})')
            lines.append('  u=u+xr*xr+yr*yr+zr*zr+xi*xi+yi*yi+zi*zi')
            lines.append(' end end end')
            lines.append(f' print(string.format("U %d {pillar} %.17g",i,u/144))')
    lines.extend([' io.stdout:flush()', 'end', 'os.exit(0)'])
    return '\n'.join(lines) + '\n'


def simulate(geometry, wavelength, bias, requested, states=('H', 'V'), near=False):
    geometry = validate(geometry)
    if not .778 <= wavelength <= .838 or not -.006 <= bias <= .006:
        raise ValueError('Wavelength or etch offset outside the public diagnostic range')
    if not isinstance(requested, int) or not 29 <= requested <= 197:
        raise ValueError('Use a Fourier request between 29 and 197')
    if not states or len(set(states)) != len(states) or any(state not in INPUTS for state in states):
        raise ValueError('Use distinct supported excitation states')
    start = time.monotonic()
    grid = 2 * math.ceil(math.sqrt(requested)) + 2
    with tempfile.TemporaryDirectory(prefix='q16-s4-') as folder:
        lua = Path(folder) / 's4.lua'
        lua.write_text(make_lua(geometry, wavelength, bias, requested, states, grid, near), encoding='ascii')
        result = subprocess.run([S4, str(lua)], capture_output=True, text=True, timeout=90, check=False)
    if result.returncode:
        raise RuntimeError(f'S4 exit {result.returncode}: {result.stderr[-800:]}')
    shape = len(states)
    field = np.full((shape, grid, grid, 3), np.nan + 1j * np.nan)
    flux = np.full((shape, len(ORDERS)), np.nan)
    ports = np.full((shape, 2), np.nan)
    energy = np.full((shape, 2), np.nan)
    counts = set()
    for line in result.stdout.splitlines():
        tokens = line.split()
        if not tokens or tokens[0] not in ('G', 'E', 'P', 'T', 'U'):
            continue
        label, i = tokens[0], int(tokens[1]) - 1
        if label == 'G':
            counts.add(int(tokens[2]))
        elif label == 'E':
            x, y = int(tokens[2])-1, int(tokens[3])-1
            pairs = np.array(tokens[4:], dtype=float).reshape(3, 2)
            field[i, x, y] = pairs[:, 0] + 1j * pairs[:, 1]
        elif label == 'P':
            ports[i] = np.array(tokens[2:], dtype=float)
        elif label == 'T':
            order = int(tokens[2]), int(tokens[3])
            if order in ORDERS:
                flux[i, ORDERS.index(order)] = float(tokens[4])
        elif label == 'U':
            energy[i, int(tokens[2])-1] = float(tokens[3])
    if len(counts) != 1 or not all(np.isfinite(x).all() for x in (field, flux, ports)):
        raise RuntimeError('S4 produced incomplete basis, fields or fluxes')
    if near and not np.isfinite(energy).all():
        raise RuntimeError('S4 produced incomplete layer energies')
    Fourier = np.fft.fft2(field, axes=(1, 2)) / grid**2
    modes = np.stack([Fourier[:, m % grid, n % grid] for m, n in ORDERS], axis=1)
    return {'geometry': geometry, 'wavelength_um': wavelength, 'etch_um': bias,
            'requested_harmonics': requested, 'actual_harmonics': counts.pop(), 'states': list(states),
            'orders': [list(order) for order in ORDERS], 'plane_offset_over_pitch': .055,
            'cartesian_e_re_im': np.stack((modes.real, modes.imag), axis=-1).tolist(),
            'transmitted_power_raw': flux.tolist(), 'incident_forward_and_backward_power_raw': ports.tolist(),
            'pillar_mean_e2_raw': energy.tolist() if near else None,
            'elapsed_s': time.monotonic() - start}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geometry', type=float, nargs=10, required=True)
    parser.add_argument('--wavelength', type=float, default=.808)
    parser.add_argument('--etch', type=float, default=0.)
    parser.add_argument('--harmonics', type=int, default=97)
    parser.add_argument('--states', nargs='+', choices=INPUTS, default=['H', 'V'])
    parser.add_argument('--energy', action='store_true')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    row = simulate(args.geometry, args.wavelength, args.etch, args.harmonics, args.states, args.energy)
    result = json.dumps(row, allow_nan=False) + '\n'
    if args.out:
        args.out.write_text(result, encoding='utf-8')
    else:
        print(result, end='')


if __name__ == '__main__':
    main()
