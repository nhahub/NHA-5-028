<img width="1600" height="900" alt="WhatsApp Image 2026-12-06 at 12 15 57 AM" src="https://github.com/user-attachments/assets/92125d9a-ca28-402e-be5d-9fc4486c862a" />
# Banking Data Warehouse: Databricks ELT, Star Schema and Credit Risk Scoring

Graduation project for the **DEPI** program.

An end-to-end data engineering project for a retail bank. Five raw CSV files are loaded into **Databricks**, cleaned and modeled through a **bronze / silver / gold (medallion)** architecture, and served as a star schema with a rule-based **customer credit risk score**. The results are explored in **Power BI** and in a small **Flask** dashboard.

---

## Table of contents

1. [Project goals](#project-goals)
2. [Architecture](#architecture)
3. [Source data](#source-data)
4. [Layers in detail](#layers-in-detail)
5. [Gold layer: star schema](#gold-layer-star-schema)
6. [Credit risk score](#credit-risk-score)
7. [Data findings and assumptions](#data-findings-and-assumptions)
8. [Dashboards](#dashboards)
9. [How to run it](#how-to-run-it)
10. [Repository structure](#repository-structure)
11. [Tech stack](#tech-stack)
12. [Possible next steps](#possible-next-steps)

---

## Project goals

- Build an **ELT pipeline in Databricks** that ingests five source files and stores them as Delta tables.
- Clean and standardize the data so it is understandable for non-domain users.
- Model the data as a **star schema** with `transactions` as the fact table.
- Build a **credit system based on risk valuation** for customers.
- Present the results in **Power BI** and a Flask dashboard.

## Architecture

```
Source CSV files           Bronze              Silver                Gold              Analysis
(Databricks Volume)        raw Delta tables    cleaned Delta tables  star schema +     Power BI
                                                                     credit score      Flask dashboard

accounts.csv      ─┐
branches.csv       │
customers.csv      ├──►   banking_sys_depi.bronze  ──►  banking_sys_depi.silver  ──►  banking_sys_depi.gold
merchants.csv      │
transactions.csv  ─┘
```

Diagrams made in draw.io are in the [`docs/`](docs/) folder (data warehouse layers and process overview).

## Source data

| File | Rows | Description |
|---|---|---|
| `customers.csv` | 9,000 | Customer profile, home branch, join date, `risk_band` |
| `accounts.csv` | 14,000 | Current, savings, credit card and loan accounts, in GBP, USD or EUR |
| `transactions.csv` | 320,000 | Every transaction from 2024-01-01 to 2025-12-31 |
| `merchants.csv` | 800 | Merchant name, category and country |
| `branches.csv` | 40 | Branch name, city, country and opening date |

## Layers in detail

### Bronze: raw data

- Each CSV is loaded **as is**, with every column kept as text, into its own Delta table in `banking_sys_depi.bronze`.
- **Batch, full load** using truncate and insert (`mode("overwrite")`).
- Two metadata columns are added: `_ingested_at` and `_source_file`.
- No transformations are applied.

### Silver: cleaned data

Built with pandas on top of the bronze tables and saved as Delta tables in `banking_sys_depi.silver`.

- Columns cast to proper types (integers, floats, dates).
- Checks on column names, data types, nulls and duplicates for every table.
- **Nulls with meaning are kept as nulls**, not replaced with fake values:
  - `closed_on` is null when the account is still open. This is expressed through `is_active` and `account_status` columns.
  - `merchant_id` is null for transactions with no merchant (salary, transfers, fees, interest, ATM withdrawals). It is stored as a nullable integer.
  - `risk_band` nulls become the label `Unscored`.
- Country codes replaced with full names (for example `CA` becomes `Canada`), with the original kept in `country_code`.
- Whitespace trimmed in `description`, and `posted_at` converted to a timestamp.
- Year, month, day, month name and weekday columns derived from the transaction date.

### Gold: business-ready data

Saved in `banking_sys_depi.gold`. See the next two sections.

## Gold layer: star schema

```
                       dim_date
                          |
   dim_customer ── fact_transactions ── dim_merchant
                      /          \
              dim_account      dim_branch
```

| Table | Grain | Key columns |
|---|---|---|
| `fact_transactions` | one row per transaction (320,000) | `transaction_id`, `date_key`, `customer_id`, `account_id`, `branch_id`, `merchant_id`, `amount`, `signed_amount`, `amount_usd`, `signed_amount_usd` |
| `dim_customer` | one row per customer | `customer_id`, `full_name`, `city`, `country`, `joined_on`, `risk_band` |
| `dim_account` | one row per account | `account_id`, `account_type`, `currency`, `overdraft_limit_usd`, `is_active` |
| `dim_merchant` | one row per merchant | `merchant_id`, `merchant_name`, `category`, `country` |
| `dim_branch` | one row per branch | `branch_id`, `branch_name`, `city`, `country` |
| `dim_date` | one row per day (731) | `date_key` (YYYYMMDD), `year`, `quarter`, `month`, `weekday`, `is_weekend` |

Design notes:

- Transactions only contain an account ID, so the fact table is built by joining **transactions, accounts and customers** once. This stores `customer_id` and the customer's home `branch_id` directly in the fact table, so every dimension connects straight to the center.
- Merchants are joined with a **left join**, so transactions without a merchant are kept.
- **All amounts are converted to USD** using fixed exchange rates (GBP 1.30, EUR 1.10) to keep the analysis simple. The original `amount` and `currency` are kept. These rates are an assumption, not market data.

An orphan check confirms that every key in the fact table finds its row in each dimension.

## Credit risk score

A transparent, rule-based score from 0 to 100 (**higher means riskier**), calculated per customer in `gold_customer_credit_score`.

| Rule | Points |
|---|---|
| Spending ÷ money in: above 0.9 / 0.6 to 0.9 / 0.3 to 0.6 | 40 / 25 / 10 |
| Fees as a share of transactions: above 10% / 6% to 10% | 20 / 10 |
| ATM withdrawals above 10% of transactions | 10 |
| Has a loan account | 15 |
| Has a credit card account | 5 |
| Fewer than 5 transactions (thin history) | 10 |

**Tiers:** Low (0 to 24), Medium (25 to 49), High (50 and above).

Ratios are used instead of totals because a few customers have a very large number of accounts and transactions, which would otherwise dominate the score.

| Tier | Customers |
|---|---|
| Low | _add your count_ |
| Medium | _add your count_ |
| High | _add your count_ |
| No Activity | 6,310 |

## Data findings and assumptions

- **70% of customers (6,310 of 9,000) have no accounts or transactions.** They cannot be scored from behavior, so they get the tier `No Activity`. Only 2,690 customers are scored.
- **Account and transaction activity is highly skewed.** For example, one customer holds 1,950 accounts, while the typical customer has 1 or 2.
- **The original `risk_band` does not track customer behavior** in this dataset (customers in the low, medium and high bands look alike on spending, fees and ATM use), and its origin is undocumented. It is therefore used only as a reference to compare against, and not as ground truth. 72% of customers have no `risk_band` at all.
- Exchange rates are fixed and approximate (see above).
- The score is a simple rule-based model built for demonstration, and not a production credit model.

## Dashboards

- **Power BI:** connects to the gold tables (star schema relationships on the key columns). _Add screenshots to `docs/`._
- **Flask dashboard** (`dashboard/dashboard_app.py`): a single-file app (Flask, HTML and CSS) that queries the gold tables and shows customer risk split, headline numbers, money out per month, spending by merchant category and transactions by type.

## How to run it

1. Create a Databricks workspace and a catalog named `banking_sys_depi` with the schemas `bronze`, `silver` and `gold`.
2. Create a Volume (for example `banking_sys_depi.bronze.project_files`) and upload the five CSV files from `data/`.
3. Run the notebooks in order: bronze, silver, gold (dimensions, fact table, credit score).
4. For the Flask dashboard, paste `dashboard/dashboard_app.py` into a notebook cell (run `%pip install flask` first if needed), then run `show()` in the next cell.
5. Connect Power BI to the gold tables.

## Repository structure

_Adjust this to match your repository._

```
.
├── README.md
├── data/                  # the five source CSV files
├── notebooks/
│   ├── 01_bronze          # raw load into Delta tables
│   ├── 02_silver          # cleaning and type conversion
│   └── 03_gold            # star schema and credit score
├── dashboard/
│   └── dashboard_app.py   # Flask dashboard
├── powerbi/               # Power BI report (.pbix)
└── docs/                  # draw.io diagrams and screenshots
```

## Tech stack

Databricks (Delta Lake, Spark, Unity Catalog Volumes) · Python (pandas, PySpark) · SQL · Flask · Power BI · draw.io

## Possible next steps

- Replace fixed exchange rates with a dated rates table.
- Schedule the pipeline with Databricks Workflows and make the loads incremental.
- Add automated data quality checks between layers.
- Calibrate the credit score against real repayment outcomes, if available.
- Deploy the dashboard as a Databricks App.
