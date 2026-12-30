# 题目目录 / Task catalogue

按统一编号排列。原题链接指向求解说明，附件链接给出公开输入、样例和工具。每道题的输入目录以只读方式使用，输出写入单独的可写目录。

求解统一为 3 小时、8 CPU、16 GiB、0 GPU，累计输入输出不超过 4500 万 token。公开副本已同步求解时限，保留各题单次工具调用和独立评分的时间限制。正式评测由受信评测端核验，公开练习不会签发正式回执。

[维度定义](results/dimensions.csv) · [评分要点](SCORING.md) · [各题成绩](results/by_task.csv) · [挂载与软件清单](inputs.json)

| 编号 | 原题 | 题名 | 领域 · 能力 · 层级 · 技能 | 公开附件 | 主要工具 |
|---|---|---|---|---|---|
| 01 | [New01](tasks/New01/instruction.md) | 两段介质中的脉冲时延补偿 | O1 · C · L3 · K4 | [输入与工具](tasks/New01/environment/public/) | Meep |
| 02 | [New02](tasks/New02/instruction.md) | 有限孔径下的三叶光涡旋结 | O1 · C · L2 · K4 | [输入与工具](tasks/New02/environment/public/) | Meep |
| 03 | [Q11](tasks/Q11/instruction.md) | 无损介电超光栅的反射分束与近场 | O1 · C · L2 · K4 | [输入与工具](tasks/Q11/environment/public/) | Meep |
| 04 | [Q27](tasks/Q27/instruction.md) | 无序波导内的宽带能量沉积 | O1 · C · L3 · K4 | [输入与工具](tasks/Q27/environment/public/) | SciPy / SuperLU |
| 05 | [B204](tasks/B204/instruction.md) | χ³ 选择性材料响应与泵浦 | O2 · D · L2 · K3 | [输入与工具](tasks/B204/environment/public/) | NumPy / SciPy |
| 06 | [Q01](tasks/Q01/instruction.md) | 理想 Weyl 点与拓扑荷 | O2 · B · L2 · K5 | [输入与工具](tasks/Q01/environment/public/) | NGSolve / Netgen / Meep / MPB / S4 |
| 07 | [Q35](tasks/Q35/instruction.md) | 形变介质微盘的定向辐射 | O2 · B · L2 · K3 | [输入与工具](tasks/Q35/environment/public/) | NGSolve |
| 08 | [New03](tasks/New03/instruction.md) | 铌酸锂声光隔离器 | O3 · C · L2 · K4 | [输入与工具](tasks/New03/environment/public/) | Meep / NGSolve |
| 09 | [Q09](tasks/Q09/instruction.md) | 四端口结点的相干无反射 | O3 · B · L3 · K1 | [输入与工具](tasks/Q09/environment/public/) | NumPy / SciPy |
| 10 | [New04](tasks/New04/instruction.md) | 单帧三维荧光成像 | O4 · A · L3 · K3 | [输入与工具](tasks/New04/environment/public/) | NumPy / SciPy |
| 11 | [Q05](tasks/Q05/instruction.md) | 光子晶体拉普拉斯空间滤波 | O4 · C · L2 · K4 | [输入与工具](tasks/Q05/environment/public/) | RCWA |
| 12 | [Q14](tasks/Q14/instruction.md) | 三片式宽视场消色差镜头 | O4 · C · L3 · K4 | [输入与工具](tasks/Q14/environment/public/) | Optiland / RayOptics |
| 13 | [RP06](tasks/RP06/instruction.md) | 未知双复薄片反演 | O4 · A · L3 · K3 | [输入与工具](tasks/RP06/environment/public/) | NumPy / SciPy |
| 14 | [B207](tasks/B207/instruction.md) | 连续深度应力扭转 | O5 · A · L3 · K3 | [输入与工具](tasks/B207/environment/public/) | NumPy / SciPy |
| 15 | [Q16](tasks/Q16/instruction.md) | 介电衍射单元的全 Stokes 测量 | O5 · A · L3 · K3 | [输入与工具](tasks/Q16/environment/public/) | S4 |
| 16 | [New06](tasks/New06/instruction.md) | 狄拉克涡旋光纤的单偏振芯模 | O6 · C · L2 · K4 | [输入与工具](tasks/New06/environment/public/) | Meep / NGSolve |
| 17 | [New07](tasks/New07/instruction.md) | 两路数据的非线性光纤传输 | O6 · E · L4 · K4 | [输入与工具](tasks/New07/environment/public/) | NumPy / SciPy |
| 18 | [New08](tasks/New08/instruction.md) | 光纤上的分布式应变测量 | O6 · A · L4 · K3 | [输入与工具](tasks/New08/environment/public/) | NumPy / SciPy |
| 19 | [Q30](tasks/Q30/instruction.md) | 模式选择性光子灯笼 | O6 · C · L2 · K4 | [输入与工具](tasks/Q30/environment/public/) | NGSolve |
| 20 | [Q31](tasks/Q31/instruction.md) | 十二模光纤链路的宽带群时延补偿 | O6 · E · L4 · K4 | [输入与工具](tasks/Q31/environment/public/) | NumPy / SciPy |
| 21 | [New09](tasks/New09/instruction.md) | 半导体激光阵列的基超模选择 | O7 · C · L3 · K4 | [输入与工具](tasks/New09/environment/public/) | Meep |
| 22 | [New10](tasks/New10/instruction.md) | 跨多个共振的激光锁定 | O7 · C · L3 · K4 | [输入与工具](tasks/New10/environment/public/) | Meep / g++ |
| 23 | [New11](tasks/New11/instruction.md) | 一维半导体激光腔的侧带竞争 | O7 · C · L2 · K4 | [输入与工具](tasks/New11/environment/public/) | Meep |
| 24 | [Q33](tasks/Q33/instruction.md) | 受注入开放微激光器的模式竞争 | O7 · B · L2 · K1 | [输入与工具](tasks/Q33/environment/public/) | Maxwell–Bloch |
| 25 | [Q34](tasks/Q34/instruction.md) | 开放双层激光腔的多模相位扩散 | O7 · B · L2 · K3 | [输入与工具](tasks/Q34/environment/public/) | Maxwell–Bloch |
| 26 | [RP09](tasks/RP09/instruction.md) | 微激光的干预式切模 | O7 · E · L2 · K4 | [输入与工具](tasks/RP09/environment/public/) | NumPy / SciPy |
| 27 | [B201](tasks/B201/instruction.md) | 固定秩一相干记忆迁移 | O8 · C · L2 · K4 | [输入与工具](tasks/B201/environment/public/) | NumPy / SciPy |
| 28 | [Q08](tasks/Q08/instruction.md) | 介质光栅 BIC 附近的 Kerr 双稳态 | O8 · B · L2 · K1 | [输入与工具](tasks/Q08/environment/public/) | NumPy / SciPy |
| 29 | [Q10](tasks/Q10/instruction.md) | 光子时间晶体动量带隙 | O8 · B · L1 · K1 | [输入与工具](tasks/Q10/environment/public/) | NumPy / SciPy |
| 30 | [Q24](tasks/Q24/instruction.md) | 开放非周期腔的倍频、双共振与相消对照 | O8 · C · L2 · K4 | [输入与工具](tasks/Q24/environment/public/) | NGSolve |
| 31 | [H02](tasks/H02/instruction.md) | 浮置电极倍频器调试 | O8 · C · L2 · K4 | [输入与工具](tasks/H02/environment/public/) | NumPy / SciPy |
| 32 | [H08](tasks/H08/instruction.md) | 恒星活动与行星信号分离 | O5 · D · L4 · K3 | [输入与工具](tasks/H08/environment/public/) | NumPy / SciPy |
| 33 | [H11](tasks/H11/instruction.md) | 双区渐变光电探测器 | O2 · A · L2 · K2 | [输入与工具](tasks/H11/environment/public/) | NumPy / SciPy |
| 34 | [G08](tasks/G08/instruction.md) | 七芯光纤大角度测向 | O6 · C · L3 · K2 | [输入与工具](tasks/G08/environment/public/) | Meep |
| 35 | [G14](tasks/G14/instruction.md) | 固定像面的连续变焦显微中继 | O4 · C · L3 · K4 | [输入与工具](tasks/G14/environment/public/) | Optiland / RayOptics |
| 36 | [G18B](tasks/G18B/instruction.md) | 四模链路的多圈再成像 | O6 · E · L4 · K5 | [输入与工具](tasks/G18B/environment/public/) | NGSolve |
| 37 | [G19C](tasks/G19C/instruction.md) | 双通道布里渊放大器 | O3 · C · L2 · K4 | [输入与工具](tasks/G19C/environment/public/) | NGSolve |
| 38 | [G20D](tasks/G20D/instruction.md) | 双端锁模与卫星脉冲 | O7 · C · L3 · K5 | [输入与工具](tasks/G20D/environment/public/) | NGSolve |
| 39 | [G23H](tasks/G23H/instruction.md) | 单像素拉曼组分共存反演 | O5 · A · L4 · K3 | [输入与工具](tasks/G23H/environment/public/) | NGSolve |
| 40 | [G24G](tasks/G24G/instruction.md) | 同向热循环驱动转子反转 | O2 · C · L1 · K1 | [输入与工具](tasks/G24G/environment/public/) | NGSolve |
