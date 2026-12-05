F7 分组置换重要性：按 03 §3.2 的四组输入特征整组打乱（组内相关性保留）；「队伍」组含 team_/element_/bangboo_ 三类 one-hot（邦布属于队伍配置档），看哪一组信息最不可替代；做法与 group-SHAP 近似，免去 shap/numba 依赖。数据来源：outputs/metrics/e5_group_importance.json。
