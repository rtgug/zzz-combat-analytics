# 01 · ETL 与字段契约

> 状态：v0.4（2026-12-05 新增 §4.6.1/§4.6.2 参数表字典；§4.3 排轴字段改单 `mv`） · 上游依据：[AGENTS.md](../AGENTS.md) · [三仓核查](../docs/绝区零课程设计_三仓核查与开发建议.md)
> 本规格定义“什么数据可以进入项目、以什么形态进入、谁能读写”。`src/etl/` 与 `src/schema/` 必须逐条实现本文；口径冲突时改本文并留痕。

## 1. 范围

覆盖三件事：**静态参数**（代理人/音擎/驱动盘/敌人/邦布/天气）、**场景配置**（队伍+配装+环境+扰动）、**样本行**（特征 + 标签 + 溯源）。

不覆盖：仿真算法（见 [02-combat-engine.md](02-combat-engine.md)）、实验设计与指标（见 [03-analysis-experiments.md](03-analysis-experiments.md)）。

## 2. 数据源与授权边界

| 来源 | 许可 | 允许用途 | 禁止 |
| :--- | :--- | :--- | :--- |
| `_refs/_refs/ZenlessData` | 仓内无 LICENSE | 字段身份核对、数值区间抽查 | 整库搬运、批量解析 `TextMap` |
| `_refs/_refs/ZZZ_DMG_OPT` | MIT | 公式对拍、参数表取数（保留声明） | 当作 3.4 真值（其表标注 3.0/3.3） |
| `_refs/_refs/zzz-dmg-calculator` | GPL-3.0-only | **仅**黑盒输出作 oracle 与排序校验 | 复制源码/数据文件、逐行翻译 |

**取值原则**：数值是事实，可独立整理；但每一条进入 `data/params/` 的数值必须带 `source` 与 `verified_on`（见 §4.6）。同一字段只允许一个主来源，变更写进 `docs/PROGRESS.md`。

## 3. 实体与模块

```
src/schema/
  enums.py        # Element / Specialty / SkillTag / SlotMain
  agent.py        # AgentProfile, CoreRank
  gear.py         # WEngineProfile, DiscSetProfile, DiscSlot, Loadout
  team.py         # TeamComp, RotationDef
  enemy.py        # EnemyEnv, StageEnv, BangbooUnit, WeatherBuff
  sample.py       # Scenario, SampleFeatures, SampleLabels, SampleRow
  dataset.py      # DatasetMeta, SplitSpec
```

依赖方向：`enums ← agent/gear ← team ← sample ← dataset`。全部 `BaseModel`，`ConfigDict(frozen=True, extra="forbid")`。**任何跨模块调用只接受模型实例，禁止裸 `dict`。**

> **命名刻意避开 GPL 参考仓**：`AgentDef` / `DiscPiece` / `DiscSetDef` / `BangbooDef` 是该仓 `types/index.ts` 的接口名，本项目统一加 `Profile`/`Slot`/`Unit` 后缀以示区分。这不改变功能，但可避免“同名即同构”的误判，也便于报告里划清边界。

## 4. 字段契约

### 4.1 代理人 `AgentProfile`

| 字段 | 类型 | 单位/取值 | 说明 |
| :--- | :--- | :--- | :--- |
| `agent_id` | `str` | 键名，如 `ellen` | 与 `ZZZ_DMG_OPT` 键对齐，便于对拍 |
| `name_zh` / `name_en` | `str` | — | 中文名仅用于图表与报告 |
| `element` | `Element` | `physical/fire/ice/electric/ether/wind/lumiflux` | `lumiflux` 无独立抗性，见 §5.1 |
| `specialty` | `Specialty` | `attack/anomaly/rupture/armorer/stun/support/defense` | 命破=`rupture`，锋御=`armorer` |
| `faction` | `str` | — | 额外能力判定用 |
| `level` | `int` | 60（固定） | 课程实验统一满级 |
| `base_hp` | `float` | 面板白字 | 生命白字，**不含**核心加成 |
| `base_atk` | `float` | 面板白字 | 攻击白字，**不含**核心加成；02 §3.1 的“基础白字”即此字段 |
| `base_def` | `float` | 面板白字 | 防御白字；锋御伤害基数读此字段（**不是**敌方防御） |
| `impact` | `float` | — | 冲击力，失衡速率 |
| `energy_regen` | `float` | /s | 自动回能 |
| `anomaly_mastery` | `float` | 面板值 | 积蓄速度，见 02 §6.1 |
| `anomaly_proficiency` | `float` | 面板值 | 异常伤害倍率，见 02 §6.2 |
| `core_rank` | `int` | 0–6 | A–F，核心被动档位 |
| `core_stats` | `CoreStats` | 模型 | 核心提供：`base_atk_bonus`（吃 ATK%）、`flat_atk`、`crit_rate`、`crit_dmg`、`hp_pct` 等；两类攻击不得混用 |
| `sheer_force_hp_conv` | `float` | 0–1 | 命破专属，HP→贯穿力转化率 |
| `lac_dmg_base` | `float` | 倍率小数 | 锋御专属“基础撕裂伤”（挽昼/克拉蕾 1.5）；常规职业为 0 |

