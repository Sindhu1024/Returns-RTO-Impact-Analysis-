"""Charts saved to reports/figures/."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BLUE, RED, GREY = "#2b6cb0", "#c53030", "#718096"


def _save(fig, out_dir, name):
    path = Path(out_dir) / name
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_return_rate_by_category(cat: pd.DataFrame, out_dir):
    d = cat.sort_values("return_rate_pct")
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(d["category"], d["return_rate_pct"], color=BLUE)
    ax.set_xlabel("Return rate (%) of delivered orders")
    ax.set_title("Return rate by category")
    return _save(fig, out_dir, "01_return_rate_by_category.png")


def plot_rto_cod_vs_prepaid(zone_pay: pd.DataFrame, out_dir):
    pv = zone_pay.pivot(index="zone", columns="payment_mode", values="rto_rate_pct")
    pv = pv.reindex(["Metro", "Tier-2", "Tier-3"])
    fig, ax = plt.subplots(figsize=(7, 5))
    pv.plot(kind="bar", ax=ax, color=[RED, BLUE], rot=0)
    ax.set_ylabel("RTO rate (%) of shipped orders")
    ax.set_xlabel("")
    ax.set_title("RTO rate: COD vs Prepaid, by zone")
    ax.legend(title="Payment mode")
    return _save(fig, out_dir, "02_rto_cod_vs_prepaid.png")


def plot_margin_waterfall(wf: pd.DataFrame, out_dir):
    fig, ax = plt.subplots(figsize=(11, 5.5))
    running = 0.0
    for i, row in wf.iterrows():
        v = row["value"] / 1e5  # ₹ lakhs
        if row["kind"] == "total":
            ax.bar(i, v, color=BLUE)
            running = v
            ax.text(i, v, f"{v:,.1f}", ha="center", va="bottom", fontsize=8)
        else:
            ax.bar(i, v, bottom=running, color=RED)
            ax.text(i, running + v / 2, f"{v:,.1f}", ha="center", va="center", fontsize=8, color="white")
            running += v
    ax.set_xticks(range(len(wf)))
    ax.set_xticklabels(wf["label"], rotation=35, ha="right")
    ax.set_ylabel("₹ lakhs")
    ax.set_title("Gross sales to contribution margin")
    return _save(fig, out_dir, "03_margin_waterfall.png")


def plot_worst_skus(sku: pd.DataFrame, out_dir, n: int = 10):
    d = sku.sort_values("contribution_margin").head(n).iloc[::-1]
    colors = [RED if v < 0 else GREY for v in d["contribution_margin"]]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(d["sku"], d["contribution_margin"] / 1e5, color=colors)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Contribution margin (₹ lakhs)")
    ax.set_title(f"Bottom {n} SKUs by contribution margin")
    return _save(fig, out_dir, "04_worst_skus.png")


def plot_return_reasons(pivot: pd.DataFrame, out_dir):
    fig, ax = plt.subplots(figsize=(10, 5.5))
    pivot.plot(kind="barh", stacked=True, ax=ax, colormap="tab20")
    ax.set_xlabel("Number of returned orders")
    ax.set_ylabel("")
    ax.set_title("Return reasons by category")
    ax.legend(fontsize=7, bbox_to_anchor=(1.01, 1), loc="upper left")
    return _save(fig, out_dir, "05_return_reasons.png")


def plot_monthly_trend(monthly: pd.DataFrame, out_dir):
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(monthly["month"], monthly["return_rate_pct"], marker="o", color=BLUE, label="Return rate")
    ax.plot(monthly["month"], monthly["rto_rate_pct"], marker="o", color=RED, label="RTO rate")
    ax.set_ylabel("%")
    ax.set_title("Monthly return and RTO rate")
    ax.tick_params(axis="x", rotation=45)
    ax.legend()
    return _save(fig, out_dir, "06_monthly_trend.png")
