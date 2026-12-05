# 交接说明（HANDOFF）

> 给下一个对话的代理：**先读这份，再动代码**。仓库里的 `AGENTS.md` + `specs/` + 本文件已包含全部上下文，不需要用户重新解释。

## 一句话现状

规格已定稿并对齐 `_refs/` 三个参考仓；引擎公式层与数据契约层已落地；**23 条测试全绿**；下一步是补参数表与排轴。

## 必读顺序

1. [`AGENTS.md`](../AGENTS.md) —— 项目契约：技术栈、目录边界、数据契约、GPL 红线、完成定义
2. [`specs/01-etl-schema.md`](../specs/01-etl-schema.md) —— 字段契约与白名单
3. [`specs/02-combat-engine.md`](../specs/02-combat-engine.md) —— 公式宪法（Z1–Z9）与黄金测试 G1–G15
4. [`specs/03-analysis-experiments.md`](../specs/03-analysis-experiments.md) —— 实验矩阵 E1–E13、图表 F1–F15
5. [`docs/PROGRESS.md`](PROGRESS.md) —— 进度与验收记录

## 已完成（提交 `654ae40`）

| 层 | 内容 | 位置 |
| :--- | :--- | :--- |
| 规格 | 01 字段契约 / 02 公式 / 03 实验，已按参考实现校准 | `specs/` |
| 引擎 | 防御、暴击、直伤、命破、锋御、异常、紊乱、极性紊乱 | `src/engine/` |
| 契约 | Pydantic v2 模型，`frozen + extra="forbid"` | `src/schema/` |
| 测试 | G1–G15 + 8 条 schema 约束 | `tests/` |

## 关键决策（不要重新讨论）

- **实验队伍 5 支**：`t_miyabi`（星见雅+南宫羽+柚叶）、`t_yixuan`（仪玄+琉音+卢西娅）、`t_ye`（叶瞬光+琉音+千夏）、`t_remielle`（蕾米埃尔+普罗米娅+菲欧妮）、`t_wanchang`（挽昼+知更鸟+诺姆）
- **艾莲+莱卡恩+苍角**：保留为 oracle 锚定队，**不进入训练集**，只用于 `02 §13` 的排序校验
- **E12 环境聚类**：选做，不并入验收；**E13 参数敏感性**必修
- **属性覆盖**：只有 冰/以太/物理/火 + 流明，**没有电与风**，报告中不得写“全属性覆盖”
- **数据规模**：约 1.3k 底稿 / 3.8k 行

## 环境

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q    # 23 passed
```

- 不要用 PATH 上的 `python`（那是 3.14 的全局环境）
- 已装：pytest 9.2.0、pydantic 2.14.4、pandas 3.1.2、torch 2.11.0+cu130
- 待装：matplotlib、scikit-learn、shap、pyarrow（到对应步骤再装）
- pandas 是 3.x 大版本，遇到类型怪异先怀疑它

## 下一步（按顺序）

1. **`data/params/agents.csv`**：14 名代理人面板。星见雅、叶瞬光、千夏、普罗米娅、挽昼这 5 人只有 GPL 仓有数据，必须逐字段手工摘取并标 `source`，**禁止脚本整表导出**
2. `data/params/anomaly.yaml`：八条异常条规格（`02 §6.2` 表已给全）
3. `src/sim/`：时间轴状态机 + 单队单盘冒烟（先跑出 1 行样本）
4. `data/rotations/*.yaml`：5 队排轴（最大工作量）
5. 扩样 → 建模 → E1–E13

## 五个坑

1. `_refs/` 是**双层目录**且 2.7 GB —— 已在 `.gitignore`，永远别 `git add -f`
2. GPL 仓只提取数学关系与数值，**不许复制源码/结构/命名**
3. 锋御、异放、极性紊乱、异常等级系数都是 `provisional`，结论必须过 E13 才能写死
4. 命破的 `sheer_dmg()` 签名里**没有** `def_m` 参数——这是刻意的
5. `03 §3.1` 的清洗章节是报告模板硬性要求，写报告时不能省

## 验收门（任何时候都成立）

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q
```

红一条 = 偏离了 `_refs` 的公式，先查引擎再查测试。