# Retail Sales Capstone — Cleaning, EDA & Actionable Insights

An end-to-end data analytics capstone: a messy synthetic retail transactions
dataset is cleaned, explored, visualized, and turned into a 2-page visual
report plus a fully interactive HTML dashboard.

**[Live dataset window: Jan 2022 – Dec 2024]** · 6,048 raw rows → 5,823 cleaned rows · 3 categories, 14 sub-categories, 4 regions

---

## What's in this repo

| Deliverable | Location |
|---|---|
| Reproducible Jupyter notebook (cleaning + EDA, code + markdown) | [`notebooks/capstone_analysis.ipynb`](notebooks/capstone_analysis.ipynb) |
| Raw (messy) dataset | [`data/raw/retail_sales_raw.csv`](data/raw/retail_sales_raw.csv) |
| Cleaned dataset | [`data/cleaned/retail_sales_cleaned.csv`](data/cleaned/retail_sales_cleaned.csv) |
| 2-page visual report (charts + text) | [`reports/visual_report.pdf`](reports/visual_report.pdf) |
| Chart images used in the report/notebook | [`images/`](images/) |
| **Interactive dashboard** (self-contained, works offline — just open the file) | [`dashboard/index.html`](dashboard/index.html) |
| Data-generation & build scripts | [`src/`](src/) |

---

## The dataset

The data is a **synthetic U.S. retail orders dataset** in the style of the
well-known "Superstore" dataset — generated for this project so the raw file
could be seeded with realistic, representative messiness to clean:

- Missing values scattered across `Customer Name`, `Sales`, `Profit`, `Discount`, `Ship Mode`, `State`
- ~50 exact duplicate order rows
- `Order Date` mixed across 4 different string formats (`YYYY-MM-DD`, `MM/DD/YYYY`, `DD-Mon-YYYY`, `YYYY/MM/DD`)
- Inconsistent text casing and stray whitespace in categorical fields
- `Discount` stored inconsistently as both a float (`0.2`) and a percentage string (`"20.0%"`)
- A handful of negative `Sales` values (sign errors) and extreme outliers (~100x, likely decimal-point entry errors)

Generated with `src/generate_data.py` (seeded/reproducible via `numpy`/`Faker` random seeds).

## Cleaning approach (see the notebook for full detail + rationale)

1. Parse mixed date formats → proper `datetime`
2. Normalize categorical text (trim whitespace, fix casing)
3. Parse the mixed `Discount` column into a single 0–1 float scale
4. Drop duplicate order lines — matched on the `Order ID` business key rather than a full-row match, since formatting noise from step 1 can make two rows describing the same order no longer identical byte-for-byte (48 duplicates found this way; a naive full-row check finds 0)
5. Handle missing values column-by-column with a documented strategy (impute vs. drop, justified per column — see the table in the notebook)
6. Correct negative `Sales` sign errors and winsorize extreme outliers (IQR method)
7. Derive helper columns (`Order Year`, `Order Month`, `Profit Margin`) for analysis

## Three actionable insights

1. **Discounts above ~30% turn orders into losses.** Margin holds near 20% up to a 30% discount, then collapses to 3–4% beyond it (discount–margin correlation: **-0.42**). 11% of orders were sold at a net loss, three-quarters of them at a 40%+ discount. → *Cap standard discounting at 30%; require approval above that.*
2. **Revenue is heavily concentrated in three Technology sub-categories.** Copiers, Machines, and Phones generate **65.7%** of total revenue, while all seven Office Supplies sub-categories combined contribute **under 3%**. → *Prioritize inventory and promotional investment around the top revenue drivers.*
3. **Technology is both the top revenue driver and the most profitable category** (17.6% margin vs. 16.1% Furniture, 15.7% Office Supplies). → *Shift promotional budget and placement toward Technology.*

Two of the supporting visualizations (monthly sales trend; sales & margin by category) are reproduced in the [visual report](reports/visual_report.pdf); the dashboard lets you explore all five charts interactively.

---

## The dashboard

`dashboard/index.html` is a **single, fully self-contained file** — Chart.js,
the cleaned dataset, and all CSS/JS are inlined directly into it (built from
the modular source files via `src/build_dashboard.py`). It has **zero
external dependencies**: no CDN, no relative file references, no build step
to run it, no server. Copy just that one file anywhere and open it — it
works identically whether double-clicked locally, hosted on GitHub Pages, or
dropped into any file preview.

