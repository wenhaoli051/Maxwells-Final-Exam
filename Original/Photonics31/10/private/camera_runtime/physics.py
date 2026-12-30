import json
from pathlib import Path
import numpy as np
from scipy import fft, ndimage, optimize, signal, spatial, special

FIELDS = ("cx", "cy", "qx", "qy", "qxy", "bx", "by")

ROOT = Path(__file__).resolve().parent

CONFIG = json.loads((ROOT / "task/environment/public/optics.json").read_bytes())

def mask_parameters(mask):
    elements = mask.get("lenslets") if isinstance(mask, dict) else None
    if not isinstance(elements, list) or not CONFIG["fabrication"]["lenslets"][0] <= len(elements) <= CONFIG["fabrication"]["lenslets"][1]:
        raise ValueError("incorrect lenslet count")
    if any(not isinstance(p, dict) or set(p) != set(FIELDS) for p in elements):
        raise ValueError("missing or extra microlens prescription parameters")
    values = np.array([[p[name] for name in FIELDS] for p in elements], dtype=float)
    if not np.isfinite(values).all() or np.max(abs(values)) > 50 or np.max(np.linalg.norm(values[:, :2], axis=1)) >= 1:
        raise ValueError("lenslet location or parameter out of model bounds")
    return values

def relief(mask, n):
    data = mask_parameters(mask)
    axis = (np.arange(n) + .5 - n / 2) * 2 / n
    u, v = np.meshgrid(axis, axis)
    valid = u*u + v*v <= 1
    distance = np.stack([(u-cx)**2 + (v-cy)**2 for cx,cy in data[:, :2]])
    labels = distance.argmin(axis=0)
    cx, cy, qx, qy, qxy, bx, by = np.moveaxis(data[labels], -1, 0)
    x, y = u-cx, v-cy
    height = qx*x*x+qy*y*y+qxy*x*y+bx*x+by*y
    slopes = np.hypot(2*qx*x+qxy*y+bx, 2*qy*y+qxy*x+by) / CONFIG["pupil_radius_um"]
    return u, v, valid, labels, height, slopes

def fabrication(mask, n=192):
    params = mask_parameters(mask)
    _, _, valid, label, h, slopes = relief(mask, n)
    geometry = CONFIG["fabrication"]
    at = np.bincount(label[valid], minlength=len(params)) / np.count_nonzero(valid)
    max_seam = 0.
    for axis in (0, 1):
        s = np.moveaxis(valid, axis, 0)
        p = np.moveaxis(label, axis, 0)
        hh = np.moveaxis(h, axis, 0)
        seam = (p[1:] != p[:-1]) & s[1:] & s[:-1]
        max_seam = max(max_seam, float(np.max(abs(hh[1:]-hh[:-1])[seam], initial=0)))
    metrics = {"center_spacing": float(spatial.distance.pdist(params[:, :2]).min()),
               "minimum_area_fraction": float(at.min()), "height_span_um": float(np.ptp(h[valid])),
               "maximum_slope": float(slopes[valid].max()), "height_step_um": max_seam}
    checks = {"center_spacing": metrics["center_spacing"] >= geometry["min_normalized_center_spacing"],
              "area_fraction": metrics["minimum_area_fraction"] >= geometry["minimum_pupil_area_fraction"],
              "height_span": metrics["height_span_um"] <= geometry["height_span_um"],
              "maximum_slope": metrics["maximum_slope"] <= geometry["max_local_slope"],
              "height_step": max_seam <= geometry["height_step_at_seam_um"]}
    return metrics, checks

def psfs(mask, points, n, chunk=12):
    """Shifted FFT convention with explicit crop, detector integration and photon loss."""
    u, v, valid, _, h, _ = relief(mask, n)
    r2 = u*u+v*v
    na, wave = CONFIG["object_na"], CONFIG["wavelength_um"]
    # FFT padding by four resolves the registered half-pixel pitch.
    k = 4*n
    detector = CONFIG["detector_pixels"]
    sub = CONFIG["detector_subpixels_per_axis"]
    half = detector*sub//2
    defocus = (np.sqrt(1-na*na*r2)-1)/wave
    field0 = valid*np.exp(2j*np.pi*(CONFIG["mask_index"]-1)*h/wave)
    output = []
    points = np.asarray(points, dtype=float)
    for offset in range(0, len(points), chunk):
        x, y, z = points[offset:offset+chunk].T[:, :, None, None]
        parallel = x*u+y*v
        transverse = x*v-y*u
        phase = (na*parallel/wave + z*defocus
                 + CONFIG["off_axis_coma_waves_per_um"]*parallel*(3*r2-2)
                 + CONFIG["off_axis_astigmatism_waves_per_um2"]*(parallel**2-transverse**2))
        field = field0*np.exp(2j*np.pi*phase-CONFIG["vignetting_inverse_um2"]*parallel**2)
        spectrum = fft.fftshift(fft.fft2(field, s=(k,k), axes=(-2,-1), workers=1), axes=(-2,-1))
        crop = abs(spectrum[:, k//2-half:k//2+half,k//2-half:k//2+half])**2
        image = crop.reshape(-1, detector, sub, detector, sub).sum(axis=(2,4))
        output.append(image/(k*k*np.count_nonzero(valid)))
    return np.concatenate(output, axis=0)

def grid():
    lower, upper = CONFIG["field_um"]
    lateral = np.arange(lower, upper+.1, CONFIG["lateral_spacing_um"])
    return np.array([(x,y,z) for z in CONFIG["axial_um"] for y in lateral for x in lateral])

def deviance(image, prediction):
    return float(2*np.sum(special.xlogy(image, image/prediction)-image+prediction))
