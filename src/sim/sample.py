"""样本生成：底稿 → 三种 5 号盘 × 扰动档位 → SampleRow（01 §4.5、§7、§8）。

一个「底稿」= 队伍配置档（含邦布）+ 其余五件盘 + 环境 + 排轴；只换 5 号盘与扰动档位。
标签（best_slot5 / dps_gap_vs_best）在**同一扰动档位内**比较三种盘得到，
所以单跑一条配装是产不出合法标签的——这是 01 §9 那条验收的由来。

扰动必须同时进特征与标签（01 §7）：

- 轴损（受击/闪避）→ `dead_time_sec` 追加进 `cycle_sec`，DPS 随之下降；
- Buff 覆盖率 → 缩放队伍增益基线，面板的 `dmg_bonus` / `atk_pct` 与成交量一起变。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.schema import (
    AgentProfile,
    DiscSlot,
    Element,
    EnemyEnv,
    Loadout,
    Perturbation,
    Provenance,
    RotationDef,
    SampleFeatures,
    SampleLabels,
    SampleRow,
    Scenario,
    SimParams,
    DEFAULT_SIM_PARAMS,
    SlotMain,
    StageEnv,
    TabularSample,
    TeamBuff,
    TeamComp,
)

from .panel import Panel, build_actors
from .timeline import RunResult, run_rotation

#: 5 号盘三选一（属伤 / 穿透率 / 攻击%；命破队额外 HP% 见 03 §10）
DISC5_CHOICES: tuple[SlotMain, ...] = (SlotMain.ELEM, SlotMain.PEN, SlotMain.ATK_PCT)

#: 5 号盘主词条的参考取值（zzz-dmg-calculator@ff2c063 DISC_MAIN_LONG_ZH）
DISC5_MAIN_VALUE: dict[SlotMain, float] = {
    SlotMain.ELEM: 0.30,
    SlotMain.PEN: 0.24,
    SlotMain.ATK_PCT: 0.30,
}

DATA_SOURCE_COMMIT = "zzz-dmg-calculator@ff2c063+ZZZ_DMG_OPT@819b972"
SIM_VERSION = "0.1.0"


class BaseRecipe(BaseModel):
    """底稿：一次对照实验的全部不变量（不含 5 号盘与扰动）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    team: TeamComp
    agents: tuple[AgentProfile, AgentProfile, AgentProfile]
    loadouts: tuple[Loadout, Loadout, Loadout]
    enemy: EnemyEnv
    rotation: RotationDef
    stage: StageEnv = Field(default_factory=StageEnv)
    buff: TeamBuff = Field(default_factory=TeamBuff)
    seed: int = Field(default=20261205, ge=0)

    @model_validator(mode="after")
    def _check_members(self) -> BaseRecipe:
        ids = tuple(agent.agent_id for agent in self.agents)
        if ids != self.team.members:
            raise ValueError(f"角色顺序 {ids} 与队伍成员 {self.team.members} 不一致")
        if self.rotation.team_id != self.team.team_id:
            raise ValueError(f"排轴属于 {self.rotation.team_id}，与队伍 {self.team.team_id} 不符")
        return self

    @property
    def base_recipe_id(self) -> str:
        """底稿指纹：队伍配置档/环境/排轴/其余五件盘。**不含** 5 号盘与扰动（同组）。

        `team_config_id` 含邦布（`t_miyabi#b_sharkboo` / `t_miyabi#none`），
        所以「带邦布」与「不带」是两个不同的底稿，划分时不会被并成一组。
        """
        parts = [
            self.team.team_config_id,
            self.team.carry_id,
            self.rotation.rotation_id,
            self.enemy.enemy_id,
            f"{self.enemy.enemy_def:.3f}",
            f"{self.enemy.daze_threshold:.1f}",
            f"{self.enemy.stun_duration_sec:.1f}",
            self.enemy.weather_id,
            str(self.seed),
        ]
        for loadout in self.loadouts:
            parts.append(loadout.agent_id)
            for disc in loadout.discs:
                if disc.slot == 5:
                    continue
                parts.append(f"{disc.slot}{disc.set_id}{disc.main_stat.value}{disc.main_value:.4f}")
        digits = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()
        return f"br_{digits[:16]}"


def loadout_id(loadout: Loadout) -> str:
    """配装指纹：6 件盘 + 音擎，只由内容决定。"""
    parts = [loadout.agent_id]
    for disc in loadout.discs:
        subs = ",".join(f"{key.value}={value:.4f}" for key, value in sorted(disc.subs.items()))
        parts.append(
            f"{disc.slot}:{disc.set_id}:{disc.main_stat.value}:{disc.main_value:.4f}:{subs}"
        )
    if loadout.engine is not None:
        parts.append(f"engine:{loadout.engine.engine_id}:{loadout.engine.refinement}")
    digits = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()
    return f"lo_{digits[:16]}"


