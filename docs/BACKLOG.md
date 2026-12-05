# 待办与验收标准（BACKLOG）

> 这份文件是**剩余工作的唯一清单**：接手的人照它排优先级，不再靠对话记忆。
> 每完成一项：把 `- [ ]` 改成 `- [x]`，并在 [PROGRESS.md](PROGRESS.md) 追加一条记录（日期 / 做了什么 / 验收结果）。
> 勾掉前必须满足该项的**验收标准**；涉及数字变化的改动，按「重跑顺序」一节整体重算。

## 状态图例

| 标记 | 含义 |
| :--- | :--- |
| `- [ ]` | 未开始 |
| `- [~]` | 进行中（写明做到哪一步） |
| `- [x]` | 已完成（附 PROGRESS 日期） |
| `- [-]` | 已决定不做（附理由） |

## A · 交付阻塞（不做会影响提交）

- [x] **A1　把当前工作提交到 git**（完成于 2026-12-05，见 PROGRESS）
  - 现状：主体已分 9 个提交入库（`56de331`…`996558f`）；**仍有约 25 个路径待提交**（F16–F20 图表、`figures_extra.py`、报告、AGENTS/docs 更新）。
  - 做法：分 5–6 个提交，顺序建议 `specs → data/params+scenarios → src/schema+etl+engine → src/sim+models+analysis → tests → report`；`data/processed/`、`outputs/models/` 已在 `.gitignore`，不要 `git add -f`。
  - 验收：`git status --short` 只剩被忽略项；`git log --oneline` 能看到本次分提交。
  - **结果**：分四段提交（specs / data / src+tests / outputs+report+docs）已入 origin/main；
    随后按用户要求**重写历史**抹掉 `report/` 并修正 `996558f` 的错误提交信息，最终树为 `1a7ff94`，`git status` 干净。
  - **注意**：历史已被改写——其他人必须 **重新 clone**，旧的本地副本不要直接 `git pull`。

- [ ] **A2　报告目录与封面信息（仅本机，不入库）**
  - 现状：报告有正文与附录，但**没有目录**；封面学院/专业/班级/学号/姓名/指导教师为空。
  - 做法：在 `src/analysis/report.py` 里插入 TOC 域（`w:fldSimple`，`instr` 取 `TOC` + 级别 1-2 + 超链接）；封面字段由用户填。
  - **注意（2026-12-05）**：课程报告**不入库**，本项只影响本机那份 docx，不需要提交。
  - 验收：Word 打开 → `Ctrl+A` → `F9` 后目录生成且页码正确；封面字段已填。
  - 备注：纯排版工作，不影响任何数字。

- [x] **A3　一键复现脚本**（完成于 2026-12-05，见 PROGRESS）
  - 现状：复现要手打 5 条命令（pytest / src.sim / src.models.train / src.analysis / src.analysis.report）。
  - 做法：新增 `scripts/run_all.ps1`，顺序执行并在任一步失败时停止；脚本里固定解释器 `D:\miniconda3\envs\visomaster\python.exe`。
  - 验收：删掉 `data/processed/`、`outputs/metrics/`、`outputs/figures/` 后运行脚本，能从零重建且 `pytest` 全绿。
  - 备注：`scripts/` 目录目前不存在，需随脚本一并创建；AGENTS §2 的目录地图要同步补一行。
  - **结果**：`scripts/run_all.ps1` 五步（采样 → 建模 → 测试 → 分析 → 报告），任一步非零退出即停并打印每步耗时，支持 `-SkipAnalysis` / `-SkipReport`。AGENTS §2 已补 `scripts/` 行。
  - **验收**：删掉 `data/processed/`、`outputs/metrics/`、`outputs/figures/` 后跑脚本 → 248 s 从零重建 59 个产物、`pytest` 172 条全绿、报告 21 页。
  - **踩到的坑**：测试依赖产物（14 条读 `samples.csv`、1 条读 `metrics.json`），所以顺序必须是**数据与模型在前、测试在后**；`test_e7e8.py` 的 `metrics.json` 依赖已改成 `skipif`，单独跑 pytest 不再报错。