### 4.2 配装 `Loadout`

| 字段 | 类型 | 约束 |
| :--- | :--- | :--- |
| `agent_id` | `str` | 外键 |
| `engine` | `EngineRef` | `engine_id` + `refinement` 1–5（0 = 无音擎） |
| `discs` | `tuple[DiscSlot, ...]` | 长度必须 6，槽位 1–6 不重复 |
| `disc_sets_4pc` / `2pc` | `str` | 由 6 件盘唯一反推，**不得手工填写** |

`DiscSlot`：`slot`(1–6)、`set_id`、`main_stat`（`SlotMain` 枚举）、`main_value`、`subs`（`SubStatAllocation`，锁定规则见本节末）。

**对照实验锁**：`loadout` 内必须能表达“完全锁定”状态——`disc_auto=False`、`sub_auto=False`、`sub_alloc_mode="custom"`，副词条固定 `{"CR":10,"CD":10,"ATK%":8}`（来自三仓核查 §5.1）。只允许一个字段变化：`disc5_choice`。

### 4.3 队伍与轮转 `TeamComp` / `RotationDef`

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `team_id` | `str` | 如 `t_miyabi`（见 03 §2 的五支队伍） |
| `members` | `tuple[str, str, str]` | **有序**，位置 0/1/2 决定切换与流明继承 |
| `carry_id` | `str` | 主 C（换 5 号盘的那一位） |
| `rotation_id` | `str` | 指向 `data/rotations/{id}.yaml` |
| `extra_ability` | `dict[str, bool]` | 显式登记额外能力是否点亮，禁止隐式推断 |
| `bangboo` | `BangbooUnit \| None` | 邦布是**队伍配置**的一部分（02 §9.1）；`None` = 不带邦布，样本表 `bangboo_id` 落空串 |

**队伍配置档**：同一支队伍（`team_id`）可以有两个配置档——专属邦布与不带邦布，二者共用成员 / 排轴 / 配装，
只差 `bangboo`。派生标识 `team_config_id = "{team_id}#{bangboo_id}"`（不带邦布写 `none`），
进 `sample_id` 与 `base_recipe_id`；`team_id` 本身仍只有 5 个取值（模型 one-hot 不变）。

`RotationDef` 是排轴契约，字段：`actions[]`，每项含 `actor`、`move_id`、`tag`(SkillTag)、`duration_sec`、`mv`、`daze`、`buildup`、`energy_gain`、`energy_cost`、`decibel_gain`、`field_time_sec`、`assist_points_delta`。整轴输出 `cycle_sec` 与逐动作期望伤害；**动作序列一经冻结，采样期间不得变动**。

**排轴文件**：一队一文件 `data/rotations/r_{team}.yaml`，由 `src.etl.rotations.load_rotations()` 读入；
文件名必须与 `rotation_id` 一致，`team_id` 必须与 `TeamComp.team_id` 一致，动作里的 `actor` 必须属于该队。
排轴是**自编数据**（非游戏实测、非参考仓导出），口径（时长取 `commitSec`、倍率按 `prof.shares` 分配、失衡/积蓄档位）
写在 `data/rotations/README.md`；档位与排轴属 `provisional`，报告须声明。

> 早期版本把倍率写成 `hits[]`（`mv` + `count`）。实际实现改为「单动作一段 `mv` + 动作级 `daze`/`buildup` 总量」：引擎是期望值口径、一个动作只对应一个 actor 面板，逐段拆分在数值上等价，留着反而产生未被使用的字段。等出现「同一动作内 Buff 变化或异常快照」的需求时再扩回 `hits[]`，届时按 §3 升 `schema_version`。

