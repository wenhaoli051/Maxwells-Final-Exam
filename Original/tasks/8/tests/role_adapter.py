"""Private algebraic role mapping only. Does not solve or certify a submitted field."""
import math

def roles(design):
    op=design['operating_point']; c=op['carrier_mode_id']; a=op['auxiliary_mode_id']
    if c==a or {c,a}!={'A','B'}: raise ValueError('two different actual mode identities required')
    sigma={'lower':-1,'upper':1}[op['auxiliary_sideband']]
    direction={'+x':1,'-x':-1}[op['nominal_transmission_direction']]
    q=float(design['acoustic']['signed_q_rad_per_um'])
    if not math.isfinite(q) or q==0:raise ValueError('finite nonzero nominal q required')
    return {'carrier':c,'auxiliary':a,'sigma':sigma,'nominal_transmission_sign':direction,'nominal_q_sign':1 if q>0 else -1}

def floquet_resonance_offsets(design):
    """Quasifrequency pole offsets at exact conditional auxiliary resonance."""
    r=roles(design); f=float(design['acoustic']['frequency_GHz']);s=r['sigma']
    return {'lower_offset_GHz':(s+1)*f,'upper_offset_GHz':(s-1)*f}

def physical_cases(design):
    r=roles(design);d=r['nominal_transmission_sign'];q=r['nominal_q_sign']
    return {'matched':[(d,q),(-d,-q)],'blocked':[(-d,q),(d,-q)],
            'no_drive':[(1,0),(-1,0)]}

def branch_frequencies_GHz(design,carrier_GHz):
    r=roles(design);f=float(design['acoustic']['frequency_GHz'])
    return {r['carrier']:carrier_GHz,r['auxiliary']:carrier_GHz+r['sigma']*f}

# No parity sorting, preferred q sign, field-phase fitting or geometric reconstruction occurs here.
