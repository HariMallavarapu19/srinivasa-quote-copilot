from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.graph import format_whatsapp_summary, run_quote_workflow
from app.pdf_maker import generate_quote_pdf
from app.schemas import MaterialItem, QuoteLineBreakdown, QuoteSummary
from app.store import ShopStore

app = FastAPI(title="Srinivasa Shop Copilot", version="2.0.0")
store = ShopStore()

Path("output").mkdir(parents=True, exist_ok=True)
app.mount("/output", StaticFiles(directory="output"), name="output")


class QuoteRequestPayload(BaseModel):
    raw_text: str = Field(min_length=1)
    customer_name: str = "Walk-in Customer"
    customer_phone: str = ""
    advance_paid_inr: float = Field(default=0.0, ge=0)


class QuoteUpdatePayload(BaseModel):
    customer_name: str = "Walk-in Customer"
    customer_phone: str = ""
    advance_paid_inr: float = Field(default=0.0, ge=0)
    lines: list[QuoteLineBreakdown]


class PaymentUpdatePayload(BaseModel):
    additional_payment_inr: float = Field(default=0.0, ge=0)
    mark_paid: bool = False


@app.get("/")
def serve_counter_ui():
    return FileResponse("app/static/index.html")


@app.get("/health")
def health():
    return {"status": "ok", "items_loaded": len(store.list_materials())}


@app.get("/materials", response_model=list[MaterialItem])
def get_materials(search: str = ""):
    return store.list_materials(search=search)


@app.post("/materials", response_model=MaterialItem)
def save_material(item: MaterialItem):
    return store.upsert_material(item)


@app.post("/materials/bulk", response_model=list[MaterialItem])
def save_materials_bulk(items: list[MaterialItem]):
    return store.bulk_upsert_materials(items)


@app.post("/materials/seed-demo", response_model=list[MaterialItem])
def seed_demo_catalog():
    return store.seed_demo_items()


@app.delete("/materials/{item_code}")
def remove_material(item_code: str):
    deleted = store.delete_material(item_code)
    if not deleted:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"deleted": item_code}


@app.post("/generate-quote", response_model=QuoteSummary)
def create_quote(payload: QuoteRequestPayload):
    quote = run_quote_workflow(
        store=store,
        raw_text=payload.raw_text,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        advance_paid_inr=payload.advance_paid_inr,
    )
    pdf_url = generate_quote_pdf(quote)
    quote = quote.model_copy(update={"pdf_path": pdf_url})
    store.save_quote(quote)
    return quote


@app.put("/quotes/{quote_id}", response_model=QuoteSummary)
def update_quote_lines(quote_id: str, payload: QuoteUpdatePayload):
    existing = store.get_quote(quote_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Quote not found")

    recalculated_lines: list[QuoteLineBreakdown] = []
    subtotal = 0.0
    total_profit = 0.0

    for ln in payload.lines:
        line_total = round(ln.quantity * ln.unit_rate_inr, 2)
        line_profit = round(ln.quantity * (ln.unit_rate_inr - ln.dealer_cost_inr), 2)
        subtotal = round(subtotal + line_total, 2)
        total_profit = round(total_profit + line_profit, 2)
        recalculated_lines.append(
            ln.model_copy(
                update={
                    "dimensions_label": f"{ln.quantity:g} {ln.unit}",
                    "line_total_inr": line_total,
                    "estimated_profit_inr": line_profit,
                }
            )
        )

    balance_due = round(max(0.0, subtotal - payload.advance_paid_inr), 2)
    status = "PAID" if subtotal > 0 and balance_due == 0 else existing.status
    wa_msg = format_whatsapp_summary(
        payload.customer_name, quote_id, recalculated_lines, subtotal, payload.advance_paid_inr, balance_due
    )

    updated = existing.model_copy(
        update={
            "customer_name": payload.customer_name,
            "customer_phone": payload.customer_phone,
            "lines": recalculated_lines,
            "subtotal_inr": subtotal,
            "estimated_total_profit_inr": total_profit,
            "advance_paid_inr": payload.advance_paid_inr,
            "balance_due_inr": balance_due,
            "status": status,
            "clarifying_questions": [],
            "whatsapp_message_te": wa_msg,
        }
    )
    pdf_url = generate_quote_pdf(updated)
    updated = updated.model_copy(update={"pdf_path": pdf_url})
    store.save_quote(updated)
    return updated


@app.get("/quotes", response_model=list[QuoteSummary])
def list_saved_quotes():
    return store.list_quotes()


@app.post("/quotes/{quote_id}/pay", response_model=QuoteSummary)
def update_quote_payment(quote_id: str, payload: PaymentUpdatePayload):
    quote = store.get_quote(quote_id)
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")

    new_advance = round(quote.advance_paid_inr + payload.additional_payment_inr, 2)
    if payload.mark_paid or new_advance >= quote.subtotal_inr:
        new_advance = quote.subtotal_inr
        new_balance = 0.0
        new_status = "PAID"
    else:
        new_balance = round(max(0.0, quote.subtotal_inr - new_advance), 2)
        new_status = "INVOICED"

    wa_msg = format_whatsapp_summary(
        quote.customer_name, quote.quote_id, quote.lines, quote.subtotal_inr, new_advance, new_balance
    )
    updated = quote.model_copy(
        update={
            "advance_paid_inr": new_advance,
            "balance_due_inr": new_balance,
            "status": new_status,
            "whatsapp_message_te": wa_msg,
        }
    )
    pdf_url = generate_quote_pdf(updated)
    updated = updated.model_copy(update={"pdf_path": pdf_url})
    store.save(updated) if hasattr(store, "save") else store.save_quote(updated)
    return updated