### 4.4 敌人与环境 `EnemyEnv` / `StageEnv`

| 字段 | 类型 | 取值/说明 |
| :--- | :--- | :--- |
| `enemy_id` | `str` | 首领或训练桩 |
| `level` | `int` | 60–70 |
| `enemy_def` | `float` | 敌方防御；952.8 为 60 级首领基准，600/953/1200/1588 为实验点 |
| `res` | `dict[Element, float]` | 弱点记负（−0.20 → ×1.20），抗性记正 |
| `daze_threshold` | `float` | 韧性上限，基准 4200 |
| `stun_duration_sec` | `float` | 基准 12.0 |
| `stun_dmg_multiplier` | `float` | 基准 1.5 |
| `anomaly_gauge_base` | `float` | 物理 1200，其余 1000 |
| `buildup_resist_growth` | `float` | 每次异常后积蓄条膨胀率，见 02 §6.1 |
| `weather_id` | `str` | 空串 = 无天气 |

> 敌方 60 级后 `enemy_def` 不再随等级增长（952.8 即 60 级首领值）；`level` 仅影响其余口径，禁止用等级去推导防御。
>
> **邦布不在环境里**：`EnemyEnv` 与 `StageEnv` 都**不再**持有邦布（B4 重构，02 §9.1）。
> `StageEnv` 现在只剩 `weather`；样本表的 `bangboo_id` 列改由队伍配置提供，空串 = 不带邦布。

### 4.5 标签 `SampleLabels`（三头输出）

| 字段 | 类型 | 定义 | 是否可作特征 |
| :--- | :--- | :--- | :--- |
| `cycle_dps` | `float` | 一轮稳态伤害 ÷ `cycle_sec` | 否（主标签） |
| `first_stun_sec` | `float` | **真实触发**的首次失衡时刻；未触发记 `NaN` | 否 |
| `direct_share` | `float` | 直伤 ÷ 总伤 | 否 |
| `anomaly_share` | `float` | 异常+紊乱+涡流+耀化 ÷ 总伤 | 否 |
| `best_slot5` | `SlotMain` | 三选一中 DPS 最高者（组内比较得到） | 否 |
| `dps_gap_vs_best` | `float` | 相对最优盘的 DPS 差（用于 regret） | 否 |

`first_stun_sec` **必须**取时间轴里真实触发的失衡事件；不得使用“循环 52% 处”之类的回退估算（该回退值仅是模拟器的占位，见三仓核查 §6）。

### 4.6 溯源与元数据（每行必带）

`source_commit`、`sim_version`、`engine_version`、`seed`、`schema_version`、`generator`（`sim`/`oracle`）、`created_at`。

`data/params/*.yaml` 每条记录：`value`、`unit`、`source`（仓名+提交号或文档节号）、`verified_on`、`status` ∈ {`verified`, `provisional`, `unverified`}。

#### 4.6.1 代理人参数表 `data/params/agents.csv`

`data/params/*.yaml` 之外唯一的 CSV 例外：21 名代理人的 Lv.60 面板，**逐字段手工摘录**（禁止脚本整表导出），
由 `src.etl.params.load_agent_records()` 在 ETL 边界校验并转成 `AgentProfile` + `ParamProvenance`。

| 列 | 类型 | 含义 |
| :--- | :--- | :--- |
| `agent_id` | str | 优先与 `ZZZ_DMG_OPT` 的键对齐；该仓无数据的行用官方英文名小写下划线 |
| `name_zh` / `name_en` | str | 仅用于图表与报告 |
| `element` / `specialty` | enum | §4.1 的取值域 |
| `faction` | str | 上游阵营键（`section_6`、`krampus`、`roscaelifer`…），不写中文全称 |
| `level` / `core_rank` | int | 本实验固定 60 / 6（核心满级 F） |
| `base_hp` / `base_atk` / `base_def` / `impact` | float | Lv.60 面板白字 |
| `energy_regen` / `anomaly_mastery` / `anomaly_proficiency` | float | **面板值**（含上游已并入的核心加成） |
| `core_base_atk_bonus` / `core_flat_atk` / `core_crit_rate` / `core_crit_dmg` / `core_hp_pct` | float | 一一映射 `CoreStats`；比率存 0–1 小数 |
| `sheer_force_hp_conv` / `lac_dmg_base` / `polarity_fraction` | float | 命破 / 锋御 / 极性紊乱专属（§4.1、02 §3.2、§3.3、§7.5） |
| `panel_basis` | enum | `explicit` = `base_atk` 为纯白字、核心白字单列；`merged` = 上游只公布合并面板，核心白字已含在 `base_atk` 里，此时 `core_base_atk_bonus` 必须为 0 |
| `status` | enum | `ParamStatus`；`provisional` 行进 E13 敏感性扫描 |
| `source` / `source_record_id` / `upstream_key` / `source_ref` / `verified_on` / `note` | str / date | 溯源：仓名+提交号、上游行 id、对拍键、文件行号、核对日期、机制备注 |

