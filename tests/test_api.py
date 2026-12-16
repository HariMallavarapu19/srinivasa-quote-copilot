from pathlib import Path
from fastapi.testclient import TestClient
import app.main as main_module
from app.store import ShopStore


def _get_isolated_client(tmp_path: Path, monkeypatch) -> TestClient:
    temp_store = ShopStore(db_path=str(tmp_path / "test_shop.db"))
    monkeypatch.setattr(main_module, "store", temp_store)
    return TestClient(main_module.app)


def test_empty_db_startup_and_crud(tmp_path: Path, monkeypatch):
    client = _get_isolated_client(tmp_path, monkeypatch)

    # 1. Starts completely empty (zero hardcoded catalog)
    res = client.get("/materials")
    assert res.status_code == 200
    assert res.json() == []

    # 2. Add custom item dynamically
    item_payload = {
        "item_code": "ITM-NAIL2",
        "name_en": "2-inch Wire Nails",
        "name_te": "2 అంగుళాల మేకులు",
        "category": "fasteners",
        "unit": "kg",
        "shelf_location": "Floor Bin 1",
        "dealer_cost_inr": 75.0,
        "selling_rate_inr": 100.0,
        "stock_qty": 50,
    }
    add_res = client.post("/materials", json=item_payload)
    assert add_res.status_code == 200
    assert len(client.get("/materials").json()) == 1

    # 3. Delete item
    del_res = client.delete("/materials/ITM-NAIL2")
    assert del_res.status_code == 200
    assert client.get("/materials").json() == []


def test_dynamic_fuzzy_matching_and_unlisted_custom_items(tmp_path: Path, monkeypatch):
    client = _get_isolated_client(tmp_path, monkeypatch)

    client.post(
        "/materials",
        json={
            "item_code": "ITM-SCR15",
            "name_en": "1.5 inch wood screws",
            "name_te": "1.5 అంగుళాల చెక్క స్క్రూలు",
            "category": "fasteners",
            "unit": "box",
            "shelf_location": "Drawer 1",
            "dealer_cost_inr": 90.0,
            "selling_rate_inr": 130.0,
            "stock_qty": 20,
        },
    )

    # Mixed request: 1 dynamic catalog item + 1 unlisted custom item with inline rate
    quote_res = client.post(
        "/generate-quote",
        json={
            "raw_text": "1.5 inch wood screws-10, special brass handle-2 @ 450",
            "customer_name": "Harish",
            "customer_phone": "9848011111",
            "advance_paid_inr": 500.0,
        },
    )
    assert quote_res.status_code == 200
    q = quote_res.json()

    assert len(q["lines"]) == 2
    assert q["lines"][0]["item_code"] == "ITM-SCR15"
    assert q["lines"][0]["line_total_inr"] == 1300.0
    assert q["lines"][0]["shelf_location"] == "Drawer 1"

    assert q["lines"][1]["is_custom"] is True
    assert q["lines"][1]["line_total_inr"] == 900.0
    assert q["subtotal_inr"] == 2200.0
    assert q["balance_due_inr"] == 1700.0
    assert Path(q["pdf_path"].lstrip("/")).exists()


def test_partial_balance_payment_and_quote_edit(tmp_path: Path, monkeypatch):
    client = _get_isolated_client(tmp_path, monkeypatch)

    q_res = client.post(
        "/generate-quote",
        json={
            "raw_text": "custom door lock-2 @ 500",
            "customer_name": "Vamsi",
            "advance_paid_inr": 200.0,
        },
    )
    quote = q_res.json()
    qid = quote["quote_id"]
    assert quote["balance_due_inr"] == 800.0

    # Record partial payment of Rs. 300
    pay_res = client.post(
        f"/quotes/{qid}/pay",
        json={"additional_payment_inr": 300.0, "mark_paid": False},
    )
    updated = pay_res.json()
    assert updated["advance_paid_inr"] == 500.0
    assert updated["balance_due_inr"] == 500.0
    assert updated["status"] == "INVOICED"

    # Settle remaining balance
    full_res = client.post(
        f"/quotes/{qid}/pay",
        json={"mark_paid": True},
    )
    settled = full_res.json()
    assert settled["balance_due_inr"] == 0.0
    assert settled["status"] == "PAID"