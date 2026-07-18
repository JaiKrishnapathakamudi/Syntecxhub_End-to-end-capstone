"""
export_dashboard_data.py
-------------------------
Regenerates dashboard/data.js from the cleaned dataset (and re-derives the
data-cleaning statistics from the raw file) so the dashboard's numbers are
always in sync with data/cleaned/retail_sales_cleaned.csv.

Run after re-executing the notebook, whenever the cleaned CSV changes:
    python src/export_dashboard_data.py
"""

import json
import numpy as np
import pandas as pd

ROOT = "/".join(__file__.replace("\\", "/").split("/")[:-2]) or "."

RAW_PATH = f"{ROOT}/data/raw/retail_sales_raw.csv"
CLEAN_PATH = f"{ROOT}/data/cleaned/retail_sales_cleaned.csv"
OUT_PATH = f"{ROOT}/dashboard/data.js"


def compute_cleaning_stats():
    """Re-derive cleaning statistics directly from the raw file so the
    dashboard's 'Data Quality' panel always reflects reality rather than
    hard-coded numbers."""
    raw = pd.read_csv(RAW_PATH)
    clean = pd.read_csv(CLEAN_PATH)

    missing = raw.isna().sum()
    missing = missing[missing > 0].sort_values(ascending=False)

    dup_orderid = int(raw.duplicated(subset=["Order ID"]).sum())
    neg_sales = int((raw["Sales"] < 0).sum())

    df = raw.copy()
    df["Order Date"] = pd.to_datetime(df["Order Date"], format="mixed", errors="coerce")
    for c in ["Segment", "Category", "Sub-Category", "Region", "State", "City",
              "Ship Mode", "Customer Name"]:
        df[c] = df[c].astype("string").str.strip()
    for c in ["Category", "Region"]:
        df[c] = df[c].str.title()

    def parse_discount(val):
        if pd.isna(val):
            return np.nan
        s = str(val).strip()
        return float(s[:-1]) / 100 if s.endswith("%") else float(s)

    df["Discount"] = df["Discount"].apply(parse_discount)
    df = df.drop_duplicates(subset=["Order ID"], keep="first")
    df["Customer Name"] = df["Customer Name"].fillna("Unknown Customer")
    df["Ship Mode"] = df["Ship Mode"].fillna(df["Ship Mode"].mode()[0])
    df["State"] = df["State"].fillna("Unknown")
    df["Discount"] = df["Discount"].fillna(0)

    before = len(df)
    df = df.dropna(subset=["Sales", "Profit"])
    dropped_missing = before - len(df)

    df["Sales"] = df["Sales"].abs()
    q1, q3 = df["Sales"].quantile([0.25, 0.75])
    fence = q3 + 3 * (q3 - q1)
    outliers_capped = int((df["Sales"] > fence).sum())

    return {
        "raw_rows": int(len(raw)),
        "cleaned_rows": int(len(clean)),
        "duplicate_order_ids_removed": dup_orderid,
        "rows_dropped_missing_sales_profit": int(dropped_missing),
        "negative_sales_corrected": neg_sales,
        "outliers_capped": outliers_capped,
        "missing_by_column": {k: int(v) for k, v in missing.items()},
    }


def export():
    df = pd.read_csv(CLEAN_PATH)
    df["Order Date"] = pd.to_datetime(df["Order Date"])

    col_map = {
        "Order ID": "id", "Order Date": "d", "Ship Date": "sd",
        "Customer Name": "cn", "Region": "r", "State": "st", "City": "ct",
        "Segment": "sg", "Category": "c", "Sub-Category": "sc",
        "Product Name": "pn", "Sales": "s", "Profit": "p", "Quantity": "q",
        "Discount": "disc", "Ship Mode": "sm",
    }
    sub = df[list(col_map.keys())].rename(columns=col_map).copy()
    sub["d"] = sub["d"].dt.strftime("%Y-%m-%d")
    sub["sd"] = pd.to_datetime(sub["sd"]).dt.strftime("%Y-%m-%d")
    sub["s"] = sub["s"].round(2)
    sub["p"] = sub["p"].round(2)
    sub["disc"] = sub["disc"].round(3)
    orders = sub.to_dict(orient="records")

    summary = {
        "total_sales": float(df["Sales"].sum()),
        "total_profit": float(df["Profit"].sum()),
        "orders": int(df["Order ID"].nunique()),
        "avg_discount": float(df["Discount"].mean()),
        "margin": float(df["Profit"].sum() / df["Sales"].sum()),
        "date_min": df["Order Date"].min().strftime("%Y-%m-%d"),
        "date_max": df["Order Date"].max().strftime("%Y-%m-%d"),
        "row_count": int(len(df)),
    }

    stats = compute_cleaning_stats()

    with open(OUT_PATH, "w") as f:
        f.write("// Auto-generated from data/cleaned/retail_sales_cleaned.csv — do not hand-edit.\n")
        f.write("// Regenerate via: python src/export_dashboard_data.py\n")
        f.write("const ORDERS = " + json.dumps(orders, separators=(",", ":")) + ";\n")
        f.write("const SUMMARY = " + json.dumps(summary) + ";\n")
        f.write("const CLEANING_STATS = " + json.dumps(stats) + ";\n")

    print(f"Wrote {OUT_PATH} ({len(orders):,} orders)")
    print(json.dumps(summary, indent=2))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    export()
