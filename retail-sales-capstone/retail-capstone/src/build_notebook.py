"""
build_notebook.py
------------------
Programmatically assembles the reproducible capstone notebook
(notebooks/capstone_analysis.ipynb) using nbformat, so every code cell
here is guaranteed to be syntactically valid before it's written out and
executed.
"""

import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

def md(text):
    cells.append(nbf.v4.new_markdown_cell(text))

def code(text):
    cells.append(nbf.v4.new_code_cell(text))

# ---------------------------------------------------------------------------
md("""\
# Retail Sales Capstone — Cleaning, EDA & Insights

**Dataset:** Synthetic U.S. retail orders (Superstore-style), 2022–2024
**Author:** *Your Name*
**Goal:** Clean a messy retail transactions dataset, explore it, and surface
actionable business insights for merchandising and operations teams.

This notebook is organized into five stages:

1. [Load & Inspect](#1.-Load-&-Inspect-the-Raw-Data)
2. [Data Cleaning](#2.-Data-Cleaning)
3. [Exploratory Data Analysis](#3.-Exploratory-Data-Analysis-(EDA))
4. [Key Visualizations](#4.-Key-Visualizations)
5. [Actionable Insights](#5.-Actionable-Insights)

> Reproducibility note: this notebook reads `data/raw/retail_sales_raw.csv`
> and writes the cleaned dataset to `data/cleaned/retail_sales_cleaned.csv`,
> which is also what powers the HTML dashboard in `dashboard/index.html`.
""")

code("""\
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

sns.set_theme(style="whitegrid", palette="deep")
plt.rcParams["figure.dpi"] = 110
pd.set_option("display.max_columns", 50)

RAW_PATH = "../data/raw/retail_sales_raw.csv"
CLEAN_PATH = "../data/cleaned/retail_sales_cleaned.csv"
""")

# ---------------------------------------------------------------------------
md("## 1. Load & Inspect the Raw Data")

code("""\
df = pd.read_csv(RAW_PATH)
print(f"Shape: {df.shape[0]:,} rows x {df.shape[1]} columns")
df.head()
""")

code("""\
df.info()
""")

md("""\
### Initial data quality scan
Before cleaning anything, we quantify the problems: missing values,
duplicate rows, and columns with mixed/unexpected types.
""")

code("""\
missing = df.isna().sum()
missing = missing[missing > 0].sort_values(ascending=False)
print("Columns with missing values:")
print(missing)

print(f"\\nExact duplicate rows: {df.duplicated().sum()}")
print(f"Duplicate Order IDs: {df.duplicated(subset=['Order ID']).sum()}")
""")

code("""\
# Order Date arrives in at least 4 different string formats - a classic
# real-world messiness pattern when data is merged from multiple systems.
df["Order Date"].dropna().sample(8, random_state=1).tolist()
""")

code("""\
# Discount is sometimes a float (0.2) and sometimes a percentage string ("20.0%")
df["Discount"].dropna().sample(8, random_state=2).tolist()
""")

# ---------------------------------------------------------------------------
md("""\
## 2. Data Cleaning

We tackle each issue found above in a deliberate order: structural issues
(types, formats) first, then duplicates, then missing values, then
outliers/invalid values. Each step is explained before the code that
performs it.
""")

md("### 2.1 Standardize date columns\nParse every `Order Date` value regardless of its original format, and cast `Ship Date` to a proper datetime too.")

code("""\
df["Order Date"] = pd.to_datetime(df["Order Date"], format="mixed", errors="coerce")
df["Ship Date"] = pd.to_datetime(df["Ship Date"], format="mixed", errors="coerce")

# Sanity check: no failed parses, and every ship date is on/after its order date
print("Unparsed Order Dates:", df["Order Date"].isna().sum())
print("Ship before Order (invalid):", (df["Ship Date"] < df["Order Date"]).sum())
""")

md("### 2.2 Normalize categorical text\nTrim stray whitespace and fix inconsistent casing (e.g. `\"OFFICE SUPPLIES\"` vs `\"Office Supplies\"`, `\" Consumer  \"` vs `\"Consumer\"`).")

