"""
generate_data.py
-----------------
Generates a synthetic but realistic RETAIL SALES dataset in the style of a
"Superstore"-type dataset, then deliberately injects real-world messiness
(missing values, duplicates, inconsistent formatting, stray whitespace,
mixed date formats, data-entry errors) so the capstone notebook has
genuine cleaning work to demonstrate.

Run once to produce: data/raw/retail_sales_raw.csv
"""

import numpy as np
import pandas as pd
from faker import Faker
import random

Faker.seed(42)
np.random.seed(42)
random.seed(42)
fake = Faker()

N = 6000

categories = {
    "Furniture": ["Chairs", "Tables", "Bookcases", "Furnishings"],
    "Office Supplies": ["Binders", "Paper", "Storage", "Art", "Labels", "Envelopes"],
    "Technology": ["Phones", "Accessories", "Machines", "Copiers"],
}

regions_states = {
    "West": ["California", "Washington", "Oregon", "Nevada", "Arizona"],
    "East": ["New York", "Pennsylvania", "New Jersey", "Massachusetts"],
    "Central": ["Texas", "Illinois", "Michigan", "Ohio", "Minnesota"],
    "South": ["Florida", "Georgia", "North Carolina", "Tennessee"],
}

segments = ["Consumer", "Corporate", "Home Office"]
ship_modes = ["Standard Class", "Second Class", "First Class", "Same Day"]

product_price_base = {
    "Chairs": 180, "Tables": 260, "Bookcases": 210, "Furnishings": 60,
    "Binders": 12, "Paper": 8, "Storage": 45, "Art": 15, "Labels": 5, "Envelopes": 6,
    "Phones": 320, "Accessories": 40, "Machines": 480, "Copiers": 900,
}

rows = []
start_date = pd.Timestamp("2022-01-01")
end_date = pd.Timestamp("2024-12-31")
date_range_days = (end_date - start_date).days

for i in range(1, N + 1):
    region = random.choice(list(regions_states.keys()))
    state = random.choice(regions_states[region])
    category = random.choice(list(categories.keys()))
    sub_category = random.choice(categories[category])
    base_price = product_price_base[sub_category]

    order_offset = random.randint(0, date_range_days)
    order_date = start_date + pd.Timedelta(days=order_offset)
    ship_offset = random.randint(1, 7)
    ship_date = order_date + pd.Timedelta(days=ship_offset)

    quantity = np.random.randint(1, 10)
    discount = random.choice([0, 0, 0, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5])
    unit_price = base_price * np.random.uniform(0.85, 1.25)
    sales = round(unit_price * quantity * (1 - discount * 0.3), 2)

    # profit margin varies by category, occasionally a loss-making discounted sale
    margin = np.random.uniform(0.05, 0.35)
    if discount >= 0.4 and random.random() < 0.5:
        margin = np.random.uniform(-0.25, 0.0)
    profit = round(sales * margin, 2)

    row = {
        "Order ID": f"US-{order_date.year}-{100000 + i}",
        "Order Date": order_date,
        "Ship Date": ship_date,
        "Ship Mode": random.choice(ship_modes),
        "Customer Name": fake.name(),
        "Segment": random.choice(segments),
        "Country": "United States",
        "City": fake.city(),
        "State": state,
        "Region": region,
        "Category": category,
        "Sub-Category": sub_category,
        "Product Name": f"{sub_category} - {fake.word().capitalize()} {random.choice(['Pro','Standard','Deluxe','Basic','Plus'])}",
        "Sales": sales,
        "Quantity": quantity,
        "Discount": discount,
        "Profit": profit,
    }
    rows.append(row)

df = pd.DataFrame(rows)

# ---------------------------------------------------------------------------
# Inject realistic messiness for the cleaning stage of the capstone
# ---------------------------------------------------------------------------

# 1. Missing values scattered across several columns
for col, frac in [("Customer Name", 0.015), ("Sales", 0.01), ("Profit", 0.02),
                   ("Discount", 0.01), ("Ship Mode", 0.01), ("State", 0.005)]:
    idx = df.sample(frac=frac, random_state=hash(col) % 1000).index
    df.loc[idx, col] = np.nan

# 2. Duplicate rows (exact copies, simulating double-submitted orders)
dupes = df.sample(frac=0.008, random_state=7)
df = pd.concat([df, dupes], ignore_index=True)

# 3. Inconsistent text casing / stray whitespace in categorical fields
messy_idx = df.sample(frac=0.05, random_state=11).index
df.loc[messy_idx, "Category"] = df.loc[messy_idx, "Category"].str.upper()
messy_idx2 = df.sample(frac=0.05, random_state=13).index
df.loc[messy_idx2, "Region"] = df.loc[messy_idx2, "Region"].str.lower()
messy_idx3 = df.sample(frac=0.04, random_state=17).index
df.loc[messy_idx3, "Segment"] = " " + df.loc[messy_idx3, "Segment"] + "  "

# 4. Mixed date formats (strings) in Order Date to force parsing work
def mixed_format(d, i):
    if pd.isna(d):
        return d
    fmts = ["%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y", "%Y/%m/%d"]
    return d.strftime(fmts[i % len(fmts)])

df["Order Date"] = [mixed_format(d, i) for i, d in enumerate(df["Order Date"])]

# 5. A few negative / zero Sales values (data-entry errors -> should be corrected/flagged)
err_idx = df.sample(frac=0.004, random_state=19).index
df.loc[err_idx, "Sales"] = -df.loc[err_idx, "Sales"].abs()

# 6. A few extreme outliers in Sales (fat-finger entries, e.g. missing decimal point)
out_idx = df.sample(frac=0.002, random_state=23).index
df.loc[out_idx, "Sales"] = df.loc[out_idx, "Sales"] * 100

# 7. Inconsistent Discount stored as string with '%' occasionally
df["Discount"] = df["Discount"].astype(object)
pct_idx = df.sample(frac=0.02, random_state=29).index
df.loc[pct_idx, "Discount"] = (df.loc[pct_idx, "Discount"].astype(float) * 100).astype(str) + "%"

# Shuffle rows so duplicates aren't all at the bottom
df = df.sample(frac=1, random_state=99).reset_index(drop=True)
df.insert(0, "Row ID", range(1, len(df) + 1))

df.to_csv("/home/claude/retail-capstone/data/raw/retail_sales_raw.csv", index=False)
print("Rows:", len(df))
print(df.dtypes)
print(df.isna().sum())
