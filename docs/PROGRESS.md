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

## 2026-12-05 · 参数表：14 名代理人面板（交接第 1 项）

**已完成**

- `data/params/agents.csv`（14 行 × 31 列）：5 队 × 3 人的 Lv.60 面板（琉音在两队复用），逐行带溯源与机制备注
  - 面板数值统一取 `zzz-dmg-calculator@ff2c063/src/data/defaults.ts` 的 `AgentDef` 行，**定点读取、手工摘录**，未做整表导出
  - 8 行的核心白字/核心暴击拆分取 `ZZZ_DMG_OPT@819b972`（`panel_basis=explicit`，`base_atk + core_base_atk_bonus` 与参考仓面板 ATK 逐位相等）
  - 6 行只有合并面板（`merged`）：星见雅、叶瞬光、千夏、普罗米娅、菲欧妮、挽昼。**原交接文档与本文件上一条的「5 人」都不准确，实为 6 人**（菲欧妮同样只在 GPL 仓有数据），已在 HANDOFF 更正
- `src/schema/params.py`：`ParamProvenance`、`AgentParamRecord`（frozen + `extra="forbid"`）。纯新增，`schema_version` 不变
- `src/etl/params.py`：参数表唯一读取入口；列顺序、枚举、百分比范围、主键唯一都在边界校验，`merged` 行误填核心白字直接报错
- `tests/test_params_agents.py`：26 条断言 = 14 组逐字段数值对齐 + 12 条结构/口径/拒绝行为
- `specs/01 §4.6.1`：参数表列字典与 `panel_basis` 口径（规格先行，v0.2）
- `data/params/README.md`：口径、来源与许可、已知偏差、复算与扩行步骤

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 49 passed
```

**遗留（不阻塞下一步，进 sim/E13 处理）**

1. 千夏：参考仓另有核心自身攻击 `+21%`（`cp_atk`），`CoreStats` 无对应字段 → `status=provisional`
2. 仪玄：核心固定生命 `+420` 折叠进 `base_hp`（对 `hp × (1+HP%)` 等价，但口径要在报告注明）
3. 挽昼：锋御面板 CR `0.338` 与基础撕裂伤 `L=1.5` 未经游戏内标定 → 进 E13

**下一步**：`data/params/anomaly.yaml`（八条异常条规格，02 §6.2 的表已给全）。

## 2026-12-05 · 异常条参数表 anomaly.yaml（交接第 2 项）

**已完成**

- `data/params/anomaly.yaml`：八条异常条规格（总倍率/跳伤/紊乱步长与每跳倍率/基础积蓄）+ 14 条标量参数
  （异常等级系数、积蓄幂指数与归一化 pivot、阈值缩放下限、紊乱基数与内置 CD、极性紊乱 AP 项、耀化 Refringe 项、异常双暴上限），逐条带 `source`/`source_ref`/`verified_on`/`status`
  - 总倍率与基础积蓄已与 `zzz-dmg-calculator@ff2c063` 的 `docs/reports/zzz-v3.4-dilution-data.json#anomBarSpecRows` 交叉核对：`baseTotalMvPct = base_mv × 100`、`baseGauge` 均 8/8 一致
  - 故意不落盘：02 §7.2 涡流表（5 支实验队伍无风属性）、§7.4 异放 `mv_per_10_ap`（进 `abloom.yaml`）、异常条 debuff 文案
- `src/schema/anomaly.py`：`AnomalyBarParam` / `AnomalyGlobalParam` / `AnomalyParams`，结构校验落地为「`instant` 不得带跳伤、`dot` 必须每跳 × 跳数 = 总倍率、8 条全覆盖、key 不重复」
- `src/schema/params.py`：抽出 `SourcedRecord` 基类（source/source_ref/verified_on/status），`ParamProvenance` 继承它再加 `source_record_id`/`panel_basis`；agents.csv 的行模型与读取行为不变
- `src/etl/anomaly.py`：`yaml.safe_load` → `AnomalyParams.model_validate()`，根节点非映射也拒绝
- `tests/test_anomaly_params.py`：18 条 = 8 组逐字段对齐 02 §6.2/§7.1 + 10 条结构与拒绝行为；另含「参数表 ↔ 引擎常量」防漂移比对与 G7/G15 由参数表复算的验证
- `specs/01 §4.6.2`：异常条参数表字段字典与硬约束（规格先行，v0.3）

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 67 passed
```

**口径说明**

- 引擎保持纯函数、常量内联（02 §1「引擎不得有 I/O」）；参数表是同一组数的记录视图，两边由测试逐字段锁定，单侧改动即变红
- PyYAML 6.0.3 环境已自带，本轮未新增依赖

**下一步**：`src/sim/` 时间轴状态机 + 单队单盘冒烟（先跑出 1 行样本）。

## 2026-12-05 · sim 层：时间轴状态机 + 单队单盘冒烟（交接第 3 项）

**已完成**

- `src/sim/panel.py`：面板装配（`AgentProfile` + `Loadout` + `StageEnv` → `Panel` / `Actor`）
  - 核心白字吃 ATK%、固定攻击不吃；5 号盘属伤进 `dmg_bonus` 括号、穿透率进防御区，两者在 `Panel` 里分列
  - 锋御 `def_panel` = `base_def × (1+def%) + 250 × 核心系数 + 固定防御`（核心系数表取自参考仓 `CORE_STAT_SCALE`）
  - 命破 `sheer_force` = 0.30 × ATK + 0.10 × HP；流明 `effective_element` 按队伍顺位解析一次并冻结
- `src/sim/timeline.py`：状态机（时钟 / 韧性 / 异常条 / 能量 / 喧响 / 支援点）
  - 事件顺序固定为 命中 → 积蓄/失衡 → 资源 → 推进时钟；触发失衡的那一段自身不吃失衡易伤
  - 紊乱按被替换条取整式结算（`floor(rem/step) × tickMv + 4.50`）、3.0s ICD 内只替换不结算、被替换条清零
  - 能量不足直接报错；喧响不足与支援点为负只告警（02 §8 的「记录缺口」口径）
- `src/sim/sample.py`：`BaseRecipe` → 三行 `SampleRow`（5 号盘三选一），`best_slot5`/`dps_gap_vs_best` 由组内比较得到
  - `sample_id = sha1(team_id, loadout_id, enemy_id, disc5_choice)`；`base_recipe_id` 作分组键（除 5 号盘外的不变量全进哈希）
  - `SampleFeatures` 只填 01 §6 白名单字段，标签类量不进特征
- `src/schema/enemy.py`：补 01 §4.4 漏掉的 `buildup_resist_growth`（默认 0，加法式，不破坏既有测试）
- `tests/`：`_kit.py` 夹具 + `test_sim_panel.py`(5) / `test_sim_timeline.py`(10) / `test_sim_sample.py`(9)，共 24 条
- 规格：02 新增 §2.3（sim 接口与口径）；01 §4.3 排轴字段改为单 `mv` 并说明 `hits[]` 为何暂不落地；01 §9 加冒烟验收项

**冒烟结果（t_miyabi，敌防 952.8，5.0s 轴：星见雅强E → 南宫羽普攻 → 柚叶普攻）**

| 量 | 值 |
| :--- | ---: |
| 单轮总伤 | 117 408.83 |
| 直伤 / 异常 / 紊乱 | 18 684.26 / 90 634.35 / 8 090.21 |
| 首次失衡 | 2.50 s（86×25 + 120×40 = 6950 ≥ 4200） |
| 三盘 DPS | 属伤 23 481.77 > 攻击 21 695.37 > 穿透 21 603.01（gap 7.6% / 8.0%） |
| 直伤占比 / 异常占比 | 0.1591 / 0.8409 |

> 冒烟轴的积蓄是刻意调高的（单动作 1200），只为在 5 秒内把异常链路跑到；正式排轴的积蓄按动作真实取值，DPS 量级会明显不同。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 91 passed
```

**已知简化（不阻塞下一步，扩样前需评估）**

1. 持续型异常在触发瞬间一次结算总倍率，DoT 逐跳时序未建模（总伤等价，时序不严格）
2. 失衡期内韧性条不累积、不模拟回充
3. 喧响/支援点只记账与告警，不反向限制可选动作
4. `enemy.anomaly_gauge_base` 暂未使用（与 02 §6.1 的异常条基础积蓄重复）
5. 邦布/天气只接了面板与括号入口，尚未接邦布的独立伤害与积蓄

**下一步**：`data/rotations/*.yaml`（5 队排轴，最大工作量）。

## 2026-12-05 · 五队排轴 data/rotations（交接第 4 项）

**已完成**

