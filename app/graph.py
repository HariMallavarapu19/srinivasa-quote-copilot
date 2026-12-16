from difflib import SequenceMatcher
import os
import re
import uuid
from typing import Optional, TypedDict
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph

from app.schemas import (
    ExtractedOrderLine,
    MaterialItem,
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
    extraction: ParsedOrderExtraction
    clarifying_questions: list[str]
    final_quote: QuoteSummary


def _tokenize(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9\u0C00-\u0C7F.\s]", " ", text.lower())
    stop = {"box", "boxes", "pack", "packs", "pcs", "piece", "pieces", "kg", "ft", "of", "the", "and"}
    return {tok for tok in cleaned.split() if len(tok) >= 2 and tok not in stop}


def _match_catalog_item(query_text: str, catalog: list[MaterialItem]) -> Optional[MaterialItem]:
    """Dynamically score live SQLite items using token overlap + sequence similarity."""
    if not catalog:
        return None
    q_low = query_text.lower().strip()
    q_tokens = _tokenize(q_low)

    best_item: Optional[MaterialItem] = None
    best_score = 0.0

    for item in catalog:
        target_text = f"{item.name_en} {item.name_te} {item.item_code}".lower()
        t_tokens = _tokenize(target_text)
        overlap = len(q_tokens & t_tokens)
        token_score = overlap / max(len(q_tokens), 1) if q_tokens else 0.0
        seq_score = SequenceMatcher(None, q_low, item.name_en.lower()).ratio()
        combined = (0.7 * token_score) + (0.3 * seq_score)

        if combined > best_score:
            best_score = combined
            best_item = item

    return best_item if best_score >= 0.32 else None


def _parse_single_chunk(chunk: str, catalog: list[MaterialItem]) -> ExtractedOrderLine:
    """Parse quantity, dimensions (7x3 ft), inline rate (@ 450), and clean item name."""
    working = chunk.strip()

    # 1. Extract inline rate like '@ 450' or '@ Rs.450'
    inline_rate: Optional[float] = None
    rate_match = re.search(r"@\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)", working, flags=re.IGNORECASE)
    if rate_match:
        inline_rate = float(rate_match.group(1))
        working = working[: rate_match.start()] + working[rate_match.end() :]

    # 2. Extract dimensions like '7x3' or '7 x 3 ft'
    w_ft: Optional[float] = None
    h_ft: Optional[float] = None
    dim_match = re.search(r"(\d+(?:\.\d+)?)\s*[xX*]\s*(\d+(?:\.\d+)?)\s*(?:ft|feet)?", working)
    if dim_match:
        w_ft = float(dim_match.group(1))
        h_ft = float(dim_match.group(2))
        working = working[: dim_match.start()] + working[dim_match.end() :]

    # 3. Extract quantity from 'item-10', 'item: 10', or leading '10 item'
    qty = 1.0
    after_dash = re.search(r"[-:=]\s*(\d+(?:\.\d+)?)\s*$", working.strip())
    leading_qty = re.match(
        r"^\s*(\d+(?:\.\d+)?)\s*(?:boxes|box|packs|pack|pieces|pcs|sheets|sheet|kg|kgs|liters|liter|meters|meter)?\b\s*(.+)$",
        working.strip(),
        flags=re.IGNORECASE,
    )
    if after_dash:
        qty = float(after_dash.group(1))
        clean_name = working[: after_dash.start()].strip(" -:,")
    elif leading_qty:
        qty = float(leading_qty.group(1))
        clean_name = leading_qty.group(2).strip(" -:,")
    else:
        clean_name = working.strip(" -:,")

    clean_name = clean_name or chunk.strip()
    matched = _match_catalog_item(clean_name, catalog)

    if matched:
        return ExtractedOrderLine(
            raw_mention=chunk,
            matched_item_code=matched.item_code,
            item_name=matched.name_en,
            quantity=qty,
            width_ft=w_ft,
            height_ft=h_ft,
            inline_rate_inr=inline_rate,
        )

    return ExtractedOrderLine(
        raw_mention=chunk,
        matched_item_code=None,
        item_name=clean_name,
        quantity=qty,
        width_ft=w_ft,
        height_ft=h_ft,
        inline_rate_inr=inline_rate,
    )


def _dynamic_offline_parse(
    raw_text: str,
    customer_name: str,
    customer_phone: str,
    catalog: list[MaterialItem],
) -> ParsedOrderExtraction:
    chunks = [c.strip() for c in re.split(r"[\n,;]+", raw_text) if c.strip()]
    if not chunks:
        chunks = [raw_text.strip()]
    items = [_parse_single_chunk(c, catalog) for c in chunks]
    return ParsedOrderExtraction(
        customer_name=customer_name or "Walk-in Customer",
        customer_phone=customer_phone or "",
        items=items,
    )


def build_extract_node(store: ShopStore):
    def extract_order_node(state: QuoteGraphState) -> dict:
        raw_text = state["raw_text"]
        cust_name = state.get("customer_name") or "Walk-in Customer"
        cust_phone = state.get("customer_phone") or ""
        live_catalog = store.list_materials()
        api_key = os.getenv("GEMINI_API_KEY")

        if api_key and live_catalog:
            try:
                catalog_text = "\n".join(
                    f"{m.item_code}: {m.name_en} / {m.name_te} | unit={m.unit} | rate=Rs.{m.selling_rate_inr}"
                    for m in live_catalog
                )
                llm = ChatGoogleGenerativeAI(
                    model="gemini-2.5-flash",
                    temperature=0,
                    google_api_key=api_key,
                ).with_structured_output(ParsedOrderExtraction)

                prompt = (
                    "You are a bilingual Telugu & English counter assistant for Sri Srinivasa Plywood, "
                    "Hardware & Electricals in Dondavaram.\n"
                    "Extract all requested items, quantities, dimensions (width_ft, height_ft in feet), "
                    "and any inline rate (@ price) from the order text.\n"
                    "Match each item to an `item_code` from LIVE CATALOG ONLY if it clearly matches; "
                    "otherwise leave `matched_item_code` as null so it is treated as a custom/unlisted item.\n\n"
                    f"LIVE CATALOG:\n{catalog_text}\n\n"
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

        return {
            "extraction": _dynamic_offline_parse(
                raw_text, cust_name, cust_phone, live_catalog
            )
        }

    return extract_order_node


def build_validate_node(store: ShopStore):
    def validate_dimensions_node(state: QuoteGraphState) -> dict:
        extraction = state["extraction"]
        questions = list(extraction.clarifying_questions)

        for line in extraction.items:
            mat = store.get_material(line.matched_item_code or "")
            if mat and mat.unit == "sq_ft" and (line.width_ft is None or line.height_ft is None):
                questions.append(
                    f"కొలతలు లేవు / Size missing for {line.item_name}: "
                    f"Ask width x height in feet (defaulting to 7x3 ft = 21 sq.ft)."
                )
            elif mat is None and line.inline_rate_inr is None:
                questions.append(
                    f"కొత్త వస్తువు / Unlisted item '{line.item_name}': "
                    f"Enter selling rate & shelf location in the preview table below."
                )

        return {"clarifying_questions": questions}

    return validate_dimensions_node


def format_whatsapp_summary(
    customer_name: str,
    quote_id: str,
    lines: list[QuoteLineBreakdown],
    subtotal: float,
    advance_paid: float,
    balance_due: float,
) -> str:
    item_lines = "\n".join(
        f"• {ln.item_name} ({ln.dimensions_label}) = Rs.{ln.line_total_inr:,.0f}"
        for ln in lines
    )
    return (
        f"నమస్కారం {customer_name} గారు,\n"
        f"శ్రీ శ్రీనివాస ప్లైవుడ్, హార్డ్‌వేర్ & ఎలక్ట్రికల్స్ (దొండవరం) కొటేషన్ ({quote_id}):\n"
        f"{item_lines}\n"
        f"మొత్తం (Total): Rs.{subtotal:,.0f}\n"
        f"అడ్వాన్స్ (Advance): Rs.{advance_paid:,.0f}\n"
        f"బాకీ (Balance Due): Rs.{balance_due:,.0f}"
    )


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

            if mat is not None:
                unit_rate = item.inline_rate_inr if item.inline_rate_inr is not None else mat.selling_rate_inr
                dealer_cost = mat.dealer_cost_inr
                if mat.unit == "sq_ft":
                    w = item.width_ft or 3.0
                    h = item.height_ft or 7.0
                    area_each = round(w * h, 2)
                    billable_units = round(area_each * item.quantity, 2)
                    dim_label = f"{h:g}x{w:g} ft ({area_each:g} sq.ft x {item.quantity:g})"
                else:
                    billable_units = item.quantity
                    dim_label = f"{item.quantity:g} {mat.unit}"

                line_total = round(billable_units * unit_rate, 2)
                line_profit = round(billable_units * (unit_rate - dealer_cost), 2)
                lines.append(
                    QuoteLineBreakdown(
                        item_code=mat.item_code,
                        item_name=mat.name_en,
                        shelf_location=mat.shelf_location,
                        dimensions_label=dim_label,
                        quantity=item.quantity,
                        unit=mat.unit,
                        unit_rate_inr=unit_rate,
                        dealer_cost_inr=dealer_cost,
                        line_total_inr=line_total,
                        estimated_profit_inr=line_profit,
                        stock_available=mat.stock_qty,
                        in_stock=mat.stock_qty >= item.quantity,
                        is_custom=False,
                    )
                )
            else:
                unit_rate = item.inline_rate_inr if item.inline_rate_inr is not None else 0.0
                if item.width_ft and item.height_ft:
                    area_each = round(item.width_ft * item.height_ft, 2)
                    billable_units = round(area_each * item.quantity, 2)
                    dim_label = f"{item.height_ft:g}x{item.width_ft:g} ft ({area_each:g} sq.ft x {item.quantity:g})"
                    unit_label = "sq_ft"
                else:
                    billable_units = item.quantity
                    dim_label = f"{item.quantity:g} piece"
                    unit_label = "piece"

                line_total = round(billable_units * unit_rate, 2)
                lines.append(
                    QuoteLineBreakdown(
                        item_code=None,
                        item_name=item.item_name,
                        shelf_location="Unassigned (Enter Shelf)",
                        dimensions_label=dim_label,
                        quantity=item.quantity,
                        unit=unit_label,
                        unit_rate_inr=unit_rate,
                        dealer_cost_inr=0.0,
                        line_total_inr=line_total,
                        estimated_profit_inr=0.0,
                        stock_available=0,
                        in_stock=True,
                        is_custom=True,
                    )
                )

            subtotal = round(subtotal + lines[-1].line_total_inr, 2)
            total_profit = round(total_profit + lines[-1].estimated_profit_inr, 2)

        balance_due = round(max(0.0, subtotal - advance_paid), 2)
        quote_id = f"QT-{uuid.uuid4().hex[:6].upper()}"
        whatsapp_te = format_whatsapp_summary(
            extraction.customer_name, quote_id, lines, subtotal, advance_paid, balance_due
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
    workflow = StateGraph(QuoteGraphState)
    workflow.add_node("extract", build_extract_node(store))
    workflow.add_node("validate", build_validate_node(store))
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
        }
    )
    return result["final_quote"]