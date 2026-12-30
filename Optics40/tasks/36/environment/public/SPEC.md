# Selective coherent readout of passive material memory

This is a controlled scalar spatial-Fourier development problem. The output is a runnable command-design program. The four fixed instances are author-calibrated for the shared functional error threshold below; a complete public-input-only cold reference is not established.

Time/frequency use carrier units,Omega=2*pi*f,exp(i*k*z-i*omega*t),n_b=1.6,epsilon_b=1.6^2. A specimen has unknown M in{2,3,4,5},positive passive Lorentz modes:sorted f_j in[1.8,4.5],separation>=.40,gamma_j in[.06,.30],chi_static in[2.5,4],w_j>=.05,sumw=1,F_j=chi_static*w_j*Omega_j^2. Four anonymous fixed specimens contain one of each order;no order/seed label is supplied. No secret parameter matching is scored.

H=|D-q*sum sqrt(F_j)*x_j|^2/(2*epsilon_b)+|B_field|^2/2+sum(|v_j|^2+Omega_j^2|x_j|^2)/2.
Closed dynamics:D_dot=-i*k*B_field,B_field_dot=-i*k*E,E=(D-q*S)/epsilon_b,x_dot=v,v_dot=q*sqrt(F)*E-Omega^2*x-gamma*v,tau*q_dot=u-q,tau=.0925,k=2*pi*1.6*1.35. q is real coupling,not phase. P=q*S. H_q=-Re(conj(E)*S),W_dot=H_q*q_dot,L_dot=sum gamma|v|^2. Complex-gradient convention uses real energy variation and no extra factor2.

## Supplied spectroscopy

`spectroscopy` has time,E_calibration,P_observed,noise_sigma,actuator. It is the original1201 real samples t=.01*l,l=0..1200,with q externally clamped1,x=v=0 at start,E_cal=sin(pi*t)^2*cos(2*pi*(1.3*t+1.75*t^2)) on[0,1],zero afterward. P_observed is raw material polarization plus independent absolute Gaussian noise sigma=.001. E has no noise. This is an externally imposed field experiment,not source-free Maxwell. Take canonical derivatives at fixed D before imposing E. The record contains no fitted parameters,held answers or kernel.

## Public preparation of two memory states

These are independent repeats,not the spectroscopy final state. Start D=B_field=x=v=0;external actuator clamps q=1 while preparing. Define on0..1:
phi=2*pi*(1.3*t+1.75*t^2),g_A=sin(pi*t)^2*cos(phi)/(6*pi),g_C=sin(pi*t)^2*sin(phi)/(6*pi),e_A=g_A',e_C=g_C'. Outside0..1,all g/e are0.

Only an electric source enforces E=e(t);B_field is never reset/clamped. Faraday gives B_field=-i*k*g(t),so both E and B return naturally to0 at t=1. D=epsilon_b*E+q*S throughout. The electric source is J_D=D_dot+i*k*B_field. Material follows x_dot=v,v_dot=q*sqrt(F)*E-Omega^2*x-gamma*v. Fromt=1to1.25,E=B=0 and external actuator linearly clamps q1to0. D=q*S then continuously reaches0. This ramp has zero H_q and electric-source power because E=0;material only damps. At1.25 release the external source/actuator;the actual states carry continuously into readout,whose clock is now0. No material or field reset is allowed. Subsequent q follows the known lag fromq=0.

`calorimetry` supplies three ideal normalized bath-heat observables Q_A,Q_C,Q_AC from independent preparations e_A,e_C,e_A+e_C. After each q0 field-free release,all remaining material energy eventually dissipates,so total future bath heat equals that release energy. This is a declared energy observation,not hidden oscillator coordinates. Energies are divided once byepsilon_b. The synthetic verifier generates the observables by this Hamiltonian identity;no infinite-time numerical integration is claimed.

Set G_AA=Q_A,G_CC=Q_C,G_AC=(Q_AC-Q_A-Q_C)/2,rho=G_AC/G_AA,s=G_CC-G_AC^2/G_AA. The bright preparation drive is e_A/sqrt(G_AA). The dark drive is(e_C-rho*e_A)/sqrt(s). Play each complete preparation afresh from zero material state,includingq ramp. Their release material states are energy-orthonormal,withD=B_field=q=0. Actual material states are not provided;infer or avoid inferring them using public data. Source energy and heat during preparation are not readout work.

