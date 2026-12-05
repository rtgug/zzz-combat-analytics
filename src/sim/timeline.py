"""时间轴状态机（02 §2、§5–§8、§10）。

执行顺序固定为 **动作开始 → 命中结算 → 积蓄/失衡结算 → 资源结算 → 动作结束**。
本层是项目里唯一允许有状态的地方：时钟、韧性条、异常条、资源都在这里推进，
引擎函数保持纯函数，只负责「单次伤害 = 哪些括号相乘」。

已知简化（都在 PROGRESS 里留了痕）：

- 持续型异常在触发瞬间一次性结算全部总倍率（总伤等价，时序上与逐跳不同）。
- 失衡只做「打满即进、到期清空」的开关，不模拟失衡期内的韧性回充。
- 喧响/支援点只记账与告警，暂不反向限制可选动作（能量不足会直接报错）。
"""

from __future__ import annotations

import math
from typing import Final

from pydantic import BaseModel, ConfigDict

from src.engine import (
    anomaly_per_proc,
    armorer_dmg,
    armorer_mult,
    buildup_factor,
    buildup_threshold,
    crit_mult,
    def_mult,
    direct_dmg,
    disorder_mult,
    effective_def,
    res_mult,
    sheer_dmg,
    stun_mult,
)
from src.engine.constants import (
    ANOMALY_BARS,
    ANOMALY_LEVEL_MULT_LV60,
    DISORDER_ICD_SEC,
    LEVEL_COEFF_LV60,
)
from src.schema import (
    DEFAULT_SIM_PARAMS,
    AnomalyBar,
    BangbooUnit,
    DecibelSync,
    Element,
    EnemyEnv,
    Perturbation,
    RotationDef,
    SimParams,
    SkillTag,
    StageEnv,
    TeamComp,
)

from .panel import Actor

#: 喧响值上限与终结技消耗（02 §8；本实验零影画，取 3000 档）
DECIBEL_CAP: Final = 3000.0
ULTIMATE_COST: Final = 3000.0
#: 支援点每轮预算上限（02 §8）
ASSIST_BUDGET_PER_CYCLE: Final = 9.0
#: 稳态轮初能量：约 1.5 次 EX（02 §8「EX 消耗 40–60」）；从 0 起跑会把开荒偏差算进标签
STEADY_STATE_ENERGY: Final = 80.0
#: 轴损：每挨一次打 / 每闪避一次的等效空转秒数（扰动档位用，见 01 §7）
DEAD_TIME_PER_HIT: Final = 0.35
DEAD_TIME_PER_DODGE: Final = 0.25
#: 喧响初值的三种同步模式（02 §8）
INITIAL_DECIBEL: Final[dict[DecibelSync, float]] = {
    DecibelSync.ALIGNED: 1950.0,
    DecibelSync.DOUBLE_ULT: 2350.0,
    DecibelSync.SEQUENTIAL: 1550.0,
}
#: 拥有独立霜灼条的角色（02 §6.1）；进 01 §4.7 角色字段后改为读参数表
FROST_BAR_AGENTS: Final = frozenset({"miyabi"})
#: 异常条 → 结算属性；霜灼按冰抗结算
BAR_ELEMENT: Final[dict[str, Element]] = {
    code: (Element.ICE if code == AnomalyBar.FROST.value else Element(code))
    for code in ANOMALY_BARS
}


class ActionOutcome(BaseModel):
    """一个动作的结算记录（审计用；不进特征矩阵）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    index: int
    move_id: str
    actor_id: str
    tag: SkillTag
    start_sec: float
    duration_sec: float
    element: Element
    stunned: bool
    direct_dmg: float
    anomaly_dmg: float
    disorder_dmg: float
    total_dmg: float
    daze_after: float
    stun_count_after: int


class RunResult(BaseModel):
    """一轮循环的完整结果。标签在 sample 层派生，这里只给审计量。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cycle_sec: float
    total_dmg: float
    direct_dmg: float
    anomaly_dmg: float
    disorder_dmg: float
    first_stun_sec: float | None
    stun_count: int
    anomaly_count: int
    disorder_count: int
    actions: tuple[ActionOutcome, ...]
    energy_end: tuple[float, float, float]
    decibel_end: float
    assist_points_end: float
    warnings: tuple[str, ...]
    #: 受击/闪避造成的轴损秒数（已计入 cycle_sec）
    dead_time_sec: float = 0.0
    #: 本轮真正释放的终结技次数
    ult_count: int = 0
    #: 邦布连携的独立伤害（已计入 `direct_dmg` 与 `total_dmg`，这里单列供审计，02 §9.3）
    bangboo_dmg: float = 0.0


