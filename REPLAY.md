# 从已经封存的答卷独立复评

要重新测试模型，请使用[完整运行入口](README.md)。这里的手动流程供持有现成答卷和所需记录的评测人员使用。

[40 题目录](Optics40/CATALOG.md) · [每题需要的文件](grading.csv) · [运行环境](Optics40/RUN.md) · [历史统计](Optics40/PROTOCOL.md) · [可信执行记录](Original/Photonics31/PROOFS.md)

本包使用原有物理计算、评分条件和测试数据。求解与评分分开运行。请只把对应的题目目录（如 `Optics40/tasks/5`）交给 Harbor，单独保存评分区 `Original`。在答卷停止写入后，从本包根目录运行 `grade.py`。

**数据可见范围**　包内没有作者解、示范达标设计或历史模型的答卷。独立评分器需要读取原始测试工况、校准数据、观测值和部分目标数值。下载本包的人能看到这些数据。要做盲测，评测方须隔离求解容器，只提供题面、公开工具和允许的输入。请勿将本包整目录挂入求解容器，也不要把评分目录、其他模型的成绩或可信宿主记录放进模型上下文。

## 1　安装与核对

使用 Linux x86_64、Python 3.12、Docker 和 Harbor 0.24.0。保留文件名大小写、点文件、换行和执行位。建议在专用于评测的机器上运行，不要以宿主机管理员身份运行答卷。需使用配套的科学环境附件 `Optics40_Public_Runtime_R2.tar`。以下命令假设它位于解压目录的上一级。

~~~bash
python3.12 -I -B grade.py --check
python3.12 -B Optics40/install.py ../Optics40_Public_Runtime_R2.tar
python3.12 -B Optics40/lab.py smoke 5
python3.12 -I -B grade.py 5 --prepare
~~~

`--check` 检查 40 个原评分入口和文件摘要。`--prepare` 预建评分镜像。也可以用 `grade.py all --prepare` 一次准备全部。安装时校验环境附件，使用本地镜像构建，无须模型密钥。

## 2　提交答卷

[求解指南](Optics40/RUN.md) 里的命令从 `Optics40/` 运行。Harbor 交卷检查中的 `submission_present` 只说明是否交卷。科学成绩只看下方独立评分生成的 `result.json`。

下面从本包根目录运行，使用自己的求解脚本。脚本自行把文件写到该题指定的提交目录。

~~~bash
WORK="$(mktemp -d "$HOME/optics40.XXXXXXXX")"
python3.12 -B Optics40/lab.py run 5 --script /path/to/solve.sh --out "$WORK/5.tar"
python3.12 -I -B grade.py 5 --submission "$WORK/5.tar" --out "$WORK/5-score"
cat "$WORK/5-score/result.json"
~~~

也可以直接传入已封存的答卷目录。请给出直接包含文件的那一层，不要传入整个 Harbor 项目、模型工作目录或外层 ZIP。输出目录必须是不存在的新路径，位于本包、答卷和回执目录之外。归档只接受普通文件与目录。请在受控的环境解包并核对大小和剩余磁盘空间。

| 评分所需材料 | 题目 | 如何处理 |
|---|---|---|
| 一个求解程序 | 5、13、14、26、27、31、32、33 | 交 `solve.py` 或含该文件的目录。原评分器对每个工况独立调用 |
| 冻结的交卷文件 | 9、11、17、20、28、29、34、35、36、37、38、39、40 | 使用原始数值和文件检查 |
| 提交程序和原始观测 | 10、18 | 对提交程序重新执行相机或双梳观测，观测材料在独立评分区 |
| 答卷和受信工具记录 | 1、2、3、4、7、12、15、16、19、21、22、23、24、25、30 | 对照真实工具使用记录，部分题还核对最终设计、停止快照和评分启动记录 |
| 答卷和受信项目执行记录 | 6、8 | 核对宿主记录。第 8 题还应查看方法审查状态 |

## 3　需要可信执行记录的 17 题

单独使用标准 Harbor 或 `lab.py run`，不会自动签发这些记录。从套件根目录使用 `run.py` 启动新试次即可接入本地宿主记录服务。本包可复评带记录的历史试次。缺少运行时的证据时，不能仅从最终文件推断实际执行过哪些工具。评分入口会停止并说明缺少的文件，请保留未判分状态。

~~~bash
python3.12 -I -B Original/Photonics31/collect_proofs.py 30 --trial "$TRIAL" --out "$WORK/proofs"
python3.12 -I -B grade.py 30 --submission "$TRIAL/artifacts/submission" --proofs "$WORK/proofs" --out "$WORK/30-score"
~~~

`TRIAL` 指向一份受信主机已封存的单次试验。以采集命令显示的 `submission_subdir` 为准。请使用权限受控的存档和独立工作目录。采集器只核对和转存已有的证据。不得从模型答卷读取自报记录。参见[证据格式与异常处理](Original/Photonics31/PROOFS.md)。

## 4　读取结果

- `reward = 1` 表示达到程序规定的全部条件，`reward = 0` 表示不通过。命令退出码为 0 表示取得数值，两种成绩均可正常退出。
- 退出异常、没有结果文件、`reward = null` 或缺少凭证，应保留为未判分，并检查输出目录中的日志。不要把它们自动换成 0。
- 同一台机器并行运行第 4、7、19 题时，为各评分容器分别分配不重叠的 CPU，或逐份运行。这几题的原始程序优先使用可见的前六个逻辑核。便携入口可在命令前指定 `OPTICS40_CPUSET=6,7,8,9,10,11`，按机器实际可用核号设置。
- 可移植版沿用原判据，按本地实装镜像记录身份。第 6、28 题使用部署时的评分修订。第 10、18 题在工作副本中绑定实际观测镜像。管理端如保有原生镜像，可用 `--image sha256:…` 指定已验证的本地镜像。请勿将未经检查的原始评测镜像直接分发。
- 历史排行榜按 [400 条记录](Optics40/results/trials.csv) 的 `effective_score` 统计。逐试次的自动分、缺交以及有依据的人工或物理复核彼此独立。第 37 题的两份历史答卷经过加密网格复核，原始自动分与最后采纳分不同。程序不会按模型名或历史记录改分。

## 5　仅复算统计

在 `Optics40/` 目录下运行以下命令。它们不调用模型，不重跑仿真。

~~~bash
python3.12 -B analysis/reproduce.py
python3.12 -B analysis/plot.py --check
python3.12 -B evaluation/verify_verdicts.py
~~~

