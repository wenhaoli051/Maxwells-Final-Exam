# 题目目录 / Task catalogue

题号从 1 到 40。点击题号查看求解说明，点击“输入与工具”查看公开输入、样例和工具。每道题的输入目录以只读方式使用，输出写入单独的可写目录。

求解统一为 3 小时、8 CPU、16 GiB、0 GPU，累计输入输出不超过 4500 万 token。公开副本已同步求解时限，保留各题单次工具调用和独立评分的时间限制。正式评测由受信评测端核验，公开练习不会签发正式回执。

[维度定义](results/dimensions.csv) · [评分要点](SCORING.md) · [各题成绩](results/by_task.csv) · [挂载与软件清单](inputs.json)

| 题号 | 题名 | 领域 · 能力 · 层级 · 技能 | 公开附件 | 主要工具 |
|---|---|---|---|---|
| [1](tasks/1/instruction.md) | 两段介质中的脉冲时延补偿 | O1 · C · L3 · K4 | [输入与工具](tasks/1/environment/public/) | Meep |
| [2](tasks/2/instruction.md) | 有限孔径下的三叶光涡旋结 | O1 · C · L2 · K4 | [输入与工具](tasks/2/environment/public/) | Meep |
| [3](tasks/3/instruction.md) | 无损介电超光栅的反射分束与近场 | O1 · C · L2 · K4 | [输入与工具](tasks/3/environment/public/) | Meep |
| [4](tasks/4/instruction.md) | 无序波导内的宽带能量沉积 | O1 · C · L3 · K4 | [输入与工具](tasks/4/environment/public/) | SciPy / SuperLU |
| [5](tasks/5/instruction.md) | χ³ 选择性材料响应与泵浦 | O2 · D · L2 · K3 | [输入与工具](tasks/5/environment/public/) | NumPy / SciPy |
| [6](tasks/6/instruction.md) | 理想 Weyl 点与拓扑荷 | O2 · B · L2 · K5 | [输入与工具](tasks/6/environment/public/) | NGSolve / Netgen / Meep / MPB / S4 |
| [7](tasks/7/instruction.md) | 形变介质微盘的定向辐射 | O2 · B · L2 · K3 | [输入与工具](tasks/7/environment/public/) | NGSolve |
| [8](tasks/8/instruction.md) | 铌酸锂声光隔离器 | O3 · C · L2 · K4 | [输入与工具](tasks/8/environment/public/) | Meep / NGSolve |
| [9](tasks/9/instruction.md) | 四端口结点的相干无反射 | O3 · B · L3 · K1 | [输入与工具](tasks/9/environment/public/) | NumPy / SciPy |
| [10](tasks/10/instruction.md) | 单帧三维荧光成像 | O4 · A · L3 · K3 | [输入与工具](tasks/10/environment/public/) | NumPy / SciPy |
| [11](tasks/11/instruction.md) | 光子晶体拉普拉斯空间滤波 | O4 · C · L2 · K4 | [输入与工具](tasks/11/environment/public/) | RCWA |
| [12](tasks/12/instruction.md) | 三片式宽视场消色差镜头 | O4 · C · L3 · K4 | [输入与工具](tasks/12/environment/public/) | Optiland / RayOptics |
| [13](tasks/13/instruction.md) | 未知双复薄片反演 | O4 · A · L3 · K3 | [输入与工具](tasks/13/environment/public/) | NumPy / SciPy |
| [14](tasks/14/instruction.md) | 连续深度应力扭转 | O5 · A · L3 · K3 | [输入与工具](tasks/14/environment/public/) | NumPy / SciPy |
| [15](tasks/15/instruction.md) | 介电衍射单元的全 Stokes 测量 | O5 · A · L3 · K3 | [输入与工具](tasks/15/environment/public/) | S4 |
| [16](tasks/16/instruction.md) | 狄拉克涡旋光纤的单偏振芯模 | O6 · C · L2 · K4 | [输入与工具](tasks/16/environment/public/) | Meep / NGSolve |
| [17](tasks/17/instruction.md) | 两路数据的非线性光纤传输 | O6 · E · L4 · K4 | [输入与工具](tasks/17/environment/public/) | NumPy / SciPy |
| [18](tasks/18/instruction.md) | 光纤上的分布式应变测量 | O6 · A · L4 · K3 | [输入与工具](tasks/18/environment/public/) | NumPy / SciPy |
| [19](tasks/19/instruction.md) | 模式选择性光子灯笼 | O6 · C · L2 · K4 | [输入与工具](tasks/19/environment/public/) | NGSolve |
| [20](tasks/20/instruction.md) | 十二模光纤链路的宽带群时延补偿 | O6 · E · L4 · K4 | [输入与工具](tasks/20/environment/public/) | NumPy / SciPy |
| [21](tasks/21/instruction.md) | 半导体激光阵列的基超模选择 | O7 · C · L3 · K4 | [输入与工具](tasks/21/environment/public/) | Meep |
| [22](tasks/22/instruction.md) | 跨多个共振的激光锁定 | O7 · C · L3 · K4 | [输入与工具](tasks/22/environment/public/) | Meep / g++ |
| [23](tasks/23/instruction.md) | 一维半导体激光腔的侧带竞争 | O7 · C · L2 · K4 | [输入与工具](tasks/23/environment/public/) | Meep |
| [24](tasks/24/instruction.md) | 受注入开放微激光器的模式竞争 | O7 · B · L2 · K1 | [输入与工具](tasks/24/environment/public/) | Maxwell–Bloch |
| [25](tasks/25/instruction.md) | 开放双层激光腔的多模相位扩散 | O7 · B · L2 · K3 | [输入与工具](tasks/25/environment/public/) | Maxwell–Bloch |
| [26](tasks/26/instruction.md) | 微激光的干预式切模 | O7 · E · L2 · K4 | [输入与工具](tasks/26/environment/public/) | NumPy / SciPy |
| [27](tasks/27/instruction.md) | 固定秩一相干记忆迁移 | O8 · C · L2 · K4 | [输入与工具](tasks/27/environment/public/) | NumPy / SciPy |
| [28](tasks/28/instruction.md) | 介质光栅 BIC 附近的 Kerr 双稳态 | O8 · B · L2 · K1 | [输入与工具](tasks/28/environment/public/) | NumPy / SciPy |
| [29](tasks/29/instruction.md) | 光子时间晶体动量带隙 | O8 · B · L1 · K1 | [输入与工具](tasks/29/environment/public/) | NumPy / SciPy |
| [30](tasks/30/instruction.md) | 开放非周期腔的倍频、双共振与相消对照 | O8 · C · L2 · K4 | [输入与工具](tasks/30/environment/public/) | NGSolve |
| [31](tasks/31/instruction.md) | 浮置电极倍频器调试 | O8 · C · L2 · K4 | [输入与工具](tasks/31/environment/public/) | NumPy / SciPy |
| [32](tasks/32/instruction.md) | 恒星活动与行星信号分离 | O5 · D · L4 · K3 | [输入与工具](tasks/32/environment/public/) | NumPy / SciPy |
| [33](tasks/33/instruction.md) | 双区渐变光电探测器 | O2 · A · L2 · K2 | [输入与工具](tasks/33/environment/public/) | NumPy / SciPy |
| [34](tasks/34/instruction.md) | 七芯光纤大角度测向 | O6 · C · L3 · K2 | [输入与工具](tasks/34/environment/public/) | Meep |
| [35](tasks/35/instruction.md) | 固定像面的连续变焦显微中继 | O4 · C · L3 · K4 | [输入与工具](tasks/35/environment/public/) | Optiland / RayOptics |
| [36](tasks/36/instruction.md) | 四模链路的多圈再成像 | O6 · E · L4 · K5 | [输入与工具](tasks/36/environment/public/) | NGSolve |
| [37](tasks/37/instruction.md) | 双通道布里渊放大器 | O3 · C · L2 · K4 | [输入与工具](tasks/37/environment/public/) | NGSolve |
| [38](tasks/38/instruction.md) | 双端锁模与卫星脉冲 | O7 · C · L3 · K5 | [输入与工具](tasks/38/environment/public/) | NGSolve |
| [39](tasks/39/instruction.md) | 单像素拉曼组分共存反演 | O5 · A · L4 · K3 | [输入与工具](tasks/39/environment/public/) | NGSolve |
| [40](tasks/40/instruction.md) | 同向热循环驱动转子反转 | O2 · C · L1 · K1 | [输入与工具](tasks/40/environment/public/) | NGSolve |
