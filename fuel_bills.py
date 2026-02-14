import argparse
import os
import sys
from collections import defaultdict
import subprocess
import tempfile
import shutil
from random import randint, randrange, choice, sample
from datetime import datetime, timedelta

def _wkhtmltoimage_available():
    return shutil.which("wkhtmltoimage") is not None

def _html_to_png_html2image(html, output_path, width=270):
    """Generate PNG from HTML using Chrome/Chromium (no wkhtmltopdf .pkg needed)."""
    from html2image import Html2Image
    out_dir = os.path.dirname(output_path) or "."
    out_name = os.path.basename(output_path)
    # Height must fit full receipt (logo + tables + footer) to avoid bottom crop
    # disable_logging=True suppresses Chrome's stderr (GCM, allocator warnings)
    hti = Html2Image(size=(width, 1600), output_path=out_dir, disable_logging=True)
    hti.screenshot(html_str=html, save_as=out_name)

def _html_to_png_subprocess(html, output_path, width=270):
    """Generate PNG from HTML using wkhtmltoimage (no imgkit required)."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False) as f:
        f.write(html)
        html_path = f.name
    try:
        subprocess.run([
            "wkhtmltoimage",
            "--width", str(width),
            "--disable-smart-width",
            html_path,
            output_path
        ], check=True, capture_output=True)
    finally:
        os.unlink(html_path)

# Set FUEL_BILLS_TEST=1 to generate HTML only (for CI/testing without imgkit/wkhtmltoimage)
_test_mode = os.environ.get("FUEL_BILLS_TEST") == "1"

try:
    import imgkit
    _has_imgkit = True
except ImportError:
    _has_imgkit = False

# Use imgkit only if wkhtmltoimage is available; otherwise try html2image (Chrome)
_use_imgkit = _has_imgkit and _wkhtmltoimage_available()

_use_html2image = False
if not _use_imgkit and not _wkhtmltoimage_available():
    try:
        import html2image  # noqa: F401
        _use_html2image = True
    except ImportError:
        if not _test_mode:
            print("PNG output requires one of: imgkit+wkhtmltoimage, wkhtmltoimage, or html2image.", file=sys.stderr)
            print("  Easiest (no .pkg, works when Security is locked by profile):", file=sys.stderr)
            print("    .venv/bin/pip install html2image   (uses Chrome/Chromium)", file=sys.stderr)
            print("  Or: install wkhtmltopdf .pkg from https://wkhtmltopdf.org/downloads.html", file=sys.stderr)
            sys.exit(1)

def random_with_N_digits(n):
    range_start = 10**(n-1)
    range_end = (10**n)-1
    return randint(range_start, range_end)

dsms = ["RAMESH", "ROSHAN", "MANISH", "ANIL", "RAJU", "SONU", "RAHUL", "RAVI", "RAJESH", "RINA", "NA"]
# Default Delhi petrol rate; override with --fuel-rate if not updated automatically
DEFAULT_FUEL_RATE = 94.72
target_price = [4012, 3278, 3550, 3090, 3300, 3350, 3289, 3500, 3000, 3300]

# Policy: Petrol/Diesel Reimbursement – INR 15,000 per month reimbursable (quarterly claim).
MONTHLY_REIMBURSEMENT_LIMIT = 15000
# Max volume per refill (typical car tank 41–42 L); no bill may exceed this
MAX_VOLUME_LITRES = 42

# Monthly total must fall in this range (policy)
MONTHLY_MIN = 15000
MONTHLY_MAX = 15200

def amounts_for_month(n_bills, target_sum=None, fuel_rate=None):
    """Pick n_bills amounts that sum to MONTHLY_MIN–MONTHLY_MAX, each volume <= MAX_VOLUME_LITRES."""
    fuel_rate = fuel_rate or DEFAULT_FUEL_RATE
    max_amount = int(MAX_VOLUME_LITRES * fuel_rate)
    # Base amounts from target_price that are within volume limit
    allowed = [a for a in target_price if a <= max_amount]
    # Add amounts in upper range so 4 bills can sum to 15000–15200
    min_per_bill = int(MONTHLY_MIN / n_bills)
    for a in range(min_per_bill, max_amount + 1, 50):
        if a not in allowed:
            allowed.append(a)
    allowed = sorted(allowed)
    if not allowed:
        allowed = [max_amount]
    for _ in range(150):
        amounts = [choice(allowed) for _ in range(n_bills)]
        s = sum(amounts)
        if MONTHLY_MIN <= s <= MONTHLY_MAX:
            return amounts
        if s < MONTHLY_MIN:
            shortfall = MONTHLY_MIN - s
            for _ in range(10):
                i = randrange(n_bills)
                old = amounts[i]
                larger = [a for a in allowed if a > old and a <= min(old + shortfall + 100, max_amount)]
                if larger:
                    amounts[i] = choice(larger)
                    s = sum(amounts)
                    if MONTHLY_MIN <= s <= MONTHLY_MAX:
                        return amounts
                    shortfall = max(0, MONTHLY_MIN - s)
        else:
            for _ in range(10):
                i = randrange(n_bills)
                old = amounts[i]
                excess = s - MONTHLY_MAX
                smaller = [a for a in allowed if a < old and a >= old - excess]
                if smaller:
                    amounts[i] = choice(smaller)
                    s = sum(amounts)
                    if MONTHLY_MIN <= s <= MONTHLY_MAX:
                        return amounts
    # Fallback: build amounts that sum to middle of range
    target = (MONTHLY_MIN + MONTHLY_MAX) // 2
    amounts = [target // n_bills] * n_bills
    s = sum(amounts)
    remainder = target - s
    for i in range(n_bills):
        if remainder <= 0:
            break
        add = min(remainder, max_amount - amounts[i])
        amounts[i] += add
        remainder -= add
    return amounts

def dates_in_month(year, month, num_bills, first_day=None, last_day=None):
    """Pick num_bills days spread across the period, always including first and last day
    so refills look realistic (e.g. utilise last day of short periods like Feb 14)."""
    import calendar
    _, last = calendar.monthrange(year, month)
    lo = first_day if first_day is not None else 1
    hi = last_day if last_day is not None else last
    pool = list(range(lo, hi + 1))
    if not pool:
        return []
    n = min(num_bills, len(pool))
    if n == 1:
        # Single refill: use last day of period (e.g. 14th for Feb 1–14)
        indices = [len(pool) - 1]
    else:
        # Include first day (start of period) and last day (end of period), spread the rest
        indices = sorted({round(i * (len(pool) - 1) / (n - 1)) for i in range(n)})
    days = [pool[i] for i in indices]
    return [datetime(year, month, day).date() for day in days]

def parse_args():
    parser = argparse.ArgumentParser(description="Generate fuel bill receipts (PNG or HTML).")
    parser.add_argument("--from", dest="from_date", metavar="DATE", default="2026-01-01",
                        help="Start date (YYYY-MM-DD). Default: 2026-01-01")
    parser.add_argument("--to", dest="to_date", metavar="DATE", default="2026-02-14",
                        help="End date (YYYY-MM-DD). Default: 2026-02-14")
    parser.add_argument("--bills-per-month", type=int, default=4, metavar="N",
                        help="Bills per month (~42L tank). Default: 4")
    parser.add_argument("--fuel-rate", type=float, default=DEFAULT_FUEL_RATE, metavar="RATE",
                        help="Petrol rate per litre (Delhi). Override if current price differs. Default: %.2f" % DEFAULT_FUEL_RATE)
    return parser.parse_args()

def build_variables_from_range(from_date, to_date, bills_per_month):
    """Build list of (date, time) dicts for bills in the given date range.
    Avoids consecutive refill dates across months (e.g. if Jan 31 is used, Feb 1 is not)."""
    variables = []
    start = datetime.strptime(from_date, "%Y-%m-%d").date()
    end = datetime.strptime(to_date, "%Y-%m-%d").date()
    if start > end:
        start, end = end, start
    prev_last_refill_date = None
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        first_day = start.day if (y, m) == (start.year, start.month) else None
        last_day = end.day if (y, m) == (end.year, end.month) else None
        # Effective first day of this month's period (1 if full month, else start day)
        lo = first_day if first_day is not None else 1
        # If previous month used its last day (e.g. Jan 31), skip this month's first day (Feb 1)
        if prev_last_refill_date is not None:
            period_start = datetime(y, m, lo).date()
            if prev_last_refill_date == period_start - timedelta(days=1):
                lo = lo + 1
        month_dates = dates_in_month(y, m, bills_per_month, lo, last_day)
        for d in month_dates:
            variables.append({
                "date": d.strftime("%d/%m/%Y"),
                "time": f"{randint(0, 23):02d}:{randint(0, 59):02d}"
            })
        if month_dates:
            prev_last_refill_date = max(month_dates)
        if m == 12:
            y, m = y + 1, 1
        else:
            m += 1
    return variables

args = parse_args()
fuel_rate = args.fuel_rate
variables = build_variables_from_range(args.from_date, args.to_date, args.bills_per_month)
if not variables:
    print("No bills to generate for the given date range.", file=sys.stderr)
    sys.exit(1)

master_dir = f"fuel_bills_{args.from_date[:4]}"
output_dir = f"{master_dir}/{args.from_date}_to_{args.to_date}"
print(f"Date range: {args.from_date} to {args.to_date} ({len(variables)} bills)")
print(f"Fuel rate: ₹{fuel_rate:.2f}/L (Delhi petrol)")
print(f"Output: {output_dir}/ ({'HTML' if _test_mode else 'PNG'})")
print("Processing...")
options = {'width': 270, 'disable-smart-width': ''}
css = """
html, body{
  margin: 0;
  padding: 0;
  min-height: 100%;
  height: auto;
  width: 270px !important;
  font-family: 'Courier New', Courier, 'Lucida Console', monospace;
  font-weight: 400;
  font-size: 12px;
  line-height: 1.4;
  color: #000;
  -webkit-font-smoothing: none;
}
.shell{
  width: 270px !important;
  height: 100%;
}
.bill{
  background: #fafafa;
  width: 250px !important;
  padding: 6px 5px;
  border: 1px solid #000;
  font-family: inherit;
  font-weight: 400;
  line-height: 1.4;
}
.center{
  text-align: center;
}
.logo img{
  width: 150px;
  height: 180px;
  display: block;
  margin: 0 auto;
}
hr{
  border: none;
  border-top: 2px dashed #000;
  margin: 6px 0;
}
table.t1, table.t2{
  width: 100%;
  font-family: inherit;
  font-weight: 400;
  line-height: 1.4;
}
table.t1 tbody tr td, table.t2 tbody tr td{
  padding: 2px 0;
}
.t1>tbody>tr td:nth-child(2){
  text-align: right;
}
.t2>tbody>tr td:nth-child(2){
  text-align: right;
}
"""
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

# Assign filenames by month name + sort number (e.g. Jan-1, Jan-2, Feb-1)
MONTH_ABBREV = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

def _sort_key(v):
    d, m, y = v['date'].split('/')
    return (int(y), int(m), int(d), v['time'])

sorted_indices = sorted(range(len(variables)), key=lambda i: _sort_key(variables[i]))
month_rank = {}
filename_by_index = {}
for i in sorted_indices:
    v = variables[i]
    day, month, year = v['date'].split('/')
    ym = (int(year), int(month))
    month_rank[ym] = month_rank.get(ym, 0) + 1
    month_name = MONTH_ABBREV[int(month)]
    filename_by_index[i] = f"{month_name}-{month_rank[ym]}"

# Assign amounts per month so 4 bills sum to ~₹15,000 (policy)
by_month = defaultdict(list)
for i in range(len(variables)):
    day, month, year = variables[i]['date'].split('/')
    by_month[(int(year), int(month))].append(i)
for ym, indices in by_month.items():
    indices_sorted = sorted(indices, key=lambda i: _sort_key(variables[i]))
    amounts = amounts_for_month(len(indices_sorted), fuel_rate=fuel_rate)
    for k, idx in enumerate(indices_sorted):
        variables[idx]['amount'] = amounts[k]

for i, variable in enumerate(variables):
    variable['css']=css
    variable['inv'] = random_with_N_digits(6)
    variable['dsm'] = choice(dsms)
    variable['bay'] = random_with_N_digits(2)
    variable['nozl'] = random_with_N_digits(2)
    variable['fuel_rate'] = fuel_rate
    variable['vol'] = min(MAX_VOLUME_LITRES, round(variable['amount'] / fuel_rate, 2))
    html = """
    <style>
    {css}
    </style>
    <div class="shell">
    <div class="bill">
        <div class="center logo">
        <img src="https://cdn.freebiesupply.com/logos/large/2x/bharat-petroleum-logo-png-transparent.png">
        </div>
        <div class="center">
        Bharat Petroleum <br />
        CIN No<br />
        MK909127401299827346634243<br />
        BPCL Shokeen Petro <br />
        OPP Somes Vihar colony, Najafgarh Delhi <br />
        </div>
        <hr />
        <table class="t1">
        <tbody>
            <tr>
            <td>{date}</td>
            <td>{time}</td>
            </tr>
            <tr>
            <td>VAT TIN NO:</td>
            <td>512760164158</td>
            </tr>
            <tr>
            <td>DSM:</td>
            <td>{dsm}</td>
            </tr>
            <tr>
            <td>INV#:</td>
            <td>{inv}</td>
            </tr>
            <tr>
            <td>BAY NOZL#:</td>
            <td>{bay}/{nozl}</td>
            </tr>
            <tr>
            <td>VEH SEG:</td>
            <td>UNKNOWN</td>
            </tr>
            <tr>
            <td>VEH#</td>
            <td>DL9CBG3736</td>
            </tr>
            <tr>
            <td>MODE:</td>
            <td>CASH</td>
            </tr>
        </tbody>
        </table>
        <hr />
        <table class="t2">
        <tbody>
            <tr>
            <td>PRODUCT:</td>
            <td>PETROL</td>
            </tr>
            <tr>
            <td>RATE/LTR.:</td>
            <td>{fuel_rate}</td>
            </tr>
            <tr>
            <td>AMOUNT(RS.):</td>
            <td>{amount}</td>
            </tr>
            <tr>
            <td>VOLUME(LTR.):</td>
            <td>{vol}</td>
            </tr>
        </tbody>
        </table>
        <br />
        <br />
        <br />
        <br />
        <hr />
        <div class="center">
        SAVE FUEL YAANI <br />
        SAVE MONEY !!<br />
        THANK YOU !!<br />
        THANKS FOR FUELLING<br />
        WITH US. YOU CAN NOW<br />
        CALL US ON 1800 22<br />
        6344 (TOLL-FREE) FOR<br />
        QUERIES/COMPLAINTS ON<br />
        BPCL PETROL PUMPS, MAK<br />
        LUBRICANTS OR INOL. <br />
        PRODUCTS
        </div>

    </div>
    </div>
    """.format(**variable)
    # Name files by month and sort number: Jan-1, Jan-2, Feb-1, ...
    base_name = filename_by_index[i]
    ext = 'html' if _test_mode else 'png'
    out_name = f"{base_name}.{ext}"
    out_path = f'{output_dir}/{out_name}'
    n, total = i + 1, len(variables)
    print(f"  [{n:>{len(str(total))}}/{total}] {out_name}", flush=True)
    if _test_mode:
        with open(out_path, 'w') as f:
            f.write(html)
    elif _use_imgkit:
        imgkit.from_string(html, out_path, options=options)
    elif _use_html2image:
        _html_to_png_html2image(html, out_path, width=options['width'])
    else:
        _html_to_png_subprocess(html, out_path, width=options['width'])
print("")
if _test_mode:
    print(f"Done (test mode): {len(variables)} HTML bills written to {output_dir}/ (e.g. Jan-1.html, Feb-1.html)")
else:
    print(f"Done: {len(variables)} PNG bills written to {output_dir}/ (e.g. Jan-1.png, Jan-2.png, Feb-1.png)")
