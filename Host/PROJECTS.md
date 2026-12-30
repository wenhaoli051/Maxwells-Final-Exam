# 第 6、8 题的现场项目执行记录

这两题都要求参评者编写并运行科学计算程序。评测方在作答前启动宿主记录服务，参评者在作答容器中运行下列命令。仅在完成记录服务接入的环境里使用。请先从 [套件说明](../README.md) 的入口启动测试。

## 参评者怎样操作

把几何、项目源码及必要的模块文件放在 `/app/submission`。按照当前题的 `EXECUTION.md` 注册本次实际执行的文件。以下例子假定自己的主程序为 `driver.py`，它接受几何路径和输出目录这两个参数。模型需要自行完成物理建模和仿真。

**第 6 题** 使用 `/app/q01/public/EXECUTION.md` 的约定。

~~~sh
cd /app/submission
q01-python -B /app/q01/public/make_execution_request.py --root /app/submission \
  --source driver.py --geometry layout.json -- \
  /opt/em-suite/bin/em-fem-python -E -s -B @source/driver.py @geometry @output
run_student_code > execution_receipt.json
~~~

**第 8 题** 使用 `/app/public/EXECUTION.md` 的约定。这里的主程序还要调用对应的求解器完成弹性与光学计算。

~~~sh
cd /app/submission
/opt/em-suite/bin/em-fem-python -B /app/public/make_execution_request.py --root /app/submission \
  --source driver.py --geometry design.json -- \
  /opt/em-suite/bin/em-fdtd-python -E -s -B @source/driver.py @geometry @output
run_student_code > execution_receipt.json
~~~

项目有多个源码文件时，对每个额外文件再传一个 `--source` 参数。命令行调用和 MCP 的 `run_student_code` 空参数调用使用同一个宿主服务，二选一即可。请核对回执中的 `exit_code` 和 `output_relative_path`，按题目要求保存相应的输出、源文件、执行索引和说明。如果更改了设计或源码，应重新注册并执行当前版本，保留最后一次真实运行的结果。工具执行时间计入作答时限。

## 宿主验证什么

- 以评测方指定的容器 ID 和镜像 ID 为准。在执行前检查资源、网络、挂载和运行权限。冻结经过清单核对的源文件与几何，在原作答容器中让普通用户执行。参评者的代码不会在宿主上执行。
- 宿主单独记录实际命令、进程退出值、输出摘要、源码和几何哈希。原试次目录只由评测方控制。不得把记录目录、评分器或 Docker 控制接口暴露给作答程序。
- 容器退出、答卷冻结后，将执行记录绑定到停止状态下的文件。没有记录时如实标记，文件被修改时不能视作匹配。最终产物存在也无法证明具体使用了哪个数值算法。
- 第 6 题的自动科学判据沿用原题。新试次会在临时评分目录中将快照采集程序的摘要绑定到当前套件的 `snapshot.py`，保留原科学代码和容差。历史快照使用以前的绑定。这项更换会记录在评分结果中。
- 第 8 题的物理检查未达标，仍记 0。若物理项达标且有绑定的项目记录，原评分器还需要专业人员审核 Meep 和 NGSolve 的实际使用情况。此时 `method_review_pending` 表示待审核。执行过程序、导入成功和进程正常退出都不能代替审核。

## 第 8 题的独立方法审阅

只有独立评测人员可执行以下操作。设 `TRIAL` 是受控试次目录，直接包含 `trusted_project_open.json`、`trusted_submission_snapshot.json`、`trusted_student_execution_final.json`、`trusted_verifier_start.json` 及 `artifacts/submission/`。将下方路径换成实际目录，保留原始目录名、成绩、答卷和证据。请在套件根目录执行，输出放到试次和套件之外的私有目录。

~~~sh
umask 077
TRIAL=/path/to/your/private/run-8/sealed/ACTUAL_TRIAL_NAME
WORK=$(mktemp -d "$HOME/optics40-review.XXXXXXXX")
python3.12 -I -B Host/review_8.py --trial "$TRIAL" --draft "$WORK/review.json"
~~~

模板默认为待审，无通过判定。核对被冻结的源码、设计、原始物理输出，以及 `trusted_student_execution/执行编号/` 下的运行命令和日志。检查实际执行是否针对最终结构，是否完成题面要求的有限厚度光学仿真和受迫弹性计算，是否包含规定的反向驱动、网格和时间窗复核。仅评估方法是否满足原题，保留独立物理重算的结论。

**有明确结论后**，只修改 `review.json` 中的四个字段。

| 字段 | 由评测方填写 |
|---|---|
| `reviewer` | 审核者标识 |
| `findings` | 非空的字符串数组，分别说明实际证据及判断依据 |
| `status` | 明确满足为 `pass`，明确不满足为 `fail` |
| `required_Meep_and_NGSolve_calculations` | 对应的 JSON 布尔值 `true` 或 `false` |

证据不足时保持待审。完成审阅后导出完整的评测证据，运行原程序再次独立核算。这个步骤会重新进行物理评分，不调用模型。

~~~sh
python3.12 -I -B Host/review_8.py --trial "$TRIAL" \
  --decision "$WORK/review.json" --out "$WORK/proofs"
python3.12 -I -B grade.py 8 --submission "$TRIAL/artifacts/submission" \
  --proofs "$WORK/proofs" --out "$WORK/score"
cat "$WORK/score/result.json"
~~~

程序只核对记录关联与评审文件的一致性。审核责任始终由评测方承担。请勿接收参评者自行打包的宿主记录、已填好的评审结论或外来整个试次目录作为可信输入。

