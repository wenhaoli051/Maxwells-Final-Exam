"""Trusted propagation of the submitted finite-energy field and equal-marginal control."""

import numpy as np


WINDOW=(.94,1.06)
MEDIA=((1.44,.014,24.),(1.78,.050,24.))
NX=512
PADDING=2048
DX=.25
Q_LIM=.930
FREQS=np.linspace(*WINDOW,161)
TEST_TIME=np.linspace(-70.,150.,2751)
PLANES=np.array([0.,12.,24.,36.,48.])


def index(frequency,n,dispersion):
    return n+dispersion*(frequency-1.)


def incident(at_meep,curve,*,direct=False):
    f=FREQS
    if (np.min(curve)<=0 or np.max(curve)>=Q_LIM or len(curve)!=len(f)
            or not np.isfinite(curve).all()):
        raise ValueError("Infeasible one-sign chirp")
    g=at_meep["refined"]
    tabf=np.asarray(g["frequencies"])
    tab=np.asarray(g["t_complex"])[:,g["orders"].index(1)]
    y=np.sqrt(1.-1./(at_meep["period"]*f)**2)
    am=np.sqrt(y)*(np.interp(f,tabf,tab[:,0])+1j*np.interp(f,tabf,tab[:,1]))
    pulse=np.exp(-.5*((f-1)/.026)**2)
    xin=(np.arange(NX)-NX//2)*DX
    grid=np.fft.fftshift(np.fft.fftfreq(PADDING,DX))
    use=abs(grid)<=Q_LIM
    q=grid[use]
    pixel=np.exp(-.5*(xin/23.)**2)
    pixel/=np.sqrt(DX*np.sum(pixel**2))
    code=np.rint(256*(xin[None,:]*curve[:,None] % 1.)).astype(int)%256
    panel=pixel[None,:]*np.exp(2j*np.pi*code/256)
    if direct:
        aq=DX*(panel@np.exp(-2j*np.pi*xin[:,None]*q[None,:]))
    else:
        pad=np.zeros((len(f),PADDING),complex)
        start=(PADDING-NX)//2
        pad[:,start:start+NX]=panel
        aq=(DX*np.fft.fftshift(np.fft.fft(np.fft.ifftshift(pad,axes=-1),axis=-1),axes=-1))[:,use]
    # Piecewise constant field on each pixel gives the sinc factor. The fixed stop
    # rejects spectral power outside the common propagating window.
    u=pulse[:,None]*am[:,None]*aq*np.sinc(q[None,:]*DX)
    return q,u,np.angle(am),pulse,code


def separate(intensity_spectrum,common_phase):
    j=np.abs(intensity_spectrum)**2
    total=np.sum(j)
    marginal_f=j.sum(axis=1)
    marginal_q=j.sum(axis=0)
    p=np.sqrt(marginal_f[:,None]*marginal_q[None,:]/total)
    inc=p*np.exp(1j*common_phase[:,None])
    control=np.abs(inc)**2
    errors={"source_energy_rel":float(abs(control.sum()-total)/total),
            "frequency_marginal_rel":float(np.linalg.norm(control.sum(1)-marginal_f)/np.linalg.norm(marginal_f)),
            "spatial_marginal_rel":float(np.linalg.norm(control.sum(0)-marginal_q)/np.linalg.norm(marginal_q))}
    return inc,errors


def waveform_density(record):
    mag=np.abs(record)**2
    idx=int(np.argmax(mag))
    if idx in (0,len(mag)-1):
        raise ValueError("Peak falls outside fixed observation window")
    neighbor=mag[idx-1:idx+2]
    d=2*(neighbor[0]-2*neighbor[1]+neighbor[2])
    fraction=(neighbor[0]-neighbor[2])/d if d!=0 and abs((neighbor[0]-neighbor[2])/d)<=.5 else 0.
    t=TEST_TIME[idx]+fraction*(TEST_TIME[1]-TEST_TIME[0])
    cut=mag[idx]/2.
    def crossing(i,j):
        if mag[j]==mag[i]:
            raise ValueError("No resolved half-maximum crossing")
        return TEST_TIME[i]+(TEST_TIME[j]-TEST_TIME[i])*(cut-mag[i])/(mag[j]-mag[i])
    left=next((i for i in range(idx-1,-1,-1) if mag[i]<cut),None)
    right=next((j for j in range(idx+1,len(mag)) if mag[j]<cut),None)
    if left is None or right is None:
        raise ValueError("Unresolved pulse width")
    return float(t),float(crossing(right-1,right)-crossing(left,left+1)),float(mag[idx])


def propagate(q,u,pulse,planes=PLANES):
    f=FREQS[:,None]
    q=q[None,:]
    kz0=np.sqrt(f*f-q*q)
    ky=[np.sqrt((index(f,n,d)*f)**2-q*q) for n,d,_ in MEDIA]
    fr=[2*kz0/(kz0+ky[0]),2*ky[0]/(ky[0]+ky[1])]
    df=float(FREQS[1]-FREQS[0])
    dq=float(1./(PADDING*DX))
    # u is a power-normalized angular amplitude. Project onto E at z=0 first.
    spatial=u/np.sqrt(kz0/f)
    transform=np.exp(-2j*np.pi*(FREQS[None,:]-1)*TEST_TIME[:,None])*df
    original=df*np.sum(abs(pulse)**2)
    measures=[]
    pulse_rows=[]
    for z in planes:
        if z==0:
            e=spatial
            at=kz0
        elif z<=MEDIA[0][2]:
            e=spatial*fr[0]*np.exp(2j*np.pi*ky[0]*z)
            at=ky[0]
        elif z<=sum(row[-1] for row in MEDIA):
            e=spatial*fr[0]*fr[1]*np.exp(2j*np.pi*(ky[0]*MEDIA[0][2]+ky[1]*(z-MEDIA[0][2])))
            at=ky[1]
        else:
            raise ValueError("Unexpected observation plane.")
        axis_field=transform@(e.sum(1)*dq)
        peak,width,peak_power=waveform_density(axis_field)
        power=float(df*dq*np.sum(np.abs(e)**2*at/f)/original)
        measures.append({"plane":float(z),"peak":peak,"FWHM":width,
                         "peak_intensity":peak_power,"incident_input_energy_fraction":power})
        pulse_rows.append(axis_field)
    return measures,np.array(pulse_rows)


def track(rows):
    axis=[r["peak"] for r in rows]
    return {"slab1_peak_delay":axis[2]-axis[0],"slab2_peak_delay":axis[4]-axis[2],
            "total_peak_delay":axis[4]-axis[0],"FWHM_ratio":rows[4]["FWHM"]/rows[0]["FWHM"],
            "throughput_relative_before_grating":rows[4]["incident_input_energy_fraction"]}


