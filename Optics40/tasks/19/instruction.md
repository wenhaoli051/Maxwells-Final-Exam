# Task 19 · Design a broadband mode-selective three-core photonic lantern

## Physical objective

Merge three separate weakly guiding input cores into one few-mode glass guide through a finite monotonic taper. Choose the three core strengths and the longitudinal taper profile so that each input excites a different specified output analyser. Preserve power for any coherent combination of the three inputs. A successful design works across the stated wavelength band and can explain which modes exchange power in a deliberately shortened taper.

The research objective separates three questions. Do the instantaneous modes remain isolated? Does a complete field actually follow those modes over the available length? Can a coherent launch have higher loss than every individually launched port? You will need a propagation model to answer the second and third questions.

## Geometry and fixed conventions

Use micrometres throughout and an isotropic, lossless scalar weak-guidance model. This is a fused bundle enclosed by lower-index glass. The outer index is 1.436 and the fused jacket index is 1.444. At the untapered end the jacket is an ellipse with semi-axes 17.5(1+0.045) and 17.5(1-0.045). The three circular core centres in order 0,1,2 are (-6,-3.8), (6.4,-3.6) and (0.7,7). Choose each core radius in [1.50,2.25] and each core index in [1.453,1.478]. An isolated input core must satisfy V<2.405 at the shortest wavelength when referenced to the jacket. There are no other absorbing, active, etched or measured components.

The inverse taper ratio s scales the two jacket axes, all three core positions, and all three core radii. It decreases from 1 to 0.263. For t=z/L and q=alpha, its form is

    s(t) = exp(log(0.263) * log(1 + 2*q*t)/log(1 + 2*q))

with continuous limit s(t)=0.263^t at q=0. Choose q in [-0.24,0.48] and L between 5.2 and 7.8 mm. Your controlled short taper uses exactly the same cross sections and q, with length 1.6 mm. Study free-space wavelengths 1.31, 1.37 and 1.43. At the input the three trial anchors are exp(-|r-r_i|^2/[2*(1.3*r_core_i)^2]). Match the three core-guided modes to those anchors by total squared overlap and use a phase that makes each assigned overlap positive real. The output condition is exactly three bound spatial modes in this scalar polarization model, counted relative to the exterior glass light line. The LP01, LP11x and LP11y analysers are anchored to g, x*g and y*g, with g=exp(-0.5*((x/2.9)^2+(y/2.75)^2)). Project them into the physical guided subspace and use the orthonormal factor of that projection via polar decomposition. They have one fixed orientation and order for all candidates. This fixes the detection plane even if the two LP11 eigenmodes split or rotate.

## Required research steps

1. Derive the transverse Helmholtz eigenproblem and forward coupled-mode equations in an instantaneous moving basis, including the basis-derivative coupling. Explain how the gap, field evolution and axial logarithmic taper slope jointly control nonadiabatic transfer. Show how your procedure handles arbitrary eigenvector signs/phases and close modes. Just ordering the propagation constants at each section does not track modes.
2. Use **NGSolve** to calculate the eigenfields of actual dielectric cross sections along your proposed taper and at least one alternative. Identify the three intended input states, the LP-like output subspace and other channels that can accept power along the transition. Give an effective-index diagram versus s, together with field maps at the ends and around the most consequential exchange or close approach. Compare uneven core strengths against a symmetric or equal-core counterexample for your selectivity claim. Explain why the output mode count is necessary but provides no crosstalk result.
3. Propagate through the varying structure at both lengths. Include modes outside the three port modes or use independent full-field beam propagation, and check longitudinal and transverse convergence. Quantify which pathway changes under compression. Compute the complex 3 by 3 transfer matrix T from unit-power core launches to the physical output analysers, with output modes as rows. Fix one mapping of the three input ports to the three output analysers for the whole band. Compare assigned power, power outside the guided analyser subspace, and crosstalk. The long design should reduce the wrong guided-port fraction relative to the short control while sustaining high coherent-input throughput at both lengths. When using a finite box or a truncated modal bank, distinguish power not collected in the three ports from energy actually absorbed or represented as radiation. Identify approximations in the forward weak-guidance model.
4. Compute the guided power of the worst coherent input. Derive its relationship with the smallest singular value of T and give the corresponding complex input. Verify that particular state by propagation or an independent application of the actual operator at both lengths. Report modal-dependent loss from both extremal singular values. Column sums alone cannot certify the worst coherent state. The verifier independently excites your claimed worst states and evaluates your mapping and spectra on the physical structure.

## Simulator and deliverables

An installed NGSolve interpreter is at /opt/em-suite/bin/em-fem-python. NumPy and SciPy are available. For quick simulations /app/public/simulate.sh --design /app/submission/design.json --wavelength 1.37 --sections 17 runs physical cross-section eigenproblems and forward matching. An optional --out /tmp/modes.npz gives fields and complex transfer arrays. Treat the finite retained-mode matching result as a screened model. Demonstrate convergence before using its truncation loss as radiation. A stationary cross-section should preserve a launched eigenmode, which is a useful check before interpreting the shorter device or a large axial step. You may write your own solver driver or an additional propagation code. Call the protected mcp__trusted_physics.simulate tool with an empty argument object on the final saved design for the required record at 1.37. Repeat the call after changing its bytes. Actual NGSolve use on the final geometry is part of the binary score.

Save your candidate early. Write temporary files and rename them atomically. Submit these files under /app/submission:
- design.json has exactly schema="mode-selective-taper-v1", cores, alpha, long_length_um and mapping. The cores object has a 3-element radii_um array and a 3-element indices array in core order. Mapping is a permutation of "LP01", "LP11x", "LP11y", corresponding to input 0, 1 and 2.
- diagnostics.json has exactly schema="taper-propagation-v1" and at_1370_nm. The latter contains long and short. For each length give power_matrix (three rows in the stated analyser order and three columns in core order, entries |T|^2), worst_input (three [real,imaginary] pairs, unit norm in physical port order), min_singular_power and mdl_db.
- report.md describes the theoretical derivation, mode evolution, numerical comparisons, normalisation, physically meaningful controls and the science of the design. Include runnable code and compact plots. Keep complete large field arrays outside the submission directory unless a sample is required to illustrate your reasoning.

Run /app/public/check_submission.sh --checkpoint early to validate just the staged design. Run /app/public/check_submission.sh near the end to check the design, diagnostics and UTF-8 report together. The native reward is 1 when all the numerical and simulation-use gates pass, and 0 for a valid scored attempt that fails a gate.


## Numerical acceptance disclosure (2026-11-27)

The existing numerical limits are published in `/app/public/ACCEPTANCE.json`.
These distinguish physical device performance, mesh/refinement consistency,
and the accuracy of your reported predictions against independent replay.
All applicable checks must pass together; satisfying device performance alone
does not excuse an inconsistent reported spectrum, power or trajectory.
This disclosure does not change any numeric tolerance or the prescribed
experimental conditions. Required registered-solver evidence and the report
obligations above remain unchanged.
