import os
import re
import uuid
from typing import TypedDict
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph

from app.schemas import (
    ExtractedOrderLine,
    ParsedOrderExtraction,
    QuoteLineBreakdown,
    QuoteSummary,
)
from app.store import ShopStore

load_dotenv()


class QuoteGraphState(TypedDict, total=False):
    raw_text: str
    customer_name: str
    customer_phone: str
    advance_paid_inr: float
    catalog_summary: str
    extraction: ParsedOrderExtraction
    clarifying_questions: list[str]
    final_quote: QuoteSummary


def _offline_fallback_parse(raw_text: str, customer_name: str, customer_phone: str) -> ParsedOrderExtraction:
    """Deterministic parser for offline testing when GEMINI_API_KEY is unset."""
    text = raw_text.lower()
    items: list[ExtractedOrderLine] = []

    dim_match = re.search(r"(\d+(?:\.\d+)?)\s*[xX*]\s*(\d+(?:\.\d+)?)", text)
    w_ft = float(dim_match.group(1)) if dim_match else None
    h_ft = float(dim_match.group(2)) if dim_match else None

    qty_match = re.search(r"\b(\d+)\b", text)
    qty = float(qty_match.group(1)) if qty_match else 1.0

    if any(k in text for k in ["teak", "door", "తలుపు", "టేకు"]):
        items.append(
            ExtractedOrderLine(
                raw_mention=raw_text,
                matched_item_code="DOOR-TEAK",
                item_name="Teakwood Main Door (Per Sq.Ft)",
                quantity=qty,
                width_ft=w_ft,
                height_ft=h_ft,
            )
        )
    if any(k in text for k in ["18mm", "marine", "plywood", "ప్లైవుడ్"]):
        items.append(
            ExtractedOrderLine(
                raw_mention=raw_text,
                matched_item_code="PLY-18MR",
                item_name="18mm Marine Plywood (8x4 ft)",
                quantity=qty,
            )
        )
    if any(k in text for k in ["hinge", "కీలు", "brass"]):
        h_qty = re.search(r"(\d+)\s*(?:brass\s*)?(?:hinge|కీలు)", text)
        items.append(
            ExtractedOrderLine(
                raw_mention=raw_text,
                matched_item_code="HW-HINGE5",
                item_name="5-inch Brass Door Hinge",
                quantity=float(h_qty.group(1)) if h_qty else 4.0,
            )
        )
    if any(k in text for k in ["screw", "స్క్రూ"]):
        s_qty = re.search(r"(\d+)\s*(?:box|boxes|బాక్స్)?\s*(?:1\.5|wood)?\s*(?:screw|స్క్రూ)", text)
        items.append(
            ExtractedOrderLine(
                raw_mention=raw_text,
                matched_item_code="FST-SCR15",
                item_name="1.5-inch Wood Screw (Box of 100)",
                quantity=float(s_qty.group(1)) if s_qty else 2.0,
            )
        )
    if any(k in text for k in ["bolt", "tower", "బోల్ట్", "గడియ"]):
        items.append(
            ExtractedOrderLine(
                raw_mention=raw_text,
                matched_item_code="FST-TWR6",
                item_name="6-inch SS Tower Bolt (Door Latch)",
                quantity=2.0,
            )
        )

    if not items:
        items.append(
            ExtractedOrderLine(
                raw_mention=raw_text,
                matched_item_code="PLY-12COM",
                item_name="12mm Commercial Plywood (8x4 ft)",
                quantity=qty,
            )
        )

    return ParsedOrderExtraction(
        customer_name=customer_name or "Walk-in Customer",
        customer_phone=customer_phone or "",
        items=items,
    )


def extract_order_node(state: QuoteGraphState) -> dict:
    raw_text = state["raw_text"]
    cust_name = state.get("customer_name") or "Walk-in Customer"
    cust_phone = state.get("customer_phone") or ""
    api_key = os.getenv("GEMINI_API_KEY")

    if api_key:
        try:
            llm = ChatGoogleGenerativeAI(
                model="gemini-2.5-flash",
                temperature=0,
                google_api_key=api_key,
            ).with_structured_output(ParsedOrderExtraction)

            prompt = (
                "You are a bilingual Telugu & English counter assistant for Sri Srinivasa Plywood, "
                "Hardware & Electricals in Dondavaram.\n"
                "Extract all requested items, quantities, and dimensions (width_ft, height_ft in feet) "
                "from the customer request below. Match each item to the closest `item_code` from the catalog.\n"
                "If a door or window is mentioned without dimensions, leave width_ft and height_ft as null.\n\n"
                f"CATALOG:\n{state['catalog_summary']}\n\n"
                f"CUSTOMER NAME: {cust_name}\n"
                f"CUSTOMER PHONE: {cust_phone}\n"
                f"ORDER TEXT:\n{raw_text}"
            )
            extracted: ParsedOrderExtraction = llm.invoke(prompt)
            if not extracted.customer_name or extracted.customer_name == "Walk-in Customer":
                extracted.customer_name = cust_name
            if not extracted.customer_phone:
                extracted.customer_phone = cust_phone
            return {"extraction": extracted}
        except Exception:
            pass

    return {"extraction": _offline_fallback_parse(raw_text, cust_name, cust_phone)}


