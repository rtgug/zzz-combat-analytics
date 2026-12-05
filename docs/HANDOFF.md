# 交接说明（HANDOFF）

> 给下一个对话的代理：**先读这份，再动代码**。仓库里的 `AGENTS.md` + `specs/` + 本文件已包含全部上下文，不需要用户重新解释。
> 剩余工作已固化成清单：[`docs/BACKLOG.md`](BACKLOG.md)（分 A 交付阻塞 / B 规范欠账 / C 可选增强 / D 文档与报告打磨，每项带验收标准）。

## 一句话现状

规格已定稿并对齐 `_refs/` 三个参考仓；引擎、契约、参数表、时间轴、排轴、3.78k 行数据集、Ridge/BPNN/M2、**E1–E11、E13 与 F1–F6、F8–F13、F15**、**报告（21 页 / 13 表 / 13 图）**均已落地；**172 条测试全绿**；**B 组规范欠账已完成**（`is_outlier`、F7 分组置换），下一步是 A 组（提交 / 目录 / 一键脚本）与 D 组（交叉引用 / 局限补写）。

## 必读顺序

1. [`AGENTS.md`](../AGENTS.md) —— 项目契约：技术栈、目录边界、数据契约、GPL 红线、完成定义
2. [`specs/01-etl-schema.md`](../specs/01-etl-schema.md) —— 字段契约与白名单
3. [`specs/02-combat-engine.md`](../specs/02-combat-engine.md) —— 公式宪法（Z1–Z9）与黄金测试 G1–G15
4. [`specs/03-analysis-experiments.md`](../specs/03-analysis-experiments.md) —— 实验矩阵 E1–E13、图表 F1–F15
5. [`docs/PROGRESS.md`](PROGRESS.md) —— 进度与验收记录
6. [`data/params/README.md`](../data/params/README.md) —— 参数表口径、来源与已知偏差
7. [`docs/BACKLOG.md`](BACKLOG.md) —— **剩余工作的唯一清单**，接手先照它排优先级

## 已完成

| 层 | 内容 | 位置 |
| :--- | :--- | :--- |
| 规格 | 01 字段契约 / 02 公式 / 03 实验，已按参考实现校准 | `specs/` |
| 引擎 | 防御、暴击、直伤、命破、锋御、异常、紊乱、极性紊乱 | `src/engine/` |
| 契约 | Pydantic v2 模型，`frozen + extra="forbid"` | `src/schema/` |
| 参数 | `agents.csv` 14 行 Lv.60 面板 + 逐行溯源；`anomaly.yaml` 八条异常条 + 14 条标量参数；读取入口、对齐测试、字段字典 | `data/params/`、`src/etl/` |
| sim | 面板装配 / 时间轴状态机（失衡·异常·紊乱·资源）/ 底稿→三行样本 | `src/sim/` |
| 排轴 | 五队循环排轴 + 口径说明；端到端跑通 | `data/rotations/`、`src/etl/rotations.py` |
| 扩样 | 场景目录（队伍/配装/网格/扰动）+ 数据集生成 CLI + **53 列**样本表（3 780 行，含 `is_outlier`） | `data/scenarios/`、`src/sim/dataset.py` |
| 建模 | 35 维设计矩阵、分组划分、M0 Ridge、M1 BPNN、指标、产物与 CLI | `src/models/` |
| 分析 | E1 画像、E2/E4 对照、E3 多头消融、E5 归因、E6 反超点、E7 选盘决策、E8 环境敏感性、E9 边际收益、E10 词条寻优、E11 蒙特卡洛、E13 敏感性 | `src/analysis/` |
| 报告 | 五部分（21 页 / 13 表 / 13 图），图号已按出现顺序重排；数字从 metrics JSON 读 | `report/`、`src/analysis/report.py` |
| 测试 | G1–G15 + G12b/G12c + 契约 + 参数 + 异常条 + sim + 排轴 + 场景 + 数据集（含离群检测）+ 划分/建模 + 多头 + 分析（**172 passed**） | `tests/` |

## 关键决策（不要重新讨论）

- **实验队伍 5 支**：`t_miyabi`（星见雅+南宫羽+柚叶）、`t_yixuan`（仪玄+琉音+卢西娅）、`t_ye`（叶瞬光+琉音+千夏）、`t_remielle`（蕾米埃尔+普罗米娅+菲欧妮）、`t_wanchang`（挽昼+知更鸟+诺姆）
- **艾莲+莱卡恩+苍角**：保留为 oracle 锚定队，**不进入训练集**，只用于 `02 §13` 的排序校验
- **E12 环境聚类**：选做，不并入验收；**E13 参数敏感性**必修
- **属性覆盖**：只有 冰/以太/物理/火 + 流明，**没有电与风**，报告中不得写“全属性覆盖”
- **数据规模**：约 1.3k 底稿 / 3.8k 行