约定：

1. **面板 CR 不入表**：最终 CR = 0.05（游戏常量）+ `core_crit_rate` + 盘/增益，避免同一数值存两处。
2. 两种 `panel_basis` 对 `atk_panel = (base_atk + 核心白字) × (1 + ATK%)` **数值等价**，差别只在口径可追溯性；
   `merged` 行若再填 `core_base_atk_bonus` 会被读取入口拒绝（防重复计入）。
3. 增删列 = 改本节 + `AGENT_COLUMNS` + `tests/test_params_agents.py` 三处同步，列顺序即契约。
4. 取数只做**定点读取**：`_refs` 里只看 `src/data/defaults.ts` 的 `AgentDef` 行与 `zzz_dmg_calc/data/agents.json` 的对应键，
   不做整表解析、导出或统计。

#### 4.6.2 异常条参数表 `data/params/anomaly.yaml`

八条属性异常条 + 异常/紊乱/极性紊乱/耀化的标量参数；一条记录 = 一条异常条规格或一个标量参数，
两者都带 `source` / `source_ref` / `verified_on` / `status`。读取入口 `src.etl.anomaly.load_anomaly_params()`
读入后立即 `model_validate()`。

| 节点 | 字段 | 含义 |
| :--- | :--- | :--- |
| 根 | `schema_version` / `updated_on` | 整数版本 + 最后核对日期 |
| 根 | `global_params[]` | 标量参数：`key`、`value`、`unit`、溯源四件套、`note` |
| 根 | `bars[]` | 异常条：`bar`(枚举)、`zh_name`、`kind`(`instant`/`dot`)、`base_mv`、`base_gauge`、`base_duration_sec`、`tick_interval_sec`、`tick_mv`、`disorder_step_sec`、`disorder_tick_mv`、溯源四件套、`note` |

硬约束（读取入口强制）：

1. `bars` 必须覆盖 `AnomalyBar` 全部 8 个取值且不重复；`global_params` 的 `key` 不重复。
2. `instant` 条不得带跳伤（`tick_interval_sec = tick_mv = 0`）；`dot` 条必须满足
   `round(base_duration_sec / tick_interval_sec) × tick_mv == base_mv`（容差 1e-9）——
   把「每跳 × 跳数 = 总倍率」的算术错误挡在 ETL 边界。
3. 倍率存小数（792% → 7.92）；时间一律秒，后缀 `_sec`。

与 `src/engine/constants.ANOMALY_BARS` 的关系：引擎保持纯函数、常量内联（02 §1「无 I/O」），
参数表是同一组数的**记录视图**；`tests/test_anomaly_params.py` 逐字段比对两边，单侧改动即变红。
**故意不落盘**：02 §7.2 涡流表（5 支实验队伍无风属性）、§7.4 异放 `mv_per_10_ap`（进 `abloom.yaml`）、
异常条附带的 debuff（畏缩/霜寒/冰焰）。

#### 4.6.3 邦布参数表 `data/params/bangboos.yaml`

邦布是**队伍配置**的一部分（02 §9.1），八条通道的数值全部落在这里，读取入口
`src.etl.bangboos.load_bangboos()`，读入即 `model_validate()`。

| 节点 | 字段 | 含义 |
| :--- | :--- | :--- |
| 根 | `schema_version` / `updated_on` | 整数版本 + 最后核对日期 |
| 根 | `bangboos[]` | 一只邦布：`bangboo_id`、`name_zh`、`element`、`rank`、`camp` + 八个通道 + 溯源四件套 + `note` |
| 通道 | `daze_bonus` / `team_dmg` | 比率小数（0.045 = +4.5%），02 §9.2 |
| 通道 | `team_atk_flat` / `team_sheer` / `team_ap` / `er_flat` | 绝对值（固定攻击 / 贯穿力 / 精通 / 能量点） |
| 通道 | `chain_mv` | **倍率小数**（参考仓记 510 → 本表 5.10，§5.5） |
| 通道 | `elem_buildup` | `{Element: ratio}`，值是**条阈值的比例**（0.18 = 一条的 18%），02 §9.4 |

