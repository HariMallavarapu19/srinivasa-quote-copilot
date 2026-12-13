import json
import sqlite3
from pathlib import Path
from typing import Optional
from app.schemas import MaterialItem,QuoteSummary

SEED_CATALOG=[
    MaterialItem(
        item_code="PLY-18MR",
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
        item_code="PLY-12COM",
        name_en="12mm Commercial Plywood (8x4 ft)",
        name_te="12mm కమర్షియల్ ప్లైవుడ్ షీట్",
        category="plywood",
        unit="sheet",
        shelf_location="Back Godown - Rack A2",
        dealer_cost_inr=1650.0,
        selling_rate_inr=1980.0,
        stock_qty=25,
    ),
    MaterialItem(
        item_code="DOOR-TEAK",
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
        item_code="WIN-UPVC",
        name_en="UPVC Sliding Window (Per Sq.Ft)",
        name_te="UPVC స్లైడింగ్ కిటికీ (చదరపు అడుగు)",
        category="doors_windows",
        unit="sq_ft",
        shelf_location="Window Section - Bay 2",
        dealer_cost_inr=340.0,
        selling_rate_inr=430.0,
        stock_qty=90,
    ),
    MaterialItem(
        item_code="HW-HINGE5",
        name_en="5-inch Brass Door Hinge",
        name_te="5 అంగుళాల ఇత్తడి కీలు (Brass Hinge)",
        category="hardware",
        unit="piece",
        shelf_location="Almirah 1 - Shelf 2 (Box B4)",
        dealer_cost_inr=135.0,
        selling_rate_inr=180.0,
        stock_qty=40,
    ),
    MaterialItem(
        item_code="HW-LOCK1",
        name_en="Mortise Main Door Lock Set",
        name_te="మెయిన్ డోర్ లాక్ సెట్",
        category="hardware",
        unit="piece",
        shelf_location="Almirah 1 - Top Shelf",
        dealer_cost_inr=980.0,
        selling_rate_inr=1250.0,
        stock_qty=12,
    ),
    MaterialItem(
        item_code="EL-WIRE15",
        name_en="1.5 sq.mm Copper House Wire (Meter)",
        name_te="1.5mm కాపర్ కరెంట్ వైర్ (మీటర్)",
        category="electricals",
        unit="meter",
        shelf_location="Electrical Rack - Middle Row",
        dealer_cost_inr=18.0,
        selling_rate_inr=24.0,
        stock_qty=300,
    ),
    MaterialItem(
        item_code="EL-SWBOX",
        name_en="6-Module Modular Switch Board Set",
        name_te="6-మాడ్యూల్ స్విచ్ బోర్డు సెట్",
        category="electricals",
        unit="piece",
        shelf_location="Electrical Rack - Bottom Drawer",
        dealer_cost_inr=260.0,
        selling_rate_inr=340.0,
        stock_qty=15,
    ),
    MaterialItem(
        item_code="PNT-WOOD1",
        name_en="PU Wood Polish Clear Gloss (1 Liter)",
        name_te="వుడ్ పాలిష్ క్లియర్ గ్లాస్ (1 లీటర్)",
        category="paint",
        unit="liter",
        shelf_location="Paint Corner - Rack P1",
        dealer_cost_inr=490.0,
        selling_rate_inr=620.0,
        stock_qty=14,
    ),
    MaterialItem(
        item_code="PNT-WALL4",
        name_en="Interior Emulsion Wall Paint (4 Liter)",
        name_te="గోడ పెయింట్ ఎమల్షన్ (4 లీటర్లు)",
        category="paint",
        unit="piece",
        shelf_location="Paint Corner - Floor Stack",
        dealer_cost_inr=1120.0,
        selling_rate_inr=1380.0,
        stock_qty=4,
    ),
    MaterialItem(
        item_code="FST-SCR15",
        name_en="1.5-inch Wood Screw (Box of 100)",
        name_te="1.5 అంగుళాల చెక్క స్క్రూలు (100 బాక్స్)",
        category="fasteners",
        unit="box",
        shelf_location="Counter Drawer 1 - Slot A",
        dealer_cost_inr=95.0,
        selling_rate_inr=130.0,
        stock_qty=30,
    ),
    MaterialItem(
        item_code="FST-SCR25",
        name_en="2.5-inch Gypsum / Wood Screw (Box of 100)",
        name_te="2.5 అంగుళాల జిప్సమ్ / చెక్క స్క్రూలు (100 బాక్స్)",
        category="fasteners",
        unit="box",
        shelf_location="Counter Drawer 1 - Slot B",
        dealer_cost_inr=135.0,
        selling_rate_inr=180.0,
        stock_qty=22,
    ),
    MaterialItem(
        item_code="FST-SCR35",
        name_en="3.5-inch Heavy Wood Screw (Box of 50)",
        name_te="3.5 అంగుళాల హెవీ చెక్క స్క్రూలు (50 బాక్స్)",
        category="fasteners",
        unit="box",
        shelf_location="Counter Drawer 1 - Slot C",
        dealer_cost_inr=120.0,
        selling_rate_inr=160.0,
        stock_qty=18,
    ),
    MaterialItem(
        item_code="FST-BLT3",
        name_en="3-inch MS Hex Bolt & Nut (Pack of 10)",
        name_te="3 అంగుళాల ఇనుప బోల్ట్ & నట్ (10 ప్యాక్)",
        category="fasteners",
        unit="pack",
        shelf_location="Hardware Rack B - Bin 1",
        dealer_cost_inr=65.0,
        selling_rate_inr=90.0,
        stock_qty=25,
    ),
    MaterialItem(
        item_code="FST-BLT6",
        name_en="6-inch Door Frame Anchor Bolt (Piece)",
        name_te="6 అంగుళాల డోర్ ఫ్రేమ్ యాంకర్ బోల్ట్ (పీస్)",
        category="fasteners",
        unit="piece",
        shelf_location="Hardware Rack B - Bin 2",
        dealer_cost_inr=18.0,
        selling_rate_inr=28.0,
        stock_qty=60,
    ),
    MaterialItem(
        item_code="FST-TWR6",
        name_en="6-inch SS Tower Bolt (Door Latch)",
        name_te="6 అంగుళాల స్టీల్ టవర్ బోల్ట్ (గడియ)",
        category="fasteners",
        unit="piece",
        shelf_location="Almirah 1 - Shelf 3 (Box C1)",
        dealer_cost_inr=85.0,
        selling_rate_inr=120.0,
        stock_qty=20,
    ),
    MaterialItem(
        item_code="FST-TWR10",
        name_en="10-inch Heavy Brass Tower Bolt (Main Door)",
        name_te="10 అంగుళాల ఇత్తడి టవర్ బోల్ట్ (మెయిన్ డోర్)",
        category="fasteners",
        unit="piece",
        shelf_location="Almirah 1 - Shelf 3 (Box C2)",
        dealer_cost_inr=260.0,
        selling_rate_inr=340.0,
        stock_qty=10,
    ),
    MaterialItem(
        item_code="FST-NAIL2",
        name_en="2-inch Wire Nails (Per Kg)",
        name_te="2 అంగుళాల మేకులు (కిలో)",
        category="fasteners",
        unit="kg",
        shelf_location="Floor Bin - Under Counter Left",
        dealer_cost_inr=78.0,
        selling_rate_inr=100.0,
        stock_qty=45,
    )
]


