import pandas as pd
import pytest

from src import metrics


@pytest.fixture
def tiny_data():
    orders = pd.DataFrame({
        "order_id": ["O1", "O2", "O3", "O4"],
        "order_date": pd.to_datetime(["2025-01-01"] * 4),
        "marketplace": ["Amazon"] * 4,
        "sku": ["A"] * 4,
        "category": ["Curtains"] * 4,
        "quantity": [1, 1, 1, 1],
        "selling_price": [1000.0] * 4,
        "payment_mode": ["Prepaid", "Prepaid", "COD", "Prepaid"],
        "customer_pincode": ["560001"] * 4,
        "zone": ["Metro"] * 4,
        "order_status": ["Delivered", "Returned", "RTO", "Cancelled"],
    })
    returns = pd.DataFrame({
        "return_id": ["R1", "R2"], "order_id": ["O2", "O3"],
        "return_date": pd.to_datetime(["2025-01-10"] * 2),
        "return_type": ["Customer Return", "RTO"],
        "return_reason": ["Colour mismatch", "Refused at delivery"],
        "item_condition": ["Damaged", "Resellable"],
        "refund_amount": [1000.0, 0.0],
    })
    fees = pd.DataFrame({
        "order_id": ["O1", "O2", "O3", "O4"],
        "commission": [100.0, 0, 0, 0], "shipping_fee": [50.0, 50, 50, 0],
        "reverse_shipping_fee": [0, 60.0, 50, 0], "payment_gateway_fee": [20.0, 20, 0, 0],
        "gst_on_fees": [30.0, 20, 10, 0],
    })
    sku_master = pd.DataFrame({"sku": ["A"], "cost_price": [400.0]})
    return {"orders": orders, "returns": returns, "fees": fees, "sku_master": sku_master}


def test_net_revenue_only_from_kept_orders(tiny_data):
    df = metrics.compute_order_economics(tiny_data)
    assert df["gross_sales"].sum() == 4000
    assert df["net_revenue"].sum() == 1000  # only O1 is kept


def test_contribution_margin_per_order(tiny_data):
    df = metrics.compute_order_economics(tiny_data).set_index("order_id")
    assert df.loc["O1", "contribution_margin"] == 1000 - 400 - 200  # revenue - cogs - fees
    assert df.loc["O2", "contribution_margin"] == 0 - 400 - 150     # damaged return: stock lost + fees
    assert df.loc["O3", "contribution_margin"] == -110               # RTO: fees only, stock resellable
    assert df.loc["O4", "contribution_margin"] == 0                  # cancelled: nothing


def test_rates(tiny_data):
    df = metrics.compute_order_economics(tiny_data)
    s = metrics.summarize(df.assign(all="all"), "all").iloc[0]
    assert s["return_rate_pct"] == 50.0       # 1 returned of 2 delivered
    assert round(s["rto_rate_pct"], 2) == 33.33  # 1 RTO of 3 shipped


def test_waterfall_reconciles(tiny_data):
    df = metrics.compute_order_economics(tiny_data)
    wf = metrics.margin_waterfall(df)
    assert wf.loc[wf.label == "Gross sales", "value"].iloc[0] + \
        wf.loc[wf.label.isin(["Cancelled", "RTO", "Returns"]), "value"].sum() == \
        wf.loc[wf.label == "Net revenue", "value"].iloc[0]