## B · 规范欠账（specs 已写、实现未做）

- [x] **B1　`is_outlier` 标记列（03 §3.1）**（完成于 2026-12-05，见 PROGRESS）
  - 现状：03 §3.1 的清洗表要求「IQR/3σ 标记 `is_outlier` 列，保留样本」，当前未实现，报告表 3-2 里如实写了「本轮未加」。
  - 做法：`src/sim/dataset.py` 的 `DATASET_COLUMNS` 加一列；按队伍内 `cycle_dps` 的 3σ 判定（先 `log1p` 再判定更稳）；同步 `tests/test_dataset.py` 的列契约断言。
  - 验收：`samples.csv` 出现 `is_outlier` 列且取值 ∈ {0,1}；被标记比例 < 5%；报告表 3-2 改成「已标记，保留样本」。
  - **结果**：列已建（53 列），队伍内 log1p(DPS) 的 3σ 判定在本数据集上命中 **0/3 780**——标签的变异全部来自设计好的环境网格，没有统计离群；检测器本身的正确性由单测「植入极端值必被标记」保证。报告表 3-2 已改为「已建 is_outlier 列；本轮 3σ 命中 0/3 780」。
  - 影响：需重跑采样 → 训练 → 分析 → 报告（见「重跑顺序」）。

- [x] **B2　SHAP 或「分组置换」替代（03 §11 的 F7、E5）**（完成于 2026-12-05，见 PROGRESS）
  - 现状：E5 只做了逐列置换重要性（F6），没有 F7。
  - 两个选项：
    - 装 `shap` 出 beeswarm（会引入 numba 等依赖，首次运行较慢）；
    - **推荐**：把特征按四组（面板 / 队伍 / 轴 / 环境）做**分组置换**，等价于 group-SHAP 的粗略近似，免新依赖。
  - 验收：出图 `F7_*`（或 `F6_*_group`）+ `outputs/metrics/e5_*.json`；报告 4.3 节补一段口径说明（写了用哪种、为什么）。
  - **结果**：选「分组置换」（免 shap/numba 依赖）。实现 `grouped_permutation_importance`，按 03 §3.2 的四组整组打乱、固定种子 5 次重复；产出 `F7_group_permutation` 与 `outputs/metrics/e5_group_importance.json`；报告 4.3 节新增表 4-3 与一段口径说明（面板 > 环境 > 队伍 > 轴）。

- [-] **B3　E12 环境聚类（03 §8 选做）**
  - 已决：不排期、不并入验收（见 [HANDOFF](HANDOFF.md) 的关键决策）。若做：三盘 DPS 向量 → KMeans(3–5) → F14 的 PCA 散点。

- [x] **B4　邦布重构（归属 + 五个通道）**（完成于 2026-12-05，见 PROGRESS）　详见 [bangboo-refactor.md](bangboo-refactor.md)
  - 现状：邦布被当成**环境轴**（`none` / `b_robin` 对五队一视同仁），且 02 §9 要求的 8 个字段只落实了 3 个——
    `team_dmg`、`team_sheer` 连字段都没有，`chain_mv`、`elem_buildup`、`er_flat` 配了但没人读（`panel.py:180`、`timeline.py:178`）。
  - 做法：邦布移到 `teams.yaml`（每队专属 + 不带两档），环境轴去掉邦布（84 → 42 环境）；补齐五个通道；新建 `data/params/bangboos.yaml`。
  - **规模不变**：10 个队伍配置 × 42 环境 = 420 底稿，× 3 盘 × 3 扰动 = 3 780 行。
  - 验收：新增 3 条黄金测试（无邦布 `bangboo_dmg==0`、有邦布与手算一致、`team_dmg` 只进 DMG 括号）；行数/列数不变；
    反超点**先看新值**，跑偏再按文档第 7 节的 ①②③ 优先级处理；报告第 6 节清单逐条复核。
  - 影响：**全部数字会变**（DPS 上升约 10–18%，反超点可能移动），报告 4.3/4.4/5.2 与 README 都要同步。
  - **结果**：环境 84 → **42**、队伍配置 5 → **10**、底稿 420 与行数 3 780 **不变**、列数 **53 不变**；
    `team_config_id` 进主键；八通道全部落地（新增 `team_dmg`、`team_sheer`、连携、积蓄、回能）。
    新增 `tests/test_sim_bangboo.py`（12 条，含三条黄金测试）+ 场景/数据集测试更新，**188 passed**。
    **反超点先看新值**：蕾米埃尔队 1 196 → **1 156**（它的邦布给全队 +30 精通与 +3% 增伤），其余三队仍 1 196，全部落在 1 000–1 300，
    按文档第 7 节第 3 条**直接采用**，未动校准基线。
    逐队邦布增益 −0.5% ~ +12.5%（不是施工单估的 10–18% 统一值）：**施工单 §1.4 的估计是上限**。
    M1 top-1 0.947 → 0.872（邦布的连携/积蓄/回能不进面板特征，属不可观测方差，不是模型退化）；M2 多头反超 M1（H2 由「未支持」翻为「支持」）。
  - 遗留：`b_knightboo` 的 `er_flat` 记 `provisional`（「能量点」口径是本文的解释，上游只写「折算等效回能」）；E13 未扫邦布通道。

