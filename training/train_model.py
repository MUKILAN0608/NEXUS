import os
import random
from typing import Dict

import numpy as np
import torch
from torch import nn
from torch.utils.data import random_split
from torch_geometric.loader import DataLoader
from utils.config import load_config
from utils.logger import get_logger
from models.gnn import TemporalGraphSAGE
from dataset.temporal import TemporalGraphDataset


class Trainer:
    def __init__(self, config: Dict):
        self.log = get_logger(self.__class__.__name__)
        self.config = config
        self.seed = int(config["model"].get("seed", 42))
        self.validation_split = float(config["model"].get("validation_split", 0.2))
        self.grad_clip_norm = float(config["model"].get("grad_clip_norm", 1.0))
        self._set_seed()
        self.dataset = TemporalGraphDataset(
            db_path=config["dataset"]["sqlite_path"],
            sequence_length=config["dataset"]["sequence_length"],
        )
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = TemporalGraphSAGE(
            in_channels=5,
            hidden_channels=config["model"]["hidden_channels"],
            num_layers=config["model"]["num_layers"],
            out_channels=5,
        ).to(self.device)
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=config["model"]["lr"])
        self.criterion = nn.MSELoss()
        self.checkpoint_path = config["model"]["checkpoint_path"]

    def _set_seed(self) -> None:
        random.seed(self.seed)
        np.random.seed(self.seed)
        torch.manual_seed(self.seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(self.seed)

    def _build_loaders(self):
        dataset_size = len(self.dataset)
        batch_size = self.config["model"]["batch_size"]
        if dataset_size < 2:
            return DataLoader(self.dataset, batch_size=batch_size, shuffle=True), None

        val_size = max(1, int(dataset_size * self.validation_split))
        train_size = dataset_size - val_size
        if train_size < 1:
            train_size, val_size = dataset_size, 0

        generator = torch.Generator().manual_seed(self.seed)
        if val_size == 0:
            train_dataset = self.dataset
            val_dataset = None
        else:
            train_dataset, val_dataset = random_split(self.dataset, [train_size, val_size], generator=generator)

        train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
        val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False) if val_dataset else None
        return train_loader, val_loader

    def _run_epoch(self, loader: DataLoader, training: bool) -> float:
        self.model.train(training)
        total_loss = 0.0
        total_graphs = 0

        for batch in loader:
            batch = batch.to(self.device)
            if training:
                self.optimizer.zero_grad()

            with torch.set_grad_enabled(training):
                out = self.model(batch.x, batch.edge_index, batch.batch)
                target = batch.target.view_as(out)
                loss = self.criterion(out, target)

            if training:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.grad_clip_norm)
                self.optimizer.step()

            batch_size = int(out.size(0))
            total_loss += loss.item() * batch_size
            total_graphs += batch_size

        return total_loss / max(total_graphs, 1)

    def _save_checkpoint(self, epoch: int, train_loss: float, val_loss: float = None) -> None:
        os.makedirs(os.path.dirname(self.checkpoint_path), exist_ok=True)
        checkpoint = {
            "model_state_dict": self.model.state_dict(),
            "epoch": epoch,
            "train_loss": train_loss,
            "val_loss": val_loss,
            "config": {
                "hidden_channels": self.config["model"]["hidden_channels"],
                "num_layers": self.config["model"]["num_layers"],
                "out_channels": 5,
                "seed": self.seed,
            },
        }
        torch.save(checkpoint, self.checkpoint_path)

    def train(self) -> bool:
        if len(self.dataset) == 0:
            self.log.error("No data available for training")
            return False

        self.log.info(
            "Starting training: samples=%d, device=%s, epochs=%d, batch_size=%d",
            len(self.dataset),
            self.device,
            self.config["model"]["epochs"],
            self.config["model"]["batch_size"],
        )

        train_loader, val_loader = self._build_loaders()
        best_loss = float("inf")
        best_epoch = 0

        for epoch in range(1, self.config["model"]["epochs"] + 1):
            train_loss = self._run_epoch(train_loader, training=True)
            val_loss = self._run_epoch(val_loader, training=False) if val_loader else None
            score = val_loss if val_loss is not None else train_loss

            if score < best_loss:
                best_loss = score
                best_epoch = epoch
                self._save_checkpoint(epoch, train_loss, val_loss)

            if val_loss is None:
                self.log.info("Epoch %d complete, train_loss=%.6f", epoch, train_loss)
            else:
                self.log.info("Epoch %d complete, train_loss=%.6f, val_loss=%.6f", epoch, train_loss, val_loss)

        self.log.info("Saved best checkpoint from epoch %d to %s", best_epoch, self.checkpoint_path)
        return True


def main() -> None:
    config = load_config("./config/default.yaml")
    trainer = Trainer(config)
    return 0 if trainer.train() else 1


if __name__ == "__main__":
    raise SystemExit(main())
