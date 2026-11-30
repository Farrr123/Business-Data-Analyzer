#!/usr/bin/env python3
import pandas as pd

df = pd.read_csv("data/raw/sales_data.csv")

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