- `data/rotations/`：5 个排轴 YAML（`r_miyabi` / `r_yixuan` / `r_ye` / `r_remielle` / `r_wanchang`），每队 12 个动作
- `data/rotations/README.md`：排轴口径——时长取参考仓 `swapProfile.commitSec`，倍率按 `prof.shares` 分配，失衡/积蓄/能量/喧响按档位，循环定义与已知简化
- `src/etl/rotations.py`：`load_rotation` / `load_rotations` / `load_rotation_for_team`；文件名必须等于 `rotation_id`，`team_id` 必须与队伍一致
- `src/sim/timeline.py`：稳态轮初能量 80（约 1.5 次 EX）+ 被动回能（三人按 `energy_regen × 时长` 同时结算）
- `tests/test_rotations.py`：29 条 = 结构/成员/端到端/失衡设计/确定性/三行样本/加载器拒绝行为
- 规格：01 §4.3 补排轴文件口径；02 §2.3 补稳态能量与被动回能

**五队冒烟结果（单队单盘，敌防 952.8）**

| 队伍 | 时长 | 单轮总伤 | 直伤 / 异常 / 紊乱 | 首次失衡 | 三盘 DPS（属伤 / 攻击 / 穿透） |
| :--- | ---: | ---: | :--- | ---: | :--- |
| `t_miyabi` | 18.30 s | 240 990.9 | 71 877.6 / 161 143.8 / 7 969.5 | 16.90 s | 13 168.9 / 12 075.2 / 12 018.6 |
| `t_yixuan` | 19.60 s | 174 833.7 | 131 961.1 / 42 872.6 / 0 | 17.75 s | 8 920.1 / 7 826.7 / 7 624.3 |
| `t_ye` | 19.40 s | 123 161.2 | 83 793.0 / 39 368.1 / 0 | 17.60 s | 6 348.5 / 5 911.8 / 5 883.1 |
| `t_remielle` | 19.50 s | 184 512.9 | 95 765.8 / 77 295.8 / 11 451.2 | **未触发** | 9 462.2 / 9 054.3 / 9 039.3 |
| `t_wanchang` | 18.80 s | 64 757.2 | 35 857.9 / 28 899.3 / 0 | 17.05 s | 3 444.5 / 3 355.3 / 3 335.2 |

> 五队三盘都是**属伤盘**领先，因为敌防 952.8 还没到穿透反超区间（02 §13 的交叉点在 1000–1300），与参考实现的定性结论一致。
> `t_remielle` 无击破位，一轮内不触发失衡 → `first_stun_sec` 为 `None`，正好给 03 §3.1 的掩码训练留样本。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 120 passed
```

**已知问题（进扩样前必须处理）**

1. 排轴的 `mv` 是按 `prof.shares` 分配的**预算值**，不是逐招真实倍率（参考仓没有逐招倍率），报告中不能写成「解包倍率」
2. 五队共用同一套泛用词条（CR 0.24 / CD 0.48 / ATK% 0.24），锋御与命破的最优词条完全不是这一套（DEF%/CR、HP%），所以 `t_wanchang` 的 DPS 只有别人的 1/4；扩样前要给每队配一套基础配装
3. 队友增益（千夏 +1050 攻、诺姆 +8% 锐利、卢西娅 +CD 等）尚未进 sim，绝对 DPS 会低于参考仓同队数值

**下一步**：扩样——每队基础配装 + 5 号盘三选一 × 7 档敌防 × 3 抗性 × 2 天气 × 2 邦布，落 `data/scenarios/` 与 `outputs/`。

## 2026-12-05 · 扩样：场景矩阵与数据集（交接第 5 项上）

**已完成**

- `data/scenarios/teams.yaml`：五支队伍 + 排轴 id + **队伍增益基线**（`dmg_bonus 0.78` / `atk_pct 0.44`）
- `data/scenarios/loadouts.yaml`：14 套基础配装（4/6 号盘按定位给：异常主 C 暴伤+攻击%、击破 暴击+冲击、支援 攻击%+回能、锋御 暴击+防御%、命破 暴伤+生命%、防护 攻击% 占位）
- `data/scenarios/environments.yaml`：敌防 7 档 × 抗性 3 剖面 × 天气 2 × 邦布 2（天气/邦布取自参考仓 `shiyu_33_3` / `b_robin`）
- `data/scenarios/README.md`：配装规则、增益基线校准依据、网格来源、采样规模、已知缺口
- `src/schema`：新增 `TeamBuff`、`TeamRecipe`、`ResProfile`、`EnvironmentGrid`；`build_panel` 接受增益基线
- `src/etl/scenarios.py`：`load_teams` / `load_loadouts` / `load_environment_grid` / `load_team_recipes`（teams.yaml 的字段是白名单，拼错即报错）
- `src/sim/dataset.py` + `src/sim/__main__.py`：环境笛卡尔积 → 三行样本 → `data/processed/samples.csv`（44 列）+ `run_meta.json`（含参数表哈希）
- `src/sim/timeline.py`：接上邦布的失衡加成与天气的异常/紊乱增伤括号
- `tests/test_scenarios.py`(6) + `tests/test_dataset.py`(7)：含反超点回归与命破「穿透盘永不获胜」的机制断言

**关键校准（必须写进报告）**

没有增益基线时，5 号盘的反超点被推到约 20 000 敌防（因为本 sim 没有队友增益，属伤盘的 30% 被过度放大）。
引入 `TeamBuff` 后：

- `dmg_bonus = 0.78`、`atk_pct = 0.44`，使 **953 敌防属伤领先、1200 敌防穿透反超**，落在 02 §13 的 1000–1300；
- 该基线在三盘之间保持不变，只改变各括号的稀释程度，属于**校准项**而非标签拟合；敏感性进 E13。

**数据集现状**

| 项 | 值 |
| :--- | ---: |
| 底稿（队 × 环境） | 420 |
| 行数（× 3 种 5 号盘） | 1 260 |
| `first_stun_sec` 为空 | 252（全部来自 `t_remielle`，与设计一致） |
| `best_slot5` 分布 | 属伤 468 / 穿透 792（高防与逆抗档位由穿透接管） |
| DPS 区间 | 2 409 – 60 118 |

反超点（中立抗性、无天气/邦布）：`t_miyabi` / `t_ye` / `t_remielle` / `t_wanchang` 都在 953→1200 之间翻转；`t_yixuan`（命破）**永远选属伤**——防御区对命破无收益（02 §3.2），这条机制断言已写成测试。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 133 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.sim            # rows=1260 groups=420
```

**下一步**：扰动（受击/闪避轴损、Buff 覆盖率抖动）→ 3 780 行；然后再做划分与建模。

## 2026-12-05 · 扰动扩样：3 780 行数据集（交接第 5 项完成）

**已完成**

- `data/scenarios/perturbations.yaml`：三档扰动（p0 无扰动 / p1 两次闪避+一次受击+覆盖率九成 / p2 四次闪避+三次受击+覆盖率七成五）
- `src/schema/sample.py`：`Perturbation` 加 `perturbation_id`/`label`；`SampleFeatures` 新增轴组 5 列（`field_time_share_carry`、`dead_time_sec`、`buff_uptime_mean`、`disorder_freq_per_cycle`、`ult_count`）
- `src/sim/timeline.py`：`run_rotation(perturbation=...)` 把轴损加进 `cycle_sec`（受击 0.35 s / 闪避 0.25 s），不产生伤害；`RunResult` 输出 `dead_time_sec` 与 `ult_count`
- `src/sim/sample.py`：`build_sample_rows(recipe, perturbations)`，**同一扰动档位内**比较三种盘得 `best_slot5`；`sample_id` 纳入 `perturbation_id`；`base_recipe_id` 不含扰动（同组）
- `src/sim/dataset.py`：420 底稿 × 3 盘 × 3 扰动 = **3 780 行 / 52 列**；`run_meta.json` 记录扰动档位
- `src/etl/scenarios.py`：`load_perturbations`
- 规格：01 §6 轴组白名单落地为具体列、01 §7 扰动口径、02 §2.3 扰动通道、AGENTS 主键口径（含 `perturbation_id`）

**扰动确实同时改特征与标签**（01 §7 的硬要求）

以 t_miyabi / 敌防 952.8 / 属伤盘为例：

| 档位 | 覆盖率 | 增伤括号 | 攻击% | 轴损 | 站场占比 | 循环 DPS |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| p0 | 1.00 | 1.08 | 0.98 | 0.00 s | 0.464 | 27 039 |
| p1 | 0.90 | 1.002 | 0.936 | 0.85 s | 0.444 | 24 391 |
| p2 | 0.75 | 0.885 | 0.87 | 2.05 s | 0.418 | 20 974 |

**扰动对选盘的影响（这条进 E8）**