def anomaly_bar_for(actor: Actor, element: Element) -> AnomalyBar:
    """角色 × 属性 → 积蓄条。星见雅的冰积蓄进独立霜灼条（02 §6.1）。"""
    if element is Element.ICE and actor.agent.agent_id in FROST_BAR_AGENTS:
        return AnomalyBar.FROST
    return AnomalyBar(element.value)


def _donation_bar(element: Element, carry: Actor) -> AnomalyBar:
    """邦布积蓄落到「该属性在本队的主条」（02 §9.4）。

    主 C 对该属性有独立条时（星见雅冰 → 霜灼）进专属条，否则进该属性的普通条；
    这样 18% 冰积蓄不会捐进一条本队没人打的空条里。
    """
    if element is carry.effective_element:
        return anomaly_bar_for(carry, element)
    return AnomalyBar(element.value)


def _bangboo_chain_damage(
    *,
    actors: tuple[Actor, Actor, Actor],
    bangboo: BangbooUnit,
    enemy: EnemyEnv,
    def_red: float,
    res_ignore: float,
) -> float:
    """一次邦布连携：MV × 队伍最高面板攻击 × 防御区 × 抗性区 × (1 + DMG%)。

    不吃暴击、不吃失衡乘区、不吃锐利/撕裂（02 §9.3）：邦布不继承角色暴击面板。
    owner 取面板攻击最高的角色，所以 DMG% 与穿透率用的是该角色的括号。
    """
    owner = max(actors, key=lambda actor: actor.panel.atk_panel)
    panel = owner.panel
    eff_def = effective_def(enemy.enemy_def, def_red, panel.pen_ratio, panel.pen_flat)
    return direct_dmg(
        panel.atk_panel,
        bangboo.chain_mv,
        1.0,
        panel.dmg_bonus,
        def_mult(LEVEL_COEFF_LV60, eff_def),
        res_mult(enemy.res.get(bangboo.element, 0.0), res_ignore),
        0.0,
        1.0,
    )