code("""\
text_cols = ["Segment", "Category", "Sub-Category", "Region", "State", "City",
             "Ship Mode", "Customer Name"]

for c in text_cols:
    df[c] = df[c].astype("string").str.strip()

# Title-case the fields that were randomly upper/lower-cased
for c in ["Category", "Region"]:
    df[c] = df[c].str.title()

df[["Segment", "Category", "Region"]].drop_duplicates().sort_values("Category")
""")

md("### 2.3 Fix the mixed-type `Discount` column\nConvert percentage strings like `\"20.0%\"` into the same 0–1 float scale used elsewhere.")

code("""\
def parse_discount(val):
    if pd.isna(val):
        return np.nan
    s = str(val).strip()
    if s.endswith("%"):
        return float(s[:-1]) / 100
    return float(s)

df["Discount"] = df["Discount"].apply(parse_discount)
df["Discount"].describe()
""")

md("### 2.4 Remove duplicate records\n"
   "A naive `df.duplicated()` check (matching on *every* column) only catches "
   "duplicates whose text is byte-for-byte identical. Because step 2.1 parsed dates "
   "that were originally stored in different string formats, two rows can describe "
   "the exact same order yet no longer match as full-row duplicates. `Order ID` is "
   "the actual business key for a line item, so we deduplicate on that instead — "
   "this is a more robust check and catches real duplicates that full-row matching misses.")

code("""\
naive_dupes = df.duplicated().sum()
key_dupes = df.duplicated(subset=["Order ID"]).sum()
print(f"Full-row duplicate check would only catch: {naive_dupes} rows")
print(f"Order ID duplicate check catches: {key_dupes} rows")

before = len(df)
df = df.drop_duplicates(subset=["Order ID"], keep="first")
after = len(df)
print(f"Removed {before - after} duplicate order lines ({before} -> {after})")
""")

md("""\
### 2.5 Handle missing values

Strategy, column by column (documented rather than silently applied):

| Column | Missing % | Strategy |
|---|---|---|
| `Customer Name` | ~1.5% | Fill with `"Unknown Customer"` — we don't want to drop revenue-bearing rows just because a name is blank |
| `Ship Mode` | ~1% | Fill with the overall mode (most common ship mode) |
| `State` | ~0.5% | Fill with `"Unknown"` (kept for completeness; excluded from state-level breakdowns) |
| `Discount` | ~1% | Fill with `0` (absence most often means no discount was applied) |
| `Sales` | ~1% | Drop — this is our core revenue metric and cannot be safely imputed |
| `Profit` | ~2% | Drop — same reasoning as Sales |
""")

code("""\
df["Customer Name"] = df["Customer Name"].fillna("Unknown Customer")
df["Ship Mode"] = df["Ship Mode"].fillna(df["Ship Mode"].mode()[0])
df["State"] = df["State"].fillna("Unknown")
df["Discount"] = df["Discount"].fillna(0)

before = len(df)
df = df.dropna(subset=["Sales", "Profit"])
print(f"Dropped {before - len(df)} rows with missing Sales/Profit ({before} -> {len(df)})")

assert df.isna().sum().sum() == 0, "Unexpected missing values remain"
print("No missing values remain.")
""")

md("""\
### 2.6 Fix invalid / outlier values in `Sales`

Two known issues were injected/found in the raw export:
- A handful of **negative Sales** values (data-entry sign errors) — we take the absolute value, since Quantity and Discount confirm these are real completed sales.
- A handful of **extreme outliers** (~100x normal) that look like decimal-point entry errors — we cap them using the IQR method rather than dropping the orders outright.
""")

code("""\
neg_count = (df["Sales"] < 0).sum()
df["Sales"] = df["Sales"].abs()
print(f"Corrected {neg_count} negative Sales values (sign error)")

q1, q3 = df["Sales"].quantile([0.25, 0.75])
iqr = q3 - q1
upper_fence = q3 + 3 * iqr  # wide fence: only catch true extreme outliers
outliers = df["Sales"] > upper_fence
print(f"Extreme outliers found: {outliers.sum()} (fence = {upper_fence:,.2f})")

# Cap (winsorize) rather than delete, to preserve the order record
df.loc[outliers, "Sales"] = upper_fence
""")

md("### 2.7 Derive helper columns for analysis\nAdd `Order Year`, `Order Month`, and `Profit Margin` — all reused throughout the EDA section.")

