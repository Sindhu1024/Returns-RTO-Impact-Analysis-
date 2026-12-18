# Returns & RTO Impact Analysis: Home Furnishing Marketplace Brand

A Python analytics project that measures how **customer returns, RTOs (return-to-origin) and cancellations** erode profitability for a home furnishing brand selling on online marketplaces, and identifies which SKUs, categories and customer segments are driving the losses.

> **Note:** All data in this repo is **synthetically generated** (`src/generate_data.py`). No real company or customer data is used. The generator simulates realistic patterns (bulky items return and get damaged more, COD and Tier-3 pincodes RTO more) so the analysis logic can be demonstrated end to end.

## Business questions answered
1. What are the return and RTO rates by category, SKU, marketplace, zone and payment mode?
2. What is the true **net revenue and contribution margin** after returns, RTOs, fees and shipping?
3. Which SKUs are **loss-making** once returns are accounted for?
4. What are the main return reasons, and which are preventable?
5. How much more do COD orders RTO compared with prepaid?

## Sample findings (20,000 simulated orders, seed = 42)
| Metric | Result |
|---|---|
| Gross sales | Rs 16.6 Cr |
| Overall return rate / RTO rate | 19.4% / 7.3% |
| RTO rate: COD vs Prepaid | 13.0% vs 4.2% |
| Highest return-rate category | Cushion Covers (33.4%) |
| Direct cost of returns + RTOs | Rs 88.5 lakhs |
| Contribution margin | 9.2% of gross sales |
| Loss-making SKUs | 5 of 72 |

Running `main.py` saves charts to `reports/figures/` and summary tables to `reports/`.

## Methodology
- **Return rate** = returned orders / delivered orders
- **RTO rate** = RTO orders / shipped orders
- **Net revenue** = gross sales - cancelled - RTO - returned order value
- **COGS** counts goods sold plus returned/RTO goods that came back damaged (written off)
- **Contribution margin** = net revenue - COGS - (commission + forward & reverse shipping + payment fees + GST on fees)
- **Return cost** = fees burned + stock written off on returned/RTO orders

## Project structure
```
returns-rto-impact-analysis/
├── main.py                 # runs the full pipeline
├── requirements.txt
├── src/
│   ├── generate_data.py    # synthetic orders, returns, fees, SKU master
│   ├── metrics.py          # order economics, return/RTO metrics, waterfall
│   └── visuals.py          # matplotlib charts
├── tests/test_metrics.py   # unit tests for the margin logic
├── data/                   # generated CSVs (git-ignored)
└── reports/                # summary tables, key findings, figures
```

## How to run
```bash
git clone <your-repo-url>
cd returns-rto-impact-analysis
pip install -r requirements.txt
python main.py --regenerate      # generate data + run analysis
python -m pytest                 # run tests
```

## Roadmap
- [ ] Interactive Streamlit dashboard (upload orders and settlement files)
- [ ] Return-risk prediction model (logistic regression / random forest)
- [ ] Reconcile returns against marketplace settlement reports to detect missed refunds and fee overcharges
- [ ] Pincode-level COD restriction recommendations with estimated savings

## Tech stack
Python, pandas, NumPy, matplotlib, pytest
