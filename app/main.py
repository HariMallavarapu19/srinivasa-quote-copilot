from pathlib import Path
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field

from app.graph import run_quote_workflow
from app.pdf_maker import generate_quote_pdf
from app.schemas import MaterialItem,QuoteSummary
from app.store import ShopStore

app=FastAPI(title="Srinivasa Shop Copilot",version="1.0.0")
store=ShopStore()

Path("output").mkdir(parents=True,exist_ok=True)
app.mount("/output",StaticFiles(directory="output"),name="output")

class QuoteRequestPayload(BaseModel):
    raw_text:str=Field(min_length=2)
    customer_name:str="Walk-in Customer"
    customer_phone:str=""
    advance_paid_inr:float=Field(default=0.0,ge=0)


class PaymentUpdatedPayload(BaseModel):
    additional_payment_inr:float=Field(default=0.0,ge=0)
    mark_paid:bool=False

@app.get("/")
def serve_counter_ui():
    return FileResponse("app/static/index.html")

@app.get("/health")
def health():
    return {"status":"ok","items_loaded":len(store.list_materials())}

@app.get("/materials",response_model=list[MaterialItem])
def get_materials(search:str=""):
    return store.list_materials(search=search)

@app.post("/materials",response_model=MaterialItem)
def save_material(item:MaterialItem):
    return store.upsert_material(item)

@app.post("/generate-quote",response_model=QuoteSummary)
def create_quote(payload:QuoteRequestPayload):
    quote=run_quote_workflow(
        store=store,
        raw_text=payload.raw_text,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        advance_paid_inr=payload.advance_paid_inr
    )

    pdf_url=generate_quote_pdf(quote)
    quote=quote.model_copy(update={"pdf_path":pdf_url})
    store.save_quote(quote)
    return quote

@app.get("/quotes",response_model=list[QuoteSummary])
def list_saved_quotes():
    return store.list_quotes()


@app.post("/quotes/{quote_id}/pay",response_model=QuoteSummary)
def update_quote_payment(quote_id:str,payload:PaymentUpdatedPayload):
    quote=store.get_quote(quote_id)
    if not quote:
        raise HTTPException(status_code=404,detail="Quote not found")

    if payload.mark_paid or new_advance>=quote.subtotal_inr:

        new_advance=quote.subtotal_inr
        new_balance=0.0
        new_status="PAID"

    else:
        new_balance=round(max(0.0,quote.subtotal_inr-new_advance),2)
        new_status="INVOICED"

    updated=quote.model_copy(
        update={
            "advance_paid_inr":new_advance,
            "balance_due_inr":new_balance,
            "status":new_status
        }
    )

    pdf_url=generate_quote_pdf(updated)
    updated=updated.model_copy(update={"pdf_path":pdf_url})
    store.save_quote(updated)
    return updated




