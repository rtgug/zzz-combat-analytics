# AGENTS.md

> 本文件是本仓库对自动化助手与协作者的长期工作契约。与用户当轮指令冲突时，以用户指令为准。
> 接手已有工作时，先读 [docs/HANDOFF.md](docs/HANDOFF.md)（现状、决策、下一步、坑）。

## 1. 项目定位与技术栈

**课题**：《基于 PyTorch BPNN 的〈绝区零〉队伍循环 DPS 预测与驱动盘选择分析》（大数据分析课程设计）。

**待解问题**：给定队伍、配装与敌方环境，预测单轮循环 DPS，并判断主 C 的 5 号驱动盘应选属性伤害 / 穿透率 / 攻击力。

| 层 | 选型 | 约束 |
| :--- | :--- | :--- |
| 运行时 | Python 3.12 · miniconda `visomaster`（`D:\miniconda3\envs\visomaster\python.exe`） | 数据处理、仿真、建模全部用 Python；torch 2.11 CUDA 已就位 |
| 数据处理 | pandas / numpy，Parquet 或 CSV 落盘 | 每个产物必须有可复算脚本 |
| 仿真采样 | Python 复算乘区公式；必要时 Node 24 调用 `_refs` 模拟器取标签 | 见 §4 合规约束 |
| 建模 | PyTorch BPNN（2 隐层 64→32，ReLU，Adam，MSE）+ 线性回归基线 | 随机种子固定并记录 |
| 产出 | Matplotlib 图表 + Word 课程报告（`report/`） | 正文五部分对齐报告模板 |

**三条写进报告每一处数据说明的硬事实**
1. 数据不是玩家对局日志，而是“解包配置 + 社区模拟器输出”，属自编数据集；须写明生成规则、随机种子与扰动来源。
2. 主标签是模拟器 `teamActualDps`（单轮总伤 ÷ 循环时长），不是 60 秒实测日志。
3. 参考仓版本口径不一（配置 3.4.0 / 前端 3.4.1 / 数据表 3.0–3.3），不得合并声称“3.4 全量”。

## 2. 目录地图与职责边界

| 路径 | 职责 | 边界（禁止） |
| :--- | :--- | :--- |
| `_refs/_refs/` | 三个参考仓的只读副本（注意是双层目录：`ZenlessData`、`ZZZ_DMG_OPT`、`zzz-dmg-calculator`） | 只读，规则见 §4 |
| `docs/` | 调研与核查文档；`ARCHITECTURE.md` 记架构决策，`PROGRESS.md` 记进度与实验日志，`HANDOFF.md` 记交接，`BACKLOG.md` 记**剩余工作与验收标准** | 不放代码、不放数据文件 |
| `specs/` | 契约先行：`01-etl-schema.md`（字段字典与输入白名单）、`02-combat-engine.md`（乘区公式与验收数值）、`03-analysis-experiments.md`（实验矩阵、划分、指标） | 对应规格未写完不得开写实现 |
| `src/` | 全部 Python 实现 | 不写报告文字，不散落一次性脚本 |
| `data/` | ETL 产出的不可变数据快照 | 禁止手改；大文件（>50 MB）不入库 |
| `outputs/` | 数据集、图表、指标 JSON、模型权重、采样日志 | 可整目录重建，不手工维护 |
| `tests/` | 单元测试与数值回归（含与 `_refs` 输出的对齐断言） | 不依赖网络 |
| `scripts/` | 编排脚本：`run_all.ps1` 一键复现（pytest → 采样 → 建模 → 分析 → 报告） | 只做调用编排，不放业务逻辑 |
| `report/` | 《大数据分析》课程设计报告模板与最终稿 | `.doc` 模板保持原样，成稿另存新文件 |

`src/` 目标布局（当前为空，按 `specs/` 逐步落地，依赖单向：`schema ← etl ← sim ← models ← analysis`）：

```
src/schema/    # 唯一数据契约层
src/etl/       # 解析 _refs 静态参数 → 特征表
src/engine/    # 伤害乘区公式的独立重写实现
src/sim/       # 固定队伍/种子的采样脚本
src/models/    # PyTorch 模型、训练与评估
src/analysis/  # 反超点扫描、图表、指标汇总
```

下游可 import 上游，上游禁止 import 下游；逐层单向，不得环状依赖。

## 3. 数据契约规范