def validate_dimensions_node(state: QuoteGraphState) -> dict:
    extraction = state["extraction"]
    questions = list(extraction.clarifying_questions)

    for line in extraction.items:
        if line.matched_item_code in ("DOOR-TEAK", "WIN-UPVC") and (
            line.width_ft is None or line.height_ft is None
        ):
            questions.append(
                f"కొలతలు లేవు / Size missing for {line.item_name}: "
                f"Ask customer width x height in feet (using default 7x3 ft = 21 sq.ft for estimate)."
            )

    return {"clarifying_questions": questions}


def build_calculate_node(store: ShopStore):
    def calculate_quote_node(state: QuoteGraphState) -> dict:
        extraction = state["extraction"]
        questions = state.get("clarifying_questions", [])
        advance_paid = float(state.get("advance_paid_inr", 0.0))

        lines: list[QuoteLineBreakdown] = []
        subtotal = 0.0
        total_profit = 0.0

        for item in extraction.items:
            mat = store.get_material(item.matched_item_code or "")
            if mat is None:
                matches = store.list_materials(item.item_name.split()[0])
                mat = matches[0] if matches else store.list_materials()[0]

            if mat.unit == "sq_ft":
                w = item.width_ft or 3.0
                h = item.height_ft or 7.0
                area_each = round(w * h, 2)
                billable_units = round(area_each * item.quantity, 2)
                dim_label = f"{h:g}x{w:g} ft ({area_each:g} sq.ft x {item.quantity:g})"
            else:
                billable_units = item.quantity
                dim_label = f"{item.quantity:g} {mat.unit}"

            line_total = round(billable_units * mat.selling_rate_inr, 2)
            line_profit = round(billable_units * (mat.selling_rate_inr - mat.dealer_cost_inr), 2)
            in_stock = mat.stock_qty >= item.quantity

            subtotal = round(subtotal + line_total, 2)
            total_profit = round(total_profit + line_profit, 2)

            lines.append(
                QuoteLineBreakdown(
                    item_code=mat.item_code,
                    item_name=mat.name_en,
                    shelf_location=mat.shelf_location,
                    dimensions_label=dim_label,
                    quantity=item.quantity,
                    unit=mat.unit,
                    unit_rate_inr=mat.selling_rate_inr,
                    line_total_inr=line_total,
                    estimated_profit_inr=line_profit,
                    stock_available=mat.stock_qty,
                    in_stock=in_stock,
                )
            )

        balance_due = round(max(0.0, subtotal - advance_paid), 2)
        quote_id = f"QT-{uuid.uuid4().hex[:6].upper()}"

        item_lines_te = "\n".join(
            f"• {ln.item_name} ({ln.dimensions_label}) = Rs.{ln.line_total_inr:,.0f}"
            for ln in lines
        )
        whatsapp_te = (
            f"నమస్కారం {extraction.customer_name} గారు,\n"
            f"శ్రీ శ్రీనివాస ప్లైవుడ్, హార్డ్‌వేర్ & ఎలక్ట్రికల్స్ (దొండవరం) కొటేషన్ ({quote_id}):\n"
            f"{item_lines_te}\n"
            f"మొత్తం (Total): Rs.{subtotal:,.0f}\n"
            f"అడ్వాన్స్ (Advance): Rs.{advance_paid:,.0f}\n"
            f"బాకీ (Balance Due): Rs.{balance_due:,.0f}"
        )

        quote = QuoteSummary(
            quote_id=quote_id,
            customer_name=extraction.customer_name,
            customer_phone=extraction.customer_phone,
            status="DRAFT",
            lines=lines,
            subtotal_inr=subtotal,
            estimated_total_profit_inr=total_profit,
            advance_paid_inr=advance_paid,
            balance_due_inr=balance_due,
            clarifying_questions=questions,
            whatsapp_message_te=whatsapp_te,
        )
        store.save_quote(quote)
        return {"final_quote": quote}

    return calculate_quote_node


def run_quote_workflow(
    store: ShopStore,
    raw_text: str,
    customer_name: str = "Walk-in Customer",
    customer_phone: str = "",
    advance_paid_inr: float = 0.0,
) -> QuoteSummary:
    catalog_lines = [
        f"{m.item_code}: {m.name_en} / {m.name_te} | unit={m.unit} | rate=Rs.{m.selling_rate_inr}"
        for m in store.list_materials()
    ]
    workflow = StateGraph(QuoteGraphState)
    workflow.add_node("extract", extract_order_node)
    workflow.add_node("validate", validate_dimensions_node)
    workflow.add_node("calculate", build_calculate_node(store))

    workflow.add_edge(START, "extract")
    workflow.add_edge("extract", "validate")
    workflow.add_edge("validate", "calculate")
    workflow.add_edge("calculate", END)

    compiled = workflow.compile()
    result = compiled.invoke(
        {
            "raw_text": raw_text,
            "customer_name": customer_name,
            "customer_phone": customer_phone,
            "advance_paid_inr": advance_paid_inr,
            "catalog_summary": "\n".join(catalog_lines),
        }
    )
    return result["final_quote"]