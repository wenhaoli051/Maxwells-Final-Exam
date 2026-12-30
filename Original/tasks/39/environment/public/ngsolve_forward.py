"""Full-wave normal-incidence TE fields in a physically layered 2D mesh."""

import argparse
import json
from pathlib import Path

from netgen.meshing import Element1D, Element2D, Mesh as NetgenMesh, MeshPoint, Pnt
import ngsolve as ng
import numpy as np

from contract import SPEC, parse

PAD = SPEC['air_padding']
HEIGHT = SPEC['transverse_height']


def as_pair(value):
    value = complex(value)
    return [value.real, value.imag]


def build_mesh(layers, h):
    net = NetgenMesh(dim=2)
    segments = [('air_l', PAD)]
    segments.extend((f'{name}{i}', width) for i, (name, width) in enumerate(layers))
    segments.append(('air_r', PAD))
    materials = {name: net.AddRegion(name, dim=2) for name, _ in segments}
    boundaries = {name: net.AddRegion(name, dim=1) for name in ('left', 'right', 'symmetry')}
    ys = np.linspace(0, HEIGHT, int(np.ceil(HEIGHT / h)) + 1)

    def column(x):
        return [net.Add(MeshPoint(Pnt(float(x), float(y), 0))) for y in ys]

    def face(vertices, name):
        net.Add(Element1D(index=boundaries[name], vertices=vertices))

    start = -PAD
    previous = column(start)
    for bottom, top in zip(previous[:-1], previous[1:], strict=True):
        face([top, bottom], 'left')
    for name, width in segments:
        cells = int(np.ceil(width / h))
        for j in range(1, cells + 1):
            current = column(start + width * j / cells)
            for i in range(len(ys) - 1):
                a, b, c, d = previous[i], current[i], current[i+1], previous[i+1]
                net.Add(Element2D(index=materials[name], vertices=[a, b, c]))
                net.Add(Element2D(index=materials[name], vertices=[a, c, d]))
            face([previous[0], current[0]], 'symmetry')
            face([current[-1], previous[-1]], 'symmetry')
            previous = current
        start += width
    for bottom, top in zip(previous[:-1], previous[1:], strict=True):
        face([bottom, top], 'right')
    net.Compress()
    return ng.Mesh(net), segments[1:-1]


class Maxwell:
    """Outgoing exact air impedance for the invariant TE channel on both ports."""

    def __init__(self, layers, h=.039, order=5):
        ng.SetNumThreads(1)
        self.mesh, self.regions = build_mesh(layers, h)
        n = SPEC['material_indices']
        self.eps = self.mesh.MaterialCF({name: n[name[0]]**2 for name, _ in self.regions}, default=1)
        self.active = [name for name, _ in self.regions if name.startswith('N')]
        self.length = sum(width for _, width in layers)
        self.space = ng.H1(self.mesh, order=order, complex=True)
        self.free = self.space.FreeDofs()
        self.inverse = {}

    def solve(self, frequency, incidence=None, polarization=None):
        k = 2 * np.pi * frequency
        if frequency not in self.inverse:
            u, v = self.space.TnT()
            op = ng.BilinearForm(self.space)
            op += (ng.grad(u) * ng.grad(v) - k**2 * self.eps * u * v) * ng.dx
            op += -1j * k * u * v * ng.ds('left|right')
            op.Assemble()
            self.inverse[frequency] = op, op.mat.Inverse(self.free, inverse='umfpack')
        op, inverse = self.inverse[frequency]
        v = self.space.TestFunction()
        source = ng.LinearForm(self.space)
        if incidence:
            source += -2j * k * np.exp(-1j * k * PAD) * v * ng.ds(incidence)
        if polarization is not None:
            source += k**2 * polarization * v * ng.dx
        source.Assemble()
        solution = ng.GridFunction(self.space)
        solution.vec.data = inverse * source.vec
        error = source.vec.CreateVector()
        error.data = op.mat * solution.vec - source.vec
        residual = ng.Norm(error) / max(ng.Norm(source.vec), 1e-26)
        return solution, float(residual)

    def port(self, field, frequency, side, incident=False):
        trace = ng.Integrate(field, self.mesh, ng.BND, definedon=self.mesh.Boundaries(side), order=12) / HEIGHT
        phase = np.exp(-2j * np.pi * frequency * PAD)
        return (trace - (phase if incident else 0)) * phase

    def flux(self, field, frequency, side):
        gradient = ng.grad(field)
        direction, edge = (-1, 0) if side == 'left' else (1, self.length)
        points = [self.mesh(edge + direction * PAD * .57, float(y) * HEIGHT) for y in (.2, .5, .8)]
        return float(direction * np.mean([np.imag(np.conj(field(p)) * gradient(p)[0]) for p in points]) /
                     (2 * np.pi * frequency))

    def linear(self, frequency, side):
        field, residual = self.solve(frequency, incidence=side)
        other = 'right' if side == 'left' else 'left'
        reflected = self.port(field, frequency, side, incident=True)
        transmitted = self.port(field, frequency, other)
        return field, {'reflection': as_pair(reflected), 'transmission': as_pair(transmitted),
                       'energy_balance': float(abs(abs(reflected)**2 + abs(transmitted)**2 - 1)),
                       'residual': residual}

    def harmonic(self, frequency, pump, signs):
        tensor = self.mesh.MaterialCF(dict(zip(self.active, signs, strict=True)), default=0)
        polarization = .5 * tensor * pump**2
        field, residual = self.solve(2 * frequency, polarization=polarization)
        amplitudes = {side: self.port(field, 2 * frequency, side) for side in ('left', 'right')}
        outputs = {side: as_pair(value) for side, value in amplitudes.items()}
        outputs.update({f'{side}_flux': self.flux(field, 2 * frequency, side) for side in amplitudes})
        outputs['residual'] = residual
        return field, outputs

    def samples(self, field, count=9):
        start = 0.
        output = []
        for name, width in self.regions:
            coordinates = start + width * np.linspace(.02, .98, count)
            values = [as_pair(field(self.mesh(float(x), HEIGHT * .5))) for x in coordinates]
            output.append({'region': name, 'x': coordinates.tolist(), 'electric': values})
            start += width
        return output


def basic(layers, frequency, signs, h=.039, sample=False):
    model = Maxwell(layers, h=h)
    pump, linear_pump = model.linear(frequency, 'left')
    probe, linear_harmonic = model.linear(2 * frequency, 'right')
    _, harmonic = model.harmonic(frequency, pump, [1] * len(signs))
    _, control = model.harmonic(frequency, pump, signs)
    result = {'dofs': model.space.ndof, 'linear_pump': linear_pump, 'linear_harmonic': linear_harmonic,
              'harmonic': harmonic, 'control': control}
    if sample:
        result['sample_fields'] = {'pump': model.samples(pump), 'harmonic_right_probe': model.samples(probe)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('design', type=Path)
    parser.add_argument('--frequency', type=float)
    parser.add_argument('--samples', action='store_true')
    args = parser.parse_args()
    layers, submitted_frequency, _, signs, _, _ = parse(args.design.read_bytes())
    frequency = submitted_frequency if args.frequency is None else args.frequency
    if not .86 <= frequency <= 1.14:
        parser.error('frequency must be in [0.86, 1.14]')
    result = basic(layers, frequency, signs, sample=args.samples)
    result.update(solver='NGSolve', solver_version=str(ng.__version__), frequency=frequency)
    print(json.dumps(result, allow_nan=False))


if __name__ == '__main__':
    main()
