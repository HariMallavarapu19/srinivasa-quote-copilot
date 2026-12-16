import sqlite3
from pathlib import Path
from typing import Optional
from app.schemas import MaterialItem, QuoteSummary


DEMO_SEED_ITEMS = [
    MaterialItem(
        item_code="DEMO-PLY18",
        name_en="18mm Marine Plywood (8x4 ft)",
        name_te="18mm మెరైన్ ప్లైవుడ్ షీట్",
        category="plywood",
        unit="sheet",
        shelf_location="Back Godown - Rack A1",
        dealer_cost_inr=2650.0,
        selling_rate_inr=3100.0,
        stock_qty=18,
    ),
    MaterialItem(
        item_code="DEMO-DOOR",
        name_en="Teakwood Main Door (Per Sq.Ft)",
        name_te="టేకు మెయిన్ డోర్ (చదరపు అడుగు)",
        category="doors_windows",
        unit="sq_ft",
        shelf_location="Door Stand - Left Wall",
        dealer_cost_inr=520.0,
        selling_rate_inr=650.0,
        stock_qty=120,
    ),
    MaterialItem(
        item_code="DEMO-SCR15",
        name_en="1.5-inch Wood Screw (Box of 100)",
        name_te="1.5 అంగుళాల చెక్క స్క్రూలు (100 బాక్స్)",
        category="fasteners",
        unit="box",
        shelf_location="Counter Drawer 1 - Slot A",
        dealer_cost_inr=95.0,
        selling_rate_inr=130.0,
        stock_qty=30,
    ),
]


class ShopStore:
    def __init__(self, db_path: str = "data/shop.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS material_rates (
                    item_code TEXT PRIMARY KEY,
                    name_en TEXT NOT NULL,
                    name_te TEXT NOT NULL,
                    category TEXT NOT NULL,
                    unit TEXT NOT NULL,
                    shelf_location TEXT NOT NULL,
                    dealer_cost_inr REAL NOT NULL,
                    selling_rate_inr REAL NOT NULL,
                    stock_qty INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS quotes (
                    quote_id TEXT PRIMARY KEY,
                    customer_name TEXT NOT NULL,
                    customer_phone TEXT NOT NULL,
                    status TEXT NOT NULL,
                    subtotal_inr REAL NOT NULL,
                    estimated_total_profit_inr REAL NOT NULL,
                    advance_paid_inr REAL NOT NULL,
                    balance_due_inr REAL NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def seed_demo_items(self) -> list[MaterialItem]:
        return self.bulk_upsert_materials(DEMO_SEED_ITEMS)

    def list_materials(self, search: str = "") -> list[MaterialItem]:
        query = f"%{search.strip().lower()}%"
        with self._connect() as conn:
            if search.strip():
                rows = conn.execute(
                    """
                    SELECT * FROM material_rates
                    WHERE LOWER(name_en) LIKE ?
                       OR LOWER(name_te) LIKE ?
                       OR LOWER(category) LIKE ?
                       OR LOWER(shelf_location) LIKE ?
                       OR LOWER(item_code) LIKE ?
                    ORDER BY category, name_en
                    """,
                    (query, query, query, query, query),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM material_rates ORDER BY category, name_en"
                ).fetchall()
        return [MaterialItem(**dict(r)) for r in rows]

    def get_material(self, item_code: str) -> Optional[MaterialItem]:
        if not item_code:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM material_rates WHERE item_code = ?", (item_code,)
            ).fetchone()
        return MaterialItem(**dict(row)) if row else None

    def upsert_material(self, item: MaterialItem) -> MaterialItem:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO material_rates (
                    item_code, name_en, name_te, category, unit,
                    shelf_location, dealer_cost_inr, selling_rate_inr, stock_qty
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_code) DO UPDATE SET
                    name_en=excluded.name_en,
                    name_te=excluded.name_te,
                    category=excluded.category,
                    unit=excluded.unit,
                    shelf_location=excluded.shelf_location,
                    dealer_cost_inr=excluded.dealer_cost_inr,
                    selling_rate_inr=excluded.selling_rate_inr,
                    stock_qty=excluded.stock_qty
                """,
                (
                    item.item_code,
                    item.name_en,
                    item.name_te,
                    item.category,
                    item.unit,
                    item.shelf_location,
                    item.dealer_cost_inr,
                    item.selling_rate_inr,
                    item.stock_qty,
                ),
            )
        return item

    def bulk_upsert_materials(self, items: list[MaterialItem]) -> list[MaterialItem]:
        for item in items:
            self.upsert_material(item)
        return items

    def delete_material(self, item_code: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM material_rates WHERE item_code = ?", (item_code,)
            )
        return cur.rowcount > 0

    def save_quote(self, quote: QuoteSummary) -> QuoteSummary:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO quotes (
                    quote_id, customer_name, customer_phone, status,
                    subtotal_inr, estimated_total_profit_inr,
                    advance_paid_inr, balance_due_inr, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(quote_id) DO UPDATE SET
                    customer_name=excluded.customer_name,
                    customer_phone=excluded.customer_phone,
                    status=excluded.status,
                    subtotal_inr=excluded.subtotal_inr,
                    estimated_total_profit_inr=excluded.estimated_total_profit_inr,
                    advance_paid_inr=excluded.advance_paid_inr,
                    balance_due_inr=excluded.balance_due_inr,
                    payload_json=excluded.payload_json
                """,
                (
                    quote.quote_id,
                    quote.customer_name,
                    quote.customer_phone,
                    quote.status,
                    quote.subtotal_inr,
                    quote.estimated_total_profit_inr,
                    quote.advance_paid_inr,
                    quote.balance_due_inr,
                    quote.model_dump_json(),
                ),
            )
        return quote

    def list_quotes(self) -> list[QuoteSummary]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM quotes ORDER BY created_at DESC"
            ).fetchall()
        return [QuoteSummary.model_validate_json(r["payload_json"]) for r in rows]

    def get_quote(self, quote_id: str) -> Optional[QuoteSummary]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM quotes WHERE quote_id = ?", (quote_id,)
            ).fetchone()
        return QuoteSummary.model_validate_json(row["payload_json"]) if row else None