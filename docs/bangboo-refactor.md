# 邦布重构方案（已执行）

> 状态：**已完成（2026-12-05）**，对应 `docs/BACKLOG.md` 的 **B4**。
> 落地记录（口径、数字、偏离本方案之处）见 [PROGRESS](PROGRESS.md) 的「B4 邦布重构落地」一节；
> 本文保留为设计与施工单原件，第 6 节的数字清单已在执行时逐条复核。
>
> 与本文的三处偏离（都已在 PROGRESS 留痕）：
> 1. 第 8 节开放问题 1「每队配哪只」：实际选 `b_sharkboo` / `b_belion` / `b_knightboo` / `b_prism` / `b_rocketboo`（不是 b_gulliver——本数据集没有电属性队伍），
>    目标是**五只合起来覆盖八个通道**；
> 2. 第 1.4 节估的「真实影响 12–18%」是**上限**，实测逐队 −0.5% ~ +12.5%；
> 3. 第 7 节验收 3 的「反超点先看新值」：蕾米埃尔队 1 196 → 1 156（邦布推动），其余三队不变，全部落在 1 000–1 300，按第 ③ 条直接采用。
> 本文是给下一个执行者（AI 或人）的完整施工单：现状、目标、逐文件改动、验收与风险都在这里，不需要重新调研。
> 背景：2026-12-05 用户指出「不同配队应该配不同的邦布」，复核后发现邦布不仅**归属错了**（被当成环境轴），
> 还**只实现了一半**（规格 02 §9 要求的五个通道，只落实了两个）。

## 1. 现状与差距

### 1.1 规格要求（`specs/02-combat-engine.md` §9）

> 邦布：独立伤害与积蓄来源，不进入角色面板快照。字段：`daze_bonus`、`elem_buildup`、`chain_mv`、
> `team_dmg`、`team_atk_flat`、`team_ap`、`team_sheer`、`er_flat`。邦布积蓄不稀释角色快照，单独记账。

### 1.2 实现现状

| 通道 | 规格 | 实现位置 | 状态 |
| :--- | :--- | :--- | :--- |
| `daze_bonus` | ✅ | `src/sim/timeline.py:178` | 已实现 |
| `team_ap` | ✅ | `src/sim/panel.py:182` | 已实现 |
| `team_atk_flat` | ✅ | `src/sim/panel.py:181` | 已实现 |
| `team_dmg` | ✅ | 无 | **缺字段、缺应用**（全仓 0 处引用） |
| `team_sheer` | ✅ | 无 | **缺字段、缺应用** |
| `chain_mv` | ✅ 独立伤害 | `data/scenarios/environments.yaml` 里配了但没人读 | **未实现** |
| `elem_buildup` | ✅ 独立积蓄 | 同上，配了没人读 | **未实现** |
| `er_flat` | ✅ | 配了没人读 | **未实现** |

### 1.3 归属错误

- 现状：邦布是**环境轴**（`data/scenarios/environments.yaml` 的 `bangboos`，`none` / `b_robin` 对五队一视同仁）。
- 实际：邦布是**配队的一部分**（有阵营与属性偏向，换队伍就该换邦布）。
- 参考仓体量：`DEFAULT_BANGBOOS` 有 **21 种**，我们只建了 2 种（其中 1 种是「不带」）。

### 1.4 影响量化（以罗宾 `b_robin` 为例）

| 项 | 数值 | 现在的影响 |
| :--- | ---: | :--- |
| `team_dmg` | +4.5% 增伤括号 | 所有带罗宾的行少算约 4.3% |
| `chain_mv` | 510 / 循环 | 少算一次独立伤害（量级相当于一次大技能） |
| `elem_buildup` | 以太 0.10 / 冰 0.08 | 异常与紊乱被系统性低估 |

结论：`E8` 里「邦布带来 6.7% 增益」只是精通 + 失衡那部分，真实影响估计 **12–18%**；
而且它偏直伤，会推动「属伤盘 ↔ 穿透盘」的反超点。**当前报告的 E8 读数是被低估的。**

