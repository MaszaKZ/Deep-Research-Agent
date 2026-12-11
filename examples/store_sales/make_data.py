"""Make a small sales table with known answers, for trying the agent's task mode.

  python examples/store_sales/make_data.py WORK_FOLDER

writes WORK_FOLDER/sales.csv, and expected.json beside this script (not in the
work folder, so the agent cannot read the answers). The data is generated from
a fixed seed. It has the faults a real export has: some exact duplicate rows
and some rows with no unit count, which a careful analysis has to deal with.
"""
import csv
import json
import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

REGIONS = {"North": 1.0, "South": 0.8, "East": 1.25, "West": 0.9}
PRODUCTS = {"Kettle": 32.0, "Toaster": 27.5, "Blender": 54.0, "Lamp": 18.0}


def rows(seed=7):
    rng = random.Random(seed)
    out, day = [], date(2025, 1, 1)
    for n in range(1, 721):
        day = date(2025, 1, 1) + timedelta(days=rng.randrange(181))  # January to June
        region = rng.choice(list(REGIONS))
        product = rng.choice(list(PRODUCTS))
        discount = rng.choice([0, 0, 0, 5, 10, 15, 20])
        growth = 1 + 0.08 * (day.month - 1)                           # sales rise through the half-year
        units = max(1, round(rng.gauss(6, 1.5) * REGIONS[region] * growth * (1 + discount / 40)))
        out.append({"order_id": f"A{n:04d}", "date": day.isoformat(), "region": region, "product": product,
                    "units": units, "unit_price": PRODUCTS[product], "discount_pct": discount})
    for r in rng.sample(out, 12):      # rows with the unit count missing
        r["units"] = ""
    out += [dict(r) for r in rng.sample(out, 15)]   # exact duplicates
    rng.shuffle(out)
    return out


def expected(table):
    seen, clean = set(), []
    for r in table:
        if r["order_id"] in seen or r["units"] == "":
            continue
        seen.add(r["order_id"])
        clean.append(r)
    revenue = lambda r: r["units"] * r["unit_price"] * (1 - r["discount_pct"] / 100)
    by_region, by_month, by_product = defaultdict(float), defaultdict(float), defaultdict(int)
    for r in clean:
        by_region[r["region"]] += revenue(r)
        by_month[r["date"][:7]] += revenue(r)
        by_product[r["product"]] += r["units"]
    with_d = [r["units"] for r in clean if r["discount_pct"] >= 15]
    without = [r["units"] for r in clean if r["discount_pct"] == 0]
    return {"rows_in_file": len(table), "duplicate_rows": len(table) - len({r["order_id"] for r in table}),
            "rows_missing_units": sum(1 for r in {r["order_id"]: r for r in table}.values() if r["units"] == ""),
            "rows_after_cleaning": len(clean), "total_revenue": round(sum(map(revenue, clean)), 2),
            "revenue_by_region": {k: round(v, 2) for k, v in sorted(by_region.items())},
            "top_region": max(by_region, key=by_region.get),
            "revenue_by_month": {k: round(v, 2) for k, v in sorted(by_month.items())},
            "top_product_by_units": max(by_product, key=by_product.get),
            "mean_units_discount_15_or_more": round(sum(with_d) / len(with_d), 2),
            "mean_units_no_discount": round(sum(without) / len(without), 2)}


if __name__ == "__main__":
    work = Path(sys.argv[1])
    work.mkdir(parents=True, exist_ok=True)
    table = rows()
    with open(work / "sales.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    Path(__file__).with_name("expected.json").write_text(json.dumps(expected(table), indent=1), encoding="utf-8")
    print(f"wrote {work / 'sales.csv'} ({len(table)} rows)")