| 档位 | 平均 DPS | 相对 p0 | `best_slot5` 属伤 / 穿透 |
| :--- | ---: | ---: | :--- |
| p0 | 17 427 | — | 468 / 792 |
| p1 | 15 796 | −9.4% | 540 / 720 |
| p2 | 13 680 | −21.5% | 612 / 648 |

> 覆盖率越低，队伍增益基线被削得越狠，属伤盘的 30% 相对越值钱 → **反超点整体右移**。
> 例：t_miyabi 在 1200 敌防处，p0 是穿透盘赢，p1/p2 变成属伤盘赢。这正是 03 §8 里 E8「扰动强度 0/1/2」要画的曲线。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 135 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.sim            # rows=3780 groups=420
```

**下一步**：按 `base_recipe_id` 分组的 70/15/15 划分（落 `outputs/splits.json`）→ 建模。

## 2026-12-05 · 划分与建模：M0 Ridge / M1 BPNN（交接第 6 项）

**已完成**

- `src/schema/dataset.py`：`TabularSample`（样本表一行 → 特征/标签两个契约模型）、`DatasetSplit`（划分结果）
- `src/etl/dataset.py`：`load_samples()` 读 52 列 CSV 还原成模型，主键唯一、缺列即报错
- `src/models/data.py`：35 维设计矩阵（21 个数值特征 + 5 个抗性 + 5 队 one-hot + 5 属性 one-hot），`atk_panel`/`enemy_def` 取 log1p；`grouped_split` 按 `base_recipe_id` 打乱切 70/15/15
- `src/models/linear.py`：M0 Ridge（中心化后闭式解，截距不正则）
- `src/models/bpnn.py`：M1（64→32 ReLU，Adam + cosine，batch 64，早停 patience 30，目标标准化，float64、5 个种子）
- `src/models/metrics.py`：MAE/RMSE/R²/MAPE + 组内 top-1 / regret / Spearman / 平局率
- `src/models/train.py`：`python -m src.models.train` → `outputs/splits.json` + `outputs/metrics/metrics.json`
- `tests/test_split.py`(4) + `tests/test_models.py`(7)：分组不交叉、比例、确定性、矩阵形状、标准化只用训练折、Ridge 可复原线性目标、BPNN 收敛、指标语义

**结果（test 567 行 / 189 组，5 种子）**

| 模型 | R² | MAE | MAPE | top-1 | regret 均值 | Spearman |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| M0 Ridge | 0.8823 | 2 386.7 | 19.69% | 0.407 | 1.84% | 0.590 |
| M1 BPNN | **0.9997 ± 0.0001** | **99.9** | **0.69%** | **0.944** | **0.48%** | **0.943** |

> R² 这么高是**数据集性质**：标签是特征的确定性函数（同一个仿真器生成），不是模型有多强——
> 报告里必须写清这一点，真正的证据是选盘（top-1 / regret）与后续的反超点复现。
> M0 的 top-1 只有 0.41，说明「穿透率 × 敌防」这类交互是线性模型吃不下的（正好对上 E5 的动机）。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q        # 146 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.models.train       # 划分 + M0/M1
```

**下一步**：`src/analysis/` —— E6 反超点扫描（F8）、E5 归因（置换重要性）、E2/E3/E4 模型对照、E9 边际收益、E13 参数敏感性。

## 2026-12-05 · 分析层：E6 反超点 + E5 归因（交接第 7 项）

**已完成**

- `src/models/artifacts.py`：模型产物（权重 + 标准化参数 + 类别词表）落 `outputs/models/m1_bpnn.pt`，`predict_samples` 保证列不错位
- `src/models/data.py`：抽出 `Vocabulary`，`build_design(samples, vocabulary)` 支持用训练词表预测新样本
- `src/sim/sample.py`：`to_tabular()` 把 `SampleRow` 摊成样本表行，仿真与分析共用同一套契约
- `src/analysis/figures.py`：中文字体回退（Microsoft YaHei）、300 dpi PNG + PDF、每图一行 `caption.md`
- `src/analysis/crossover.py`：E6 扫描（600→3000，步长 100）+ 线性插值求交点 + F8 五子图
- `src/analysis/attribution.py`：E5 置换重要性（固定种子、5 次重复）+ F6 条形图
- `src/analysis/__main__.py`：`python -m src.analysis` 一次跑完 E6 + E5
- `tests/test_analysis.py`（6）：交点插值/无交点/恰好命中、扫描确定性、重要性排序与关键特征、打乱只动特征不动标签

**E6 结果（中立抗性、无天气/无邦布、p0，敌防 600→3000）**

| 队伍 | 真值反超点 | BPNN 预测 | Δ | 选盘一致率 |
| :--- | ---: | ---: | ---: | ---: |
| t_miyabi | 1196 | 1111 | −85 | 1.000 |
| t_ye | 1196 | 1078 | −118 | 0.960 |
| t_remielle | 1196 | 1027 | −169 | 0.960 |
| t_wanchang | 1196 | 1067 | −129 | 0.960 |
| t_yixuan | 无（命破跳过防御） | 无 | — | 1.000 |

> 03 §13 的硬指标达成：反超点 1196 落在 **1000–1300**；03 §8 的「模型交点偏移 >300 需解释」也远未触发（最大 169）。
> 四队真值交点完全相同，因为增益基线统一（`TeamBuff`）；逐队差异要等队友系统落地。

**E5 结果（测试集，MAE 增量）**

| 排名 | 特征 | ΔMAE |
| ---: | :--- | ---: |
| 1 | `enemy_def` | 5609 |
| 2 | `anomaly_proficiency` | 3656 |
| 3 | `crit_dmg` | 2494 |
| 4 | `dmg_bonus` | 1744 |
| 5 | `res_physical` | 936 |

> 敌防排第一符合机制（防御区是非线性主效应）；`pen_ratio` 只排第 7，说明它的作用被 `enemy_def` 的交互吸收了——
> 这正是 03 §3.2 要构造 `pen_ratio × enemy_def` 交互项、并在 E5 检验其重要性的动机。

**新依赖**

- 本轮安装 `matplotlib 3.11.2`（F6/F8 出图必需，03 §11 要求 300 dpi PNG + PDF）。AGENTS 里它列在「到对应步骤再装」，本轮即该步骤。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 152 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis       # F6/F8 + e5/e6 JSON
```

**下一步**：E2/E3/E4 模型对照（F10）、E9 边际收益（F11）、E13 参数敏感性（F15）；E1/F1–F2 数据画像。

## 2026-12-05 · E1 画像 / E2·E4 模型对照 / E9 边际收益（F1、F2、F10、F11）

**已完成**

- `src/analysis/profile.py`：E1 —— F1 五队 DPS 提琴+箱线、F2 特征相关热力图（自动剔除常量列，避免 NaN）
- `src/analysis/compare.py`：E2/E4 —— 5 个变体（M0 Ridge、M1 64-32 Adam、M5a 1 层、M5b 3 层、M6 SGD）同划分同标准化对比，F10 双面板 + 95% CI
- `src/analysis/marginal.py`：E9 —— 攻击% / 穿透率 / 增伤 / 异常精通各 +5%→+100%（7 档），F11 对数横轴
- `src/models/bpnn.py`：隐层改为可变长度序列、优化器加 SGD(momentum)，支撑 M5/M6 对照
- `python -m src.analysis` 现在一次跑完 E1 → E2/E4 → E9 → E5 → E6，产物落 `outputs/metrics/` 与 `outputs/figures/`
- `tests/test_analysis.py` 追加 3 条（单属性只动一个括号、边际曲线单调、变体集合固定）

**E2 / E4 结果（同一划分，BPNN 为 5 种子）**

| 变体 | R² | MAE | 选盘 top-1 |
| :--- | ---: | ---: | ---: |
| M0 Ridge | 0.8823 | 2 386.7 | 0.407 |
| M1 64-32 Adam | **0.9997** | **99.9** | **0.944** |
| M5a 1 层 64 | 0.9996 | 130.4 | 0.901 |
| M5b 3 层 64-32-16 | 0.9997 | 106.2 | 0.944 |
| M6 64-32 SGD | 0.9978 | 318.4 | 0.747 |

> 三条读法：① 层数从 1 加到 3，R² 几乎不动（标签是特征的确定性函数），差异主要落在**选盘边界**（top-1 0.901 → 0.944）；
> ② SGD 的 R² 还有 0.998，但 top-1 掉到 0.747——优化不足先伤排序、后伤拟合，这条对报告里的「优化器对照」很有用；
> ③ M0 的 R² 0.88 看似不差，top-1 只有 0.41，同样说明「回归指标好」不等于「选得对」。

**E9 结果（t_miyabi，敌防 952.8，中立场景）**

| 加成幅度 | 攻击% | 穿透率 | 增伤 | 异常精通 |
| ---: | ---: | ---: | ---: | ---: |
| +10% | +3.1% | +4.2% | +3.5% | +5.6% |
| +50% | +15.6% | +27.4% | +17.5% | +28.1% |
| +100% | +31.2% | **+87.6%** | +35.1% | **+56.2%** |

> 穿透率与异常精通是**反稀释**（曲线向上凸）：穿透率的边际价值随自身提高而增加（防御区是 1/(1−x) 型），
> 精通在异常队里同样超线性；攻击% 与增伤则接近线性、略降。这正是 03 §11-F11 想说的「稀释顺序与反稀释点」，
> 也解释了为什么高防环境里穿透盘会反超。

**E1 数据画像**

- F1：中位 DPS 排序 `t_miyabi` > `t_remielle` > `t_yixuan` > `t_ye` > `t_wanchang`，与机制预期一致（异常队 > 命破 > 强攻 > 锋御未成型）。
- F2：`atk_panel` 与 `atk_pct` 高度相关、`res_*` 与属性 one-hot 强相关，为标准化与特征筛选（03 §3.2 三步）提供依据。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 155 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis       # E1/E2E4/E5/E6/E9 全跑，约 2 分钟
```