## 2. 目标设计

### 2.1 归属：邦布 → 队伍配置

- `TeamComp`（或新增的 `TeamConfig`）持有 `bangboo_id`，指向 `data/params/bangboos.yaml` 的条目；
- 每队两个配置档：**「专属邦布」/「不带邦布」**（后者作消融，一眼看出邦布对本队贡献）；
- `EnvironmentGrid` **去掉** `bangboos` 维度，环境只剩 `敌防 × 抗性 × 天气`。

### 2.2 规模不变

| 维度 | 现状 | 重构后 |
| :--- | :--- | :--- |
| 环境 | 7 × 3 × 2 × 2（含邦布）= 84 | 7 × 3 × 2 = **42** |
| 队伍配置 | 5 | 5 × 2（带/不带邦布）= **10** |
| 底稿 | 420 | 10 × 42 = **420**（不变） |
| 行数 | 5 × 84 × 9 = 3 780 | 10 × 42 × 9 = **3 780**（不变） |

> 行数与底稿数都不变，只把「邦布」从环境维度挪到队伍维度——这是本次重构最省的地方：
> 数据集形状不变，划分逻辑、特征矩阵、模型都不用动。

## 3. 数据口径（新增通道怎么算）

需要先定死，否则不同人算出来的数不一样。建议口径（写在 `specs/02` §9 里）：

1. **连携伤害**：每循环一次，倍率 `chain_mv`，伤害 = `MV × 队伍最高面板攻击 × 防御区 × 抗性区 × (1 + DMG%)`；
   **不吃暴击、不吃失衡乘区、不吃锐利**（邦布不继承角色暴击面板），固定按「一次直伤」结算；
   时刻取循环中点（当前不建模它的动作时长），并在 `RunResult` 里单列 `bangboo_dmg` 审计。
2. **积蓄捐赠**：循环开始时，对 `elem_buildup` 里的每个属性，往对应积蓄条加 `amount × 条阈值`（即 10% 条 = 0.10）。
3. **能量**：循环开始时给三名角色各加 `er_flat`。
4. **`team_dmg` / `team_sheer`**：进 `bucket.dmg_bonus` / `bucket.sheer_dmg`，与天气同通道（加性）。

## 4. 逐文件改动清单

| # | 文件 | 改什么 |
| --- | :--- | :--- |
| 1 | `src/schema/enemy.py` | `BangbooUnit` 补 `team_dmg: float = 0.0`、`team_sheer: float = 0.0` |
| 2 | `src/schema/team.py` | `TeamComp` 加 `bangboo: BangbooUnit \| None = None`（或 `bangboo_id`） |
| 3 | `src/sim/panel.py` | 邦布段补 `bucket.dmg_bonus += bangboo.team_dmg`、`bucket.sheer_dmg += bangboo.team_sheer` |
| 4 | `src/sim/timeline.py` | 循环开始：ER 捐赠 + 积蓄捐赠；循环末：一次连携伤害；`RunResult.bangboo_dmg` |
| 5 | `src/schema/enemy.py` | `StageEnv` 去掉 `bangboo`（或保留但不再由环境注入，改由 team 传） |
| 6 | `src/etl/scenarios.py` | `load_teams` 读邦布；`load_environment_grid` 不再读 `bangboos` |
| 7 | `data/params/bangboos.yaml` | **新建**：把要用的邦布从参考仓逐条抄「数值与机制」，带 `source`（GPL 只取数） |
| 8 | `data/scenarios/teams.yaml` | 每队加 `bangboo` + `bangboo_alt`（或不带）；`environments.yaml` 删 `bangboos` |
| 9 | `src/sim/dataset.py` | 环境单元循环去掉邦布；底稿 = 队伍配置 × 环境；`run_meta.json` 的 `bangboos` 改记队伍级 |
| 10 | `src/sim/sample.py` | `SampleFeatures.bangboo_id` 仍保留（从队伍配置取），特征里换 one-hot 或保持字符串列 |
| 11 | `src/analysis/environment.py`（E8） | 邦布那一行改成「带专属 / 不带」对比 |
| 12 | `src/analysis/report.py` | 4.4 的 E8 段落、5.2 的缺陷清单、表 4-10 全部复核 |

