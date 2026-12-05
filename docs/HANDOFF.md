# 交接说明（HANDOFF）

> 给下一个对话的代理：**先读这份，再动代码**。仓库里的 `AGENTS.md` + `specs/` + 本文件已包含全部上下文，不需要用户重新解释。
> 剩余工作已固化成清单：[`docs/BACKLOG.md`](BACKLOG.md)（分 A 交付阻塞 / B 规范欠账 / C 可选增强 / D 文档与报告打磨，每项带验收标准）。

## 一句话现状

代码与数据全部就绪并已推送到 `origin/main`：引擎、契约、参数表、时间轴、排轴、**6 048 行数据集**、Ridge/BPNN/M2、**E1–E11、E13 与 F1–F20**、选盘 CLI；**B1/B2/B4/B5 已完成**，**A1 已提交**，**P2/P3 已完成**（依赖清单 + CI，首次 run 47533206269 已绿）。
**历史已重写**（抹掉 `report/` 并修正一条提交信息）——别人必须**重新 clone**，旧的本地副本不要直接 pull。
**B4 邦布重构已落地**（2026-12-05）：邦布从环境轴搬到**队伍配置**（5 队 × 专属/不带 = 10 配置），环境 84 → 42 格，八个通道全部补齐；
反超点 1 156–1 196 仍在验收区间；逐队邦布增益 −0.5% ~ +12.5%。详见 [PROGRESS](PROGRESS.md) 的「B4 邦布重构落地」。

## 必读顺序

1. [`AGENTS.md`](../AGENTS.md) —— 项目契约：技术栈、目录边界、数据契约、GPL 红线、完成定义
2. [`specs/01-etl-schema.md`](../specs/01-etl-schema.md) —— 字段契约与白名单
3. [`specs/02-combat-engine.md`](../specs/02-combat-engine.md) —— 公式宪法（Z1–Z9）与黄金测试 G1–G15
4. [`specs/03-analysis-experiments.md`](../specs/03-analysis-experiments.md) —— 实验矩阵 E1–E13、图表 F1–F15
5. [`docs/PROGRESS.md`](PROGRESS.md) —— 进度与验收记录
6. [`data/params/README.md`](../data/params/README.md) —— 参数表口径、来源与已知偏差
7. [`docs/BACKLOG.md`](BACKLOG.md) —— **剩余工作的唯一清单**，接手先照它排优先级
8. [`paper/README.md`](../paper/README.md) —— 对外论文的定位、硬约束与待定项（报告不入库、论文入库）

## 已完成

