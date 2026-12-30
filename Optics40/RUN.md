> 要获取科学成绩，请从上层目录运行 [setup.py 和 run.py](../README.md)。本页的 lab.py 命令只用于检查求解环境和练习交卷。

# 运行公开任务

## 1. 准备主机

验收平台为 Linux x86_64、Python 3.12、Harbor 0.24.0、Docker Engine 29.10.1 和 Docker Compose 5.8.0。需要本地 Docker 引擎、Compose 插件和 zstd 或 libzstd.so.1。建议留出至少 25 GB 磁盘空间供解包、镜像构建和临时结果使用，大规模实验另留空间。软件和数据的第三方说明见 [运行环境](RUNTIME.md)。

- 先激活自己的 Harbor 环境，确保 `harbor --version`、`docker info` 和 `docker compose version` 正常。可使用专门的本地 Docker 引擎，所有命令保持同一个 Docker 上下文。
- 将公开科学环境附件放在仓库外。文件名为 `Optics40_Public_Runtime_R2.tar`，大小 1,638,430,720 字节，校验值见 [runtime.json](runtime.json)。只复算历史统计无需下载它。
- 保留原文件字节。使用 Git 克隆时保留执行位，Windows 下不转换换行。若从 ZIP 解压，建议直接在 Linux 解压。

~~~bash
cd Optics40
python3.12 -B lab.py check
python3.12 -B install.py ../../Optics40_Public_Runtime_R2.tar
~~~

安装器核对外层归档和成员的 SHA-256，向指定引擎导入公共基础镜像，并按本机 Harbor 的构建清单检查网络隔离辅助镜像。不会安装新的系统 Harbor。若发现同名不同内容的镜像，改用独立的本地 Docker 引擎。若提示辅助镜像版本不匹配，使用标准 Harbor 0.24.0 环境；不要放开题目网络来规避该错误。

## 2. 单题和全量自检

以下命令继续在 `Optics40/` 目录下执行。首次运行时会在本地离线构建该题的求解镜像。请使用[任务目录](CATALOG.md)中的题号（1 至 40），例如下面的第 19 题。

~~~bash
python3.12 -B lab.py smoke 19
python3.12 -B lab.py nop 19 --out ../optics40-trials
python3.12 -B lab.py demo 19 --out ../optics40-trials
~~~

| 命令 | 核对的内容 |
|---|---|
| smoke | 非管理员用户访问本题输入、写入交卷目录并加载所需的科学依赖。包括一个小型线性方程算例。 |
| nop | 使用 Harbor 空代理实际跑一次。预期 `submission_present=0`。 |
| demo | 使用附带的演示代理在容器里运行 [示例](examples/probe.sh)。预期取回 `artifacts/submission/example.json` 且 `submission_present=1`。 |

`verifier/public_status.json` 中的 `scientific_score` 始终为空。交卷检查只看输出目录中是否有非空普通文件，无法判断内容正确性。演示代理只运行固定示例，不会解题。每次试跑均使用独立的试次目录。

在有足够 CPU、内存和磁盘的主机上，可将题号改为 `all`。默认按顺序执行。

~~~bash
python3.12 -B lab.py smoke all --jobs 2
python3.12 -B lab.py nop all --out ../empty-trials
python3.12 -B lab.py demo all --out ../demo-trials
~~~

## 3. 运行自己的求解代码

准备一个 UTF-8、LF 换行的 Bash 文件。执行时程序从标准输入传入隔离容器，容器看不到本机仓库和同级文件。可在脚本中用 here-document 创建所需的程序文件。`optics-python` 指向本题的默认科学解释器，多工具任务按题面指定的路径选择程序。示例只用于检查打包，请用自己的解法替换。

~~~bash
python3.12 -B lab.py run 19 --script examples/probe.sh --out ../19-example.tar
tar -tf ../19-example.tar
~~~

命名一个尚不存在的输出文件。直接运行的本地脚本使用 Docker，最多 3 小时、8 核、16 GiB、无 GPU、无外网。它会将容器内输出目录打成 TAR。请把他人生成的答卷视为不受信任的数据，不要在宿主机直接执行或无检查解压。

| 题目 | 输入 | 输出 |
|---|---|---|
| 5、13、14、26、27、31、32、33 | /app/input | /app/output |
| 6 | /app/q01/public | /app/submission |
| 其他 | /app/public | /app/submission |

## 4. 接入自己的 Harbor agent

先为目标题构建求解镜像。下例依赖接收方已安装的外部代理，AGENT 为注册名或 `module.path:ClassName`，MODEL 为自己的模型 ID。请事先在宿主侧为代理配置服务、授权、用量限制及日志策略。执行该例可能产生费用。

~~~bash
python3.12 -B lab.py build 19
harbor trial start --path tasks/19 --agent "${AGENT:?set AGENT}" --model "${MODEL:?set MODEL}" --env docker --no-force-build --delete --trials-dir ../model-trials
~~~

容器不联网。外部代理须在宿主侧与模型通信，并通过 Harbor 与题目容器交互。依赖在容器内联网安装工具或直连 API 的代理需要适配。不要把凭据、结果表或整个仓库挂进答题容器。标准模型限额为累计输入与输出 4500 万 token，须由代理或服务端计量。公开包不提供真实账户、托管中继或统一的收费模型控制器。

## 5. 科学验收范围

所有题目都可启动公开求解环境。公开题面有时会提及正式评测系统的动态工况、调用接口或独立评分步骤。比如第 5 题的隐蔽器件、第 10 题的相机复算和第 18 题的盲测采集数据由同包的独立评分区使用。另有 [17 道题](../Original/Photonics31/PROOFS.md)需要运行时的受信执行记录，其中第 6、8 题要求项目执行记录。练习输出不包含这类认证。

本包支持试用求解环境、构建代码、保存交卷、复算已公布的统计。正式评测需在受信端按对应任务流程运行，不能把示例交卷的文件存在标记当作模型通过，也不能事后补签受信执行证据。参阅 [评分说明](SCORING.md) 与 [统计口径](PROTOCOL.md)。