## 5. 施工顺序

```powershell
# 1. 规格先行：02 §9 写清第 3 节的口径；03 §8 的环境轴去掉邦布
# 2. 数据：新建 data/params/bangboos.yaml；改 teams.yaml / environments.yaml
# 3. 代码：按第 4 节 1→4→6→7→9 顺序改，每步补测试
# 4. 全链路重跑（约 6 分钟）
pwsh -NoProfile -File scripts\run_all.ps1
# 5. 复核报告正文里写死的数字（见第 6 节清单）
```

## 6. 报告里需要复核的硬编码数字

| 位置 | 现在写的 | 为什么可能变 |
| :--- | :--- | :--- |
| 4.4 E8 段 | `17 463 → 15 829 → 13 709` | 邦布通道变了，均值全变 |
| 4.4 E8 段 | 「邦布只带来约 6.7% 的增益」 | 补完通道后必然变大 |
| 4.3 E9 段 | 「+87.6% / +56.2% / +35.1% / +31.2%」 | 面板括号变化 → 边际收益变 |
| 4.3 E6 段 | 「1 196 / 1 050–1 449」 | 反超点可能移动 |
| 4.4 E13 表 | `2.29% / 5.33% / 3.23%` | 敏感性幅度随基线变 |
| 5.2 缺陷 | 「邦布独立伤害未建模」 | 补完后删掉这条 |
| 附录 / README | 「3 780 行 / 53 列」 | 行数与列数不变，但底稿构成说明要改 |

## 7. 验收

1. `python -m pytest tests -q` 全绿，且**新增 3 条黄金测试**：
   - 无邦布时 `RunResult.bangboo_dmg == 0`；
   - 有邦布时 `bangboo_dmg > 0` 且与手算一致（误差 < 1e-9）；
   - `team_dmg` 只进 DMG% 括号（不影响 `atk_panel`）。
2. `python -m src.sim` 后：`rows=3780`、`groups=420`、列数 53 不变；
3. 反超点：**先看新值**。若落在 1 000–1 300，直接采用；若跑偏，按下面优先级处理：
   - ① 先确认不是实现错误（手算一队一档，对拍）；
   - ② 允许再校准一次 `TeamBuff`（`dmg_bonus` / `atk_pct`），并**在报告里注明这次校准是为了补偿队友系统缺失**；
   - ③ 仍跑偏则改验收口径为「与参考实现同向、量级一致」，并写进 5.2。
4. 报告重建 24 页、19 图、14 表，且第 6 节清单里的数字逐条复核过。

## 8. 开放问题（执行前需要确认）

1. **每队配哪只邦布**：需要按属性/阵营挑（例如以太队 → `b_robin`、电队 → `b_gulliver`、物理队 → `b_belion`），
   每条都要在 `data/params/bangboos.yaml` 里写 `source`；参考仓共 21 只，先只做 5 只即可。
2. **连携伤害是否吃失衡乘区**：当前口径为「不吃」，若判定不同，改一个乘区即可，但要在 02 §9 写清。
3. **`elem_buildup` 的单位**：参考仓写作 0.10，本文按「条阈值的 10%」解释；若语义是「每次命中的积蓄贡献 +10%」，
   则改法完全不同（应乘在动作积蓄上），需要对照参考仓的实现再确认一次。

## 9. 回滚

本次改动全部落在 `src/`、`data/params/`、`data/scenarios/`，且数据集可由 `python -m src.sim` 重建；
回滚只需 `git revert` 对应提交并重跑 `scripts/run_all.ps1`，无需手工恢复数据。
