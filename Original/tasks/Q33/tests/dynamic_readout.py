"""Resolve autonomous and driven lines in a four-window Q33 fine-mesh trace."""

import math
from pathlib import Path

import numpy as np


def windowed_spectrum(time, field, omega_in, subtract_drive):
    gate=np.hanning(len(time))
    coherent=np.dot(gate,field*np.exp(1j*omega_in*time))/gate.sum()
    independent=field-coherent*np.exp(-1j*omega_in*time) if subtract_drive else field
    length=1 << (4*len(time)-1).bit_length()
    omega=np.fft.rfftfreq(length,np.median(np.diff(time)))*2*math.pi
    z=np.fft.ifft(independent*gate,n=length)[:len(omega)]*length/gate.sum()
    powers=abs(z)**2
    maxima=np.nonzero((powers[:-2]<powers[1:-1])&(powers[2:]<powers[1:-1]))[0]+1
    maxima=maxima[(omega[maxima]>18.)&(omega[maxima]<23.)]
    angular_resolution=float(2*math.pi/(time[-1]-time[0]))
    deduplication=max(.075,6*angular_resolution)
    if subtract_drive:
        maxima=maxima[abs(omega[maxima]-omega_in)>max(.022,4*angular_resolution)]
    maxima=maxima[np.argsort(powers[maxima])[-60:][::-1]]
    found=[]
    for m in maxima:
        if any(abs(omega[m]-o["omega"])<deduplication for o in found):
            continue
        ly=np.log(np.maximum(1e-80,powers[m-1:m+2]))
        den=ly[0]-2*ly[1]+ly[2]
        sub=.5*(ly[0]-ly[2])/den if abs(den)>1e-12 else 0.
        w=float(omega[m]+sub*(omega[1]-omega[0]))
        amplitude=np.dot(gate,independent*np.exp(1j*w*time))/gate.sum()
        found.append({"omega":w,"power":float(abs(amplitude)**2)})
        if len(found)==8:
            break
    return {"peaks":found,"resolution_rad_per_time":angular_resolution,
            "at_drive_complex":[float(coherent.real),float(coherent.imag)]}


def analyze(path, omega_in, drive_start, drive_ramp, stop):
    """Keep the FDTD high-transient and pre-drive decisions independent of fitted theory."""
    raw=np.loadtxt(Path(path),skiprows=1,delimiter=",")
    if raw.ndim!=2 or raw.shape[1]!=7 or not np.isfinite(raw).all():
        raise ValueError("malformed time-domain spectrum source")
    span=np.diff(raw[:,0])
    stride=float(np.median(span))
    if not np.allclose(span,stride,rtol=1e-5,atol=1e-8) or raw[-1,0]<stop-1.1*stride:
        raise ValueError("unsettled or malformed clock")
    if math.pi/stride<25:
        raise ValueError("frequency sampling aliases the optical band")
    out={}
    for kind,lo,hi in (
        ("free_window_1",.55*drive_start,.77*drive_start),
        ("free_window_2",.77*drive_start,.995*drive_start),
        ("late_window_1",max(.67*stop,drive_start+drive_ramp),.83*stop),
        ("late_window_2",.83*stop,stop),
    ):
        select=(raw[:,0]>=lo)&(raw[:,0]<hi)
        out[kind]=windowed_spectrum(raw[select,0],raw[select,1]+1j*raw[select,2],
                                    omega_in,kind.startswith("late"))
        out[kind]["window"]=[lo,hi]
    free=out["free_window_2"]["peaks"]
    floor=max(1e-4,.005*sum(p["power"] for p in free[:2]))
    for kind,row in out.items():
        row["power_resolved"]=sorted([q for q in row["peaks"] if q["power"]>=floor],key=lambda p:p["omega"])
    return {"trace_last_time":float(raw[-1,0]),"sampling_interval":stride,
            "separation_floor_power":floor,"windows":out}
