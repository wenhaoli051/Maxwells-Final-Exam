# 本地复现 25 道专用题

Linux x86_64、Python 3.11+ 和本机 Docker。先用配套 R2 离线安装器导入公开基础环境。本目录只需其中的 em 和 lens 两种，不使用作者解。请在可信目录解压后调用，输出目录必须不存在，并位于解压目录外。仅在隔离机器上执行不可信答卷。

    python3 -I -B Original/Portable/portable.py New04 --prepare
    python3 -I -B Original/Portable/portable.py New04 --submission /tmp/answer --out /tmp/new04-check
    python3 -I -B Original/Portable/portable.py Q01 --submission /tmp/answer --proofs /tmp/provenance --out /tmp/q01-check

- Q05、Q08、Q09、Q10、Q31、New07 可以直接评分。New04 和 New08 会在独立容器内重新运行冻结的程序，生成本次本地复验的观测证据。
- 其余 17 题还需受信运行器在实际答题时保存的回执。清单见 ../Photonics31/tasks.json 各题 required 与 optional。缺必要回执时返回 missing_receipts 和 null 分数。New03 的方法审查可能还需要人工裁决。请勿将选手交来的文件当成可信回执。
- --prepare 只做本地镜像准备，不代表已判分。多道题可复用同一镜像。Q01 创建专用解释器入口，New03 检查 MPI、Meep、NGSolve、JSON Schema，Q14 使用光学镜头环境。
- result.json 记录环境、真实镜像 ID、回执摘要、原程序出口和分数。便携复现一律标记 official_image=false。New04、New08 的原专业镜像无法随包提供，因此只在工作副本中将镜像身份绑定至本地真实镜像，保留隔离、输入校验和计分函数，记录变更前后的散列。原版入口 ../Photonics31/replay.py 及题目文件不改动。
