# 01 · ETL 与字段契约

> 状态：v0.1（待评审） · 上游依据：[AGENTS.md](../AGENTS.md) · [三仓核查](../docs/绝区零课程设计_三仓核查与开发建议.md)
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

`RotationDef` 是排轴契约，字段：`actions[]`，每项含 `actor`、`move_id`、`tag`(SkillTag)、`duration_sec`、`hits[]`（`mv` 与 `count`）、`daze`、`buildup`、`energy_gain`、`decibel_gain`、`field_time_sec`、`assist_points_delta`。整轴输出 `cycle_sec` 与逐动作期望伤害；**动作序列一经冻结，采样期间不得变动**。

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
| `bangboo_id` | `str` | 空串 = 无邦布 |

> 敌方 60 级后 `enemy_def` 不再随等级增长（952.8 即 60 级首领值）；`level` 仅影响其余口径，禁止用等级去推导防御。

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
- 队伍组：`team_id`（one-hot）、`carry_id`、`effective_element`、`extra_ability_*`、`buff_uptime_*`
- 轴组：`rotation_id`、`field_time_share_*`、`disorder_freq_per_cycle`、`assist_count`、`ult_count`
- 环境组：`enemy_def`、`res_*`、`daze_threshold`、`stun_duration_sec`、`weather_id`、`bangboo_id`

**硬禁入特征**：`total_dmg`、任一槽位/技能伤害、`cycle_sec`、`direct_share`、`anomaly_share`、`first_stun_sec`、`best_slot5`、`dps_gap_vs_best`。违规由 `tests/test_no_leakage.py` 断言（按列名与相关性双向检查）。

## 7. 采样计划

固定 5 支队伍（见 03 §2），每队：

```
5 队 × 3 种 5 号盘（属伤/穿透/攻击；命破队额外 HP%）
    × 7 档敌防（600/953/1200/1588/2000/2500/3000）
    × 3 种抗性剖面（弱点/中立/逆抗）
    × 2 天气（无/开）
    × 2 邦布（带/不带）
    = 约 1.3k 底稿
每底稿再抽 3 个扰动样本（受击/闪避导致的轴损、Buff 覆盖率抖动）
    ≈ 3.8k 行
```

**扰动必须进入仿真**（影响标签与特征双方），不得只给特征加噪声——否则标签与物理过程脱钩，模型学到的是假映射。

## 8. 落盘与校验

- 主数据：`data/processed/samples.parquet` + `schema.json` + `dictionary.json`（列名、单位、范围、来源）。
- 原始场景：`data/scenarios/*.yaml`（人可读，可 diff）。
- 校验入口：`python -m src.etl.validate --strict`，检查：列类型、枚举合法、百分比 ∈[0,1]、`discs` 长度=6、外键存在、标签非负、禁止列不出现。
- 划分：按 `base_recipe_id`（底稿）分组 70/15/15，`group_key` 必填；同一底稿的 3 种盘与 3 个扰动样本必须同组。

## 9. 验收清单

- [ ] 5 支队伍可被 `TeamComp` 完整表达，成员顺序与主 C 字段正确
- [ ] 每个样本行可取回 `source_commit` 与 `seed`，重跑得到逐位相同的行
- [ ] 只换 5 号盘时，除 `disc5_choice`/`sample_id`/标签外所有列逐字节相同
- [ ] 禁止列在特征矩阵中不存在（自动化测试）
- [ ] `dictionary.json` 覆盖率 100%，每条常量有 `status`
- [ ] 任一行都能追到 `data/params` 中的取值记录
