# 进度与实验日志

> 新对话接手请先读 [HANDOFF.md](HANDOFF.md)。
> 记录规则：每次改动写日期、做了什么、验收结果、下一步。破坏性变更（Schema 版本、数据源切换）必须写原因。

## 2026-12-05 · 骨架落地

**已完成**

- `specs/01`–`03` 三份模块规格（已按 `_refs/` 三仓对齐机制与公式）
- `src/engine/` 纯函数层：防御/暴击/直伤/命破/锋御/异常/紊乱/极性紊乱
- `src/schema/` Pydantic v2 契约层：`AgentProfile`、`Loadout`、`TeamComp`、`EnemyEnv`、`SampleRow` 等
- `tests/`：G1–G15 黄金测试 + 8 条契约约束测试
- `pyproject.toml`（pytest `pythonpath`）、`.gitignore`（`_refs/` 已排除）

**验收**

```
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   →  23 passed
```

**执行环境**

- 解释器：`D:\miniconda3\envs\visomaster\python.exe`（Python 3.12.16，torch 2.11.0+cu130）
- 本轮补装：`pytest 9.2.0`、`pydantic 2.14.4`、`pandas 3.1.2`（原环境只有 numpy 2.4.4 + torch）
- 待装（到对应步骤再装）：`matplotlib`、`scikit-learn`、`shap`、`pyarrow`

**关键口径（已与 `_refs` 核对）**

- 直伤/命破/锋御/异常/紊乱/异放/极性紊乱的乘区与参考实现一致
- 锋御基础区是**局内防御**，不吃暴伤，CR 上限 200%（G12–G14）
- 紊乱用 `floor(rem/step) × tickMv` 取整式（G7–G8）
- 极性紊乱不消耗异常条（G15）

**待办**

1. `data/params/agents.csv`：14 名代理人面板（5 名仅 GPL 仓有数据，逐字段标 `source`）
2. `data/params/anomaly.yaml`：八条异常条规格与紊乱参数
3. `src/sim/`：时间轴状态机 + 单队单盘冒烟（1 行样本）
4. 排轴 `data/rotations/*.yaml`（5 队）

**已决**

- 艾莲 + 莱卡恩 + 苍角：保留为 oracle 锚定队，不进入训练集
- E12 环境聚类：选做，不并入验收