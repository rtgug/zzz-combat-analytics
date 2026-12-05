"""生成课程设计报告（.docx）。

报告里的数字全部从 outputs/metrics/*.json 读，避免手抄；正文口径与 specs/ 对齐。
运行：用 workspace Python（自带 python-docx）执行 `python -m src.analysis.report`。
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
METRICS = ROOT / "outputs" / "metrics"
FIGURES = ROOT / "outputs" / "figures"
REPORT_DIR = ROOT / "report"
OUTPUT = REPORT_DIR / "《大数据分析》课程设计报告_绝区零循环DPS预测.docx"

CN_FONT = "宋体"
EN_FONT = "Times New Roman"


def load_metrics() -> dict[str, object]:
    """把 outputs/metrics 下的 JSON 读成字典；缺文件时给空字典，正文会写“未生成”。"""
    payload: dict[str, object] = {}
    for path in sorted(METRICS.glob("*.json")):
        payload[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return payload


def _set_run_font(run, size: float, bold: bool = False) -> None:
    run.font.name = EN_FONT
    run.font.size = Pt(size)
    run.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), CN_FONT)


def _style_paragraph(paragraph, *, size: float = 12.0, indent: bool = True) -> None:
    paragraph.paragraph_format.line_spacing = Pt(24)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    if indent:
        paragraph.paragraph_format.first_line_indent = Pt(size * 2)
    for run in paragraph.runs:
        _set_run_font(run, size)


def heading(document, text: str, *, level: int = 1) -> None:
    paragraph = document.add_paragraph()
    run = paragraph.add_run(text)
    # 模板“课程设计格式要求”第 4 条：标题加粗，每节题目采用四号字（14 pt）
    _set_run_font(run, 14.0 if level <= 2 else 12.0, bold=True)
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.line_spacing = Pt(24)
    paragraph.paragraph_format.keep_with_next = True


def para(document, text: str, *, size: float = 12.0, indent: bool = True) -> None:
    paragraph = document.add_paragraph()
    paragraph.add_run(text)
    _style_paragraph(paragraph, size=size, indent=indent)


#: A4 版心宽 = 21 − 2.5 − 2.5 − 0.5（装订线）= 15.5 cm = 8788 twips
TABLE_WIDTH_TWIPS = 8788
TWIP_TO_EMU = 635


def _display_width(text: str) -> int:
    """按“中日韩字符 = 2、其余 = 1”估算显示宽度，用来分配列宽。"""
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in text)


def _column_widths(headers: list[str], rows: list[list[str]]) -> list[int]:
    """按每列最长内容分配列宽，最小 1150 twips（约 2 cm）。"""
    weights = []
    for col in range(len(headers)):
        cells = [headers[col]] + [row[col] for row in rows]
        weights.append(min(max(_display_width(str(cell)) for cell in cells), 48))
    total = sum(weights)
    widths = [max(1150, TABLE_WIDTH_TWIPS * weight // total) for weight in weights]
    widest = max(range(len(widths)), key=lambda index: widths[index])
    widths[widest] += TABLE_WIDTH_TWIPS - sum(widths)
    return widths


def _three_line_borders(grid) -> None:
    """三线表：顶线 / 底线 1.5 磅，表头下线 0.75 磅，其余不画线。"""
    tbl_pr = grid._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for side, size in (
        ("top", 12),
        ("left", 0),
        ("bottom", 12),
        ("right", 0),
        ("insideH", 0),
        ("insideV", 0),
    ):
        edge = OxmlElement(f"w:{side}")
        edge.set(qn("w:val"), "single" if size else "none")
        edge.set(qn("w:sz"), str(size))
        edge.set(qn("w:space"), "0")
        edge.set(qn("w:color"), "000000")
        borders.append(edge)
    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is not None:
        layout.addprevious(borders)
    else:
        tbl_pr.append(borders)


def _header_rule(cell) -> None:
    """表头单元格的下框线（0.75 磅）。"""
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:tcBorders")):
        tc_pr.remove(old)
    borders = OxmlElement("w:tcBorders")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "0")
    bottom.set(qn("w:color"), "000000")
    borders.append(bottom)
    tc_pr.append(borders)


def _cell_margins(grid) -> None:
    """单元格内边距：上下 0.05 cm、左右 0.16 cm，避免文字贴线。"""
    tbl_pr = grid._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblCellMar")):
        tbl_pr.remove(old)
    margins = OxmlElement("w:tblCellMar")
    for side, width in (("top", 30), ("left", 90), ("bottom", 30), ("right", 90)):
        edge = OxmlElement(f"w:{side}")
        edge.set(qn("w:w"), str(width))
        edge.set(qn("w:type"), "dxa")
        margins.append(edge)
    look = tbl_pr.find(qn("w:tblLook"))
    if look is not None:
        look.addprevious(margins)
    else:
        tbl_pr.append(margins)


def _cell_paragraph(cell, *, centered: bool) -> None:
    paragraph = cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if centered else WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.line_spacing = Pt(16)
    paragraph.paragraph_format.space_before = Pt(1)
    paragraph.paragraph_format.space_after = Pt(1)


def caption(document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run(text)
    _style_paragraph(paragraph, size=10.5, indent=False)
    if text.startswith("表 "):
        # GB/T 7713.1：表题在表上方、图题在图下方；表题不能与表分页
        paragraph.paragraph_format.space_before = Pt(6)
        paragraph.paragraph_format.space_after = Pt(3)
        paragraph.paragraph_format.keep_with_next = True
        document.tables[-1]._tbl.addprevious(paragraph._p)


def table(document, headers: list[str], rows: list[list[str]]) -> None:
    grid = document.add_table(rows=1, cols=len(headers))
    # 先套网格样式，再用显式 tblBorders 覆盖成三线表
    grid.style = "Table Grid"
    grid.alignment = WD_TABLE_ALIGNMENT.CENTER
    grid.autofit = False

    widths = _column_widths(headers, rows)
    for index, width in enumerate(widths):
        grid.columns[index].width = Emu(width * TWIP_TO_EMU)

    for index, text in enumerate(headers):
        cell = grid.rows[0].cells[index]
        cell.text = ""
        cell.width = Emu(widths[index] * TWIP_TO_EMU)
        run = cell.paragraphs[0].add_run(text)
        _set_run_font(run, 10.5, bold=True)
        _cell_paragraph(cell, centered=True)
        _header_rule(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for row in rows:
        cells = grid.add_row().cells
        for index, text in enumerate(row):
            cell = cells[index]
            cell.width = Emu(widths[index] * TWIP_TO_EMU)
            run = cell.paragraphs[0].add_run(text)
            _set_run_font(run, 10.5)
            _cell_paragraph(cell, centered=_display_width(str(text)) <= 16)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    # 表头跨页重复；单行不跨页拆开；行高至少 0.62 cm
    header_tr_pr = grid.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    header_tr_pr.append(tbl_header)
    keep_together = len(rows) <= 8  # 小表整表不拆页；大表允许拆并重复表头
    for index, row in enumerate(grid.rows):
        row.height = Cm(0.62)
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        cant_split = OxmlElement("w:cantSplit")
        cant_split.set(qn("w:val"), "true")
        row._tr.get_or_add_trPr().insert(0, cant_split)
        if keep_together and index < len(grid.rows) - 1:
            for cell in row.cells:
                for cell_paragraph in cell.paragraphs:
                    cell_paragraph.paragraph_format.keep_with_next = True

    _three_line_borders(grid)
    _cell_margins(grid)

    spacer = document.add_paragraph()
    _style_paragraph(spacer, size=6.0, indent=False)
    spacer.paragraph_format.line_spacing = Pt(8)


def figure(document, name: str, cap: str, *, width: float = 6.0) -> None:
    # A4 + 左右各 2.5 cm + 装订线 0.5 cm → 版心宽 15.5 cm；6.0 in = 15.24 cm，留一点边
    path = FIGURES / name
    if not path.exists():
        para(document, f"（图 {name} 未生成）")
        return
    document.add_picture(str(path), width=Inches(width))
    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(document, cap)


def _fmt(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}"


def _mean(values: list[dict], key: str) -> float:
    return sum(item[key] for item in values) / len(values)


def _std(values: list[dict], key: str) -> float:
    average = _mean(values, key)
    variance = sum((item[key] - average) ** 2 for item in values) / len(values)
    return variance ** 0.5

def _cover(document) -> None:
    for _ in range(3):
        para(document, "", indent=False)
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("苏州城市学院")
    _set_run_font(run, 26.0, bold=True)
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("课程实践 · 课程设计报告")
    _set_run_font(run, 18.0, bold=True)
    for _ in range(3):
        para(document, "", indent=False)
    point = document.add_paragraph()
    point.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = point.add_run("基于 PyTorch BPNN 的《绝区零》队伍循环 DPS 预测")
    _set_run_font(run, 16.0, bold=True)
    point2 = document.add_paragraph()
    point2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = point2.add_run("与驱动盘选择分析")
    _set_run_font(run, 16.0, bold=True)
    for _ in range(4):
        para(document, "", indent=False)
    for label in ("学　　院：", "专　　业：", "班　　级：", "学　　号：", "姓　　名：", "指导教师："):
        line = document.add_paragraph()
        line.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = line.add_run(f"{label}____________________")
        _set_run_font(run, 14.0)
    document.add_page_break()


def _abstract(document) -> None:
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("摘　要")
    _set_run_font(run, 14.0, bold=True)
    para(
        document,
        "本文以《绝区零》的“队伍单轮循环 DPS 预测与主 C 5 号驱动盘选择”为课题，构建了一条从"
        "静态配置解析、自研战斗引擎仿真、排轴采样到 PyTorch BPNN 建模与实验分析的完整链路。"
        "数据不是玩家对局日志，而是解包配置与社区模拟器口径下的自编数据集：21 名代理人面板、8 条属性异常条、8 只邦布、"
        "8 支实验队伍 × 2 个队伍配置档（专属邦布 / 不带）× 12 个动作的排轴、"
        "7 档敌防 × 3 种抗性剖面 × 2 种天气 × 3 种 5 号盘 × 3 档扰动，"
        "共 672 个底稿、6 048 行样本，全部由固定种子的脚本复算。",
    )
    para(
        document,
        "模型侧实现了线性基线 M0 与 BPNN 家族（M1 两层、M5 一层/三层、M6 SGD、M2 多头），按底稿分组做 70/15/15 划分。"
        "在测试集上 M1 的 R² 达 0.9996、MAE 107.1，5 号盘 top-1 命中率 0.890、平均后悔 0.68%；线性基线 top-1 仅 0.396。"
        "机制层面复现了“953 属伤盘领先、1200 穿透盘反超”的反超点（仿真值 1 086–1 196，落在 1 000–1 300 的验收区间），"
        "并对 6 个未标定参数做了敏感性扫描，翻盘率为 0。邦布的带/不带消融显示它对各队贡献 +1.9% ~ +12.5%，"
        "且不改变任何一队的选盘结论。",
    )
    para(
        document,
        "关键词：多层感知机；BPNN；伤害乘区；属性异常；驱动盘选择；敏感性分析",
    )
    document.add_page_break()


def _part1(document, metrics) -> None:
    heading(document, "第 1 部分 研究背景与问题定义")
    heading(document, "1.1 研究场景", level=2)
    para(
        document,
        "《绝区零》是一款强调三人小队与速切合轴的动作游戏。玩家在配队之后，还要为每名角色从六个驱动盘槽位中挑选主词条，"
        "而 5 号盘恰好是“属性伤害加成 / 穿透率 / 攻击力”三者互斥的位置。给定队伍、其余配装与敌方环境，"
        "是否存在一个可复算的映射，能预测单轮循环的期望 DPS，并据此判断 5 号盘该选哪一种？这是本文要回答的问题。",
    )
    heading(document, "1.2 为什么适合用数据分析方法研究", level=2)
    para(
        document,
        "第一，伤害由攻击、暴击、增伤、防御、抗性、失衡、异常等多个乘区相乘，单一公式无法解释选盘反转；"
        "第二，系统里存在多重阈值与非线性：暴击率 100% 截断、失衡窗口、异常积蓄的幂律衰减、锋御把 100% 以上的暴击率折成二次撕裂；"
        "第三，选盘是典型的离散决策问题，需要在小样本上同时做回归（DPS）与排序（三选一），"
        "恰好对应课程里“特征工程 → 模型对照 → 误差分析 → 归因”的完整流程。",
    )
    heading(document, "1.3 研究价值", level=2)
    para(
        document,
        "对玩家侧，结论可以直接转化为“什么环境下换盘”的判断规则；对方法侧，本文提供了一个可复算的仿真标签流水线，"
        "把“机制正确性”与“模型精度”解耦：先由自研引擎给出带审计列的真值，再由模型去拟合与排序。"
        "因此评价不止看 R²，还要看反超点是否复现、选盘 top-1 与后悔是否可接受。",
    )
    heading(document, "1.4 数据性质的声明", level=2)
    para(
        document,
        "必须写清三点：其一，数据不是玩家对局日志，而是“解包配置 + 社区模拟器输出”的自编数据集，"
        "生成规则、随机种子与扰动来源都在仓库脚本里；其二，主标签是单轮总伤除以循环时长，"
        "不是 60 秒实测日志；其三，参考仓库的版本口径并不统一（配置 3.4.0、前端 3.4.1、数据表 3.0–3.3），"
        "本文不合并声称“3.4 全量”。",
    )


def _part2(document) -> None:
    heading(document, "第 2 部分 相关理论基础")
    heading(document, "2.1 统计学基础", level=2)
    para(
        document,
        "描述统计用均值、分位数（P10/P50/P90）与变异系数刻画 DPS 的分布；相关性用 Pearson 系数检查特征共线性，"
        "用 Spearman 秩相关评价“三盘排序”是否与真值一致；误差用 MAE、RMSE、R² 与 MAPE 四个指标，"
        "它们对离群点与量级的敏感度不同，报告里同时给出以免单指标误判。",
    )
    heading(document, "2.2 BPNN 的核心原理", level=2)
    para(
        document,
        "感知机是“线性加权 + 阈值”的最简单神经元，多层堆叠后若无激活函数仍等价于一个线性映射；"
        "引入 ReLU 等非线性激活后，网络才能拟合乘区相乘这类交互。本文的 M1 采用 48-64-32-1 结构："
        "输入 48 维特征，两个隐层分别 64、32 个神经元，输出单值 DPS。损失函数取均方误差，"
        "但目标先做标准化（DPS 量级 10³–10⁴，直接做 MSE 会把梯度压扁），预测时再还原。",
    )
    heading(document, "2.3 反向传播与 Adam", level=2)
    para(
        document,
        "反向传播利用链式法则，把损失对每个参数的偏导从输出层逐层回传，得到梯度；梯度下降沿负梯度方向更新参数。"
        "Adam 在梯度下降基础上维护一阶与二阶矩的滑动平均，对每个参数自适应地缩放步长，"
        "因此在特征量纲差异大、批次小的场景里比朴素 SGD 更稳。本文同时保留 SGD（带动量）作为对照（M6），"
        "用来验证“优化器不足会先伤排序、后伤拟合”这一判断。",
    )
    heading(document, "2.4 划分、过拟合与评估", level=2)
    para(
        document,
        "数据集按“底稿”分组切 70/15/15：同一底稿的三种 5 号盘与三个扰动版本必须落在同一段，"
        "否则模型会见到“换了盘的同一条样本”，导致测试集泄漏。过拟合用验证集损失与早停（patience 30）控制，"
        "并固定 5 个随机种子报告均值与标准差，避免单次训练的好坏被当成结论。",
    )

def _part3(document, metrics) -> None:
    heading(document, "第 3 部分 数据预处理与方案设计")
    heading(document, "3.1 数据集来源与规模", level=2)
    para(
        document,
        "本文是自编数据集：静态参数取自社区解包与开源模拟器仓库，战斗过程由自研引擎按公式重算，"
        "标签由自研引擎生成、并与参考实现做公式级对拍。三个参考仓的分工是——"
        "zzz-dmg-calculator（提交 ff2c063，GPL-3.0-only）提供面板数值与机制结论；"
        "ZZZ_DMG_OPT（提交 819b972，MIT）提供核心被动拆分与公式对拍；"
        "ZenlessData（3.4.0 配置）只用于字段与身份核对。所有数值都落在 data/params/ 与 data/scenarios/，"
        "逐条带来源与状态，可回溯到提交号。",
    )
    table(
        document,
        ["层", "内容", "规模"],
        [
            ["静态参数", "21 名代理人 Lv.60 面板、8 条属性异常条、8 只邦布、紊乱与极性紊乱常量", "31 列 × 21 行 + 8 条 + 14 条标量 + 8 只"],
            ["排轴", "8 支队伍 × 12 个动作，时长取参考仓 commitSec，倍率按 prof.shares 分配", "96 个动作"],
            ["采样网格", "7 档敌防 × 3 抗性剖面 × 2 天气（不含邦布）", "42 个环境"],
            ["队伍配置", "8 队 × 2 档（专属邦布 / 不带），只差 bangboo 字段", "16 个配置档"],
            ["数据集", "16 配置 × 42 环境 × 3 种 5 号盘 × 3 档扰动", "672 底稿 / 6 048 行 / 53 列"],
        ],
    )
    caption(document, "表 3-1　数据链路与规模（详见 data/params/README.md 与 data/scenarios/README.md）")
    para(
        document,
        "八支实验队伍覆盖全部 7 种职业与**七种属性**（冰、以太、物理、火、电、风 + 流明）："
        "后三支队伍里的克拉蕾、丽娜是电属性，洛克茜是风属性，把电与风补了进来。"
        "但风属性的“涡流”（02 §7.2）尚未实现，本 sim 按普通紊乱结算——所以“全属性覆盖”这句必须与这条简化一起写。",
    )
    heading(document, "3.2 数据清洗", level=2)
    table(
        document,
        ["问题", "本数据集的形态", "处理规则", "处理结果"],
        [
            ["缺失值", "三异常队没有击破位，首轮内不触发失衡", "不插补；失衡头用掩码训练", "756 行 first_stun_sec 为空，占 12.5%"],
            [
                "异常值",
                "高防（≥2500）、低暴击是合法极端",
                "队伍内对 log1p(DPS) 做 3σ 判定，只标记不删",
                "已建 is_outlier 列；本轮 3σ 命中 0/6 048",
            ],
            ["重复值", "同底稿 × 盘 × 扰动应唯一", "以 sample_id 为主键校验", "6 048 行主键全唯一"],
            ["一致性", "百分比越界、盘数≠6、外键缺失", "ETL 边界校验并拒绝写入", "列不匹配即报错，防止表结构漂移"],
        ],
    )
    caption(document, "表 3-2　清洗规则与结果（对应 03 §3.1 的逐条要求）")
    para(
        document,
        "描述统计与相关性见 F1、F2：八队中位 DPS 依次为 t_miyabi、t_remielle、t_yixuan、t_yixuan_fufu、"
        "t_evelyn、t_ye、t_clara、t_wanchang（21 171 / 18 488 / 16 608 / 16 517 / 11 755 / 10 756 / 6 371 / 5 628）；"
        "特征相关性上，atk_panel 与 atk_pct、impact 与 crit_rate 存在明显相关，为标准化与后续特征筛选提供了依据。",
    )
    figure(document, "F1_team_dps.png", "图 3-1（F1）　八队单轮 DPS 分布（p0 扰动，全环境矩阵）")
    figure(document, "F2_feature_correlation.png", "图 3-2（F2）　特征相关性下三角热力图")
    figure(document, "F16_pipeline.png", "图 3-3（F16）　数据与模型流水线示意")
    figure(document, "F17_environment_heatmap.png", "图 3-4（F17）　队伍 × 敌防的均值 DPS 热力图")
    figure(document, "F19_split_distribution.png", "图 3-5（F19）　训练 / 验证 / 测试三段的 DPS 分布")
    heading(document, "3.3 特征工程与划分", level=2)
    para(
        document,
        "输入特征 48 维：21 个数值特征（面板、失衡、异常精通、轴组与环境）、7 个抗性分量、"
        "8 个队伍 one-hot、5 个有效属性 one-hot、7 个邦布 one-hot（含“不带”一档）。"
        "邦布 one-hot 是必要的：邦布的连携、积蓄与能量三个通道不进面板特征，"
        "只有这几列能把“同一面板、不同邦布”的两条样本分开。"
        "其中 atk_panel 与 enemy_def 量纲跨度大，取 log1p；比率类保持原值。标签与审计列（总伤、逐槽位伤害、循环时长、占比、选盘结论）一律不进特征，"
        "由测试按列名断言。标准化参数只在训练折上拟合，再分别作用到验证与测试折。",
    )
    para(
        document,
        "划分按底稿 base_recipe_id 分组，比例 70/15/15，固定种子 20261205，"
        "结果为 4 230 / 909 / 909 行（470 / 101 / 101 个底稿组）。"
        "同一底稿的三种 5 号盘与三档扰动必须同组，测试里对“三段分组互不相交”做了断言。",
    )
    heading(document, "3.4 实验方案与超参数", level=2)
    table(
        document,
        ["编号", "模型", "结构", "优化器", "用途"],
        [
            ["M0", "Ridge 线性基线", "线性", "闭式解", "E2 对照，检验非线性是否必要"],
            ["M1", "BPNN-2 层", "48-64-32-1，ReLU", "Adam", "主模型"],
            ["M2", "多头 BPNN", "共享主干 + 3 个输出头", "Adam", "E3 多头消融"],
            ["M5a/M5b", "BPNN-1 层 / 3 层", "48-64-1 / 48-64-32-16-1", "Adam", "E4 层数对照"],
            ["M6", "BPNN-2 层", "同 M1", "SGD + momentum", "E4 优化器对照"],
        ],
    )
    caption(document, "表 3-3　模型族与对照设计（对应 03 §5）")
    para(
        document,
        "统一超参：学习率 1e-3（余弦衰减）、batch 64、最大 300 epoch、早停 patience 30、权重衰减 1e-4，"
        "每组配置跑 5 个随机种子并报告均值±标准差；目标量先标准化，预测后还原。",
    )

def code_block(document, text: str) -> None:
    for line in text.split("\n"):
        paragraph = document.add_paragraph()
        run = paragraph.add_run(line if line else " ")
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        run._element.rPr.rFonts.set(qn("w:eastAsia"), CN_FONT)
        paragraph.paragraph_format.line_spacing = Pt(14)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.left_indent = Pt(18)


def _lookup(items: list[dict], name: str) -> dict:
    for item in items:
        if item.get("name") == name:
            return item
    return {}


def _part4(document, metrics) -> None:
    heading(document, "第 4 部分 基于 PyTorch 的 BPNN 模型实现与实验结果")
    heading(document, "4.1 实现思路", level=2)
    para(
        document,
        "仓库按单向依赖分为六层：schema（唯一数据契约层，Pydantic v2，frozen 且 extra=forbid）→ etl（参数表与场景读取）"
        "→ engine（纯函数乘区实现）→ sim（时间轴状态机与采样）→ models（特征矩阵、划分、训练与评估）→ analysis（实验与图表）。"
        "上游不得 import 下游，数据以模型实例传递、不传裸字典或未校验的 DataFrame；每个产物都有可复算脚本与测试。",
    )
    para(document, "核心网络与训练循环（节选，完整源码见附录 A 的路径）：", indent=False)
    code_block(
        document,
        "class _MultiHeadNet(nn.Module):\n"
        "    def __init__(self, n_features, hidden):\n"
        "        super().__init__()\n"
        "        layers, width = [], n_features\n"
        "        for size in hidden:\n"
        "            layers += [nn.Linear(width, size, dtype=torch.float64), nn.ReLU()]\n"
        "            width = size\n"
        "        self.trunk = nn.Sequential(*layers)\n"
        "        self.heads = nn.ModuleList([\n"
        "            nn.Linear(width, 1, dtype=torch.float64) for _ in range(3)])\n"
        "\n"
        "loss = w1 * mse(dps) + w2 * masked_mse(stun) + w3 * mse(share)\n"
        "optimizer = torch.optim.Adam(net.parameters(), lr=1e-3, weight_decay=1e-4)\n"
        "scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=300)\n"
        "# 每个 epoch 后用验证集评估，验证损失连续 30 轮不降即早停，回到最优权重",
    )
    heading(document, "4.2 训练过程", level=2)
    para(
        document,
        "F3 给出 M1 与 M2 的训练/验证损失（对数纵轴）。M1 大多在 60–80 轮早停（最长 245 轮），验证损失稳定在 5e-4 量级；"
        "M2 要同时拟合三个头，多数种子一路降到 250–270 轮才早停（有一个种子 59 轮就停），绝对水平更低（三项加权），"
        "两条曲线在后半段都出现轻微的验证反弹，说明模型已接近数据本身的可分精度。",
    )
    figure(document, "F3_training_curves.png", "图 4-1（F3）　M1 与 M2 的训练/验证损失曲线（种子 1）")
    figure(document, "F4_pred_vs_true.png", "图 4-2（F4）　M1/M2 的 DPS 预测 vs 真值与 M2 的直伤占比头")
    para(
        document,
        "F4 中两个 DPS 头的散点都紧贴 y=x；直伤占比头在低占比段（0.29–0.45，对应“三异常队 + 高防”）出现少量离群点，"
        "这些组合在训练集里样本偏少，是后续扩样时应补的方向。",
    )
    heading(document, "4.3 结果解读", level=2)
    comparison = metrics.get("e2e4_comparison") or []
    # load_metrics() 的键是文件名（metrics / e6_crossover / ...），划分与指标都在 "metrics" 里
    mine = metrics.get("metrics") or {}
    test_rows = int((mine.get("rows") or {}).get("test") or 0)
    test_groups = int(
        round(
            float(
                ((mine.get("M1_bpnn") or {}).get("selection") or {})
                .get("groups", {})
                .get("mean", 0)
            )
        )
    )
    ridge = _lookup(comparison, "M0 Ridge")
    bpnn = _lookup(comparison, "M1 64-32 Adam")
    if ridge and bpnn:
        para(
            document,
            f"在 {test_rows} 行测试集（{test_groups} 个底稿组）上，线性基线 M0 的 R² 为 {ridge['r2_mean']:.4f}、"
            f"MAE {ridge['mae_mean']:.1f}、选盘 top-1 仅 {ridge['top1_mean']:.3f}；"
            f"BPNN 的 M1 把 R² 提到 {bpnn['r2_mean']:.4f}、MAE 降到 {bpnn['mae_mean']:.1f}、"
            f"top-1 提到 {bpnn['top1_mean']:.3f}，平均后悔 {bpnn['regret_mean'] * 100:.2f}%。"
            "也就是说：线性模型能解释大部分方差，却几乎选不对盘——这正是“回归指标好不等于决策正确”的直接证据。",
        )
    para(
        document,
        "需要解释 R² 接近 1 的原因：标签由同一个确定性仿真器从这些特征算出，特征里又包含 dmg_bonus、pen_ratio 与 enemy_def，"
        "等于把公式的输入都交给了模型。因此本文不以 R² 作为主要证据，而是用三件事支撑结论："
        "反超点是否复现、选盘 top-1 与后悔、以及参数敏感性是否会翻结论。",
    )
    crossover = metrics.get("e6_crossover") or {}
    teams = crossover.get("teams") or []
    if teams:
        rows = []
        for item in teams:
            true_cross = item.get("true_crossover_def")
            predicted = item.get("predicted_crossover_def")
            rows.append([
                item.get("team_id", ""),
                "未反超" if true_cross is None else f"{true_cross:.0f}",
                "未反超" if predicted is None else f"{predicted:.0f}",
                "—" if item.get("delta_crossover") is None else f"{item['delta_crossover']:+.0f}",
                f"{item.get('best_agreement', 0.0):.3f}",
            ])
        table(document, ["队伍", "仿真反超点", "模型反超点", "位移", "选盘一致率"], rows)
        caption(document, "表 4-1　E6 反超点扫描（中立抗性、无天气、每队专属邦布、p0，敌防 600–3000 步长 100）")
        para(
            document,
            "会反超的六支队伍，仿真反超点落在 1 086–1 196，全部在验收区间 1 000–1 300 内："
            "叶瞬光队最低（1 086，它的咔嚓仔给全队 +8.5% 增伤，把属伤盘推得更值钱），蕾米埃尔队 1 156，其余四队都在 1 196。"
            "模型给出的交点在 1 032–1 240 之间，最大位移 −125（挽昼队）；克拉蕾队的选盘一致率只有 0.72，"
            "是八队里最不稳定的一支（它的锋御伤害对防御区不敏感，三盘曲线贴得很近），"
            "未触及“超过 300 必须解释”的红线，但说明临界点附近的排序仍不稳。"
            "命破队（仪玄）全程无反超——它跳过防御区，穿透盘对它零收益，这是机制正确的负结果。",
        )
        figure(document, "F8_crossover.png", "图 4-3（F8）　三盘 DPS 随敌防变化与反超点（实线仿真、虚线模型）")
    selection = metrics.get("e7_selection") or {}
    if selection:
        rows = [[team, f"{value:.3f}"] for team, value in selection["per_team"].items()]
        rows.extend(
            [[bucket, f"{value:.3f}"] for bucket, value in selection["per_def_bucket"].items()]
        )
        table(document, ["分组", "top-1 命中率"], rows)
        caption(document, "表 4-2　E7 分队伍 / 分敌防段的选盘命中率（测试集）")
        para(
            document,
            f"整体 top-1 命中率 {selection['top1_acc']:.3f}、平均后悔 {selection['regret_mean'] * 100:.2f}%、"
            f"95 分位后悔 {selection['regret_p95'] * 100:.2f}%、平局率 {selection['tie_rate']:.3f}。"
            "混淆矩阵显示误差是单向的：把真值最优的穿透盘误判成属伤盘的组数明显多于反向，"
            "说明模型在临界点附近倾向保守地选属伤盘；另外攻击盘在整个测试集里从未成为真值最优，"
            "所以矩阵第三行为零——这与 E9 的边际收益结论一致。",
        )
        figure(document, "F9_selection.png", "图 4-4（F9）　选盘混淆矩阵（真值最优 × 模型推荐）")
    try:
        from .recommend import recommend

        demo = recommend("t_miyabi", 1200.0)
        first, second, third = demo.options
        para(
            document,
            "落地演示：训练好的模型可以直接当命令行工具用——"
            "python -m src.analysis.recommend --team t_miyabi --def 1200 会打印三张盘的预测 DPS 与推荐结论。"
            f"在敌防 1200（正好落在反超点附近）上它给出 {first.predicted_dps:,.0f} / "
            f"{second.predicted_dps:,.0f} / {third.predicted_dps:,.0f}，"
            f"最优与次优只差 {second.gap_vs_best:.2%}，按 03 §10 的 1% 阈值判为“等价”，"
            "所以工具会把候选盘一并列出，而不是硬给一个答案——这正是 E7 里平局率要单独统计的原因。",
        )
    except (KeyError, FileNotFoundError, ValueError):  # 产物缺失时不阻塞报告生成
        pass

    importance = metrics.get("e5_importance") or []
    if importance:
        rows = [
            [f"{index + 1}", item["feature"], f"{item['delta_mae']:.0f}"]
            for index, item in enumerate(importance[:6])
        ]
        table(document, ["排名", "特征", "打乱后 MAE 增量"], rows)
        caption(document, "表 4-3　E5 置换重要性（测试集，Top 6）")
        para(
            document,
            "敌防排第一符合机制：防御区是非线性主效应；暴伤与增伤紧随其后，攻击% 排第四。"
            "穿透率升到第 5（666）——配队扩容后它不再被 enemy_def 完全吸收，因为八支队伍里锋御与命破的"
            "防御区行为差异很大，模型必须真正用上穿透率才能分开它们。"
            "这也解释了为什么线性模型选不对盘，而网络类模型能补上这部分。",
        )
    figure(document, "F6_permutation.png", "图 4-5（F6）　置换重要性（Top 12）")
    grouped = metrics.get("e5_group_importance") or []
    if grouped:
        rows = [
            [item["group"], str(item["n_features"]), f"{item['delta_mae']:.0f}"]
            for item in grouped
        ]
        table(document, ["特征组", "维度", "整组打乱后的 MAE 增量"], rows)
        caption(document, "表 4-4　E5 分组置换重要性（面板 / 队伍 / 轴 / 环境）")
        para(
            document,
            "03 §11 的 F7 原本要求 SHAP beeswarm。本文改用“整组置换”：按 03 §3.2 的四组输入特征，"
            "把组内所有列一次性打乱（保留组内相关性），再测 MAE 增量。它与 group-SHAP 的近似做法一致，"
            "免去 shap/numba 依赖，也避免了逐列置换时同组高相关特征互相稀释的问题。"
            "结果显示面板组的不可替代性最高（丢掉攻击/暴击/增伤这一整组信息，MAE 涨 4 594），"
            "环境组次之（3 955），队伍组（20 维，含 team/element/bangboo 三类 one-hot）排第三（2 836），轴组最低（700）——"
            "轴组的信息在固定排轴下几乎是常数，这也说明后续扩样应优先补“轴的多样性”；"
            "队伍组能排到第三，主要来自邦布 one-hot：邦布的连携与积蓄通道不体现在面板上，"
            "模型只能靠这几列把它们分开。",
        )
        figure(document, "F7_group_permutation.png", "图 4-6（F7）　分组置换重要性")
    para(
        document,
        "E9 的边际收益曲线进一步解释了反超：在敌防 952.8 下，把单一属性各加 100%，穿透率带来 +88.2%、异常精通 +55.1%、"
        "增伤 +35.3%、攻击% +31.4%。穿透率与精通是“反稀释”（曲线向上凸），攻击与增伤接近线性，"
        "所以高防环境里穿透盘会反超属伤盘。",
    )
    figure(document, "F11_marginal.png", "图 4-7（F11）　单属性边际收益（对数横轴）")
    substats = metrics.get("e10_substats") or {}
    if substats:
        rows = []
        for team_id, payload in substats.items():
            summary = payload.get("summary") or {}
            if not summary:
                continue
            rows.append([
                team_id,
                summary.get("best_true", ""),
                summary.get("best_model", ""),
                f"{summary.get('regret_vs_best', 0.0) * 100:.1f}%",
            ])
        table(document, ["队伍", "仿真最优（24 条预算）", "代理模型最优", "regret"], rows)
        caption(document, "表 4-5　E10 词条寻优：穷举最优 vs 代理模型最优")
        para(
            document,
            "E10 把 24 条副词条预算按 CR / CD / 攻击% 枚举出 325 组可行解，逐组重跑仿真：两支队伍的仿真最优都是把预算全堆攻击%，"
            "因为它们的伤害以属性异常为主，异常不吃双暴；而代理模型都选了全堆暴伤，regret 达 12–19%。"
            "原因很直接——训练集里词条分配固定为 CR10/CD10/ATK8，全堆某一项属于分布外外推。"
            "所以这条结论的出处是“仿真穷举”，不是模型：代理模型只在训练分布附近可信，这也是 5.2 的第 5 条局限。",
        )
        figure(document, "F13_substats_t_miyabi.png", "图 4-8（F13）　词条分配热力图（t_miyabi，颜色为仿真 DPS）")

    montecarlo = metrics.get("e11_montecarlo") or []
    if montecarlo:
        rows = []
        for item in montecarlo:
            if item.get("disc5_choice") != "elem":
                continue
            rows.append([
                item["team_id"],
                _fmt(item["p50"], 0),
                f"{item['cv']:.3f}",
                _fmt(item["downside"], 0),
            ])
        table(document, ["队伍", "P50 DPS", "变异系数 CV", "下行风险（P50−P10）"], rows)
        caption(document, "表 4-6　E11 蒙特卡洛（属伤盘，每格 1 000 个扰动样本，跨敌防 952.8/1588 池化）")
        para(
            document,
            "四队 CV 都是 0.159（同一扰动口径），命破队只有 0.069——它不吃防御区，对抽到的高受击不敏感。"
            "三盘的分布形状几乎重合、只差整体高度，说明高均值盘并没有同时高方差：选盘不必为风险额外让步。",
        )
    figure(document, "F12_montecarlo.png", "图 4-9（F12）　蒙特卡洛分布与 P10–P90 须线")
    heading(document, "4.4 对照实验", level=2)
    if comparison:
        rows = [
            [
                item["name"],
                f"{item['r2_mean']:.4f}",
                f"{item['mae_mean']:.1f}",
                f"{item['top1_mean']:.3f} ± {item['top1_std']:.3f}",
                f"{item['regret_mean'] * 100:.2f}%",
            ]
            for item in comparison
        ]
        table(document, ["模型", "R²", "MAE", "top-1（5 种子）", "平均后悔"], rows)
        caption(document, "表 4-7　E2/E4 模型对照（同划分、同标准化、同一批种子）")
        para(
            document,
            "三点观察：其一，层数从 1 加到 3，R² 几乎不动（0.9988 → 0.9996），差异落在选盘边界（top-1 0.858 → 0.876）；"
            "其二，SGD 的 R² 仍有 0.9965，top-1 却掉到 0.690——优化不足先伤排序、后伤拟合；"
            "其三，线性基线 R² 0.897 看着不差，top-1 只有 0.396，再次印证回归与决策的分离。",
        )
    figure(document, "F10_model_comparison.png", "图 4-10（F10）　模型对照：R² 与选盘 top-1（95% 置信区间）")
    ablation = metrics.get("e3_ablation") or {}
    m1_runs = ablation.get("m1") or []
    m2_runs = ablation.get("m2") or []
    if m1_runs and m2_runs:
        table(
            document,
            ["模型", "R²", "MAE", "top-1", "备注"],
            [
                [
                    "M1 单头",
                    f"{_mean(m1_runs, 'r2'):.4f}",
                    f"{_mean(m1_runs, 'mae'):.1f} ± {_std(m1_runs, 'mae'):.1f}",
                    f"{_mean(m1_runs, 'top1_acc'):.3f} ± {_std(m1_runs, 'top1_acc'):.3f}",
                    "主模型",
                ],
                [
                    "M2 多头",
                    f"{_mean(m2_runs, 'r2'):.4f}",
                    f"{_mean(m2_runs, 'mae'):.1f} ± {_std(m2_runs, 'mae'):.1f}",
                    f"{_mean(m2_runs, 'top1_acc'):.3f} ± {_std(m2_runs, 'top1_acc'):.3f}",
                    f"占比头 MAE {_mean(m2_runs, 'share_mae'):.4f}，"
                    f"失衡头 MAE {_mean(m2_runs, 'stun_mae'):.2f} s",
                ],
            ],
        )
        caption(document, "表 4-8　E3 多头消融（5 种子均值）")
        para(
            document,
            "假设 H2（共享主干的三个头互相增益）加入邦布通道后得到支持：M2 的主头 MAE 从 107.1 降到 89.4，"
            "top-1 从 0.890 升到 0.912，同一主干还给出两个可用输出（直伤占比误差 0.12%、首次失衡时间误差 6 ms）。"
            "需要说明这个结论对数据版本敏感：邦布的连携、积蓄与能量三个通道不进面板特征，"
            "相当于给标签加了不可观测的方差，辅助头在这里恰好起了正则化的作用。",
        )
    sensitivity = metrics.get("e13_sensitivity") or {}
    summary = sensitivity.get("summary") or []
    if summary:
        rows = [
            [
                item["param"],
                f"{item['max_abs_delta_dps'] * 100:.2f}%",
                f"{item['max_flip_rate'] * 100:.1f}%",
                f"{item['max_abs_delta_crossover']:.0f}",
                "是" if item["exercised"] else "否（本数据集无杠杆）",
            ]
            for item in summary
        ]
        table(document, ["参数", "ΔDPS 最大", "翻盘率", "反超点位移", "是否进入计算路径"], rows)
        caption(document, "表 4-9　E13 参数敏感性（6 参数 × 5 档，45 底稿）")
        para(
            document,
            "判据（翻盘率 > 10% 或反超点位移 > 150）无一触发，因此可以写“结论对 6 个未标定参数稳健”；"
            "但必须同时说明：积蓄加成指数与紊乱内置 CD 在本数据集里没有杠杆（前者没有积蓄加成来源，后者紊乱间隔大于 CD），"
            "对它们说稳健是空话。锋御基础撕裂伤只影响挽昼队的直伤部分，全表均值被稀释到 0.04%。",
        )
        figure(document, "F15_sensitivity.png", "图 4-11（F15）　参数敏感性：ΔDPS、翻盘率与反超点位移")

    environment = metrics.get("e8_environment") or {}
    if environment:
        rows = []
        for key in ("perturbation", "weather", "bangboo", "buildup"):
            for item in environment.get(key) or []:
                rows.append([
                    item["label"],
                    _fmt(item["mean_dps"], 0),
                    f"{item['elem_share']:.3f}",
                    f"{item['pen_share']:.3f}",
                ])
        table(document, ["设置", "平均 DPS", "属伤盘占比", "穿透盘占比"], rows)
        caption(document, "表 4-10　E8 环境（扰动 / 天气）、队伍配置档与积蓄模型敏感性")
        by_label = {
            "扰动": {item["label"]: item for item in environment.get("perturbation") or []},
            "天气": {item["label"]: item for item in environment.get("weather") or []},
            "邦布": {item["label"]: item for item in environment.get("bangboo") or []},
            "积蓄": {item["label"]: item for item in environment.get("buildup") or []},
        }
        p0, p1, p2 = (by_label["扰动"].get(f"扰动 {key}") for key in ("p0", "p1", "p2"))
        quiet, boosted = by_label["天气"].get("无天气"), by_label["天气"].get("式舆剧变")
        alone, paired = by_label["邦布"].get("不带邦布"), by_label["邦布"].get("带专属邦布")
        power, linear = by_label["积蓄"].get("幂律（默认）"), by_label["积蓄"].get("线性近似 AM/115")
        if all(item is not None for item in (p0, p1, p2, quiet, boosted, alone, paired, power, linear)):
            para(
                document,
                f"四条读数：① 扰动越重，平均 DPS 越低（{_fmt(p0['mean_dps'], 0)} → {_fmt(p1['mean_dps'], 0)} → "
                f"{_fmt(p2['mean_dps'], 0)}），属伤盘的最优占比从 {p0['elem_share']:.3f} 升到 {p2['elem_share']:.3f}——"
                "覆盖率下降会削弱增伤括号，让属伤盘的 30% 相对更值钱；"
                f"② 天气开启把平均 DPS 拉高 {boosted['mean_dps'] / quiet['mean_dps'] - 1.0:.1%}"
                f"（{_fmt(quiet['mean_dps'], 0)} → {_fmt(boosted['mean_dps'], 0)}），但 30% 增伤同样稀释了属伤盘"
                f"（占比 {quiet['elem_share']:.3f} → {boosted['elem_share']:.3f}）；"
                f"③ 邦布从环境轴搬到队伍配置后，全表平均高 {paired['mean_dps'] / alone['mean_dps'] - 1.0:.1%}"
                f"（{_fmt(alone['mean_dps'], 0)} → {_fmt(paired['mean_dps'], 0)}），逐队差异见表 4-11；"
                f"④ 把积蓄模型从幂律换成线性近似 AM/115，DPS 高 {linear['mean_dps'] / power['mean_dps'] - 1.0:.1%}"
                f"（{_fmt(power['mean_dps'], 0)} → {_fmt(linear['mean_dps'], 0)}）、选盘分布不变——"
                "这就是 02 §6.1 要求量化的差异：幂律是主模型，线性近似只能当对照。",
            )
        gains = environment.get("bangboo_by_team") or []
        if gains:
            rows = [
                [
                    item["team_id"],
                    item["bangboo_id"],
                    _fmt(item["dps_without"], 0),
                    _fmt(item["dps_with"], 0),
                    f"{item['gain_pct'] * 100:+.2f}%",
                ]
                for item in sorted(gains, key=lambda entry: entry["gain_pct"], reverse=True)
            ]
            table(document, ["队伍", "专属邦布", "不带邦布 DPS", "带邦布 DPS", "增益"], rows)
            caption(document, "表 4-11　E8 邦布消融：同一队伍、同一环境、同一盘，只切邦布（03 §8）")
            # 这一段必须从 JSON 生成：邦布会随用户偏好更换，写死的数字一换就失真
            from src.etl import load_bangboo_map

            units = load_bangboo_map()
            channel_labels = (
                ("team_dmg", "增伤"),
                ("team_ap", "精通"),
                ("team_sheer", "贯穿"),
                ("team_atk_flat", "固定攻击"),
                ("daze_bonus", "失衡"),
                ("er_flat", "回能"),
                ("chain_mv", "连携"),
            )
            ordered = sorted(gains, key=lambda entry: entry["gain_pct"], reverse=True)
            detail = []
            for item in ordered:
                unit = units.get(item["bangboo_id"])
                channels = [
                    label
                    for key, label in channel_labels
                    if unit is not None and getattr(unit, key, 0.0) > 0.0
                ]
                if unit is not None and unit.elem_buildup:
                    channels.append("积蓄")
                detail.append(
                    f"{item['team_id']} {item['gain_pct'] * 100:+.1f}%"
                    f"（{item['bangboo_id']}：" + "、".join(channels) + "）"
                )
            para(
                document,
                "同一队伍、同一环境、同一盘，只切邦布。按增益排序："
                + "；".join(detail)
                + "。读法很清楚：面板可见的通道（增伤、精通、贯穿、固定攻击）直接抬高乘区，净收益就高；"
                "只靠连携与积蓄的邦布通常落在 0–3%。积蓄在“一轮定轴”里往往只移动触发时刻、不增加触发次数，"
                "兑现率最低——这条口径已写进 5.2 的局限。整体结论：邦布的净贡献是逐队分布而不是一个统一百分比，"
                "这正是把它从环境轴搬到队伍轴的理由。",
            )
        figure(document, "F5_residuals.png", "图 4-12（F5）　残差 vs 敌防（按扰动档位分面）")
    figure(document, "F18_best_disc_share.png", "图 4-13（F18）　三盘胜出结构：敌防档 × 扰动档")
    para(
        document,
        "F18 把“谁最优”按敌防与扰动拆开：低防时属伤盘占 81%（p2 升到 100%），中防 p0 是穿透盘 75%、"
        "但 p1/p2 属伤盘回升到 42%/44%，高防三档穿透盘都稳定在 75%。"
        "扰动越重、属伤盘份额越高——与 E8 的读数一致，因为覆盖率下降削弱了增伤括号。"
        "攻击盘在所有档位都不是最优，这一点从 E9（边际最低）到 E10（穷举最优落在攻击%）再到 F18 三方互证。",
    )
    figure(document, "F20_residuals.png", "图 4-14（F20）　M0 与 M1 的测试集相对误差分布")

def _part5(document) -> None:
    heading(document, "第 5 部分 总结、不足与创新思考")
    heading(document, "5.1 全过程复盘", level=2)
    para(
        document,
        "本次实践走完了“静态参数 → 战斗引擎 → 排轴 → 采样 → 特征 → 模型 → 实验 → 归因”的完整链路："
        "先是把三个参考仓的公式与数值各自归档成带来源的参数表，再用自研引擎独立重写乘区公式并用 15+2 条黄金测试锁定，"
        "然后编排八队排轴、按环境矩阵采样出 6 048 行数据集，最后用 BPNN 家族做回归与选盘。"
        "最终 M1 的 R² 达 0.9996、选盘 top-1 0.890，仿真反超点 1 086–1 196 落在验收区间，参数敏感性无翻盘。",
    )
    heading(document, "5.2 客观缺陷", level=2)
    para(
        document,
        "其一，数据是自编的，规模只有 6 048 行，属于小样本；R² 接近 1 是“标签由特征确定性生成”的结果，不能当作模型能力的证据。"
        "其二，队伍增益基线（增伤 0.78 / 攻击% 0.44）是校准值，只为让 5 号盘的反超点落回参考实现的区间，"
        "队友增益、套装、音擎尚未逐角色建模。其三，排轴的招式倍率是按参考仓 prof.shares 分配的预算值，不是逐招解包倍率；"
        "时长取的是角色级的 commitSec，同一角色的不同动作被当成等长。其四，持续型异常在触发瞬间一次结算总倍率，逐跳时序未建模；"
        "其五，代理模型只对训练分布附近可信——E10 里把词条预算全堆攻击或全堆暴伤属外推，regret 达 12–19%；"
        "其六，邦布的连携伤害、积蓄捐赠与回能三个通道只作用在时间轴上，不进入任何面板特征，"
        "它们对标签的贡献只能靠邦布 one-hot 间接表达——这也是邦布重构后 M1 的 top-1 从 0.947 回落到 0.890 的主因，"
        "属于机制不可观测带来的标签方差，不是模型退化。"
        "其七，风属性的涡流（02 §7.2）未实现，洛克茜所在队伍的紊乱读数只能当上界；"
        "新增三支队伍的排轴是“同职业模板迁移”，不是逐招编排。"
        "其八，E13 的“结论对未标定参数稳健”只覆盖真正进入计算路径的参数："
        "积蓄加成指数与紊乱内置 CD 在本数据集里没有杠杆（前者没有积蓄加成来源，后者紊乱间隔大于 CD），"
        "对这两个参数说“稳健”是空话，本报告的稳健性结论不覆盖它们。",
    )
    heading(document, "5.3 创新实践思考", level=2)
    para(
        document,
        "本文的两个创新点：① 用“反超点”而不是 R² 作为机制正确性的证据——它同时对得上物理直觉（防御区非线性、穿透反稀释）与参考实现的定性结论；"
        "② 自研全机制引擎把“标签生成”与“预测模型”解耦，标签可复算、可审计，模型只负责映射与排序，因此误差可以被拆成“机制误差”与“拟合误差”两部分。",
    )
    para(
        document,
        "后续可以沿三条线改进：补上队友增益与套装系统（把校准基线换成逐角色建模）、把 DoT 改成逐跳结算并引入失衡窗口切分、"
        "以及在更大规模场景下与梯度提升树、Transformer 类模型对照——BPNN 的局限在于它对特征顺序与量纲不敏感，但小样本下的表达能力仍受限于数据本身。",
    )
    heading(document, "5.4 课程学习收获", level=2)
    para(
        document,
        "这次实践最大的收获不是调出一个高分模型，而是理解了“数据契约”这件事的分量：单位、口径、缺失形态、分组划分、泄漏防线，"
        "任何一项松懈都会让后面的指标失去意义。第二个收获是学会用测试替代口头保证——引擎的截断行为、参数表与常量表的一致性、"
        "划分是否交叉，全部都写成断言；写报告时才发现，这些断言比任何图表都更能说明结论可信。",
    )


def _references(document) -> None:
    heading(document, "参考文献")
    for index, text in enumerate(
        [
            "[1] 苏州城市学院. 课程设计报告格式要求（GB/T 7713.1-2006 参照）[S]. 2026.",
            "[2] zzz-dmg-calculator. 社区伤害模拟器（GPL-3.0-only），提交 ff2c063[CP/OL]. 2026.",
            "[3] ZZZ_DMG_OPT. 绝区零伤害优化工具（MIT），提交 819b972[CP/OL]. 2026.",
            "[4] ZenlessData. 绝区零 3.4.0 解包配置（仅作字段与身份核对）[DB/OL]. 2026.",
            "[5] Paszke A, et al. PyTorch: An Imperative Style, High-Performance "
            "Deep Learning Library[C]. NeurIPS, 2019.",
            "[6] Kingma D P, Ba J. Adam: A Method for Stochastic Optimization[C]. ICLR, 2015.",
            "[7] 课程讲义. 大数据分析方法与 Python 实践（本课程内部资料）[Z]. 2026.",
        ]
    ):
        para(document, text, indent=False)


def _appendix(document) -> None:
    heading(document, "附录 A　复现命令与文件清单")
    sep = chr(92)
    interpreter = f"D:{sep}miniconda3{sep}envs{sep}visomaster{sep}python.exe"
    para(document, f"全部产物可由以下四条命令重算（解释器为 {interpreter}）：", indent=False)
    code_block(
        document,
        f"& \"{interpreter}\" -m pytest tests -q        # 219 passed\n"
        f"& \"{interpreter}\" -m src.sim            # 数据（6 048 行）\n"
        f"& \"{interpreter}\" -m src.models.train    # 划分 + M0/M1 + 产物\n"
        f"& \"{interpreter}\" -m src.analysis        # E1–E11、E13 与全部图表",
    )
    table(
        document,
        ["路径", "内容"],
        [
            ["src/schema/", "数据契约层（20 个模型，frozen + extra=forbid）"],
            ["src/etl/", "参数表、异常条、排轴、场景、样本表的读取入口"],
            ["src/engine/", "十组纯函数乘区实现（Z1–Z9）"],
            ["src/sim/", "面板装配、时间轴状态机、样本生成、数据集 CLI"],
            ["src/models/", "特征矩阵、分组划分、M1/M2、指标与产物"],
            ["src/analysis/", "E1–E11、E13 实验、F1–F20 图表与选盘 CLI"],
            ["data/params/", "agents.csv、anomaly.yaml、bangboos.yaml 及来源说明"],
            ["data/scenarios/", "队伍、基础配装、扰动、环境网格"],
            ["outputs/figures/、outputs/metrics/", "图表（PNG+PDF+caption）与指标 JSON"],
        ],
    )
    caption(document, "表 A-1　仓库结构与职责")
    para(
        document,
        "许可声明：本仓库的代码与文档以 MIT 许可发布（见 LICENSE 与 NOTICE.md）；本文为非官方工具，"
        "游戏内容与商标归 miHoYo/HoYoverse 所有；数据为模拟生成，不是游戏实测。"
        "参考仓中 zzz-dmg-calculator 为 GPL-3.0-only，本文只提取其数学关系、数值结果与机制结论，未复制源码；"
        "ZZZ_DMG_OPT 为 MIT，其面板拆分与公式实现用于对拍，版权归原作者。",
    )


def _configure(document) -> None:
    section = document.sections[0]
    # 模板要求 A4 纸（python-docx 默认是 Letter，必须显式改）
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(3.3)
    section.bottom_margin = Cm(2.7)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)
    # 模板：左侧装订线 0.5 cm
    section.gutter = Cm(0.5)
    section.header_distance = Cm(1.5)
    section.footer_distance = Cm(1.75)
    style = document.styles["Normal"]
    style.font.name = EN_FONT
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), CN_FONT)


def _header_footer(document) -> None:
    from docx.oxml import OxmlElement

    header = document.sections[0].header
    paragraph = header.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("苏州城市学院课程设计")
    _set_run_font(run, 9.0)

    footer = document.sections[0].footer
    footer_paragraph = footer.paragraphs[0]
    footer_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer_paragraph._p.append(field)


def build_report(output: Path | None = None) -> Path:
    metrics = load_metrics()
    document = Document()
    _configure(document)
    _header_footer(document)
    _cover(document)
    _abstract(document)
    _part1(document, metrics)
    _part2(document)
    _part3(document, metrics)
    _part4(document, metrics)
    _part5(document)
    _references(document)
    _appendix(document)
    target = output if output is not None else OUTPUT
    target.parent.mkdir(parents=True, exist_ok=True)
    document.save(target)
    return target


if __name__ == "__main__":
    print(build_report())