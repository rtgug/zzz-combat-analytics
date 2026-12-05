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

- [ ] **A1　把当前工作提交到 git**
  - 现状：38 项改动/新增未提交，最后一次提交还停在骨架阶段（`2e9e272`）。
  - 做法：分 5–6 个提交，顺序建议 `specs → data/params+scenarios → src/schema+etl+engine → src/sim+models+analysis → tests → report`；`data/processed/`、`outputs/models/` 已在 `.gitignore`，不要 `git add -f`。
  - 验收：`git status --short` 只剩被忽略项；`git log --oneline` 能看到本次分提交。

- [ ] **A2　报告目录与封面信息**
  - 现状：报告有正文与附录，但**没有目录**；封面学院/专业/班级/学号/姓名/指导教师为空。
  - 做法：在 `src/analysis/report.py` 里插入 TOC 域（`w:fldSimple`，`instr` 取 `TOC` + 级别 1-2 + 超链接）；封面字段由用户填。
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

## D · 文档与报告打磨

- [ ] **D1　图表交叉引用（可选）**
  - 现状：图号是手工写在 caption 里的（「图 4-3（F8）」），增删图要手改。
  - 做法：改用题注域（`SEQ 图`）+ `REF` 域。
  - 验收：插入/删除一张图后，正文引用与编号自动更新（Word 里 F9）。

- [ ] **D2　报告「局限」按 E13 的 `exercised` 再写细**
  - 现状：报告 5.2 已列四条缺陷；E13 的 `exercised=False` 两个参数（积蓄加成指数、紊乱 CD）还没在正文里点名。
  - 验收：5.2 里出现「本数据集对这两个参数无杠杆，因此稳健性结论不覆盖它们」的表述。

## 已决事项（不要重新讨论）

- E12 环境聚类：选做，不并入验收。
- 艾莲 + 莱卡恩 + 苍角：oracle 锚定队，**不进入训练集**，只用于 02 §13 的排序校验。
- 属性覆盖只有 冰 / 以太 / 物理 / 火 + 流明，不含电与风；报告不得写「全属性覆盖」。
- 队伍增益基线与排轴倍率是**校准值 / 预算值**，报告已声明，不再试图掩盖。

## 重跑顺序（任何影响数字的改动都按这个顺序）

```powershell
& "D:\miniconda3\envs\visomaster\python.exe" -m pytest tests -q        # 先保绿
& "D:\miniconda3\envs\visomaster\python.exe" -m src.sim                # 数据（3 780 行）
& "D:\miniconda3\envs\visomaster\python.exe" -m src.models.train       # 划分 + M0/M1 + 产物
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis           # 实验与图表（约 7 分钟）
& "D:\miniconda3\envs\visomaster\python.exe" -m src.analysis.report    # 报告（20 页）
```

> 只改文档/图表的，可跳过前两步；只改报告排版的，只需最后一条。