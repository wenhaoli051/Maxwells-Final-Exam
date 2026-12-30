"""Dense-matrix propagation for independent held functional scoring."""
import numpy as np
import sheet_forward as public
N=public.N
U=np.exp(-2j*np.pi*public.FREQ[:,None]*np.arange(N)[None,:]/N)/np.sqrt(N)

def farfield(parameters,mode,wavelength_um):
    phase,absorb,z=public.decode(parameters)
    field=np.exp(2j*np.pi*(mode[0]*public.X+mode[1]*public.Y)/N)
    previous=0.
    for depth,screen in zip(z,np.exp((public.LAMBDA0_UM/wavelength_um)*(-absorb+1j*phase))):
        distance=float(depth)-previous
        h=np.exp(-1j*np.pi*wavelength_um*distance/public.BACKGROUND_N*(public.FREQ/(N*public.PITCH_UM))**2)
        matrix=U.conj().T@(h[:,None]*U)
        field=(matrix@field@matrix.T)*screen;previous=float(depth)
    h=np.exp(-1j*np.pi*wavelength_um*(public.LENGTH_UM-previous)/public.BACKGROUND_N*(public.FREQ/(N*public.PITCH_UM))**2)
    matrix=U.conj().T@(h[:,None]*U)
    return U@(matrix@field@matrix.T)@U.T

def held(parameters):
    result=[]
    for first,second,phase,wavelength in public.HELD_REQUESTS:
        amplitude=farfield(parameters,first,wavelength)
        if second is not None:
            amplitude=(amplitude+np.exp(1j*phase)*farfield(parameters,second,wavelength))/np.sqrt(2)
        probability=abs(amplitude)**2/N**2
        mask=public.aperture(wavelength)&~((public.KX==first[0])&(public.KY==first[1]))
        if second is not None:mask&=~((public.KX==second[0])&(public.KY==second[1]))
        result.append(probability[mask])
    return result
