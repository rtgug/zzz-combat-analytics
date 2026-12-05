"""M1：BPNN（2 隐层 64→32，ReLU，Adam，MSE）——对应 03 §5–§6。

目标量先标准化（DPS 量级 1e3–1e4，直接 MSE 会把梯度压扁），预测时再还原。
固定种子、CPU、float64：小样本（约 3.8k 行）不需要 GPU。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import torch
from pydantic import BaseModel, ConfigDict, Field
from torch import nn

#: 小样本（约 2.6k 行、batch 64）上多线程只会争用；单线程更快也更确定
torch.set_num_threads(1)


class BPNNConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    #: 隐层宽度序列；(64, 32) 即 03 §5 的 M1，(64,) / (64, 32, 16) 是 M5 的 1 层 / 3 层对照
    hidden: tuple[int, ...] = (64, 32)
    optimizer: Literal["adam", "sgd"] = "adam"
    lr: float = Field(default=1e-3, gt=0.0)
    batch: int = Field(default=64, gt=0)
    max_epochs: int = Field(default=300, gt=0)
    patience: int = Field(default=30, gt=0)
    weight_decay: float = Field(default=1e-4, ge=0.0)
    seed: int = Field(default=0, ge=0)


@dataclass(frozen=True)
class TrainedBPNN:
    state: dict[str, torch.Tensor]
    hidden: tuple[int, ...]
    y_mean: float
    y_std: float
    best_val_mse: float
    epochs_run: int
    history: tuple[float, ...]
    train_history: tuple[float, ...] = ()


def _build_network(n_features: int, hidden: tuple[int, ...]) -> nn.Sequential:
    layers: list[nn.Module] = []
    width = n_features
    for size in hidden:
        layers.append(nn.Linear(width, size, dtype=torch.float64))
        layers.append(nn.ReLU())
        width = size
    layers.append(nn.Linear(width, 1, dtype=torch.float64))
    return nn.Sequential(*layers)


def train_bpnn(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    config: BPNNConfig,
) -> TrainedBPNN:
    """训练到验证集早停；返回最好一轮的权重与历史。"""
    torch.manual_seed(config.seed)
    network = _build_network(X_train.shape[1], config.hidden)
    if config.optimizer == "sgd":
        optimizer = torch.optim.SGD(
            network.parameters(), lr=config.lr, momentum=0.9, weight_decay=config.weight_decay
        )
    else:
        optimizer = torch.optim.Adam(
            network.parameters(), lr=config.lr, weight_decay=config.weight_decay
        )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=config.max_epochs)
    loss_fn = nn.MSELoss()

    y_mean = float(y_train.mean())
    y_std = float(y_train.std()) or 1.0
    x_train = torch.as_tensor(X_train, dtype=torch.float64)
    t_train = torch.as_tensor((y_train - y_mean) / y_std, dtype=torch.float64).view(-1, 1)
    x_val = torch.as_tensor(X_val, dtype=torch.float64)
    t_val = torch.as_tensor((y_val - y_mean) / y_std, dtype=torch.float64).view(-1, 1)

    generator = torch.Generator().manual_seed(config.seed)
    best_state = {name: value.detach().clone() for name, value in network.state_dict().items()}
    best_val = float("inf")
    best_epoch = 0
    history: list[float] = []
    train_history: list[float] = []
    stale = 0

    for epoch in range(1, config.max_epochs + 1):
        network.train()
        order = torch.randperm(x_train.shape[0], generator=generator)
        batch_losses: list[float] = []
        for start in range(0, x_train.shape[0], config.batch):
            batch = order[start : start + config.batch]
            optimizer.zero_grad()
            loss = loss_fn(network(x_train[batch]), t_train[batch])
            loss.backward()
            optimizer.step()
            batch_losses.append(float(loss.detach()))
        scheduler.step()
        train_history.append(float(np.mean(batch_losses)))

        network.eval()
        with torch.no_grad():
            val_loss = float(loss_fn(network(x_val), t_val))
        history.append(val_loss)
        if val_loss < best_val - 1e-12:
            best_val = val_loss
            best_epoch = epoch
            best_state = {
                name: value.detach().clone() for name, value in network.state_dict().items()
            }
            stale = 0
        else:
            stale += 1
            if stale >= config.patience:
                break

    return TrainedBPNN(
        state=best_state,
        hidden=config.hidden,
        y_mean=y_mean,
        y_std=y_std,
        best_val_mse=best_val,
        epochs_run=best_epoch,
        history=tuple(history),
        train_history=tuple(train_history),
    )


def predict_bpnn(model: TrainedBPNN, X: np.ndarray) -> np.ndarray:
    network = _build_network(X.shape[1], model.hidden)
    network.load_state_dict(model.state)
    network.eval()
    with torch.no_grad():
        output = network(torch.as_tensor(X, dtype=torch.float64)).view(-1)
    return output.numpy() * model.y_std + model.y_mean