class ShopStore:
    def __init__(self,db_path:str="data/shop.db"):
        self.db_path=Path(db_path)
        self.db_path.parent.mkdir(parents=True,exist_ok=True)
        self._init_db()
        self._seed_if_empty()

    def _connect(self)->sqlite3.Connection:
        conn=sqlite3.connect(self.db_path)
        conn.row_factory=sqlite3.Row
        return conn

    def _init_db(self)->None:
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
    def _seed_if_empty(self)->None:
        with self._connect() as conn:
            count=conn.execute("SELECT COUNT(*) FROM material_rates").fetchone()[0]
            if count==0:
                for item in SEED_CATALOG:
                    self.upsert_material(item)

    def list_materials(self,search:str="")-> list[MaterialItem]:
        query=f"%{search.strip().lower()}%"
        with self._connect() as conn:
            if search.strip():
                rows=conn.execute(
                    """
                    SELECT * FROM material_rates
                    WHERE LOWER(name_en) LIKE ?
                       OR LOWER(name_te) LIKE ?
                       OR LOWER(category) LIKE ?
                       OR LOWER(shelf_location) LIKE ?
                    ORDER BY category, name_en
                    """,
                    (query,query,query,query)
                ).fetchall()
            else:
                rows=conn.execute(
                    "SELECT * FROM material_rates ORDER BY category, name_en"
                ).fetchall()

        return [MaterialItem(**dict(r)) for r in rows]

    def get_material(self,item_code:str)->Optional[MaterialItem]:
        with self._connect() as conn:
            row=conn.execute(
                "SELECT * FROM material_rates WHERE item_code=?",(item_code,)
            ).fetchone()

        return MaterialItem(**dict(row)) if row else None

    def upsert_material(self,item:MaterialItem)->MaterialItem:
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

    def save_quote(self,quote:QuoteSummary)->QuoteSummary:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO quotes (
                    quote_id, customer_name, customer_phone, status,
                    subtotal_inr, estimated_total_profit_inr,
                    advance_paid_inr, balance_due_inr, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(quote_id) DO UPDATE SET
                    status=excluded.status,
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

    def list_quotes(self)->list[QuoteSummary]:
        with self._connect() as conn:
            rows=conn.execute(
                "SELECT payload_json FROM quotes ORDER BY created_at DESC"
            ).fetchall()

        return [QuoteSummary.model_validate_json(r['payload_json']) for r in rows]

    def get_quote(self,quote_id:str)->Optional[QuoteSummary]:
        with self._connect() as conn:
            row=conn.execute(
                "SELECT payload_json FROM quotes WHERE quote_id=?",(quote_id)
            ).fetchone()
        return QuoteSummary.model_validate_json(row["payload_json"]) if row else None

    
        