def run_rotation(
    *,
    team: TeamComp,
    actors: tuple[Actor, Actor, Actor],
    enemy: EnemyEnv,
    rotation: RotationDef,
    stage: StageEnv | None = None,
    energy_start: tuple[float, float, float] = (
        STEADY_STATE_ENERGY,
        STEADY_STATE_ENERGY,
        STEADY_STATE_ENERGY,
    ),
    perturbation: Perturbation | None = None,
    params: SimParams = DEFAULT_SIM_PARAMS,
) -> RunResult:
    """按固定排轴跑一轮（``rotation_fixed``，02 §10-1）。

    ``energy_start`` 是稳态假设：一轮循环应当从「上一轮末」的状态开始，
    默认给每人一次 EX 的能量，避免把开荒式的 0 能量启动偏差写进标签。

    ``perturbation`` 只负责**轴损**（受击/闪避挤掉的秒数）；增益覆盖率由调用方
    缩放 ``TeamBuff`` 后体现在面板上，这样覆盖率会同时改变特征与标签。
    ``params``` 是 E13 的可注入参数（异常等级系数、积蓄指数、紊乱 CD、锋御 L）；
    默认值与参数表一致，只有敏感性扫描才会换值。
    """
    if rotation.team_id != team.team_id:
        raise ValueError(f"排轴属于 {rotation.team_id}，与队伍 {team.team_id} 不符")
    by_id = {actor.agent.agent_id: actor for actor in actors}
    if set(by_id) != set(team.members):
        raise ValueError(f"角色 {sorted(by_id)} 与队伍成员 {sorted(team.members)} 不匹配")

    weather = stage.weather if stage is not None else None
    def_red = weather.def_shred if weather is not None else 0.0
    res_ignore = weather.res_shred if weather is not None else 0.0
    stun_bonus = weather.stun_dmg_bonus if weather is not None else 0.0
    sheer_bonus = weather.sheer_dmg if weather is not None else 0.0
    lac_extra = weather.lac_dmg if weather is not None else 0.0
    sharp = weather.sharp_dmg if weather is not None else 0.0
    #: 天气的异常/紊乱增伤落在同一个括号（01 §4.7）
    anomaly_bonus = weather.dmg_anom if weather is not None else 0.0
    disorder_bonus = anomaly_bonus + (weather.dmg_disorder if weather is not None else 0.0)
    # 邦布是**队伍配置档**（02 §9.1），不是环境轴：四个通道在面板里、四个通道在本层
    bangboo = team.bangboo
    #: 邦布的失衡加成加在失衡速率上（02 §5、§9.2）
    daze_bonus = bangboo.daze_bonus if bangboo is not None else 0.0

    dead_time = 0.0
    if perturbation is not None:
        dead_time = (
            DEAD_TIME_PER_HIT * perturbation.hit_taken
            + DEAD_TIME_PER_DODGE * perturbation.dodge_count
        )

    t = 0.0
    daze = 0.0
    stun_left = 0.0
    first_stun: float | None = None
    stun_count = 0
    gauges = {code: 0.0 for code in ANOMALY_BARS}
    triggers = {code: 0 for code in ANOMALY_BARS}
    active: tuple[str, float] | None = None
    last_disorder_sec = -math.inf
    anomaly_count = 0
    disorder_count = 0
    outcomes: list[ActionOutcome] = []
    energy = [energy_start[0], energy_start[1], energy_start[2]]
    decibel = INITIAL_DECIBEL[team.decibel_sync]
    assist_points = ASSIST_BUDGET_PER_CYCLE
    warnings: list[str] = []
    ult_count = 0

    # 邦布：循环开始的能量与积蓄捐赠（02 §9.4）。只加条、不立刻结算。
    if bangboo is not None:
        for position in range(len(actors)):
            energy[position] += bangboo.er_flat
        for element, ratio in bangboo.elem_buildup.items():
            code = _donation_bar(element, by_id[team.carry_id]).value
            gauges[code] += ratio * _threshold(ANOMALY_BARS[code].base_gauge, enemy, triggers[code])

    for index, action in enumerate(rotation.actions):
        actor = by_id.get(action.actor)
        if actor is None:
            raise ValueError(f"动作 {action.move_id} 的角色 {action.actor} 不在队伍中")
        if action.energy_cost > energy[actor.index] + 1e-9:
            raise ValueError(
                f"{action.move_id}（{action.actor}）需要 {action.energy_cost} 能量，"
                f"可用仅 {energy[actor.index]:.3f}（02 §8：资源不足的动作不可执行）"
            )

        panel = actor.panel
        element = actor.effective_element
        stunned = stun_left > 1e-9
        eff_def = effective_def(enemy.enemy_def, def_red, panel.pen_ratio, panel.pen_flat)
        defence = def_mult(LEVEL_COEFF_LV60, eff_def)
        resistance = res_mult(enemy.res.get(element, 0.0), res_ignore)
        stun_factor = stun_mult(stunned, enemy.stun_dmg_multiplier, stun_bonus)
        crit = crit_mult(panel.crit_rate, panel.crit_dmg)

        direct = _direct_damage(
            actor=actor,
            mv=action.mv,
            crit=crit,
            defence=defence,
            resistance=resistance,
            stun_factor=stun_factor,
            sheer_bonus=sheer_bonus,
            lac_extra=lac_extra,
            sharp=sharp,
            params=params,
        )

        anomaly_damage = 0.0
        disorder_damage = 0.0
        if action.buildup > 0.0:
            bar = anomaly_bar_for(actor, element).value
            spec = ANOMALY_BARS[bar]
            gain = action.buildup * _buildup_gain(panel.anomaly_mastery, enemy, params)
            gauges[bar] += gain
            while gauges[bar] >= _threshold(spec.base_gauge, enemy, triggers[bar]):
                gauges[bar] -= _threshold(spec.base_gauge, enemy, triggers[bar])
                anomaly_damage += _anomaly_damage(
                    actor=actor,
                    bar=bar,
                    mv=spec.base_mv,
                    enemy=enemy,
                    def_red=def_red,
                    res_ignore=res_ignore,
                    stun_factor=stun_factor,
                    anomaly_bonus=anomaly_bonus,
                    params=params,
                )
                anomaly_count += 1
                if active is not None and active[0] != bar:
                    replaced_code, replaced_start = active
                    replaced = ANOMALY_BARS[replaced_code]
                    gauges[replaced_code] = 0.0
                    remaining = max(0.0, replaced.base_duration_sec - (t - replaced_start))
                    if t - last_disorder_sec >= params.disorder_icd_sec:
                        disorder_damage += _anomaly_damage(
                            actor=actor,
                            bar=active[0],
                            mv=disorder_mult(active[0], remaining),
                            enemy=enemy,
                            def_red=def_red,
                            res_ignore=res_ignore,
                            stun_factor=stun_factor,
                            anomaly_bonus=disorder_bonus,
                            params=params,
                        )
                        disorder_count += 1
                        last_disorder_sec = t
                    else:
                        warnings.append(f"{t:.2f}s 紊乱落在内置 CD 内，本次不结算")
                triggers[bar] += 1
                active = (bar, t)

        if not stunned and action.daze > 0.0:
            daze += panel.impact * action.daze * (1.0 + daze_bonus)
            if daze >= enemy.daze_threshold:
                daze = 0.0
                stun_left = enemy.stun_duration_sec
                stun_count += 1
                if first_stun is None:
                    first_stun = t

        # 回能是被动的：三名角色都在涨，不只是当前出手的那位（02 §8）
        for position, member in enumerate(actors):
            energy[position] += member.panel.energy_regen * action.duration_sec
        energy[actor.index] += action.energy_gain - action.energy_cost
        energy[actor.index] = max(0.0, energy[actor.index])
        decibel = min(DECIBEL_CAP, decibel + action.decibel_gain)
        if action.tag is SkillTag.ULTIMATE:
            ult_count += 1
            if decibel + 1e-9 < ULTIMATE_COST:
                warnings.append(
                    f"{t:.2f}s 终结技喧响不足（{decibel:.0f}/{ULTIMATE_COST:.0f}），按缺口记录"
                )
            decibel = max(0.0, decibel - ULTIMATE_COST)
        assist_points += action.assist_points_delta

        total = direct + anomaly_damage + disorder_damage
        outcomes.append(
            ActionOutcome(
                index=index,
                move_id=action.move_id,
                actor_id=actor.agent.agent_id,
                tag=action.tag,
                start_sec=t,
                duration_sec=action.duration_sec,
                element=element,
                stunned=stunned,
                direct_dmg=direct,
                anomaly_dmg=anomaly_damage,
                disorder_dmg=disorder_damage,
                total_dmg=total,
                daze_after=daze,
                stun_count_after=stun_count,
            )
        )

        t += action.duration_sec
        if stun_left > 0.0:
            stun_left = max(0.0, stun_left - action.duration_sec)
            if stun_left == 0.0:
                daze = 0.0

    if assist_points < -0.6:
        warnings.append(
            f"支援点净值 {assist_points:.2f} < -0.6，下一轮起红光无法招架（02 §8）"
        )

    # 邦布连携：每循环一次，时刻取中点（不建模动作时长）；不吃暴击/失衡/锐利（02 §9.3）
    bangboo_dmg = 0.0
    if bangboo is not None and bangboo.chain_mv > 0.0:
        bangboo_dmg = _bangboo_chain_damage(
            actors=actors,
            bangboo=bangboo,
            enemy=enemy,
            def_red=def_red,
            res_ignore=res_ignore,
        )

    # 连携是一次直伤：计入 direct_sum，因此 direct_share + anomaly_share ≡ 1 仍然成立
    direct_sum = sum(item.direct_dmg for item in outcomes) + bangboo_dmg
    anomaly_sum = sum(item.anomaly_dmg for item in outcomes)
    disorder_sum = sum(item.disorder_dmg for item in outcomes)
    return RunResult(
        cycle_sec=t + dead_time,
        total_dmg=direct_sum + anomaly_sum + disorder_sum,
        direct_dmg=direct_sum,
        anomaly_dmg=anomaly_sum,
        disorder_dmg=disorder_sum,
        first_stun_sec=first_stun,
        stun_count=stun_count,
        anomaly_count=anomaly_count,
        disorder_count=disorder_count,
        actions=tuple(outcomes),
        energy_end=(energy[0], energy[1], energy[2]),
        decibel_end=decibel,
        assist_points_end=assist_points,
        warnings=tuple(warnings),
        dead_time_sec=dead_time,
        ult_count=ult_count,
        bangboo_dmg=bangboo_dmg,
    )


