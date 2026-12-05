"""纯函数伤害引擎。

本包不读取任何文件、不 import `_refs/`、不持有全局状态；
所有函数输入标量或不可变模型，输出标量。
"""

from __future__ import annotations

from .anomaly import (
    abloom_mult,
    anomaly_crit_mult,
    anomaly_per_proc,
    buildup_factor,
    buildup_threshold,
)
from .armorer import armorer_dmg, armorer_mult, combat_def
from .crit import crit_mult
from .defense import def_mult, effective_def, res_mult
from .direct import atk_panel, daze_hits, direct_dmg, stun_mult
from .disorder import disorder_mult, polarity_mult, remaining_ticks
from .sheer import sheer_dmg, sheer_force

__all__ = [
    "abloom_mult",
    "anomaly_crit_mult",
    "anomaly_per_proc",
    "armorer_dmg",
    "armorer_mult",
    "atk_panel",
    "buildup_factor",
    "buildup_threshold",
    "combat_def",
    "crit_mult",
    "daze_hits",
    "def_mult",
    "direct_dmg",
    "disorder_mult",
    "effective_def",
    "polarity_mult",
    "remaining_ticks",
    "res_mult",
    "sheer_dmg",
    "sheer_force",
    "stun_mult",
]