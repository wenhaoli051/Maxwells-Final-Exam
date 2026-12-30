"""Reproduce the advertised scalar 1D cold-cavity Meep measurement."""

import numpy as np
import meep as mp


LENGTH_UM = 10.
LAYERS = 100
RES = 240
COURANT = .5
SOURCE_UM = -6.45
MONITORS_UM = (-5.70,-5.55,5.55)
FREQUENCY = np.linspace(1/.855,1/.795,241)
PROFILE_FREQUENCY = np.array([1/.839,1/.826,1/.810])
PROBE_UM = (-2.46,.17,2.21)


def dielectric_nodes(index):
    if index.shape!=(LAYERS,):
        raise ValueError('Expected 100 layers')
    points_per_layer = round(RES*LENGTH_UM/LAYERS)
    interior = np.repeat(index**2,points_per_layer)
    extended = np.r_[1.,interior,1.]
    return .5*(extended[:-1]+extended[1:])


def epsilon_function(index,nodes):
    def value(point):
        u = (float(point.z)+LENGTH_UM/2)*RES
        pos = round(u)
        if 0<=pos<len(nodes) and abs(u-pos)<1.e-8:
            return float(nodes[pos])
        if u<0 or u>=LENGTH_UM*RES:
            return 1.
        return float(index[int(u*LAYERS/(LENGTH_UM*RES))]**2)
    return value


def measure(index):
    """Return raw E and H fields, nominal installed Ex dielectric, and decay poles."""
    node = dielectric_nodes(index)
    center = float(FREQUENCY.mean())
    span = float(np.ptp(FREQUENCY))
    source = mp.Source(mp.GaussianSource(center,fwidth=1.50*span),mp.Ex,center=mp.Vector3(z=SOURCE_UM))
    sim = mp.Simulation(cell_size=mp.Vector3(0,0,17),dimensions=1,resolution=RES,sources=[source],
                        epsilon_func=epsilon_function(index,node),eps_averaging=False,
                        boundary_layers=[mp.PML(1.25)],Courant=COURANT)
    point_fields = [sim.add_dft_fields([mp.Ex,mp.Hy],FREQUENCY.tolist(),center=mp.Vector3(z=z),size=mp.Vector3())
                    for z in MONITORS_UM]
    interior = sim.add_dft_fields([mp.Ex],PROFILE_FREQUENCY.tolist(),center=mp.Vector3(),size=mp.Vector3(z=LENGTH_UM))
    fits = [mp.Harminv(mp.Ex,mp.Vector3(z=z),center,span) for z in PROBE_UM]
    sim.init_sim()
    try:
        z = np.arange(len(node))/RES-LENGTH_UM/2
        installed = 1/np.asarray([sim.structure.get_inveps(mp.Ex,mp.X,mp.vec(float(x)),0).real for x in z])
        error = float(np.max(abs(installed-node)))
        if error>1.e-8:
            raise ArithmeticError(f'Unexpected installed Ex constitutive array: {error:.3e}')
        sim.run(*(mp.after_sources(fit) for fit in fits),until_after_sources=1000)
        spectra = np.asarray([[[np.asarray(sim.get_dft_array(m,k,i)).reshape(-1)[0] for i in range(len(FREQUENCY))]
                               for k in (mp.Ex,mp.Hy)] for m in point_fields])
        cavity = np.asarray([np.asarray(sim.get_dft_array(interior,mp.Ex,i)).reshape(-1) for i in range(len(PROFILE_FREQUENCY))])
        positions = sim.get_array_metadata(dft_cell=interior)[2]
        poles = [[{'frequency_cycles_um':float(row.freq),'decay_cycles_um':float(row.decay),'Q':float(row.Q)}
                  for row in fit.modes if np.isfinite(row.Q) and row.Q>0 and row.decay<0] for fit in fits]
    finally:
        sim.reset_meep()
    return spectra,cavity,positions,installed,poles,error


def normalize(profile, blank):
    measured,fields,z,epsilon,poles,error = measure(profile)
    if blank.shape!=measured.shape or float(np.min(abs(blank)))<1.e-7:
        raise ArithmeticError('The common incident and transmitted vacuum fields are unresolved')
    reflected = (measured[:2]-blank[:2])/blank[:2]
    reflected[:,1] *= -1.
    transmit = measured[2]/blank[2]
    return {'frequency':FREQUENCY,'profile_frequency':PROFILE_FREQUENCY,'raw_Ex_Hy':measured,
            'blank_Ex_Hy':blank,'reflection_E_H':reflected,'transmission_E_H':transmit,'z':z,
            'Ex_profile':fields,'epsilon_Ex':epsilon,'index':profile},poles,error
