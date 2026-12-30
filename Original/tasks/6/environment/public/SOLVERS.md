# Installed open-source simulation software

| Software | Entry point | Scope |
| --- | --- | --- |
| NGSolve/Netgen 6.2.2608 | q01-python your_program.py or em-fem-python your_program.py | General 3D vector finite elements, CAD and meshing; write your own physical model and program |
| Meep 1.25.0 | em-fdtd-python your_program.py | General electromagnetic FDTD |
| MPB 1.11.1 | em-mpb your_program.ctl | General dielectric periodic-band solver; identify any approximation to PEC |
| Stanford S4 | em-s4 your_program.lua | General layered periodic RCWA |

q01-python preserves the pinned NGSolve software interpreter. No task-specific scientific helper is installed. NGSolve and Meep use different Python environments. All subprocesses count toward the trial's resources. Work is offline; choose programs appropriate to the stipulated exact physics. Small format/save utilities do not run the scientific calculation for you.

The environment supplies general software and format utilities. It includes no prebuilt geometry, task-specific Maxwell or Berry implementation, or reference design. You may use the software source code, standard libraries and APIs. Develop your own physical model, set the boundary conditions, perform the calculations and interpret the results.

The trial is limited to 8 logical CPUs and 16 GiB of memory. Quota enforcement may allow os.cpu_count() to report more host CPUs than this trial allocation. Select thread and MPI process counts within the trial allocation and preserve completed outputs as they become available.
