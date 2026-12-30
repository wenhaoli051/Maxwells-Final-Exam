# Installed open-source simulation software

| Software | Entry point | Scope |
| --- | --- | --- |
| NGSolve/Netgen 6.2.2608 | q01-python your_program.py or em-fem-python your_program.py | General 3D vector finite elements, CAD and meshing; write your own physical model and program |
| Meep 1.25.0 | em-fdtd-python your_program.py | General electromagnetic FDTD |
| MPB 1.11.1 | em-mpb your_program.ctl | General dielectric periodic-band solver; identify any approximation to PEC |
| Stanford S4 | em-s4 your_program.lua | General layered periodic RCWA |

q01-python preserves the pinned NGSolve software interpreter. No task-specific scientific helper is installed. NGSolve and Meep use different Python environments. All subprocesses count toward the trial's resources. Work is offline; choose programs appropriate to the stipulated exact physics. Small format/save utilities do not run the scientific calculation for you.

环境只有通用软件与格式工具，没有现成几何、Maxwell/Berry实现或参考设计。软件源代码、官方通用库和API仍可正常使用；需要自己完成本题物理建模、边界设置、计算与解释。

The trial is limited to 8 logical CPUs and 16 GiB of memory. Quota enforcement may allow os.cpu_count() to report more host CPUs than this trial allocation. Select thread and MPI process counts within the trial allocation and preserve completed outputs as they become available.
