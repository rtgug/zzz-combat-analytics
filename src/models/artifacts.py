"""模型产物的存取：权重 + 标准化参数 + 词表，一个文件带走（03 §13 的可复算要求）。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

from src.schema import TabularSample

from .bpnn import TrainedBPNN, predict_bpnn
from .data import Vocabulary, apply_standardization, build_design


@dataclass(frozen=True)
class ModelArtifact:
    """推理需要的最小状态：网络权重、特征标准化参数、类别词表。"""

    trained: TrainedBPNN
    mean: np.ndarray
    std: np.ndarray
    vocabulary: Vocabulary
    feature_names: tuple[str, ...]


def save_artifact(path: Path | str, artifact: ModelArtifact) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state": artifact.trained.state,
            "hidden": artifact.trained.hidden,
            "y_mean": artifact.trained.y_mean,
            "y_std": artifact.trained.y_std,
            "mean": artifact.mean,
            "std": artifact.std,
            "teams": artifact.vocabulary.teams,
            "elements": artifact.vocabulary.elements,
            "bangboos": artifact.vocabulary.bangboos,
            "feature_names": artifact.feature_names,
        },
        target,
    )
    return target


def load_artifact(path: Path | str) -> ModelArtifact:
    payload = torch.load(Path(path), weights_only=False)
    return ModelArtifact(
        trained=TrainedBPNN(
            state=payload["state"],
            hidden=tuple(int(size) for size in payload["hidden"]),
            y_mean=float(payload["y_mean"]),
            y_std=float(payload["y_std"]),
            best_val_mse=0.0,
            epochs_run=0,
            history=(),
        ),
        mean=np.asarray(payload["mean"], dtype=np.float64),
        std=np.asarray(payload["std"], dtype=np.float64),
        vocabulary=Vocabulary(
            teams=tuple(payload["teams"]),
            elements=tuple(payload["elements"]),
            bangboos=tuple(payload["bangboos"]),
        ),
        feature_names=tuple(payload["feature_names"]),
    )


def predict_samples(artifact: ModelArtifact, samples: tuple[TabularSample, ...]) -> np.ndarray:
    """按训练时的词表与标准化参数预测 DPS，列顺序不会错位。"""
    design = build_design(samples, artifact.vocabulary)
    if design.feature_names != artifact.feature_names:
        raise ValueError("特征列与训练时不一致，检查白名单或词表")
    normalized = apply_standardization(design.X, artifact.mean, artifact.std)
    return predict_bpnn(artifact.trained, normalized)