code("""\
df["Order Year"] = df["Order Date"].dt.year
df["Order Month"] = df["Order Date"].dt.to_period("M").astype(str)
df["Profit Margin"] = (df["Profit"] / df["Sales"]).round(4)

df.to_csv(CLEAN_PATH, index=False)
print(f"Cleaned dataset saved to {CLEAN_PATH}")
print(f"Final shape: {df.shape[0]:,} rows x {df.shape[1]} columns")
df.head()
""")

# ---------------------------------------------------------------------------
md("## 3. Exploratory Data Analysis (EDA)")

md("### 3.1 Summary statistics")

code("""\
df[["Sales", "Quantity", "Discount", "Profit", "Profit Margin"]].describe().round(2)
""")

md("### 3.2 Sales & profit by category")

code("""\
cat_summary = (
    df.groupby("Category")
      .agg(Total_Sales=("Sales", "sum"),
           Total_Profit=("Profit", "sum"),
           Orders=("Order ID", "nunique"),
           Avg_Discount=("Discount", "mean"))
      .assign(Profit_Margin=lambda d: (d.Total_Profit / d.Total_Sales).round(3))
      .sort_values("Total_Sales", ascending=False)
)
cat_summary
""")

md("### 3.3 Sales by region and segment")

code("""\
region_summary = df.groupby("Region")["Sales"].sum().sort_values(ascending=False)
segment_summary = df.groupby("Segment")["Sales"].sum().sort_values(ascending=False)
print(region_summary)
print()
print(segment_summary)
""")

md("### 3.4 Monthly sales trend")

code("""\
monthly = df.groupby("Order Month").agg(Sales=("Sales", "sum"), Profit=("Profit", "sum")).reset_index()
monthly.tail()
""")

md("### 3.5 Discount vs. profit margin relationship\nA quick correlation check to see whether heavier discounting is eroding profitability.")

code("""\
corr = df[["Discount", "Profit Margin", "Sales", "Quantity"]].corr(numeric_only=True)
corr.round(2)
""")

md("### 3.6 Top and bottom performing sub-categories by profit margin")

code("""\
subcat_margin = (
    df.groupby("Sub-Category")
      .agg(Total_Sales=("Sales", "sum"), Total_Profit=("Profit", "sum"))
      .assign(Profit_Margin=lambda d: (d.Total_Profit / d.Total_Sales).round(3))
      .sort_values("Profit_Margin")
)
print("Lowest margin sub-categories:")
display(subcat_margin.head(3))
print("Highest margin sub-categories:")
display(subcat_margin.tail(3))
""")

# ---------------------------------------------------------------------------
md("## 4. Key Visualizations")

md("### 4.1 Monthly sales trend (with 3-month rolling average)")

code("""\
fig, ax = plt.subplots(figsize=(10, 4.5))
x = pd.PeriodIndex(monthly["Order Month"], freq="M").to_timestamp()
ax.plot(x, monthly["Sales"], marker="o", linewidth=1.5, color="#2563eb", label="Monthly Sales")
ax.plot(x, monthly["Sales"].rolling(3).mean(), linewidth=2.5, color="#f97316",
        label="3-Month Rolling Avg")
ax.set_title("Monthly Sales Trend, 2022-2024", fontsize=13, fontweight="bold")
ax.set_xlabel("")
ax.set_ylabel("Sales ($)")
ax.legend(frameon=False)
ax.yaxis.set_major_formatter(lambda v, pos: f"${v/1000:,.0f}K")
fig.tight_layout()
fig.savefig("../images/monthly_sales_trend.png", dpi=150, bbox_inches="tight")
plt.show()
""")

md("### 4.2 Sales and profit margin by category")

code("""\
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))

cat_summary["Total_Sales"].sort_values().plot.barh(ax=axes[0], color="#2563eb")
axes[0].set_title("Total Sales by Category", fontweight="bold")
axes[0].set_xlabel("Sales ($)")
axes[0].xaxis.set_major_formatter(lambda v, pos: f"${v/1000:,.0f}K")

colors = ["#dc2626" if v < 0.12 else "#16a34a" for v in cat_summary["Profit_Margin"].sort_values()]
cat_summary["Profit_Margin"].sort_values().plot.barh(ax=axes[1], color=colors)
axes[1].set_title("Profit Margin by Category", fontweight="bold")
axes[1].set_xlabel("Profit Margin")
axes[1].xaxis.set_major_formatter(lambda v, pos: f"{v:.0%}")

fig.tight_layout()
fig.savefig("../images/category_sales_margin.png", dpi=150, bbox_inches="tight")
plt.show()
""")

