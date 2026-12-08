"""Prepare one FI-2010 fold (features and labels) as NumPy arrays.

Run from the matchsim folder:
    python ml\prepare_fi2010.py --fold 1 --horizon 10
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "fi-2010" / "raw"
PROCESSED_DIR = ROOT / "data" / "fi-2010" / "processed"

N_FEATURES = 144
N_ROWS = 149  # 144 features + 5 label rows
# Label rows for each prediction horizon (in events).
# Check the README in the zip if the label counts below look wrong.
HORIZON_ROW = {10: 144, 20: 145, 30: 146, 50: 147, 100: 148}


def find_file(name):
    matches = list(RAW_DIR.rglob(name))
    if not matches:
        raise FileNotFoundError(f"{name} not found under {RAW_DIR}")
    return matches[0]


def load(path):
    m = pd.read_csv(path, sep=r"\s+", header=None).to_numpy(dtype=np.float32)
    # Files store features as rows. Transpose so each row is one sample.
    if m.shape[0] == N_ROWS:
        m = m.T
    if m.shape[1] != N_ROWS:
        raise ValueError(f"{path.name}: expected {N_ROWS} values per sample, got {m.shape}")
    return m


def split(m, horizon):
    X = m[:, :N_FEATURES]
    y = m[:, HORIZON_ROW[horizon]].astype(np.int64) - 1  # labels 1, 2, 3 -> 0, 1, 2
    return X, y


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fold", type=int, default=1, choices=range(1, 10))
    parser.add_argument("--horizon", type=int, default=10, choices=sorted(HORIZON_ROW))
    args = parser.parse_args()

    train_file = find_file(f"Train_Dst_NoAuction_ZScore_CF_{args.fold}.txt")
    test_file = find_file(f"Test_Dst_NoAuction_ZScore_CF_{args.fold}.txt")

    X_train, y_train = split(load(train_file), args.horizon)
    X_test, y_test = split(load(test_file), args.horizon)

    out = PROCESSED_DIR / f"fold{args.fold}_h{args.horizon}"
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / "data.npz", X_train=X_train, y_train=y_train, X_test=X_test, y_test=y_test)

    print(f"Saved to {out}")
    print(f"Train: X {X_train.shape}, label counts {np.bincount(y_train)}")
    print(f"Test:  X {X_test.shape}, label counts {np.bincount(y_test)}")


if __name__ == "__main__":
    main()