**下一步**：E13 参数敏感性（需要把引擎常量做成可注入的 `SimParams`）、E3 多头消融（M2）、F3 训练曲线。

## 2026-12-05 · E13 参数敏感性（F15）+ 修复锋御 `cs2` 截断 bug

**E13 已完成**

- `src/schema/params.py`：`SimParams`（异常等级系数、积蓄 α/β、紊乱 CD、锋御 L 覆盖值），默认值与 `anomaly.yaml`/`constants.py` 一致
- `src/engine/anomaly.py`：`buildup_factor` 的 α/β 改成可传参（默认值不变）
- `src/sim/timeline.py`：`run_rotation(params=...)` 接受注入；`build_sample_rows(..., params)` 透传
- `src/analysis/sensitivity.py`：6 参数 × 5 档，统计 ΔDPS / 排序相关 / 翻盘率 / 反超点位移，F15 三面板龙卷风图
- `tests`：+2 条锋御边界（G12b/G12c），E13 走 `run_sensitivity(levels=...)` 可只跑子集

**E13 结果（45 底稿 = 5 队 × 3 盘 × 3 敌防，p1 扰动、无天气/无邦布）**

| 参数 | 档位范围 | ΔDPS 最大值 | 翻盘率 | 反超点位移 | 是否进入计算路径 |
| :--- | :--- | ---: | ---: | ---: | :--- |
| `anomaly_level_mult` | 1.90–2.10 | 2.29% | 0% | 0.0 | 是 |
| `daze_threshold` | 3800–4600 | 5.33% | 0% | 0.0 | 是 |
| `buildup_mastery_exp` | 0.45–0.65 | 3.23% | 0% | 0.0 | 是 |
| `buildup_bonus_exp` | 0.35–0.55 | 0.00% | 0% | 0.0 | **否**（本 sim 无积蓄加成来源，`(1+0)^β ≡ 1`） |
| `disorder_icd_sec` | 2.5–3.5 s | 0.00% | 0% | 0.0 | **否**（本轮紊乱间隔 > 3.5 s，CD 不构成约束） |
| `armorer_lac_base` | 1.45–1.55 | 0.04% | 0% | 0.0 | 是（只影响 t_wanchang 直伤） |

> 03 §8.1 的判据（翻盘率 > 10% 或 |Δ反超点| > 150）**无一触发** → 可以写「结论对 6 个未标定参数稳健」，
> 但必须同时说明：`buildup_bonus_exp` 与 `disorder_icd_sec` 在本数据集里**没有杠杆**，对它们说「稳健」是空话。
> `armorer_lac_base` 的全局均值被四支非锋御队稀释，只影响 t_wanchang。

**顺带抓到一个真 bug（锋御 `cs2` 未下限截断）**

审计 E13 的 `armorer_lac_base` 杠杆时发现 `armorer_mult` 写成 `cs2 = min(1, CR − 1)`，
而 02 §3.3 要求 `clamp(CR − 1, 0, 1)`。CR < 100% 时 `cs2` 变成负数，第三项成了**负贡献**：

| CR | L | 错误值 | 正确值 | 偏差 |
| ---: | ---: | ---: | ---: | ---: |
| 0.818（挽昼实配） | 1.5 | 1.669 | 2.227 | **−25%** |
| 0.50 | 1.5 | 1.5 | 1.75 | −14% |

修复：`cs2 = min(1.0, max(0.0, CR − 1.0))`，并补 G12b（CR=0.5 → 1.75）与 G12c（CR=0 → 1.0）两条黄金测试。
G12–G14（CR=100%/150%/200%）本来就能过，所以这个 bug 一直没被抓住——**边界测试要覆盖 CR<100%**。

**修复后的数字（覆盖上一轮同名表）**

| 变体 | R² | MAE | top-1 |
| :--- | ---: | ---: | ---: |
| M0 Ridge | 0.8823 | 2 377.9 | 0.407 |
| M1 64-32 Adam | 0.9997 | 98.0 | **0.947** |
| M5a 1 层 | 0.9996 | 126.0 | 0.919 |
| M5b 3 层 | 0.9997 | 108.6 | 0.944 |
| M6 SGD | 0.9978 | 317.4 | 0.752 |

E6（同条件）：真值交点仍是 **1196**；预测交点 `t_miyabi` 1184 / `t_ye` 1449 / `t_remielle` 1050 / `t_wanchang` 1159。
`t_ye` 的 +253 是最大偏差（未超 03 §8 的「>300 需解释」线，但要在报告里点名：临界的排序不稳）。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 157 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.sim            # 数据重算（锋御修复影响 t_wanchang）
& "D:\miniconda3\envs\visomaster\python.exe" -m src.models.train
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis       # E1/E2E4/E5/E6/E9/E13
```

**下一步**：E3 多头消融（M2）、F3 训练曲线、F4 预测对比；再补 E11 蒙特卡洛与 E10 词条寻优，然后进报告。

## 2026-12-05 · E3 多头消融（F3、F4）

**已完成**

- `src/models/multitask.py`：M2 —— 共享主干 + 三个输出头（DPS / 首次失衡（掩码）/ 直伤占比），损失 `1.0·MSE(dps) + 0.3·maskedMSE(stun) + 0.5·MSE(share)`，每头独立标准化
- `src/models/bpnn.py`：补记训练损失（F3 需要），产物接口不变
- `src/analysis/ablation.py`：E3 同划分、同种子序列对比 M1/M2，并出 F3（训练/验证损失）与 F4（预测 vs 真值 + 占比头）
- `tests/test_multitask.py`（3 条）：三头形状、失衡掩码、全缺失时不除零

**E3 结果（5 种子，DPS 头）**

| 模型 | R² | MAE | 选盘 top-1 | 训练轮数 |
| :--- | ---: | ---: | ---: | ---: |
| M1 单头 | 0.9997 | **98.0 ± 10.2** | 0.947 ± 0.022 | 131–252 |
| M2 多头 | 0.9997 | 104.7 ± 7.8 | 0.944 ± 0.010 | 260–283 |

| M2 辅助头 | 误差 |
| :--- | ---: |
| 直伤占比 | MAE 0.0011 ± 0.0001 |
| 首次失衡时间 | MAE 0.0051 ± 0.0005 s |

> **H2（共享主干互相增益）在本数据集上没有得到支持**：主头 MAE 反而略升（98 → 105），top-1 基本持平（0.947 → 0.944）。
> 但 M2 用几乎零额外成本换到了两个可用输出（占比头误差 0.1%、失衡头误差 5 ms），且种子方差更小（top-1 std 0.022 → 0.010）。
> 报告里要如实写「未观察到主头增益」，把多头写成「附赠两个辅助输出 + 方差更稳」，不要硬说成提升。

**F3 / F4 读数**

- F3：M1 约 160 epoch 收敛，验证损失在 5e-4 附近；M2 因为要同时拟合三个头，验证损失一直降到 ~280 epoch 才早停，绝对值也更低（三项加权）。
- F4：两个模型的 DPS 散点都紧贴 y=x；直伤占比头在低占比段（0.28–0.42）有几个离群点，那是「三异常队 + 高防」组合，样本少。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 160 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis       # E1/E2E4/E3/E5/E6/E9/E13，约 5 分钟
```

**下一步**：E11 蒙特卡洛（F12）、E10 词条寻优（F13），然后进报告五章。

