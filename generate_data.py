"""Generate SYNTHETIC marketplace order, returns, fee and SKU-master data.

No real company data is used anywhere in this project. The generator bakes in
realistic patterns (bulky items return/damage more, COD and Tier-3 pincodes RTO
more, a handful of problem SKUs) so the analysis has meaningful findings.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
SKUS_PER_CATEGORY = 8
START_DATE = "2025-01-01"

# category: (price_low, price_high, cost_ratio, weight_kg, is_bulky,
#            base_return_rate, damage_rate_on_return, commission_rate)
CATEGORY_CONFIG = {
    "Sofas":          (15000, 45000, 0.62, 35.0, True,  0.12, 0.35, 0.10),
    "Mattresses":     (6000,  25000, 0.58, 18.0, True,  0.10, 0.20, 0.09),
    "Wardrobes":      (9000,  30000, 0.60, 40.0, True,  0.14, 0.40, 0.10),
    "Curtains":       (500,   2500,  0.45, 0.8,  False, 0.18, 0.03, 0.14),
    "Cushion Covers": (250,   900,   0.40, 0.2,  False, 0.22, 0.02, 0.15),
    "Bedsheets":      (600,   2500,  0.48, 0.9,  False, 0.15, 0.02, 0.14),
    "Rugs":           (1200,  8000,  0.55, 3.5,  False, 0.13, 0.05, 0.12),
    "Wall Decor":     (400,   3500,  0.50, 1.2,  False, 0.16, 0.12, 0.13),
    "Table Lamps":    (700,   4000,  0.52, 1.5,  False, 0.11, 0.15, 0.12),
}

RETURN_REASONS = {
    "Sofas":          (["Damaged in transit", "Quality not as expected", "Wrong item", "Size/fit issue", "Changed mind"], [.30, .25, .10, .20, .15]),
    "Mattresses":     (["Too firm/soft", "Damaged in transit", "Quality not as expected", "Size/fit issue", "Changed mind"], [.35, .15, .20, .15, .15]),
    "Wardrobes":      (["Damaged in transit", "Missing parts", "Quality not as expected", "Size/fit issue", "Changed mind"], [.35, .20, .20, .15, .10]),
    "Curtains":       (["Colour mismatch", "Size/fit issue", "Quality not as expected", "Wrong item", "Changed mind"], [.30, .30, .20, .08, .12]),
    "Cushion Covers": (["Colour mismatch", "Size/fit issue", "Quality not as expected", "Wrong item", "Changed mind"], [.35, .25, .20, .08, .12]),
    "Bedsheets":      (["Colour mismatch", "Size/fit issue", "Quality not as expected", "Wrong item", "Changed mind"], [.25, .30, .25, .08, .12]),
    "Rugs":           (["Colour mismatch", "Size/fit issue", "Quality not as expected", "Damaged in transit", "Changed mind"], [.28, .27, .20, .10, .15]),
    "Wall Decor":     (["Damaged in transit", "Colour mismatch", "Quality not as expected", "Wrong item", "Changed mind"], [.30, .20, .25, .10, .15]),
    "Table Lamps":    (["Damaged in transit", "Not working", "Quality not as expected", "Wrong item", "Changed mind"], [.28, .22, .25, .10, .15]),
}

RTO_REASONS = (["Customer unavailable", "Refused at delivery", "Incorrect address", "Shipment undeliverable"],
               [.35, .35, .20, .10])

MARKETPLACES = ["Amazon", "Flipkart", "Myntra", "Meesho"]
MARKETPLACE_WEIGHTS = [0.40, 0.30, 0.15, 0.15]
MARKETPLACE_RETURN_FACTOR = {"Amazon": 1.0, "Flipkart": 1.0, "Myntra": 1.3, "Meesho": 1.25}
MARKETPLACE_COMMISSION_MULT = {"Amazon": 1.0, "Flipkart": 0.95, "Myntra": 1.1, "Meesho": 0.8}

ZONES = ["Metro", "Tier-2", "Tier-3"]
ZONE_WEIGHTS = [0.45, 0.35, 0.20]
COD_PROB = {"Metro": 0.25, "Tier-2": 0.38, "Tier-3": 0.55}
ZONE_RTO_EXTRA = {"Metro": 0.0, "Tier-2": 0.02, "Tier-3": 0.05}


def build_sku_master(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for category, cfg in CATEGORY_CONFIG.items():
        p_low, p_high, cost_ratio, weight, bulky, ret_rate, dmg_rate, _ = cfg
        for i in range(1, SKUS_PER_CATEGORY + 1):
            price = round(rng.uniform(p_low, p_high), -1)
            rows.append({
                "sku": f"{category[:3].upper()}-{i:03d}",
                "category": category,
                "product_name": f"{category} Model {i}",
                "list_price": price,
                "cost_price": round(price * (cost_ratio + rng.uniform(-0.05, 0.05)), 2),
                "weight_kg": round(weight * rng.uniform(0.8, 1.2), 2),
                "is_bulky": bulky,
                # hidden simulation parameters (dropped before saving)
                "_return_rate": ret_rate * rng.uniform(0.6, 1.6),
                "_damage_rate": dmg_rate,
            })
    sku = pd.DataFrame(rows)
    # Deliberately create a few problem SKUs: high returns + thinner margin
    problem = rng.choice(sku.index, size=6, replace=False)
    sku.loc[problem, "_return_rate"] *= 2.2
    sku.loc[problem, "cost_price"] = (sku.loc[problem, "cost_price"] * 1.15).round(2)
    return sku


def generate(n_orders: int = 20000, out_dir: str | Path = "data/raw", seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    sku = build_sku_master(rng)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # ---------------- Orders ----------------
    picked = sku.iloc[rng.integers(0, len(sku), n_orders)].reset_index(drop=True)
    bulky = picked["is_bulky"].to_numpy()
    quantity = np.where(bulky, 1, rng.choice([1, 2, 3, 4], size=n_orders, p=[.70, .20, .07, .03]))
    zone = rng.choice(ZONES, size=n_orders, p=ZONE_WEIGHTS)
    marketplace = rng.choice(MARKETPLACES, size=n_orders, p=MARKETPLACE_WEIGHTS)
    cod = rng.random(n_orders) < pd.Series(zone).map(COD_PROB).to_numpy()
    payment_mode = np.where(cod, "COD", "Prepaid")

    # Order outcome
    cancel_p = 0.04
    rto_p = 0.03 + 0.07 * cod + pd.Series(zone).map(ZONE_RTO_EXTRA).to_numpy()
    r = rng.random(n_orders)
    status = np.where(r < cancel_p, "Cancelled",
                      np.where(r < cancel_p + rto_p, "RTO", "Delivered")).astype(object)
    ret_p = np.clip(picked["_return_rate"].to_numpy()
                    * pd.Series(marketplace).map(MARKETPLACE_RETURN_FACTOR).to_numpy(), 0, 0.6)
    returned = (status == "Delivered") & (rng.random(n_orders) < ret_p)
    status[returned] = "Returned"

    orders = pd.DataFrame({
        "order_id": [f"ORD{100000 + i}" for i in range(n_orders)],
        "order_date": pd.Timestamp(START_DATE) + pd.to_timedelta(rng.integers(0, 365, n_orders), unit="D"),
        "marketplace": marketplace,
        "sku": picked["sku"],
        "category": picked["category"],
        "quantity": quantity,
        "selling_price": (picked["list_price"] * rng.uniform(0.90, 1.0, n_orders)).round(2),
        "payment_mode": payment_mode,
        "customer_pincode": rng.integers(110001, 700000, n_orders).astype(str),
        "zone": zone,
        "order_status": status,
    })

    # ---------------- Returns / RTO ----------------
    gross = orders["selling_price"] * orders["quantity"]
    rr_mask = orders["order_status"].isin(["Returned", "RTO"]).to_numpy()
    ret = orders.loc[rr_mask].copy()
    ret_gross = gross[rr_mask].to_numpy()
    is_rto = (ret["order_status"] == "RTO").to_numpy()
    damage_rate = picked.loc[rr_mask, "_damage_rate"].to_numpy()

    reasons = []
    for cat, rto_flag in zip(ret["category"], is_rto):
        opts, w = RTO_REASONS if rto_flag else RETURN_REASONS[cat]
        reasons.append(rng.choice(opts, p=w))

    damaged = np.where(is_rto, rng.random(len(ret)) < 0.06, rng.random(len(ret)) < damage_rate)
    days = np.where(is_rto, rng.integers(5, 13, len(ret)), rng.integers(7, 21, len(ret)))
    prepaid = (ret["payment_mode"] == "Prepaid").to_numpy()

    returns = pd.DataFrame({
        "return_id": [f"RET{i:06d}" for i in range(1, len(ret) + 1)],
        "order_id": ret["order_id"].to_numpy(),
        "return_date": ret["order_date"] + pd.to_timedelta(days, unit="D"),
        "return_type": np.where(is_rto, "RTO", "Customer Return"),
        "return_reason": reasons,
        "item_condition": np.where(damaged, "Damaged", "Resellable"),
        "refund_amount": np.where(is_rto & ~prepaid, 0.0, ret_gross).round(2),
    })

    # ---------------- Fees ----------------
    w_total = (picked["weight_kg"] * quantity).to_numpy()
    fwd_ship = np.where(bulky, 250 + 15 * w_total, 60 + 28 * w_total)
    comm_rate = (picked["category"].map(lambda c: CATEGORY_CONFIG[c][7]).to_numpy()
                 * pd.Series(marketplace).map(MARKETPLACE_COMMISSION_MULT).to_numpy())
    st = orders["order_status"].to_numpy()
    shipped = st != "Cancelled"
    delivered_kept = st == "Delivered"

    fees = pd.DataFrame({"order_id": orders["order_id"]})
    fees["commission"] = np.where(delivered_kept, gross * comm_rate, 0.0)
    fees["shipping_fee"] = np.where(shipped, fwd_ship, 0.0)
    fees["reverse_shipping_fee"] = np.select([st == "Returned", st == "RTO"],
                                             [fwd_ship * 1.2, fwd_ship * 1.0], 0.0)
    fees["payment_gateway_fee"] = np.where(~cod & shipped, gross * 0.02,
                                           np.where(cod & delivered_kept, 35.0, 0.0))
    fees["gst_on_fees"] = 0.18 * fees[["commission", "shipping_fee", "reverse_shipping_fee",
                                       "payment_gateway_fee"]].sum(axis=1)
    fees = fees.round(2)

    sku_master = sku.drop(columns=["_return_rate", "_damage_rate"])

    orders.to_csv(out_dir / "orders.csv", index=False)
    returns.to_csv(out_dir / "returns.csv", index=False)
    fees.to_csv(out_dir / "fees.csv", index=False)
    sku_master.to_csv(out_dir / "sku_master.csv", index=False)
    print(f"Generated {len(orders):,} orders, {len(returns):,} returns/RTOs -> {out_dir}")
    return {"orders": orders, "returns": returns, "fees": fees, "sku_master": sku_master}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate synthetic marketplace data")
    ap.add_argument("--orders", type=int, default=20000)
    ap.add_argument("--out", default="data/raw")
    args = ap.parse_args()
    generate(args.orders, args.out)
