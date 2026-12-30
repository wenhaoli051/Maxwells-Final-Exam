# Task catalogue

Select a task number from 1 to 40 to read the instructions. The links in the **Inputs and tools** column lead to the public data, examples and tools for each task. Mount the input directory as read-only and write outputs to a separate writable directory.

Each run allows 3 hours, 8 CPUs, 16 GiB of memory, no GPUs and up to 45 million input and output tokens combined. The public tasks use the same solve limit. Each task retains its own time limits for individual tool calls and independent grading. A trusted evaluator verifies official runs. Local practice runs do not produce official receipts.

[Classification codes](results/dimensions.csv) · [Scoring criteria](SCORING.md) · [Results by task](results/by_task.csv) · [Mounts and software](inputs.json)

| No. | Task | Domain · Ability · Level · Skill | Inputs and tools | Main tools |
|---|---|---|---|---|
| [1](tasks/1/instruction.md) | Pulse delay compensation across two media | O1 · C · L3 · K4 | [Files](tasks/1/environment/public/) | Meep |
| [2](tasks/2/instruction.md) | Optical vortex trefoil formation with a finite aperture | O1 · C · L2 · K4 | [Files](tasks/2/environment/public/) | Meep |
| [3](tasks/3/instruction.md) | Reflected beam splitting and near fields in a lossless dielectric metagrating | O1 · C · L2 · K4 | [Files](tasks/3/environment/public/) | Meep |
| [4](tasks/4/instruction.md) | Broadband energy deposition in a disordered waveguide | O1 · C · L3 · K4 | [Files](tasks/4/environment/public/) | SciPy / SuperLU |
| [5](tasks/5/instruction.md) | Material-selective probing and safe pumping in a χ⁽³⁾ device | O2 · D · L2 · K3 | [Files](tasks/5/environment/public/) | NumPy / SciPy |
| [6](tasks/6/instruction.md) | Ideal Weyl points and their topological charges | O2 · B · L2 · K5 | [Files](tasks/6/environment/public/) | NGSolve / Netgen / Meep / MPB / S4 |
| [7](tasks/7/instruction.md) | Directional emission from a deformed dielectric microdisk | O2 · B · L2 · K3 | [Files](tasks/7/environment/public/) | NGSolve |
| [8](tasks/8/instruction.md) | Lithium niobate acousto-optic isolator | O3 · C · L2 · K4 | [Files](tasks/8/environment/public/) | Meep / NGSolve |
| [9](tasks/9/instruction.md) | Coherent reflectionless excitation of a four-port junction | O3 · B · L3 · K1 | [Files](tasks/9/environment/public/) | NumPy / SciPy |
| [10](tasks/10/instruction.md) | Single-shot 3D fluorescence imaging | O4 · A · L3 · K3 | [Files](tasks/10/environment/public/) | NumPy / SciPy |
| [11](tasks/11/instruction.md) | Laplacian spatial filtering with a photonic crystal | O4 · C · L2 · K4 | [Files](tasks/11/environment/public/) | RCWA |
| [12](tasks/12/instruction.md) | Wide-field achromatic triplet | O4 · C · L3 · K4 | [Files](tasks/12/environment/public/) | Optiland / RayOptics |
| [13](tasks/13/instruction.md) | Reconstruction of two unknown complex optical sheets | O4 · A · L3 · K3 | [Files](tasks/13/environment/public/) | NumPy / SciPy |
| [14](tasks/14/instruction.md) | Continuous rotation of stress axes through a coating | O5 · A · L3 · K3 | [Files](tasks/14/environment/public/) | NumPy / SciPy |
| [15](tasks/15/instruction.md) | Full-Stokes polarimetry with a dielectric diffraction cell | O5 · A · L3 · K3 | [Files](tasks/15/environment/public/) | S4 |
| [16](tasks/16/instruction.md) | Single-polarization core mode in a Dirac-vortex fiber | O6 · C · L2 · K4 | [Files](tasks/16/environment/public/) | Meep / NGSolve |
| [17](tasks/17/instruction.md) | Nonlinear fiber transmission of two data streams | O6 · E · L4 · K4 | [Files](tasks/17/environment/public/) | NumPy / SciPy |
| [18](tasks/18/instruction.md) | Distributed fiber strain sensing | O6 · A · L4 · K3 | [Files](tasks/18/environment/public/) | NumPy / SciPy |
| [19](tasks/19/instruction.md) | Mode-selective photonic lantern | O6 · C · L2 · K4 | [Files](tasks/19/environment/public/) | NGSolve |
| [20](tasks/20/instruction.md) | Broadband group delay compensation in a 12-mode fiber link | O6 · E · L4 · K4 | [Files](tasks/20/environment/public/) | NumPy / SciPy |
| [21](tasks/21/instruction.md) | Fundamental supermode selection in a semiconductor laser array | O7 · C · L3 · K4 | [Files](tasks/21/environment/public/) | Meep |
| [22](tasks/22/instruction.md) | Laser locking across multiple microring resonances | O7 · C · L3 · K4 | [Files](tasks/22/environment/public/) | Meep / g++ |
| [23](tasks/23/instruction.md) | Sideband competition in a one-dimensional semiconductor laser cavity | O7 · C · L2 · K4 | [Files](tasks/23/environment/public/) | Meep |
| [24](tasks/24/instruction.md) | Mode competition in an injection-driven open microlaser | O7 · B · L2 · K1 | [Files](tasks/24/environment/public/) | Maxwell–Bloch |
| [25](tasks/25/instruction.md) | Multimode phase diffusion in an open two-slab laser | O7 · B · L2 · K3 | [Files](tasks/25/environment/public/) | Maxwell–Bloch |
| [26](tasks/26/instruction.md) | Controlled mode switching in a microlaser | O7 · E · L2 · K4 | [Files](tasks/26/environment/public/) | NumPy / SciPy |
| [27](tasks/27/instruction.md) | Coherent memory transfer with a fixed rank-one operator | O8 · C · L2 · K4 | [Files](tasks/27/environment/public/) | NumPy / SciPy |
| [28](tasks/28/instruction.md) | Kerr bistability near a bound state in the continuum of a dielectric grating | O8 · B · L2 · K1 | [Files](tasks/28/environment/public/) | NumPy / SciPy |
| [29](tasks/29/instruction.md) | Momentum bandgap in a photonic time crystal | O8 · B · L1 · K1 | [Files](tasks/29/environment/public/) | NumPy / SciPy |
| [30](tasks/30/instruction.md) | Second-harmonic generation in an open aperiodic cavity with double resonance and a cancellation control | O8 · C · L2 · K4 | [Files](tasks/30/environment/public/) | NGSolve |
| [31](tasks/31/instruction.md) | Commissioning a frequency doubler with floating electrodes | O8 · C · L2 · K4 | [Files](tasks/31/environment/public/) | NumPy / SciPy |
| [32](tasks/32/instruction.md) | Separating stellar activity from planetary signals | O5 · D · L4 · K3 | [Files](tasks/32/environment/public/) | NumPy / SciPy |
| [33](tasks/33/instruction.md) | Graded dual-domain photodetector | O2 · A · L2 · K2 | [Files](tasks/33/environment/public/) | NumPy / SciPy |
| [34](tasks/34/instruction.md) | Wide-angle direction finding with a seven-core fiber | O6 · C · L3 · K2 | [Files](tasks/34/environment/public/) | Meep |
| [35](tasks/35/instruction.md) | Continuous zoom microscope relay with a fixed image plane | O4 · C · L3 · K4 | [Files](tasks/35/environment/public/) | Optiland / RayOptics |
| [36](tasks/36/instruction.md) | Multipass self-imaging in a four-mode fiber link | O6 · E · L4 · K5 | [Files](tasks/36/environment/public/) | NGSolve |
| [37](tasks/37/instruction.md) | Dual-channel Brillouin amplifier | O3 · C · L2 · K4 | [Files](tasks/37/environment/public/) | NGSolve |
| [38](tasks/38/instruction.md) | Dual-ended mode locking and satellite pulse suppression | O7 · C · L3 · K5 | [Files](tasks/38/environment/public/) | NGSolve |
| [39](tasks/39/instruction.md) | Detecting constituent coexistence with single-pixel Raman measurements | O5 · A · L4 · K3 | [Files](tasks/39/environment/public/) | NGSolve |
| [40](tasks/40/instruction.md) | Reversing a Casimir rotor with two thermal cycles of the same orientation | O2 · C · L1 · K1 | [Files](tasks/40/environment/public/) | NGSolve |
