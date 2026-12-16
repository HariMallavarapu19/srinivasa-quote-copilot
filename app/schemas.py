from typing import Literal, Optional
from pydantic import BaseModel, Field


CategoryType = Literal[
    "plywood",
    "doors_windows",
    "hardware",
    "fasteners",
    "electricals",
    "paint",
    "other",
]

UnitType = Literal[
    "sq_ft",
    "sheet",
    "piece",
    "box",
    "pack",
    "kg",
    "liter",
    "meter",
]

class MaterialItem(BaseModel):
    item_code: str
    name_en: str
    name_te: str = ""
    category: CategoryType = "other"
    unit: UnitType = "piece"
    shelf_location: str = "Unassigned"
    dealer_cost_inr: float = Field(default=0.0, ge=0)
    selling_rate_inr: float = Field(default=0.0, ge=0)
    stock_qty: int = Field(default=0, ge=0)


class ExtractedOrderLine(BaseModel):
    raw_mention: str
    matched_item_code: Optional[str] = None
    item_name: str
    quantity: float = Field(gt=0)
    width_ft: Optional[float] = Field(default=None, gt=0)
    height_ft: Optional[float] = Field(default=None, gt=0)
    inline_rate_inr: Optional[float] = Field(default=None, ge=0)
    notes: str = ""


class ParsedOrderExtraction(BaseModel):
    customer_name: str = "Walk-in Customer"
    customer_phone: str = ""
    items: list[ExtractedOrderLine]
    clarifying_questions: list[str] = Field(default_factory=list)


class QuoteLineBreakdown(BaseModel):
    item_code: Optional[str] = None
    item_name: str
    shelf_location: str
    dimensions_label: str
    quantity: float = Field(gt=0)
    unit: str = "piece"
    unit_rate_inr: float = Field(ge=0)
    dealer_cost_inr: float = Field(default=0.0, ge=0)
    line_total_inr: float = Field(ge=0)
    estimated_profit_inr: float = 0.0
    stock_available: int = 0
    in_stock: bool = True
    is_custom: bool = False


class QuoteSummary(BaseModel):
    quote_id: str
    customer_name: str
    customer_phone: str
    status: Literal["DRAFT", "SENT", "INVOICED", "PAID"]
    lines: list[QuoteLineBreakdown]
    subtotal_inr: float
    estimated_total_profit_inr: float
    advance_paid_inr: float = 0.0
    balance_due_inr: float
    clarifying_questions: list[str] = Field(default_factory=list)
    whatsapp_message_te: str
    pdf_path: Optional[str] = None