Features:
- **Live KPI strip** (sales, profit, margin, orders, avg. discount) with animated count-up, that recalculates as you filter
- **Period comparison** — toggle "Compare to previous period" to see % change vs. the immediately preceding period of equal length, with up/down indicators
- **Click-to-filter** — click any bar in the category or region charts to filter the whole dashboard by it
- **Dynamic insight callouts** — the 3 insight cards recompute their supporting numbers live for whatever filter is currently active, not just for the full dataset
- 5 interactive charts: monthly trend, category sales/margin, region × segment, sub-category Pareto, and a discount-vs-margin scatter with a live linear-regression trend line and correlation coefficient
- **Top Movers** panel — highest- and lowest-margin sub-categories, recalculated per filter
- **Data Quality panel** — raw vs. cleaned row counts, duplicates removed, rows dropped, values corrected, and missing-value counts by column, computed directly from the raw/cleaned CSVs (not hard-coded)
- **Two table views**: an aggregated by-category breakdown, and a searchable, sortable, paginated order-level detail table (all 5,823 orders)
- **CSV export** of whatever's currently filtered
- **Dark mode** toggle
- A "margin gauge" showing current profit margin against the full-dataset average

> Open it directly — `dashboard/index.html` — or see [Reproducing this project](#reproducing-this-project) below to regenerate it from scratch.

**Editing the dashboard:** the source of truth is `dashboard/index.template.html`
(markup), `dashboard/styles.css`, `dashboard/app.js`, and `dashboard/data.js` —
edit those, then run `python src/build_dashboard.py` to regenerate the
shipped, self-contained `dashboard/index.html`.

---

## Reproducing this project

```bash
# 1. Clone and install dependencies
git clone https://github.com/<your-username>/retail-sales-capstone.git
cd retail-sales-capstone
pip install -r requirements.txt

# 2. (Optional) Regenerate the raw synthetic dataset
python src/generate_data.py

# 3. Run the notebook end-to-end (cleans data, runs EDA, saves charts + cleaned CSV)
jupyter nbconvert --to notebook --execute --inplace notebooks/capstone_analysis.ipynb
# — or open notebooks/capstone_analysis.ipynb in Jupyter and run all cells

# 4. (Optional) Rebuild the PDF report from the generated chart images
python src/build_report.py

# 5. (Optional) Refresh the dashboard's embedded data + data-quality stats
python src/export_dashboard_data.py

# 6. (Optional) Rebuild the self-contained dashboard/index.html from source
python src/build_dashboard.py

# 7. View the dashboard — just open the file, no server needed
open dashboard/index.html   # macOS
# or just double-click dashboard/index.html in your file browser
```

---

## Project structure

```
retail-sales-capstone/
├── data/
│   ├── raw/retail_sales_raw.csv          # messy synthetic source data
│   └── cleaned/retail_sales_cleaned.csv  # output of the cleaning notebook
├── notebooks/
│   └── capstone_analysis.ipynb           # cleaning + EDA + visualizations, fully executed
├── reports/
│   └── visual_report.pdf                 # 2-page visual report (charts + text)
├── images/                               # chart PNGs used in the notebook/report
├── dashboard/
│   ├── index.html                        # ★ self-contained dashboard (open directly) — generated
│   ├── index.template.html               # markup source (edit this, not index.html)
│   ├── styles.css                        # CSS source, inlined into index.html on build
│   ├── app.js                            # JS source, inlined into index.html on build
│   ├── data.js                           # embedded cleaned dataset, inlined into index.html on build
│   └── vendor/chart.umd.min.js           # bundled Chart.js, inlined into index.html on build
├── src/
│   ├── generate_data.py                  # builds the raw messy dataset
│   ├── build_notebook.py                 # programmatically assembles the notebook
│   ├── build_report.py                   # builds the PDF visual report
│   ├── export_dashboard_data.py          # refreshes dashboard/data.js from the cleaned CSV
│   └── build_dashboard.py                # bundles dashboard/* into the self-contained index.html
├── requirements.txt
├── LICENSE
└── README.md
```

## Tech stack

`pandas` · `numpy` · `matplotlib` · `seaborn` · `Jupyter` · `reportlab` (PDF report) · `Chart.js` (dashboard) · vanilla HTML/CSS/JS (no framework, no build step)

## License

MIT — see [LICENSE](LICENSE).
