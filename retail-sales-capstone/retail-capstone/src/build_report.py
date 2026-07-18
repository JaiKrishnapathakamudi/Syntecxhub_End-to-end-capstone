"""
build_report.py
----------------
Builds the 1-2 page visual report (reports/visual_report.pdf) combining
charts + narrative text, per the capstone requirement.
"""

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image,
                                 Table, TableStyle, HRFlowable)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER

IMG = "/home/claude/retail-capstone/images"
OUT = "/home/claude/retail-capstone/reports/visual_report.pdf"

styles = getSampleStyleSheet()
title_style = ParagraphStyle("TitleX", parent=styles["Title"], fontSize=20,
                              textColor=colors.HexColor("#1e3a5f"), spaceAfter=2)
subtitle_style = ParagraphStyle("Subtitle", parent=styles["Normal"], fontSize=10.5,
                                 textColor=colors.HexColor("#5b6b7c"), spaceAfter=14)
h2_style = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=13,
                           textColor=colors.HexColor("#1e3a5f"), spaceBefore=10, spaceAfter=6)
body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.3, leading=13,
                             textColor=colors.HexColor("#2b2b2b"))
insight_title = ParagraphStyle("InsightTitle", parent=styles["Normal"], fontSize=10,
                                textColor=colors.HexColor("#1e3a5f"), leading=13,
                                fontName="Helvetica-Bold")
kpi_label = ParagraphStyle("KPILabel", parent=styles["Normal"], fontSize=8,
                            textColor=colors.HexColor("#5b6b7c"), alignment=TA_CENTER)
kpi_value = ParagraphStyle("KPIValue", parent=styles["Normal"], fontSize=16,
                            textColor=colors.HexColor("#1e3a5f"), alignment=TA_CENTER,
                            fontName="Helvetica-Bold")

doc = SimpleDocTemplate(OUT, pagesize=letter,
                         topMargin=0.55*inch, bottomMargin=0.55*inch,
                         leftMargin=0.6*inch, rightMargin=0.6*inch)

story = []

story.append(Paragraph("Retail Sales Performance Report", title_style))
story.append(Paragraph("Synthetic U.S. retail orders, Jan 2022 - Dec 2024 &nbsp;|&nbsp; "
                        "5,823 cleaned order lines &nbsp;|&nbsp; Prepared for merchandising &amp; operations",
                        subtitle_style))
story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#d8dee5"), spaceAfter=10))

# KPI row
kpi_data = [
    [Paragraph("TOTAL SALES", kpi_label), Paragraph("TOTAL PROFIT", kpi_label),
     Paragraph("PROFIT MARGIN", kpi_label), Paragraph("ORDERS", kpi_label), Paragraph("AVG DISCOUNT", kpi_label)],
    [Paragraph("$5.75M", kpi_value), Paragraph("$983K", kpi_value),
     Paragraph("17.1%", kpi_value), Paragraph("5,823", kpi_value), Paragraph("18.2%", kpi_value)],
]
kpi_table = Table(kpi_data, colWidths=[1.42*inch]*5)
kpi_table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f7fa")),
    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d8dee5")),
    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d8dee5")),
    ("TOPPADDING", (0, 0), (-1, 0), 8), ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
    ("TOPPADDING", (0, 1), (-1, 1), 2), ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
]))
story.append(kpi_table)
story.append(Spacer(1, 12))

# Visualization 1
story.append(Paragraph("Monthly Sales Trend", h2_style))
story.append(Image(f"{IMG}/monthly_sales_trend.png", width=6.9*inch, height=3.1*inch))
story.append(Paragraph(
    "Monthly sales fluctuate between roughly $440K and $545K with no strong seasonal "
    "pattern in this dataset; the 3-month rolling average stays range-bound rather than "
    "trending up or down, suggesting revenue growth needs to come from mix and pricing "
    "levers rather than an existing seasonal tailwind.", body_style))
story.append(Spacer(1, 10))

# Visualization 2
story.append(Paragraph("Sales and Profit Margin by Category", h2_style))
story.append(Image(f"{IMG}/category_sales_margin.png", width=6.9*inch, height=2.8*inch))
story.append(Paragraph(
    "Technology leads both in total sales and in profit margin (17.6%), while Office "
    "Supplies contributes the least revenue and the thinnest margin (15.7%) of the "
    "three categories.", body_style))

story.append(Spacer(1, 4))
story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#d8dee5"), spaceBefore=6, spaceAfter=10))

# Insights
story.append(Paragraph("Three Actionable Insights", h2_style))

insights = [
    ("1. Discounts above ~30% turn orders into losses.",
     "Average profit margin holds near 20% for discounts up to 30%, then collapses to "
     "3-4% beyond that (discount-margin correlation: -0.42). 11% of all orders were sold "
     "at a net loss, three-quarters of them at a 40%+ discount. Cap standard discounting "
     "at 30% and require approval above that threshold."),
    ("2. Revenue is heavily concentrated in three Technology sub-categories.",
     "Copiers, Machines, and Phones together generate 65.7% of total revenue, while all "
     "seven Office Supplies sub-categories combined contribute under 3%. Prioritize "
     "inventory and promotional investment around the top revenue drivers."),
    ("3. Technology is both the top revenue driver and the most profitable category.",
     "Technology's 17.6% margin beats Furniture (16.1%) and Office Supplies (15.7%). "
     "Shift a portion of promotional budget and placement from Office Supplies toward "
     "Technology, particularly Copiers, Machines, and Phones."),
]

for i, (t, d) in enumerate(insights):
    story.append(Paragraph(t, insight_title))
    story.append(Paragraph(d, body_style))
    if i < len(insights) - 1:
        story.append(Spacer(1, 6))

story.append(Spacer(1, 10))
story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#d8dee5"), spaceAfter=6))
footer_style = ParagraphStyle("Footer", parent=styles["Normal"], fontSize=7.5,
                               textColor=colors.HexColor("#8a97a3"))
story.append(Paragraph(
    "Source: notebooks/capstone_analysis.ipynb (reproducible, cleaned dataset in "
    "data/cleaned/retail_sales_cleaned.csv). Interactive version: dashboard/index.html.",
    footer_style))

doc.build(story)
print("Report written to", OUT)
