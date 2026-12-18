"""Core analytics: order-level economics, return/RTO metrics, margin waterfall."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

FEE_COLUMNS = ["commission", "shipping_fee", "reverse_shipping_fee",
               "payment_gateway_fee", "gst_on_fees"]


def load_data(raw_dir: str | Path = "data/raw") -> dict:
    raw = Path(raw_dir)
    return {
        "orders": pd.read_csv(raw / "orders.csv", parse_dates=["order_date"]),
        "returns": pd.read_csv(raw / "returns.csv", parse_dates=["return_date"]),
        "fees": pd.read_csv(raw / "fees.csv"),
        "sku_master": pd.read_csv(raw / "sku_master.csv"),
    }


def compute_order_economics(data: dict) -> pd.DataFrame:
    """Join all tables and compute per-order revenue, cost and contribution margin.

    Order statuses:
      Delivered  - delivered and kept by the customer
      Returned   - delivered, then returned by the customer
      RTO        - return-to-origin (never delivered)
      Cancelled  - cancelled before shipping (no fees, no cost)
    """
    df = (data["orders"]
          .merge(data["sku_master"][["sku", "cost_price"]], on="sku", how="left")
          .merge(data["returns"][["order_id", "return_type", "return_reason",
                                  "item_condition", "refund_amount"]], on="order_id", how="left")
          .merge(data["fees"], on="order_id", how="left"))

    df["refund_amount"] = df["refund_amount"].fillna(0.0)
    df[FEE_COLUMNS] = df[FEE_COLUMNS].fillna(0.0)

    status = df["order_status"]
    df["gross_sales"] = df["selling_price"] * df["quantity"]
    df["cancelled_value"] = np.where(status == "Cancelled", df["gross_sales"], 0.0)
    df["rto_value"] = np.where(status == "RTO", df["gross_sales"], 0.0)
    df["returns_value"] = np.where(status == "Returned", df["gross_sales"], 0.0)
    df["net_revenue"] = df["gross_sales"] - df["cancelled_value"] - df["rto_value"] - df["returns_value"]

    # COGS: goods sold, plus goods lost because they came back damaged (can't be resold)
    sold = status == "Delivered"
    damaged = df["item_condition"] == "Damaged"
    df["cogs"] = np.where(sold | damaged, df["cost_price"] * df["quantity"], 0.0)

    df["total_fees"] = df[FEE_COLUMNS].sum(axis=1)
    df["contribution_margin"] = df["net_revenue"] - df["cogs"] - df["total_fees"]

    # Direct cost of a failed order = fees burned + damaged stock written off
    failed = status.isin(["Returned", "RTO"])
    df["return_cost"] = np.where(failed, df["total_fees"] + df["cogs"], 0.0)

    df["is_shipped"] = status != "Cancelled"
    df["is_delivered"] = status.isin(["Delivered", "Returned"])
    df["is_returned"] = status == "Returned"
    df["is_rto"] = status == "RTO"
    return df


def summarize(df: pd.DataFrame, by) -> pd.DataFrame:
    """Return rate, RTO rate and profitability grouped by one or more columns."""
    by = [by] if isinstance(by, str) else list(by)
    out = df.groupby(by).agg(
        orders=("order_id", "count"),
        shipped=("is_shipped", "sum"),
        delivered=("is_delivered", "sum"),
        returned=("is_returned", "sum"),
        rto=("is_rto", "sum"),
        gross_sales=("gross_sales", "sum"),
        net_revenue=("net_revenue", "sum"),
        return_cost=("return_cost", "sum"),
        contribution_margin=("contribution_margin", "sum"),
    ).reset_index()
    out["return_rate_pct"] = 100 * out["returned"] / out["delivered"].replace(0, np.nan)
    out["rto_rate_pct"] = 100 * out["rto"] / out["shipped"].replace(0, np.nan)
    out["cm_pct"] = 100 * out["contribution_margin"] / out["gross_sales"].replace(0, np.nan)
    return out.round(2)


def loss_making(summary: pd.DataFrame) -> pd.DataFrame:
    """Rows (e.g. SKUs) whose contribution margin is negative, worst first."""
    return summary[summary["contribution_margin"] < 0].sort_values("contribution_margin")


def margin_waterfall(df: pd.DataFrame) -> pd.DataFrame:
    """Gross sales -> net revenue -> contribution margin, as chartable steps."""
    s = df[["gross_sales", "cancelled_value", "rto_value", "returns_value", "net_revenue",
            "cogs", "commission", "shipping_fee", "reverse_shipping_fee",
            "payment_gateway_fee", "gst_on_fees", "contribution_margin"]].sum()
    steps = [
        ("Gross sales", s.gross_sales, "total"),
        ("Cancelled", -s.cancelled_value, "delta"),
        ("RTO", -s.rto_value, "delta"),
        ("Returns", -s.returns_value, "delta"),
        ("Net revenue", s.net_revenue, "total"),
        ("COGS", -s.cogs, "delta"),
        ("Commission", -s.commission, "delta"),
        ("Shipping (fwd+rev)", -(s.shipping_fee + s.reverse_shipping_fee), "delta"),
        ("Payment fees", -s.payment_gateway_fee, "delta"),
        ("GST on fees", -s.gst_on_fees, "delta"),
        ("Contribution margin", s.contribution_margin, "total"),
    ]
    return pd.DataFrame(steps, columns=["label", "value", "kind"])


def return_reason_pivot(df: pd.DataFrame) -> pd.DataFrame:
    """Customer-return reasons (count) by category."""
    returned = df[df["is_returned"]]
    return returned.pivot_table(index="category", columns="return_reason",
                                values="order_id", aggfunc="count", fill_value=0)


def monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    tmp = df.assign(month=df["order_date"].dt.to_period("M").astype(str))
    return summarize(tmp, "month")