硬约束（读取入口强制）：

1. `bangboo_id` 唯一、非空；`chain_mv`、`daze_bonus` 等均为非负。
2. `elem_buildup` 的比例 ∈ [0, 1]，且每条比例对应一个 `Element` 枚举值（不认 `frost`——霜灼是星见雅的专属条，不是属性）。
3. 溯源四件套缺一即拒（`source` / `source_ref` / `verified_on` / `status`）。

与引擎的关系：引擎保持纯函数、无 I/O（02 §1）；`BangbooUnit` 由 ETL 构造后随 `TeamComp` 传入，
`src/sim/panel.py` 只读字段、不读文件。**五只邦布覆盖全部八个通道**是本表的设计要求（03 §8 的 E8 要用它做消融）。

### 4.7 机制扩展字段（按参考实现补齐）

参考仓已实装命破、锋御、异常双暴与衰减积蓄，以下字段必须进入契约，否则引擎无法复现：

| 字段 | 类型 | 归属 | 用途 |
| :--- | :--- | :--- | :--- |
| `def_panel` | `float` | 派生 | 锋御基础区：`base_def × (1 + def_pct) + 250 × 核心系数 + flat_def` |
| `def_pct` / `flat_def` | `float` | 配装/增益 | 防御百分比与固定防御 |
| `lac_dmg_base` | `float` | 面板 | 锋御基础撕裂伤（见 §4.1） |
| `lac_dmg` | `float` | 增益汇总 | 队友 / 套装 / 场地撕裂伤，**加性**进入 `L` |
| `sharp_dmg` | `float` | 增益汇总 | 锐利，**独立乘区**，不与 `dmg_bonus` 相加 |
| `dmg_anom` / `dmg_disorder` | `float` | 增益汇总 | 异常与紊乱增伤，同一括号内加和 |
| `anomaly_crit_rate` / `anomaly_crit_dmg` | `float` | 增益汇总 | 异常双暴，默认 0 / 0（菲欧妮类提供） |
| `dmg_abloom` / `abloom_mv` | `float` | 增益/角色 | 异放独立括号与角色倍率（02 §7.4） |
| `polarity_fraction` | `float` | 角色 | 极性紊乱比例，默认 0.15（南宫羽 0.25，02 §7.5） |
| `abloom_def_ignore` | `float` | 增益汇总 | 异放专属无视防御（普罗米娅 0.40） |
| `anom_threshold_scale` | `float` | 环境 | 积蓄阈值缩放，**下限 0.5** |
| `stun_dmg_bonus` | `float` | 增益汇总 | 加性叠加到 `stun_dmg_multiplier` |
| `decibel_sync` | `enum` | 队伍 | `aligned` / `double_ult` / `sequential`，决定喧响初值与增速 |

> 这些字段只描述“落在哪个括号”，不描述数值来源；数值一律进 `data/params/` 并标注状态。

## 5. 计量与命名规约

1. **百分比一律存小数**：30% → `0.30`；字段名不带 `%`。
2. 时间单位秒，后缀 `_sec`；金额类比率后缀 `_ratio`；计数用 `_count`。
3. 全 `snake_case`；枚举值小写下划线；`agent_id` 不加前缀。
4. 浮点统一 `float64`；金额类中间量保留全精度，落盘保留 6 位小数。
5. `mv`（技能倍率）存**倍率小数**（792% → `7.92`），不是百分数。
6. **一名一义**：同一概念全项目只允许一个英文字段名。02 的公式符号必须按下表映射，实现中不得另造别名（如 `b_atk`、`attack_percent`、`PEN_ratio2`）。

