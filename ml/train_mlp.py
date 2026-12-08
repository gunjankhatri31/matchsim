"""Train a small MLP on one FI-2010 fold and report test metrics.

Run from the matchsim folder:
    python ml/train_mlp.py --fold 1 --horizon 10
"""
import argparse
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import classification_report, f1_score
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "fi-2010" / "processed"
MODELS_DIR = ROOT / "models"
CLASS_NAMES = ["class 0", "stationary", "class 2"]  # see note below


def make_model(n_in, n_out=3):
    return nn.Sequential(
        nn.Linear(n_in, 128), nn.ReLU(), nn.Dropout(0.2),
        nn.Linear(128, 64), nn.ReLU(), nn.Dropout(0.2),
        nn.Linear(64, n_out),
    )


def predict(model, X, batch_size=4096):
    model.eval()
    outputs = []
    with torch.no_grad():
        for i in range(0, len(X), batch_size):
            outputs.append(model(X[i:i + batch_size]).argmax(dim=1))
    return torch.cat(outputs).numpy()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fold", type=int, default=1)
    parser.add_argument("--horizon", type=int, default=10)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--patience", type=int, default=5)
    args = parser.parse_args()

    torch.manual_seed(0)
    np.random.seed(0)

    run_dir = PROCESSED_DIR / f"fold{args.fold}_h{args.horizon}"
    data = np.load(run_dir / "data.npz")
    X_all, y_all = data["X_train"], data["y_train"]
    X_test, y_test = data["X_test"], data["y_test"]

    # Validation = last 20% of the training data, as in the FI-2010 papers.
    split = int(len(X_all) * 0.8)
    X_train, y_train = X_all[:split], y_all[:split]
    X_val, y_val = X_all[split:], y_all[split:]

    # Weight the loss so the rarer classes count as much as the common one.
    counts = np.bincount(y_train, minlength=3)
    class_weights = torch.tensor(len(y_train) / (3 * counts), dtype=torch.float32)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights)

    loader = DataLoader(
        TensorDataset(torch.tensor(X_train), torch.tensor(y_train)),
        batch_size=256, shuffle=True,
    )
    model = make_model(X_train.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

    best_f1, best_state, bad_epochs = -1.0, None, 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        for xb, yb in loader:
            optimizer.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            optimizer.step()

        val_pred = predict(model, torch.tensor(X_val))
        val_f1 = f1_score(y_val, val_pred, average="macro")
        print(f"epoch {epoch:2d}  val macro-F1 {val_f1:.4f}")

        if val_f1 > best_f1:
            best_f1, bad_epochs = val_f1, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            bad_epochs += 1
            if bad_epochs >= args.patience:
                print("Early stopping.")
                break

    model.load_state_dict(best_state)
    test_pred = predict(model, torch.tensor(X_test))
    accuracy = np.mean(test_pred == y_test)
    macro_f1 = f1_score(y_test, test_pred, average="macro")

    print("\nTest results (best validation epoch):")
    print(f"accuracy {accuracy:.4f}  macro-F1 {macro_f1:.4f}")
    print(classification_report(y_test, test_pred, target_names=CLASS_NAMES, digits=3))

    MODELS_DIR.mkdir(exist_ok=True)
    out_path = MODELS_DIR / f"mlp_fold{args.fold}_h{args.horizon}.pt"
    torch.save(best_state, out_path)
    print(f"Model saved to {out_path}")


if __name__ == "__main__":
    main()