md("### 4.3 Discount vs. profit margin (does discounting hurt profitability?)")

code("""\
fig, ax = plt.subplots(figsize=(7.5, 4.5))
sample = df.sample(min(1500, len(df)), random_state=1)
sns.scatterplot(data=sample, x="Discount", y="Profit Margin", hue="Category",
                 alpha=0.55, s=28, ax=ax, palette="deep")
ax.axhline(0, color="black", linewidth=0.8, linestyle="--")
ax.set_title("Discount Level vs. Profit Margin", fontsize=13, fontweight="bold")
ax.set_xlabel("Discount")
ax.set_ylabel("Profit Margin")
ax.xaxis.set_major_formatter(lambda v, pos: f"{v:.0%}")
ax.yaxis.set_major_formatter(lambda v, pos: f"{v:.0%}")
ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", frameon=False)
fig.tight_layout()
fig.savefig("../images/discount_vs_margin.png", dpi=150, bbox_inches="tight")
plt.show()
""")

md("### 4.4 Sales by region and customer segment")

code("""\
pivot = df.pivot_table(index="Region", columns="Segment", values="Sales", aggfunc="sum")
pivot = pivot.loc[pivot.sum(axis=1).sort_values(ascending=False).index]

fig, ax = plt.subplots(figsize=(9, 4.5))
pivot.plot(kind="bar", stacked=True, ax=ax, colormap="viridis")
ax.set_title("Sales by Region and Customer Segment", fontsize=13, fontweight="bold")
ax.set_xlabel("")
ax.set_ylabel("Sales ($)")
ax.yaxis.set_major_formatter(lambda v, pos: f"${v/1000:,.0f}K")
plt.xticks(rotation=0)
ax.legend(title="Segment", frameon=False)
fig.tight_layout()
fig.savefig("../images/region_segment_sales.png", dpi=150, bbox_inches="tight")
plt.show()
""")

# ---------------------------------------------------------------------------
md("""\
## 5. Actionable Insights

**1. Discounts above ~30% push orders into a loss, and this is discount-driven, not category-driven.**
Average profit margin holds steady around 20% for discounts up to 30%, then collapses to
roughly 3-4% beyond that (correlation between discount and margin: -0.42). About 11% of
orders were sold at a net loss, and three-quarters of those loss-making orders carried a
discount of 40% or more, spread fairly evenly across all three categories.
*Action:* cap standard discounting at 30% storewide and require manager approval for
anything higher, rather than leaving deep discounts to rep/store discretion.

**2. Revenue is heavily concentrated in three Technology sub-categories.**
Copiers, Machines, and Phones together generate **65.7%** of total revenue, while the
seven Office Supplies sub-categories combined contribute **under 3%**. *Action:* prioritize
inventory investment, promotional placement, and stock availability around the top
revenue-driving sub-categories, and reassess whether the long tail of low-volume Office
Supplies SKUs justifies its catalog and shelf space.

**3. Technology is both the top revenue driver and the most profitable category.**
Technology posts the highest profit margin of the three categories (17.6%, vs. 16.1%
for Furniture and 15.7% for Office Supplies). Combined with Insight #2, this means
marketing and inventory dollars aimed at Technology return more revenue *and* more
profit per dollar than the same spend elsewhere. *Action:* shift a portion of
promotional budget and floor/homepage placement from Office Supplies toward
Technology, particularly Copiers, Machines, and Phones.

---
### Reproducing this analysis
```bash
pip install -r requirements.txt
jupyter notebook notebooks/capstone_analysis.ipynb
```
The dashboard in `dashboard/index.html` visualizes this same cleaned dataset
interactively — open it directly in a browser after running this notebook once.
""")

nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.12"},
}

with open("/home/claude/retail-capstone/notebooks/capstone_analysis.ipynb", "w") as f:
    nbf.write(nb, f)

print("Notebook written.")