def make_sample_id(
    *,
    team_config_id: str,
    loadout: Loadout,
    enemy_id: str,
    disc5_choice: SlotMain,
    perturbation_id: str = "p0",
) -> str:
    """主键 = hash(team_config_id, loadout_id, enemy_env_id, disc5_choice, perturbation_id)。

    两个约束都在这里：

    - 扰动档位必须进主键：同一配装在不同扰动下是两条不同的样本；
    - 队伍配置档（含邦布）必须进主键：带邦布与不带邦布的配装完全相同，
      只用 `team_id` 会把它们撞成同一个 id（02 §9.1）。
    """
    raw = "|".join(
        [team_config_id, loadout_id(loadout), enemy_id, disc5_choice.value, perturbation_id]
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


def with_slot5(loadout: Loadout, choice: SlotMain, value: float) -> Loadout:
    """只替换 5 号盘的主词条，其余五件逐字段不动。"""
    discs = tuple(
        DiscSlot(
            slot=disc.slot,
            set_id=disc.set_id,
            main_stat=choice,
            main_value=value,
            subs=disc.subs,
        )
        if disc.slot == 5
        else disc
        for disc in loadout.discs
    )
    return Loadout(
        agent_id=loadout.agent_id,
        engine=loadout.engine,
        discs=discs,
        disc_auto=loadout.disc_auto,
        sub_auto=loadout.sub_auto,
        sub_alloc_mode=loadout.sub_alloc_mode,
    )


def buff_uptime(perturbation: Perturbation) -> float:
    """队伍增益的平均覆盖率；没有登记覆盖率时视为 100%。"""
    if not perturbation.buff_uptime:
        return 1.0
    return sum(perturbation.buff_uptime.values()) / len(perturbation.buff_uptime)


def scale_buff(buff: TeamBuff, perturbation: Perturbation) -> TeamBuff:
    """按覆盖率缩放增益基线：覆盖率掉了，特征（面板）与标签一起掉。"""
    uptime = buff_uptime(perturbation)
    if uptime >= 1.0:
        return buff
    return TeamBuff(
        dmg_bonus=buff.dmg_bonus * uptime,
        atk_pct=buff.atk_pct * uptime,
        source=buff.source,
    )


@dataclass(frozen=True)
class _VariantRun:
    """同一扰动档位下的一种 5 号盘跑完后的全部结果。"""

    perturbation: Perturbation
    choice: SlotMain
    loadout: Loadout
    panel: Panel
    element: Element
    dps: float
    result: RunResult


def build_sample_rows(
    recipe: BaseRecipe,
    perturbations: tuple[Perturbation, ...] = (Perturbation(),),
    params: SimParams = DEFAULT_SIM_PARAMS,
) -> tuple[SampleRow, ...]:
    """同一底稿跑「三种 5 号盘 × N 个扰动档位」，每个档位内比较出 best_slot5。"""
    carry = recipe.team.carry_id
    runs: list[_VariantRun] = []
    for perturbation in perturbations:
        buff = scale_buff(recipe.buff, perturbation)
        for choice in DISC5_CHOICES:
            loadouts = tuple(
                with_slot5(loadout, choice, DISC5_MAIN_VALUE[choice])
                if loadout.agent_id == carry
                else loadout
                for loadout in recipe.loadouts
            )
            actors = build_actors(
                team_members=recipe.team.members,
                agents=recipe.agents,
                loadouts=loadouts,
                stage=recipe.stage,
                buff=buff,
                bangboo=recipe.team.bangboo,
            )
            result = run_rotation(
                team=recipe.team,
                actors=actors,
                enemy=recipe.enemy,
                rotation=recipe.rotation,
                stage=recipe.stage,
                perturbation=perturbation,
                params=params,
            )
            carry_actor = next(actor for actor in actors if actor.agent.agent_id == carry)
            runs.append(
                _VariantRun(
                    perturbation=perturbation,
                    choice=choice,
                    loadout=loadouts[recipe.team.members.index(carry)],
                    panel=carry_actor.panel,
                    element=carry_actor.effective_element,
                    dps=result.total_dmg / result.cycle_sec,
                    result=result,
                )
            )

    rows: list[SampleRow] = []
    for perturbation in perturbations:
        group = [
            run
            for run in runs
            if run.perturbation.perturbation_id == perturbation.perturbation_id
        ]
        best_dps = max(run.dps for run in group)
        best_choice = next(run.choice for run in group if run.dps == best_dps)
        for run in group:
            total = run.result.total_dmg
            if total <= 0.0:
                raise ValueError(f"5 号盘 {run.choice.value} 的循环总伤为 0，先检查排轴的 mv")
            features = _features(
                panel=run.panel,
                element=run.element,
                enemy=recipe.enemy,
                stage=recipe.stage,
                result=run.result,
                perturbation=perturbation,
                carry=carry,
                bangboo_id=(
                    recipe.team.bangboo.bangboo_id
                    if recipe.team.bangboo is not None
                    else ""
                ),
            )
            labels = SampleLabels(
                cycle_dps=run.dps,
                cycle_sec=run.result.cycle_sec,
                first_stun_sec=run.result.first_stun_sec,
                direct_share=run.result.direct_dmg / total,
                anomaly_share=(run.result.anomaly_dmg + run.result.disorder_dmg) / total,
                best_slot5=best_choice,
                dps_gap_vs_best=(best_dps - run.dps) / best_dps,
            )
            rows.append(
                SampleRow(
                    sample_id=make_sample_id(
                        team_config_id=recipe.team.team_config_id,
                        loadout=run.loadout,
                        enemy_id=recipe.enemy.enemy_id,
                        disc5_choice=run.choice,
                        perturbation_id=perturbation.perturbation_id,
                    ),
                    base_recipe_id=recipe.base_recipe_id,
                    scenario=Scenario(
                        scenario_id=(
                            f"{recipe.base_recipe_id}"
                            f"|{run.choice.value}|{perturbation.perturbation_id}"
                        ),
                        team=recipe.team,
                        enemy=recipe.enemy,
                        stage=recipe.stage,
                        disc5_choice=run.choice,
                        seed=recipe.seed,
                        perturbation=perturbation,
                    ),
                    features=features,
                    labels=labels,
                    provenance=Provenance(
                        source_commit=DATA_SOURCE_COMMIT,
                        sim_version=SIM_VERSION,
                        seed=recipe.seed,
                        schema_version=1,
                        generator="sim",
                    ),
                )
            )
    return tuple(rows)


def _features(
    *,
    panel: Panel,
    element: Element,
    enemy: EnemyEnv,
    stage: StageEnv,
    result: RunResult,
    perturbation: Perturbation,
    carry: str,
    bangboo_id: str = "",
) -> SampleFeatures:
    """只填 01 §6 白名单里的字段；标签类量一律不进。"""
    carry_sec = sum(
        action.duration_sec for action in result.actions if action.actor_id == carry
    )
    return SampleFeatures(
        atk_panel=panel.atk_panel,
        atk_pct=panel.atk_pct,
        crit_rate=panel.crit_rate,
        crit_dmg=panel.crit_dmg,
        pen_ratio=panel.pen_ratio,
        pen_flat=panel.pen_flat,
        dmg_bonus=panel.dmg_bonus,
        hp_panel=panel.hp_panel,
        anomaly_mastery=panel.anomaly_mastery,
        anomaly_proficiency=panel.anomaly_proficiency,
        impact=panel.impact,
        energy_regen=panel.energy_regen,
        sheer_force=panel.sheer_force,
        field_time_share_carry=carry_sec / result.cycle_sec,
        dead_time_sec=result.dead_time_sec,
        buff_uptime_mean=buff_uptime(perturbation),
        disorder_freq_per_cycle=float(result.disorder_count),
        ult_count=result.ult_count,
        effective_element=element,
        enemy_def=enemy.enemy_def,
        res=dict(enemy.res),
        daze_threshold=enemy.daze_threshold,
        stun_duration_sec=enemy.stun_duration_sec,
        weather_id=stage.weather.weather_id if stage.weather is not None else "",
        # 邦布来自**队伍配置**（02 §9.1），不是环境；不带邦布时落空串
        bangboo_id=bangboo_id,
    )

def to_tabular(row: SampleRow) -> TabularSample:
    """把仿真产出的 ``SampleRow`` 摊成样本表行，供建模/分析层复用同一套契约。"""
    return TabularSample(
        sample_id=row.sample_id,
        base_recipe_id=row.base_recipe_id,
        team_id=row.scenario.team.team_id,
        carry_id=row.scenario.team.carry_id,
        rotation_id=row.scenario.team.rotation_id,
        disc5_choice=row.scenario.disc5_choice,
        perturbation_id=row.scenario.perturbation.perturbation_id,
        features=row.features,
        labels=row.labels,
        source_commit=row.provenance.source_commit,
        sim_version=row.provenance.sim_version,
        seed=row.provenance.seed,
        schema_version=row.provenance.schema_version,
        generator=row.provenance.generator,
    )