| 层 | 内容 | 位置 |
| :--- | :--- | :--- |
| 规格 | 01 字段契约 / 02 公式 / 03 实验，已按参考实现校准 | `specs/` |
| 引擎 | 防御、暴击、直伤、命破、锋御、异常、紊乱、极性紊乱 | `src/engine/` |
| 契约 | Pydantic v2 模型，`frozen + extra="forbid"` | `src/schema/` |
| 参数 | `agents.csv` **21 行** Lv.60 面板 + 逐行溯源；`anomaly.yaml` 八条异常条 + 14 条标量参数；`bangboos.yaml` 8 只邦布 × 八通道；读取入口、对齐测试、字段字典 | `data/params/`、`src/etl/` |
| sim | 面板装配 / 时间轴状态机（失衡·异常·紊乱·资源/**邦布八通道**）/ 底稿→三行样本 | `src/sim/` |
| 排轴 | **八队**循环排轴 + 口径说明；端到端跑通 | `data/rotations/`、`src/etl/rotations.py` |
| 扩样 | 场景目录（队伍/配装/网格/扰动）+ 数据集生成 CLI + **53 列**样本表（**6 048 行**，含 `is_outlier`） | `data/scenarios/`、`src/sim/dataset.py` |
| 建模 | **48 维**设计矩阵、分组划分、M0 Ridge、M1 BPNN、指标、产物与 CLI | `src/models/` |
| 分析 | E1 画像、E2/E4 对照、E3 多头消融、E5 归因、E6 反超点、E7 选盘决策、E8 环境敏感性、E9 边际收益、E10 词条寻优、E11 蒙特卡洛、E13 敏感性 | `src/analysis/` |
| 报告 | 五部分（**27 页 / 15 表 / 19 图**，本机、不入库），三线表 + 图题在下/表题在上；数字从 metrics JSON 读；图文下限已写进 AGENTS §5 | `report/`、`src/analysis/report.py`、`src/analysis/figures_extra.py` |
| 测试 | G1–G15 + G12b/G12c + 契约 + 参数 + 异常条 + sim + 排轴 + 场景 + 数据集（含离群检测）+ 划分/建模 + 多头 + 分析 + 邦布 + 选盘 CLI（**219 passed**） | `tests/` |

## 关键决策（不要重新讨论）

- **实验队伍 8 支**：`t_miyabi`（星见雅+南宫羽+柚叶）、`t_yixuan`（仪玄+琉音+卢西娅）、`t_ye`（叶瞬光+琉音+千夏）、`t_remielle`（蕾米埃尔+普罗米娅+菲欧妮）、`t_wanchang`（挽昼+知更鸟+诺姆）、
  `t_yixuan_fufu`（仪玄+橘福福+潘引壶）、`t_evelyn`（伊芙琳+橘福福+耀嘉音）、`t_clara`（克拉蕾+洛克茜+丽娜）；后三支由用户 2026-12-05 指定
- **艾莲+莱卡恩+苍角**：保留为 oracle 锚定队，**不进入训练集**，只用于 `02 §13` 的排序校验
- **E12 环境聚类**：选做，不并入验收；**E13 参数敏感性**必修
- **属性覆盖**：只有 冰/以太/物理/火 + 流明，**没有电与风**，报告中不得写“全属性覆盖”
- **邦布归属**：邦布是**配队的一部分**（每队专属 + 不带两档消融），不是环境轴；已按 [bangboo-refactor.md](bangboo-refactor.md) 落地，
  邦布由用户指定（星见雅→巴特勒、叶瞬光→咔嚓仔、挽昼→梦游布；蕾米埃尔原要「艾瑞儿」，参考数据无此邦布，暂用棱镜布），
  数值在 `data/params/bangboos.yaml`，配置档在 `teams.yaml` 的 `bangboo` / `bangboo_alt`
- **数据规模**：672 底稿 / 6 048 行（16 个队伍配置 × 42 环境）
- **发布策略（2026-12-05 决定）**：**课程报告不入库**——`report/` 已在 `.gitignore` 里，只在本机留存；
  对外发布另写**中英双语论文**放 `paper/`（该目录入库，见 [paper/README.md](../paper/README.md)）。
  报告仍由 `python -m src.analysis.report` 重建，但重建产物不再提交。

## 环境

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q    # 210 passed
```

- 不要用 PATH 上的 `python`（那是 3.14 的全局环境）
- 已装：pytest 9.2.0、pydantic 2.14.4、pandas 3.1.2、torch 2.11.0+cu130、matplotlib、python-docx、lxml、PyYAML
- 依赖清单在 `requirements.txt`（P2，9 个直接依赖锁版本）：换机器 `pip install -r requirements.txt`；
  纯 CPU 先装 `torch==2.11.0+cpu`（官方 CPU index），见 README「快速开始」
- CI：`.github/workflows/tests.yml`，推送 / PR 自动「装依赖 → `python -m src.sim` → `pytest tests -q`」
- pandas 是 3.x 大版本，遇到类型怪异先怀疑它

## 下一步（按顺序）

**没有「下一步」的脑内清单了——全部在 [`BACKLOG.md`](BACKLOG.md) 里。** 当前优先级：

1. **P1 论文（中英双语，入库）**——最大一块，见 [`paper/README.md`](../paper/README.md)；数据源只认 `outputs/metrics/*.json` 与 `outputs/figures/`。
2. **A2 报告目录与封面**（只改本机 docx，不入库）。
3. C 组可选：C1 队友增益（会重算全部数字）、C2 套装/音擎、C3 DoT 逐跳、C5 扩容、C7 HuggingFace。
4. 已完成：A1 提交、A3 脚本、B1–B5、C6 CLI、D2/D3、**P2 依赖清单、P3 CI**；已决不做：B3 E12、C4 扩样、C8（并入 P3）。

C 组（队友增益 / 套装 / DoT 逐跳）工作量大且会重算全部数字，除非明确要求，默认不动；E12 已决选做。

> 参数表遗留：千夏核心 `+21%` 攻击未落表、仪玄核心 `+420` 生命已折叠进 `base_hp`、挽昼 CR 与 `L` 未标定；异常侧还差 02 §7.2 涡流表、`abloom.yaml`（§7.4 `mv_per_10_ap`）与异常条 debuff 文案（详见 `data/params/README.md`）。

## 十九个坑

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
12. E6 的真值交点六队在 1 086–1 196 之间（叶瞬光队 1 086，蕾米埃尔队 1 156，其余 1 196），因为增益基线是逐队相同的 `TeamBuff`；
    交点差异目前只来自邦布（增伤/精通改变属伤盘价值），不要当成「队伍机制差异」的证据——那要等队友系统落地
13. 锋御 `cs2` 的截断（`clamp(CR−1, 0, 1)`）曾经写漏下限，CR<100% 时直接少算 25%——边界测试必须覆盖 CR<100%（G12b/G12c）
14. E10 的代理模型只对**训练分布附近**的词条分配可信：训练集是 CR10/CD10/ATK8，全堆攻击或全堆暴伤属外推，模型 top-1 会崩（regret 12–19%）。E10 的结论必须写成「仿真穷举给出的最优」，而不是「模型找到的最优」
15. `robin`（知更鸟，角色）和 `b_robin`（罗宾，邦布）是两样东西，写代码和写报告都别混
16. 邦布已经是**队伍配置**（`teams.yaml` 的 `bangboo`/`bangboo_alt`），不要再往 `environments.yaml` 里加；
    带/不带邦布的配装完全相同，**主键必须用 `team_config_id`**（`sample_id` 与 `base_recipe_id` 都已改用），
    只用 `team_id` 会撞 id。另外邦布的连携/积蓄/回能**不进面板特征**，模型只能靠邦布 one-hot 区分它们——
    所以别奇怪为什么 top-1 从 0.947 掉到 0.872
17. `report/` 是**本地目录**：`git add report` 会被 `.gitignore` 挡掉，也不要 `git add -f`；
    `docs/*.doc` / `docs/*.docx` 同样已忽略（`docs/` 下有一份模板副本）。
    **但要注意**：2026-12-05 的重写历史只让旧提交变得不可达——GitHub 服务端仍保留 16 个重写前的提交
    （`8856b2e` 及祖先），其中 `report/` 的成稿（3.49 MB）与模板（58 KB）**可凭 SHA 直接下载**（raw 实测 200）。
    用户 2026-12-05 决定**暂不处理**；要彻底零残留只能删库同名重建或找 GitHub Support，重写历史/强推都不够。
18. CI（`.github/workflows/tests.yml`）**只跑到测试**：先 `python -m src.sim`、**不训练**，模型类用例按 `skipif` 跳过，
    所以 CI 的 passed 数**少于本机 219**；别把 CI 当图表/报告生产线，也别因为 CI 少几条就以为漏测
19. 生成报告时如果 **WPS / Word 正开着**同名 docx，`document.save()` 会抛 `PermissionError`（Windows 文件锁）；
    先关文件再跑 `python -m src.analysis.report`（`run_all` 的第 5 步同理），否则前四步白跑

## 验收门（任何时候都成立）

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q
```

红一条 = 偏离了 `_refs` 的公式，先查引擎再查测试。