# zzz-combat-analytics

[![tests](https://github.com/rtgug/zzz-combat-analytics/actions/workflows/tests.yml/badge.svg)](https://github.com/rtgug/zzz-combat-analytics/actions/workflows/tests.yml)

基于 PyTorch BPNN 的《绝区零》队伍循环 DPS 预测与驱动盘选择分析（大数据分析课程设计）。

**待解问题**：给定队伍、配装与敌方环境，预测单轮循环 DPS，并判断主 C 的 5 号驱动盘（属性伤害 / 穿透率 / 攻击力）该选哪一个。

> 非官方工具，与 miHoYo/HoYoverse 无关。数据为模拟生成，不是游戏实测。

---

## 结果速览

| 指标 | 线性基线 M0 | BPNN M1（64-32，Adam） |
| :--- | ---: | ---: |
| R²（测试集） | 0.8972 | **0.9996** |
| MAE（DPS） | 1 891.1 | **107.1** |
| 选盘 top-1 | 0.396 | **0.890** |
| 平均后悔 | — | **0.68%** |

- 选盘评估覆盖 303 个测试组；误差集中在反超点附近（低防 0.889 / 中防 0.909 / 高防 0.943）。
- **反超点**：中立场景下仿真给出的属伤↔穿透交点为 **1 086–1 196** 防御（验收区间 1 000–1 300），模型预测落在 1 032–1 240。
- **邦布消融**：同一队伍只切邦布（专属 / 不带），逐队增益 +1.9% ~ +12.5%，且不改变任何一队的选盘结论。
- **参数敏感性**：6 个未标定参数 × 5 档，选盘翻盘率与反超点位移均为 0（其中 2 个参数在本数据集无杠杆，报告已点名）。

> R² 接近 1 是「标签由特征确定性生成」的必然结果，不是模型能力证据；本文以**反超点复现**与**选盘 top-1**作为主要证据。

## 数据集

自编数据集（解包配置 + 社区模拟器口径 + 自研引擎复算），一条命令可重建：

| 维度 | 规模 |
| :--- | :--- |
| 队伍配置 × 环境 × 5 号盘 × 扰动 | 16 配置（8 队 × 专属邦布 / 不带）× 42 环境（7 敌防 × 3 抗性 × 2 天气）× 3 盘 × 3 扰动 |
| 底稿 / 样本行 | **672 底稿 / 6 048 行 / 53 列** |
| 静态参数 | 21 名代理人 Lv.60 面板（逐行溯源）+ 8 条属性异常条 + 8 只邦布（8 个通道） |
| 排轴 | 8 支队伍 × 12 个动作 |

## 快速开始

```powershell
# 安装依赖（Python 3.12；版本锁定见 requirements.txt）
& "D:\miniconda3\envs\visomaster\python.exe" -m pip install -r requirements.txt

# 纯 CPU 环境（如 CI / 无显卡机器）：先装 CPU 版 torch，再装余下依赖
# python -m pip install "torch==2.11.0+cpu" --index-url https://download.pytorch.org/whl/cpu
# python -m pip install -r requirements.txt

# 一键复现：采样 → 建模 → 测试 → 分析 → 报告（本机 6–16 分钟，视负载）
pwsh -NoProfile -File scripts\run_all.ps1

# 分步执行（解释器固定为 miniconda visomaster）
& "D:\miniconda3\envs\visomaster\python.exe" -m src.sim               # 数据集 6 048 行
& "D:\miniconda3\envs\visomaster\python.exe" -m src.models.train      # 划分 + M0/M1 + 产物
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q       # 219 passed
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis          # E1–E11、E13 与全部图表
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.report   # 课程报告 .docx（25 页）

# 选盘工具（C6）：给一支队伍在给定敌防下推荐 5 号盘
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.recommend --list-teams
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.recommend --team t_evelyn --def 1588 --perturbation p1
```

推送 / PR 时由 `.github/workflows/tests.yml` 自动执行「装依赖 → `python -m src.sim` → `pytest tests -q`」；
CI 不跑分析与报告（那两步要十几分钟，且不影响测试结论），模型类用例在未训练时按 `skipif` 跳过。

## 实验与图表

| 编号 | 内容 | 图 |
| :--- | :--- | :--- |
| E1 | 数据画像（分布、相关性） | F1、F2 |
| E2 / E4 | 线性基线 vs BPNN；层数与优化器对照 | F10 |
| E3 | 多头 BPNN 消融（H2 在邦布通道加入后转为支持） | F3、F4 |
| E5 | 逐列置换重要性 + 分组置换重要性 | F6、F7 |
| E6 | 5 号盘反超点扫描 | F8 |
| E7 | 选盘混淆矩阵与分桶准确率 | F9 |
| E8 | 扰动 / 天气 / 队伍配置档（邦布带不带）/ 积蓄模型敏感性 | F5 |
| E9 | 单属性边际收益（稀释顺序） | F11 |
| E10 | 24 条词条预算的离散寻优 | F13 |
| E11 | 蒙特卡洛（每底稿 500 次扰动） | F12 |
| E13 | 6 参数敏感性 | F15 |

图表在 `outputs/figures/`（300 dpi PNG + PDF + `caption.md`），指标 JSON 在 `outputs/metrics/`。

## 目录

| 路径 | 内容 |
| :--- | :--- |
| `specs/` | 契约先行：字段字典（01）、乘区公式与黄金值（02）、实验矩阵（03） |
| `src/schema/` | 唯一数据契约层（Pydantic v2，`frozen` + `extra="forbid"`） |
| `src/engine/` | 十组纯函数乘区（防御 / 暴击 / 直伤 / 命破 / 锋御 / 异常 / 紊乱 / 极性紊乱） |
| `src/etl/` | 参数表、排轴、场景、样本表的读取入口与校验 |
| `src/sim/` | 面板装配、时间轴状态机、样本生成与数据集 CLI |
| `src/models/` | 48 维设计矩阵、按底稿分组划分、Ridge / BPNN / 多头 BPNN |
| `src/analysis/` | E1–E11、E13 实验、F1–F20 图表与报告生成器 |
| `data/` | `params/`（面板、异常条与邦布）、`rotations/`（八队排轴）、`scenarios/`（队伍配置档、环境网格与扰动） |
| `outputs/` | 指标 JSON、图表、模型产物（可整目录重建） |
| `tests/` | 219 条：黄金值、契约、仿真、排轴、划分、建模、分析 |
| `scripts/` | `run_all.ps1` 一键复现（采样 → 建模 → 测试 → 分析 → 报告） |
| `.github/` | CI 工作流 `workflows/tests.yml`：推送 / PR 装依赖 → `src.sim` → `pytest` |
| `report/` | 课程设计报告成稿（模板 `.doc` 保持原样）——**只在本机留存、不入库** |
| `paper/` | 对外发布的论文（中英双语）——入库；见 [paper/README.md](paper/README.md) |
| `docs/` | [交接](docs/HANDOFF.md) · [进度](docs/PROGRESS.md) · [剩余工作](docs/BACKLOG.md) |

## 数据声明

1. 数据不是玩家对局日志，而是「解包配置 + 社区模拟器输出」的**自编数据集**；生成规则、随机种子与扰动来源都在仓库脚本里。
2. 主标签是单轮总伤除以循环时长，不是 60 秒实测日志。
3. 参考仓版本口径不一（配置 3.4.0 / 前端 3.4.1 / 数据表 3.0–3.3），不合并声称「3.4 全量」。

## 已知简化（报告第 5 部分详述）

- 队伍增益用一组**校准值**（增伤 0.78 / 攻击% 0.44）代替逐角色队友增益，仅为让反超点落回参考区间；
- 排轴倍率按参考仓的 `prof.shares` 分配，是**预算值**，不是逐招解包倍率；
- 持续型异常在触发瞬间一次结算总倍率，逐跳时序未建模；套装、音擎的效果未进面板。
- **风属性的涡流（02 §7.2）未实现**：新增的洛克茜是风属性，本 sim 按普通紊乱结算，风行的紊乱读数只能当上界看。
- 后三支队伍的排轴是「同职业模板迁移」（沿用模板的动作序列与预算，按 impact 折算 daze），不是逐招编排。
- 邦布已按八个通道建模（失衡 / 增伤 / 贯穿 / 固定攻击 / 精通 / 回能 / 连携 / 积蓄），
  但它的连携、积蓄与回能只作用在时间轴上、不进面板特征——这是模型 top-1 从 0.947 回落到 0.872 的主因（报告 5.2 已点名）。

## 许可

本仓库以 [MIT](LICENSE) 许可发布；第三方来源、引用边界与商标声明见 [NOTICE.md](NOTICE.md)。

- `zzz-dmg-calculator`（GPL-3.0-only）：只提取数学公式、数值结果与机制结论，未复制源码 / 结构 / 命名；若将来引入其代码，本仓库须整体改为 GPL-3.0；
- `ZZZ_DMG_OPT`（MIT）：面板拆分与公式用于对拍，版权归原作者；
- `ZenlessData`：仅做字段与身份核对，未搬运数据文件；
- 本仓库不含 `_refs/`（2.7 GB 只读参考区，已 gitignore）；
- 游戏内容与商标归 miHoYo / HoYoverse 所有，本项目为非官方工具。