| 概念 | 唯一字段名 | 02 公式符号 | 易错点 |
| :--- | :--- | :--- | :--- |
| 基础攻击（白字） | `base_atk` | 基础白字 | 与最终攻击分离 |
| 局内百分比攻击 | `atk_pct` | ATK% | 只乘白字，不乘固定攻击 |
| 固定攻击 | `flat_atk` | 固定攻击 | 不吃 ATK% |
| 最终攻击 | `atk_panel` | ATK | 派生量，不单独存储 |
| 暴击率 / 暴伤 | `crit_rate` / `crit_dmg` | CR / CD | 存小数 |
| 穿透率 | `pen_ratio` | pen_ratio | **不是** `pen`（`pen_flat` 才是固定穿透） |
| 固定穿透 | `pen_flat` | pen_flat | — |
| 减防 | `def_red` | def_red | 与穿透乘算，不相加 |
| 属性掌控 | `anomaly_mastery` | AM | 只影响积蓄速度 |
| 属性精通 | `anomaly_proficiency` | AP | 只影响异常伤害 |
| 增伤 | `dmg_bonus` | DMG% | 同括号加和 |
| 敌方易伤 | `dmg_taken` | DMG_taken | 独立括号 |
| 敌方防御 | `enemy_def` | enemy_def | **不是** `base_def` |
| 敌方抗性 | `res` | res | 弱点为负 |
| 失衡易伤 | `stun_dmg_multiplier` | StunMult | 加性叠加角色易伤 |
| 冲击力 | `impact` | Impact | 失衡速率 |
| 贯穿力 | `sheer_force` | SF | 命破专用，跳过防御 |
| 局内防御 | `def_panel` | combat_def | 锋御的基础区，**不是** `base_def` |
| 撕裂伤 | `lac_dmg` | L | 锋御专属，替代暴伤 |
| 锐利 | `sharp_dmg` | sharp | 独立乘区，不与 DMG% 相加 |

### 5.1 流明（Lumiflux）特殊规则

`element=lumiflux` 的代理人没有独立抗性与 5 号属伤盘；其伤害按**队伍顺序中的下一位**继承属性。ETL 必须产出派生字段 `effective_element`（六元素之一）并冻结进样本行，仿真侧不得在运行时再猜。

### 5.2 命破（Rupture）特殊规则

命破伤害吃贯穿力，**完全跳过防御乘区**；`sheer_force = 0.30 × atk_panel + sheer_force_hp_conv × hp_panel`（系数存于 `AgentProfile`）。ETL 需为命破行额外保留 `sheer_force` 面板值与 `def_ignored=True` 标记。

## 6. 输入白名单与泄漏防线

**特征矩阵白名单**（`specs/01` 冻结，新增需改本文）：

- 面板组：`atk_panel`（派生：最终攻击）、`atk_pct`、`flat_atk`、`crit_rate`、`crit_dmg`、`pen_ratio`、`pen_flat`、`dmg_bonus`、`anomaly_mastery`、`anomaly_proficiency`、`impact`、`energy_regen`、`hp_panel`、`sheer_force`
- 队伍组：`team_id`（one-hot）、`carry_id`、`effective_element`、`extra_ability_*`、`buff_uptime_*`、`bangboo_id`（one-hot，来自队伍配置）
- 轴组（2026-12-05 落地为具体列）：`rotation_id`、`field_time_share_carry`、`dead_time_sec`、`buff_uptime_mean`、`disorder_freq_per_cycle`、`ult_count`
- 环境组：`enemy_def`、`res_*`、`daze_threshold`、`stun_duration_sec`、`weather_id`

**硬禁入特征**：`total_dmg`、任一槽位/技能伤害（含 `bangboo_dmg`）、`cycle_sec`、`direct_share`、`anomaly_share`、`first_stun_sec`、`best_slot5`、`dps_gap_vs_best`。违规由 `tests/test_no_leakage.py` 断言（按列名与相关性双向检查）。

## 7. 采样计划

固定 8 支队伍（见 03 §2），每队两个配置档（专属邦布 / 不带，02 §9.1）：

```
8 队 × 2 队伍配置档（专属邦布 / 不带）
    × 3 种 5 号盘（属伤/穿透/攻击；命破队额外 HP%）
    × 7 档敌防（600/953/1200/1588/2000/2500/3000）
    × 3 种抗性剖面（弱点/中立/逆抗，七种属性全列）
    × 2 天气（无/开）
    = 672 底稿（16 × 42）
每底稿再抽 3 个扰动样本（受击/闪避导致的轴损、Buff 覆盖率抖动）
    = 6 048 行
```

> 邦布不进环境轴：环境只剩 `敌防 × 抗性 × 天气`（7×3×2 = 42 格），邦布在队伍配置档上二选一。