- **唯一契约层** `src/schema/`：Pydantic v2 `BaseModel`，`model_config = ConfigDict(frozen=True, extra="forbid")`。
- **禁止裸字典传参**：函数签名不得用 `dict` / `dict[str, Any]` / `**kwargs` 承载领域数据；外部 JSON/YAML 读入后立即 `model_validate()`，越界或多余字段直接报错。
- **禁止裸 DataFrame 流转**：读取入口在 ETL 边界校验后返回模型（或模型列表），业务层不得再接收未校验的 `DataFrame`。
- **单位与量纲**：比例/百分比一律存 0–1 小数（30% 写 `0.30`），字段名不带 `%`；时间为秒并加 `_sec` 后缀；攻击、防御等绝对值为 `float`。
- **命名**：全 `snake_case`；每行必须带 `source_commit`、`sim_version`、`seed`、`schema_version` 以支持复算。
- **主键与对照**：`sample_id = hash(team_config_id, loadout_id, enemy_env_id, disc5_choice, perturbation_id)`（扰动档位进主键，见 01 §7；
  `team_config_id = "{team_id}#{bangboo_id}"`，邦布属于队伍配置、见 02 §9.1）；只换 5 号盘时其余字段逐字节不变。
- **输入白名单**冻结在 `specs/01-etl-schema.md`；新增特征须同时更新白名单、字段字典与测试。
- **标签与泄漏**：`total_dmg`、逐槽位伤害、`sub_parts` 分项、`cycle_sec` 只能作标签或审计列，禁止进入特征矩阵。
- **数据划分**：按“底稿”分组 70/15/15，同一底稿的三种盘与扰动版本必须同组；划分接口必须接收 `group_key`，禁止随机行切分。
- **Schema 破坏性变更**：升 `schema_version`，同步字段字典，并在 `docs/PROGRESS.md` 说明原因。
- **数据源一致性**：属性层只认一个主来源（当前以 `zzz-dmg-calculator` 提交 `ff2c063` 为准，变更须留痕）；不得逐字段混用两库数值（核心被动落点不同会引入系统偏移），公式层允许跨库互证。

## 4. 开源合规红线

**`_refs/` 为只读参考区**
- 禁止修改、格式化、移动、删除或新建其中任何文件；禁止在内部 `git pull/checkout`、安装依赖、跑构建或启动 UI。
- 全局检索默认忽略：`grep`、`glob`、统计、打包、索引一律跳过 `_refs/`；确需查阅时定点读取具体文件。

**zzz-dmg-calculator（GPL-3.0-only，最高风险项）**
- 仅允许提取**数学公式、数值结果与机制结论**；严禁复制源码、逐行翻译、变量名映射式改写、搬运注释，或照抄 `src/types/index.ts` 等数据结构定义。
- `src/` 必须是独立重写实现：可读公式后用自己的模型与命名表达，但不得出现与其同构的函数体、变量名或文件划分。
- 用其输出做校验时，记录 commit、入参与期望值，落成 `tests/` 中的数值断言；报告注明来源与 GPL 声明。
- 若课程仓库公开发布且含其衍生代码，必须整体按 GPL-3.0 处理；当前默认策略是不产生衍生代码。

**其他来源**
- ZZZ_DMG_OPT（MIT）：可直接使用其公式函数，但须保留版权声明与 LICENSE 文本并注明来源；其数据表标注 3.0/3.3，不可当作 3.4 真值。
- ZenlessData：仓库内无 LICENSE，仅用于字段与身份核对，禁止整库搬运 `TextMap` 或大表入库。
- 报告必须声明：本项目为非官方工具，游戏内容与商标归 miHoYo/HoYoverse；数据为模拟生成，非游戏实测。

**本仓库的许可**：整体以 MIT 发布（`LICENSE`），第三方来源与引用边界写在 `NOTICE.md`，报告附录同步声明。
这条只对「不含 GPL 衍生代码」的现状成立——一旦引入 `zzz-dmg-calculator` 的任何代码，必须整体改为 GPL-3.0，不得继续用 MIT。

## 5. 工作流与完成定义

- **先规格后代码**：改 `src/` 前先补 `specs/` 对应文档；规格与实现冲突时改规格并留痕。
- **离线**：不联网查资料；不擅自安装依赖，新增依赖先说明理由与用途。
- **可复算**：固定种子、固定提交号，一条命令重跑须得到同一数值。
- **完成定义**：`python -m pytest tests -q` 通过 + `docs/PROGRESS.md` 已更新 + 关键数值与 `_refs` 对齐（误差为 0，或明确记录允许偏差）。
- **报告图文下限（固化要求）**：报告正文必须 **≥ 18 张图、≥ 12 张表**，且第 3、4 部分各自至少 3 张图；
  每张图/表都要有编号 + 一句说明 + 数据来源（图题在下、表题在下，编号按出现顺序连续，不得重号）。
  新增图必须来自 `src/analysis/` 的可复算函数（`python -m src.analysis` 能重建），不得手工截图或外部图片。
- **报告原创**：不得复制 `_refs` 原文段落，机制描述与图表说明须自写。