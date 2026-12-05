"""M2：多头 BPNN（共享主干 + 三个输出头），对应 03 §5。

三个头：`cycle_dps`（回归）、`first_stun_sec`（回归，未触发记 NaN 并做掩码）、`direct_share`（回归）。
损失 = w1·MSE(dps) + w2·maskedMSE(stun) + w3·MSE(share) + 权重衰减；默认 w=(1.0, 0.3, 0.5)。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch
from pydantic import BaseModel, ConfigDict, Field
from torch import nn

#: 与 bpnn.py 一致：小样本单线程更快
torch.set_num_threads(1)


class MultiTaskConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    hidden: tuple[int, ...] = (64, 32)
    lr: float = Field(default=1e-3, gt=0.0)
    batch: int = Field(default=64, gt=0)
    max_epochs: int = Field(default=300, gt=0)
    patience: int = Field(default=30, gt=0)
    weight_decay: float = Field(default=1e-4, ge=0.0)
    weights: tuple[float, float, float] = (1.0, 0.3, 0.5)
    seed: int = Field(default=0, ge=0)


@dataclass(frozen=True)
class TrainedMultiTask:
    state: dict[str, torch.Tensor]
    hidden: tuple[int, ...]
    #: 每个头的 (mean, std)，预测时还原
    stats: tuple[tuple[float, float], ...]
    best_val: float
    epochs_run: int
    val_history: tuple[float, ...]
    train_history: tuple[float, ...]
    stun_rate: float


class _MultiHeadNet(nn.Module):
    def __init__(self, n_features: int, hidden: tuple[int, ...]) -> None:
        super().__init__()
        layers: list[nn.Module] = []
        width = n_features
        for size in hidden:
            layers.append(nn.Linear(width, size, dtype=torch.float64))
            layers.append(nn.ReLU())
            width = size
        self.trunk = nn.Sequential(*layers)
        self.heads = nn.ModuleList(
            [nn.Linear(width, 1, dtype=torch.float64) for _ in range(3)]
        )

    def forward(self, x: torch.Tensor) -> list[torch.Tensor]:
        shared = self.trunk(x)
        return [head(shared) for head in self.heads]


def _standardize(targets: np.ndarray, mask: np.ndarray) -> tuple[np.ndarray, float, float]:
    valid = targets[mask]
    mean = float(valid.mean()) if valid.size else 0.0
    std = float(valid.std()) if valid.size and valid.std() > 0 else 1.0
    return (targets - mean) / std, mean, std


def train_multitask(
    X_train: np.ndarray,
    y_train: np.ndarray,
    mask_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    mask_val: np.ndarray,
    config: MultiTaskConfig,
) -> TrainedMultiTask:
    """``y_*`` 形状是 (n, 3)：dps / first_stun_sec / direct_share；stun 未触发处填 0 并用 mask 屏蔽。"""
    torch.manual_seed(config.seed)
    network = _MultiHeadNet(X_train.shape[1], config.hidden)
    optimizer = torch.optim.Adam(
        network.parameters(), lr=config.lr, weight_decay=config.weight_decay
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=config.max_epochs)
    loss_fn = nn.MSELoss(reduction="none")

    triplets = [
        _standardize(y_train[:, index], np.ones_like(mask_train, dtype=bool))
        for index in range(3)
    ]
    scaled = [item[0] for item in triplets]
    stats = [(item[1], item[2]) for item in triplets]
    # 失衡头：只在「真实触发」的样本上拟合均值/标准差
    stun_scaled, stun_mean, stun_std = _standardize(y_train[:, 1], mask_train)
    scaled[1] = stun_scaled
    stats[1] = (stun_mean, stun_std)

    x_train = torch.as_tensor(X_train, dtype=torch.float64)
    t_train = torch.as_tensor(np.stack(scaled, axis=1), dtype=torch.float64)
    m_train = torch.as_tensor(mask_train.astype(np.float64), dtype=torch.float64)
    x_val = torch.as_tensor(X_val, dtype=torch.float64)
    val_scaled = np.stack(
        [(y_val[:, index] - stats[index][0]) / stats[index][1] for index in range(3)], axis=1
    )
    t_val = torch.as_tensor(val_scaled, dtype=torch.float64)
    m_val = torch.as_tensor(mask_val.astype(np.float64), dtype=torch.float64)

    w1, w2, w3 = config.weights
    generator = torch.Generator().manual_seed(config.seed)
    best_state = {name: value.detach().clone() for name, value in network.state_dict().items()}
    best_val = float("inf")
    best_epoch = 0
    stale = 0
    val_history: list[float] = []
    train_history: list[float] = []

    def batch_loss(inputs: torch.Tensor, targets: torch.Tensor, masks: torch.Tensor):
        outputs = network(inputs)
        dps = loss_fn(outputs[0].view(-1), targets[:, 0]).mean()
        stun_raw = loss_fn(outputs[1].view(-1), targets[:, 1])
        stun = (stun_raw * masks).sum() / masks.sum().clamp(min=1.0)
        share = loss_fn(outputs[2].view(-1), targets[:, 2]).mean()
        return w1 * dps + w2 * stun + w3 * share

    for epoch in range(1, config.max_epochs + 1):
        network.train()
        order = torch.randperm(x_train.shape[0], generator=generator)
        losses: list[float] = []
        for start in range(0, x_train.shape[0], config.batch):
            batch = order[start : start + config.batch]
            optimizer.zero_grad()
            loss = batch_loss(x_train[batch], t_train[batch], m_train[batch])
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach()))
        scheduler.step()
        train_history.append(float(np.mean(losses)))

        network.eval()
        with torch.no_grad():
            val_loss = float(batch_loss(x_val, t_val, m_val))
        val_history.append(val_loss)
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

    return TrainedMultiTask(
        state=best_state,
        hidden=config.hidden,
        stats=tuple(stats),
        best_val=best_val,
        epochs_run=best_epoch,
        val_history=tuple(val_history),
        train_history=tuple(train_history),
        stun_rate=float(mask_train.mean()),
    )


def predict_multitask(
    model: TrainedMultiTask, X: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    network = _MultiHeadNet(X.shape[1], model.hidden)
    network.load_state_dict(model.state)
    network.eval()
    with torch.no_grad():
        outputs = network(torch.as_tensor(X, dtype=torch.float64))
    restored = [
        outputs[index].view(-1).numpy() * model.stats[index][1] + model.stats[index][0]
        for index in range(3)
    ]
    return restored[0], restored[1], restored[2]