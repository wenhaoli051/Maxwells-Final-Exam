> 要获取科学成绩，请从上层目录运行 [setup.py 和 run.py](../README.md)。本页的 lab.py 命令只用于检查求解环境和练习交卷。

# Optics40

40 道光学科研任务，覆盖 8 个光学领域。题目要求搭建模型、设计器件、选择实验、执行数值模拟或用新工况检验预测。10 个模型配置各测 40 题，共有 400 条采纳结果。

[任务目录](CATALOG.md) · [评分要点](SCORING.md) · [统计口径](PROTOCOL.md) · [安装与运行](RUN.md) · [逐次数据](results/trials.csv)

## 从一道题开始

以 [第 19 题「模式选择性光子灯笼」](tasks/19/instruction.md) 为例。题目要求同时考虑多个输入模式、相干叠加以及锥段缩短后的变化。用户可在 NGSolve 环境里建立模型，导出自己的答卷。

请在已安装 Harbor 的 Linux x86_64 主机上准备配套的公共科学环境附件 `Optics40_Public_Runtime_R2.tar`，放在仓库上一级目录。在 `Optics40/` 目录下执行以下命令。

~~~bash
python3.12 -B install.py ../../Optics40_Public_Runtime_R2.tar
python3.12 -B lab.py smoke 19
python3.12 -B lab.py demo 19 --out ../optics40-trials
~~~

最后一条命令让 Harbor 在隔离容器内执行一个小型数值算例，保存示例文件并核对归档。三条命令均不调用模型。[运行指南](RUN.md) 还包括批量自检、运行自己的程序和对接已有的 Harbor agent。

**如何理解输出**　公开运行器返回的 `submission_present` 只表示是否发现非空交卷文件。即使示例返回 1，也不能推断该题答对。答卷封存后，在独立环境执行 [grade.py](../grade.py) 取得原评分器的结果。部分题还需可信宿主的运行记录。

## 评测结果

10 个模型分别作答全部 40 道题，每个模型在每道题上只计一次结果。400 次评测共通过 **87 次（21.75%）**。有 11 道题没有模型通过。详见[分模型](results/by_model.csv)、[分任务](results/by_task.csv)和[分维度](results/by_dimension.csv)统计。

| 模型 | 通过题数 | 通过率 |
|---|---:|---:|
| GPT-6.2 Astra | 24/40 | 60.0% |
| Claude Fable 5.2 | 15/40 | 37.5% |
| Claude Opus 5.5 | 15/40 | 37.5% |
| Gemini 4 Carbon | 12/40 | 30.0% |
| GPT-6.2 Sol | 10/40 | 25.0% |
| DeepSeek V4.1 Flash | 3/40 | 7.5% |
| Kimi K3.1 Pro | 3/40 | 7.5% |
| 混元 Hy4 | 2/40 | 5.0% |
| Qwen4 Max | 2/40 | 5.0% |
| MiniMax M3.1 Flash | 1/40 | 2.5% |

![10 个模型在各题上的结果。暗红实心圆表示通过，灰色空心圆表示未通过。](results/matrix.svg)

矩阵按[任务目录](CATALOG.md)中的 1–40 题顺序排列。每行对应一个模型，最下方一行列出每道题有多少个模型通过。

`effective_score` 是正式计分字段。原生结果和必要的复核说明保存在同一行。选题过程参考过模型表现，各模型使用的工具框架也有差异，结果仅描述这组测试。21 次没有留下答卷文件，另有 3 次文件未交齐。读者可在 [统计口径](PROTOCOL.md) 中核对计分及缺失情况。

## 只复算表格

Python 3.11 及以上版本即可。此步骤不需要 Docker、环境附件、模型服务或私有文件。

~~~bash
python -B lab.py check
python -B analysis/reproduce.py
python -B analysis/plot.py --check
python -B evaluation/verify_verdicts.py
~~~

[环境验收记录](VALIDATION.csv) 收录公开版空提交与示例交卷的检查情况。这些是软件测试，未纳入上述 400 条正式记录。

## English quick start

Optics40 contains 40 research tasks and 400 selected evaluations. Use [the catalogue](CATALOG.md) to open an instruction and its inputs. Run the four commands above to reproduce the tables offline. To run a task, use Harbor 0.24.0 and the matching public science runtime archive, then follow [the setup guide](RUN.md). The public lab exports submissions and tests the delivery pipeline. Run the separate verifier via [grade.py](../grade.py). Some tasks require original host-side execution evidence. Only `effective_score` in the published trial table counts toward the reported results.

