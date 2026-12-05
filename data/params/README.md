# data/params · 静态参数快照

本目录存放**人工摘录、带溯源**的静态参数，是 `src/etl/` 的唯一取值来源。
与 `data/processed/`（可整目录重建的 ETL 产物）不同，这里**禁止脚本整表导出**：
数值必须逐字段摘录并标 `source`，否则报告里说不清来源（见 [specs/01 §2、§4.6](../../specs/01-etl-schema.md)）。

## 文件

| 文件 | 内容 | 状态 |
| :--- | :--- | :--- |
| `agents.csv` | **21 名**代理人的 Lv.60 面板（8 队 × 3 人，琉音/橘福福在两队复用） | 已建，逐字段溯源 |
| `anomaly.yaml` | 八条异常条规格 + 异常/紊乱/极性紊乱/耀化标量参数 | 已建，逐条溯源 |
| `bangboos.yaml` | 五只实验邦布的八个通道（失衡/增伤/贯穿/攻击/精通/能量/连携/积蓄） | 已建，逐条溯源 |

## agents.csv 口径

- 只记 **Lv.60、核心满级**（`core_rank=6`，参考仓 `coreStatScale=1.0`）的面板；技能等级、影画、音擎、驱动盘都不在这里。
- 面板 CR 不直接存：表里只存 `core_crit_rate`，最终面板 CR = 0.05（游戏常量）+ `core_crit_rate` + 盘/增益。
- `panel_basis` 区分两种白字口径：
  - `explicit`（8 行）：`base_atk` 是纯白字，核心白字单列在 `core_base_atk_bonus`，两者相加 = 参考仓面板 ATK。
  - `merged`（6 行）：上游只公布合并面板，核心白字已含在 `base_atk` 里，`core_base_atk_bonus` 必须为 0。
  - 两种口径对 `atk_panel = (base_atk + 核心白字) × (1 + ATK%)` **等价**，不会引入偏移；读取入口会拒绝 `merged` 行填核心白字。
- `anomaly_mastery` / `anomaly_proficiency` / `energy_regen` 是**面板值**，已含上游并入的核心加成（例如卢西娅核心回能 +0.36 → `er=1.56`）。
- 逐列字典见 [specs/01 §4.6.1](../../specs/01-etl-schema.md)；列顺序即契约。
- **2026-12-05 扩容**：为新增三支队伍补了 7 行（伊芙琳、橘福福、洛克茜、丽娜、耀嘉音、潘引壶、克拉蕾），全部取自
  `defaults.ts` 的 `AgentDef` 行、口径同 6 个 `merged` 老行（面板为核心并入值，`core_crit_rate = 面板 CR − 0.05`）。
  其中 5 行记 `provisional`：橘福福（潜能 1 影未建模）、洛克茜（风属性、涡流未实现）、丽娜（核心 30% 穿透无字段）、
  潘引壶（A 级、HP 转伤未实现）、克拉蕾（CR 与撕裂伤未标定）。**`faction` 一列对新增角色记 `unknown`**——本仓没有核对这些角色的阵营，
  不编造；该字段只用于额外能力判定，本 sim 未启用。

## anomaly.yaml 口径

- 范围：八条异常条（总倍率、跳伤、紊乱步长与每跳倍率、基础积蓄）+ 14 条标量参数（异常等级系数、积蓄幂指数、紊乱常数、极性紊乱 AP 项、耀化 Refringe 项、异常双暴上限）。
- 一条记录 = 一条异常条或一个标量参数，均带 `source` / `source_ref` / `verified_on` / `status`；逐字段字典见 [specs/01 §4.6.2](../../specs/01-etl-schema.md)。
- 结构约束由读取入口强制：8 条必须齐全、`instant` 不得带跳伤、`dot` 必须满足「每跳 × 跳数 = 总倍率」。
- 与 `src/engine/constants.ANOMALY_BARS` 是同一组数：引擎保持纯函数不读文件，参数表是记录视图，`tests/test_anomaly_params.py` 逐字段比对两边防漂移。
- 交叉核对：八条的总倍率与基础积蓄已与 `zzz-dmg-calculator@ff2c063` 的 `docs/reports/zzz-v3.4-dilution-data.json#anomBarSpecRows` 对照（`baseTotalMvPct = base_mv × 100`，8/8 一致）。
- 故意不落盘：02 §7.2 涡流表（5 支实验队伍无风属性）、§7.4 异放 `mv_per_10_ap`（进 `abloom.yaml`）、异常条 debuff（畏缩 +7.5% 失衡值、霜寒 +10% 暴伤、冰焰 +20% 积蓄）。

## bangboos.yaml 口径

- 邦布是**队伍配置**的一部分（02 §9.1），不是环境轴：每队一个专属邦布 + 一个「不带」消融档。
- 八个通道与落点见 [specs/02 §9.2](../../specs/02-combat-engine.md)：`daze_bonus` 进失衡速率，`team_dmg` 进 DMG% 括号，
  `team_sheer` 进命破贯穿力，`team_atk_flat` 进固定攻击（不吃 ATK%），`team_ap` 进属性精通，
  `er_flat` 循环开始发放能量，`chain_mv` 每循环一次独立连携伤害，`elem_buildup` 按条阈值比例捐赠。
