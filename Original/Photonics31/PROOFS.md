> R5 新试次请用[完整运行入口](../../README.md)。下文只说明如何复核已经封存的宿主记录。run.py 会自动执行这一步。

# 17 道题如何使用已保存的宿主记录

这 17 题需要回答两件事：答卷中的数值是否正确，以及规定的程序或科学工具是否真正执行过。后一项需要可信宿主在求解期间保存记录。仅有最终代码、数值或模型自己写的调用日志时，不能补出原有执行历史。

`collect_proofs.py` 只读取**已经结束的、由评测方全程控制的 Harbor 试次目录**。它检查快照和答卷的关联，把指定记录逐字节复制到供 `replay.py --proofs` 使用的新目录。它不安装监控插件，不运行模型，不补签记录，也不判分。

## 先确认当前入口能做什么

| 环境或入口 | 可以得到什么 | 对这 17 题的限制 |
|---|---|---|
| 通用 Harbor、公开版的 `lab.py run` 或示例代理 | 求解环境、提交文件和交卷检查 | 单独使用不会产生本页所需的受保护执行记录。交卷检查返回 1 不能证明该题通过。 |
| 公开练习自评的 `record_local.py`，如另行安装 | 对设计再做一次本地测量，便于调试 | 仅供练习。无法还原答题时的历史调用或项目执行过程。 |
| 已部署专用记录程序的受信任宿主 | 记录实际发生的求解器调用或项目执行，停止求解后封存答卷并登记评分启动 | 如果保留了下表的原始文件，可以用本工具转存。工具无法验证一个第三方交来的整套试次目录确实来自可信主机。 |
| `replay.py` | 在隔离的评分环境重算答卷、检查对应记录 | 输入必须与已停止的答卷一致。缺少可信记录时保留待核，不把这种缺失直接记成 0。 |

另外 8 道专用题中，Q05、Q08、Q09、Q10、Q31、New07 无需这个参数。New04 和 New08 在独立环境回放相机或采集程序，由回放流程产生新的测量结果。其他原生题按各自的评分入口执行。

## 记录分别从哪里来

| 题号 | 传给评分器的文件 | 原始记录来源 |
|---|---|---|
| New01、New02、New06、New09、Q11、Q14、Q16、Q27、Q30、Q33、Q34、Q35 | `photonics-required-solver-use.json` | 宿主侧科学工具服务把实际调用、相关设计摘要与结果绑定。 |
| Q24、New10、New11 | 上述文件及 `q14-stopped-snapshot.json`、`q14-verifier-start.json` | 同时验证交卷后未再修改设计与输入文件。 |
| Q01、New03 | `q14-stopped-snapshot.json`、`q14-verifier-start.json`、`student-execution-final.json` | 宿主项目执行器登记实际执行过的源文件和设计，提交冻结后绑定执行记录。 |

注意这些源文件位于**单次试次根目录**，不在交卷文件夹内。调用服务应在作答开始前接入，停止后仅从宿主保留的原始绑定记录收集。所有 17 题都需要试次标识、结束状态、冻结清单和原始评分启动记录供采集程序核对。来源与评测容器中的名称对应如下。

| 已有宿主文件 | 交给 `--proofs` 的名称 |
|---|---|
| `trusted_required_solver_use.json` | `photonics-required-solver-use.json` |
| `trusted_submission_snapshot.json` | `q14-stopped-snapshot.json` |
| `trusted_verifier_start.json` | `q14-verifier-start.json` |
| `trusted_student_execution_final.json` | `student-execution-final.json` |

New03 若需方法人工审阅，只有评测方独立完成审阅、核对同一冻结版本与执行编号后，才可另行提供该次已有的 `new03-method-adjudication.json`。本工具不自动选择人工判定，执行成功也不自动代表方法审核通过。

## 在已有专用记录的机器上复评

以下命令在包含 `Original/` 的目录执行，使用可信的 Linux 评测宿主与已安装的相应评分镜像。不要给作答容器挂载试次根目录或评分目录。将示例中的 `TRIAL` 换为**当前宿主自己生成且未改名的已结束原生试次目录**。请勿使用参评者上传的压缩包、提交目录或从提交解出的日志作为来源。

```bash
set -eu
umask 077
TRIAL="$HOME/jobs/my-job/my-native-trial"
WORK="$(mktemp -d "$HOME/optics-check.XXXXXXXX")"
python3.12 -I -B Original/Photonics31/collect_proofs.py Q24 \
  --trial "$TRIAL" --out "$WORK/proofs"
python3.12 -I -B Original/Photonics31/replay.py Q24 \
  --submission "$TRIAL/artifacts/submission" \
  --proofs "$WORK/proofs" --out "$WORK/replay"
cat "$WORK/replay/result.json"
```

第一条 Python 命令成功时返回 `copied_existing_records`、文件摘要和 `submission_subdir`。Q01 等如果显示 `artifacts/app/submission`，第二条命令的 `--submission` 请改为 `"$TRIAL/artifacts/app/submission"`。实际成绩以复评程序的结果文件为准。宿主记录如实记载未调用、执行错误或证据与设计不符时，原评分器仍可据此拒绝交卷。

## 常见阻断

- `missing_host_record` 或 `proofs_unavailable` 说明原始记录缺失或不安全。先查原宿主的完整试次备份。若启动前没有接入专用记录服务，就只能保留答卷做数值检查，或由已配置的主机重新完整测试。
- `wrong_task`、`trial_id_or_completion_mismatch` 或 `submission_differs_from_snapshot` 说明记录与任务、目录名或字节版本不符。请核对原始目录，不要手工修改摘要。
- 复制程序只对既有记录和封存文件做关联核验。评分器会进一步核对任务协议。JSON 文件本身不能证明签发方身份，评测方必须始终控制宿主文件并将候选程序与其隔离。
- 记录中可能含本机路径、进程标识及未公开的实验信息。请在本机保存，避免提交到公共仓库。

