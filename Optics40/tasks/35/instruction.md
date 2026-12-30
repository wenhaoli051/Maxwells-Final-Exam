# Task 35 · Continuous zoom with a fixed detector

Design an electrowetting relay and a single continuously controlled image-restoration operator for a microscope. The objective has already produced a real intermediate image. The object and sensor of the relay cannot move. Achieve signed relay magnification −m for every 0.65≤m≤1.55. Resolve low-contrast detail in two orientations over the full field and visible spectrum without trading it for excessive noise enhancement, chromatic image displacement or strong ringing.

## Fabrication drawing

Use mm. The object is at z=0. A stop of radius 1.55 is at z=28. Four centred optical groups occupy the following axial bays, in the order of propagation. Choose the front vertex of each group anywhere in its interval. Each group contains two materials separated by one spherical interface. Choose the order of the two materials in each group independently. Thicknesses refer to positions in the group, irrespective of material order. All gaps contain air of index one.

    Front vertex       Materials     Thicknesses     Clear radius
    [29.6,31.2]        C and F        4, 2            4
    [37.8,51.0]        O and W        3, 3            5
    [67.0,80.2]        O and W        3, 3            5
    [86.8,88.4]        C and F        2, 4            4

Sensor z=124. Positive curvature places the sphere centre to the right. The exterior liquid cell windows are plane. Choose all six glass curvatures independently within ±0.10 mm⁻¹ and both internal fluid curvatures within ±0.13 mm⁻¹. Each fluid curvature is a degree-at-most-six polynomial of t=(m−1.10)/0.45, including its bias. Both are perturbed independently by up to 0.00008 mm⁻¹. At every radius within each element the material thickness must exceed 0.42. Neighbouring elements must have positive clearance. No ray may be lost.

    λ (nm)        486.1    587.6    656.3
    crown C       1.52238  1.51680  1.51432
    flint F       1.63208  1.62004  1.61503
    oil O         1.5488   1.5410   1.5376
    aqueous W     1.3418   1.3360   1.3334

## Measurement

Illuminate from object points (0,h,0), 0≤h≤0.92. Use RayOptics. Sample the pupil at (1.55i/8,1.55j/8,28) with i²+j²≤64 in increasing j then i. For each ray record the coordinate of intersection with the sensor and the optical length to its last refracting surface plus the index-one distance from that hit to (0,−mh,124). Subtract the on-axis pupil sample of this latter optical length separately per wavelength, field and setting.

Use the following scalar incoherent test instrument. The normalized pupil is a uniform disk at those samples, phase +2π times this path difference divided by wavelength. For each colour the transfer at integer shift s is the sum of P(u+s) P(u)* over pupil pixels divided by the full pixel count, with zeros outside the pupil. The instrument works at fixed normalized frequency per colour. Order shifts as (k,0) then (0,k), k=1,…,8 within each orientation. Report the three colour transfers and their weighted mixture with weights (0.25,0.50,0.25). Evaluate geometrical ray error relative to the ideal image point, with no recentring or refocusing. Evaluate modulation and correction on the common normalized frequency grid.

A restoration filter multiplies these mixture samples by a complex gain for each shift. Its coefficients are global over the field and zoom. Write the gain as a polynomial in t and q=h/0.92 of degrees at most 5 and 4 respectively. Minimize worst residual complex contrast error against the unaberrated disk at every shift, with low peak and RMS gain. The same coefficients must survive control drift. The combined image error, weakest uncorrected transfer and noise amplification are tested at the nominal settings and unseen combinations of field, zoom and both drive errors.

## Files

Use answer.npz. Give front[4] in mm and flip[4] equal to 0 for the material order listed above or 1 for the reverse order. Curvatures glass[6] follow z order. liquid[2,7] lists coefficients in increasing powers. filter[16,6,5] gives gain coefficients in increasing t and q powers. The public settings are m=(.65,.875,1.10,1.325,1.55), h=(0,.31,.65,.92), no drive error. Let B=(5,4,3) order zoom, height and wavelength. Supply hits[B,197,12,3] in global coordinates, sensor[B,197,2], opd[B,197] in µm, otf[B,16] and corrected[5,4,16] after filtering. Store complex floating point for filter, otf and corrected, integer for flip, real floating point otherwise. Explain aberration control, zoom, the reconstruction and validity of the physical approximations in report.md.

## Execution and hand-in

Use RayOptics for the required physical calculations. The installed environment provides Optiland 0.6.3 and RayOptics 0.9.10 in /opt/q14/bin/python3. The default python3 is /opt/q14/bin/python3. The environment is offline. Write your own modeling and simulation code. Keep the actual simulation inputs, raw numerical outputs and the commands needed to reproduce them with your submission. The evaluation includes a software and reproducibility audit.

Read any supplied data in /app/public. Save all files under /app/submission. The reproduction command is python3 run.py from that directory. Do not depend on files elsewhere in your workspace. You have at most 3 hours including calculations and tool calls. Save a complete candidate early. Before submitting, check that all required files exist, can be read and have the requested types, units and dimensions. Submit as soon as ready.
