# 公共科学环境 R2

使用 [运行指南](RUN.md) 安装。[离线安装包](https://github.com/wenhaoli051/Maxwells-Final-Exam/releases/download/v5.2/Optics40_Harbor_Offline_R5_2.zip)已包含下列 TAR 文件。使用 Git 仓库或源码 ZIP 时，请另备同一份 TAR 文件。阅读题面及重算成绩表可省略该附件。

| 文件 | 平台 | 字节数 |
|---|---|---:|
| Optics40_Public_Runtime_R2.tar | Linux amd64 | 1,638,430,720 |

完整 SHA-256 为 `782188c5ad6301da9415db6e56647563b51b8da14cb80b05e16aef532e9764fc`。各成员的字节数和校验值见 [runtime.json](runtime.json)。[inputs.json](inputs.json) 记录每题所选的基础镜像、求解镜像和公开输入。

## 组成与作用

| 归档成员 | 用途 |
|---|---|
| numerics.tar.zst | 通用数值计算与数据处理 |
| wave.tar.zst | 波动光学与专用物理工具 |
| em.tar.zst | 电磁计算及相应 Python 环境 |
| lens.tar.zst | 透镜和光学系统计算 |
| helpers.tar.zst | Alpine 及 Harbor Docker 网络隔离组件 |

四个科学环境来自独立导出的文件系统，按题目加入公开数据。安装器在本机校验并导入这些环境，已有同一内容时可复用。引擎中同名镜像与清单冲突时安装会停止。容器内没有外网，调用模型需由接收方的宿主侧代理完成。

## 第三方软件

依赖软件、数据和运行组件仍适用各自的许可条款。可通过镜像内的软件包元数据、许可证文件及系统包记录查看组件信息。随包提供的技术清单用于核对环境，未授予额外的转授权。再次分发前应核查许可证、署名、源码提供要求及数据权限。