## 2026-12-05 · E11 蒙特卡洛（F12）+ E10 词条寻优（F13）

**已完成**

- `src/analysis/montecarlo.py`：E11 —— 每底稿 500 次扰动抽样（受击 `Poisson(0.8)`、闪避 `Poisson(1.5)`、覆盖率 `Beta(6,2)` 截断 [0.60, 1.00]），输出 P10/P50/P90、CV、下行风险；F12 提琴 + 须线
- `src/analysis/substats.py`：E10 —— 24 条词条预算（CR 0.024 / CD 0.048 / ATK% 0.030 每档）的 **325 组可行解**逐组重跑仿真，并在同组样本上让 M1 预测；F13 热力图（每队一张）
- `python -m src.analysis` 现在覆盖 E1/E2E4/E3/E5/E6/E9/E10/E11/E13 九组实验，约 6 分钟
- `tests/test_e10e11.py`（4 条）：可行解覆盖预算、词条整体重排不动主词条、扰动抽样确定性、蒙特卡洛统计有序

**E11 结果（属伤盘，跨敌防 952.8 / 1588 池化，每格 1 000 个样本）**

| 队伍 | P50 | CV | 下行风险（P50 − P10） |
| :--- | ---: | ---: | ---: |
| t_miyabi | 20 617 | 0.159 | 3 215 |
| t_remielle | 17 297 | 0.159 | 2 687 |
| t_yixuan | 14 755 | **0.068** | 1 215 |
| t_ye | 9 917 | 0.159 | 1 541 |
| t_wanchang | 5 242 | 0.159 | 817 |

> 四队 CV 都是 0.159（同一扰动口径），只有命破队 0.068 —— 它跳过防御区，DPS 对敌防与抽到的高受击不敏感，波动明显更小。
> F12 里三盘的分布几乎重合（形状相同、只差整体高度），说明**高均值盘没有同时高方差**：选盘不需要为风险额外让步。

**E10 结果（24 条预算，敌防 952.8）**

| 队伍 | 仿真最优 | 代理模型最优 | regret | 是否落在真值前 10% |
| :--- | :--- | :--- | ---: | :--- |
| t_miyabi | CR0 / CD0 / ATK24 | CR0 / CD24 / ATK0 | 18.7% | 否 |
| t_ye | CR0 / CD0 / ATK24 | CR0 / CD24 / ATK0 | 12.6% | 否 |