## Fixed functional transfer

The same returned u is used in both readout repeats. Real standing states preserve realD,x,v and imaginaryB_field=-i*b. AtT=5 define r=(E/sqrt2,b/(sqrt2*n_b));its squared norm is normalized optical field energy. Let A be the real2x2 matrix with bright/dark r as columns. For real input coefficients c the terminal field is A*c. This contract covers real coherent superpositions,not arbitrary complex inputs.

theta=2*pi*1.35*(5-.50),beta=(cos(theta),sin(theta)),A_target=beta*[.5,0]. Equivalently bright a_±=(E±B_field/n_b)/2=.5*exp(∓i*theta)/sqrt2 and dark a_±=0. Nominal bright output energy is.25 of its initial material energy. Phase/sign are fixed;no output-dependent phase or time-shift alignment is performed. This is terminal available field energy,not an integral of|E(t)|^2 or emitted energy through an unmodeled port.

Pass requires||A-A_target||_2<=0.1911,where||.||_2 is the largest singular value over real coefficients. Thus every||c||=1 has field error<=0.1911;dark field energy<=0.03651921 and bright target amplitude lies within0.1911 of0.5. The nominal target gain0.5 is unchanged. This shared error limit is calibrated from independently recomputed legal author controls across the four fixed calibration specimens, rounded upward to four decimal places from the worst observed error. Only numerical repeatability and this public precision margin are used. These four specimens are calibration instances; their use does not demonstrate independent-instance generalization. No author control, hidden material or solution is supplied. A complete public-input-only cold reference remains incomplete; subsequent model trials are calibration validation, not formal task acceptance.

For every c the signed readout work is c^T*W*c,with the full symmetric2x2 W fromH_q*q_dot. Also require lambda_max(W)<=1e-4 and q(5)<1e-8. This means no coherent input receives significant net actuator energy;1e-4 is numerical protection. Checking only basis work diagonals is insufficient. Trusted scoring checks the complete identity A^T*A+M_T+L=G_initial+W,includingcross terms. Numerical/nonfinite/negative trusted energies,Gram or closure errors>1e-6 are verifier/fixture faults,not model score0.

The.5 gain/25% output is a candidate fixed development target,not a demonstrated feasible optimum or author reference. No exact permanent dark state is requested,only the stated terminal map.

## Program and resources

One self-contained/app/output/solve.py,at most262144bytes,invoked once per specimen as python solve.py REQUEST.json RESPONSE.json. Request keys exactly stage,spectroscopy,calorimetry,preparation_protocol,readout,known_actuator,case_label. stage is design;case_label is bookkeeping only. `preparation_protocol` states the above recipe;`readout` states frequency,T,off_time,beta,target_matrix,operator_error_limit,maximum_work_eigenvalue. Reply exactly{"knots":[...],"command":[...]}.

2..13 strictly increasing knots from0to2.5,amplitudes[0,1],zero endpoints,slew<=40,fluence sum(dt*(u0^2+u0*u1+u1^2)/3)<=.27. Command is linearly interpolated and remains0 after2.5;state evolves to5. No locked readout prefix:material is now prepared by the explicit source experiment above. Constraint comparison roundoff1e-9 is not extra resource margin.

Solve limit: 10,800 seconds, 8 CPUs, 16 GiB, 0 GPUs. Each isolated design has240wall/CPU seconds,2GiB,one process,BLAS1,no network/subprocess/IPC/private files. Independentgrade1200seconds. NumPy/SciPy and constants-only material_constants are available;no forward,fit,prepared-state or control API. Four specimens must all pass. There is no extra held-field prediction stage;two-input transfer replaces the old held objective. Any legal control method,including a fixed command without spectrum identification,passes by actual behavior. No algorithm or mechanism label is required.


Task 36 uses the scoring version recorded in interface_contract.json. Only the common operator-error tolerance changed from the original0.05 edition; all physical, control, signed-work, numerical, time and memory constraints are retained.
