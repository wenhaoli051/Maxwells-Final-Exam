# Public scientific runtime R2

Follow the [run guide](RUN.md) to install the runtime. The [offline package](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/v5.4/Optics40_Harbor_Offline_R5_4.zip) includes the TAR file below. If you use the Git repository or the source ZIP, obtain the same TAR separately. You can read the tasks and reproduce the results tables without it.

| File | Platform | Bytes |
|---|---|---:|
| Optics40_Public_Runtime_R2.tar | Linux amd64 | 1,638,430,720 |

The full SHA-256 digest is `782188c5ad6301da9415db6e56647563b51b8da14cb80b05e16aef532e9764fc`. See [runtime.json](runtime.json) for member sizes and checksums. The [input manifest](inputs.json) lists the base image, solver image and public inputs for each task.

## Archive contents

| Member | Purpose |
|---|---|
| numerics.tar.zst | General numerical computing and data processing |
| wave.tar.zst | Wave optics and specialized physics tools |
| em.tar.zst | Electromagnetic calculations and associated Python environments |
| lens.tar.zst | Lens and optical system calculations |
| helpers.tar.zst | Alpine and Harbor components for Docker network isolation |

The four scientific environments come from separate filesystem exports. Each task adds its public data. The installer verifies and imports the environments locally, reusing identical images when available. Installation stops if an existing image with the same name conflicts with the manifest. Containers have no external network access. A host-side agent must handle model calls.

## Third-party software

Software dependencies, data and runtime components remain subject to their respective licenses. See package metadata, license files and system package records inside each image for details. The technical manifests support environment verification and grant no additional sublicensing rights. Before redistribution, check licenses, attribution, source distribution obligations and data permissions.