#: 旧估算路径的线性常数（02 §6.1：参考仓与 MIT 仓都保留 AM/115 作为对照）
LINEAR_BUILDUP_PIVOT: Final = 115.0


def _buildup_gain(mastery: float, enemy: EnemyEnv, params: SimParams) -> float:
    """积蓄倍率：默认幂律，E8 里切换成线性近似做对照。"""
    if params.buildup_model == "linear":
        return mastery / LINEAR_BUILDUP_PIVOT
    return buildup_factor(
        mastery,
        enemy.anom_threshold_scale,
        0.0,
        mastery_exp=params.buildup_mastery_exp,
        bonus_exp=params.buildup_bonus_exp,
    )


def _threshold(base_gauge: float, enemy: EnemyEnv, triggers: int) -> float:
    """触发阈值 = 基础积蓄 × (1 + growth)^已触发次数（02 §6.1）。"""
    return buildup_threshold(base_gauge, enemy.buildup_resist_growth, triggers)


def _direct_damage(
    *,
    actor: Actor,
    mv: float,
    crit: float,
    defence: float,
    resistance: float,
    stun_factor: float,
    sheer_bonus: float,
    lac_extra: float,
    sharp: float,
    params: SimParams,
) -> float:
    """按职业选择直伤路径：普通 / 命破（跳防御）/ 锋御（局内防御 + 二次撕裂）。"""
    panel = actor.panel
    if actor.agent.is_rupture:
        return sheer_dmg(
            panel.sheer_force, mv, crit, panel.dmg_bonus, resistance, 0.0, stun_factor
        ) * (1.0 + sheer_bonus)
    if actor.agent.is_armorer:
        lac_base = (
            params.armorer_lac_base
            if params.armorer_lac_base is not None
            else actor.agent.lac_dmg_base
        )
        rend = armorer_mult(panel.crit_rate, lac_base + lac_extra)
        return armorer_dmg(
            panel.def_panel, rend, panel.dmg_bonus, sharp, defence, resistance, 0.0, stun_factor
        )
    return direct_dmg(
        panel.atk_panel, mv, crit, panel.dmg_bonus, defence, resistance, 0.0, stun_factor
    )


def _anomaly_damage(
    *,
    actor: Actor,
    bar: str,
    mv: float,
    enemy: EnemyEnv,
    def_red: float,
    res_ignore: float,
    stun_factor: float,
    anomaly_bonus: float,
    params: SimParams,
) -> float:
    """一次异常/紊乱结算。``bar`` 决定吃哪条属性的抗性（02 §6.2、§7.1）。"""
    panel = actor.panel
    eff_def = effective_def(enemy.enemy_def, def_red, panel.pen_ratio, panel.pen_flat)
    return anomaly_per_proc(
        atk=panel.atk_panel,
        mv=mv,
        ap=panel.anomaly_proficiency,
        level_mult=params.anomaly_level_mult,
        dmg_bonus=panel.dmg_bonus,
        anomaly_buff=anomaly_bonus,
        refringe=1.0,
        def_m=def_mult(LEVEL_COEFF_LV60, eff_def),
        res_m=res_mult(enemy.res.get(BAR_ELEMENT[bar], 0.0), res_ignore),
        dmg_taken=0.0,
        stun=stun_factor,
        anomaly_crit=1.0,
    )