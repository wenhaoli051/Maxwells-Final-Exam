# Installed software

- Meep 1.25.0: `/opt/em-suite/bin/em-fdtd-python your_program.py`.
- NGSolve/Netgen 6.2.2608: `/opt/em-suite/bin/em-fem-python your_program.py`.
- NumPy/SciPy and ordinary file/plot utilities are available in their respective environments.

Meep and NGSolve have separate Python environments. Write and run the geometry, physical boundary conditions, numerical solves and analysis yourself. A driver may start subprocesses using both absolute entry points. All processes count toward the 10800-second (3-hour) trial and allocated resources. Work is offline. Package imports and version probes do not count as a physical solve. See EXECUTION.md for registering your own saved program and its exact design.

The trial is limited to 8 logical CPUs and 16 GiB of memory. Quota enforcement may allow os.cpu_count() to report more host CPUs than this trial allocation. Select thread and MPI process counts within the trial allocation and preserve completed outputs as they become available.
