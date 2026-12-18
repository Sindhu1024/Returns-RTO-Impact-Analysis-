"""Run the full pipeline: generate data -> compute metrics -> save tables, charts, findings.

Usage:
    python main.py                  # use existing data/raw if present
    python main.py --regenerate     # rebuild synthetic data first
    python main.py --orders 50000 --regenerate
"""
import argparse
from pathlib import Path

from src import generate_data, metrics, visuals

RAW, PROCESSED = Path("data/raw"), Path("data/processed")
REPORTS, FIGURES = Path("reports"), Path("reports/figures")


def main(n_orders: int, regenerate: bool) -> None:
    for p in (RAW, PROCESSED, FIGURES):
        p.mkdir(parents=True, exist_ok=True)

    if regenerate or not (RAW / "orders.csv").exists():
        generate_data.generate(n_orders, RAW)

    df = metrics.compute_order_economics(metrics.load_data(RAW))
    df.to_csv(PROCESSED / "order_economics.csv", index=False)

    sku = metrics.summarize(df, ["sku", "category"])
    cat = metrics.summarize(df, "category")
    mkt = metrics.summarize(df, "marketplace")
    pay = metrics.summarize(df, "payment_mode")
    zone_pay = metrics.summarize(df, ["zone", "payment_mode"])
    losers = metrics.loss_making(sku)
    waterfall = metrics.margin_waterfall(df)
    reasons = metrics.return_reason_pivot(df)
    monthly = metrics.monthly_trend(df)

    for name, table in {"sku_summary": sku, "category_summary": cat, "marketplace_summary": mkt,
                        "payment_mode_summary": pay, "loss_making_skus": losers}.items():
        table.to_csv(REPORTS / f"{name}.csv", index=False)

    visuals.plot_return_rate_by_category(cat, FIGURES)
    visuals.plot_rto_cod_vs_prepaid(zone_pay, FIGURES)
    visuals.plot_margin_waterfall(waterfall, FIGURES)
    visuals.plot_worst_skus(sku, FIGURES)
    visuals.plot_return_reasons(reasons, FIGURES)
    visuals.plot_monthly_trend(monthly, FIGURES)

    # ---- Key findings ----
    total = metrics.summarize(df.assign(all="all"), "all").iloc[0]
    cod = pay.set_index("payment_mode")
    worst_cat = cat.sort_values("return_rate_pct", ascending=False).iloc[0]
    lines = [
        f"Orders analysed: {int(total.orders):,} | Gross sales: Rs {total.gross_sales/1e7:,.2f} Cr",
        f"Overall return rate: {total.return_rate_pct:.1f}% | Overall RTO rate: {total.rto_rate_pct:.1f}%",
        f"RTO rate - COD: {cod.loc['COD','rto_rate_pct']:.1f}% vs Prepaid: {cod.loc['Prepaid','rto_rate_pct']:.1f}%",
        f"Highest return-rate category: {worst_cat.category} ({worst_cat.return_rate_pct:.1f}%)",
        f"Direct cost of returns + RTOs: Rs {total.return_cost/1e5:,.1f} lakhs",
        f"Net contribution margin: {total.cm_pct:.1f}% of gross sales",
        f"Loss-making SKUs: {len(losers)} of {len(sku)}",
    ]
    if len(losers):
        w = losers.iloc[0]
        lines.append(f"Worst SKU: {w.sku} ({w.category}) - margin Rs {w.contribution_margin/1e5:,.2f} lakhs, "
                     f"return rate {w.return_rate_pct:.1f}%")
    (REPORTS / "key_findings.txt").write_text("\n".join(lines))
    print("\nKEY FINDINGS\n" + "-" * 12)
    print("\n".join(lines))
    print(f"\nTables -> {REPORTS}/ | Charts -> {FIGURES}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--orders", type=int, default=20000)
    ap.add_argument("--regenerate", action="store_true")
    a = ap.parse_args()
    main(a.orders, a.regenerate)
