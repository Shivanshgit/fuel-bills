# Fuel Bills Generator

Generates fuel (petrol) receipt images for Bharat Petroleum, with policy-aware amounts and date logic.

## Features

- **Date range:** `--from` and `--to` (YYYY-MM-DD); bills spread across months with no consecutive cross-month dates (e.g. no Jan 31 + Feb 1).
- **Monthly total:** ₹15,000–₹15,200 (policy band); 4 bills per month; each bill ≤ 42 L.
- **Output:** PNG (via imgkit or html2image) or HTML; files named by month (e.g. `Jan-1.png`); folder `fuel_bills_YYYY/YYYY-MM-DD_to_YYYY-MM-DD/`.
- **Fuel rate:** `--fuel-rate` (default Delhi rate); overridable.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
# For PNG: install html2image (uses Chrome) or imgkit + wkhtmltoimage
pip install html2image
```

## Usage

```bash
# Default: 2026-01-01 to 2026-02-14, 4 bills/month
python fuel_bills.py

# Custom range and fuel rate
python fuel_bills.py --from 2026-01-01 --to 2026-03-31 --fuel-rate 94.72

# Preview sample amounts/volumes only
python sample_bills_preview.py
```

## Options

- `--from DATE`, `--to DATE` — Bill date range.
- `--bills-per-month N` — Bills per month (default 4).
- `--fuel-rate RATE` — Petrol rate per litre (default 94.72).

Output is written under `fuel_bills_<year>/<from>_to_<to>/`.