## 环境

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q    # 172 passed
```

- 不要用 PATH 上的 `python`（那是 3.14 的全局环境）
- 已装：pytest 9.2.0、pydantic 2.14.4、pandas 3.1.2、torch 2.11.0+cu130
- 待装：matplotlib、scikit-learn、shap、pyarrow（到对应步骤再装）
- pandas 是 3.x 大版本，遇到类型怪异先怀疑它

## 下一步（按顺序）

**没有「下一步」的脑内清单了——全部在 [`BACKLOG.md`](BACKLOG.md) 里。** 按该文件的顺序推进即可：

1. A 组（交付阻塞）：A3 一键脚本 ✅ → A1 git 分提交（命令见 PROGRESS 2026-12-05 A3 条） → A2 报告目录与封面
2. D 组（文档）：图表交叉引用、局限补写
3. B 组已全部完成（B1 `is_outlier`、B2 F7 分组置换；B3 E12 已决不做）

C 组（队友增益 / 套装 / DoT 逐跳）工作量大且会重算全部数字，除非明确要求，默认不动；E12 已决选做。

> 参数表遗留：千夏核心 `+21%` 攻击未落表、仪玄核心 `+420` 生命已折叠进 `base_hp`、挽昼 CR 与 `L` 未标定；异常侧还差 02 §7.2 涡流表、`abloom.yaml`（§7.4 `mv_per_10_ap`）与异常条 debuff 文案（详见 `data/params/README.md`）。

## 十四个坑

1. `_refs/` 是**双层目录**且 2.7 GB —— 已在 `.gitignore`，永远别 `git add -f`
2. GPL 仓只提取数学关系与数值，**不许复制源码/结构/命名**
3. 锋御、异放、极性紊乱、异常等级系数都是 `provisional`，结论必须过 E13 才能写死
4. 命破的 `sheer_dmg()` 签名里**没有** `def_m` 参数——这是刻意的
5. `03 §3.1` 的清洗章节是报告模板硬性要求，写报告时不能省
6. `agents.csv` 里 `panel_basis=merged` 的行（星见雅、叶瞬光、千夏、普罗米娅、菲欧妮、挽昼）**核心白字已含在 `base_atk` 里**，别再填 `core_base_atk_bonus`，读取入口会直接报错；原交接写「5 人只有 GPL 数据」是漏了菲欧妮
7. `anomaly.yaml` 与 `src/engine/constants.ANOMALY_BARS` 是同一组数：引擎纯函数不读文件，参数表是记录视图；**改一边必须同步另一边**，`tests/test_anomaly_params.py` 会逐字段比对
8. sim 的持续型异常是「触发瞬间一次结算总倍率」，DoT 逐跳时序**没有**建模；写报告时只能说总伤等价，不能声称逐跳对齐
9. 排轴的 `mv` 是按 `prof.shares` 分配出来的**预算值**，不是逐招真实倍率；报告里不能写成「解包倍率」
10. 数据集里的 **队伍增益基线**（`dmg_bonus 0.78` / `atk_pct 0.44`）是**校准值**，专门用来让反超点落回 1000–1300；它比的是「同一基线下的三盘排序」，不是绝对 DPS。没有它，反超点会被推到 20 000 敌防
11. 扰动会**同时**改特征与标签：覆盖率缩放增益基线、轴损进 `cycle_sec`。所以比较三盘必须在**同一扰动档位内**做（`build_sample_rows` 已经这么实现），划分也必须让同一底稿的 3 盘 × 3 扰动同组
12. E6 的真值交点四队都在 1196，因为增益基线是逐队相同的 `TeamBuff`；不要把它当成「五队机制差异」的证据，逐队差异要等队友系统落地
13. 锋御 `cs2` 的截断（`clamp(CR−1, 0, 1)`）曾经写漏下限，CR<100% 时直接少算 25%——边界测试必须覆盖 CR<100%（G12b/G12c）
14. E10 的代理模型只对**训练分布附近**的词条分配可信：训练集是 CR10/CD10/ATK8，全堆攻击或全堆暴伤属外推，模型 top-1 会崩（regret 12–19%）。E10 的结论必须写成「仿真穷举给出的最优」，而不是「模型找到的最优」

## 验收门（任何时候都成立）

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q
```

红一条 = 偏离了 `_refs` 的公式，先查引擎再查测试。