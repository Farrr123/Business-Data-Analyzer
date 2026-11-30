#!/usr/bin/env python3
"""Quick inspection script for the default raw sales dataset."""

import pandas as pd

from analyzer.config import DEFAULT_DATA_FILE

df = pd.read_csv(DEFAULT_DATA_FILE)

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
# df.describe(include="object") -> For categorical columns
# df.describe(include="all") -> For all columns