- [x] **B5　配队扩容：8 支队伍 + 用户指定的邦布**（完成于 2026-12-05，见 PROGRESS）
  - 内容：`agents.csv` 14 → 21 行；`loadouts.yaml` +7；排轴 +3（同职业模板迁移）；`teams.yaml` 5 → 8 队（16 个配置档）；
    `bangboos.yaml` 5 → 8 只（+巴特勒/咔嚓仔/梦游布）；抗性剖面补电/风；设计矩阵 41 → 48 维。
  - 验收：`pytest` **210 passed**；`rows=6048 groups=672 configs=16`；报告 27 页 / 19 图 / 15 表。
  - **遗留（阻塞项）**：蕾米埃尔的「艾瑞儿」在 3.4 参考数据里查无此邦布（21 只无此名、ZenlessData 本地化表也没有），
    现暂用 `b_prism`。要换需补该邦布的八个通道数值（或改选 `b_amillion`/`b_cui`）。
  - **遗留（规范缺口）**：风属性涡流（02 §7.2）仍未实现，洛克茜按普通紊乱结算（报告 5.2 已点名）。

## C · 可选增强（收益是「绝对数字可信」，工作量大）
- [ ] **C1　队友增益系统（替换 `TeamBuff` 校准基线）**
  - 现状：队伍增益用 `dmg_bonus=0.78` / `atk_pct=0.44` 的校准值代替（见 `data/scenarios/README.md` §2）。
  - 做法：逐角色建模队友增益（千夏 +1050 攻、诺姆 +8% 锐利、卢西娅 +CD 等），落到 `data/params/` 与 `src/sim/timeline.py`，再把校准基线归零。
  - 验收：反超点仍落在 1 000–1 300（无需校准）；报告第 5 部分删掉「校准值」这条局限。
  - 备注：**会重算全部数字**，建议在报告定稿前评估是否值得。

- [ ] **C2　套装 / 音擎进面板**
  - 现状：`set_id` 只是占位（`unmodeled_4pc` / `unmodeled_2pc`），套装效果未建模。
  - 验收：`DiscSetProfile` 有数值字段，`build_panel` 能读到 4 件/2 件效果；新增一条黄金测试。

- [ ] **C3　DoT 逐跳结算**
  - 现状：持续型异常在触发瞬间一次结算总倍率（`PROGRESS` 与报告都写了这条简化）。
  - 验收：`RunResult` 能给出逐跳时刻；总伤与原实现一致（差 < 1e-9）；失衡窗口内的跳伤归属正确。

- [-] **C4　扩样到 1.3k 底稿**
  - 已满足：03 §7 的「约 1.3k 底稿 / 3.8k 行」按「队 × 盘 × 环境」计数，当前 420 底稿 × 3 盘 = 1 260，乘 3 档扰动 = 3 780 行，已达标。
