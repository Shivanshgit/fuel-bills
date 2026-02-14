"""Preview sample bill amounts and volumes with current logic (no PNG/HTML)."""
import sys
sys.path.insert(0, ".")
from random import choice, randrange

target_price = [4012, 3278, 3550, 3090, 3300, 3350, 3289, 3500, 3000, 3300]
MONTHLY_MIN = 15000
MONTHLY_MAX = 15200
DEFAULT_FUEL_RATE = 94.72
MAX_VOLUME_LITRES = 42

def amounts_for_month(n_bills, fuel_rate=94.72):
    max_amount = int(MAX_VOLUME_LITRES * fuel_rate)
    allowed = [a for a in target_price if a <= max_amount]
    min_per_bill = int(MONTHLY_MIN / n_bills)
    for a in range(min_per_bill, max_amount + 1, 50):
        if a not in allowed:
            allowed.append(a)
    allowed = sorted(allowed)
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

fuel_rate = 94.72
n_bills = 4

print("Sample bills with current logic")
print("=" * 50)
print(f"Fuel rate: ₹{fuel_rate}/L  |  Max volume per bill: {MAX_VOLUME_LITRES} L")
print(f"Monthly range: ₹{MONTHLY_MIN} – ₹{MONTHLY_MAX}  |  Bills per month: {n_bills}")
print()

for month in ["January", "February"]:
    amounts = amounts_for_month(n_bills, fuel_rate)
    volumes = [min(MAX_VOLUME_LITRES, round(a / fuel_rate, 2)) for a in amounts]
    print(f"  {month}:")
    print("  Bill | Amount (₹) | Volume (L)")
    print("  -----|------------|----------")
    for i, (a, v) in enumerate(zip(amounts, volumes), 1):
        print(f"    {i}  |   {a:>6}   |   {v:>5.2f}")
    print(f"  -----|------------|----------")
    print(f"  Total|   {sum(amounts):>6}   |   {sum(volumes):>5.2f}")
    print()
