# Task 33 · Recommission a graded dual-domain photodetector
Only an old bench scan remains from a two-colour detector line. Infer its stack. Each new wafer undergoes a differential process drift. Choose exactly one local spectral exposure, submit one physical model of that wafer, and set a two-plate illuminator that works at both edges. The independent lab will use your single model at locations and angles revealed only after submission.

## Process
Synthetic optics. Vacuum nm, degrees, exp(-i omega t), fixed right-handed +z from air to semi-infinite glass G. Planar, reciprocal, nonmagnetic. The same base stack of 16 films is shared by all wafers. Its sequence was lost, X is nearer to air than Y. Stock names and ranges describe pre-transfer thicknesses.

| Stock | Count | Thickness range | Function |
|---|---:|---:|---|
| B | 3 | 185 to 375 | positive uniaxial dielectric |
| C | 2 | 180 to 300 | negative uniaxial dielectric |
| H | 3 | 60 to 155 | isotropic dielectric |
| L | 4 | 80 to 245 | isotropic dielectric |
| M | 2 | 12 to 28 | isotropic lossy contact |
| X | 1 | 105 to 165 | uniaxial short-wave junction |
| Y | 1 | 155 to 210 | uniaxial long-wave junction |


Use dispersion.py for the exact reference dispersion, including in the old scans. Each signed spot coordinate x in [-1,1] covers two laterally separate domains. Average intensities incoherently with weights 0.57+0.30x and 0.43-0.30x. Each domain is coherent through depth.
Represent a film by [stock,d] for isotropic and [stock,d,beta,psi,sweep,offset] for uniaxial. Each uniaxial film consists of six equal homogeneous slices. In domain b=0 or 1 at slice midpoint f=(j+0.5)/6-0.5, j=0..5, the principal axis has polar angle beta+4b+6f and azimuth psi+rotation+b*offset+(1-2b)*sweep*f. beta in [32.5,81.5], |sweep|<=120, |offset|<=80, |psi|<=720. After transfer multiply the thickness of each film i=0..15 (air first) by 1+(1-2b)*(g0+g1*(2i/15-1)). Each new wafer has its own triple (g0,g1,rotation) within ±(0.035,0.025,5). Pre-transfer all three are zero.

## Polarization convention

Tilt is measured from the inward normal in the incident medium. Bearing phi is the azimuth of the transverse wavevector from +x toward +y in the fixed sample frame, including for glass incidence. Let u = (cos phi, sin phi, 0). In each propagating beam use unit electric basis vectors

    s = (-sin phi, cos phi, 0)
    p = cos(theta) u - sigma sin(theta) zhat

where theta is that beam's angle to its nearest normal and sigma is the sign of its z propagation direction. Jones coordinates always follow the order (s,p). Launch angle a and phase d denote (cos a, exp(i d) sin a). An ideal analyzer passes the squared magnitude of the Hermitian projection onto its unit Jones vector. Include normal power-flux factors for all transmitted powers.

## Surviving measurements

scans.csv consists of air-side settings on an older bench. Each row gives nominal vacuum wavelength, tilt, bearing, linear launch angle and linear transmission analyzer angle. R_total is total reflected power and T_selected is transmitted power after the analyzer, both divided by incident power. The two readings have independent additive noise of about 0.00045 RMS. Encoder, wavelength and polarizer offsets are smooth and repeatable. The wavelength error is below 4 nm. Angle errors and residual relative phases of nominally linear states are below 3 degrees each. No calibration records survive.


Here scans.csv includes spot; the old bench measured the pre-transfer stack. All new settings are absolute and calibrated.

## One local measurement, then delivery
Stage choose receives {"stage":"choose","recipe":{"bands":[w1,w2,w3,w4],"spots":[-0.88,0.93]}}. Return one JSON object with six numbers spot, nm, tilt, bearing, launch, phase, in [-1,1], [530,910], [8,68], [0,360], [0,90], [-180,180] respectively. The air-side exposure on this wafer returns rows at nm + 21k for k=-2 through 2 in increasing order. Each row contains total reflectance and transmitted power through a (45,90) analyzer, independent Gaussian reading noise SD 0.000045. No other measurements.
Stage fit receives stage, recipe, probe (your object), reading (the 5 by 2 array). Return layers (16 arrays in deposition order from air), g0, g1, rotation and integers bearing, hwp, qwp. check.py supplies schema checks. Probe design and fitting must run without persistent files.
For 24 air and 24 glass random validation settings at unannounced spots (490–985 nm, tilt 12–71 air or 12–47 glass, arbitrary bearing, launch and phase), the verifier propagates your model. Each row must jointly match total R,T, absorbed fractions in X and Y and transmitted fraction through a (45,90) analyzer within 0.007 absolute, and |Ez|² at the start of slice j=3 in X (inside that slice, unit incident electric amplitude) within 0.0006 + 8.5% of truth. At least 44/48 complete rows required. Physically equivalent reconstructions welcome.
For the design, launch pure s from air through ideal HWP then QWP with delays 540*700/nm and 450*700/nm degrees respectively. Plate axis a is (cos a,sin a); orthogonal component gets exp(+i delay). Choose bearing 0..345 step 15, hwp and qwp 0..175 step 5. Each plate independently misaligned by ±2 degrees (four corners). For the first pair of wavelengths average X absorption minus 0.65 times Y absorption. For the second pair exchange X and Y. Maximize the worst of these two averages across both spots, tilt 26 and 59, and all alignment corners. Actual wafer performance must be within 0.001 of the exact grid maximum.


## Replay contract
Write only the self-contained /app/output/solve.py (at most 256 KiB). It will be called in a fresh directory each time as python solve.py in.json out.json using the two actual paths passed in sys.argv. Write a finite JSON object to the second path. Relative paths in this description refer to /app/input/ during development. No access to that directory, persistent files, other invocations, network, tests or feedback during replay. Embed your identified model in the program. Python 3.12, NumPy and SciPy, single process, single thread, 2 GiB address space, 60 s per call, 2 MiB per reply. All 12 trials must pass. Total verifier budget 1800 s. Private evaluator runs the physical computations itself.