- [ ] **C5　数据扩容（可选，配合 B4 之后做）**
  - 做法：`data/scenarios/environments.yaml` 敌防 7 档 → 13 档（600–3000 步长 200），行数 3 780 → 7 020。
  - 验收：反超点与 top-1 结论不变；报告规模数字同步。

- [x] **C6　CLI 选盘工具**（完成于 2026-12-05，见 PROGRESS）
  - 做法：`python -m src.analysis.recommend --team t_miyabi --def 1200 [--perturbation p1]`，
    复用 `outputs/models/m1_bpnn.pt` + `predict_samples`，打印三张盘的预测 DPS 与推荐结论。
  - 验收：`--help` 可读；对八队各跑一次结果非空；报告 4.3 节可加一段「落地演示」。
  - **结果**：`src/analysis/recommend.py`（`summarise_options` 是纯函数，便于单测）+ `tests/test_recommend.py`（9 条）。
    支持 `--team/--def/--res/--weather/--perturbation/--artifact/--list-teams`；输出三盘预测、与最优差、仿真真值（参考列）与 1% 等价判定。
    报告 4.3 已加「落地演示」一段（数字从工具实时取，不是手抄）。

- [ ] **C7　数据集上 HuggingFace（可选）**
  - 做法：建 `hf_dataset/`（dataset card + samples.csv + run_meta.json + 字段说明），许可用 **CC-BY-4.0**（不是 MIT），
    命令见 PROGRESS 2026-12-05 的问答记录；**不要**上传 `_refs/` 或解包原始表。

- [-] **C8　CI（GitHub Actions）**——已并入 **P3**（依赖 P2 的依赖清单）。


## D · 文档与报告打磨
- [ ] **D1　图表交叉引用（可选）**
  - 现状：图号是手工写在 caption 里的（「图 4-3（F8）」），增删图要手改。
  - 做法：改用题注域（`SEQ 图`）+ `REF` 域。
  - 验收：插入/删除一张图后，正文引用与编号自动更新（Word 里 F9）。

- [x] **D2　报告「局限」按 E13 的 `exercised` 再写细**（完成于 2026-12-05，见 PROGRESS）
  - 现状：报告 5.2 已列四条缺陷；E13 的 `exercised=False` 两个参数（积蓄加成指数、紊乱 CD）还没在正文里点名。
  - 验收：5.2 里出现「本数据集对这两个参数无杠杆，因此稳健性结论不覆盖它们」的表述。
  - **结果**：5.2 新增「其八」，点名这两个参数无杠杆、稳健性结论不覆盖它们。
- [x] **D3　报告图文扩容（2026-12-05 完成）**
  - 要求：正文 ≥ 18 图 / ≥ 12 表，第 3、4 部分各 ≥ 3 图，图号连续不重号——已固化进 [AGENTS](../AGENTS.md) §5「报告图文下限」。
  - 做法：新增 `src/analysis/figures_extra.py`（F16 流水线 / F17 环境热力 / F18 三盘胜出 / F19 划分检查 / F20 误差形态），并入 `python -m src.analysis`；报告补 E10 小节与 F13。
  - 结果：报告 **24 页 / 19 图 / 14 表**，图 3-1…3-5、图 4-1…4-14、表 3-1…3-3、表 4-1…4-10 连续。
  - 备注：`F16–F20` 已写进 `specs/03-analysis-experiments.md` §11 的图表清单。



## E · 对外发布（论文，入库）

- [ ] **P1　中英双语论文**（详见 [`paper/README.md`](../paper/README.md)）
  - 现状：课程报告不入库（2026-12-05 决定），对外发布另写论文。
  - 做法：以现有 E1–E13 / F1–F20 与 `outputs/metrics/*.json` 为唯一数据源重写研究叙事；篇幅、体例、是否补实验见 paper/README.md 的待定项。
  - 验收：中英逐节对齐（同一套图表与实验编号）；每个数字可指回 `outputs/metrics/`；含 GPL/MIT 与商标声明；图表全部来自 `src/analysis/`。