> 两队的仿真最优都是**把预算全堆到攻击%**：这两支队伍的伤害以异常为主，异常不吃双暴，所以词条堆 CR/CD 反而亏。
> 但代理模型都选了 CD24，regret 12–19%：训练集里的词条分配固定为 CR10/CD10/ATK8，**全堆攻击或全堆暴伤都在分布外**，模型不可信。
> 结论要这么写：E10 的结论来自**仿真穷举**（攻击% 最优），代理模型只适用于训练分布附近的分配；映射到报告里就是第五部分「局限」的一条。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 164 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis       # 九组实验，约 6 分钟
```

**下一步**：报告五章（把 E/F 编号逐节接进去），E12 环境聚类按已决保持选做。

## 2026-12-05 · 课程设计报告初稿（第 1–5 部分）

**已完成**

- `src/analysis/report.py`：报告生成器，按模板五部分组织，正文数字全部从 `outputs/metrics/*.json` 读，不手抄
- 产物 `report/《大数据分析》课程设计报告_绝区零循环DPS预测.docx`：18 页、10 张表、10 张图，含封面、摘要、参考文献、附录
- 版式按模板要求：A4、页边距上 3.3/下 2.7/左右 2.5 cm、正文宋体小四、行距固定 24 磅、首行缩进 2 字符、页眉「苏州城市学院课程设计」、页脚居中页码

**正文结构（对齐模板五部分）**

| 部分 | 内容 | 引用的 E/F |
| :--- | :--- | :--- |
| 第 1 部分 | 场景、为什么适合数据分析、研究价值、数据性质三条声明 | — |
| 第 2 部分 | 统计学基础、BPNN 原理、反向传播与 Adam、划分与过拟合 | — |
| 第 3 部分 | 数据来源与规模、清洗（逐条对应 03 §3.1）、特征工程与划分、超参方案 | F1、F2 |
| 第 4 部分 | 实现思路与核心代码、训练过程、结果解读、对照实验 | F3、F4、F6、F8、F10、F11、F12、F15 |
| 第 5 部分 | 复盘、客观缺陷、创新点、课程收获 | — |

**报告里如实写进去的三处口径**

1. 数据是自编的（解包配置 + 自研引擎），R² 接近 1 是「标签由特征确定性生成」的结果，不作为模型能力证据；
2. 队伍增益基线 0.78 / 0.44 是**校准值**，只用于让反超点落回参考区间；
3. 排轴倍率是按 `prof.shares` 分配的**预算值**，不是逐招解包倍率；DoT 逐跳时序未建模。

**新依赖**

- `python-docx 1.2.0` + `lxml 6.2.1`（生成 .docx 报告；AGENTS 未列此项，属报告交付必需）。
- 生成命令：`& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.report`

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q        # 164 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.report   # 报告 18 页
```

**待补（下一轮）**：目录（需按 Word 域生成后再更新）、图表的“见图 X”交叉引用、把 E12 选做内容与“局限”再扩一版。

## 2026-12-05 · 补齐 E7 选盘决策（F9）与 E8 环境敏感性（F5）

**已完成**

- `src/analysis/selection.py`（E7）：按底稿组比较「模型推荐」与「真值最优」，输出混淆矩阵、分队伍/分敌防段 top-1、后悔（均值与 95 分位）、平局率（预测差 < 1% 判等价）；F9 为 3×3 计数热力图
- `src/analysis/environment.py`（E8）：四条对照轴——扰动 0/1/2、天气开/关、邦布带/不带，以及**积蓄模型幂律 vs 线性近似 AM/115**（后者需重跑仿真）；F5 为残差 vs 敌防、按扰动分面
- `src/schema/params.py` + `src/sim/timeline.py`：`SimParams.buildup_model`（`power` / `linear`），默认幂律，供 E8 切换
- `tests/test_e7e8.py`（4 条）：E7 与训练指标对得上、混淆矩阵求和等于组数、份额和为 1、线性积蓄必须给出不同 DPS
- 报告新增两节：4.3 的 E7（表 4-3 + F9）、4.4 的 E8（表 4-7 + F5），现为 **20 页 / 12 表 / 12 图**

**E7 结果（测试集 189 组）**

| 指标 | 值 |
| :--- | ---: |
| top-1 命中率 | 0.947 |
| 平均后悔 / 95 分位后悔 | 0.61% / 1.39% |
| 平局率（预测差 < 1%） | 0.042 |
| 分队伍 | 星见雅 1.000、仪玄 1.000、挽昼 0.944、蕾米埃尔 0.907、叶瞬光 0.875 |
| 分敌防段 | 低防 0.981、中防 0.881、高防 0.957 |

混淆矩阵：真属伤 74 命中 / 2 误判穿透 / 1 误判攻击；真穿透 105 命中 / **7 误判属伤**；**攻击盘从未成为真值最优**。
误差是单向的——模型在临界点附近偏保守地选属伤盘；中防段（1200–1588）最不稳定，因为反超点就在这段。

**E8 结果**

| 设置 | 平均 DPS | 属伤盘占比 | 穿透盘占比 |
| :--- | ---: | ---: | ---: |
| 扰动 p0 / p1 / p2 | 17 463 / 15 829 / 13 709 | 0.371 / 0.429 / 0.486 | 0.629 / 0.571 / 0.514 |
| 无天气 / 式舆剧变 | 12 712 / 18 622 | 0.505 / 0.352 | 0.495 / 0.648 |
| 不带邦布 / 带罗宾 | 15 159 / 16 174 | 0.429 / 0.429 | 0.571 / 0.571 |
| 积蓄幂律 / 线性 AM/115 | 15 292 / 16 712 | 0.733 / 0.733 | 0.267 / 0.267 |

> 扰动越重，属伤盘的最优占比越高（覆盖率下降削弱增伤括号）；天气的 +30% 增伤反而稀释属伤盘；
> 邦布与积蓄模型只改量级（+6.7% / +9.3%），**不改选盘**——所以“线性近似会不会推翻结论”的答案是：不会。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q        # 168 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis           # 十一组实验 + 14 张图
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.report    # 报告 20 页
```

**下一步**：只剩报告细节（目录域、图表交叉引用、封面信息）与可选的 E12 环境聚类。

## 2026-12-05 · 剩余工作固化到 docs/BACKLOG.md

**已做**

- 新增 [`docs/BACKLOG.md`](BACKLOG.md)：把剩余工作拆成四组并写明验收标准——
  A 交付阻塞（git 提交 / 报告目录与封面 / 一键脚本）、
  B 规范欠账（`is_outlier` 列、F7 的 SHAP 或分组置换）、
  C 可选增强（队友增益 / 套装 / DoT 逐跳，C4 扩样已达标标为不做）、
  D 文档与报告打磨（图表交叉引用、局限补写）。
- 每项都写了「为什么 / 怎么做 / 验收标准 / 影响范围」，并单列「已决事项」防止重新讨论；
  文末附「重跑顺序」，任何影响数字的改动按 sim → models → analysis → report 整体重算。
- [HANDOFF.md](HANDOFF.md)：必读顺序增加第 7 条指向 BACKLOG，`下一步` 改为「全部在 BACKLOG 里」，
  避免下一轮再靠对话记忆排优先级。
- [AGENTS.md](../AGENTS.md) §2 的 `docs/` 说明补上 `BACKLOG.md`（记剩余工作与验收标准）。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q   # 168 passed（纯文档改动）
```

**下一项**：按 BACKLOG 的 A 组开始——先 git 提交，再做报告目录与封面、一键脚本。

## 2026-12-05 · 完成 B 组规范欠账（B1 `is_outlier`、B2 分组置换 F7）

**B1 `is_outlier` 标记列（03 §3.1）**

- `src/sim/dataset.py`：`DATASET_COLUMNS` 增加 `is_outlier`（52 → 53 列）；新增 `outlier_flags(team_ids, dps)`，按**队伍内**对 `log1p(DPS)` 做 3σ 判定，只标记不删样本。
- 接口刻意做成纯数值列表，便于单测：植入极端值必被标记、跨队伍量级差不误判、长度不一致报错（`tests/test_dataset.py` 新增 4 条）。
- **结果：3σ 命中 0 / 3 780**——本数据集的标签变异全部来自设计好的环境网格，没有统计离群；该列保留（schema 与报告口径都需要），检测器正确性由单测保证。
- 报告表 3-2 的异常值行已改为「已建 is_outlier 列；本轮 3σ 命中 0/3 780」。

**B2 分组置换重要性（03 §11 的 F7）**

- 选「分组置换」而非 SHAP：免去 shap/numba 依赖，且整组打乱保留了组内相关性，避免逐列置换时同组高相关特征互相稀释（等价于 group-SHAP 的粗略近似）。
- `src/analysis/attribution.py`：`FEATURE_GROUPS`（面板 / 队伍 / 轴 / 环境）+ `grouped_permutation_importance`（固定种子、5 次重复）+ `plot_group_importance`。
- 结果（测试集，ΔMAE）：**面板 6 625**（12 维）、**环境 6 411**（9 维）、队伍 1 800（10 维）、轴 934（5 维）。
- 产物：`F7_group_permutation`（PNG+PDF+caption）、`outputs/metrics/e5_group_importance.json`；报告 4.3 节新增表 4-4 与一段口径说明。

**顺带处理的两件事**

1. 报告补上 E7（F9 选盘混淆矩阵、表 4-2）与 E8（F5 残差、表 4-9）两节，并把图/表号按出现顺序重排为 **图 4-1…4-11 / 表 4-1…4-9**（此前有重号）。
2. 修 `src/analysis/__main__.py` 的转义 bug：`e5_group_importance.json` 被写入字面 `\n`，导致 `json.loads` 报 `Extra data`，已改正并重生成该 JSON。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q        # 172 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.sim                # 53 列 / 3 780 行
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis           # F7 落盘
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.report    # 21 页
```

> 备注：`src/models/bpnn.py` 与 `multitask.py` 里加了 `torch.set_num_threads(1)`——小样本上多线程只会争用，单线程更快也更确定；同时修了「并行跑两个 analysis 导致整条流水线超时」的现场问题。

**下一步**：BACKLOG 的 A 组（A1 分提交、A3 一键脚本）与 D 组（图号交叉引用、局限补写），C 组按需。

## 2026-12-05 · 决策：取消汇报环节，删除相关条目

- 用户明确：本项目不需要汇报环节，相关准备条目全部删除。
- `docs/BACKLOG.md`：D 组改为「文档与报告打磨」，删除原汇报准备条目，原 D2/D3 顺延为 D1/D2；A 组标题去掉相关字样。
- `docs/HANDOFF.md`：必读说明、现状、下一步里的引用一并改掉。代码与报告无相关内容，172 条测试不受影响。

## 2026-12-05 · A3 一键复现脚本

**已完成**

- `scripts/run_all.ps1`：五步 `采样 → 建模 → 测试 → 分析 → 报告`，任一步非零退出立即停止，并打印每步耗时与总耗时；支持 `-SkipAnalysis` / `-SkipReport` 做快速迭代。
- 解释器写死 `D:\miniconda3\envs\visomaster\python.exe`，找不到即抛错；`$PSNativeCommandUseErrorActionPreference = $false` 避免原生命令的 stderr 被当成异常。
- `AGENTS.md` §2 目录地图补 `scripts/` 行。

**顺序是踩出来的**：第一版把 `pytest` 放第一步，从零重建时 14 条测试因缺 `data/processed/samples.csv` 直接报 `FileNotFoundError`；第二版把采样提前，又撞上 `test_e7e8.py` 读 `outputs/metrics/metrics.json`。最终顺序定为**采样 → 建模 → 测试**，并把那条用例的依赖改成 `skipif`（未训练时跳过而不是报错）。

**验收**

```powershell
Remove-Item -Recurse -Force data\processed, outputs\metrics, outputs\figures
pwsh -NoProfile -File scripts\run_all.ps1
```

- 用时 **248 s**（采样 10 s / 建模 31 s / 测试 9 s / 分析 204 s / 报告 3 s）；
- 重建 59 个产物（3 780 行 × 53 列样本表、12 个指标 JSON、15 张图、报告 21 页）；
- `pytest` 172 条全绿。

**下一步**：A1 分提交入库（命令已给出，由用户执行）、A2 报告目录与封面信息。

## 2026-12-05 · 仓库定名 zzz-combat-analytics

- 仓库名最终定为 `zzz-combat-analytics`（此前一度写作 `zenless-combat-analytics`）。
- 改动位置：`pyproject.toml` 的 `[project].name`、`README.md` 首行标题、`docs/绝区零课程设计_三仓核查与开发建议.md` 的路径注记；全仓已无 `zenless-combat-analytics` 残留。
- 本地目录改名（`D:\大数据课程作业` → `D:\zzz-combat-analytics`）需在退出本会话后执行：目录被会话工作目录占用，进程未退出时 Windows 拒绝重命名。仓库内部无绝对路径依赖，改名后可直接打开。

## 2026-12-05 · 补 MIT 许可与第三方声明

**已完成**

- `LICENSE`：MIT 全文（Copyright (c) 2026 zzz-combat-analytics contributors）。
- `NOTICE.md`：逐条写清第三方来源与引用边界——`zzz-dmg-calculator`（GPL-3.0-only，只取数学关系/数值/机制结论，未复制源码）、`ZZZ_DMG_OPT`（MIT，公式对拍）、`ZenlessData`（无 LICENSE，仅字段核对、未搬运数据）、游戏商标归属，以及数据与结论的口径声明。
- `pyproject.toml`：`license = { text = "MIT" }` + `license-files = ["LICENSE"]`。
- `README.md`：许可段改为「MIT + NOTICE」的写法并列出四条来源边界。
- `AGENTS.md` §4：写死「整体 MIT；一旦引入 GPL 衍生代码必须整体改 GPL-3.0」，防止未来静默改许可。
- 报告附录的许可声明补一句「代码与文档以 MIT 发布（见 LICENSE 与 NOTICE.md）」，报告已重建（21 页）。

**为什么 MIT 成立**：本仓库的 `src/` 是独立重写实现，未复制 `zzz-dmg-calculator` 的源码/结构/命名（AGENTS §4 的红线），`_refs/` 也不入库；GPL 是 copyleft，只约束「衍生作品」，不约束「读到数字后自己重写」。这是当前唯一站得住的组合——一旦有人把 GPL 代码搬进来，MIT 立刻失效。

**验收**：`pytest` 172 条全绿；报告重建成功；`README`/`NOTICE`/`LICENSE`/`AGENTS` 四处口径一致。

## 2026-12-05 · 报告图文扩容（F16–F20）+ 固化「图文下限」

**背景**：用户希望报告多插图，并把「多插图」变成硬要求而不是口头约定。

**新增 5 张图**（`src/analysis/figures_extra.py`，并入 `python -m src.analysis`，可一条命令重建）：

| 图 | 内容 | 放哪 |
| :--- | :--- | :--- |
| F16 | 数据与模型流水线示意（两行方框 + 折线连接） | 第 3 部分 |
| F17 | 队伍 × 敌防的均值 DPS 热力图 | 第 3 部分 |
| F18 | 三盘胜出结构（敌防档 × 扰动档堆叠柱） | 第 4 部分 |
| F19 | 训练/验证/测试三段 DPS 分布（划分检查） | 第 3 部分 |
| F20 | M0 与 M1 的相对误差直方图（对数纵轴） | 第 4 部分 |

**顺带补的两处**：报告此前缺 E10（词条寻优）的正文，这次补了「表 4-5 + 图 4-8（F13）+ 一段口径说明」；图表编号按出现顺序整体重排，并用脚本校验「同章编号严格递增、无重号」。

**固化要求**（`AGENTS.md` §5）：

- 报告正文 **≥ 18 图、≥ 12 表**，第 3、4 部分各 ≥ 3 图；
- 每图/表必须有编号 + 一句说明 + 数据来源，编号按出现顺序连续；
- 新增图必须来自 `src/analysis/` 的可复算函数，**不得**手工截图或外部图片。

**验收**：报告 **24 页 / 19 图 / 14 表**（图 3-1…3-5、图 4-1…4-14、表 3-1…3-3、表 4-1…4-10 连续）；`pytest` 172 条全绿；`outputs/figures/` 20 张 PNG 全部可重建。

**关于「要不要做可视化界面」**：判断是**不做**。理由：界面不产生新结论，评分看的是方法与证据；而报告里 19 张图已经把「流水线、环境主效应、划分、反超、误差形态」讲全了。若有余力，做一个**单页静态看板**（把 F17/F18/F12 拼成一张图）比交互式前端划算得多。

## 2026-12-05 · 邦布缺口诊断 + 施工单固化（交接给其他 AI）

**起因**：用户指出「不同配队应该配不同的邦布」，并反馈看不懂项目全貌。复核后确认两条问题：

1. **归属错**：邦布被当作环境轴（`environments.yaml` 的 `none` / `b_robin` 对五队一视同仁），实际是配队的一部分；
2. **实现缺一半**：02 §9 要求 8 个字段，只落实 3 个（`daze_bonus` / `team_ap` / `team_atk_flat`）；
   `team_dmg`、`team_sheer` **连字段都没有**，`chain_mv`、`elem_buildup`、`er_flat` **配了但没人读**（YAML 里有值，`panel.py:180` 与 `timeline.py:178` 不读）。

**影响**：以罗宾为例，漏掉 +4.5% 增伤括号、每循环 510 倍率独立伤害、以太 0.10 / 冰 0.08 积蓄贡献；
E8 里「邦布带来 6.7% 增益」只是精通 + 失衡那部分，真实影响估计 12–18%，且偏直伤、会推动反超点。
**当前报告 E8 一行的读数是被低估的**，这一条已写进施工单的复核清单。

**已固化的产物**：

| 文件 | 内容 |
| :--- | :--- |
| `docs/bangboo-refactor.md`（新建，141 行） | 完整施工单：现状证据（带行号）、目标设计、规模不变证明（420 底稿 / 3 780 行）、逐文件改动 12 条、新增通道口径、验收、风险、回滚 |
| `docs/BACKLOG.md` | 新增 **B4 邦布重构**（B 组）；A1 现状更新为「9 个提交已入库、约 25 个路径待提交」；C 组补 **C5 数据扩容 / C6 CLI 选盘工具 / C7 HuggingFace / C8 CI**，并重新排序 |
| `docs/HANDOFF.md` | 现状与下一步改指 B4；关键决策补「邦布归属」；坑从 14 条增到 15 条（新增 `robin` 角色 vs `b_robin` 邦布） |
| `specs/02-combat-engine.md` §9 | 标注实现状态与归属变更，指回施工单 |
| `specs/03-analysis-experiments.md` E8 | 标注「邦布带/不带」在 B4 后由环境轴变为队伍配置档 |
| `data/scenarios/README.md` | 同上，标注 84 → 42 的环境轴变更 |

**规模不变的关键**：邦布挪到队伍配置后，环境 84 → 42、队伍配置 5 → 10，底稿 10 × 42 = 420、行数 10 × 42 × 9 = 3 780，
**数据集形状完全不变**——所以划分、特征、模型都不用动，只需重跑并复核报告数字。

**给下一个执行者的最短路径**：读 `docs/bangboo-refactor.md` → 按第 5 节顺序施工 → 跑 `scripts/run_all.ps1` → 按第 6 节清单复核报告。
## 2026-12-05 · B4 邦布重构落地：归属改到队伍配置 + 八个通道补齐

## 2026-12-05 · 配队扩容：8 支队伍 + 用户指定的邦布

## 2026-12-05 · C6 CLI 选盘工具 + D2 局限补写

**C6：命令行选盘工具**

- `src/analysis/recommend.py`：`recommend(team_id, enemy_def, res_profile, weather_id, perturbation_id)` 装配同一底稿的三种 5 号盘 →
  `predict_samples` 预测 → 按 03 §10 的 1% 阈值给出推荐与「等价盘」；
  `summarise_options()` 是纯函数（排序、gap、tie 判定都在这），便于单测。
- CLI：`--team/--def/--res/--weather/--perturbation/--artifact/--list-teams`；缺产物时返回码 2 并提示先训练。
- 输出示例（`--team t_miyabi --def 1200`，恰在反超点附近）：
  属伤 24 082 / 穿透 24 046 / 攻击 23 434，最优与次优差 0.15% → 判等价，工具列出候选而不是硬给答案。
- `tests/test_recommend.py`（9 条）：1% 阈值、无平局、空输入与非正预测被拒、未知队伍、八队各跑一次、
  `--list-teams`/`--help`/`缺参` 的退出码。
- 报告 4.3 新增「落地演示」一段，数字由工具实时计算（不是手抄）。

**D2：局限补写**

- 报告 5.2 新增「其八」：E13 的「结论稳健」只覆盖真正进入计算路径的参数，
  积蓄加成指数与紊乱内置 CD 在本数据集**没有杠杆**（前者无积蓄加成来源、后者紊乱间隔大于 CD），
  因此稳健性结论不覆盖这两个参数——与 03 §8.1 的判定口径一致。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q        # 219 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.recommend --list-teams
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.recommend --team t_evelyn --def 1588
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.report    # 27 页
```

> 另：蕾米埃尔的「艾瑞儿」经用户确认**保持现状**（继续用棱镜布 `b_prism`），
> 该条从「待补」改为「已决定」，不再列为阻塞项。

## 2026-12-05 · P2 依赖清单 + P3 CI（推送即跑测试）

**P2：`requirements.txt`**

- 只锁 **9 个直接依赖**，不锁传递依赖（`pip freeze` 会把 `nvidia-*` 等平台包一起带进来）：
  `numpy 2.4.4` / `pandas 3.1.2` / `pydantic 2.14.4` / `PyYAML 6.0.3` / `torch 2.11.0` /
  `matplotlib 3.11.2` / `python-docx 1.2.0` / `lxml 6.2.1` / `pytest 9.2.0`。
- torch 两条路径写进注释：本机 CUDA 12.13（`2.11.0+cu130`，`download.pytorch.org/whl/cu130`）与纯 CPU
  （`2.11.0+cpu`，`/whl/cpu`）。已用 `pip install --dry-run torch==2.11.0` 验证：本机 `2.11.0+cu130`
  报 `Requirement already satisfied`——PEP 440 里本地版本号不参与 `==` 匹配，锁版本不会把 CUDA 轮子降级。
- README：快速开始补安装命令与「纯 CPU」两行；顶部加 CI badge；顺手清掉 B5 之后的过期数字
  （3 780 → 6 048 行、41 → 48 维、五队 → 八队排轴、172 → 219 条测试、F1–F15 → F1–F20），
  目录表补 `scripts/` 与 `.github/` 两行。

**P3：`.github/workflows/tests.yml`**

- 触发：push main / pull_request / workflow_dispatch；`permissions: contents: read`；30 分钟超时；
  pip 缓存指向 `requirements.txt`。
- 步骤：setup-python 3.12 → 装 CPU torch（`torch==2.11.0+cpu`，官方 CPU index）→ `pip install -r requirements.txt`
  → `pip check` → `python -m src.sim`（14 条用例要读 `samples.csv`）→ `python -m pytest tests -q`。
- 环境变量 `MPLBACKEND=Agg`、`PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`；**不跑** `src.analysis` / `src.analysis.report`。
- 模型类用例未训练时按 `skipif` 跳过，所以 CI 的 passed 数**少于本机 219**（写进 HANDOFF 坑 18）。

**验收**

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q     # 219 passed in 16.65s
pwsh -NoProfile -File scripts\run_all.ps1                          # 353 s 全链路
```

- 从零重建：先删 `data/processed/`、`outputs/metrics/`、`outputs/figures/`，再跑 `run_all`：
  sim 6 048 行 / 672 组（2.6 s）→ train M1 R²=0.9996 MAE=107.1 top-1=0.890（37.4 s）→
  pytest **219 passed**（16.8 s）→ E1–E13 与 F1–F20（292.7 s）→ 报告（3.4 s）。
- 重建后 `outputs/metrics/*.json`、PNG 与 `caption.md` 与提交版**逐字节一致**；只有 20 个 PDF 的
  `CreationDate` 变了（文件大小不变），已 `git restore` 回提交版，避免无意义 diff。
- P2 的「干净环境」验收由 CI 承担：ubuntu-latest + Python 3.12 + CPU torch 从零装 `requirements.txt`，
  比本机 venv 更接近外部复现的条件。

**执行环境备注**：本机 DSH 的 `workspace-write` 沙箱不允许 pytest 的 `tmp_path` 写 / 枚举系统临时目录，
22 条用例会假报 `PermissionError`（WinError 5），与仓库无关；切 full-access 或普通终端即 219 passed。

**CI 首次运行（推送 `f468348` 后）**

- run [`47533206269`](https://github.com/rtgug/zzz-combat-analytics/actions/runs/47533206269)：**success**，
  job `pytest (Python 3.12)` 六个步骤全绿（检出 / 装 Python / 装依赖 / `src.sim` / `pytest` / 收尾），首次触发即通过。
- CI 口径的测试数：按同一条件在本机复演（隐藏 `outputs/models/` 与 `outputs/metrics/metrics.json`）为
  **213 passed / 6 skipped**——6 条都是模型产物缺失时的 `skipif`，与 HANDOFF 坑 18 一致。
- 也就是说 CI 验证的是「引擎 + 契约 + 仿真 + 数据 + 分析纯函数」这一层；训练与出图仍以本机 `run_all` 为准。

**下一步**：P1 论文（`paper/`）仍是最大一块；A2 只动本机 docx。

## 2026-12-05 · 报告模板与成稿的入库边界排查

**结论**：当前分支与所有 refs **从未包含** `report/` 或任何 `.doc/.docx`（`git log --all -- "*.doc*"` 为空，
远端 `docs/` 只有 7 个 `.md`，`report/` 返回 404）；但 **GitHub 服务端仍保留** 16 个历史重写前的不可达提交，
其中 `8856b2e` 的 `report/` 下两份文件可凭 SHA 直接下载（raw 实测 HTTP 200）：

| 文件 | 大小 |
| :--- | ---: |
| `《大数据分析》课程设计报告_绝区零循环DPS预测.docx` | 3 490 787 B |
| `《大数据分析》课程设计报告模板.doc` | 58 368 B |

也就是说：**重写历史 + 强推只让旧提交不可达，并没有删掉服务端对象**。

**已做**

- `.gitignore` 补 `docs/*.doc`、`docs/*.docx`（`docs/` 下的模板副本）与 `.dsh/`（docx/pdf 技能运行时，约 10.7 MB）；
  `git check-ignore` 实测命中模板、成稿与 `.dsh/`，`git status` 干净。
- 今后任何提交都不会再带入这两份文件（`report/` 原本就已忽略）。

**未做（用户 2026-12-05 决定）**

- 暂不删库重建，也不联系 GitHub Support：旧对象只能凭 40 位 SHA 访问，不出现在分支、提交列表与网页目录里。
- 若日后要求「零残留」，最彻底的是**删除仓库后同名重建**（当前 0 star / 0 fork / 0 issue，代价只有 Actions 历史清零）；
  重写历史或 `push --force` 都不够。

**提醒**：论文（P1）尚未动笔，等用户审完报告再开始。

## 2026-12-05 · 报告版式对齐模板（A4 / 装订线 / 四号标题）

**发现**（对照 `report/《大数据分析》课程设计报告模板.doc` 第 43–52 段「课程设计格式要求」逐条实测）：

| 模板要求 | 修正前 |
| :--- | :--- |
| A4 纸 | **Letter**（21.59 × 27.94 cm）——`python-docx` 默认 Letter，之前只设了页边距 |
| 左侧装订线 0.5 cm | 缺失（gutter = 0） |
| 每节题目四号（14 pt） | 一级标题 14 pt ✅，**二级标题只有 12 pt** ❌ |
| 图不越出版心 | 图宽 6.2 in；A4 + 装订线后版心 15.5 cm，会溢出约 2 mm |

**修改**（`src/analysis/report.py`；报告由脚本重建，不手改 docx）

- `_configure`：显式 `page_width = 21.0 cm`、`page_height = 29.7 cm`、`gutter = 0.5 cm`
- `heading`：1–2 级标题统一 **14 pt 加粗**（段前段后 6 磅、行距 24 磅不变）
- `figure`：默认宽度 6.2 → **6.0 in**（15.24 cm，落在版心 15.5 cm 内）
- 另外把「WPS 开着报告时 `document.save()` 报 PermissionError」写进 HANDOFF 坑 19

**复核**（python-docx 逐段审计 + LibreOffice 渲染）

| 模板要求 | 成稿 |
| :--- | :--- |
| A4（21.0 × 29.7） | ✅ |
| 页边距 3.3/2.7/2.5/2.5 + 装订线 0.5 | ✅ |
| 正文中文宋体、外文 Times New Roman、小四 12 pt | ✅ 51 段正文 |
| 每节题目四号 14 pt 加粗、段前段后 6 磅 | ✅ 28 个标题 |
| 行距固定 24 磅 | ✅ 正文 / 标题 / 题注 |
| 首行缩进 2 字符 | ✅ 42 段 |
| 页眉小五宋体 9 pt 居中「苏州城市学院课程设计」 | ✅ |
| 页脚页码居中、页脚距 1.75 cm | ✅ |
| 页数 | 25 页（A4 + 旧表格；三线表后为 27 页，见下一条） |

**保留的惯例做法**（模板未规定，没有硬套「正文」规则）

- 图表题注与表内文字：五号 10.5 pt（34 段题注 + 15 张表）
- 代码清单：Consolas 9 pt、行距 14 磅（等宽便于阅读；模板的宋体/TNR 与小四只针对正文）
- 封面：26/18/16/14 pt 自定义版式（学院封面模板未随 `.doc` 提供，A2 待处理）

**未做**：模板要求的**目录**（四号宋体、章题目四号黑体、点线与页码）仍未加，属 A2；论文（P1）未动。

## 2026-12-05 · 表格改三线表 + 表题移到表上方

**背景**：模板只有「课程设计格式要求」的正文 / 页面 / 页眉页脚条款，**没有表格格式条款**；
模板自带的两张表（封面信息表、评分表）无表题、无显式边框。原报告用 `Table Grid`（全网格线）、
表题在表下方、列宽平均分配，长文本列被挤成三行。

**改动**（`src/analysis/report.py`）

- **三线表**：顶线 / 底线 1.5 磅，表头下线 0.75 磅，左 / 右 / 内部横竖线全部去掉
- **表头**：加粗、居中、跨页重复（`w:tblHeader`）；单行不跨页拆（`w:cantSplit`）
- **列宽**：按内容显示宽度分配（CJK 记 2、西文记 1），总宽 15.5 cm 版心，最小 2 cm
- **单元格**：上下留白 0.05 cm、左右 0.16 cm，垂直居中；短内容居中、长文本左对齐
- **表题在表上方**（GB/T 7713.1：表题在上、图题在下），`keep-with-next` 防脱表
- 标题段落加 `keep_with_next`，避免「3.2 数据清洗」落在页底、表翻到下一页
- 小表（≤ 8 行）整表不拆页；大表允许拆、表头重复

**复核**

- 15/15 张表：三线边框、表题在表上方、表头重复，列宽合计 15.5 cm（脚本逐表审计）
- LibreOffice 渲染 **27 页**；抽查封面、摘要、5、6、11–15、17、21 页，无叠字、无越界
- `pytest tests -q` → 219 passed

**顺带修正**：AGENTS §5 原写“图题在下、表题在下”，与 GB/T 7713.1 及本次改动冲突，
已改成“图题在下、**表题在上**”，并新增一条“表格版式”条款（三线表、表头重复、列宽不超版心）。

**标点**：按用户要求，报告正文里原来的直角引号统一改成中文双引号“”（86 处）；附录 PowerShell 代码里的双引号属于代码，保持原样。
