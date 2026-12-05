#!/usr/bin/env python3
"""Quick inspection script for the default raw sales dataset."""

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import pandas as pd  # noqa: E402

from analyzer.config import DEFAULT_DATA_FILE  # noqa: E402

df = pd.read_csv(DEFAULT_DATA_FILE, encoding="utf-8-sig")

print("===== FIRST 5 ROWS =====")
print(df.head())

print("===== LAST 5 ROWS =====")
print(df.tail())

print("===== DATASET SHAPE =====")
print(df.shape)

print("===== COLUMN NAMES =====")
print(df.columns.tolist())

print("===== DATASET INFO =====")
df.info()

print("===== STATISTICAL SUMMARY =====")
print(df.describe())