**扰动必须进入仿真**（影响标签与特征双方），不得只给特征加噪声——否则标签与物理过程脱钩，模型学到的是假映射。

**扰动落地口径**（2026-12-05）：

- 三个档位写在 `data/scenarios/perturbations.yaml`（`p0` 无扰动 / `p1` 两次闪避+一次受击+覆盖率九成 / `p2` 四次闪避+三次受击+覆盖率七成五），均为自编档位。
- **轴损**：每受击 +0.35 s、每闪避 +0.25 s 的空转时间（`DEAD_TIME_PER_HIT` / `DEAD_TIME_PER_DODGE`），直接加进 `cycle_sec` 且不产生伤害 → 特征 `dead_time_sec`、`field_time_share_carry` 与标签 `cycle_dps` 同步变化。
- **覆盖率**：`team_buff` 的覆盖率缩放队伍增益基线（`dmg_bonus` 与 `atk_pct` 同缩）→ 特征 `dmg_bonus` / `atk_pct` / `buff_uptime_mean` 与标签同时变化。
- **主键**：`sample_id = hash(team_id, loadout_id, enemy_env_id, disc5_choice, perturbation_id)`——扰动档位必须进主键，否则同一配装的三个扰动会撞 id。
- `best_slot5` / `dps_gap_vs_best` 在**同一扰动档位内**比较三种盘得到；`base_recipe_id` 不含扰动，所以同一底稿的 3 盘 × 3 扰动仍同组（70/15/15 划分不泄漏）。

## 8. 落盘与校验

- 主数据：`data/processed/samples.parquet` + `schema.json` + `dictionary.json`（列名、单位、范围、来源）。
- 原始场景：`data/scenarios/*.yaml`（人可读，可 diff）。
- 校验入口：`python -m src.etl.validate --strict`，检查：列类型、枚举合法、百分比 ∈[0,1]、`discs` 长度=6、外键存在、标签非负、禁止列不出现。
- 划分：按 `base_recipe_id`（底稿）分组 70/15/15，`group_key` 必填；同一底稿的 3 种盘与 3 个扰动样本必须同组。

**场景与数据集（2026-12-05 落地）**

- 原始场景 `data/scenarios/`：`teams.yaml`（成员/主 C/排轴 + 队伍增益基线 + **邦布与消融档**）、`loadouts.yaml`（14 套基础配装）、`environments.yaml`（敌防 7 档 × 抗性 3 剖面 × 天气 2 = 42 格）、`perturbations.yaml`（3 档扰动），口径写在 `data/scenarios/README.md`；邦布数值在 `data/params/bangboos.yaml`（§4.6.3）。
- 采样入口：`python -m src.sim`（`src/sim/__main__.py`）→ `data/processed/samples.csv` + `run_meta.json`（行数、网格、参数表哈希）。
- 样本表列契约：`src.sim.dataset.DATASET_COLUMNS`（**53 列**：主键/特征/标签/溯源），改列必须同步本节与 `tests/test_dataset.py`；
  邦布重构**不改列**——`bangboo_id` 仍在原位，只是取值改由队伍配置提供（空串 = 不带邦布）。
- **队伍增益基线** `TeamBuff`：队友/套装/音擎里尚未逐角色建模的增益，用 `dmg_bonus` 与 `atk_pct` 两个括号表示，取校准值使 5 号盘反超点落在 02 §13 的 1000–1300；在三盘之间保持不变，只影响括号稀释程度，敏感性进 E13。
- 缺失形态：未触发失衡的 `first_stun_sec` 落盘写空串（不插补），对应 03 §3.1 的掩码训练。

## 9. 验收清单

- [ ] 5 支队伍可被 `TeamComp` 完整表达，成员顺序与主 C 字段正确
- [ ] 每个样本行可取回 `source_commit` 与 `seed`，重跑得到逐位相同的行
- [ ] 只换 5 号盘时，除 `disc5_choice`/`sample_id`/标签外所有列逐字节相同
- [ ] 禁止列在特征矩阵中不存在（自动化测试）
- [ ] `dictionary.json` 覆盖率 100%，每条常量有 `status`
- [ ] 任一行都能追到 `data/params` 中的取值记录
- [ ] 单队单盘冒烟能产出 3 行样本，且三行只差 5 号盘相关列（`tests/test_sim_sample.py`）