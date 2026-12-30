"""Candidate-only scalar Fresnel optics. No data generator, truth or inverse."""
import numpy as np
N=24
PITCH_UM=.38
LAMBDA0_UM=.532
BACKGROUND_N=1.33
LENGTH_UM=12.6
NA=.25
FREQ=np.fft.fftfreq(N)*N
Y,X=np.mgrid[:N,:N]
KY,KX=np.meshgrid(FREQ,FREQ,indexing='ij')
BASIS_FREQUENCIES=tuple((x,y) for y in range(-2,3) for x in range(-2,3) if x>0 or (x==0 and y>0))
_basis=[np.ones((N,N))]
for _x,_y in BASIS_FREQUENCIES:
    _phase=2*np.pi*(_x*X+_y*Y)/N
    _basis.extend([np.sqrt(2)*np.cos(_phase),np.sqrt(2)*np.sin(_phase)])
BASIS=np.asarray(_basis)
ACTIVE_MODES=((4,1),(1,3),(-1,2))
ACTIVE_PHASES=(0.,np.pi/2)
SCOUT_MODES=((0,0),(1,0),(0,1))
HELD_REQUESTS=(((0,0),(-3,2),np.pi/5,.515),((0,0),(2,-3),4*np.pi/5,.550),((-4,0),None,0.,.532))

def decode(parameters):
    p=np.asarray(parameters,dtype=float)
    if p.shape!=(100,) or not np.isfinite(p).all():raise ValueError('Expected100finite real coefficients')
    phase=np.einsum('lc,cyx->lyx',p[:48].reshape(2,24),BASIS[1:])
    absorb=np.einsum('lc,cyx->lyx',p[48:98].reshape(2,25),BASIS)
    z=p[98:]
    if (np.max(abs(phase))>.45+1e-12 or absorb.min()<-1e-12 or absorb.max()>.15+1e-12
            or not(.945<=z[0]<z[1]<=9.555) or z[1]-z[0]<1.5):
        raise ValueError('Public sampled-field/depth constraints violated')
    return phase,absorb,z

def free(field,distance_um,wavelength_um):
    p=np.exp(-1j*np.pi*wavelength_um*distance_um/BACKGROUND_N*(FREQ/(N*PITCH_UM))**2)
    return np.fft.ifft2(np.fft.fft2(field,norm='ortho')*p[:,None]*p[None,:],norm='ortho')

def farfield(parameters,mode,wavelength_um=LAMBDA0_UM):
    """Fourier output for one unit-average-power integer plane wave."""
    phase,absorb,z=decode(parameters)
    q=np.asarray(mode)
    if q.shape!=(2,) or not np.isfinite(q).all() or np.any(q!=np.round(q)):
        raise ValueError('Periodic instrument input mode must be an integer pair')
    if not np.isfinite(wavelength_um) or wavelength_um<=0:raise ValueError('Positive finite wavelength required')
    screens=np.exp((LAMBDA0_UM/wavelength_um)*(-absorb+1j*phase))
    field=np.exp(2j*np.pi*(q[0]*X+q[1]*Y)/N);previous=0.
    for depth,screen in zip(z,screens):
        field=free(field,float(depth)-previous,wavelength_um)*screen;previous=float(depth)
    field=free(field,LENGTH_UM-previous,wavelength_um)
    return np.fft.fft2(field,norm='ortho')

def aperture(wavelength_um):
    radius=NA*BACKGROUND_N*N*PITCH_UM/wavelength_um
    return KX**2+KY**2<=radius**2+1e-12

def detector_pixels(wavelength_um=LAMBDA0_UM):
    mask=aperture(wavelength_um)
    return np.column_stack((KX[mask],KY[mask])).astype(int)

def measured_means(parameters):
    """Candidate3scout counts and6x101active counts, before Poisson sampling."""
    modes=((0,0),*ACTIVE_MODES,(1,0),(0,1))
    fields={q:farfield(parameters,q) for q in modes};mask=aperture(LAMBDA0_UM)
    scouts=[]
    for q in SCOUT_MODES:
        direct=(KX==q[0])&(KY==q[1])
        scouts.append(250000*float((abs(fields[q])**2/N**2)[direct][0]))
    frames=[]
    for q in ACTIVE_MODES:
        for phase in ACTIVE_PHASES:
            probability=abs((fields[(0,0)]+np.exp(1j*phase)*fields[q])/np.sqrt(2))**2/N**2
            frames.append(1500000*probability[mask])
    return np.asarray(scouts),np.asarray(frames)

def held_probabilities(parameters):
    """Candidate dark-field probabilities; absolute power,no image renormalization."""
    result=[]
    for first,second,phase,wavelength in HELD_REQUESTS:
        amplitude=farfield(parameters,first,wavelength)
        if second is not None:
            amplitude=(amplitude+np.exp(1j*phase)*farfield(parameters,second,wavelength))/np.sqrt(2)
        probability=abs(amplitude)**2/N**2
        mask=aperture(wavelength)&~((KX==first[0])&(KY==first[1]))
        if second is not None:mask&=~((KX==second[0])&(KY==second[1]))
        result.append(probability[mask])
    return result
