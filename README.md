# Customer Engagement & Product Utilization Analytics for Retention Strategy

An interactive Streamlit dashboard and Power BI report that show how **customer engagement** (account activity and product holding) relates to churn in European retail banking, and which customers a retention team should contact first.

**Live dashboard:** https://engagement-retention-dashboard-enkawk5ssrts8wkgues2i7.streamlit.app/

Documents: Research Report · Executive Summary

![Engagement vs Churn](screenshots/01_engagement_vs_churn.png)

## Overview

Most churn studies ask who the customer is. This project asks how the customer **uses** the bank. It builds four engagement profiles, five retention KPIs and a 0–100 Relationship Strength Index (RSI), using 10,000 customer records from France, Germany and Spain (2,037 churned, 20.37%).

## Key Findings

- **Engagement separates risk.** Churn rises from 9.7% (active, 2+ products) to 32.8% (inactive, balance of €100K or more). The inactive high-balance group is 23.6% of customers but 37.9% of churners.
- **Inactive customers churn at nearly twice the rate of active ones** (26.9% vs 14.3%).
- **Two products is the lowest-churn position** (7.6%, against 27.7% for one product). Customers with 3–4 products (326 customers) churn at 83–100% and need review.
- **Credit cards barely matter**: card holders and non-holders differ by 0.6 percentage points.
- **1,584 premium customers are inactive but still with the bank**, holding €210.6M: the priority outreach list.
- **Germany is the highest-risk market** (32.4% churn, against about 16% in France and Spain).

## Recommendations
- **Re-engage inactive customers before offering card promotions.**
- **Contact the 1,584 inactive premium customers first, using the downloadable priority list.**
- **Move active single-product customers to a second product.**
- **Review the 3–4 product groups as a process question before any campaign.**
-** Prioritize Germany, and use the RSI as a monthly early-warning flag.**

## Features

| Tab | What it shows |
|---|---|
| 1 · Engagement vs Churn | Profile summary, generated key findings, churn by profile, activity and country |
| 2 · Product Utilization | Churn by number of products, active vs inactive, card ownership |
| 3 · High-Value Disengaged Detector | Premium inactive customers, balance lost and at risk, downloadable priority list |
| 4 · Retention Strength | RSI tiers and bands, country check, RSI threshold finder, card stickiness |

Sidebar controls: CSV upload with 10 automatic data checks, adjustable balance and salary thresholds, filters for profile, activity, credit card and number of products, and CSV/TXT downloads.

## Engagement Profiles

| Profile | Rule |
|---|---|
| Inactive high-balance | Not active, balance at or above the threshold (default €100,000) |
| Inactive disengaged | Not active, balance below the threshold |
| Active but low-product | Active with one product |
| Active engaged | Active with two or more products |

## KPIs

| KPI | Value |
|---|---|
| Engagement Retention Ratio (active retention ÷ inactive retention) | 1.17x |
| Product Depth Index (2+ products retention ÷ 1 product retention) | 1.21x |
| High-Balance Disengagement Rate | 32.8% |
| Credit Card Stickiness Score | +0.6 pts |
| Average Relationship Strength Index | 59 / 100 |

**RSI scoring (0–100):** Activity 45 + Product depth 35 (2 products; 15 for 1, 5 for 3–4) + Credit card 10 + Tenure up to 10. Tiers: Weak below 40, Moderate 40–69, Strong 70 and above. The weights are a design choice, not a fitted model.

## Power BI Report

A six-page report: Executive Overview, Engagement vs Churn, Product Utilization, High-Value Disengaged Detector, Retention Strength and Risk Drivers (Key Influencers and Decomposition Tree). Balance, salary and RSI thresholds are what-if parameters, and the slicers are synchronised across pages.

![Power BI Executive Overview](screenshots/powerbi/01_executive_overview.png)
![Power BI High-Value Disengaged Detector](screenshots/powerbi/04_high_value_disengaged_detector.png)

## Run Locally

```bash
git clone https://github.com/Kartik-Kate/engagement-retention-dashboard.git
cd engagement-retention-dashboard
pip install -r requirements.txt
streamlit run app.py
```

Keep `European_Bank.csv` in the same folder as `app.py`. A different file with the same columns can be uploaded from the sidebar.

## Project Structure

```
├── app.py                # Streamlit dashboard
├── requirements.txt      # streamlit, pandas, numpy, plotly
├── European_Bank.csv     # Dataset (10,000 customers)
├── screenshots/          # Streamlit dashboard screenshots
│   └── powerbi/          # Power BI report screenshots
└── README.md
```

## Tech Stack

Python · pandas · NumPy · Plotly · Streamlit · Microsoft Power BI (DAX)

## Limitations

- A single snapshot shows association, not cause.
- The RSI includes activity, so it is a ranking tool and not an independent test.
- The 3–4 product groups are small; their extreme rates should be checked against source records.

## Author

**Kartik Kate**, Data Analytics Internship Project (Unified Mentor)