- [x] **P2　依赖清单（给外部复现与 CI 用）**（完成于 2026-12-05，见 PROGRESS）
  - 现状：依赖只散落在 AGENTS §1、HANDOFF 的散文里（pytest 9.2.0 / pydantic 2.14.4 / pandas 3.1.2 / torch 2.11.0+cu130 / matplotlib / python-docx / lxml / PyYAML），
    别人 clone 后无法一键装环境；**交给其他 AI 或公开仓库时这是第一道坎**。
  - 做法：新增 `requirements.txt`（按实际版本锁，别 `pip freeze` 整表），README 快速开始补一行安装命令；torch 的 CUDA 版本要注明（CPU-only 时可换官方 index）。
  - 验收：干净环境按 README 装完 → `pytest tests -q` 全绿 → `python -m src.analysis.report` 能出 docx。
  - **结果**：新增 `requirements.txt`，9 个**直接依赖**按本机实际版本锁定，不锁传递依赖：
    numpy 2.4.4 / pandas 3.1.2 / pydantic 2.14.4 / PyYAML 6.0.3 / torch 2.11.0 / matplotlib 3.11.2 / python-docx 1.2.0 / lxml 6.2.1 / pytest 9.2.0。
    torch 行注明两条路径：本机 CUDA 12.13（2.11.0+cu130）与纯 CPU（2.11.0+cpu，官方 index）；README 快速开始补安装命令与「纯 CPU」两行。
  - **验收**：见 PROGRESS「P2 依赖清单 + P3 CI」——直接依赖按实际版本锁定、本机 `pytest tests -q` 219 passed；
    干净环境的从零安装由 CI（ubuntu-latest + Python 3.12 + CPU torch）承担。

- [x] **P3　CI：推送即跑测试（原 C8）**（完成于 2026-12-05，见 PROGRESS）
  - 前置：**先做 P2**（没有依赖清单，CI 装不起环境）。
  - 做法：`.github/workflows/tests.yml`：ubuntu-latest + Python 3.12 + CPU 版 torch；步骤 = 装依赖 → `python -m src.sim`（测试要读 `samples.csv`）→ `pytest tests -q`。
  - 验收：推送/PR 触发后为绿；README 加 badge（可选）。**不要**在 CI 里跑 `src.analysis`（十几分钟），只跑到测试。
  - **结果**：`.github/workflows/tests.yml`（push main / pull_request / workflow_dispatch，`contents: read`，30 分钟超时，pip 缓存）。
    依赖步骤先装 `torch==2.11.0+cpu`（官方 CPU index）再装 `requirements.txt`，`pip check` 兜底；随后 `python -m src.sim` → `python -m pytest tests -q`；README 顶部加 badge。
  - **验收**：推送后 Actions **success**（[run 47533206269](https://github.com/rtgug/zzz-combat-analytics/actions/runs/47533206269)，
    `pytest (Python 3.12)` 六步全绿）；本机按 CI 口径复演为 **213 passed / 6 skipped**（6 条是模型产物缺失时的 `skipif`）。

## 已决事项（不要重新讨论）

- **课程报告不入库**（2026-12-05 用户决定）：`report/` 只在本机留存，`.gitignore` 已排除；对外发布走 `paper/`（中英双语论文，入库）。不要再提交 report/ 下的任何文件。
- E12 环境聚类：选做，不并入验收。
- 艾莲 + 莱卡恩 + 苍角：oracle 锚定队，**不进入训练集**，只用于 02 §13 的排序校验。
- 属性覆盖只有 冰 / 以太 / 物理 / 火 + 流明，不含电与风；报告不得写「全属性覆盖」。
- 队伍增益基线与排轴倍率是**校准值 / 预算值**，报告已声明，不再试图掩盖。

## 重跑顺序（任何影响数字的改动都按这个顺序）

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q        # 先保绿
& "D:\miniconda3\envs\visomaster\python.exe" -m src.sim                # 数据（6 048 行）
& "D:\miniconda3\envs\visomaster\python.exe" -m src.models.train       # 划分 + M0/M1 + 产物
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis           # 实验与图表（约 7 分钟）
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.report    # 报告（27 页）
```

> 只改文档/图表的，可跳过前两步；只改报告排版的，只需最后一条。