- 单位：比率存 0–1 小数；`chain_mv` 存**倍率小数**（上游记 460 → 本表 4.60，01 §5.5）；`elem_buildup` 是条阈值的比例。
- 选布依据写在文件头与每条 `note` 里；五只合起来覆盖全部八个通道，`tests/test_sim_bangboo.py` 断言这一点。
- 逐字段字典见 [specs/01 §4.6.3](../../specs/01-etl-schema.md)。

## 来源

| 用途 | 仓库 | 提交 | 许可 |
| :--- | :--- | :--- | :--- |
| 面板数值（14 行） | `zzz-dmg-calculator` | `ff2c063` | GPL-3.0-only |
| 邦布数值（5 只 × 八个通道） | `zzz-dmg-calculator` | `ff2c063` | GPL-3.0-only |
| 核心白字/核心暴击拆分（8 行）与公式对拍 | `ZZZ_DMG_OPT` | `819b972` | MIT |

- 只取**数值事实**，未复制任一仓库的源码、数据结构或注释。
- `ZZZ_DMG_OPT` 为 MIT 许可，版权归其作者；`zzz-dmg-calculator` 为 GPL-3.0-only。
  本项目为非官方课程作业，不包含上述仓库的衍生代码，来源在报告与 `docs/` 中注明。
- `source_ref` 的 `src/data/defaults.ts:NN` 指向 GPL 仓 `AgentDef` 行号，`source_record_id` 是该行的内部 id（如 `1091`），便于回查。
- `upstream_key` 是 `ZZZ_DMG_OPT` 的键（如 `nangong`），只在有该仓数据时填写，供 §13 的公式对拍使用。

## 已知偏差（报告必须如实写）

| 行 | 偏差 | 处理 |
| :--- | :--- | :--- |
| miyabi / ye_shunguang / chinatsu / promia / fione / wanchang | 只有合并面板，核心白字无法拆分 | `panel_basis=merged`；数值与参考仓一致，仅口径不同 |
| chinatsu | 参考仓另有核心自身攻击 `+21%`（`cp_atk`），`CoreStats` 无对应字段 | 暂未计入，`status=provisional`，交 sim 阶段处理 |
| wanchang | 锋御面板 CR `0.338`（两件锋御一致）与基础撕裂伤 `L=1.5` 均未经游戏内标定 | `status=provisional`，进 E13 参数敏感性 |
| yixuan | 核心固定生命 `+420` 无字段可放 | 折叠进 `base_hp`（两种写法对 `hp× (1+HP%)` 等价） |
| nangong | 参考仓把核心 `AP+120` 记作 `prof.self_ap`（运行期自增益）而非并入面板 | 面板 `ap=93`，该增益交 sim 层按角色自增益结算 |
| remielle | 核心 `AP+54` 是常驻的，已并入面板 `ap=170` | 与 nangong 的差异来自上游口径，非录入错误 |
| b_knightboo | `er_flat = 0.16` 的「能量点」口径是本项目的解释（上游只写「折算等效回能」） | 记 `provisional`；对 DPS 的影响可忽略，但通道必须落地 |
| b_sleepwalker（未选用） | 上游描述里「为挽昼提供 +2.5%~+5% 独立增伤」在结构化字段里记为 0 | 不采用该邦布；选 b_rocketboo，理由见 bangboos.yaml 文件头 |

## 复算与校验

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests/test_params_agents.py tests/test_anomaly_params.py -q
```

测试逐字段对齐参考仓面板（误差 0，暴击率 1e-12 浮点余量），并检查列顺序、`merged` 行口径、
五支队伍的成员覆盖、7 种职业与属性覆盖声明，以及读取入口对未知列/非法枚举/重复主键的拒绝行为。

邦布：`tests/test_sim_bangboo.py` 断言八个通道全部覆盖、`elem_buildup` 越界被拒、三条黄金测试（无邦布连携为 0 / 连携手算一致 / team_dmg 只进 DMG% 括号）。

## 新增一行

1. 从参考仓**定点读取**该角色的 `AgentDef` 行（禁止脚本整表导出），核对 `hp/atk/def/cr/imp/am/ap/er`。
2. 填齐 `source`、`source_record_id`、`upstream_key`、`source_ref`、`verified_on`、`status`、`note`。
3. 在 `tests/test_params_agents.py` 的 `REFERENCE_PANEL`（以及必要时 `TEAMS`）里登记期望值。
4. 跑上面的 pytest；红了先查录入，再怀疑参考仓提交号是否变了。

异常条：改 `anomaly.yaml` 的对应节点后跑 `tests/test_anomaly_params.py`；条数不足、单次条带跳伤、或跳伤与总倍率对不上，读取入口会直接拒绝。